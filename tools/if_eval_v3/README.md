# InterviewForge 合成浏览器执行器

这是独立的操作员工具。站点不导入此包，不提供评测路由，也不从普通聊天中选取样本。不要将工具、登录材料、批次目录、题包或证据放进静态发布目录。安装 Playwright、Chrome 和 FFmpeg，Windows 还需 PowerShell 7。Python 使用站点开发环境。

## 本机短测

```sh
python -m pytest -q tests/test_if_eval_v3.py
python -m tests.coach_eval_v3_browser --visibility
python -m tests.coach_eval_v3_browser --wav /private/synthetic.wav
python -m tests.coach_eval_v3_browser --wav /private/synthetic.wav --controls
python -m tests.coach_eval_v3_browser --wav /private/synthetic.wav --projects
```

第一条检查清单、授权和失败处理。`--visibility` 仅使用回环替身，连续两次只返回文字，再分别在桌面和窄屏中返回长正文与可操作的图。前两题应记录缺图，后两题必须取得实际绘制时间和步进证据。后三条启动回环站点、临时身份库、两个普通账号和本机替身，分别验证三条链路、组件交互和六个独立项目面试。输入必须是经授权的合成语音。浏览器不使用真实麦克风。只有另经批准的本机联调才传 `--connection`，仅接受回环 18184、临时描述文件和隔离的合成上游。现存的联调交接文件会阻止再次触发。不要在本机短测中使用正式清单。

## 独立批次

外部操作员准备一个私有目录，并在一次评测的所有分批和进程之间复用它。调用 `batch.run(spool, manifest, expected_sha256, execute_one, approved_batch=(run_key, kind, count))`。摘要和批准范围由独立审批渠道提供。清单为 UTF-8 JSON，包含 `v=3`、`run_key` 及 `cases`。每项包含以下字段。

- `case_key` 为小写 UUID4。按序交替 `width` 1280、390，分别绑定本轮不同的合成主体。各批都从 1280 开始。
- `kind` 为 text 或 ui 时只另传 `prompt`。不接受答案、评分规则、用户身份、提示词模板或脚本。前端执行器按实际组件类型选择或步进。
- voice 另传 `wav` 和 `sha256`。仅接收同级单声道 16 kHz PCM16LE WAV，0.1 至 25 秒。网页收到的模拟麦克风流经真实音频处理后再走本站 WebSocket。

本轮执行器可由受信操作员显式指定 `run(..., round_channel="project", approved_batch=(run_key, "voice", count))`。参数不进入 V3 清单、浏览器或站点接口，`count` 必须与批准的清单行数完全一致。只读预检使用同一 `round_channel` 调用 `read_plan`。

| round_channel | 清单 kind | 每轮上限 | 材料 |
| --- | --- | ---: | --- |
| text | text | 10 | 仅文字 |
| ui | ui | 10 | 仅文字 |
| project | voice | 8 | 每条都需要 brief |
| oral | voice | 6 | 不允许 brief |

四个通道共用本轮独立的受限目录，每个通道在首次登录前独占写入一次预留记录。发生中断、额度不足或其他失败都不能换清单、切回默认模式或换目录补跑。上述上限只约束操作员执行器，原站点和平台预算、逐题授权、一次激活与身份检查仍然生效。

语音可选 `brief`，只含 `role`、`material` 和固定的 `style="project"`。仅限新建的合成单行材料，角色不要带首尾空白。允许多个独立激活键引用同一段合成 WAV。浏览器逐题开启岗位模拟面试、填入该题材料、勾选授权。只有实际观测到 ready 之后且音频之前唯一一条与批准内容完全相符的授权事件才记录顶层 `brief_consent=true` 和 `brief_sha256`。摘要输入只含这三个字段，使用 `json.dumps(brief, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")`。缺同意、串题或内容改变均拒绝，原始材料不复制到索引。首轮回答在 `answer` 中，对应 `ws.practice_round=1`。

默认分别审批文字、界面和语音，单批最多 12、8、6 条。正式启动前核准部署版本、预算、剩余额度、账户和预期清单。数量限制不能替代预算审批。不得在新的执行目录重跑已激活的清单。操作员回调在完成身份、额度核查后调用 `browser.execute(browser, origin, accounts, lookup, case, dest, evidence)`，浏览器使用独立 Chrome 实例，保留 TLS 校验。账户由站点运维独立创建和清理，只使用本批次的合成账号。账号密码仅在操作员内存中使用。受限的 `lookup` 调用由可信通道转到站点侧 `receipts.Roster.read`，固定本轮两个新建的账号名及数据库 ID。禁止从题包、用户页面或请求头获取身份表。

每条在登录前写独占激活文件。异常退出后该键仍作已使用处理，失败不重发。生产仅用只读状态、历史和账本核验；本地额外在确认结算后检查原键重放。语音每轮一个面板，保存对账后立即关闭。保留文字及 UI 的服务端绑定直到独立核验，办结后由站点运维撤销、停用并复查。不要清除必要审计记录。

