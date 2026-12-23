from typing import Annotated
from uuid import UUID

from pydantic import Field

Identifier = Annotated[
    str,
    Field(
        pattern=r"^[a-zA-Z0-9]{8}$",
        description="从 client_list_servers 获取的八位服务器短标识符",
    ),
]
Page = Annotated[int, Field(ge=1, description="分页页码，从 1 开始")]

BackupUUID = Annotated[
    UUID, Field(description="从 client_list_backups 获取的完整备份 UUID")
]
