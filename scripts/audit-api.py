"""对照端点台账、路由契约和注册器。--online 另查官方文档，绝不连接面板。"""

import argparse
import asyncio
import json
import os
import re
from pathlib import Path

import httpx

from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.registry import Registry
from pterodactyl_mcp.registry.modules import register

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://docs.pterodactyl.io"
EXCLUDED = {
    "GET /api/client/account/two-factor",
    "POST /api/client/account/two-factor",
    "POST /api/client/account/two-factor/disable",
    "POST /api/client/account/api-keys",
    "PUT /api/client/account/email",
    "PUT /api/client/account/password",
}


def check(actual, expected, label):
    if actual != expected:
        raise SystemExit(
            f"{label}不一致，缺少 {sorted(expected - actual)}，多出 {sorted(actual - expected)}"
        )


def local():
    registry = Registry(Settings())
    register(registry)
    registry.select()
    ledger = (ROOT / "docs/api-coverage.md").read_text()
    rows = re.findall(
        r"^\|[ \t]*\[([A-Z]+ /api/[^\]]+)\]\(https://docs\.pterodactyl\.io(/v1/api/[^)]+)\)"
        r"[ \t]*\|[ \t]*([^\s|]+)[ \t]*\|[ \t]*([^\s|]+)[ \t]*\|",
        ledger,
        re.MULTILINE,
    )
    if len(rows) != len({r[0] for r in rows}) or len(rows) != len({r[1] for r in rows}):
        raise SystemExit("台账中方法与路径或官方链接重复")
    excluded = {
        route for route, _, module, name in rows if module == "不实现" and name == "无"
    }
    check(excluded, EXCLUDED, "账户排除项")
    routes = {}
    for kind in ("client", "application"):
        contract = json.loads((ROOT / f"tests/{kind}_routes.json").read_text())
        check(
            set(contract),
            {
                name
                for name, fn in registry.functions.items()
                if fn.policy.module.startswith(kind + ".")
            },
            kind + " 注册工具",
        )
        if any(
            not route.split(" ")[1].startswith("/api/" + kind)
            or registry.functions[name].policy.api != kind
            for name, route in contract.items()
        ):
            raise SystemExit(f"{kind} 路由或 Key 类型错误")
        routes.update(contract)
    check(
        {(route, name) for route, _, _, name in rows if route not in excluded},
        {(v, k) for k, v in routes.items()},
        "路由映射",
    )
    print(
        f"离线核对通过，共 {len(rows)} 个端点，{len(routes)} 个工具映射，{len(excluded)} 个明确排除"
    )
    return {url: route for route, url, _, _ in rows}


async def online(pages):
    async with httpx.AsyncClient(
        base_url=ORIGIN,
        timeout=20,
        trust_env=False,
        proxy=os.getenv("HTTPS_PROXY") or os.getenv("https_proxy"),
    ) as client:

        async def fetch(url):
            for attempt in range(3):
                try:
                    return (await client.get(url)).raise_for_status().text
                except httpx.HTTPError:
                    if attempt == 2:
                        raise
                    await asyncio.sleep(1 + attempt)

        index = await fetch("/v1/api")
        links = set(re.findall(r"/v1/api/(?:client|application)[a-z0-9/-]+", index))
        check(set(pages), links, "官方目录链接")
        limit = asyncio.Semaphore(4)

        async def verify(url):
            async with limit:
                text = await fetch(url)
                # 只读取实际页面的 HTTP 方法及路径，忽略示例请求里的具体 ID。
                operation = re.search(
                    r">(GET|POST|PUT|PATCH|DELETE)</span>\s*<code[^>]*>(/api/[^<]+)</code>",
                    text,
                )
                if not operation:
                    raise SystemExit(f"无法解析官方端点 {url}")
                return url, " ".join(operation.groups())

        actual = await asyncio.gather(*(verify(url) for url in pages))
        check(set(pages.items()), set(actual), "官方方法与路径")
        print(f"官方文档逐页核对通过，共 {len(actual)} 页")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true")
    args = parser.parse_args()
    pages = local()
    if args.online:
        try:
            asyncio.run(online(pages))
        except httpx.HTTPError as exc:
            raise SystemExit(
                f"官方文档请求失败 {type(exc).__name__} {exc.request.url.path}"
            ) from None
