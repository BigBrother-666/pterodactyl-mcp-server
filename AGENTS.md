# Pterodactyl MCP Server 开发指南

为翼龙面板提供服务器配置与运维工具，尽量覆盖[官方 v1 API](https://docs.pterodactyl.io/v1/api) 的 Client 与 Application 两套接口。提供常用组合操作，减少 Agent 往返次数。

## 开发约定

- 生产环境使用 Docker Compose 部署。维护根目录 Dockerfile、镜像构建脚本 `scripts/build-image.sh` 和启动文件 `docker-compose.yaml`，保持镜像标签与[部署说明](README.md#docker-compose-部署)一致。

- 使用 Python 3.12+、uv、FastMCP、Pydantic v2 和异步 HTTPX。修改依赖时同步 uv.lock。新增依赖说明用途。
- 工具显式使用 `@mcp.tool()`，声明 `@tool_policy(...)`。需要征询的工具另加自定义 `@require_confirmation(...)`。保留原函数签名、注解和文档。
- 关键代码、方法及容易误解的业务约束写中文注释。使用清晰的中文工具 docstring 和 Pydantic Field 描述，注明标识符来源、单位、限制、副作用和返回语义。
- 遵守[架构](docs/architecture.md)的依赖方向。API 封装独立于 MCP。工具复用服务和 API 方法，禁止工具互调。按业务模块组织，避免每个端点新建一套抽象。
- 通过 Streamable HTTP 每次请求读取 Client Key、Application Key 或两者。凭据隔离，禁止记录、回显或作为工具参数传入。发现与调用均执行访问策略。
- 写文件、重启、执行指令等变更默认必须通过 MCP Elicitation。仅部署者可用 `security.elicitation_enabled = false` 显式关闭。启用时无法取得明确同意一律不执行。禁止模型自行跳过确认。
- 模块禁用、黑白名单、只读及敏感信息限制同样约束组合操作。禁止通过通用 HTTP 工具绕过策略。
- 代码更新 config 要按照现有格式同步更新 `config.example.toml`

## 工作流程

1. 按需阅读[配置示例](config.example.toml)、[工具规范](docs/tools.md)和[接口覆盖表](docs/api-coverage.md)。
2. 新增接口先核对官方文档，再实现模型、API 方法与工具。复用已有模块、策略与测试夹具。新增模块才需要扩展模块入口。
3. 随进度同步更新计划、工具说明及接口映射，记录阻塞和验证结果。设计、已实现、已验证须区分。其他项目文档放入 docs/。
4. 测试默认使用模拟面板，禁止对真实服务器执行破坏性测试。测试依赖就绪后运行 `uv run pytest` 和 `uv run ruff check .`，未运行的检查说明原因。
