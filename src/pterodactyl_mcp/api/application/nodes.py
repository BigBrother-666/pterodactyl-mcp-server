from ...models.application import Node, NodeUpdate
from ...models.responses import project
from ..base import Panel

_FIELDS = (
    "id",
    "uuid",
    "public",
    "name",
    "location_id",
    "fqdn",
    "scheme",
    "behind_proxy",
    "maintenance_mode",
    "memory",
    "memory_overallocate",
    "disk",
    "disk_overallocate",
    "upload_size",
    "daemon_sftp",
    "daemon_listen",
    "daemon_base",
)


async def listing(panel: Panel, page: int) -> dict:
    return project(await panel.request("GET", "/nodes", params={"page": page}), _FIELDS)


async def deployable(
    panel: Panel, memory: int, disk: int, location_ids: list[int] | None, page: int
) -> dict:
    params = {"memory": memory, "disk": disk, "page": page}
    if location_ids:
        params["location_ids[]"] = location_ids
    return project(
        await panel.request("GET", "/nodes/deployable", params=params), _FIELDS
    )


async def details(panel: Panel, node_id: int) -> dict:
    return project(await panel.request("GET", f"/nodes/{node_id}"), _FIELDS)


async def configuration(panel: Panel, node_id: int) -> dict:
    # Wings 配置是裸 JSON，包含守护进程凭据、证书和私钥路径，禁止整块返回。
    config = await panel.request("GET", f"/nodes/{node_id}/configuration")
    api = config.get("api", {})
    return {
        "uuid": config.get("uuid"),
        "debug": config.get("debug"),
        "api_port": api.get("port"),
        "ssl_enabled": api.get("ssl", {}).get("enabled"),
        "upload_limit": api.get("upload_limit"),
        "sftp_port": config.get("system", {}).get("sftp", {}).get("bind_port"),
    }


async def create(panel: Panel, config: Node) -> dict:
    return project(
        await panel.request(
            "POST",
            "/nodes",
            json=config.model_dump(exclude_none=True),
            expect_json=True,
        ),
        _FIELDS,
    )


async def update(panel: Panel, node_id: int, config: NodeUpdate) -> dict:
    return project(
        await panel.request(
            "PATCH",
            f"/nodes/{node_id}",
            json=config.model_dump(exclude_none=True),
            expect_json=True,
        ),
        _FIELDS,
    )


async def delete(panel: Panel, node_id: int) -> dict:
    return await panel.request("DELETE", f"/nodes/{node_id}")
