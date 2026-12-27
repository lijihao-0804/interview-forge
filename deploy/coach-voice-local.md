# 本机语音对话

公网准入、计时口径和回退步骤见[语音反代验收](coach-voice-proxy.md)。本页的本机测试不会启用生产服务。

登录后在 `pages/ai-assistant.html` 发送键旁打开「语音面试」。点「同意并开始说话」，说完点「说完了」关闭麦克风并提交。每轮最多 30 秒。听到追问后，点「继续回答」作答。只用模拟场景，不要透露真实生产数据或个人隐私。

- 八股问答可以说「请考我数据库的事务隔离级别」。
- 项目深挖可以说「请追问我如何防止订单重复提交」。

点击「打断」先在本地静音并停止已排程的音频，再发取消指令。关闭、隐藏或切换账号会释放设备并撤销面板授权。重新打开需要重新同意。浏览器授予网站的设备权限由用户在浏览器设置中管理。

浏览器返回麦克风许可后，站点先静音并再次核对本次面板的授权，再开始采集。另一设备撤销授权时，站点拒绝后续请求。当前面板约每 2 秒核对一次，包括等待下一轮和查看复盘期间。收到撤销结果或核对失败会清空面板。网络延迟和浏览器调度会影响清空时间。

手动模式从授权复核通过后开始收音，同时领取单次票据、建立连接。上游确认就绪前，录音只在本轮浏览器内存中暂存。若说完时连接仍未就绪，麦克风先关闭，待就绪后依次发出本轮获准材料、音频和一次提交。此时打断会撤销面板，避免未使用的票据影响下一轮。手动和连续模式均限制待发音频最多 3.2 秒。积压超限会停止、清除待发内容并提示用户，不会丢弃开头继续生成。

### 岗位模拟面试

默认使用普通语音。需要连续追问时，勾选「岗位模拟面试」，填写岗位，选择「八股问答」「项目深挖」或「综合面试」。项目或简历摘要可留空。只选取脱敏的职责、决策或验证方法，勿填写真实身份、联系方式、密钥或内部链接。岗位最多 60 个字符，摘要最多 800 个字符，按 Unicode 码点计。编辑任意一项后要重新勾选同意。

开始后可以说「请考我一个线程池的问题」，听完追问再回答。面板展示当前题号、提问方向和建议。有实践线索的作答轮数由平台根据回答中的细节估算，仅供参考，不用于打分。说「结束面试并复盘」听取总结。手动模式最多 12 道题，另留 1 轮复盘。连续模式最多 6 轮，包含复盘。请按最后一轮提示主动说出结束口令。复盘结束后麦克风自动关闭，点「结束并撤销」清空并退出。

开始后岗位、方向和摘要仅用于这一面板。每轮语音就绪后，浏览器在音频前发送一次同一份授权内容。站点核验授权、格式、常见敏感信息与面板绑定，仅保留面板内校验所需的带密钥摘要及剩余轮数，不保存填写的文字。没有文件上传，站点不从个人库提取资料。更换内容须关闭面板并重新授权。过滤无法识别所有个人信息，发送前仍请自行脱敏。

作答太长时，在 30 秒之内说「我还没说完」。只有收到平台同题续答确认后，面板才会显示「等你继续」，关闭麦克风并切为手动模式。点「继续作答」，说「我接着说，……」并补充实质内容。每次提交独立占用一轮，原面板上限不变。单说「继续」不合并。以复盘显示的有效题号为准。旧版服务不提供此标志时不会假定上一段已暂存。

### 连续对话

每次打开默认使用手动模式。勾选「连续对话」并点「同意并开启连续对话」后，麦克风持续开启。选择「面试停顿」可留出约 1.8 秒组织语言，选择「快问停顿」约 0.76 秒。也可点「说完了」提前提交。思考时点「等我说完」可让本轮改为手动提交。麦克风继续收音，满 30 秒仍会提交。点「结束并撤销」退出，每个连续面板最多 6 轮，等待开口约 45 秒后自动退出。

播放时，检测到近端插话会先在本地静音。继续说话会取消原播放并保留新句的开头。短促声音会出现「刚才想插话吗？」。此时收音暂停，短音会被清除，站点不申请新票据。只有本人点「继续听」且原面板授权仍有效，才会从未播位置继续。点「打断」、切号、关闭或撤销后都不会自行续播。接收缓冲有上限，超限时以收到的终稿文字为准。

