"""启动配置，未知字段和错误类型均拒绝加载。"""

import os
import tomllib
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

Signal = Literal["start", "stop", "restart", "kill"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Security(Model):
    elicitation_enabled: bool = True
    read_only: bool = False
    allow_sensitive_reads: bool = False


class Filters(Model):
    allow: list[str] = []
    deny: list[str] = []


class Power(Model):
    allowed_signals: list[Signal] = Field(
        default=["start", "stop", "restart", "kill"], min_length=1
    )


class Options(Model):
    client_server_power: Power = Power()


class Tools(Model):
    default_enabled: bool = True
    client: dict[
        Literal[
            "servers",
            "resources",
            "power",
            "console",
            "files",
            "schedules",
            "websocket",
            "backups",
            "databases",
            "allocations",
            "settings",
            "startup",
            "subusers",
            "account",
            "ssh_keys",
            "api_keys",
        ],
        bool,
    ] = {}
    application: dict[
        Literal[
            "servers",
            "allocations",
            "databases",
            "users",
            "locations",
            "nodes",
            "nests",
        ],
        bool,
    ] = {}
    composite: dict[
        Literal["overview", "maintenance", "configuration", "batch"], bool
    ] = {}
    filter: Filters = Filters()
    options: Options = Options()


class Capabilities(Model):
    enabled: bool = Field(True, description="征询前检查面板返回的资源权限和功能配额")


class Observability(Model):
    enabled: bool = False
    log_all_calls: bool = False
    log_call_details: bool = Field(
        False, description="记录已授权工具的白名单参数和返回摘要"
    )
    metrics_host: str = Field("127.0.0.1", min_length=1)
    metrics_port: int = Field(9100, ge=1024, le=65535)

    @model_validator(mode="after")
    def check_port(self):
        if self.enabled and self.metrics_port == 8000:
            raise ValueError("指标端口不能与 MCP 端口 8000 相同")
        return self


class Settings(Model):
    capabilities: Capabilities = Capabilities()
    observability: Observability = Observability()
    security: Security = Security()
    tools: Tools = Tools()

    @classmethod
    def load(cls, path=Path("config.toml")):
        return (
            cls.model_validate(tomllib.loads(path.read_text()))
            if path.exists()
            else cls()
        )


class Runtime(BaseModel):
    """进程启动参数与工具策略独立加载。"""

    panel_url: HttpUrl = Field(description="翼龙面板根地址")
    host: str = Field(min_length=1, description="MCP 服务监听地址")

    @classmethod
    def from_env(cls):
        load_dotenv()
        return cls(
            panel_url=os.environ["PTERODACTYL_BASE_URL"],
            host=os.getenv("MCP_HOST", "127.0.0.1"),
        )
