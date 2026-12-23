from fastmcp import Context

from ...api.application import servers
from ...core.decorators import require_confirmation, tool_policy
from ...models.application import ExternalId, ServerId
from ...models.application_servers import (
    BuildInput,
    CreateInput,
    DetailsInput,
    StartupInput,
)
from ...models.common import Page
from ...services.application import build_snapshot, startup_snapshot


def register(mcp):

    @mcp.tool()
    @tool_policy("application.servers", "read", api="application")
    async def application_list_servers(ctx: Context, page: Page = 1, *, panel) -> dict:
        """分页列出面板管理端服务器及数字 ID。"""
        return await servers.list_servers(panel, page)

    @mcp.tool()
    @tool_policy("application.servers", "read", api="application")
    async def application_get_server(
        ctx: Context, server_id: ServerId, *, panel
    ) -> dict:
        """查询管理端服务器标识、归属、主分配及配额，排除环境变量。"""
        return await servers.details(panel, server_id)

    @mcp.tool()
    @tool_policy("application.servers", "read", api="application")
    async def application_get_server_by_external_id(
        ctx: Context, external_id: ExternalId, *, panel
    ) -> dict:
        """按外部 ID 查询管理端服务器和资源配额。"""
        return await servers.external(panel, external_id)

    @mcp.tool()
    @tool_policy(
        "application.servers", "write", api="application", snapshot=startup_snapshot
    )
    @require_confirmation(lambda p: "创建并安装上述服务器。")
    async def application_create_server(
        ctx: Context, config: CreateInput, *, panel
    ) -> dict:
        """在指定分配上创建并安装服务器，返回服务器摘要，安装可能尚未完成。"""
        return await servers.create(panel, config)

    @mcp.tool()
    @tool_policy("application.servers", "destructive", api="application")
    @require_confirmation(
        lambda p: (
            f"将服务器 {p['server_id']} 的资料和所有者替换为 {p['config']!r}，空值将清除原内容。"
        ),
        target=lambda p: str(p["server_id"]),
    )
    async def application_update_server_details(
        ctx: Context, server_id: ServerId, config: DetailsInput, *, panel
    ) -> dict:
        """替换服务器名称、所有者、描述及外部 ID，可能转移控制权。"""
        return await servers.update_details(panel, server_id, config)

    @mcp.tool()
    @tool_policy(
        "application.servers",
        "write",
        api="application",
        requires=("application_get_server",),
        snapshot=build_snapshot,
    )
    @require_confirmation(
        lambda p: (
            f"将服务器 {p['server_id']} 配额改为 {p['config']!r}，内存、交换和磁盘单位 MB，CPU 单位 %。"
        )
    )
    async def application_update_server_build(
        ctx: Context, server_id: ServerId, config: BuildInput, *, panel
    ) -> dict:
        """替换资源上限、主分配及功能配额，可能影响运行中的服务器。"""
        return await servers.update_build(panel, server_id, config)

    @mcp.tool()
    @tool_policy(
        "application.servers",
        "destructive",
        api="application",
        snapshot=startup_snapshot,
    )
    @require_confirmation(
        lambda p: f"修改服务器 {p['server_id']} 的启动配置，可能重装或执行新命令。",
        target=lambda p: str(p["server_id"]),
    )
    async def application_update_server_startup(
        ctx: Context, server_id: ServerId, config: StartupInput, *, panel
    ) -> dict:
        """替换启动命令、环境、镜像和 Egg，变更模板可能触发重装。"""
        return await servers.update_startup(panel, server_id, config)

    @mcp.tool()
    @tool_policy("application.servers", "disruptive", api="application")
    @require_confirmation(
        lambda p: f"暂停服务器 {p['server_id']}，可能立即停机并限制访问。"
    )
    async def application_suspend_server(
        ctx: Context, server_id: ServerId, *, panel
    ) -> dict:
        """暂停服务器，可能立即停机并限制访问，返回提交状态。"""
        return await servers.suspend(panel, server_id)

    @mcp.tool()
    @tool_policy("application.servers", "write", api="application")
    @require_confirmation(
        lambda p: f"解除服务器 {p['server_id']} 的暂停，恢复用户访问。"
    )
    async def application_unsuspend_server(
        ctx: Context, server_id: ServerId, *, panel
    ) -> dict:
        """解除服务器暂停，恢复用户访问，返回提交状态。"""
        return await servers.unsuspend(panel, server_id)

    @mcp.tool()
    @tool_policy("application.servers", "destructive", api="application")
    @require_confirmation(
        lambda p: f"重装服务器 {p['server_id']}，可能停机并覆盖文件。",
        target=lambda p: str(p["server_id"]),
    )
    async def application_reinstall_server(
        ctx: Context, server_id: ServerId, *, panel
    ) -> dict:
        """提交重装任务，可能停机并覆盖文件，返回提交状态。"""
        return await servers.reinstall(panel, server_id)

    @mcp.tool()
    @tool_policy("application.servers", "destructive", api="application")
    @require_confirmation(
        lambda p: f"永久删除服务器 {p['server_id']} 及其数据。",
        target=lambda p: str(p["server_id"]),
    )
    async def application_delete_server(
        ctx: Context, server_id: ServerId, *, panel
    ) -> dict:
        """永久删除服务器及其数据，返回提交状态。"""
        return await servers.delete(panel, server_id)

    @mcp.tool()
    @tool_policy("application.servers", "destructive", api="application")
    @require_confirmation(
        lambda p: (
            f"强制永久删除服务器 {p['server_id']}，即使节点清理失败也移除记录，可能遗留数据。"
        ),
        target=lambda p: str(p["server_id"]),
    )
    async def application_force_delete_server(
        ctx: Context, server_id: ServerId, *, panel
    ) -> dict:
        """强制删除服务器记录，节点清理失败时可能遗留数据。"""
        return await servers.delete(panel, server_id, force=True)
