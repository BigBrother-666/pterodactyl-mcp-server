#!/usr/bin/env bash
# 只使用独立 Compose 项目、模拟面板和一次性配置，不读取项目 .env。
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
: "${IMAGE_TAG:?需设置待验收的 IMAGE_TAG}"
: "${PREVIOUS_TAG:?需设置回退版本 PREVIOUS_TAG}"
[[ $PREVIOUS_TAG != "$IMAGE_TAG" ]] || exit 2
new_tag=$IMAGE_TAG
tmp=$(mktemp -d)
export COMPOSE_PROJECT_NAME="ptero-smoke-$$" MCP_CONFIG="$tmp/config.toml"
export MCP_PORT=0 MCP_BIND_ADDRESS=127.0.0.1 PTERODACTYL_BASE_URL=http://panel:8081
export IMAGE_TAG
compose=(docker compose --env-file /dev/null -f docker-compose.yaml -f "$tmp/mock.yaml")
cleanup() {
    "${compose[@]}" down --timeout 5
    rm -rf -- "$tmp"
}
trap cleanup EXIT
cat > "$MCP_CONFIG" <<'TOML'
[security]
read_only = true
[tools.filter]
allow = ["client_list_servers","application_list_servers","client_server_power"]
TOML
chmod 644 "$MCP_CONFIG"
cat > "$tmp/mock.yaml" <<'YAML'
services:
  panel:
    image: python:3.12-slim-bookworm
    command:
      - python
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, HTTPServer
        class Mock(BaseHTTPRequestHandler):
            def do_GET(self):
                key = {"/api/client?page=1":"alpha","/api/application/servers?page=1":"beta"}.get(self.path)
                if not key or self.headers.get("Authorization")!="Bearer "+key:
                    self.send_error(403)
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"data":[{"attributes":{"name":"mock"}}]}')
        HTTPServer(("0.0.0.0",8081),Mock).serve_forever()
YAML
verify_mcp() {
    docker run --rm --pull never --entrypoint python "pterodactyl-mcp-server:$IMAGE_TAG" -c 'from pathlib import Path; assert not any(p.name in (".env","config.toml") for p in Path("/app").rglob("*"))'
    "${compose[@]}" config --quiet
    "${compose[@]}" up -d --wait --wait-timeout 60
    local endpoint container
    endpoint=$("${compose[@]}" port mcp 8000)
    container=$("${compose[@]}" ps -q mcp)
    [[ $(docker inspect --format '{{.Image}}' "$container") == "$(docker image inspect --format '{{.Id}}' "pterodactyl-mcp-server:$IMAGE_TAG")" ]]
    "${compose[@]}" exec -T mcp python -c 'import os; assert os.getuid()!=0 and not os.access("/app/config.toml",os.W_OK); assert not any(k in os.environ for k in ("PTERODACTYL_CLIENT_KEY","PTERODACTYL_APPLICATION_KEY"))'
    env -u ALL_PROXY -u all_proxy -u HTTP_PROXY -u http_proxy -u HTTPS_PROXY -u https_proxy uv run --locked python - "$endpoint" <<'PY'
import asyncio,sys
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
async def check():
    url = f"http://{sys.argv[1]}/mcp"
    for mode in ("legacy","2026-07-28"):
        for headers in ({},{"X-Pterodactyl-Client-Key":"alpha","X-Pterodactyl-Application-Key":"beta"}):
            async with Client(StreamableHttpTransport(url,headers=headers),mode=mode,timeout=10) as client:
                names={tool.name for tool in await client.list_tools()}
                assert names==({"client_list_servers","application_list_servers"} if headers else set())
                for name in names:
                    assert (await client.call_tool(name,{})).data["servers"]==[{"name":"mock"}]
asyncio.run(check())
PY
    echo "MCP 验收通过 $IMAGE_TAG"
}
IMAGE_TAG=$PREVIOUS_TAG
verify_mcp
IMAGE_TAG=$new_tag
verify_mcp
"${compose[@]}" restart mcp
verify_mcp
IMAGE_TAG=$PREVIOUS_TAG
verify_mcp
