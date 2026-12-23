"""组合操作的输入限制与请求内计划。"""

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from .common import Identifier

Query = Annotated[
    str,
    Field(
        min_length=1,
        max_length=128,
        pattern=r"\S",
        description="服务器名、八位短标识或 UUID 的部分文本，忽略大小写",
    ),
]
Pages = Annotated[
    int, Field(ge=1, le=10, description="从指定页开始最多搜索的页数，最多 10 页")
]
WaitSeconds = Annotated[
    int, Field(ge=1, le=300, description="提交重启后最多等待的秒数，1 到 300 秒")
]
OtherIdentifier = Annotated[
    str,
    Field(
        pattern=r"^[a-zA-Z0-9]{8}$",
        description="用于对比的另一台服务器短标识，来自 client_list_servers",
    ),
]


@dataclass(frozen=True)
class MaintenancePlan:
    """仅在当前请求传递。确认消息必须列出每个 UUID 和所有步骤。"""

    message: str
    uuids: tuple[str, ...]


def power_actions(allowed_signals):
    """按本服务实例的电源策略构建输入类型，避免多个服务共享可变白名单。"""
    signals = Literal[tuple(allowed_signals)]

    class PowerAction(BaseModel):
        model_config = ConfigDict(extra="forbid", frozen=True)
        server_identifier: Identifier
        signal: signals = Field(
            description="对本台服务器执行的电源动作"
            + ("，kill 会强制终止进程" if "kill" in allowed_signals else "")
        )

    def distinct(actions):
        if len({action.server_identifier.lower() for action in actions}) != len(
            actions
        ):
            raise ValueError("每台服务器只能指定一个电源动作")
        return actions

    return Annotated[
        list[PowerAction],
        Field(
            min_length=1,
            max_length=20,
            description="1 到 20 台服务器的短标识及对应电源动作，不允许重复目标",
        ),
        AfterValidator(distinct),
    ]
