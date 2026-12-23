"""管理端创建、资源配置及启动配置使用不同的 v1 请求体。"""

from typing import Annotated

from pydantic import Field

from .application import AllocationId, EggId, ExternalId, Model, UserId
from .resources import Image, Key, Value


class Limits(Model):
    memory: int = Field(ge=0, description="内存上限，单位 MB，0 不限")
    swap: int = Field(ge=-1, description="交换空间上限，单位 MB，-1 不限，0 禁用")
    disk: int = Field(ge=0, description="磁盘上限，单位 MB，0 不限")
    io: int = Field(ge=10, le=1000, description="磁盘 I/O 权重，10 到 1000")
    cpu: int = Field(ge=0, description="CPU 百分比，100 表示一个核心，0 不限")
    threads: str | None = Field(
        default=None,
        max_length=191,
        pattern=r"^[0-9,-]+$",
        description="允许的 CPU 编号或范围，留空解除绑定",
    )


class Features(Model):
    databases: int = Field(ge=0, description="数据库数量上限")
    backups: int = Field(ge=0, description="备份数量上限")
    allocations: int = Field(
        default=0, ge=0, description="额外网络分配数量上限，默认 0"
    )


class Allocation(Model):
    default: AllocationId
    additional: list[AllocationId] = Field(
        default_factory=list, max_length=100, description="同一节点的额外空闲分配 ID"
    )


class Details(Model):
    name: str = Field(min_length=1, max_length=191, description="服务器名称")
    user: UserId = Field(description="服务器所有者的用户数字 ID，更改将转移控制权")
    external_id: ExternalId | None = Field(
        default=None, description="外部标识，更新时省略会清除"
    )
    description: str | None = Field(
        default=None, max_length=1024, description="服务器描述，更新时省略会清除"
    )


class Build(Limits):
    allocation: AllocationId
    feature_limits: Features = Field(description="完整功能配额")


class Startup(Model):
    startup: str = Field(
        min_length=1,
        max_length=4096,
        pattern=r"^[^\r\n]+$",
        description="单行启动命令模板，禁止填写秘密",
    )
    environment: dict[Key, Value] = Field(
        max_length=128, description="Egg 所需的非敏感启动变量，禁止填写密码或密钥"
    )
    egg: EggId
    skip_scripts: bool = Field(default=False, description="是否跳过安装脚本")


class UpdateStartup(Startup):
    image: Image


class Create(Details, Startup):
    docker_image: Image
    limits: Limits = Field(description="完整资源限制")
    feature_limits: Features = Field(description="完整功能配额")
    allocation: Allocation = Field(description="主分配及额外分配")
    start_on_completion: bool = Field(
        default=False, description="是否在安装完成后自动启动，默认关闭"
    )


DetailsInput = Annotated[
    Details, Field(description="替换服务器名称、所有者、外部 ID 和描述")
]
BuildInput = Annotated[Build, Field(description="完整资源和功能配额及主分配 ID")]
StartupInput = Annotated[
    UpdateStartup, Field(description="替换命令、镜像、Egg 和环境变量")
]
CreateInput = Annotated[Create, Field(description="新服务器配置，使用指定的网络分配")]
