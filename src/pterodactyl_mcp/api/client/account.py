from ...models.responses import project
from ..base import Panel


async def get_account(
    panel: Panel,
) -> dict:
    return project(
        await panel.request("GET", "/account"), ("id", "username", "admin", "language")
    )


async def account_activity(panel: Panel, page: int) -> dict:
    return project(
        await panel.request("GET", "/account/activity", params={"page": page}),
        ("id", "event", "timestamp", "is_api"),
    )


async def show_permissions(
    panel: Panel,
) -> dict:
    return await panel.request("GET", "/permissions")
