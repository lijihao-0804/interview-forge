# Hot100 公开题目提示

限定于 Hot100 标准题解页。已登录用户在「提示」模式的新会话首轮发送「本题提示」，页面应带题号、标准路径与 client_request_id。选区、章节摘录、代码、其他提示词和后续对话继续走原聊天链路。

## 部署约定

- 使用独立 AgentHub 版本 b3f40ea32e498c32fa43cbf23b1e430ba9ae21e4。专用低权限系统用户和 PostgreSQL 数据库，先运行 alembic upgrade head 和 scripts.bootstrap_checkpoint。仅本机 127.0.0.1:18084，同步执行，不启用队列、检索模型预热、私网 MCP 或明文凭据兼容。禁止反向代理管理面。
- 系统服务 if-agenthub-hint 读取 /etc/if-agenthub-hint/agenthub.env。InterviewForge 的专属 zz-agenthub-hint.conf 只加载同目录 forge.env。配置均由 root 私有保管。先生成独立高熵 IF_HINT_MCP_TOKEN，保持 IF_AGENTHUB_HINT_ENABLED=0，重启站点以提供带 Bearer 认证的 POST /mcp/learning。
- 在专属 workspace 导入 https://hot100.xyz/mcp/learning 的 get_problem（READ、LOW、NEVER），只绑定此版本工具。用平台托管的聊天凭据和支持工具的模型，关闭模型重试与长期记忆。发布后将 IF_HINT_WORKSPACE、IF_HINT_VERSION、IF_HINT_EMAIL、IF_HINT_PASSWORD 写入 forge.env，使用专用运行账号。轮换平台凭据时需同步更新专属加密凭据，重新验证版本。
- 确认回调 TLS 和访问策略有效后才启用 IF_AGENTHUB_HINT_ENABLED=1 并重启站点。只传固定问题和题号。总量每滚动 24 小时最多 12 次尝试，沿用原站每用户额度和请求账本。Run 发出前标记不可重发，已完成的相同请求重放已存回复。上游故障、超限、资料编号不符时返回本地题目提示，不再发起模型请求。

## 验收与回退

用专用合成普通账号在 146 题验证一次请求及相同键重放。核对 message.done 的 usage.hint_backend 为 agenthub，hint_run_id 对应相同版本的 SUCCEEDED Run，工具步骤为一次成功的 get_problem，核实题号、用量、历史两条、额度只扣一次。local_catalog 仅代表回退。检查匿名和非法工具参数被拒绝。复核公网与本机 /api/health。

仅关闭接入时将 IF_AGENTHUB_HINT_ENABLED 设为 0 并重启 interview-forge。若需同时关闭 MCP，移走本站专属 drop-in，执行 systemctl daemon-reload，重启 interview-forge 后再停用 if-agenthub-hint。确认生产分支与工作树未被其他人变更后，才可切回上线前记录的原分支及提交并重启。出现新改动时仅回退本次补丁。不得覆盖现有用户数据库。

发布前在服务器私有目录保留 SQLite 在线一致性备份、代码和 unit 配置。发布后保存专属 pg_dump 自定义格式归档、匹配的主密钥、专用配置和版本。恢复演练用独立空库，校验记录与恢复结果，禁止将明文凭据、备份或运行日志提交进仓库。
