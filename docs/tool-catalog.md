# MCP 工具目录

由注册器自动生成。状态表示部署筛选结果，实际访问还需要对应的请求头和面板权限。

| 工具 | 模块 | Key | 风险 | 状态或禁用原因 | 依赖 | 说明 |
|---|---|---|---|---|---|---|
| `application_create_allocations` | application.allocations | application | write | 启用 | — | 批量添加节点端口分配，返回提交状态。 |
| `application_create_database` | application.databases | application | write | 启用 | — | 在指定主机创建服务器数据库，返回数据库资料，排除密码。 |
| `application_create_location` | application.locations | application | write | 启用 | — | 创建地区并返回地区资料。 |
| `application_create_node` | application.nodes | application | write | 启用 | — | 注册节点并返回节点信息，仍需部署 Wings。 |
| `application_create_server` | application.servers | application | write | 启用 | — | 在指定分配上创建并安装服务器，返回服务器摘要，安装可能尚未完成。 |
| `application_create_user` | application.users | application | write | 启用 | — | 创建普通用户，面板可能发送设置密码邮件，返回用户标识。 |
| `application_delete_allocation` | application.allocations | application | destructive | 启用 | — | 删除节点上的空闲端口分配，返回提交状态。 |
| `application_delete_database` | application.databases | application | destructive | 启用 | — | 永久删除服务器数据库及全部内容。 |
| `application_delete_location` | application.locations | application | destructive | 启用 | — | 永久删除地区，需先迁走关联节点。 |
| `application_delete_node` | application.nodes | application | destructive | 启用 | — | 永久删除节点记录，需先迁出服务器。 |
| `application_delete_server` | application.servers | application | destructive | 启用 | — | 永久删除服务器及其数据，返回提交状态。 |
| `application_delete_user` | application.users | application | destructive | 启用 | — | 永久删除用户，需先转移其服务器。 |
| `application_force_delete_server` | application.servers | application | destructive | 启用 | — | 强制删除服务器记录，节点清理失败时可能遗留数据。 |
| `application_get_database` | application.databases | application | read | 启用 | — | 按数字 ID 查询服务器数据库信息，排除密码。 |
| `application_get_egg` | application.nests | application | read | 启用 | — | 查询指定 Egg 的模板摘要和默认镜像，不返回脚本或变量。 |
| `application_get_location` | application.locations | application | read | 启用 | — | 查询地区短名称和描述。 |
| `application_get_nest` | application.nests | application | read | 启用 | — | 查询指定 Nest 的名称、UUID 和说明。 |
| `application_get_node` | application.nodes | application | read | 启用 | — | 查询节点端口、数据路径、内存及磁盘容量（MB）。 |
| `application_get_node_configuration` | application.nodes | application | sensitive | 敏感读取已关闭 | — | 读取脱敏的 Wings 端口、TLS 开关和上传限制（MB），不返回令牌。 |
| `application_get_server` | application.servers | application | read | 启用 | — | 查询管理端服务器标识、归属、主分配及配额，排除环境变量。 |
| `application_get_server_by_external_id` | application.servers | application | read | 启用 | — | 按外部 ID 查询管理端服务器和资源配额。 |
| `application_get_user` | application.users | application | sensitive | 敏感读取已关闭 | — | 按数字 ID 查询用户基本资料及邮箱。 |
| `application_get_user_by_external_id` | application.users | application | sensitive | 敏感读取已关闭 | — | 按外部 ID 查询用户基本资料及邮箱。 |
| `application_list_allocations` | application.allocations | application | read | 启用 | — | 分页列出节点 IP、端口、分配 ID 及占用状态。 |
| `application_list_databases` | application.databases | application | read | 启用 | — | 列出服务器数据库的数字 ID、主机 ID 及来源限制，排除密码。 |
| `application_list_deployable_nodes` | application.nodes | application | read | 启用 | — | 按内存、磁盘及可选地区筛选可部署节点，不预留资源。 |
| `application_list_eggs` | application.nests | application | read | 启用 | — | 列出指定 Nest 下的 Egg 和默认镜像，不返回脚本。 |
| `application_list_locations` | application.locations | application | read | 启用 | — | 分页列出地区名称和数字 ID。 |
| `application_list_nests` | application.nests | application | read | 启用 | — | 分页列出 Nest 分类和数字 ID。 |
| `application_list_nodes` | application.nodes | application | read | 启用 | — | 分页列出节点的连接信息和资源上限。 |
| `application_list_servers` | application.servers | application | read | 启用 | — | 分页列出面板管理端服务器及数字 ID。 |
| `application_list_users` | application.users | application | sensitive | 敏感读取已关闭 | — | 分页查询用户资料，包含邮箱和管理员标志。 |
| `application_reinstall_server` | application.servers | application | destructive | 启用 | — | 提交重装任务，可能停机并覆盖文件，返回提交状态。 |
| `application_reset_database_password` | application.databases | application | disruptive | 启用 | — | 轮换数据库密码，现有连接配置需更新，新密码请在面板查看。 |
| `application_suspend_server` | application.servers | application | disruptive | 启用 | — | 暂停服务器，可能立即停机并限制访问，返回提交状态。 |
| `application_unsuspend_server` | application.servers | application | write | 启用 | — | 解除服务器暂停，恢复用户访问，返回提交状态。 |
| `application_update_location` | application.locations | application | write | 启用 | — | 替换地区短名称和描述，省略描述将清除。 |
| `application_update_node` | application.nodes | application | destructive | 启用 | — | 更新节点连接与容量配置，可能中断该节点全部服务器的管理连接。 |
| `application_update_server_build` | application.servers | application | write | 启用 | application_get_server | 替换资源上限、主分配及功能配额，可能影响运行中的服务器。 |
| `application_update_server_details` | application.servers | application | destructive | 启用 | — | 替换服务器名称、所有者、描述及外部 ID，可能转移控制权。 |
| `application_update_server_startup` | application.servers | application | destructive | 启用 | — | 替换启动命令、环境、镜像和 Egg，变更模板可能触发重装。 |
| `application_update_user` | application.users | application | destructive | 启用 | — | 修改用户资料和登录邮箱，返回用户标识。无法设置密码和管理员权限。 |
| `backup_and_restart` | composite.maintenance | client | disruptive | 启用 | client_get_server、client_create_backup、client_get_backup、client_server_power | 确认一次后创建备份，校验成功后提交重启，逐步返回状态。 |
| `batch_server_power` | composite.batch | client | disruptive | 启用 | client_get_server、client_server_power | 一次确认后逐台提交电源动作，最多并发 4 台。含 kill 须核对整批标识。结果按输入顺序返回，accepted 表示已提交。 |
| `client_account_activity` | client.account | client | read | 启用 | — | 分页查看账户活动类型和时间，排除 IP 和事件内容。 |
| `client_assign_allocation` | client.allocations | client | write | 启用 | — | 从面板申请一个新的端口分配。 |
| `client_chmod_files` | client.files | client | write | 启用 | — | 批量设置指定文件或目录的 Unix 权限。 |
| `client_compress_files` | client.files | client | write | 启用 | — | 压缩文件或目录并返回生成的归档信息。 |
| `client_copy_file` | client.files | client | write | 启用 | — | 在同一服务器内复制文件，由面板生成副本名。 |
| `client_create_backup` | client.backups | client | write | 启用 | — | 提交创建备份任务，备份完成情况请查询备份列表。 |
| `client_create_database` | client.databases | client | write | 启用 | — | 创建数据库并设置允许访问的来源，不返回密码。 |
| `client_create_folder` | client.files | client | write | 启用 | — | 在指定目录下新建子目录。 |
| `client_create_schedule` | client.schedules | client | write | 启用 | — | 创建 Cron 计划，默认暂停，任务另行添加。 |
| `client_create_ssh_key` | client.ssh_keys | client | sensitive_write | 敏感读取已关闭 | — | 将 SSH 公钥添加至当前账户，可能授予服务器文件访问权限。 |
| `client_create_subuser` | client.subusers | client | destructive | 启用 | — | 邀请服务器子用户，并授予列出的权限。 |
| `client_create_task` | client.schedules | client | destructive | 启用 | — | 在计划中新增一个任务，计划启用时会自动执行。 |
| `client_decompress_file` | client.files | client | write | 启用 | — | 解压指定归档，可能覆盖目标目录中同名文件。 |
| `client_delete_api_key` | client.api_keys | client | destructive | 依赖不可用 client_list_api_keys | client_list_api_keys | 按标识符撤销 API Key，操作不可逆。 |
| `client_delete_backup` | client.backups | client | destructive | 启用 | — | 永久删除指定备份，删除后无法从此备份恢复。 |
| `client_delete_database` | client.databases | client | destructive | 启用 | — | 永久删除数据库及其中全部数据。 |
| `client_delete_files` | client.files | client | destructive | 启用 | — | 永久删除指定文件及目录，目录内容会一并删除。 |
| `client_delete_schedule` | client.schedules | client | destructive | 启用 | — | 永久删除计划及其任务。 |
| `client_delete_subuser` | client.subusers | client | destructive | 启用 | — | 撤销子用户对服务器的全部访问权限。 |
| `client_delete_task` | client.schedules | client | destructive | 启用 | — | 从计划中删除指定任务，后续执行顺序可能改变。 |
| `client_download_backup` | client.backups | client | sensitive | 敏感读取已关闭 | — | 获取临时 HTTPS 下载链接，包含敏感签名，请勿转发。 |
| `client_download_file` | client.files | client | sensitive | 敏感读取已关闭 | — | 获取文件的临时签名下载链接，请勿转发。 |
| `client_execute_schedule` | client.schedules | client | destructive | 启用 | — | 立即提交计划中的任务，可能造成停机。 |
| `client_get_account` | client.account | client | read | 启用 | — | 查询当前账户基本信息，隐藏邮箱和密钥。 |
| `client_get_backup` | client.backups | client | read | 启用 | — | 查询指定备份的完成时间、成功标志、大小和校验信息。 |
| `client_get_resources` | client.resources | client | read | 启用 | — | 查询运行状态、CPU 使用率及内存和磁盘用量（字节）。 |
| `client_get_schedule` | client.schedules | client | sensitive | 敏感读取已关闭 | — | 查询完整计划及其任务载荷，可能包含敏感内容。 |
| `client_get_server` | client.servers | client | read | 启用 | — | 查询服务器基本信息和资源配额，不返回环境变量。 |
| `client_get_subuser` | client.subusers | client | sensitive | 敏感读取已关闭 | — | 查询一个子用户的账户与授权信息。 |
| `client_list_allocations` | client.allocations | client | read | 启用 | — | 查询服务器网络地址、端口及主分配。 |
| `client_list_api_keys` | client.api_keys | client | sensitive | 敏感读取已关闭 | — | 查询账户 API Key 标识和描述，不返回密钥值。 |
| `client_list_backups` | client.backups | client | read | 启用 | — | 分页查询已有备份，即使新增配额为零也可查询。 |
| `client_list_databases` | client.databases | client | read | 启用 | — | 列出服务器数据库，排除密码和关联凭据。 |
| `client_list_files` | client.files | client | read | 启用 | — | 列出目录内的文件、目录及元数据，不读取文件内容。 |
| `client_list_schedules` | client.schedules | client | read | 启用 | — | 列出计划与下次执行时间，不返回任务载荷。 |
| `client_list_servers` | client.servers | client | read | 启用 | — | 分页列出当前用户可访问的服务器和短标识符。 |
| `client_list_ssh_keys` | client.ssh_keys | client | sensitive | 敏感读取已关闭 | — | 查看当前账户的 SSH 公钥名称及指纹。 |
| `client_list_subusers` | client.subusers | client | sensitive | 敏感读取已关闭 | — | 查询服务器子用户及其权限。 |
| `client_list_variables` | client.startup | client | read | 启用 | — | 查询启动变量名称、编辑权限及规则，隐藏变量值。 |
| `client_pull_file` | client.files | client | write | 启用 | — | 请求翼龙节点从公开 HTTPS 地址拉取文件，返回请求提交状态。 |
| `client_read_console` | client.websocket | client | sensitive | 敏感读取已关闭 | — | 短时连接 Wings 获取日志片段，返回后关闭连接，不返回认证令牌。 |
| `client_read_file` | client.files | client | sensitive | 敏感读取已关闭 | — | 读取 UTF-8 文本前 64 KiB 内的指定行。version 为空表示未读取完整文件。 |
| `client_reinstall_server` | client.settings | client | destructive | 启用 | — | 重新安装服务器，可能覆盖已有文件并导致停机。 |
| `client_remove_ssh_key` | client.ssh_keys | client | sensitive_write | 敏感读取已关闭 | — | 从当前账户移除对应指纹的 SSH 公钥。 |
| `client_rename_file` | client.files | client | write | 启用 | — | 在同一目录中将 name 重命名为 new_name。 |
| `client_rename_server` | client.settings | client | write | 启用 | — | 更改服务器显示名称。 |
| `client_restore_backup` | client.backups | client | destructive | 启用 | — | 提交备份恢复任务，可能覆盖或删除现有文件。返回提交状态。 |
| `client_rotate_database_password` | client.databases | client | disruptive | 启用 | — | 轮换数据库密码，现有应用需更新连接配置，新密码请在面板查看。 |
| `client_send_command` | client.console | client | disruptive | 启用 | — | 发送游戏控制台命令，返回提交状态，不返回控制台输出。 |
| `client_server_activity` | client.servers | client | read | 启用 | — | 分页查看服务器活动类型和时间。 |
| `client_server_power` | client.power | client | disruptive | 启用 | — | 提交电源操作，accepted 仅表示面板已接收。 |
| `client_set_allocation_note` | client.allocations | client | write | 启用 | — | 更新指定端口的用途说明。 |
| `client_set_primary_allocation` | client.allocations | client | disruptive | 启用 | — | 更改主网络分配，可能影响连接地址。 |
| `client_show_permissions` | client.account | client | read | 启用 | — | 查看面板定义的权限目录，不代表当前用户实际授权。 |
| `client_toggle_backup_lock` | client.backups | client | write | 启用 | — | 切换备份锁定状态，重复调用会反向切换。 |
| `client_unassign_allocation` | client.allocations | client | destructive | 启用 | — | 释放指定端口分配，已有连接可能中断。 |
| `client_update_docker_image` | client.settings | client | disruptive | 启用 | — | 更改服务器运行镜像，下次启动生效。 |
| `client_update_schedule` | client.schedules | client | destructive | 启用 | — | 替换计划配置，启用后会按时运行计划内的任务。 |
| `client_update_subuser` | client.subusers | client | destructive | 启用 | — | 完整替换子用户权限。 |
| `client_update_task` | client.schedules | client | destructive | 启用 | — | 替换指定任务的动作、载荷和执行延迟。 |
| `client_update_variable` | client.startup | client | write | 启用 | — | 修改启动变量，下次启动时生效。 |
| `client_upload_file` | client.files | client | sensitive_write | 敏感读取已关闭 | — | 获取临时上传链接，实际上传由客户端完成。 |
| `client_write_file` | client.files | client | write | 启用 | — | 完整写入小型文本文件。提供 expected_version 可阻止覆盖已变化的内容。 |
| `compare_server_configuration` | composite.configuration | client | read | 启用 | client_get_server、client_list_allocations、client_list_variables | 比较两台服务器的配额、端口与启动变量定义。仅返回差异，信息不足时 equal 可为 null。 |
| `diagnose_server` | composite.overview | client | read | 启用 | client_get_server、client_get_resources | 检查暂停、安装、运行状态及内存和磁盘占用，达到配额 90% 时提示，缺失指标标为未知。 |
| `get_server_capabilities` | composite.overview | client | read | 启用 | client_get_server | 查询面板报告的用户权限、安装状态及功能配额。null 表示未知，* 表示全部面板权限。 |
| `get_server_configuration` | composite.configuration | client | read | 启用 | client_get_server、client_list_allocations、client_list_variables | 查询资源及功能配额、网络端口、启动变量名和可编辑性，隐藏变量值和端口备注。 |
| `get_server_overview` | composite.overview | client | read | 启用 | client_get_server、client_get_resources | 汇总服务器资源配额和实时用量。 |
| `list_servers_with_status` | composite.overview | client | read | 启用 | client_list_servers、client_get_resources | 分页查询服务器及实时资源，每次最多并发 4 个查询，失败时保留其他服务器的结果。 |
| `map_server_identifier` | composite.overview | both | read | 启用 | application_get_server、client_get_server | 用双 Key 将管理端数字 ID 映射为 Client 短标识，完整 UUID 不匹配即失败。 |
| `restart_and_wait` | composite.maintenance | client | disruptive | 启用 | client_get_server、client_get_resources、client_server_power | 提交一次重启并等待恢复运行，观察到状态迁移或运行时长重置后才确认完成，超时返回 unknown。 |
| `search_server` | composite.overview | client | read | 启用 | client_list_servers | 按名称、短标识或 UUID 搜索有权访问的服务器，返回匹配项、查询步骤及续查页 next_page。 |
| `update_config_and_restart` | composite.maintenance | client | disruptive | 启用 | client_get_server、client_list_files、client_write_file、client_server_power | 按版本检查创建或覆盖小型文本配置，写后核对内容再提交重启，返回各步骤状态，不返回文件内容。 |
