# 语音面试的反代准入与验收

本文是发布前检查表。合并代码不会开启语音，启用和回退需要单独的上线授权。常规测试只使用隔离数据库、合成用户和本机替身。

## 接入边界

- 入口为 `https://hot100.xyz/pages/ai-assistant.html` 及同源抽屉。浏览器只访问本站的 `/api/chat/voice` 和 `wss://hot100.xyz/api/chat/voice/stream`。两个接口都要求有效的站点登录。站点后端只经受信回环地址连接 AgentHub。不要向客户端下发上游地址、平台标识或凭据。
- 仅在站点专属服务设置 `IF_VOICE_ENABLED=1`，复用现有 AgentHub 后端及受限的服务端凭据。开关关闭、缺少凭据或后端不匹配时，语音不可启动。登录用户仍可检查和撤销旧面板。上线前由平台维护者确认独立语音版本、预算和并发上限已生效。站点不接收云端密钥。
- 生产入口仅接受主域名。其他域名、非标准端口、跨站请求、查询参数、子协议和缺少 Origin 的 WebSocket 均拒绝。浏览器同源 GET 可能省略 Origin，仅此时要求 `Sec-Fetch-Site: same-origin`。本机开发保留直连 localhost 和 127.0.0.1，不能附带转发头。

## 代理配置

1. 核对实际运行的站点版本、依赖、回环绑定和所在 TLS 虚拟主机。先将本站代码、环境文件、服务定义、专属虚拟主机配置和站点 SQLite 一致备份到受限目录，验证独立副本和撤销状态。核查现有未跟踪文件，避免修改其他站点、共享配置、练习执行器或认证数据。
2. 只将 [hot100-nginx.conf](hot100-nginx.conf) 中两个精确的语音 location 合入对应的 TLS server。沿用现有本站上游名称和地址。不要替换整个虚拟主机。控制请求禁用升级，流入口使用 HTTP/1.1 显式传递 Upgrade 和 Connection。两处都关闭上游重试、缓存，流入口关闭缓冲。参见 [Nginx WebSocket 代理](https://nginx.org/en/docs/http/websocket.html)。
3. 确保 Uvicorn 只监听回环，启用代理头解析且只信任本机反代地址，禁止全信任通配符。两个语音 location 覆写 Host、X-Real-IP 和 X-Forwarded-Proto，移除 X-Forwarded-For、Forwarded 等来源链。Uvicorn 可据此恢复 HTTPS 或 WSS，同时保留 TCP 直连对端。站点验证回环对端和非零端口、单值代理头及浏览器来源，不能仅凭客户端填写的 IP 判断可信。参见 [Uvicorn 代理设置](https://uvicorn.dev/settings/#http) 和 [Nginx 请求头转发](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)。
4. 在已授权的发布窗口核验 `nginx -t` 和差异。检查站点的麦克风策略、同源连接策略、WebSocket 升级和离线 VAD 资源。不要通过放开跨域、绕过 TLS 或允许客户端直连平台来消除错误。确保访问日志不含查询串、Cookie、认证头、票据、语音帧、面试摘要、转写或回答。禁止打开生产协议调试日志。

## 本机准入

从站点工作树执行以下命令。前两项验证权限、协议与反代。第三项所需合成音频见[本机语音验收](coach-voice-local.md)。

```sh
python -B -m pytest -q tests/test_coach_voice.py tests/test_ai_assistant_frontend.py
python -B -m tests.coach_voice_proxy
python -B -m tests.coach_voice_practice
```

`coach_voice_proxy` 在临时 Chrome 中禁止外部域名解析，只允许回环代理向临时 Uvicorn 端口转发。临时证书公钥仅供这次浏览器进程使用，不写入系统信任库。桌面和手机视口各 3 轮，含一次打断、一次正常回答和一次追问。检查两面板使用独立会话，每轮一张票，每个面板内绑定不变。核对撤销队列和临时数据库清理。此项使用本机 TLS 测试代理模拟目标转发规则，实际 Nginx 配置和证书在发布时另行核验。

## 计时和费用

| 观测 | 起止点与使用限制 |
| --- | --- |
| `endpoint_ms` | 连续模式的最后有效语音帧到自动判停，整数 0 至 10000 毫秒。手动提交省略。 |
| `first_sound_ms` | 浏览器发送 commit 到 Web Audio 首个有效播放块，整数 0 至 120000 毫秒。只在本轮收到上游音频后报告一次。终态先到则不上报。 |
| `local_silence_ms` | 可选打断观测，整数 0 至 5000 毫秒。本站保留转发能力，常规界面未采集可核验的硬件静音时间。不得把未测量写成零，打断不等待回执。 |
| `server_audio_ms` | 平台收到有效 commit 至发完首个音频块。由 AgentHub 独立计算。 |

站点不向用户收取额外的文字对话额度，不接收浏览器传入的价格、用量或评分。平台侧先预留，完成后按用量和账本状态核对 `estimated_cny` 与 `charged_cny`。缺失估价、取消、断线和未知结果均不能推断为零费用。不得用站点重复发起一轮来核对计费。厂商实际费用以账单为准。

## 上线短验与回退

仅在获准切流后，用新建的合成身份登录。确认关闭时入口不可用、启用后入口可见，未同意不采集，静默等待不领取新的语音票。用独立账号检查越权拒绝，验证 WSS 升级、字幕、音频、打断、授权追问和复盘。关闭或撤销后检查旧票失效、原文清空、没有活跃面板和撤销待办。授权上报仅限汇总，严禁将真实用户资料录入测试。

出现异常时先停止新语音授权，按原配置关闭本站语音开关并仅重启必要的本站进程。保留受控撤销待办，核对平台是否仍有活跃绑定。必要时还原本站两个 location 的原配置并在语法检查通过后平滑重载。代码回退应保留最新认证与学习数据，不回写旧库覆盖新用户操作。若涉及数据库恢复，按 [Coach 成组恢复说明](agenthub-coach.md) 核验归属及撤销，未通过时不得重新开放。
