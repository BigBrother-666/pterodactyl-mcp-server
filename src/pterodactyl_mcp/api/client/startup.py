from ...models.responses import project
from ..base import Panel


async def list_variables(panel: Panel, server_identifier: str) -> dict:
    return project(
        await panel.request("GET", f"/servers/{server_identifier}/startup"),
        ("name", "env_variable", "is_editable", "rules"),
    )


async def update_variable(
    panel: Panel, server_identifier: str, key: str, value: str
) -> dict:
    return project(
        await panel.request(
            "PUT",
            f"/servers/{server_identifier}/startup/variable",
            json={"key": key, "value": value},
            expect_json=True,
        ),
        ("name", "env_variable", "is_editable", "rules"),
    )
