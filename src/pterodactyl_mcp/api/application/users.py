from ...models.application import User
from ...models.responses import project
from ..base import Panel

_FIELDS = (
    "id",
    "uuid",
    "external_id",
    "username",
    "first_name",
    "last_name",
    "email",
    "language",
    "root_admin",
)
_SUMMARY = ("id", "uuid", "username")


async def listing(panel: Panel, page: int) -> dict:
    return project(await panel.request("GET", "/users", params={"page": page}), _FIELDS)


async def details(panel: Panel, user_id: int) -> dict:
    return project(await panel.request("GET", f"/users/{user_id}"), _FIELDS)


async def external(panel: Panel, external_id: str) -> dict:
    return project(
        await panel.request("GET", f"/users/external/{external_id}"), _FIELDS
    )


async def create(panel: Panel, config: User) -> dict:
    return project(
        await panel.request(
            "POST",
            "/users",
            json=config.model_dump(exclude_none=True),
            expect_json=True,
        ),
        _SUMMARY,
    )


async def update(panel: Panel, user_id: int, config: User) -> dict:
    return project(
        await panel.request(
            "PATCH",
            f"/users/{user_id}",
            json=config.model_dump(exclude_none=True),
            expect_json=True,
        ),
        _SUMMARY,
    )


async def delete(panel: Panel, user_id: int) -> dict:
    return await panel.request("DELETE", f"/users/{user_id}")
