from ...models.application_servers import Build, Create, Details, UpdateStartup
from ...models.responses import project
from ..base import Panel

_FIELDS = (
    "id",
    "uuid",
    "identifier",
    "external_id",
    "name",
    "status",
    "suspended",
    "user",
    "node",
    "allocation",
    "nest",
    "egg",
    "description",
)
_LIMITS = ("memory", "swap", "disk", "io", "cpu", "threads")


def _server(data: dict) -> dict:
    # container 包含命令和环境变量，仅展开资源配额，不直接透传嵌套对象。
    result = project(data, _FIELDS)
    attrs = data.get("attributes", {})
    for key, fields in (
        ("limits", _LIMITS),
        ("feature_limits", ("databases", "allocations", "backups")),
    ):
        if isinstance(values := attrs.get(key), dict):
            result[key] = {k: values[k] for k in fields if k in values}
    return result


async def list_servers(panel: Panel, page: int) -> dict:
    data = await panel.request("GET", "/servers", params={"page": page})
    return {
        "servers": [_server(item) for item in data["data"]],
        "pagination": {
            k: v
            for k, v in data.get("meta", {}).get("pagination", {}).items()
            if k != "links"
        },
    }


async def details(panel: Panel, server_id: int) -> dict:
    return _server(await panel.request("GET", f"/servers/{server_id}"))


async def external(panel: Panel, external_id: str) -> dict:
    return _server(await panel.request("GET", f"/servers/external/{external_id}"))


async def create(panel: Panel, config: Create) -> dict:
    return _server(
        await panel.request(
            "POST",
            "/servers",
            json=config.model_dump(exclude_unset=True),
            expect_json=True,
        )
    )


async def update_details(panel: Panel, server_id: int, config: Details) -> dict:
    return _server(
        await panel.request(
            "PATCH",
            f"/servers/{server_id}/details",
            json=config.model_dump(),
            expect_json=True,
        )
    )


async def update_build(panel: Panel, server_id: int, config: Build) -> dict:
    return _server(
        await panel.request(
            "PATCH",
            f"/servers/{server_id}/build",
            json=config.model_dump(),
            expect_json=True,
        )
    )


async def update_startup(panel: Panel, server_id: int, config: UpdateStartup) -> dict:
    return _server(
        await panel.request(
            "PATCH",
            f"/servers/{server_id}/startup",
            json=config.model_dump(),
            expect_json=True,
        )
    )


async def suspend(panel: Panel, server_id: int) -> dict:
    return await panel.request("POST", f"/servers/{server_id}/suspend")


async def unsuspend(panel: Panel, server_id: int) -> dict:
    return await panel.request("POST", f"/servers/{server_id}/unsuspend")


async def reinstall(panel: Panel, server_id: int) -> dict:
    return await panel.request("POST", f"/servers/{server_id}/reinstall")


async def delete(panel: Panel, server_id: int, *, force: bool = False) -> dict:
    suffix = "/force" if force else ""
    return await panel.request("DELETE", f"/servers/{server_id}{suffix}")
