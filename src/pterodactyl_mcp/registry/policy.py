"""可在离线环境复用的工具策略。"""

from dataclasses import dataclass
from fnmatch import fnmatchcase

from ..config import Settings


@dataclass(frozen=True)
class ToolPolicy:
    module: str
    risk: str
    api: str
    requires: tuple[str, ...] = ()

    required_signal: str | None = None

    def __post_init__(self):
        if self.risk not in {
            "read",
            "write",
            "destructive",
            "disruptive",
            "sensitive",
            "sensitive_write",
        } or self.api not in {"client", "application", "both"}:
            raise ValueError(f"无效工具策略 {self.module}")

        if self.api == "both" and self.risk != "read":
            raise ValueError("双 Key 目前仅支持只读映射")

    def allows(self, name: str, settings: Settings) -> bool:
        return self.disabled_reason(name, settings) is None

    def disabled_reason(self, name: str, settings: Settings) -> str | None:
        """返回首个生效的部署限制，供服务和离线目录共用。"""
        opts = settings.tools
        security = settings.security
        group, part = self.module.split(".")
        if not getattr(opts, group).get(part, opts.default_enabled):
            return "模块已关闭"
        if security.read_only and self.risk in {
            "write",
            "destructive",
            "disruptive",
            "sensitive_write",
        }:
            return "只读模式"
        if (
            self.risk in {"sensitive", "sensitive_write"}
            and not security.allow_sensitive_reads
        ):
            return "敏感读取已关闭"
        if (
            self.required_signal
            and self.required_signal
            not in opts.options.client_server_power.allowed_signals
        ):
            return "电源动作受限"
        allow, deny = opts.filter.allow, opts.filter.deny
        if allow and not any(fnmatchcase(name, p) for p in allow):
            return "未命中允许名单"
        if any(fnmatchcase(name, p) for p in deny):
            return "命中拒绝名单"
        return None
