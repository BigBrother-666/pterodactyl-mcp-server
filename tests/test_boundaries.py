"""保护架构文档要求的单向依赖及离线复用能力。"""

import subprocess
import sys

import httpx
import pytest
from pydantic import SecretStr

from pterodactyl_mcp.api.base import Panel, PanelError
from pterodactyl_mcp.api.client.backups import list_backups
from pterodactyl_mcp.services.backups import create_backup
from pterodactyl_mcp.services.overview import server_overview


def test_offline_imports():
    # 独立解释器防止 pytest 预加载 FastMCP 掩盖跨层导入。
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
import pterodactyl_mcp.registry
import pterodactyl_mcp.models.common
import pterodactyl_mcp.models.servers
assert "httpx" not in sys.modules
import pterodactyl_mcp.api.application.servers
import pterodactyl_mcp.services.backups
import pterodactyl_mcp.services.overview
assert "fastmcp" not in sys.modules
assert "pterodactyl_mcp.tools" not in sys.modules
""",
        ],
        check=True,
    )


@pytest.mark.parametrize("limit", [0, 2])
async def test_services(limit):
    requests = []

    def handle(req):
        requests.append((req.method, req.url.path))
        if req.method == "POST":
            return httpx.Response(204)
        if req.url.path.endswith("/resources"):
            return httpx.Response(
                200, json={"attributes": {"current_state": "running"}}
            )
        if req.url.path.endswith("/backups"):
            return httpx.Response(200, json={"data": []})
        return httpx.Response(
            200,
            json={
                "attributes": {
                    "name": "test",
                    "feature_limits": {"backups": limit},
                    "environment": {"private": "hidden"},
                }
            },
        )

    async with httpx.AsyncClient(
        base_url="https://panel.test", transport=httpx.MockTransport(handle)
    ) as http:
        panel = Panel(http, "client", SecretStr("test"))
        overview = await server_overview(panel, "1234abcd")
        assert overview == {
            "server": {"name": "test", "feature_limits": {"backups": limit}},
            "resources": {"current_state": "running"},
        }
        assert await list_backups(panel, "1234abcd", 1) == {"data": []}
        if limit:
            assert await create_backup(panel, "1234abcd") == {"status": "accepted"}
        else:
            with pytest.raises(PanelError, match="配额为零"):
                await create_backup(panel, "1234abcd")
        writes = [path for method, path in requests if method == "POST"]
        assert writes == (["/api/client/servers/1234abcd/backups"] if limit else [])


async def test_changed_target_stops_restart():
    from pterodactyl_mcp.services.backups import backup_and_restart

    backup = "904df120-a66f-4375-a4ae-40eedbeae630"
    targets = iter(["original", "replacement"])

    def handle(req):
        assert not req.url.path.endswith("/power")
        if "/backups" in req.url.path:
            return httpx.Response(
                200,
                json={
                    "attributes": {
                        "uuid": backup,
                        "completed_at": "now",
                        "is_successful": True,
                    }
                },
            )
        return httpx.Response(200, json={"attributes": {"uuid": next(targets)}})

    async with httpx.AsyncClient(
        base_url="https://panel.test", transport=httpx.MockTransport(handle)
    ) as http:
        result = await backup_and_restart(
            Panel(http, "client", SecretStr("test")), "1234abcd", 1
        )
        assert result["status"] == "partial_success"
        assert "身份发生变化" in result["error"]
