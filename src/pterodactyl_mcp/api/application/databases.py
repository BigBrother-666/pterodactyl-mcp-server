from ...models.application import Database
from ...models.responses import project
from ..base import Panel

_FIELDS = ("id", "server", "host", "database", "username", "remote", "max_connections")


async def listing(panel: Panel, server_id: int, page: int) -> dict:
    return project(
        await panel.request(
            "GET", f"/servers/{server_id}/databases", params={"page": page}
        ),
        _FIELDS,
    )


async def details(panel: Panel, server_id: int, database_id: int) -> dict:
    return project(
        await panel.request("GET", f"/servers/{server_id}/databases/{database_id}"),
        _FIELDS,
    )


async def create(panel: Panel, server_id: int, config: Database) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_id}/databases",
            json=config.model_dump(),
            expect_json=True,
        ),
        _FIELDS,
    )


async def reset_password(panel: Panel, server_id: int, database_id: int) -> dict:
    return await panel.request(
        "POST", f"/servers/{server_id}/databases/{database_id}/reset-password"
    )


async def delete(panel: Panel, server_id: int, database_id: int) -> dict:
    return await panel.request(
        "DELETE", f"/servers/{server_id}/databases/{database_id}"
    )
