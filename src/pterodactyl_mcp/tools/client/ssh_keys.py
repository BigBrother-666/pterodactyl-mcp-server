from fastmcp import Context

from ...api.client import ssh_keys
from ...core.decorators import require_confirmation, tool_policy
from ...models.resources import Fingerprint, Label, PublicKey


def register(mcp):

    @mcp.tool()
    @tool_policy("client.ssh_keys", "sensitive")
    @require_confirmation(lambda p: "查看当前账户的 SSH 公钥名称及指纹。 ")
    async def client_list_ssh_keys(ctx: Context, *, panel) -> dict:
        """查看当前账户的 SSH 公钥名称及指纹。"""
        return await ssh_keys.list_ssh_keys(
            panel,
        )

    @mcp.tool()
    @tool_policy("client.ssh_keys", "sensitive_write")
    @require_confirmation(
        lambda p: (
            f"将 SSH 公钥添加至当前账户，可能授予服务器文件访问权限。 name={p['name']!r} public_key={p['public_key']!r}"
        )
    )
    async def client_create_ssh_key(
        ctx: Context, name: Label, public_key: PublicKey, *, panel
    ) -> dict:
        """将 SSH 公钥添加至当前账户，可能授予服务器文件访问权限。"""
        return await ssh_keys.create_ssh_key(panel, name, public_key)

    @mcp.tool()
    @tool_policy("client.ssh_keys", "sensitive_write")
    @require_confirmation(
        lambda p: (
            f"从当前账户移除对应指纹的 SSH 公钥。 fingerprint={p['fingerprint']!r}"
        )
    )
    async def client_remove_ssh_key(
        ctx: Context, fingerprint: Fingerprint, *, panel
    ) -> dict:
        """从当前账户移除对应指纹的 SSH 公钥。"""
        return await ssh_keys.remove_ssh_key(panel, fingerprint)
