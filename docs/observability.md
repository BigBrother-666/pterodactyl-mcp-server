# 工具调用监控

## Docker Compose 启用 / 关闭

```bash
docker compose --profile monitoring up -d --wait --force-recreate
docker compose --profile monitoring stop prometheus
```

直接运行 MCP 并使用同主机的 Prometheus 时，使用默认指标监听地址 `127.0.0.1`，抓取目标设为 `127.0.0.1:9100`。

## 统计内容

| 指标                                                | 含义                                                                  |
|---------------------------------------------------|---------------------------------------------------------------------|
| `pterodactyl_mcp_tool_calls_total{tool,outcome}`  | 进入 FastMCP 工具调用中间件的每轮请求，包括缺 Key、工具不可用和参数错误。工具列表和进入中间件之前被拒绝的协议请求不计入。 |
| `pterodactyl_mcp_tool_executions_total{tool}`     | 进入业务函数的调用。组合操作按一次执行计数。                                              |
| `pterodactyl_mcp_tool_call_duration_seconds`      | 单轮调用耗时，传统协议包含用户确认等待。                                                |
| `pterodactyl_mcp_tool_execution_duration_seconds` | 业务函数耗时，包含面板通信以及函数内的轮询和等待。                                           |

## 日志

用 `docker compose logs -f mcp` 查看调用日志。

监控启用后，服务将失败、拒绝、取消和部分成功等结果写成单行 JSON。临时打开 `log_all_calls` 可查看成功和征询轮次。
