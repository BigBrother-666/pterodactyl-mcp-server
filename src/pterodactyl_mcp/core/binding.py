"""将通过策略检查的工具适配为 FastMCP 工具。"""

import inspect
import time
from functools import wraps

from fastmcp.exceptions import ToolError

from ..api.base import Panel, PanelError, PanelTimeout, PanelUnavailable
from ..models.composite import MaintenancePlan
from .auth import key_for
from .confirmation import ConfirmationError
from .observability import current_call, summarize_arguments


def publish_tool(mcp, fn, http, settings, confirmations):
    risk, api = fn.policy.risk, fn.policy.api
    signature = inspect.signature(fn)

    kinds = ("client", "application") if api == "both" else (api,)

    def authorized(context):
        allowed = all(key_for(kind) is not None for kind in kinds)
        if not allowed and (call := current_call.get()) is not None:
            call.stage = "authorization"
            call.error = "missing_key"
        return allowed

    @wraps(fn)
    async def guarded(*args, **kwargs):
        call = current_call.get()
        keys = [key_for(kind) for kind in kinds]
        if None in keys:
            if call is not None:
                call.stage = "authorization"
                call.error = "missing_key"
            raise ToolError("缺少所需的面板 Key")
        bound = guarded.__signature__.bind(*args, **kwargs)
        bound.apply_defaults()
        params = bound.arguments
        ctx = params.pop("ctx")
        if call is not None and settings.observability.log_call_details:
            # 请求可能同时携带两类 Key，即使本工具只使用其中一种。
            credentials = (key_for(kind) for kind in ("client", "application"))
            call.arguments = summarize_arguments(
                fn.__name__,
                params,
                (key.get_secret_value() for key in credentials if key),
            )
        # 双 Key 查询注入两个请求级 Panel，二者分别绑定各自的路径前缀与凭据。
        panels = tuple(
            Panel(http, kind, key) for kind, key in zip(kinds, keys, strict=True)
        )
        panel = panels if api == "both" else panels[0]
        check = fn.preflight if settings.capabilities.enabled else None
        try:
            # 只读预检结果进入确认摘要。传统协议在同一次调用内恢复，需重新读取。
            async def preview():
                # 内容冲突检测独立于可选的配额/权限预检。
                context = await check(panel, params) if check else ""
                snapshot = await fn.snapshot(panel, params) if fn.snapshot else ""
                if isinstance(snapshot, MaintenancePlan):
                    return context + snapshot.message, snapshot
                return context + snapshot, None

            if call is not None:
                call.stage = "preflight"
                call.error = None
            context, plan = await preview()
            if risk != "read" and settings.security.elicitation_enabled:
                if call is not None:
                    call.stage = "confirmation"
                target = (
                    fn.confirmation_target(params) if fn.confirmation_target else None
                )
                prompt = await confirmations.ask(
                    ctx,
                    context + fn.summary(params),
                    target,
                    fn.__name__,
                    params,
                    keys[0],
                )
                if prompt is not None:
                    return prompt
                if (check or fn.snapshot) and ctx.input_responses is None:
                    if call is not None:
                        call.stage = "recheck"
                    if await preview() != (context, plan):
                        if call is not None:
                            call.error = "target_changed"
                        raise ToolError("目标信息或文件版本已变化，请重新确认")
            # 计划只从本次预检注入，不能由 MCP 请求指定或替换。
            if plan is not None:
                kwargs["plan"] = plan
            if call is None:
                return await fn(*args, **kwargs, panel=panel)
            call.stage = "execution"
            started = call.execution_started = time.monotonic()
            try:
                return await fn(*args, **kwargs, panel=panel)
            finally:
                call.execution_seconds = time.monotonic() - started
        except ConfirmationError as exc:
            if call is not None:
                call.error = exc.category
            raise
        except TimeoutError:
            if call is not None:
                call.error = "timeout"
            raise ToolError("面板操作超时，请核实状态") from None
        except PanelError as exc:
            if call is not None:
                if isinstance(exc, PanelTimeout):
                    call.error = "timeout"
                elif isinstance(exc, PanelUnavailable):
                    call.error = "panel_unavailable"
                else:
                    call.error = "panel_error"
            raise ToolError(str(exc)) from None

    # 仅向框架暴露业务参数和自动注入的 Context。
    guarded.__signature__ = signature.replace(
        parameters=[
            v for k, v in signature.parameters.items() if k not in {"panel", "plan"}
        ]
    )
    guarded.__annotations__ = {
        k: v for k, v in fn.__annotations__.items() if k not in {"panel", "plan"}
    }
    mcp.tool(
        auth=authorized,
        annotations={
            "readOnlyHint": risk in ("read", "sensitive"),
            "destructiveHint": risk
            in ("write", "disruptive", "destructive", "sensitive_write"),
        },
    )(guarded)
