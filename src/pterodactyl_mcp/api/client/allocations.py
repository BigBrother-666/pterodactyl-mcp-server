from ...models.responses import project
from ..base import Panel


async def list_allocations(panel: Panel, server_identifier: str) -> dict:
    return project(
        await panel.request("GET", f"/servers/{server_identifier}/network/allocations"),
        ("id", "ip", "ip_alias", "port", "notes", "is_default"),
    )


async def assign_allocation(panel: Panel, server_identifier: str) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_identifier}/network/allocations",
            expect_json=True,
        ),
        ("id", "ip", "ip_alias", "port", "notes", "is_default"),
    )


async def set_allocation_note(
    panel: Panel, server_identifier: str, allocation_id: int, notes: str
) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_identifier}/network/allocations/{allocation_id}",
            json={"notes": notes},
            expect_json=True,
        ),
        ("id", "ip", "ip_alias", "port", "notes", "is_default"),
    )


async def set_primary_allocation(
    panel: Panel, server_identifier: str, allocation_id: int
) -> dict:
    return project(
        await panel.request(
            "POST",
            f"/servers/{server_identifier}/network/allocations/{allocation_id}/primary",
            expect_json=True,
        ),
        ("id", "ip", "ip_alias", "port", "notes", "is_default"),
    )


async def unassign_allocation(
    panel: Panel, server_identifier: str, allocation_id: int
) -> dict:
    return await panel.request(
        "DELETE", f"/servers/{server_identifier}/network/allocations/{allocation_id}"
    )
