# 架构设计

目标是让同一个面板 API 方法能被单个工具、组合服务和测试复用。当前代码已按以下包划分。表中列出各包的职责范围，功能完成情况见[开发计划](development-plan.md)。

## 包边界

在 `src/pterodactyl_mcp/` 下按以下职责组织。

| 位置 | 责任 | 依赖限制 |
|---|---|---|
| cli.py | 无子命令时启动服务，管理子命令校验配置、列出或导出工具 | 离线管理只构建注册器，不创建面板连接 |
| server.py | 装配配置、注册器、请求上下文与共享连接池，管理生命周期 | 唯一的服务装配入口 |
| config/ | 用 Pydantic 校验 TOML 和环境变量 | 不导入工具实现 |
| models/ | 公共分页、结果及分资源的请求响应类型 | 不依赖 MCP 和网络 |
| api/base.py | 认证头构建、超时、限流、响应解析与错误转换 | 不读取配置文件或 MCP 请求头 |
| api/client/、api/application/ | 按资源封装端点、路径和载荷 | 不读取 MCP 上下文 |
| services/ | 能力判断、操作计划、跨端点编排、等待和部分失败处理 | 调用模型和 API 层，接收请求级 Panel，不依赖 MCP 上下文 |
| registry/ | 模块清单、工具元数据、纯策略判断与启动校验 | 策略判断不依赖 FastMCP |
| core/ | 请求认证、装饰器和 Elicitation 适配 | 复用策略判断，不实现面板业务 |
| tools/client/、tools/application/、tools/composite/ | 描述参数、绑定策略并调用 API 或服务 | 不拼 HTTP 请求，不调用其他工具 |

简单查询直接调用 API。多步骤操作才引入服务。模型与资源就近维护，确有跨模块复用时提取公共类型。避免全局可变的当前用户、当前面板或当前工具集合。

## 启动和离线管理

1. [命令行入口](../src/pterodactyl_mcp/cli.py)按子命令分流。无子命令时由 `server.py` 启动 FastMCP，读取 `PTERODACTYL_BASE_URL`、`MCP_HOST` 和当前目录的 `config.toml`。离线命令只读取策略，支持显式指定配置或使用内建默认值。
2. `registry/modules.py` 依次调用各模块的 `register(mcp)`。此时 `mcp` 是独立的候选工具注册器。`@mcp.tool()` 收集函数，`@tool_policy(...)` 记录模块、Key、风险及依赖，`@require_confirmation(...)` 声明确认摘要和可选的强确认目标。
3. `registry/catalog.py` 检查工具名、策略、必要的征询声明、名单模式与依赖图。按依赖顺序应用 `registry/policy.py` 的部署限制，记录每个禁用项的首个原因。[离线工具目录](tool-catalog.md)与 HTTP 服务复用同一套筛选逻辑。
4. 服务通过 `core/binding.py` 向 FastMCP 发布通过筛选的工具。共享 HTTPX 连接池随服务生命周期关闭。`/health` 只返回本地健康状态，客户端通过 `/mcp` 使用 Streamable HTTP。

## 注册与调用

1. **请求鉴权**。工具发现与直接调用均按请求检查所需的非空 Key。无 Key 时列表为空。绑定层用 `SecretStr` 封装凭据，调用时注入请求级 `Panel`。双 Key 映射分别使用两套面板客户端。列表可见性只反映部署策略和 Key 类型，权限由面板最终核验。
2. **参数和预检**。FastMCP 严格校验业务参数，`panel` 和 `plan` 不出现在输入 Schema 中。电源工具和批量操作的枚举随部署策略变化。能力预检按需读取权限和配额，不跨请求缓存。关闭可选预检后，工具声明的快照检查仍然执行。
3. **操作计划**。`services/maintenance.py` 为维护和批量操作生成 `MaintenancePlan`，绑定目标顺序、UUID、动作及必要的文件版本。绑定层将本轮计划注入执行函数。计划任务另由 `services/schedules.py` 复核命令、备份和电源动作。
4. **征询与复核**。除普通查询外，默认通过 `core/confirmation.py` 征询。传统协议在当前调用中等待答复，必要时重读预检或快照。新版协议返回 `InputRequiredResult`，恢复时核对请求身份、工具、参数、摘要和目标。一次性状态仅在当前进程内保留 90 秒，多实例部署需让同一轮征询回到原进程。详见[安全策略配置](../config.example.toml)。
5. **执行与返回**。简单查询调用 API，多步骤操作由服务层编排。批量操作与多项查询复用 `services/operations.py`，并发上限为 4。取消时收回未完成的任务，已发出的变更仍可能由面板执行。禁止记录 Key、签名链接和文件正文等敏感数据。

## 面板通信

- 每次请求独立构造 HTTPX 请求，只向对应的 `/api/client` 或 `/api/application` 路径发送该类 Key 的 Bearer 凭据。禁用重定向，不复用连接池中的 Cookie。跨 API 映射核对完整 UUID。
- JSON 请求和文本读取分别处理。文本读取限制解码后的字节数，超过 64 KiB 标记截断。上传和下载工具返回临时 HTTPS 签名链接，实际传输由客户端完成。控制台读取使用独立的 WSS 连接和面板签发的短期令牌，用后关闭。
- `Panel.request` 仅对收到 HTTP 429 的 GET 做一次退避重试。`Retry-After` 为 0、1 或 2 秒时采用该值，缺失时等 1 秒，其他值直接报错。写请求不自动重试。
- `accepted` 仅表示请求已提交。组合操作可通过 `steps` 报告部分成功或结果未知。依赖步骤失败时停止后续相关操作，不自动回滚。详见[调用限制与结果](tools.md#调用限制与结果)。
