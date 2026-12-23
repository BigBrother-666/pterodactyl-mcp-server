"""Client 资源参数，路径中的资源 ID 不允许携带路径分隔符。"""

from typing import Annotated
from uuid import UUID

from pydantic import Field

DatabaseId = Annotated[
    str,
    Field(
        pattern="^[a-zA-Z0-9_-]{1,64}$",
        description="从数据库列表获取的数据库标识符，保留编码形式",
    ),
]
DatabaseName = Annotated[
    str,
    Field(
        pattern="^[a-zA-Z0-9_-]{1,48}$",
        description="数据库名称，不含面板自动添加的前缀",
    ),
]
Remote = Annotated[
    str,
    Field(
        min_length=1,
        max_length=255,
        description="允许访问数据库的来源主机或地址，% 表示任意来源",
    ),
]
Allocation = Annotated[
    int, Field(ge=1, description="网络分配记录的数字 ID，并非端口号")
]
Note = Annotated[
    str, Field(max_length=191, description="端口用途说明，空字符串清除备注")
]
ServerName = Annotated[
    str, Field(min_length=1, max_length=191, description="服务器的新显示名称")
]
Image = Annotated[
    str,
    Field(
        min_length=1,
        max_length=255,
        pattern=r"^\S+$",
        description="面板允许的完整镜像名称及标签",
    ),
]
Key = Annotated[
    str,
    Field(
        pattern="^[A-Za-z_][A-Za-z0-9_]*$",
        description="启动变量名，例如 SERVER_JARFILE",
    ),
]
Value = Annotated[
    str, Field(max_length=2048, description="变量新值，避免传入密码或访问密钥")
]
Subuser = Annotated[UUID, Field(description="从服务器子用户列表获取的完整 UUID")]
Email = Annotated[
    str,
    Field(
        pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$",
        max_length=255,
        description="受邀子用户的邮箱地址",
    ),
]
Permissions = Annotated[
    list[Annotated[str, Field(pattern=r"^[a-z][a-z-]*\.[a-z][a-z-]*$")]],
    Field(
        min_length=1,
        max_length=128,
        description="完整权限列表，例如 control.start，更新时替换原有权限",
    ),
]
Fingerprint = Annotated[
    str, Field(min_length=1, max_length=256, description="来自 SSH 公钥清单的指纹")
]
PublicKey = Annotated[
    str,
    Field(
        pattern=r"^(ssh-|ecdsa-|sk-)[^\r\n]+$",
        max_length=8192,
        description="OpenSSH 单行公钥，禁止传入私钥",
    ),
]
Label = Annotated[
    str, Field(min_length=1, max_length=100, description="用于识别 SSH 公钥的名称")
]
