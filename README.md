# Pterodactyl MCP Server

通过 Streamable HTTP 把[翼龙面板 v1 API](https://docs.pterodactyl.io/v1/api) 接入 Codex、Claude Code 等 MCP 客户端，使 Agent 可以直接访问面板的文件、控制台和服务器配置等。

[工具列表](docs/tools.md) · [环境变量](.env.example) · [策略配置](config.example.toml) · [架构](docs/architecture.md)

## Docker Compose 部署

复制并配置 `.env`、`config.toml`。

```bash
cp .env.example .env
cp config.example.toml config.toml
```

构建镜像，校验策略并启动服务。

```bash
./scripts/build-image.sh
docker compose config --quiet
docker compose run --rm --no-deps mcp config validate --config /app/config.toml
docker compose up -d --wait   # 只启动 mcp
docker compose --profile "*" up -d   # 启动所有服务，包含监控等附属功能
docker compose ps
curl --fail http://127.0.0.1:8000/health
```

Docker Compose 提供可选的 `monitoring` profile，可启动 Grafana、Prometheus、Loki 和 Alloy，在同一张仪表盘查看工具指标与调用日志。配置和启动步骤见[工具调用监控](docs/observability.md)。

## 连接 MCP 客户端

### 准备面板 Key

按用途在翼龙面板创建最小权限的 Key。客户端每次请求都要发送相应的自定义头，值直接使用 Key，无需加 `Bearer`。不要把 Key 写入服务端策略、仓库、对话或工具参数。

| 用途            | 面板入口                   | HTTP 请求头                        | 下文使用的客户端环境变量                  |
|---------------|------------------------|---------------------------------|-------------------------------|
| 访问当前用户有权限的服务器 | 账户 → API 凭据            | `X-Pterodactyl-Client-Key`      | `PTERODACTYL_CLIENT_KEY`      |
| 管理面板资源        | 管理后台 → Application API | `X-Pterodactyl-Application-Key` | `PTERODACTYL_APPLICATION_KEY` |

### Codex CLI

1. 在终端登记 HTTP 地址。

   ```bash
   codex mcp add pterodactyl --url http://127.0.0.1:8000/mcp
   ```

2. 打开 `~/.codex/config.toml`，找到命令生成的表，补上 `env_http_headers`。合并后的内容如下，避免重复声明同名表。

   ```toml
   [mcp_servers.pterodactyl]
   url = "http://127.0.0.1:8000/mcp"
   env_http_headers = { "X-Pterodactyl-Client-Key" = "PTERODACTYL_CLIENT_KEY" }
   ```

   双 Key 时，将最后一行替换为以下配置。

   ```toml
   env_http_headers = { "X-Pterodactyl-Client-Key" = "PTERODACTYL_CLIENT_KEY", "X-Pterodactyl-Application-Key" = "PTERODACTYL_APPLICATION_KEY" }
   ```

3. 运行 `codex mcp get pterodactyl` 核对 URL 和变量名。启动 `codex`，输入 `/mcp` 查看连接及工具。详见 [Codex MCP 文档](https://developers.openai.com/codex/mcp/)。

### Codex 编辑器扩展（VS Code）

1. 安装并登录 Codex 扩展。完全退出 VS Code 后，从已设置变量的终端运行 `code .`，让扩展继承变量。
2. 在 Codex 侧栏右上角选择齿轮 → **Codex Settings → Open config.toml**。CLI 与扩展[共享配置](https://developers.openai.com/codex/config-basic/)，已完成 CLI 步骤时只需核对。单独使用扩展时，将上方完整的 TOML 表加入文件并保存。
3. 在命令面板运行 **Developer: Reload Window**，新建 Codex 会话，执行下方的只读查询。

### Claude Code CLI

在要使用工具的项目目录运行。`local` 仅对当前用户的这个项目生效。保留单引号，让 Claude Code 在连接时读取环境变量，避免 Shell 把 Key 展开到命令参数里。

```bash
claude mcp add --scope local --transport http pterodactyl http://127.0.0.1:8000/mcp \
  --header 'X-Pterodactyl-Client-Key: ${PTERODACTYL_CLIENT_KEY}'
claude mcp list
```

双 Key 时，在同一条添加命令末尾追加 `--header 'X-Pterodactyl-Application-Key: ${PTERODACTYL_APPLICATION_KEY}'`。启动 `claude` 后用 `/mcp` 查看连接。详见 [Claude Code MCP 文档](https://code.claude.com/docs/en/mcp)。

### Claude Code 编辑器扩展（VS Code）

1. 安装并登录 Claude Code 扩展。完全退出 VS Code 后，从已设置变量的终端运行 `code .` 打开目标项目。已在同一目录执行 CLI 添加命令时直接跳到第 3 步。
2. 仅用扩展时，在项目根目录创建 `.mcp.json`，已有文件则将 `pterodactyl` 合并到 `mcpServers` 下。双 Key 时在 `headers` 中增加管理端请求头和对应的变量引用。项目配置可被团队共享，请只保留变量引用。

   ```json
   {
     "mcpServers": {
       "pterodactyl": {
         "type": "http",
         "url": "http://127.0.0.1:8000/mcp",
         "headers": {
           "X-Pterodactyl-Client-Key": "${PTERODACTYL_CLIENT_KEY}"
         }
       }
     }
   }
   ```

3. 重载窗口，打开 Claude Code 面板并新建对话。项目配置首次加载时核对服务地址并批准连接。输入 `/mcp`，确认 `pterodactyl` 显示 **Connected**。详见[扩展使用指南](https://code.claude.com/docs/en/vs-code-guide#connect-to-external-tools-with-mcp)。


## 本地开发

```bash
uv sync --locked
cp -n .env.example .env
cp -n config.example.toml config.toml
uv run pterodactyl-mcp config validate --config config.toml
uv run pterodactyl-mcp tools list --module client.servers
```

在根目录的 `.env` 中填写 `PTERODACTYL_BASE_URL`，再运行 `uv run pterodactyl-mcp`。

## 测试

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run python scripts/audit-api.py
```

`./scripts/test-compose.sh` 是一个 Docker Compose 部署验收脚本，用于验证新版本镜像能否正常部署、升级、重启和回退。

### 面板只读联调

在仓库根目录运行 `cp tests/.env.example tests/.env`，填写 `PTERODACTYL_CLIENT_KEY` 和 `PTERODACTYL_APPLICATION_KEY`。

仅显式指定 `--live-panel` 时，测试才会读取 `tests/.env` 并启动临时 MCP 服务。将下方地址替换为面板根地址，联调不会使用部署配置中的面板地址。

```bash
uv run --locked pytest -m live --live-panel https://panel.example.com -q --tb=short
```

[联调用例](tests/test_live_panel.py)只向面板发送 GET 请求，重启用例会拒绝确认。若需验证 Wings，可追加 `--live-wings wss://node.example.com:8080/`，地址须与 Client 列表首台服务器的节点匹配。测试不读取日志或执行命令。

