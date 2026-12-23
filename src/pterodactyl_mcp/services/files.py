import codecs
from hashlib import sha256
from posixpath import split

from ..api.base import Panel, PanelError
from ..api.client import files

MAX_BYTES = 65536


async def read_text(
    panel: Panel, identifier: str, path: str, start: int, lines: int
) -> dict:
    raw, cut = await files.contents(panel, identifier, path, MAX_BYTES)
    try:
        # 截断处可能只有半个 UTF-8 字符。
        text = codecs.getincrementaldecoder("utf-8")().decode(raw, final=not cut)
    except UnicodeDecodeError:
        raise PanelError("仅支持 UTF-8 文本") from None
    if "\x00" in text:
        raise PanelError("不支持二进制文件")
    rows = text.splitlines(keepends=True)
    end = start - 1 + lines
    return {
        "content": "".join(rows[start - 1 : end]),
        "truncated": cut or len(rows) > end or start > 1,
        "version": None if cut else sha256(raw).hexdigest(),
    }


async def write_preview(panel: Panel, params: dict) -> str:
    """先查父目录，避免把读取失败误判成可创建的新文件。"""
    identifier = params["server_identifier"]
    path = params["path"]
    root, name = split(path)
    entries = await files.listing(panel, identifier, root)
    item = next((entry for entry in entries if entry["name"] == name), None)
    version = "missing"
    before = 0
    if item is not None:
        if item.get("is_symlink") or not item.get("is_file"):
            raise PanelError("拒绝覆盖目录或符号链接")
        raw, cut = await files.contents(panel, identifier, path, MAX_BYTES)
        if cut:
            raise PanelError("原文件超过 64 KiB，无法安全核对版本")
        version = sha256(raw).hexdigest()
        before = len(raw)
    if params.get("expected_version") not in (None, version):
        raise PanelError("文件版本不匹配，请重新读取后再修改")
    new = params["content"].encode()
    return f"原版本 {version}，大小 {before} → {len(new)} 字节。"
