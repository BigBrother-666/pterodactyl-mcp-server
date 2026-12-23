"""组合查询和变更的并发、超时及逐步结果。"""

import asyncio
from collections.abc import Awaitable, Callable

from ..api.base import PanelError, PanelUnavailable

CONCURRENCY = 4
TIMEOUT = 30


async def bounded[T, R](
    items: list[T], operation: Callable[[T], Awaitable[R]]
) -> list[R]:
    """按输入顺序收集结果，任一未处理异常或取消都须收回其余任务。"""
    limit = asyncio.Semaphore(CONCURRENCY)

    async def run(item):
        async with limit:
            return await operation(item)

    tasks = [asyncio.create_task(run(item)) for item in items]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def failure(exc: Exception, *, write: bool = False) -> dict:
    uncertain = isinstance(exc, (TimeoutError, PanelUnavailable))
    return {
        "status": "unknown" if write and uncertain else "failed",
        "error": {
            "code": "timeout" if isinstance(exc, TimeoutError) else "panel_error",
            "message": "操作超时，请核对实际状态"
            if isinstance(exc, TimeoutError)
            else str(exc),
            "retryable": uncertain and not write,
        },
    }


def overall(steps: list[dict], success: str = "completed") -> str:
    states = {s["status"] for s in steps}
    if not states or states == {success}:
        return success
    if success in states:
        return "partial_success"
    return "unknown" if "unknown" in states else "failed"


async def collect(queries: dict[str, Callable[[], Awaitable[dict | list]]]) -> dict:
    """只读子查询互相独立，区分未采集和空结果。"""
    deadline = asyncio.get_running_loop().time() + TIMEOUT

    async def fetch(name):
        try:
            async with asyncio.timeout_at(deadline):
                value = await queries[name]()
            return {"operation": name, "status": "completed"}, value
        except (PanelError, TimeoutError) as exc:
            return {"operation": name, **failure(exc)}, None

    pairs = await bounded(list(queries), fetch)
    steps = [step for step, _ in pairs]
    return {
        "status": overall(steps),
        "steps": steps,
        **{step["operation"]: data for step, data in pairs},
    }
