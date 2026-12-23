"""装饰器只记录声明，执行时统一绑定请求依赖。"""

from ..registry.policy import ToolPolicy


def tool_policy(
    module,
    risk,
    api="client",
    requires=(),
    *,
    required_signal=None,
    preflight=None,
    snapshot=None,
):
    def decorate(fn):
        fn.policy = ToolPolicy(module, risk, api, requires, required_signal)
        fn.preflight = preflight
        fn.snapshot = snapshot
        return fn

    return decorate


def require_confirmation(summary, *, target=None):
    def decorate(fn):
        fn.summary = summary
        fn.confirmation_target = target
        return fn

    return decorate
