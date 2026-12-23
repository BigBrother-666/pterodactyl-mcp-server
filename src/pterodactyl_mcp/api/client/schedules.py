from ...models.responses import project
from ...models.schedules import Schedule, Task
from ..base import Panel


def _path(server: str, schedule: int | None = None) -> str:
    root = f"/servers/{server}/schedules"
    return root if schedule is None else f"{root}/{schedule}"


async def listing(panel: Panel, server: str) -> dict:
    data = await panel.request("GET", _path(server))
    return project(
        data,
        (
            "id",
            "name",
            "cron",
            "is_active",
            "is_processing",
            "last_run_at",
            "next_run_at",
        ),
    )


async def details(panel: Panel, server: str, schedule: int) -> dict:
    return (await panel.request("GET", _path(server, schedule)))["attributes"]


async def save(
    panel: Panel, server: str, config: Schedule, schedule: int | None = None
) -> dict:
    result = await panel.request(
        "POST", _path(server, schedule), json=config.model_dump(), expect_json=True
    )
    return project(result, ("id", "name", "cron", "is_active"))


async def execute(panel: Panel, server: str, schedule: int) -> dict:
    return await panel.request("POST", _path(server, schedule) + "/execute")


async def delete(panel: Panel, server: str, schedule: int) -> dict:
    return await panel.request("DELETE", _path(server, schedule))


async def save_task(
    panel: Panel, server: str, schedule: int, task: Task, task_id: int | None = None
) -> dict:
    path = _path(server, schedule) + "/tasks"
    if task_id is not None:
        path += f"/{task_id}"
    result = await panel.request("POST", path, json=task.model_dump(), expect_json=True)
    return project(result, ("id", "action", "time_offset", "sequence_id"))


async def delete_task(panel: Panel, server: str, schedule: int, task_id: int) -> dict:
    return await panel.request("DELETE", _path(server, schedule) + f"/tasks/{task_id}")
