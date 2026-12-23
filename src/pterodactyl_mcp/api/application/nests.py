from ...models.responses import project
from ..base import Panel

_FIELDS = ("id", "uuid", "name", "description")
_EGG = (*_FIELDS, "nest", "docker_image")


async def listing(panel: Panel, page: int) -> dict:
    return project(await panel.request("GET", "/nests", params={"page": page}), _FIELDS)


async def details(panel: Panel, nest_id: int) -> dict:
    return project(await panel.request("GET", f"/nests/{nest_id}"), _FIELDS)


async def eggs(panel: Panel, nest_id: int, page: int) -> dict:
    return project(
        await panel.request("GET", f"/nests/{nest_id}/eggs", params={"page": page}),
        _EGG,
    )


async def egg(panel: Panel, nest_id: int, egg_id: int) -> dict:
    return project(await panel.request("GET", f"/nests/{nest_id}/eggs/{egg_id}"), _EGG)
