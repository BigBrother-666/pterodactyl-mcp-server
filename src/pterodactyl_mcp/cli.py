"""无子命令时启动 HTTP 服务，管理命令不加载面板凭据。"""

import argparse
import inspect
import sys
import tomllib
from pathlib import Path

from pydantic import ValidationError

from .config import Settings
from .registry import Registry
from .registry.modules import register


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pterodactyl-mcp", description="启动 MCP 服务或离线检查配置和工具目录"
    )
    groups = parser.add_subparsers(dest="group", required=True)
    tools = groups.add_parser("tools", help="工具目录").add_subparsers(
        dest="command", required=True
    )
    config = groups.add_parser("config", help="配置校验").add_subparsers(
        dest="command", required=True
    )
    for name, parent in (("validate", config), ("list", tools), ("export", tools)):
        sub = parent.add_parser(name)
        source = sub.add_mutually_exclusive_group()
        source.add_argument(
            "--config", type=Path, help="使用指定 TOML，默认读取当前目录 config.toml"
        )
        source.add_argument(
            "--defaults", action="store_true", help="只使用内建默认配置"
        )
        if name != "validate":
            sub.add_argument("--module", help="完整模块名，例如 client.backups")
        if name == "list":
            sub.add_argument(
                "--disabled", action="store_true", help="仅列出未发布的工具及原因"
            )
        if name == "export":
            sub.add_argument("--format", choices=["markdown"], default="markdown")
            sub.add_argument("--output", type=Path, help="输出文件，默认写入标准输出")
    return parser


def markdown(registry: Registry, names: list[str]) -> str:
    lines = [
        "# MCP 工具目录",
        "",
        "由注册器自动生成。状态表示部署筛选结果，实际访问还需要对应的请求头和面板权限。",
        "",
        "| 工具 | 模块 | Key | 风险 | 状态或禁用原因 | 依赖 | 说明 |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in names:
        fn = registry.functions[name]
        policy = fn.policy
        cells = (
            f"`{name}`",
            policy.module,
            policy.api,
            policy.risk,
            registry.disabled.get(name, "启用"),
            "、".join(policy.requires) or "—",
            inspect.getdoc(fn) or "",
        )
        lines.append(
            "| "
            + " | ".join(c.replace("|", r"\|").replace("\n", " ") for c in cells)
            + " |"
        )
    return "\n".join(lines) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        from .server import main as serve

        return serve()
    parser = _parser()
    args = parser.parse_args(argv)
    if args.config and not args.config.is_file():
        parser.error("指定配置文件不存在或不是普通文件")
    try:
        settings = (
            Settings()
            if args.defaults
            else Settings.load(args.config or Path("config.toml"))
        )
        registry = Registry(settings)
        register(registry)
        registry.select()
    except ValidationError as exc:
        paths = [".".join(map(str, e["loc"])) for e in exc.errors(include_input=False)]
        parser.error("配置项无效 " + "、".join(paths))
    except (tomllib.TOMLDecodeError, OSError, UnicodeError):
        parser.error("无法读取配置，请检查 TOML 语法、编码和文件权限")
    except ValueError as exc:
        parser.error(str(exc))
    if not settings.security.elicitation_enabled:
        print("警告：用户征询已关闭，授权变更会直接执行", file=sys.stderr)
    if args.command == "validate":
        print(
            f"配置有效，启用 {len(registry.enabled)} 个工具，禁用 {len(registry.disabled)} 个工具"
        )
        return
    names = sorted(
        n
        for n, f in registry.functions.items()
        if not args.module or f.policy.module == args.module
    )
    if not names:
        parser.error("未找到指定模块")
    if args.command == "list":
        for name in names:
            if (name in registry.disabled) == args.disabled:
                policy = registry.functions[name].policy
                print(
                    name,
                    policy.module,
                    policy.api,
                    policy.risk,
                    registry.disabled.get(name, "启用"),
                    sep="\t",
                )
        return
    data = markdown(registry, names)
    if args.output:
        try:
            args.output.write_text(data, encoding="utf-8")
        except OSError:
            parser.error("无法写入工具目录文件")
    else:
        print(data, end="")
