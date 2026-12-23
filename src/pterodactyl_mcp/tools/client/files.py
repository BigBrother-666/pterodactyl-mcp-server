from fastmcp import Context

from ...api.client import files
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.files import (
    Lines,
    Mode,
    Name,
    Names,
    Path,
    Root,
    Source,
    Start,
    Text,
    Version,
)
from ...services.capabilities import precheck
from ...services.files import read_text, write_preview


def register(mcp):
    @mcp.tool()
    @tool_policy("client.files", "read")
    async def client_list_files(
        ctx: Context, server_identifier: Identifier, root: Root = "/", *, panel
    ) -> dict:
        """列出目录内的文件、目录及元数据，不读取文件内容。"""
        return {"files": await files.listing(panel, server_identifier, root)}

    @mcp.tool()
    @tool_policy("client.files", "sensitive", preflight=precheck("file.read-content"))
    @require_confirmation(
        lambda p: (
            f"读取服务器 {p['server_identifier']} 文件 {p['path']!r} 第 {p['start']} 行起最多 {p['lines']} 行。内容可能包含敏感信息。"
        )
    )
    async def client_read_file(
        ctx: Context,
        server_identifier: Identifier,
        path: Path,
        start: Start = 1,
        lines: Lines = 100,
        *,
        panel,
    ) -> dict:
        """读取 UTF-8 文本前 64 KiB 内的指定行。version 为空表示未读取完整文件。"""
        return await read_text(panel, server_identifier, path, start, lines)

    @mcp.tool()
    @tool_policy(
        "client.files",
        "write",
        preflight=precheck("file.update"),
        snapshot=write_preview,
    )
    @require_confirmation(
        lambda p: (
            f"服务器 {p['server_identifier']} 创建或覆盖 {p['path']!r}，原内容会丢失。完整新内容（转义显示） {p['content']!r}"
        )
    )
    async def client_write_file(
        ctx: Context,
        server_identifier: Identifier,
        path: Path,
        content: Text,
        expected_version: Version = None,
        *,
        panel,
    ) -> dict:
        """完整写入小型文本文件。提供 expected_version 可阻止覆盖已变化的内容。"""
        return await files.write(panel, server_identifier, path, content)

    @mcp.tool()
    @tool_policy("client.files", "write", preflight=precheck("file.create"))
    @require_confirmation(
        lambda p: (
            f"在 {p['server_identifier']} 目录 {p['root']!r} 下新建目录 {p['name']!r}"
        )
    )
    async def client_create_folder(
        ctx: Context, server_identifier: Identifier, root: Root, name: Name, *, panel
    ) -> dict:
        """在指定目录下新建子目录。"""
        return await files.create_folder(panel, server_identifier, root, name)

    @mcp.tool()
    @tool_policy("client.files", "write", preflight=precheck("file.create"))
    @require_confirmation(
        lambda p: f"在 {p['server_identifier']} 创建文件 {p['path']!r} 的副本"
    )
    async def client_copy_file(
        ctx: Context, server_identifier: Identifier, path: Path, *, panel
    ) -> dict:
        """在同一服务器内复制文件，由面板生成副本名。"""
        return await files.copy(panel, server_identifier, path)

    @mcp.tool()
    @tool_policy("client.files", "write", preflight=precheck("file.update"))
    @require_confirmation(
        lambda p: (
            f"在 {p['server_identifier']} 目录 {p['root']!r} 将 {p['name']!r} 重命名为 {p['new_name']!r}"
        )
    )
    async def client_rename_file(
        ctx: Context,
        server_identifier: Identifier,
        root: Root,
        name: Name,
        new_name: Name,
        *,
        panel,
    ) -> dict:
        """在同一目录中将 name 重命名为 new_name。"""
        return await files.rename(panel, server_identifier, root, name, new_name)

    @mcp.tool()
    @tool_policy("client.files", "write", preflight=precheck("file.update"))
    @require_confirmation(
        lambda p: (
            f"在 {p['server_identifier']} 目录 {p['root']!r} 将 {p['names']!r} 的权限设为 {p['mode']}"
        )
    )
    async def client_chmod_files(
        ctx: Context,
        server_identifier: Identifier,
        root: Root,
        names: Names,
        mode: Mode,
        *,
        panel,
    ) -> dict:
        """批量设置指定文件或目录的 Unix 权限。"""
        return await files.chmod(panel, server_identifier, root, names, mode)

    @mcp.tool()
    @tool_policy("client.files", "destructive", preflight=precheck("file.delete"))
    @require_confirmation(
        lambda p: (
            f"永久删除服务器 {p['server_identifier']} 目录 {p['root']!r} 中的 {p['names']!r}，包括所有子目录内容。"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_delete_files(
        ctx: Context, server_identifier: Identifier, root: Root, names: Names, *, panel
    ) -> dict:
        """永久删除指定文件及目录，目录内容会一并删除。"""
        return await files.delete(panel, server_identifier, root, names)

    @mcp.tool()
    @tool_policy("client.files", "write", preflight=precheck("file.archive"))
    @require_confirmation(
        lambda p: (
            f"压缩 {p['server_identifier']} 目录 {p['root']!r} 下的 {p['names']!r}"
        )
    )
    async def client_compress_files(
        ctx: Context, server_identifier: Identifier, root: Root, names: Names, *, panel
    ) -> dict:
        """压缩文件或目录并返回生成的归档信息。"""
        return await files.compress(panel, server_identifier, root, names)

    @mcp.tool()
    @tool_policy("client.files", "write", preflight=precheck("file.archive"))
    @require_confirmation(
        lambda p: (
            f"在 {p['server_identifier']} 目录 {p['root']!r} 解压 {p['name']!r}，可能覆盖同名文件。"
        )
    )
    async def client_decompress_file(
        ctx: Context, server_identifier: Identifier, root: Root, name: Name, *, panel
    ) -> dict:
        """解压指定归档，可能覆盖目标目录中同名文件。"""
        return await files.decompress(panel, server_identifier, root, name)

    @mcp.tool()
    @tool_policy("client.files", "write", preflight=precheck("file.create"))
    @require_confirmation(
        lambda p: (
            f"由服务器 {p['server_identifier']} 从 {p['url']} 拉取文件到 {p['root']!r}，保存为 {p['name']!r}。"
        )
    )
    async def client_pull_file(
        ctx: Context,
        server_identifier: Identifier,
        root: Root,
        name: Name,
        url: Source,
        *,
        panel,
    ) -> dict:
        """请求翼龙节点从公开 HTTPS 地址拉取文件，返回请求提交状态。"""
        return await files.pull(panel, server_identifier, root, name, str(url))

    @mcp.tool()
    @tool_policy("client.files", "sensitive", preflight=precheck("file.read-content"))
    @require_confirmation(
        lambda p: (
            f"向当前客户端提供 {p['server_identifier']} 文件 {p['path']!r} 的临时下载链接。"
        )
    )
    async def client_download_file(
        ctx: Context, server_identifier: Identifier, path: Path, *, panel
    ) -> dict:
        """获取文件的临时签名下载链接，请勿转发。"""
        return await files.transfer(panel, server_identifier, path)

    @mcp.tool()
    @tool_policy("client.files", "sensitive_write", preflight=precheck("file.create"))
    @require_confirmation(
        lambda p: (
            f"向当前客户端提供服务器 {p['server_identifier']} 的临时上传链接，获得链接者可写入文件。"
        )
    )
    async def client_upload_file(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """获取临时上传链接，实际上传由客户端完成。"""
        return await files.transfer(panel, server_identifier)
