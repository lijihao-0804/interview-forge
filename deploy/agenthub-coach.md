# 站点教练会话接入

## 第一阶段的边界

生产基线是 InterviewForge e2e32a4c9。默认 IF_CHAT_BACKEND=legacy，保留普通聊天、原来的 IF_AGENTHUB_HINT_ENABLED 和 146 题专用提示校验。IF_CHAT_BACKEND=agenthub 只影响新会话，须在服务端配置独立随机密钥 IF_COACH_TOKEN，与平台的 AGENTHUB_COACH_TOKEN 一致。密钥只用于回环接口，不复用 MCP 或普通用户凭据。第一阶段仅提供本地绑定验收，尚未开放对话生成，生产保持默认值。

站点先从登录态取得用户，核对其学习库中的会话，再使用认证库中的该账号绑定。站点新教练会话的 coach_ 前缀用于标记固定后端。缺少绑定、账号停用、密钥错误或远端失败时禁止自动转交其他模型。切回 legacy 后仅新建会话走旧路径。

- 用户首次新建教练会话时分配随机主体 UUID，每个站点会话单独分配 conversation_id。仅向浏览器返回站点原会话结构。
- 首次有效请求按完整 client_request_id 和既有正文、模式、页面、附件指纹持久化随机 32 位小写十六进制 client_token。相同键不同指纹返回 409。建会话失败后重试使用同一映射。
- 创建平台 Thread 时调用 PUT /api/v1/coach/conversations/{conversation_id}，空请求体，固定回环地址。服务端只设置专用 Bearer 和 X-Coach-Subject，不转发浏览器凭据。确认 conversation_id 匹配并锁定 thread_id 后才允许后续使用。当前绑定完成返回 503 coach_turns_pending，不扣配额、不发正文、不生成学习记录。

## 备份与数据保留

认证库新增 coach_subjects、coach_conversations、coach_requests。映射不含原始消息、附件、密码或平台密钥，不进入学习库导出。站点请求号、指纹和内部随机标识按账户隔离，保留到清理相应绑定或删除账号，认证库外键级联删除。停用账号阻断新绑定和请求。站点级联操作不代表删除了平台数据。若本地会话创建中断，可能留下不可由站点访问的空绑定，不可自动复用或重新分配。

恢复时应保留匹配的认证库、学习库和专属平台库。不得根据浏览器传入的主体或平台标识重建丢失映射。此阶段不调用付费模型，不部署或写入线上数据。

## 本地验收

tests/test_coach_bindings.py 使用两个合成账号及 httpx.MockTransport。检查跨用户拒绝、伪造标识、响应丢失、并发重复、同键异参、重定向、停用账号、绑定丢失和旧提示重放。tests/test_agenthub_hot100_hint.py 保留第 146 题回归样例。真实平台联调和模型教学质量需要另行验证。
