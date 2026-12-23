"""路径统一使用服务器内的 POSIX 路径，禁止相对路径回退和根目录变更。"""

from typing import Annotated

from pydantic import AfterValidator, Field, HttpUrl


def clean(value: str) -> str:
    if value != "/" and any(
        part in ("", ".", "..") for part in value.removeprefix("/").split("/")
    ):
        raise ValueError("路径包含空目录或相对目录")
    return value


Path = Annotated[
    str,
    Field(
        min_length=2,
        max_length=512,
        pattern=r"^/[^\\\x00-\x1f]+$",
        description="服务器内文件或目录的绝对路径，例如 /world/data",
    ),
    AfterValidator(clean),
]
Root = Annotated[
    str,
    Field(
        max_length=512,
        pattern=r"^/[^\\\x00-\x1f]*$",
        description="服务器内目录的绝对路径，根目录为 /",
    ),
    AfterValidator(clean),
]
Name = Annotated[
    str,
    Field(
        min_length=1,
        max_length=255,
        pattern=r"^[^/\\\x00-\x1f]+$",
        description="单个文件或目录名称，不包含路径分隔符",
    ),
    AfterValidator(clean),
]
Names = Annotated[
    list[Name],
    Field(
        min_length=1, max_length=32, description="指定目录下的文件或目录名，最多 32 个"
    ),
]
Mode = Annotated[
    str, Field(pattern="^[0-7]{3}$", description="三位八进制权限字符串，例如 644")
]
Text = Annotated[
    str,
    Field(
        max_length=4096, description="完整 UTF-8 文本，最多 4096 个字符，请勿包含密钥"
    ),
]
Version = Annotated[
    str | None,
    Field(
        pattern="^([a-f0-9]{64}|missing)$",
        description="可传入读取时的完整 SHA-256，missing 表示仅新建",
    ),
]
Start = Annotated[int, Field(ge=1, description="起始行号，从第 1 行开始")]
Lines = Annotated[int, Field(ge=1, le=500, description="最多返回的行数，上限 500 行")]


def source_url(url: HttpUrl) -> HttpUrl:
    if (
        url.scheme != "https"
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError("请使用不含凭据、查询参数或片段的 HTTPS 地址")
    return url


Source = Annotated[
    HttpUrl,
    Field(description="面板节点可访问的公开 HTTPS 文件地址，不含凭据或查询参数"),
    AfterValidator(source_url),
]
