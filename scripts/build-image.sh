#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
# 未显式传入标签时，交给 Compose 解析 .env，避免将文件内容作为 Shell 脚本执行。
if [[ ! -v IMAGE_TAG && -f .env ]]; then
    image=$(docker compose config --images mcp)
    IMAGE_TAG=${image#pterodactyl-mcp-server:}
fi
: "${IMAGE_TAG:?请在根目录 .env 或 Shell 中设置 IMAGE_TAG，例如 0.1.0}"
if [[ ! $IMAGE_TAG =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}$ ]]; then
    echo "IMAGE_TAG 不符合 Docker 标签格式" >&2
    exit 2
fi
exec docker build --build-arg "IMAGE_TAG=$IMAGE_TAG" --tag "pterodactyl-mcp-server:$IMAGE_TAG" .
