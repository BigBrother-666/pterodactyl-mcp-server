from ..base import Panel, PanelError


def _path(identifier: str, action: str) -> str:
    return f"/servers/{identifier}/files/{action}"


async def listing(panel: Panel, identifier: str, directory: str) -> list[dict]:
    result = await panel.request(
        "GET", _path(identifier, "list"), params={"directory": directory}
    )
    if not isinstance(result.get("data"), list):
        raise PanelError("面板未返回目录清单")
    return [entry["attributes"] for entry in result["data"]]


async def contents(
    panel: Panel, identifier: str, path: str, limit: int
) -> tuple[bytes, bool]:
    return await panel.read_bytes(
        _path(identifier, "contents"), params={"file": path}, limit=limit
    )


async def write(panel: Panel, identifier: str, path: str, content: str) -> dict:
    return await panel.request(
        "POST",
        _path(identifier, "write"),
        params={"file": path},
        content=content.encode(),
        headers={"Content-Type": "text/plain; charset=utf-8"},
    )


async def create_folder(panel: Panel, identifier: str, root: str, name: str) -> dict:
    return await panel.request(
        "POST", _path(identifier, "create-folder"), json={"root": root, "name": name}
    )


async def copy(panel: Panel, identifier: str, path: str) -> dict:
    return await panel.request(
        "POST", _path(identifier, "copy"), json={"location": path}
    )


async def rename(
    panel: Panel, identifier: str, root: str, name: str, new_name: str
) -> dict:
    return await panel.request(
        "PUT",
        _path(identifier, "rename"),
        json={"root": root, "files": [{"from": name, "to": new_name}]},
    )


async def chmod(
    panel: Panel, identifier: str, root: str, names: list[str], mode: str
) -> dict:
    return await panel.request(
        "POST",
        _path(identifier, "chmod"),
        json={"root": root, "files": [{"file": n, "mode": int(mode)} for n in names]},
    )


async def delete(panel: Panel, identifier: str, root: str, names: list[str]) -> dict:
    return await panel.request(
        "POST", _path(identifier, "delete"), json={"root": root, "files": names}
    )


async def compress(panel: Panel, identifier: str, root: str, names: list[str]) -> dict:
    return await panel.request(
        "POST",
        _path(identifier, "compress"),
        json={"root": root, "files": names},
        expect_json=True,
    )


async def decompress(panel: Panel, identifier: str, root: str, name: str) -> dict:
    return await panel.request(
        "POST", _path(identifier, "decompress"), json={"root": root, "file": name}
    )


async def pull(panel: Panel, identifier: str, root: str, name: str, url: str) -> dict:
    return await panel.request(
        "POST",
        _path(identifier, "pull"),
        json={"directory": root, "filename": name, "url": url},
    )


async def transfer(panel: Panel, identifier: str, path: str | None = None) -> dict:
    """只返回面板签名的地址，不向 Wings 转发面板密钥。"""
    action = "download" if path else "upload"
    data = await panel.request(
        "GET", _path(identifier, action), params={"file": path} if path else {}
    )
    url = data.get("attributes", {}).get("url")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise PanelError("面板未返回 HTTPS 传输链接")
    return {"url": url}
