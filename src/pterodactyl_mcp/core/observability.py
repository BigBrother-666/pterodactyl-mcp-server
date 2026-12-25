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

from ..registry.policy import ToolPolicy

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

# 只投影已知字段。路径与标识符来自已校验的参数，仍需过滤当前请求携带的 Key。
ARGUMENT_FIELDS = {
    "client_list_servers": ("page",),
    "application_list_servers": ("page",),
    "client_list_files": ("server_identifier", "root"),
    "client_write_file": ("server_identifier", "path"),
    "client_server_power": ("server_identifier", "signal"),
}
RESULT_LIST_COUNTS = {
    "client_list_servers": ("servers", "server_count"),
    "application_list_servers": ("servers", "server_count"),
    "client_list_files": ("files", "entry_count"),
    "batch_server_power": ("steps", "step_count"),
}


def summarize_arguments(tool, params, credentials):
    keys = tuple(credentials)
    summary = {}
    for field in ARGUMENT_FIELDS.get(tool, ()):
        value = params[field]
        summary[field] = "[已脱敏]" if any(key in str(value) for key in keys) else value
    if tool == "client_write_file":
        summary["content_bytes"] = len(params["content"].encode(errors="surrogatepass"))
    if tool == "batch_server_power":
        summary["action_count"] = len(params["actions"])
    return summary or None


@dataclass
class Call:
    stage: str = "dispatch"
    error: str | None = None
    confirmation: dict[str, str | bool | None] | None = None
    execution_started: float | None = None
    execution_seconds: float | None = None
    arguments: dict[str, str | int] | None = None
    result: dict[str, str | int] | None = None


# 每轮请求只有一个采集上下文，绑定层无需传递请求或参数给采集器。
current_call: ContextVar[Call | None] = ContextVar("tool_call", default=None)


class ToolMonitoring(Middleware):
    def __init__(self, settings, policies: dict[str, ToolPolicy]):
        self.settings = settings
        self.policies = policies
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
        tool = name if name in self.policies else "_unavailable"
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
                content = result.structured_content
                outcome = self.result_outcome(tool, content)
                if self.settings.log_call_details and call.arguments is not None:
                    call.result = {"status": outcome}
                    if tool in RESULT_LIST_COUNTS and isinstance(content, dict):
                        field, counter = RESULT_LIST_COUNTS[tool]
                        if isinstance(items := content.get(field), list):
                            call.result[counter] = len(items)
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
            policy = self.policies.get(tool)
            if (
                policy
                and policy.module.startswith("composite.")
                and status
                in (
                    "partial_success",
                    "failed",
                    "unknown",
                )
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
        policy = self.policies.get(tool)
        logger.log(
            logging.INFO if routine else logging.WARNING,
            json.dumps(
                {
                    "event": "tool_call",
                    "call_id": uuid4().hex,
                    "tool": tool,
                    "tool_module": policy.module if policy else None,
                    "tool_api": policy.api if policy else None,
                    "tool_risk": policy.risk if policy else None,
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
                    **(
                        {"arguments": call.arguments}
                        if call.arguments is not None
                        else {}
                    ),
                    **({"result": call.result} if call.result is not None else {}),
                }
            ),
        )
