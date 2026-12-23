from ...models.responses import project
from ..base import Panel


async def list_api_keys(
    panel: Panel,
) -> dict:
    return project(
        await panel.request("GET", "/account/api-keys"),
        ("identifier", "description", "created_at", "last_used_at"),
    )


async def revoke(panel: Panel, identifier: str) -> dict:
    return await panel.request("DELETE", f"/account/api-keys/{identifier}")
