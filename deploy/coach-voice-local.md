# 本机语音对话

登录后在 `pages/ai-assistant.html` 发送键旁打开「语音面试」。点「同意并开始说话」，说完点「说完了」关闭麦克风并提交。每轮最多 30 秒。听到追问后，点「继续回答」作答。只用模拟场景，不要透露真实生产数据或个人隐私。

- 八股问答可以说「请考我数据库的事务隔离级别」。
- 项目深挖可以说「请追问我如何防止订单重复提交」。

点击「打断」先在本地静音并停止已排程的音频，再发取消指令。关闭、隐藏或切换账号会释放设备并撤销面板授权。重新打开需要重新同意。浏览器授予网站的设备权限由用户在浏览器设置中管理。

## 启动和验证

仅用于两个都绑定 127.0.0.1 的本机服务。站点默认关闭语音。本轮只验证合成提供方，不接入真实模型。沿用站点 Python 环境和 requirements-server.txt。请使用隔离的临时认证库及学习库，不要复用日常站点或生产登录态。

- `IF_VOICE_ENABLED=1` 开启本机语音。站点仍需 `IF_CHAT_BACKEND=agenthub` 和匹配的服务端 `IF_COACH_TOKEN`。凭据只留在受信进程，不要放入 URL、客户端、日志或仓库。
- `IF_COACH_LOOPBACK_PORT` 只接受 1024 至 65535 的数字端口。设定后，本进程的 Coach HTTP 和语音 WS 使用同一回环地址，默认端口 18084。合成联调实例使用 18184。勿指向其他服务。
- 站点的 `POST /api/chat/voice` 用于面板授权、领票、关闭或撤销。`/api/chat/voice/stream` 每次连接只承载一轮。浏览器先传单次票，服务端完成独立的 Coach 绑定后才接通 AgentHub。一个账号同一时间只允许一个面板，最长 15 分钟。票据 15 秒失效，不可重放。未提交时关闭也不会生成新请求。
- 同一面板复用独立语音会话和用户主体，每轮使用新请求号。AgentHub 只临时使用该面板最近一道助手追问衔接下一轮。站点不上传前轮文字、简历全文、聊天历史、选区、附件、记忆或学习记录。录音时上轮已完成的回答仍在屏幕上可见，提交即清除。本站只保存绑定和控制所需的摘要，不保存录音、转写或回答。平台保留策略由 AgentHub 管理。撤销先在本站阻断会话，平台撤销失败沿用现有待办重试。断线不自动重发。语音路由、检索、推理和计量由 AgentHub 负责。

下列检查会自动建立一次性合成账号。Chrome 仅使用虚拟麦克风并禁用扬声器输出。第三项需要另一个已启动的本机 AgentHub FakeProvider，描述文件仅通过参数提供路径，不能传令牌本身。

```sh
python -B -m pytest -q tests/test_coach_voice.py
python -B -m tests.coach_voice_browser
python -B -m tests.coach_voice_browser --connection /path/to/local/connection.json
```

浏览器截图位于 `output/playwright/coach-voice/`。首声从发送 commit 到 Web Audio 输出节点观察到首个有效音频块，以整数毫秒计。此值包含浏览器排程，不含扬声器硬件延迟。若终态已到就不补报。静音操作优先，未观察到静音边界时不生成静音时延数值。合成输入与合成输出只能验证传输、状态和打断，无法证明真实模型的识别准确率或端到端速度。

## 实现依据

复用 `tools/voice_lab/client.js` 的单声道 PCM 播放排程和增益门控逻辑，麦克风采集与首声观测使用 AudioWorklet。任务退出和打断时清理音频缓冲的实现参考了 [LiveKit Agents](https://github.com/livekit/agents/blob/main/livekit-agents/livekit/agents/voice/audio_recognition.py) 与 [Pipecat](https://github.com/pipecat-ai/pipecat/blob/main/src/pipecat/transports/base_output.py)。无需额外媒体服务器或浏览器 SDK。
