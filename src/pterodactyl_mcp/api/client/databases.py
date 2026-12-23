from ...models.responses import project
from ..base import Panel


async def list_databases(panel: Panel, server_identifier: str) -> dict:
    return project(
        await panel.request("GET", f"/servers/{server_identifier}/databases"),
        ("id", "name", "username", "host", "connections_from", "max_connections"),
    )


async def create_database(
    panel: Panel, server_identifier: str, database: str, remote: str
) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_identifier}/databases",
            json={"database": database, "remote": remote},
            expect_json=True,
        ),
        ("id", "name", "username", "host", "connections_from", "max_connections"),
    )


async def rotate_database_password(
    panel: Panel, server_identifier: str, database_id: str
) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_identifier}/databases/{database_id}/rotate-password",
            expect_json=True,
        ),
        ("id", "name", "username", "host", "connections_from", "max_connections"),
    )


async def delete_database(
    panel: Panel, server_identifier: str, database_id: str
) -> dict:
    return await panel.request(
        "DELETE", f"/servers/{server_identifier}/databases/{database_id}"
    )
