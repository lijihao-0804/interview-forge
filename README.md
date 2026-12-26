# InterviewForge

**技术面试训练平台** · 语音模拟面试、交互式推演、代码验证与间隔复习

[开始模拟面试](https://hot100.xyz/pages/ai-assistant.html) · [学习中控台](https://hot100.xyz/cockpit.html) · [算法题库](https://hot100.xyz/index.html) · [工程书架](https://hot100.xyz/library/index.html) · [项目 CI](https://github.com/lijihao-0804/interview-forge/actions/workflows/quality.yml)

> 面试官问「如果消费端写完订单，还没来得及确认消息就崩溃了，重启后会发生什么？」

在 InterviewForge，你可以先说出自己的处理方案，让语音面试官追问失败场景，再用一个重复请求验证判断。练完后把薄弱点放进复习计划，下一次试着脱离提示重新回答。

[![InterviewForge 架构图，站点校验身份与授权，AgentHub 负责推理和语音，结果经过站点核验后进入交互界面](assets/guide/interview-flow.svg)](assets/guide/interview-flow.svg)

## 挑一个起点

| 今天想练什么 | 从这里开始 | 练习目标 |
|---|---|---|
| 项目深挖 | [学习助手](https://hot100.xyz/pages/ai-assistant.html) → 语音面试 | 用亲自做过的决策解释约束、失败路径和验证证据 |
| 技术原理 | [Attention 实验](https://hot100.xyz/library/transformer-rag-engineering/chapter-03.html) · [工具调用实验](https://hot100.xyz/library/transformer-rag-engineering/chapter-14.html) | 手算一次注意力权重，或模拟工具参数错误与权限不足 |
| 算法思路 | [Hot 100](https://hot100.xyz/index.html) · [Hot 200 补充卷](https://hot100.xyz/library/hot200-extra/index.html) | 改变输入，预测下一步，再看动画和双语言实现 |
| 代码走查 | [编写与验证代码](https://hot100.xyz/pages/ai-assistant.html) | 找到最小反例，定位错误行，手动运行并核对修复结果 |
| 到期复习 | [学习记录](https://hot100.xyz/pages/history.html) · [学习中控台](https://hot100.xyz/cockpit.html) | 区分看过、做过和独立完成，安排下一次练习 |

公开题解和书架可以直接阅读。登录后，站点会按账号保存进度、收藏和复习记录。即使不连接力扣，也可以手动标记薄弱题、为复习评分、记录章节完成情况。需要离线复习时，可以导出 [错题本](https://hot100.xyz/books/hot100/00-总览/05-错题本.html)、周报或 Anki 卡片。

智能对话、语音和代码运行取决于部署开启的服务与可用额度。提交代码和项目摘要前，请去掉密钥、个人信息和真实业务数据。

## 和 AgentHub 练一轮面试

[AgentHub](https://github.com/lijihao-0804/AgentHub) 是学习助手背后的智能体平台。**InterviewForge 掌握当前页面、登录身份和操作权限，AgentHub 负责理解问题、调用获准的工具、生成回答和推进面试。** 站点把回答呈现为可操作的练习，把需要写入学习记录的操作交给你确认。

### 1. 用自己的项目接受追问

在「语音面试」里开启「岗位模拟面试」，填写岗位，选「项目深挖」。试着用两句话介绍你在项目里做了什么。

> 我负责订单通知服务。消息队列允许重复投递，消费端按业务编号去重。

勾选授权后，可以说「请围绕我负责的部分追问」。AgentHub 处理语音转写、追问与语音合成。你可以解释去重记录与业务写入的先后顺序，再讨论进程在两次写入之间退出会发生什么。说「结束面试并复盘」，听取本次回答的改进建议。

普通语音只临时沿用最近一道追问。你可以手动提交，也能开启连续对话。播放中可打断，浏览器先停音。岗位和自选摘要仅在同意后随本次面试发送，关闭面板即撤销。语音不会自动带入整份简历、文字聊天或学习记录，本站不保存录音。

想对照代码练习，可以打开「简历与项目面试」，先选简历里的职责，再核对仓库里的实现、提交和 PR。站点启用 GitHub App 和 GitHub MCP 后，你可以在 GitHub 网页选定仓库并授权，无需下载软件。比如你负责回归测试，团队改了过期判断，面试官可以追问「刚好到期时，怎样区分修改前后的行为？」你可以逐项标注本人或团队的工作，确认后只把编号摘要交给 AgentHub。

从输入框旁的加号打开「资料空间」，可以上传、查找、替换、下载和删除 PDF、TXT、Markdown。文件原件和可检索文字分别管理，共享本人的容量。普通用户 100 MiB，管理员 1 GiB。上传不会自动开启检索或用于面试。

### 2. 修改例子，追问当前一步

在学习助手里试试下面三步。

1. 输入「请用数组 [-2, 3, 8, 9, 15] 动态演示二分查找，找 9，第一步比什么？」
2. 在交互卡片上点「试自己的例子」，把数组换成 `[2, 4, 9, 12, 13, 17, 31]`，目标换成 `29`，走到第二步。
3. 点「问这步」，检查附带的输入和位置，再发送「这一帧为什么要往右找？」此时中点值是 `17`，可以对着当前区间验证解释。

明确点名的原题动画可由本站直接播放。需要新例子时，AgentHub 可组合表格、柱图、步骤条、图和分步推演。站点只渲染通过校验的组件，图解不可用时保留正文。自定义输入先在浏览器试算，确认发送后才随追问提交。

### 3. 用代码验证解释

- **卡在第一步**，在支持该功能的题目页打开新对话，发送「本题提示」。AgentHub 通过 MCP 工具读取公开题目，给出起步方向。还可以按需请求关键思路、演示、独立尝试、纠错、迁移或完整解。
- **怀疑边界写错**，附上自己的代码，问「找一个能让这段代码出错的最小输入，写出预期和手推结果」。AgentHub 给出静态分析，站点只在对应代码未变时显示有效行号。
- **需要运行证据**，自己填入输入和预期输出，再点击运行。独立运行器只执行你提交的代码，模型回复里的代码块不会自动运行。单个用例符合预期不代表整题通过。

### 4. 用自己的记录决定下一步

在「记忆与授权」里允许只读访问后，可以问教练「请查询我的第146题进度」。需要跨题分析时，再单独开启学习画像。面板可对比近 1、7、30 天与上一周期的提交情况，查看自报的独立或辅助完成、错因、主题关系和推荐依据。到期复习优先，计划预览还会考虑每日目标和可用时间。

试着单独发送「请解读我的近7天学习画像，可用30分钟」。站点只提供本期所需的统计摘要，AgentHub 据此解读。单纯打开面板查看统计不会调用模型。

**涉及写入的请求会先生成确认卡。** 你可以检查具体变更，也可以取消。下面每条都可以单独发送。

- 「把第146题加入明日学习计划」
- 「将第146题标记为薄弱」
- 「把每日学习目标设置为3轮」
- 「同步LeetCode」

在[力扣连接页](https://hot100.xyz/pages/leetcode-connect.html)管理连接，不要把登录凭据贴进聊天。撤销学习授权会清除画像自报记录，停用已使用学习数据的会话。重新授权不会恢复旧会话。原始练习、已有回复和审计记录可能保留。

## 题库与学习资料

- **算法** · Hot 100 主卷含补充练习共 121 题，提供 Java 与 Python 题解、动画和 17 个专题。另有 [Hot 200 补充卷](https://hot100.xyz/library/hot200-extra/index.html)、[AI 与工程手写题](https://hot100.xyz/library/ai-handwriting/index.html)和[机试练习](https://hot100.xyz/pages/ai-exam-coding.html)。
- **书架** · 61 模块 / 1131 章，覆盖语言基础、并发、JVM、数据库、网络、分布式系统、机器学习、RAG 和智能体工程。可以用[全文搜索](https://hot100.xyz/library/search.html)查概念，或从[工单 417](https://hot100.xyz/library/operating-system/chapter-09.html#case-417)开始排查一次订单超时。
- **复习** · [学习路线](books/hot100/00-总览/01-学习路线.md) · [模式地图](books/hot100/00-总览/02-算法模式地图.md) · [复习清单](books/hot100/00-总览/03-复习清单.md) · [错题复盘模板](books/hot100/00-总览/04-错题复盘模板.md) · [算法模板](books/hot100/04-模板/01-Hot100算法模板.md)

[哈希表](books/hot100/02-专题/01-哈希表.md) · [双指针](books/hot100/02-专题/02-双指针.md) · [滑动窗口](books/hot100/02-专题/03-滑动窗口.md) · [子串](books/hot100/02-专题/04-子串.md) · [普通数组](books/hot100/02-专题/05-普通数组.md) · [矩阵](books/hot100/02-专题/06-矩阵.md) · [链表](books/hot100/02-专题/07-链表.md) · [二叉树](books/hot100/02-专题/08-二叉树.md) · [图论](books/hot100/02-专题/09-图论.md) · [回溯](books/hot100/02-专题/10-回溯.md) · [二分查找](books/hot100/02-专题/11-二分查找.md) · [栈](books/hot100/02-专题/12-栈.md) · [堆](books/hot100/02-专题/13-堆.md) · [贪心](books/hot100/02-专题/14-贪心.md) · [动态规划](books/hot100/02-专题/15-动态规划.md) · [多维动态规划](books/hot100/02-专题/16-多维动态规划.md) · [技巧](books/hot100/02-专题/17-技巧.md)

## 给开发者

学习助手通过本站接口接收问题和语音。InterviewForge 用 FastAPI 校验登录、会话归属、授权和额度。文字通过 SSE 逐段显示，语音通过独立的 WebSocket 会话转发。AgentHub 负责智能体运行、模型调用和工具编排。学习记录与本地操作由 InterviewForge 管理，模型回复没有直接写入权限。

- **上下文** · 普通问题不会自动带上整页题解。只有与当前问题相关的公开资料、用户选定的材料或明确授权的学习摘要，才进入相应请求。
- **断线恢复** · 每轮请求有独立标识。站点核对正式结果和会话归属，已完成请求按原键重放，不重复生成或扣额。结果未知时先核对，避免重复执行。
- **服务边界** · 新旧对话的后续生成统一走 AgentHub。服务不可用时保留历史查询和已有回执，不会静默切回旧模型。中控台的「一键学习情况分析」仍是独立任务。

### 代码入口

- **文字对话与授权** · `interview_forge/api/routers/chat.py`、`interview_forge/ai/chat/`、`deploy/coach-chat-prompts.md`
- **交互组件和追问** · `assets/coach-interactive.js`、`assets/coach-question.js`
- **语音接入与打断** · `assets/coach-voice.js`、`interview_forge/ai/chat/voice_relay.py`、`deploy/coach-voice-local.md`
- **本地验证与接入说明** · `tests/test_coach_turns.py`、`tests/test_coach_voice.py`、`deploy/agenthub-coach.md`

安装开发依赖和运行本站离线回归可使用以下命令。测试使用合成账号和替身服务，无需模型密钥。

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/test_coach_turns.py tests/test_coach_voice.py
python tools/check_hot100.py
```

[维护指南](MAINTENANCE.md) · [质量检查](docs/QA-REPORT.md) · [界面与性能审查](docs/深度审查与修复报告-2026-09-08.md) · [学情分析与隐私审查](docs/学情分析AI专项审查报告.md)

本页和站内使用指南共用 `scripts/build/build_hot100.py` 中的 `render_readme()`。修改生成源后同步重建 `README.md` 和 `guide.html`。