检测在浏览器本地完成。检测到持续发声后，站点才申请本轮票据并连接上游，送出包含开头在内的语音。开头最多保留约 480 毫秒，包含判断是否有人声的时间。上传通常每包 80 毫秒，末包可以更短。每轮票据只消费一次，已开始但被打断的轮次也计入上限。失败不自动重发。发声检测可能误判附近说话声或复杂回声。建议戴耳机，在安静环境使用。检测模块无法加载时，可关闭面板后改用手动模式。

### 首声与打断的本机对照

准备好下文连续模式的两份合成样音后，执行 `python -B -m tests.coach_voice_latency`。脚本启动隔离的本机站点和回环替身，用真实 Chrome 的 1280、390 像素视口运行。默认将就绪事件推迟 700 毫秒，收到提交后再等 120 毫秒。音频使用合成语音，第一包为 40 毫秒数字静音。另加 `--unprefixed` 可单测没有起始零值样本的语音。两组均可加 `--label before`，从本机 Git 读取 V4 的 `21a46b1e6` 版语音脚本，仅替换测试页的这一项资源。每次校验浏览器实际收到的脚本。结果在 `output/playwright/coach-voice/v5/`。

- 分开查看点击至首个采集帧、输入结束至提交、提交至首个 PCM 包、首包至有效首声。自动判停从最后一次检测到发声算起，样音文件可能另含尾部静音。
- 首声来自增益门之后的 AudioWorklet，沿用原有 RMS 阈值。首包、动画和静音均不计。播放只略过开头最多 60 毫秒的连续数字零，保留弱发声和句中停顿。首次播放预留 6 毫秒，相邻包按音频时钟衔接，断流续接预留 20 毫秒。
- 另测提前结束、打断、无声回复、排队超限和其他设备撤销。运行 `python -B -m tests.coach_voice_split` 覆盖回答中、等待续答、尾音和换号。实际公网和实体硬件耗时需单独验证。

