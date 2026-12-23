from ..base import Panel


async def rename_server(panel: Panel, server_identifier: str, name: str) -> dict:
    return await panel.request(
        "POST", f"/servers/{server_identifier}/settings/rename", json={"name": name}
    )


async def reinstall_server(panel: Panel, server_identifier: str) -> dict:
    return await panel.request(
        "POST", f"/servers/{server_identifier}/settings/reinstall"
    )


async def update_docker_image(panel: Panel, server_identifier: str, image: str) -> dict:
    return await panel.request(
        "PUT",
        f"/servers/{server_identifier}/settings/docker-image",
        json={"docker_image": image},
    )
