# 站点教练会话接入

## 启用范围

生产基线是 InterviewForge e2e32a4c9。默认 IF_CHAT_BACKEND=legacy，保留普通聊天、原来的 IF_AGENTHUB_HINT_ENABLED 和 146 题专用提示校验。IF_CHAT_BACKEND=agenthub 只影响新会话，须在服务端配置独立随机密钥 IF_COACH_TOKEN，与平台的 AGENTHUB_COACH_TOKEN 一致。密钥只用于回环接口，不复用 MCP 或普通用户凭据。

站点先从登录态取得用户，核对其学习库中的会话，再使用认证库中的该账号绑定。coach_ 前缀标记新教练会话候选。第一条请求如果需要旧提示、代码附件、相关页面、学习数据、显式记忆或站点操作，就将该会话固定到旧路径。已由平台接管的会话如需尚未开放的上下文，返回 409 并提示新建会话。缺少绑定、账号停用、密钥错误或远端失败时禁止自动转交其他模型。切回 legacy 只影响新会话。

- 用户首次新建教练会话时分配随机主体 UUID，每个站点会话单独分配 conversation_id。仅向浏览器返回站点原会话结构。
- 首次有效请求按完整 client_request_id 和既有正文、模式、页面、附件指纹持久化随机 32 位小写十六进制 client_token。相同键不同指纹返回 409。建会话失败后重试使用同一映射。
- 创建平台 Thread 时调用 PUT /api/v1/coach/conversations/{conversation_id}，空请求体，固定回环地址。服务端只设置专用 Bearer 和 X-Coach-Subject，不转发浏览器凭据。确认 conversation_id 匹配并锁定 thread_id 后才允许后续使用。

## 普通聊天和恢复

原请求台账事务内保留额度。在首次模型提交前标记本轮待核对，向同一平台会话只传 input_text 和 client_token。读取响应头后先保存 Run、Turn，核对 Thread、实际模型版本和事件序号，只向浏览器转发文本。站点用 Run 终稿和用量在同一事务内保存正式消息与重放凭据。已完成请求从本地重放。

- 收到运行编号后，断线、终稿落库失败或重新打开同一标签页均按原 Run 恢复。GET 状态不会触发新模型调用。相同请求再次提交时，只读原 Run 或按 after_sequence=0 续接。平台会省略未持久化的增量，最终以终稿为准。
- 丢失响应头时，站点保留原请求与额度，阻止同会话新请求。浏览器只允许用原请求恢复。平台需要按同一 Thread 和 client_token 去重。没有运行编号时无法确认取消，不能承诺已停止或自动退款。
- 主动停止使用 POST /api/chat/sessions/{session_id}/requests/{client_request_id}/cancel，正文为空对象。站点按登录账号反查原 Run。只有确认 FAILED 或 CANCELLED 后才退回原计费日的额度并封存请求。未知结果或需要人工处理时保留待核对状态。不要通过改键、清空映射或改后端来重试。

## 备份与数据保留

认证库新增 coach_subjects、coach_conversations、coach_requests、coach_legacy_sessions 和 coach_runs。映射不含原始消息、附件、密码或平台密钥，不进入学习库导出。站点请求号、指纹和内部随机标识按账户隔离，保留到清理相应绑定或删除账号，认证库外键级联删除。停用账号阻断新绑定和请求。站点级联操作不代表删除了平台数据。若本地会话创建中断，可能留下不可由站点访问的空绑定，不可自动复用或重新分配。

恢复时应保留匹配的认证库、学习库和专属平台库。不得根据浏览器传入的主体或平台标识重建丢失映射。此阶段不调用付费模型，不部署或写入线上数据。

## 本地验收

tests/test_coach_turns.py 检查连续三轮、稳定请求号、额度、重放、浏览器断开、上游断流、落库失败、跨用户取消和原提示回退。tests/test_ai_assistant_recovery.js 检查表单与恢复按钮。短测使用合成数据，不替代两端真实教学质量评测。

tests/test_coach_bindings.py 使用两个合成账号及 httpx.MockTransport。检查跨用户拒绝、伪造标识、响应丢失、并发重复、同键异参、重定向、停用账号、绑定丢失和旧提示重放。tests/test_agenthub_hot100_hint.py 保留第 146 题回归样例。真实平台联调和模型教学质量需要另行验证。
