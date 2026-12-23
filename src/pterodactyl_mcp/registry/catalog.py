"""候选工具目录。只维护元数据和注册策略，不持有运行时连接。"""

from fnmatch import fnmatchcase
from graphlib import TopologicalSorter

from ..config import Settings
from .policy import ToolPolicy


class Registry:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.functions = {}
        self.enabled: set[str] = set()
        self.disabled: dict[str, str] = {}

    def tool(self):
        def collect(fn):
            if fn.__name__ in self.functions:
                raise ValueError(f"工具重名 {fn.__name__}")
            self.functions[fn.__name__] = fn
            return fn

        return collect

    def select(self) -> set[str]:
        opts = self.settings.tools
        filters = opts.filter
        for pattern in filters.allow + filters.deny:
            if not any(fnmatchcase(n, pattern) for n in self.functions):
                raise ValueError(f"未匹配工具 {pattern}")

        # 先校验整个候选目录，再按依赖顺序筛选，消除模块导入顺序的影响。
        graph = TopologicalSorter()
        for name, fn in self.functions.items():
            policy = getattr(fn, "policy", None)
            if not isinstance(policy, ToolPolicy) or (
                policy.risk != "read" and not callable(getattr(fn, "summary", None))
            ):
                raise ValueError(f"无效工具策略 {name}")
            if missing := set(policy.requires) - self.functions.keys():
                raise ValueError(f"{name} 缺少依赖 {sorted(missing)}")
            if policy.risk == "destructive" and not callable(
                getattr(fn, "confirmation_target", None)
            ):
                raise ValueError(f"{name} 缺少强确认目标")
            if policy.required_signal and "client_server_power" not in policy.requires:
                raise ValueError(f"{name} 缺少电源操作依赖")
            graph.add(name, *policy.requires)
        enabled = set()
        disabled = {}
        for name in graph.static_order():
            policy = self.functions[name].policy
            missing = sorted(set(policy.requires) - enabled)
            if reason := policy.disabled_reason(name, self.settings):
                disabled[name] = reason
            elif missing:
                disabled[name] = "依赖不可用 " + "、".join(missing)
            else:
                enabled.add(name)
        self.disabled = disabled
        self.enabled.clear()
        self.enabled.update(enabled)
        return enabled
