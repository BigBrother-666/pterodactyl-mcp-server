from uuid import UUID

from ...models.responses import project
from ..base import Panel


async def list_subusers(panel: Panel, server_identifier: str) -> dict:
    return project(
        await panel.request("GET", f"/servers/{server_identifier}/users"),
        ("uuid", "username", "email", "permissions", "created_at"),
    )


async def get_subuser(panel: Panel, server_identifier: str, user_uuid: UUID) -> dict:
    return project(
        await panel.request("GET", f"/servers/{server_identifier}/users/{user_uuid}"),
        ("uuid", "username", "email", "permissions", "created_at"),
    )


async def create_subuser(
    panel: Panel, server_identifier: str, email: str, permissions: list[str]
) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_identifier}/users",
            json={"email": email, "permissions": permissions},
            expect_json=True,
        ),
        ("uuid", "username", "email", "permissions", "created_at"),
    )


async def update_subuser(
    panel: Panel, server_identifier: str, user_uuid: UUID, permissions: list[str]
) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_identifier}/users/{user_uuid}",
            json={"permissions": permissions},
            expect_json=True,
        ),
        ("uuid", "username", "email", "permissions", "created_at"),
    )


async def delete_subuser(panel: Panel, server_identifier: str, user_uuid: UUID) -> dict:
    return await panel.request(
        "DELETE", f"/servers/{server_identifier}/users/{user_uuid}"
    )
