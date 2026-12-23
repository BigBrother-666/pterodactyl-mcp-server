import asyncio
import hmac
import json
import secrets
import time

from fastmcp.exceptions import ToolError
from mcp import types
from mcp_types.version import MODERN_PROTOCOL_VERSIONS
from pydantic import BaseModel, Field, StrictBool


class ConfirmationError(ToolError):
    def __init__(self, message, category):
        super().__init__(message)
        self.category = category


class Approval(BaseModel):
    approved: StrictBool = Field(False, description="确认执行上述操作")


class StrongApproval(Approval):
    target: str = Field(description="再次输入确认消息中的目标标识符")


async def confirm(ctx, message, target=None):
    try:
        async with asyncio.timeout(90):
            answer = await ctx.elicit(message, StrongApproval if target else Approval)
            if (
                answer.action == "accept"
                and answer.data.approved is True
                and (not target or answer.data.target == target)
            ):
                return
    except Exception:  # noqa: BLE001 - 征询失败一律拒绝
        raise ConfirmationError(
            "无法完成用户征询，未执行操作", "confirmation_unavailable"
        ) from None
    raise ConfirmationError("未获得明确授权，未执行操作", "confirmation_denied")


class Confirmations:
    """兼容传统征询与新版 MCP 多轮输入。每个服务实例独立保存限时、一次性的批准请求。"""

    def __init__(self):
        self.pending: dict[str, tuple[float, bytes]] = {}
        self.secret = secrets.token_bytes(32)

    async def ask(self, ctx, message, target, tool, params, key):
        if ctx.request_context.protocol_version not in MODERN_PROTOCOL_VERSIONS:
            await confirm(ctx, message, target)
            return None

        # 仅保存操作摘要。模型参数、原始凭据和消息均不放入回传状态。
        payload = json.dumps(
            [tool, params, message, target, key.get_secret_value()],
            sort_keys=True,
            default=lambda item: (
                item.model_dump(mode="json")
                if isinstance(item, BaseModel)
                else str(item)
            ),
        )
        digest = hmac.digest(self.secret, payload.encode(), "sha256")
        now = time.monotonic()
        while self.pending:
            first = next(iter(self.pending))
            if self.pending[first][0] > now:
                break
            del self.pending[first]
        state = ctx.request_state
        answers = ctx.input_responses
        if state is None and answers is None:
            if len(self.pending) >= 1024:
                raise ConfirmationError(
                    "待确认操作过多，请稍后重试", "confirmation_unavailable"
                )
            state = secrets.token_urlsafe(32)
            self.pending[state] = (now + 90, digest)
            schema = StrongApproval if target else Approval
            return types.InputRequiredResult(
                request_state=state,
                input_requests={
                    "approval": types.ElicitRequest(
                        params=types.ElicitRequestFormParams(
                            message=message, requested_schema=schema.model_json_schema()
                        )
                    )
                },
            )
        # 先消费再检查，过期、取消、跨用户或参数变化都不能再次使用。
        saved = self.pending.pop(state, None)
        answer = (answers or {}).get("approval")
        if not saved or not hmac.compare_digest(saved[1], digest):
            raise ConfirmationError(
                "征询已失效或操作发生变化，请重新确认", "confirmation_invalid"
            )
        if (
            not isinstance(answer, types.ElicitResult)
            or answer.action != "accept"
            or not answer.content
            or answer.content.get("approved") is not True
            or (target and answer.content.get("target") != target)
        ):
            raise ConfirmationError("未获得明确授权，未执行操作", "confirmation_denied")
        return None
