from uuid import UUID

from ..base import Panel, PanelError


def _path(identifier: str, backup: UUID | str) -> str:
    return f"/servers/{identifier}/backups/{UUID(str(backup))}"


async def list_backups(panel: Panel, identifier: str, page: int) -> dict:
    return await panel.request(
        "GET", f"/servers/{identifier}/backups", params={"page": page}
    )


async def create(panel: Panel, identifier: str) -> dict:
    result = await panel.request(
        "POST", f"/servers/{identifier}/backups", json={}, expect_json=True
    )
    # 兼容仅返回 204 的面板。无 UUID 时不得据此推断备份成功。
    uuid = result.get("attributes", {}).get("uuid")
    return {"status": "accepted", **({"backup_uuid": uuid} if uuid else {})}


async def details(panel: Panel, identifier: str, backup: UUID | str) -> dict:
    data = await panel.request("GET", _path(identifier, backup))
    attrs = data.get("attributes", {})
    if str(attrs.get("uuid")) != str(backup):
        raise PanelError("无法核对备份 UUID")
    return attrs


async def toggle_lock(panel: Panel, identifier: str, backup: UUID) -> dict:
    data = await panel.request(
        "POST", _path(identifier, backup) + "/lock", expect_json=True
    )
    return {
        "status": "accepted",
        "is_locked": data.get("attributes", {}).get("is_locked"),
    }


async def restore(panel: Panel, identifier: str, backup: UUID, truncate: bool) -> dict:
    return await panel.request(
        "POST", _path(identifier, backup) + "/restore", json={"truncate": truncate}
    )


async def delete(panel: Panel, identifier: str, backup: UUID) -> dict:
    return await panel.request("DELETE", _path(identifier, backup))


async def download(panel: Panel, identifier: str, backup: UUID) -> dict:
    data = await panel.request("GET", _path(identifier, backup) + "/download")
    url = data.get("attributes", {}).get("url")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise PanelError("面板未返回 HTTPS 下载链接")
    return {"url": url}
