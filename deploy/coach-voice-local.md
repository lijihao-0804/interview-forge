# 本机语音对话

登录后在 `pages/ai-assistant.html` 发送键旁打开「语音面试」。点「同意并开始说话」，说完点「说完了」关闭麦克风并提交。每轮最多 30 秒。听到追问后，点「继续回答」作答。只用模拟场景，不要透露真实生产数据或个人隐私。

- 八股问答可以说「请考我数据库的事务隔离级别」。
- 项目深挖可以说「请追问我如何防止订单重复提交」。

点击「打断」先在本地静音并停止已排程的音频，再发取消指令。关闭、隐藏或切换账号会释放设备并撤销面板授权。重新打开需要重新同意。浏览器授予网站的设备权限由用户在浏览器设置中管理。

### 连续对话

每次打开默认使用手动模式。勾选「连续对话」并点「同意并开启连续对话」后，麦克风持续开启。选择「面试停顿」可留出约 1.8 秒组织语言，选择「快问停顿」约 0.76 秒。也可点「说完了」提前提交。听到回答时开口即可打断并进入下一轮。点「结束并撤销」退出，每个连续面板最多 6 轮，等待开口约 45 秒后自动退出。

检测在浏览器本地完成。检测到持续发声后，站点才申请本轮票据并连接上游，送出包含开头在内的语音。开头最多保留约 480 毫秒，包含判断是否有人声的时间。上传通常每包 80 毫秒，末包可以更短。每轮票据只消费一次，已开始但被打断的轮次也计入上限。失败不自动重发。发声检测可能误判附近说话声或复杂回声。建议戴耳机，在安静环境使用。检测模块无法加载时，可关闭面板后改用手动模式。

## 启动和验证

站点和 AgentHub 都只绑定本机回环地址。站点默认关闭语音。本机检查默认使用替身，不调用付费模型。真实模型联调单独授权、手动执行。沿用站点 Python 环境和 requirements-server.txt。请使用隔离的临时认证库及学习库，不要复用日常站点或生产登录态。

- 通过 `IF_VOICE_ENABLED` 开启本机语音，使用 `IF_CHAT_BACKEND` 选择 AgentHub，并配置匹配的服务端 `IF_COACH_TOKEN`。凭据只留在受信进程，不要放入 URL、客户端、日志或仓库。
- `IF_COACH_LOOPBACK_PORT` 只接受 1024 至 65535 的数字端口。设定后，本进程的 Coach HTTP 和语音 WS 使用同一回环地址。请核对目标是本次联调专用的 AgentHub 实例。
- 站点的 `POST /api/chat/voice` 用于面板授权、领票、关闭或撤销。`/api/chat/voice/stream` 每次连接只承载一轮。浏览器先传单次票，服务端完成独立的 Coach 绑定后才接通 AgentHub。一个账号同一时间只允许一个面板，最长 15 分钟。票据 15 秒失效，不可重放。未提交时关闭也不会生成新请求。
- 同一面板复用独立语音会话和用户主体，每轮使用新请求号。AgentHub 只临时使用该面板最近一道助手追问衔接下一轮。站点不上传前轮文字、简历全文、聊天历史、选区、附件、记忆或学习记录。录音时上轮已完成的回答仍在屏幕上可见，提交即清除。本站只保存绑定和控制所需的摘要，不保存录音、转写或回答。平台保留策略由 AgentHub 管理。撤销先在本站阻断会话，平台撤销失败沿用现有待办重试。断线不自动重发。语音路由、检索、推理和计量由 AgentHub 负责。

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

## 先前手动模式的合成语音输入与百炼真实模型联调

本次用 Chrome 的 1280 和 390 像素视口完成三轮。桌面前两轮复用同一语音会话，手机视口另开会话。三段合成语音均完成转写和回答，每轮仅提交一次。下表的两组计时均已与 AgentHub 核对。

| 场景 | 结果 | 浏览器首声（毫秒） | 服务端首包（毫秒） |
| --- | --- | ---: | ---: |
| 桌面 · 项目深挖 | 询问在消息通知平台中承担的职责 | 1252 | 1119.93 |
| 桌面 · 接续回答 | 根据消费端按业务编号去重的回答，追问去重记录和业务更新是否在同一事务提交 | 1272 | 1127.87 |
| 手机视口 · 八股问答 | 解释无界队列为何让线程池通常停在核心线程数，并指出任务积压风险 | 1368 | 1256.07 |

浏览器从发送 `commit` 计时，到 Web Audio 输出节点观察到首个有效音频块，包含浏览器播放排程。服务端从 AgentHub 收到有效 `commit` 计时，到通过 WebSocket 发完首个音频块。两者均不含用户说话时间。测试未使用真实麦克风或扬声器，未测设备硬件延迟。三轮结果仅代表本次样例，不能据此估计整体识别准确率或线上延迟分布。

三轮合计估价约 0.04541 元，实际费用以账单为准。结束时两个会话均已撤销，平台活跃绑定为 0，站点撤销待办为 0，临时数据库已清理。

## 实现依据

连续模式离线使用 [libfvad 的 WebAssembly 构建](https://github.com/OzymandiasTheGreat/libfvad-wasm)，来自 `@ozymandiasthegreat/vad` 2.0.7 的 `dist/libfvad.wasm`。站点只复用该二进制文件，许可、专利说明和作者名单随附在 [libfvad-LICENSE](../assets/vendor/libfvad-LICENSE)。SHA-256 为 `3fadafc9c5c1c3117d0178ae631484c6dabc72e0f8742b95c370cd39f46cf171`。语音起止判断参考 [Pipecat](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/audio/vad/vad_analyzer.py) 的持续时间判断和 [Silero](https://github.com/snakers4/silero-vad/blob/master/src/silero_vad/utils_vad.py) 的语音边界留白，插话处理参考 [LiveKit](https://docs.livekit.io/agents/build/turns/)。

复用 `tools/voice_lab/client.js` 的单声道 PCM 播放排程和增益门控逻辑，麦克风采集与首声观测使用 AudioWorklet。任务退出和打断时清理音频缓冲的实现参考了 [LiveKit Agents](https://github.com/livekit/agents/blob/main/livekit-agents/livekit/agents/voice/audio_recognition.py) 与 [Pipecat](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/transports/base_output.py)。无需额外媒体服务器或浏览器 SDK。
