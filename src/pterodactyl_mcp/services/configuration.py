"""仅比较可公开的配置，空列表和未能读取的配置须区分。"""

from ..api.base import Panel, PanelError
from ..api.client import allocations, servers, startup
from .operations import collect


async def _limits(panel: Panel, identifier: str) -> dict:
    server = await servers.details(panel, identifier)
    if not all(key in server for key in ("limits", "feature_limits")):
        raise PanelError("服务器配额信息不完整")
    return {key: server[key] for key in ("limits", "feature_limits")}


async def _network(panel: Panel, identifier: str) -> list:
    result = await allocations.list_allocations(panel, identifier)
    if "data" not in result:
        raise PanelError("缺少网络分配列表")
    if any(
        not isinstance(item.get("ip"), str)
        or not isinstance(item.get("port"), int)
        or not isinstance(item.get("is_default"), bool)
        for item in result["data"]
    ):
        raise PanelError("网络分配信息不完整")
    # 排除记录 ID、别名与备注，按地址和端口排序，以免顺序变化造成误报。
    rows = [
        {key: item.get(key) for key in ("ip", "port", "is_default")}
        for item in result["data"]
    ]
    return sorted(rows, key=lambda item: (str(item["ip"]), str(item["port"])))


async def _variables(panel: Panel, identifier: str) -> dict:
    result = await startup.list_variables(panel, identifier)
    if "data" not in result:
        raise PanelError("缺少启动变量列表")
    if any(
        not isinstance(item.get("env_variable"), str)
        or not isinstance(item.get("is_editable"), bool)
        for item in result["data"]
    ):
        raise PanelError("启动变量定义不完整")
    return {item["env_variable"]: item["is_editable"] for item in result["data"]}


def _queries(panel, identifier):
    return {
        "quotas": lambda: _limits(panel, identifier),
        "allocations": lambda: _network(panel, identifier),
        "variables": lambda: _variables(panel, identifier),
    }


async def configuration(panel: Panel, identifier: str) -> dict:
    return {
        "server_identifier": identifier,
        **await collect(_queries(panel, identifier)),
    }


async def compare(panel: Panel, left: str, right: str) -> dict:
    if left.lower() == right.lower():
        raise PanelError("请选择两台不同的服务器")
    queries = _queries(panel, left)
    result = await collect(
        {
            **{f"left.{k}": v for k, v in queries.items()},
            **{f"right.{k}": v for k, v in _queries(panel, right).items()},
        }
    )
    differences = {}
    unavailable = []
    for key in queries:
        a, b = result[f"left.{key}"], result[f"right.{key}"]
        if a is None or b is None:
            unavailable.append(key)
        elif a != b:
            differences[key] = {"left": a, "right": b}
    return {
        "left": left,
        "right": right,
        "status": result["status"],
        "steps": result["steps"],
        "differences": differences,
        "unavailable": unavailable,
        "equal": False if differences else None if unavailable else True,
    }
