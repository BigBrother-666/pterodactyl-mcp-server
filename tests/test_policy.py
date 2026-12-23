import pytest

from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.registry import Registry
from pterodactyl_mcp.registry.modules import register


def select(**config):
    registry = Registry(Settings.model_validate(config))
    register(registry)
    return registry.select()


def test_read_only():
    enabled = select(security={"read_only": True, "elicitation_enabled": False})
    assert "client_list_backups" in enabled
    assert not enabled.intersection(
        {"client_create_backup", "client_server_power", "client_send_command"}
    )


def test_dependencies():
    assert "get_server_overview" not in select(
        tools={"filter": {"deny": ["client_get_*"]}}
    )
    assert select(tools={"filter": {"allow": ["*list*"], "deny": ["client_*"]}}) == {
        "application_list_servers",
        "application_list_allocations",
        "application_list_databases",
        "application_list_deployable_nodes",
        "application_list_eggs",
        "application_list_locations",
        "application_list_nests",
        "application_list_nodes",
    }


@pytest.mark.parametrize(
    "config",
    [
        {"security": {"elicitation_enabled": "false"}},
        {"tools": {"filter": {"deny": ["typo"]}}},
        {"tools": {"client": {"backup": False}}},
    ],
)
def test_invalid(config):
    with pytest.raises(ValueError):
        select(**config)


def test_dependency_order_and_cycle():
    from graphlib import CycleError

    from pterodactyl_mcp.core.decorators import tool_policy

    registry = Registry(Settings())

    @registry.tool()
    @tool_policy("composite.overview", "read", requires=("base",))
    def overview():
        pass

    with pytest.raises(ValueError, match="缺少依赖"):
        registry.select()

    @registry.tool()
    @tool_policy("client.servers", "read")
    def base():
        pass

    assert registry.select() == {"base", "overview"}
    tool_policy("client.servers", "read", requires=("overview",))(base)
    with pytest.raises(CycleError):
        registry.select()


def test_maintenance_policy():
    assert "backup_and_restart" in select()
    assert "client_download_backup" not in select()
    for config in [
        {"options": {"client_server_power": {"allowed_signals": ["stop"]}}},
        {"filter": {"deny": ["client_get_backup"]}},
        {"client": {"backups": False}},
    ]:
        assert "backup_and_restart" not in select(tools=config)
    assert not {
        "client_restore_backup",
        "client_delete_backup",
        "backup_and_restart",
    } & select(security={"read_only": True})


def test_metadata_contract():
    from inspect import Parameter, signature
    from typing import get_args

    registry = Registry(Settings())
    register(registry)
    for name, fn in registry.functions.items():
        assert fn.__doc__ and fn.policy.risk, name
        sig = signature(fn)
        assert sig.return_annotation is not Parameter.empty, name
        for param in sig.parameters.values():
            if param.name not in {"ctx", "panel", "plan"}:
                assert any(
                    getattr(v, "description", None) for v in get_args(param.annotation)
                ), (name, param.name)


def test_application_permissions():
    readonly = select(security={"read_only": True, "elicitation_enabled": False})
    assert "application_list_nodes" in readonly and "map_server_identifier" in readonly
    assert not any(
        name.startswith(
            (
                "application_create",
                "application_update",
                "application_delete",
                "application_force",
                "application_reset",
                "application_suspend",
                "application_unsuspend",
                "application_reinstall",
            )
        )
        for name in readonly
    )
    for tools in (
        {"application": {"servers": False}},
        {"client": {"servers": False}},
        {"filter": {"deny": ["application_get_server"]}},
        {"filter": {"deny": ["client_get_server"]}},
    ):
        assert "map_server_identifier" not in select(tools=tools)
    assert "application_update_server_build" not in select(
        tools={"filter": {"deny": ["application_get_server"]}}
    )
    filtered = select(tools={"filter": {"deny": ["application_force_delete_server"]}})
    assert (
        "application_delete_server" in filtered
        and "application_force_delete_server" not in filtered
    )


@pytest.mark.parametrize(
    ("denied", "dependent"),
    [
        ("client_list_servers", {"search_server", "list_servers_with_status"}),
        (
            "client_get_resources",
            {"diagnose_server", "list_servers_with_status", "restart_and_wait"},
        ),
        (
            "client_list_allocations",
            {"get_server_configuration", "compare_server_configuration"},
        ),
        (
            "client_list_variables",
            {"get_server_configuration", "compare_server_configuration"},
        ),
        ("client_write_file", {"update_config_and_restart"}),
        ("client_list_files", {"update_config_and_restart"}),
        (
            "client_server_power",
            {
                "backup_and_restart",
                "update_config_and_restart",
                "restart_and_wait",
                "batch_server_power",
            },
        ),
    ],
)
def test_composite_dependencies(denied, dependent):
    assert dependent <= select()
    assert not dependent & select(tools={"filter": {"deny": [denied]}})


def test_composite_modules():
    assert not {
        "get_server_configuration",
        "compare_server_configuration",
        "batch_server_power",
    } & select(tools={"composite": {"batch": False, "configuration": False}})
    assert not {
        "batch_server_power",
        "backup_and_restart",
        "update_config_and_restart",
        "restart_and_wait",
    } & select(security={"read_only": True, "elicitation_enabled": False})
