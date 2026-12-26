# 学习助手的反馈与验证

## P0　反馈依据

- 学习画像分别列出全部提交、通过次数、按题自报的独立与辅助完成。自报无法证明同一天每次提交都独立。重复通过一道辅助题不会让页面推断独立表现。
- 「请解读我的近7天学习画像，可用30分钟」允许一个句末标点。只有单独发送、明确授权且服务端签名成功的请求才能带画像。口语化画像、混合查询、带礼貌词或多余标点的写操作先在浏览器给出可编辑草稿。点击填入不提交。写操作仍要求服务端规范指令和原确认卡。引用、反悔、他人数据、附件或结果未知的旧请求不走草稿替换。
- 每个普通教练新请求只在本站原请求中记录资料类别和展示协商标记，不增加平台字段。历史、重放、断流恢复使用原派发记录。旧记录没有依据时不补推。提示「本轮未读取学习记录」不排除同会话已存在的上文。独立固定提示和免费原题播放仍走各自的来源说明。
- 站点只接纳协商过且校验通过的组件。只有已通过请求身份、线程、版本和终态验证的结果能进入正式消息。展示计划缺失、校验失败或不支持时保留正文，无自动重发。没有终稿仍按原逻辑核对请求并结算。

| 位置 | 可核验内容 |
| --- | --- |
| 本站正式消息的 `turn_basis` | `sources` 仅保存类别，`requested` 为明确请求信号，`offered` 为实际是否协商，`status` 为交付结果。没有原始材料、来源标识或组件内容 |
| 平台权威 GET 的可选 `presentation_status` | `not_requested`、`planned_missing`、`invalid`、`delivered`、`unsupported`。旧版本缺少时站点用有效视图或未知，不把缺字段当作成功 |
| 本站额外分类 | `not_offered` 为未向平台协商，`site_invalid` 为本站校验未通过，`unavailable` 为无法判明，`render_failed` 为浏览器展示失败 |
| 当前回答的 `.coach-basis` | 本地 DOM 可检查来源、挂载、交集可见与点选后位置改变。可见指组件与视口相交，无法证明学习者注意到。位置检查只覆盖有公开计数器的控件，沙箱原题动画另做首点测试。不会上报用户行为或持久化选择 |
| 结束面试的 `practice.review` | 可选，限 `finished=true`。`answered` 表示有效已答题数，`rounds` 只列真实依据。`session` 覆盖全部有效回答，`latest` 仅最近一答，`none` 没有可评依据。缺字段不推断为整场。题号和实践线索不能视作分数 |

### 本机复现

使用项目 Python 环境，从仓库根运行。常规检查不需要真实服务、用户或麦克风。

```sh
python -m pytest -q tests/test_coach_basis.py tests/test_coach_visual_intents.py tests/test_coach_voice.py
node tests/test_coach_basis.cjs
python -m tests.coach_basis_browser
python -m tests.coach_voice_practice
```

手动跨项目验证仅用于经过确认的合成本机应用。需要独立临时数据库、回环端口 18184、合成上游及临时描述文件。启动 `python -m tests.coach_learning_joint --synthetic-loopback <本机描述文件>`。不要在日志中打印描述文件，勿指向真实模型、生产账户或云服务。390 为桌面 Chrome 模拟窄视口。
