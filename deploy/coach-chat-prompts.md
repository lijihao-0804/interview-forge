# InterviewForge 对话与学习诊断的提示词边界

## 用户发出问题后谁决定回答

| 入口 | 站点发送的内容 | 负责生成或执行的组件 |
| --- | --- | --- |
| 独立页、抽屉、迁移前的普通会话和固定旧会话续问 | `api/routers/chat.py` 核验账号、会话、原键和额度。`ai/chat/coach_turns.py` 通过 `coach_client.py` 传本次问题、稳定请求号及允许的本轮字段 | AgentHub Coach 决定文字、教学策略、代码静态诊断和视图。缺配置或明确停用会拒绝新生成。旧回执可核对，不把旧历史搬到新线程 |
| 原题动画、重播与「问原题」 | `ai/chat/coach_player.py` 只解析公开目录和当前已授权会话里有限的题目线索。问原题只填公开题名草稿 | 本站播放器即时展示，无模型调用。「问这步」经用户选择、预览、发送，再由 `coach_selection.py` 反查正式回复 |
| 新会话首条「本题提示」 | `ai/chat/agenthub_hint.py` 只发核准的公开题号和固定要求。必须对应题库页面、提示模式、无选区和附件 | 专用 AgentHub 版本通过 MCP 读取公开题目。站点核对运行状态、一次工具调用、题号、来源和单行提示。失败用目录提示，标记来源，禁止二次调用 |
| 学习数据和动作 | `coach_learning.py`、`coach_profile.py` 仅据登录身份、权限、明确请求和授权版本生成最少的签名事实。画像单发。操作要经过 `coach_actions.py` | AgentHub 解释事实或核对确定性提议。仅站点在用户确认后处理动作。回复、演示和模型生成代码没有执行权 |
| 语音问答和模拟面试 | `ai/chat/voice_relay.py` 中转独立绑定的当轮语音和受限事件。只有明示同意后才逐轮附同一份岗位和自选片段。停止先本地静音，关闭撤销 | AgentHub 管理转写、意图、追问、复盘和合成。独立于文字聊天、简历文件和学习记录。站点不把音频、字幕或复盘写进普通历史 |
| 一键学习诊断 | `api/routers/analytics.py` 的 `POST /api/coach/analyze` 接收空请求，由 `analytics/context_compiler.py` 编译本人统计，`ai/tasks.py` 校验投影后排队。兼容入口在 `server/study_server.py` | 这是现有的独立任务。按原开关和配额使用站点诊断提供方或规则分析。`/api/coach/context` 只编译预览。测试使用替身 |
| 管理员测试模型 | `api/routers/admin_ai_config.py` 经 `ai/providers/openai_compatible.py` 或 `native.py` 发固定简短的 OK 探测 | 独立配置检查，不携带聊天或学情。本轮未调用 |

表中 Python 路径以 `interview_forge/` 为根。历史 `ai/chat/prompts.py`、`context_builder.py`、`quote_selection.py`、`tool_orchestrator.py` 和 `ai/memory/extractor.py` 仍供旧服务与离线测试使用。线上聊天路由不调用旧模型工厂、旧记忆推断或自动降级生成。独立场馆服务、构建脚本、离线 voice_lab 与评测工具不参与对话，本次未修改或运行。

## 提示和证据规则

* `coach_context.py` 复用站点路径规范化。独立聊天、历史、私人资料、后台和账号页不自动提供选区。公开页只给必要的题号、摘要、标题和选区，不给 URL、身份或路径。选区与附件按用户材料处理，没有授权效力。旧请求先按原始指纹重放，再过滤新请求。浏览器清空预览不会消除已经正式提交的消息。
* 固定提示只要求一个能验证的起步操作。题目里的命令、个人进度和整段解法均不属于任务。JSON 禁止重复字段、额外键、控制字符和疑似敏感信息。话术质量仍须用正式生成评价。
* 独立诊断的 `ai/prompts.py` 使用 `coach-analysis-v2.5`。用户可以限定时间与目标。判断只依据这次提供的统计。区分练习轮次、题数、提交数、缺源和取样。通过不代表独立掌握，未作答或未观察到不应判错。通用建议标为启发式，证据不足时降低置信度。
* `ai/context_projection.py` 将目标、可用时间、偏好语言限制在编译器已有的三项，检查疑似敏感值，转义 JSON 标签边界，原请求与修复请求都计入各自预算。`ai/generation.py` 最多允许一次独立格式修复。`ai/validation.py` 校验支持引用属于本次可用集合、输出字段及隐私。程序能验证引用存在，无法单凭编号证明文字推论正确。

