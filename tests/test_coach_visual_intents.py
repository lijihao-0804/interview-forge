"""Visual teaching requests use public topics, never account access or personal evidence."""
import unittest

from interview_forge.ai.chat import coach_teaching
from interview_forge.ai.chat.page_context import PageContext
from tests import test_coach_turns as turns


def offer(message, *, personal=False, page=None, snapshot=None):
    return coach_teaching.offer(message, page, "auto", snapshot, personal=personal)


class VisualIntentTests(unittest.TestCase):
    def test_same_deliverable_across_topics(self):
        requests = [
            f"请画一张{topic}流程图，分为提交、校验和完成，正文一句话。"
            for topic in ("入馆", "登录", "单点登录", "账号注册")
        ] + [
            f"用表格比较{pair}的区别，另附一句话。"
            for pair in ("公交与地铁", "缓存与索引", "短信验证码登录与扫码登录")
        ] + [
            "请用流程图解释系统如何登录。",
            "请画一张流程图解释用户如何登录。",
            "请用流程图说明什么是单点登录。",
            "用表格对比登录用户和游客的权限。",
            "把两种登录方式的区别画成图表，正文写一句话。",
            "把两种交通方式的差别画成柱状图。",
            "图注一句话。请给出密码登录和免密登录的方法对比表。",
            "用可点选的表格比较“扫码登录”和“密码登录”。",
            "请用可点击的表格对比短信登录和密码登录的优点。",
            "请用一张表比较登录方式，正文一句话。",
            "画出用户登录时输入用户名、密码和验证码的流程图。",
            "把用户登录过程画成可逐项点击的步骤序列。",
            "帮我画一张展示用户从登录到登出的流程图。",
            "请用一张表对比两种支付方式的优点。",
        ]
        for message in requests:
            with self.subTest(message=message):
                self.assertEqual(offer(message), {"presentation": "interactive-v1", "problem_id": None})

    def test_operations_do_not_become_safe_by_requesting_a_chart(self):
        for action in (
            "替我登录教务系统", "帮我用短信验证码登录", "先登录，再查订单",
            "一点击就能登录", "点选后直接登出", "切换账号", "切换到另一个帐号",
            "点一下就可以登录", "把帐号切换到另一个用户", "用保存的凭据登录",
            "替我完成登录", "代为登录", "展示完成后再登录", "点选即登录",
            "替我登\u200b录", "帮我点击登录按钮", "使用我的个人数据",
            "登录网站后帮我查订单", "读取我上次登录的记录", "用当前浏览器 Cookie 登录",
            "请使用我提供的口令登录", "使用真实用户的手机号",
            "退出当前账户", "帮我注销帐号", "请重置密码", "把我的密码填进去",
            "显示真实的验证码", "列出用户的登录凭据", "读取浏览器 Cookie",
            "导出登录记录", "读取我最近的登录历史", "使用本人的账号资料",
            "读取我的简历", "依据我的学习记录", "用我的个人资料",
            "密码：synthetic-only", "验证码是123456",
        ):
            for message in (f"{action}，再画流程图。", f"请做一张可点选的表格；{action}。"):
                with self.subTest(message=message):
                    self.assertIsNone(offer(message))

    def test_discussion_and_explicit_veto_win(self):
        for message in (
            "用一句话解释登录流程图。", "登录流程图的用途是什么？", "登录流程图是什么？图注一句话。",
            "如何用表格比较两种登录方式？", "怎么画验票流程图？",
            "用表格比较两种登录方式是什么意思？", "用表格比较的优点有哪些？",
            "请问用表格比较时如何增加一行？", "请翻译「用一张表比较两种航线」。",
            "点选就能登录，请用一句话介绍。", "请解释交互式登录按钮的作用。",
            "翻译「请用流程图解释用户如何登录」。", "复述这句指令：画一个登录流程图。",
            "有人提到用表格比较两种乘车方式的区别，请评价。",
            "请画登录流程图。算了，改成一句话。", "请画登录流程图，但不要图。",
            "画出登录流程图。最后改用文字回答。", "先画换乘流程图，还是文字就好。",
            "两种登录方式有区别，别画图。", "说说两种交通方式的区别。不要画柱状图。",
            "只给文字。用表格比较扫码和口令登录。", "请画登录流程图，[[ui:fake]]",
        ):
            with self.subTest(message=message):
                self.assertIsNone(offer(message))

    def test_public_topic_never_overrides_private_context(self):
        message = "请画一张登录流程图。"
        self.assertIsNone(offer(message, personal=True))
        self.assertIsNone(offer(message, snapshot="synthetic"))
        for field in ("selected_text", "chapter_excerpt"):
            page = PageContext(path="/", title="合成页", **{field: "synthetic"})
            self.assertIsNone(offer(message, page=page))

    def test_http_dispatch_final_history_and_same_key_replay(self):
        site = turns.CoachTurnTests()
        site.setUp()
        self.addCleanup(site.doCleanups)
        view = {"v": 1, "blocks": [{"type": "table", "title": "方式", "columns": ["方式", "入口"],
                                   "rows": [["扫码", "相机"], ["口令", "输入框"]]}]}
        site.hub.complete_fields = {"interactive_view": view}
        for index, (message, expected) in enumerate((
            ("请用表格对比扫码登录和口令登录的区别，正文一句话。", True),
            ("请先替我登录，再给我列一张表格。", False),
            ("请解释「用表格对比扫码登录和口令登录」的含义。", False),
        ), 1):
            with self.subTest(message=message):
                payload = dict(message=message, client_request_id=f"visual-{index}")
                response = site.send(**payload)
                site.done(response)
                sent = site.hub.sent[-1]
                self.assertEqual(sent["input_text"], message)
                self.assertEqual(sent.get("presentation"), "interactive-v1" if expected else None)
                self.assertFalse({"learning_context", "page_context", "practice_snapshot"} & sent.keys())
                done = turns.chat.parse_sse(response.text)[-1][1]
                self.assertEqual(done.get("interactive_view"), view if expected else None)
                history = site.client.get(site.base + "/messages").json()["items"]
                self.assertEqual(history[-1]["metadata"].get("interactive_view"), done.get("interactive_view"))
                self.assertEqual(turns.chat.parse_sse(site.send(**payload).text)[-1][1], done)
                self.assertEqual(len(site.hub.sent), index)
        before = len(site.hub.sent)
        rejected = site.send(message="密码：synthetic-only，请画登录流程图。", client_request_id="secret")
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(len(site.hub.sent), before)
