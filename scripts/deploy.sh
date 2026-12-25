#!/usr/bin/env bash
# 由工作流通过 SSH 执行，从标准输入接收完整的生产 Compose 文件。
set -euo pipefail
umask 077

cd -- "${1:?缺少部署目录}"
if [[ ! -f .env ]]; then
    echo "请先在部署目录准备 .env" >&2
    exit 2
fi

for config in prometheus.yml monitoring/loki.yaml monitoring/config.alloy \
    monitoring/grafana/provisioning/datasources/mcp.yaml \
    monitoring/grafana/provisioning/dashboards/mcp.yaml \
    monitoring/grafana/dashboards/mcp-tools.json; do
    if [[ ! -f $config ]]; then
        echo "缺少监控配置文件 $config" >&2
        exit 2
    fi
done

# 在部署目录本身加锁，锁随进程退出释放，无需保留锁文件。
exec 9<.
flock -x 9

production=docker-compose.prod.yaml
candidate=$(mktemp .docker-compose.prod.XXXXXXXX.yaml)
previous=
switching=false
added_services=()

compose() {
    local file=$1
    shift
    docker compose --env-file .env -f "$file" "$@"
}

start_stack() {
    compose "$1" up -d --wait --wait-timeout 180
}

finish() {
    local status=$?
    trap - EXIT
    if (( status != 0 )) && [[ $switching == true ]]; then
        if [[ -n $previous ]]; then
            echo "部署失败，正在恢复上一版本" >&2
            if (( ${#added_services[@]} )) &&
                ! compose "$candidate" rm --stop --force "${added_services[@]}"; then
                echo "无法移除本次新增的监控容器" >&2
            fi
            if ! start_stack "$previous"; then
                echo "上一版本恢复失败，请在服务器检查 MCP 容器" >&2
            fi
        else
            echo "首次部署失败，正在移除候选容器" >&2
            if ! compose "$candidate" rm --stop --force; then
                echo "无法移除候选容器，请在服务器检查 MCP 容器" >&2
            fi
        fi
    fi
    rm -f -- "$candidate"
    exit "$status"
}

trap finish EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

cat > "$candidate"
compose "$candidate" config --quiet
image=$(compose "$candidate" config --images mcp)
docker pull "$image"
compose "$candidate" pull --policy missing prometheus grafana loki alloy
compose "$candidate" run --rm --no-deps mcp config validate --config /app/config.toml

if [[ -f $production ]]; then
    previous=$production
else
    container=$(compose "$candidate" ps --all --quiet mcp)
    if [[ -n $container ]]; then
        # 接管原本地 Compose 项目时，使用原配置作为首次更新的回退目标。
        if [[ ! -f docker-compose.yaml ]]; then
            echo "已存在 MCP 容器，请先将当前运行配置保存为 $production，以便回退" >&2
            exit 1
        fi
        previous=docker-compose.yaml
    fi
fi
if [[ -n $previous ]]; then
    compose "$previous" config --quiet
    previous_services=$(compose "$previous" config --services)
    candidate_services=$(compose "$candidate" config --services)
    while IFS= read -r service; do
        if ! grep -Fxq -- "$service" <<< "$previous_services"; then
            added_services+=("$service")
        fi
    done <<< "$candidate_services"
fi

# 更新成功后原子替换正式文件，部署期间原配置仍可用于回退。
switching=true
start_stack "$candidate"
mv -fT -- "$candidate" "$production"
switching=false
echo "MCP 和监控服务部署成功"