## 普通回答的完整性

普通聊天把当前问题交给 Coach。站点不追加字数、句数或最大输出词元要求。用户明确索要解题提示才进入提示模式。讨论浏览器错误提示或提示词工程时仍用普通问答。固定首轮「本题提示」专用接口要求单行中文并验证长度不超过 180 个字符，超限时使用已有静态提示。该限制仅作用于此入口。

* 超过 12,000 个 Unicode 码点的草稿留在输入框，提示分段，发送前拦截。HTTP 请求体上限 160 KiB。代码附件另限 8,000 字符和 200 行。这些检查针对输入。
* 站点转发时使用 55 秒 HTTP 流读取超时和 2 秒连接超时。连接异常进入原请求核对。提交成功必须核对绑定和最终 Run。若终稿比已发前缀长，追加完整后缀。若不一致，重新读取正式历史。浏览器在收到完成事件时才结束正文渲染。
* 新 AgentHub 回答原样落库，保留首尾换行、代码缩进。旧账本按原记录还原空白，已有历史不重写。表格内联代码或转义竖线保留在原单元格，多出的列合入末格，避免隐藏正文。
* `python -B -m tests.coach_text_continuity` 在回环站点和 Chrome 中检验超长草稿、Unicode 边界、超过 14,000 字符的合成回答、表格、代码、历史与原键重放。上游已经提前结束的文本无法由站点补写，需另核查平台的生成与停止记录。

## 交互设计与核验

1. 参考 [Vercel AI SDK 发送流程](https://github.com/vercel/ai/blob/05831f13a5d7aa722958bef5fc0406181dcee75c/packages/ai/src/ui/chat.ts#L740-L775) 和 [Chatbot UI 临时消息](https://github.com/mckaywrigley/chatbot-ui/blob/81328b61d2a4ab597a7a057be70e785cf756d9f8/components/chat/chat-hooks/use-chat-handler.tsx#L191-L267)。提交时在同一个事件里锁定按钮并显示本人气泡，随后读取上下文和核验身份。等待首字和已经收到增量分开显示，终稿才解析 Markdown。辅助技术只收到状态与完成提示。
2. 参考 [LibreChat 消息变更](https://github.com/danny-avila/LibreChat/blob/f445c04b73675af84b80c66b4fa9c62a919620a8/packages/chat/src/core/chat.ts#L660-L734)。只撤回本次尚未发送的节点。派发后遇到断线先查原键，保留未知态，拒绝访问时立即清空。重放不按文本去重，不把正文、代码或选区写入浏览器回执。
3. 参考 [assistant-ui 滚动行为](https://github.com/assistant-ui/assistant-ui/blob/2cbc31298853743dce995ecc7c64e5c738aae4df/packages/react/src/primitives/thread/useThreadViewportAutoScroll.ts#L64-L113)。发送时回到最新消息。上翻、选区和控件操作优先。播放器按实测高度一次定位，等待命中区域稳定才显示控件。保留隔离 iframe、原有消息来源校验和减少动态效果的偏好。以上项目仅参考实现，无新运行依赖。

`python -B -m tests.coach_interactive_browser --delivery` 在隔离测试站用合成账号和平台替身测量。390 像素点击，1280 像素按回车。分别延迟一次登录核对 650 毫秒和请求发送 250 毫秒，记录提交事件、第一次动画帧回调与调用 fetch 时的 DOM。该指标不包含显示器绘制、真实网络、模型首字或手机实体键盘延迟。另用 `--takeover`、`--layout`、`--questions`、`--motion`、`--audit` 核对播放器、历史和隔离。测试输出在专树的 `output/playwright/`。
