"""唯一的工具模块清单。仅装配时导入工具，策略层保持独立。"""

from ..tools.application import allocations as application_allocations
from ..tools.application import databases as application_databases
from ..tools.application import locations as application_locations
from ..tools.application import nests as application_nests
from ..tools.application import nodes as application_nodes
from ..tools.application import servers as application_servers
from ..tools.application import users as application_users
from ..tools.client import (
    account,
    allocations,
    api_keys,
    backups,
    console,
    databases,
    files,
    schedules,
    servers,
    settings,
    ssh_keys,
    startup,
    subusers,
)
from ..tools.composite import batch, configuration, maintenance, overview
from .catalog import Registry

MODULES = (
    databases,
    allocations,
    settings,
    startup,
    subusers,
    account,
    ssh_keys,
    api_keys,
    servers,
    schedules,
    files,
    backups,
    console,
    application_allocations,
    application_databases,
    application_locations,
    application_nests,
    application_nodes,
    application_users,
    application_servers,
    overview,
    batch,
    configuration,
    maintenance,
)


def register(registry: Registry) -> None:
    for module in MODULES:
        module.register(registry)
