from ...models.application import Allocations
from ...models.responses import project
from ..base import Panel


async def listing(panel: Panel, node_id: int, page: int) -> dict:
    return project(
        await panel.request(
            "GET", f"/nodes/{node_id}/allocations", params={"page": page}
        ),
        ("id", "ip", "alias", "port", "assigned"),
    )


async def create(panel: Panel, node_id: int, config: Allocations) -> dict:
    # 接口使用字符串端口，工具输入限制为单独的数字端口。
    data = {"ip": str(config.ip), "ports": [str(port) for port in config.ports]}
    return await panel.request("POST", f"/nodes/{node_id}/allocations", json=data)


async def delete(panel: Panel, node_id: int, allocation_id: int) -> dict:
    return await panel.request(
        "DELETE", f"/nodes/{node_id}/allocations/{allocation_id}"
    )