设计参考 [LiveKit 的清空与结束播放](https://github.com/livekit/agents/blob/main/livekit-agents/livekit/agents/voice/io.py)、[Pipecat 的可中断音频分块](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/transports/base_output.py)、[Web Audio 播放时钟](https://webaudio.github.io/web-audio-api/#dom-baseaudiocontext-currenttime) 和 [WebRTC NetEq 的缓冲策略](https://webrtc.googlesource.com/src/+/refs/heads/main/modules/audio_coding/neteq/g3doc/index.md)。继续复用站点的 WebSocket 与本地 WebRTC VAD，无新服务或线上依赖。

## 启动和验证

站点和 AgentHub 都只绑定本机回环地址。站点默认关闭语音。本机检查默认使用替身，不调用付费模型。真实模型联调单独授权、手动执行。沿用站点 Python 环境和 requirements-server.txt。请使用隔离的临时认证库及学习库，不要复用日常站点或生产登录态。

- 通过 `IF_VOICE_ENABLED` 开启本机语音，使用 `IF_CHAT_BACKEND` 选择 AgentHub，并配置匹配的服务端 `IF_COACH_TOKEN`。凭据只留在受信进程，不要放入 URL、客户端、日志或仓库。
- 带编号的语音项目资料另需配置 `IF_VOICE_SOURCE_KEY`，文字资料需 `IF_COACH_LEARNING_KEY`。参见[服务认证与材料签名](agenthub-coach.md#服务认证与材料签名)。运行 `python -m tests.coach_intent_browser` 可离线核验岗位预填、取消和切号，运行 `python -m tests.coach_project_delivery_browser` 可检查授权后的文字和语音。后者可选用 `--synthetic-loopback` 指定一次性本机描述文件，字段为 `base_url`、`token`、`learning_key`、`voice_source_key`，仅允许专用合成环境 `http://127.0.0.1:18184`。
- `IF_COACH_LOOPBACK_PORT` 只接受 1024 至 65535 的数字端口。设定后，本进程的 Coach HTTP 和语音 WS 使用同一回环地址。请核对目标是本次联调专用的 AgentHub 实例。
- 站点的 `POST /api/chat/voice` 用于面板授权、领票、关闭或撤销。`/api/chat/voice/stream` 每次连接只承载一轮。浏览器先传单次票，服务端完成独立的 Coach 绑定后才接通 AgentHub。一个账号同一时间只允许一个面板，最长 15 分钟。票据 15 秒失效，不可重放。未提交时关闭也不会生成新请求。
- 同一面板复用独立语音会话和用户主体，每轮使用新请求号。普通语音只临时使用该面板最近一道助手追问衔接下一轮。授权面试还使用本次选定的内容与临时面试进度。站点不自动上传前轮文字、简历全文、聊天历史、选区、附件、记忆或学习记录。录音时上轮已完成的回答仍在屏幕上可见，提交即清除。本站只保存绑定和控制所需的摘要，不保存录音、转写或回答。平台保留策略由 AgentHub 管理。撤销先在本站阻断会话，平台撤销失败沿用现有待办重试。断线不自动重发。语音路由、检索、推理和计量由 AgentHub 负责。

下列检查会自动建立一次性合成账号。Chrome 仅使用虚拟麦克风并禁用扬声器输出。第三项需要另一个已启动的本机 AgentHub FakeProvider，描述文件仅通过参数提供路径，不能传令牌本身。

```sh
python -B -m pytest -q tests/test_coach_voice.py
python -B -m tests.coach_voice_browser
python -B -m tests.coach_voice_browser --connection /path/to/local/connection.json
```

浏览器截图位于 `output/playwright/coach-voice/`。替身检查覆盖传输、状态和打断。若终态已到就不补报首声。静音操作优先，未观察到静音边界时不生成静音时延数值。

### 转写与异常回归

运行 `python -B -m tests.coach_voice_browser --transcripts` 可用隔离的回环替身检查桌面和手机视口。此选项不能与 `--connection` 合用。技术口语、跨行业项目、纠正句和错误前提都使用合成文本。本项核对站点是否原样展示最后一次转写，包括否定、单位和技术符号。识别准确率需要在模型侧另测。

站点参考 [LiveKit 的转写和异常事件](https://docs.livekit.io/agents/build/events/) 与 [Pipecat 的转写确认流程](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/services/stt_service.py)，按现有协议区分转写、生成中的回答和正式终稿。相同轮次的转写更新原位替换。只有收到有效 `done` 时才保留文字终稿。未检测到有效播放或播放失败时，面板提示查看文字。断线或报错会停止录音和播放，清除未完成内容并发起撤销，不自动重发，也不将转写转交文字聊天。

### 连续模式的本机验收

在专用工作树根目录运行 `node tests/test_coach_voice_vad.cjs` 检查静音、稳态音、噪声、脉冲和延迟回声。再运行 `python -B -m tests.coach_voice_continuous` 检查 Chrome 双屏。后者使用站内 `tools/voice_lab/synthesize.py` 通过 Windows 本地语音合成的两段样音。缺少样音时先运行该脚本。测试只连接随机回环端口上的替身，不能传入外部服务地址。

Chrome 检查包括静候零领票、句中停顿 1.24 秒、播放声延迟 120 毫秒并以 38% 增益回送、开口打断、手动结束、快问判停、跨窗撤销、后台和换号释放。计数与时延保存在 `output/playwright/coach-voice/continuous-{1280,390}.json`。近端发声至本地关断从合成插话首个有效输入帧算起，关断至静音从增益归零算到工作线程观察到首个静音参考帧。该值受 40 毫秒采样帧影响，不代表硬件静音时延。

双端联调需要另行启动已授权的 AgentHub 实例。选择连续模式，先静候确认平台没有新增请求，再分别测试面试档和快问档。自动提交会附上 `endpoint_ms`，记录最后一个有效语音帧至本地判停的时间。手动提交不带该值。界面单独显示提交至首声耗时。每轮核对单次票据、同一面板的会话绑定与独立请求号，关闭后核对平台撤销。不要把替身计时计入模型评测。

### 模拟面试的本机验收

准备好连续模式的本机样音后，执行 `python -B -m tests.coach_voice_practice`。该脚本固定使用回环替身，分别在 1280 像素手动模式和 390 像素连续模式完成三轮。检查显式授权、分行填写的姓名与住址拦截、每轮授权与音频顺序、面板绑定和复盘进度。另模拟设备许可迟到、手动空闲与复盘时异地撤销，以及普通连续模式自动结束后的清空。截图位于 `output/playwright/coach-voice/practice-*.png`。替身使用合成转写和回复，不能据此推断模型效果。

本机双端另用合成语音完成了两组真实模型面试，均为手动提交。桌面 1280 像素的供水巡检项目先问职责，再追问跨时间窗口合并告警，最后口述复盘。手机 390 像素的线程池问答从入队顺序追问到任务积压与扩容，再口述复盘。每个面板复用同一独立会话，每轮授权和提交各一次。两面板关闭后，本站活跃面板和撤销待办均为零。

两组从发送提交到 Web Audio 观察到首个有效音频块的耗时分别为 1436、1426、1699 毫秒和 1490、1398、1717 毫秒。使用虚拟音频流，未测试物理麦克风和扬声器。此次两组的实践线索计数均为零，项目复盘仍引用了合成作答中的去重做法。请结合文字和追问理解，不能把计数当作项目经验结论。

## 先前手动模式的合成语音输入与百炼真实模型联调

本次用 Chrome 的 1280 和 390 像素视口完成三轮。桌面前两轮复用同一语音会话，手机视口另开会话。三段合成语音均完成转写和回答，每轮仅提交一次。下表的两组计时均已与 AgentHub 核对。

| 场景 | 结果 | 浏览器首声（毫秒） | 服务端首包（毫秒） |
| --- | --- | ---: | ---: |
| 桌面 · 项目深挖 | 询问在消息通知平台中承担的职责 | 1252 | 1119.93 |
| 桌面 · 接续回答 | 根据消费端按业务编号去重的回答，追问去重记录和业务更新是否在同一事务提交 | 1272 | 1127.87 |
| 手机视口 · 八股问答 | 解释无界队列为何让线程池通常停在核心线程数，并指出任务积压风险 | 1368 | 1256.07 |

浏览器从发送 `commit` 计时，到 Web Audio 输出节点观察到首个有效音频块，包含浏览器播放排程。服务端从 AgentHub 收到有效 `commit` 计时，到通过 WebSocket 发完首个音频块。两者均不含用户说话时间。测试未使用真实麦克风或扬声器，未测设备硬件延迟。三轮结果仅代表本次样例，不能据此估计整体识别准确率或线上延迟分布。

三轮合计估价约 0.04541 元，实际费用以账单为准。结束时两个会话均已撤销，平台活跃绑定为 0，站点撤销待办为 0，临时数据库已清理。

## 复核开场后的接话

本机执行 `python -B -m tests.coach_voice_handoff --before` 与 `python -B -m tests.coach_voice_handoff`。前者从本地 Git 中读取 V5 的两个语音脚本，后者读工作树。两次都使用现有离线语音样本、站点临时库与回环模拟服务。接话段先送一包静音，再送带自然弱起音的语音。额外的 Web Audio 节点只观察输出，不发声，不保存录音。输出位于 `output/playwright/coach-voice/v6/`。

报告分别记录后续文本、首个后续 PCM 包、实际恢复有声、状态标签。输出节点以 RMS 大于 150/32768 判断有声。开场只上报一次首声。排队耗尽至少 250 毫秒且新包至少 40 毫秒时，按冷启动留 6 毫秒排程余量。短缺口或小包保留 20 毫秒余量，连续包按音频时钟紧接播放。所有接话采样原样保留。打断先在本地静音并清空待播节点，再通知后台。

参考 [LiveKit 的播放进度与清空接口](https://github.com/livekit/agents/blob/main/livekit-agents/livekit/agents/voice/io.py)、[Pipecat 输出队列的中断处理](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/transports/base_output.py)、[NetEq 对延迟与抖动的权衡](https://webrtc.googlesource.com/src/+/refs/heads/main/modules/audio_coding/neteq/g3doc/index.md)及 [Web Audio 渲染时钟](https://www.w3.org/TR/webaudio-1.0/#rendering-audio-graph)。上述参数由站点本机实验选取，未引入这些框架或新的网络请求。

## 实现依据

连续模式离线使用 [libfvad 的 WebAssembly 构建](https://github.com/OzymandiasTheGreat/libfvad-wasm)，来自 `@ozymandiasthegreat/vad` 2.0.7 的 `dist/libfvad.wasm`。站点只复用该二进制文件，许可、专利说明和作者名单随附在 [libfvad-LICENSE](../assets/vendor/libfvad-LICENSE)。SHA-256 为 `3fadafc9c5c1c3117d0178ae631484c6dabc72e0f8742b95c370cd39f46cf171`。语音起止判断参考 [Pipecat](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/audio/vad/vad_analyzer.py) 的持续时间判断和 [Silero](https://github.com/snakers4/silero-vad/blob/master/src/silero_vad/utils_vad.py) 的语音边界留白，插话处理参考 [LiveKit](https://docs.livekit.io/agents/build/turns/)。

复用 `tools/voice_lab/client.js` 的单声道 PCM 播放排程和增益门控逻辑，麦克风采集与首声观测使用 AudioWorklet。任务退出和打断时清理音频缓冲的实现参考了 [LiveKit Agents](https://github.com/livekit/agents/blob/main/livekit-agents/livekit/agents/voice/audio_recognition.py) 与 [Pipecat](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/transports/base_output.py)。无需额外媒体服务器或浏览器 SDK。