## 图文结果与停止条件

站点的计时从浏览器提交事件开始。`echoFrame` 是本人消息可见，`firstDelta` 是收到增量，`firstContent` 是增量出现有效正文，`answerFrame` 才是助手正文实际命中可见区域的首帧。首个段落比视口还高时，采集器核验屏幕内字符，不能只看整段的首字符。流中断后，若原请求已完成且历史取得匹配的消息编号，分别记 `recovered` 和 `recoveredFrame`。恢复不会补造 SSE 终态，缺失终态仍记为 `no_terminal`，不重发。

站点的 `done` 表示终稿到达，`finalFrame` 要求终稿正文的字符实际进入视口。长回复的图可能把正文推到屏幕外。遇到这种情况，UI 仍须核对历史、原文、身份和正式回执，随后独立观测图的真实绘制。未观察到的时间保持缺失。只有图在视口中实际命中才写入 `renderFrame`。当需要滚动才能看到图时，`first_component.revealed` 会记录滚动请求。

每个组件先拍当前选择，再操作并拍新选择。表格对准选中行的首列，步骤和柱图对准选中项，推演对准活动单元格，最短路对准实际图形。浏览器在滚动后等待两帧，检查聊天区、局部滚动容器与遮挡，在受限的 `components` 中记录 `before_visible` 和 `after_visible`。长表的其余列和图下方的距离表可能仍需滚动，完整内容以同一回执的组件数据和文本为准。截图定位不回填或更改首帧时间。

本机可分别运行 `python -m tests.coach_eval_v3_browser --delivery`、`--visibility` 和 `--controls`。三者只用回环替身、临时普通账号和独立数据库，不需要语音文件。第一个命令覆盖长组件、键盘、重放、重置及历史刷新。

缺少正式组件记录为 `no_component`。已收到组件却未能观测到绘制记为 `component_render_timeout`。已绘制但无法完成操作则单独记录交互失败。以上均保留原成绩，不能合并为身份错误。外层调度器不应通过连续超时次数推断越权，也不能进入下一题的执行回调才做停批决定。身份、归属、隔离、重复、撤销或额度检查失败时，执行器会在下一题激活前停止。

## 证据

本机使用 `python -m tests.coach_eval_v3_browser --terminal` 可检查空答、退款、可见提示与分片正文。V5 联调加 `--v5-output`，将证据单独放在 `output/if-eval-v5/`。原 V3 的成功回执和通道限制保持不变。

- 未见终稿时，驱动以原键只读查询本站状态，并验证另一账号不能查阅。受限的 `evidence.json` 用 `failure` 记录允许公开的原因枚举、提示可见性与结算状态。已确认中断时，独立的 `failure-binding.json` 仅供操作员核账，不计为成功证明。不得把缺失的响应当作已退款，或自动重新提交。
- 合成语音另存 `audio-timing.json`。输入、实际上行、下行和播放录音分别用 10 ms 帧、PCM16 均方根大于 150 统计首末有效帧和最长内部静音。语音内部的安静片段可能包含自然停顿。队列最大调度间隔独立计算。浏览器还将实际成功入队的样本与下行逐字节核对，只允许省去起始最多 60 ms 的数字零，记录播放源结束计数。以上均不能判定口述语义是否正确。

本机联调可加 `--v4-output`，将新证据写入 `output/if-eval-v4/`。只在已批准的回环联调中传入 `--connection`。若对应目录已有 `dev-links.json`，驱动会在派发前拒绝启动，保留原文件。

每题独立目录保存 `evidence.json`、`receipt.json`、截图和受限对账。只用 `index.json` 中的原始文件摘要校验，缺失不能补派或回填。身份最小数组 `proof.json` 每项含 case_key、subject_id、conversation_id 和 run_id，语音使用 voice_singleton=true 替代 run_id。纯本地动画保留 site_animation 标签，不伪造 Run。

- 文字计时区分 TTFB、回显、首增量、首个可见正文和终稿。UI 的 renderFrame 从原生提交到首个实际组件在视口命中可见的动画帧，first_component.interacted 记录是否已经进入交互环节。
- 语音证据区分源 WAV、解封后的 PCM、实际上行帧。首声取提交到浏览器输出节点首个有效声音事件，非物理扬声器计时。playback.webm 采集自浏览器播放节点，playback.wav 为其 24 kHz 单声道解码副本。播放证据可能含前后静音，不替代原始输入。
- 驱动逐字比对最后一次转写、正式终稿及各自显示的文本。已有首声但后续播放失败时记为 `playback_incomplete`，仍保留录音。用 `python -m tests.coach_eval_v3_browser --spoken --wav <合成语音.wav>` 在本机回环验证两段播放与中途故障，输入为 16 kHz 单声道 PCM16 WAV，前 0.1 至 0.8 秒须含有效语音。此模式禁止外接服务。
- 受限工件含合成输入、终稿和必要的运行标识，禁止写进公共报告、Git 或常规日志。清理前核实独立批次对账及权限。
