# 工具调用监控

## Docker Compose 部署

在现有 `config.toml` 的 `[observability]` 表中设置以下选项。按需选择最后两项。

```toml
[observability]
enabled = true
metrics_host = "0.0.0.0"
metrics_port = 9100
log_all_calls = true
log_call_details = true
```

`log_all_calls` 默认为 `false`，省略成功、已提交和等待征询的轮次。`log_call_details` 独立控制白名单参数和返回摘要，默认关闭。直接运行 MCP 并使用同主机的 Prometheus 时，使用默认指标监听地址 `127.0.0.1`，抓取目标设为 `127.0.0.1:9100`。

```bash
./scripts/build-image.sh
docker compose --profile monitoring up -d --wait --force-recreate
```

打开 <http://127.0.0.1:3000/d/mcp-tools>，首次登录使用 Grafana 初始账号 `admin` 和密码 `admin`，登录后设置新密码。通过 `.env` 的 `GRAFANA_PORT` 可修改宿主机端口，远程访问可经 SSH 转发。Prometheus 默认位于 <http://127.0.0.1:9090>。数据源和仪表盘自动加载。

停止监控容器可运行以下命令。停用 MCP 的指标监听和调用日志时，将 `enabled` 设为 `false` 并重启 MCP。

```bash
docker compose --profile monitoring stop grafana alloy loki prometheus
```

## 查看指标和日志

在 **MCP 工具监控** 顶部选择时间范围和工具。上方显示抓取状态、调用轮次、业务执行量、结果趋势和业务耗时 P50/P95。下方日志还可以按模块、结果和调用 ID 筛选。展开一条日志可查看模块、API 类型、风险级别、耗时、错误分类和征询状态。

| 指标                                                | 含义                                                    |
|---------------------------------------------------|-------------------------------------------------------|
| `pterodactyl_mcp_tool_calls_total{tool,outcome}`  | 进入中间件的每轮调用，包括缺 Key、工具不可用和参数错误。工具列表及进入中间件前被拒绝的协议请求不计入。 |
| `pterodactyl_mcp_tool_executions_total{tool}`     | 实际进入业务函数的调用。组合操作按一次执行计数。                              |
| `pterodactyl_mcp_tool_call_duration_seconds`      | 单轮调用耗时，传统协议包含用户确认等待。                                  |
| `pterodactyl_mcp_tool_execution_duration_seconds` | 业务函数耗时，包含面板通信及函数内的轮询和等待。                              |

## 调用详情

调用通过授权和参数校验后，以下工具可以记录部分参数。业务函数正常返回时记录状态及相应计数。路径可能包含业务信息，开启前请确认有权限访问 Grafana 和容器日志的人员范围。

| 工具                                               | 参数                      | 返回摘要      |
|--------------------------------------------------|-------------------------|-----------|
| `client_list_servers`、`application_list_servers` | 页码                      | 状态、本页服务器数 |
| `client_list_files`                              | 服务器短标识符、目录              | 状态、目录条目数  |
| `client_write_file`                              | 服务器短标识符、路径、正文 UTF-8 字节数 | 状态        |
| `client_server_power`                            | 服务器短标识符、动作              | 状态        |
| `batch_server_power`                             | 动作数                     | 状态、返回步骤数  |

面板 Key、文件正文、命令内容、签名链接和完整面板响应均排除在调用详情之外。每条日志的调用 ID 对应一轮请求，确认前后的两轮各有自己的 ID。

## 日志存储与排查

Alloy 通过 Docker API 读取本 Compose 项目的 MCP 容器日志，仅提交结构化工具调用事件。默认使用 `/var/run/docker.sock`，宿主机使用其他 socket 路径时需调整挂载。Docker socket 即使以只读方式挂载，仍可通过 API 控制 Docker，请将 Alloy 视作有 Docker 访问权限的服务。Loki 按日志时间戳执行 7 天保留策略。Grafana
状态、Loki 日志、Alloy 读取进度和 Prometheus 指标分别使用独立的 Docker 卷。

- 抓取异常时，在 Prometheus 的 **Status → Target health** 查看 `mcp:9100`，确认 MCP 启用了监控并监听容器内的 `0.0.0.0:9100`。
- 采集正常但无调用日志时，先用 `docker compose logs mcp` 确认有工具调用事件，再检查 `docker compose --profile monitoring logs alloy loki`。测试成功调用时需开启 `log_all_calls`。Grafana 的工具选择值来自 Prometheus，可等待一次抓取后刷新。
