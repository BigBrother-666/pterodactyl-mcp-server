"""管理端路径参数均使用面板数字 ID，不能混用 Client 的编码 ID。"""

from ipaddress import IPv4Address, IPv6Address
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .resources import DatabaseName, Remote

ServerId = Annotated[
    int, Field(ge=1, description="application_list_servers 返回的服务器数字 ID")
]
UserId = Annotated[
    int, Field(ge=1, description="application_list_users 返回的用户数字 ID")
]
LocationId = Annotated[
    int, Field(ge=1, description="application_list_locations 返回的地区数字 ID")
]
NodeId = Annotated[
    int, Field(ge=1, description="application_list_nodes 返回的节点数字 ID")
]
AllocationId = Annotated[
    int,
    Field(
        ge=1, description="application_list_allocations 返回的分配数字 ID，并非端口号"
    ),
]
DatabaseId = Annotated[
    int, Field(ge=1, description="application_list_databases 返回的数据库数字 ID")
]
NestId = Annotated[
    int, Field(ge=1, description="application_list_nests 返回的 Nest 数字 ID")
]
EggId = Annotated[
    int, Field(ge=1, description="application_list_eggs 返回的 Egg 数字 ID")
]
ExternalId = Annotated[
    str,
    Field(
        max_length=191,
        pattern=r"^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$",
        description="第三方系统设置的外部 ID，仅允许字母、数字、下划线、连字符和非开头的点",
    ),
]
Memory = Annotated[int, Field(ge=0, description="部署所需内存，单位 MB")]
Disk = Annotated[int, Field(ge=0, description="部署所需磁盘空间，单位 MB")]
Locations = Annotated[
    list[LocationId] | None,
    Field(max_length=100, description="可选地区数字 ID 列表，省略时不限地区"),
]
Port = Annotated[int, Field(ge=1, le=65535)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Location(Model):
    short: str = Field(min_length=1, max_length=60, description="地区短名称")
    long: str | None = Field(
        default=None, max_length=191, description="地区描述，留空清除"
    )


class Node(Model):
    name: str = Field(min_length=1, max_length=100, description="节点名称")
    location_id: LocationId
    fqdn: str = Field(
        min_length=1,
        max_length=191,
        pattern=r"^[a-zA-Z0-9.-]+$",
        description="节点域名或 IPv4 地址，不含协议和端口",
    )
    scheme: Literal["http", "https"] = Field(description="连接 Wings 使用的协议")
    memory: int = Field(gt=0, description="内存总量，单位 MB")
    memory_overallocate: int = Field(ge=-1, description="内存超售百分比，-1 表示无限")
    disk: int = Field(gt=0, description="磁盘总量，单位 MB")
    disk_overallocate: int = Field(ge=-1, description="磁盘超售百分比，-1 表示无限")
    upload_size: int = Field(gt=0, description="上传限制，单位 MB")
    daemon_sftp: Port = Field(description="Wings SFTP 端口")
    daemon_listen: Port = Field(description="Wings API 端口")
    daemon_base: str | None = Field(
        default=None,
        pattern=r"^/[^\r\n]*$",
        description="节点数据绝对路径，创建时省略采用面板默认值",
    )
    public: bool | None = Field(default=None, description="是否允许自动部署")
    behind_proxy: bool | None = Field(default=None, description="节点是否位于代理后")
    maintenance_mode: bool | None = Field(default=None, description="是否启用维护模式")


class NodeUpdate(Node):
    # v1.11.11 省略 daemon_base 会恢复默认路径，更新时强制显式指定。
    daemon_base: str = Field(
        pattern=r"^/[^\r\n]*$",
        description="从节点详情核对的数据绝对路径，修改前须安排数据迁移",
    )


class User(Model):
    email: str = Field(
        pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$",
        max_length=255,
        description="用户邮箱，影响登录及找回密码",
    )
    username: str = Field(min_length=1, max_length=191, description="用户名")
    first_name: str = Field(min_length=1, max_length=191, description="名")
    last_name: str = Field(min_length=1, max_length=191, description="姓")
    external_id: ExternalId | None = Field(
        default=None, description="第三方用户标识，省略时不提交"
    )
    language: str | None = Field(
        default=None, max_length=16, description="界面语言代码，省略时不提交"
    )


class Allocations(Model):
    ip: IPv4Address | IPv6Address = Field(description="节点上的单个 IPv4 或 IPv6 地址")
    ports: list[Port] = Field(
        min_length=1,
        max_length=100,
        description="端口号列表，每项 1 到 65535，一次最多 100 项",
    )


class Database(Model):
    database: DatabaseName
    remote: Remote
    host: int = Field(ge=1, description="面板管理端配置的数据库主机数字 ID")


LocationInput = Annotated[Location, Field(description="地区短名称和描述")]
NodeInput = Annotated[Node, Field(description="新节点的连接信息、容量与端口")]
NodeUpdateInput = Annotated[
    NodeUpdate, Field(description="更新后的节点配置，包含数据路径")
]
UserInput = Annotated[User, Field(description="用户基础资料，不接收密码或管理员权限")]
AllocationInput = Annotated[
    Allocations, Field(description="新增分配使用的节点 IP 与端口")
]
DatabaseInput = Annotated[Database, Field(description="数据库名称、访问来源与主机")]
