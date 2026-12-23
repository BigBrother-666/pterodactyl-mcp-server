"""采集工具调用的固定分类与耗时，避免将请求数据写入指标或日志。"""

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import uuid4

from fastmcp.exceptions import AuthorizationError, NotFoundError, ValidationError
from fastmcp.server.middleware import Middleware
from fastmcp.tools.base import InputRequiredToolResult
from prometheus_client import CollectorRegistry, Counter, Histogram, start_http_server

logger = logging.getLogger(__name__)

# 面板请求及组合维护的耗时可能超过 Prometheus 默认的最大有限桶（10 秒）。
BUCKETS = (
    0.01,
    0.025,
    0.05,
    0.1,
    0.25,
    0.5,
    1,
    2.5,
    5,
    10,
    15,
    30,
    60,
    90,
    120,
    300,
    600,
)


@dataclass
class Call:
    stage: str = "dispatch"
    error: str | None = None
    confirmation: dict[str, str | bool | None] | None = None
    execution_started: float | None = None
    execution_seconds: float | None = None


# 每轮请求只有一个采集上下文，绑定层无需传递请求或参数给采集器。
current_call: ContextVar[Call | None] = ContextVar("tool_call", default=None)


class ToolMonitoring(Middleware):
    def __init__(self, settings, enabled_tools, composite_tools):
        self.settings = settings
        self.enabled_tools = frozenset(enabled_tools)
        self.composite_tools = frozenset(composite_tools)
        self.registry = CollectorRegistry()
        self.calls = Counter(
            "pterodactyl_mcp_tool_calls",
            "MCP tool call rounds by outcome.",
            ("tool", "outcome"),
            registry=self.registry,
        )
        self.executions = Counter(
            "pterodactyl_mcp_tool_executions",
            "Tool calls that entered the business function.",
            ("tool",),
            registry=self.registry,
        )
        self.call_duration = Histogram(
            "pterodactyl_mcp_tool_call_duration_seconds",
            "Duration of one MCP tool call round.",
            ("tool",),
            buckets=BUCKETS,
            registry=self.registry,
        )
        self.execution_duration = Histogram(
            "pterodactyl_mcp_tool_execution_duration_seconds",
            "Time spent inside the tool business function.",
            ("tool",),
            buckets=BUCKETS,
            registry=self.registry,
        )

    @asynccontextmanager
    async def listen(self):
        server, thread = start_http_server(
            self.settings.metrics_port,
            addr=self.settings.metrics_host,
            registry=self.registry,
        )
        try:
            yield
        finally:
            await asyncio.to_thread(server.shutdown)
            server.server_close()
            thread.join()

    async def on_call_tool(self, context, call_next):
        name = context.message.name
        tool = name if name in self.enabled_tools else "_unavailable"
        started = time.monotonic()
        call = Call()
        token = current_call.set(call)
        outcome = "error"
        try:
            result = await call_next(context)
            if isinstance(result, InputRequiredToolResult):
                outcome = "awaiting_confirmation"
            elif result.is_error:
                call.error = call.error or "tool_error"
            else:
                outcome = self.result_outcome(tool, result.structured_content)
            return result
        except asyncio.CancelledError:
            outcome = "cancelled"
            call.error = "call_cancelled"
            raise
        except (AuthorizationError, NotFoundError):
            if call.error == "missing_key":
                outcome = "missing_key"
            else:
                outcome = "unavailable"
                call.error = "tool_unavailable"
            raise
        except ValidationError:
            outcome = "invalid_arguments"
            call.stage = "validation"
            call.error = "invalid_arguments"
            raise
        except Exception:
            outcome = {
                "missing_key": "missing_key",
                "confirmation_denied": "confirmation_denied",
                "timeout": "timeout",
            }.get(call.error, "error")
            call.error = call.error or "tool_error"
            raise
        finally:
            current_call.reset(token)
            self.record(tool, outcome, call, time.monotonic() - started)

    def result_outcome(self, tool, content):
        if isinstance(content, dict):
            status = content.get("status")
            if status == "accepted":
                return "accepted"
            if tool in self.composite_tools and status in (
                "partial_success",
                "failed",
                "unknown",
            ):
                return status
        return "success"

    def record(self, tool, outcome, call, duration):
        self.calls.labels(tool, outcome).inc()
        self.call_duration.labels(tool).observe(duration)
        if call.execution_started is not None:
            self.executions.labels(tool).inc()
        if call.execution_seconds is not None:
            self.execution_duration.labels(tool).observe(call.execution_seconds)
        routine = outcome in {"success", "accepted", "awaiting_confirmation"}
        if routine and not self.settings.log_all_calls:
            return
        logger.log(
            logging.INFO if routine else logging.WARNING,
            json.dumps(
                {
                    "event": "tool_call",
                    "call_id": uuid4().hex,
                    "tool": tool,
                    "stage": call.stage,
                    "outcome": outcome,
                    "duration_ms": round(duration * 1000, 3),
                    "execution_ms": (
                        round(call.execution_seconds * 1000, 3)
                        if call.execution_seconds is not None
                        else None
                    ),
                    "error_category": call.error,
                    **(call.confirmation or {}),
                }
            ),
        )
