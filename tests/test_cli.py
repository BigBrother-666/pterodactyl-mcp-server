"""离线验证管理命令与服务注册使用相同策略。"""

import subprocess
import sys
from pathlib import Path

import httpx
import pytest

from pterodactyl_mcp import cli
from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.server import create_server

ROOT = Path(__file__).resolve().parents[1]


def test_list_and_validate(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PTERODACTYL_BASE_URL", raising=False)
    cli.main(["config", "validate"])
    assert "启用 100" in capsys.readouterr().out
    path = ROOT / "config.example.toml"
    cli.main(["tools", "list", "--config", str(path), "--module", "client.backups"])
    assert not capsys.readouterr().out
    cli.main(
        [
            "tools",
            "list",
            "--config",
            str(path),
            "--disabled",
            "--module",
            "composite.maintenance",
        ]
    )
    result = capsys.readouterr().out
    assert (
        "backup_and_restart" in result
        and "依赖不可用" in result
        and "client_create_backup" in result
    )
    assert "restart_and_wait" not in result
    cli.main(["tools", "list", "--defaults", "--module", "client.backups"])
    assert "client_get_backup" in capsys.readouterr().out


@pytest.mark.parametrize(
    "contents",
    [
        None,
        "[security",
        'security.read_only="test-secret"',
        'tools.filter.allow=["no_match"]',
    ],
)
def test_bad_configuration(tmp_path, capsys, contents):
    path = tmp_path / "policy.toml"
    if contents:
        path.write_text(contents)
    with pytest.raises(SystemExit) as exc:
        cli.main(["config", "validate", "--config", str(path)])
    assert exc.value.code == 2
    error = capsys.readouterr().err
    assert "test-secret" not in error
    if contents and "read_only" in contents:
        assert "security.read_only" in error


def test_export(tmp_path):
    output = tmp_path / "tools.md"
    cli.main(
        [
            "tools",
            "export",
            "--defaults",
            "--format",
            "markdown",
            "--output",
            str(output),
        ]
    )
    assert output.read_bytes() == (ROOT / "docs/tool-catalog.md").read_bytes()


def test_offline_audit():
    subprocess.run([sys.executable, str(ROOT / "scripts/audit-api.py")], check=True)


async def test_health(serve_mcp):
    def unexpected(req):
        pytest.fail("健康检查不应访问面板")

    app = create_server(
        "https://panel.test", Settings(), httpx.MockTransport(unexpected)
    ).http_app()
    async with serve_mcp(app) as endpoint, httpx.AsyncClient(trust_env=False) as client:
        res = await client.get(endpoint.removesuffix("/mcp") + "/health")
        assert res.status_code == 200 and res.text == "ok"
