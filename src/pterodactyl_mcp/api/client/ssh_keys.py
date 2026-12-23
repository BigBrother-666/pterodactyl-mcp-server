from ...models.responses import project
from ..base import Panel


async def list_ssh_keys(
    panel: Panel,
) -> dict:
    return project(
        await panel.request("GET", "/account/ssh-keys"),
        ("name", "fingerprint", "created_at"),
    )


async def create_ssh_key(panel: Panel, name: str, public_key: str) -> dict:
    return project(
        await panel.request(
            "POST",
            "/account/ssh-keys",
            json={"name": name, "public_key": public_key},
            expect_json=True,
        ),
        ("name", "fingerprint", "created_at"),
    )


async def remove_ssh_key(panel: Panel, fingerprint: str) -> dict:
    return await panel.request(
        "POST", "/account/ssh-keys/remove", json={"fingerprint": fingerprint}
    )
