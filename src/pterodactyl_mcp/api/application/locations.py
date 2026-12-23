from ...models.application import Location
from ...models.responses import project
from ..base import Panel

_FIELDS = ("id", "short", "long")


async def listing(panel: Panel, page: int) -> dict:
    return project(
        await panel.request("GET", "/locations", params={"page": page}), _FIELDS
    )


async def details(panel: Panel, location_id: int) -> dict:
    return project(await panel.request("GET", f"/locations/{location_id}"), _FIELDS)


async def create(panel: Panel, config: Location) -> dict:
    return project(
        await panel.request(
            "POST", "/locations", json=config.model_dump(), expect_json=True
        ),
        _FIELDS,
    )


async def update(panel: Panel, location_id: int, config: Location) -> dict:
    return project(
        await panel.request(
            "PATCH",
            f"/locations/{location_id}",
            json=config.model_dump(),
            expect_json=True,
        ),
        _FIELDS,
    )


async def delete(panel: Panel, location_id: int) -> dict:
    return await panel.request("DELETE", f"/locations/{location_id}")
