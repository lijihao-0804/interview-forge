"""Self-contained checks for the public voice lookup; no application fixtures."""

import unittest
from urllib.parse import urlsplit

if __package__:
    from . import public_cards as cards
else:
    import public_cards as cards


def ids(query):
    return [row["id"] for row in cards.lookup(query)]


class PublicCardsTests(unittest.TestCase):
    def test_catalog_and_provenance(self):
        catalog = cards._CARDS
        self.assertTrue(40 <= len(catalog) <= 70)
        self.assertEqual(len({c.id for c in catalog}), len(catalog))
        self.assertEqual({c.id.split(".")[0] for c in catalog}, {"algo", "ds", "net", "os", "java", "db"})
        for card in catalog:
            with self.subTest(card=card.id):
                self.assertTrue(15 < len(card.fact) <= 120)
                if card.source.startswith("InterviewForge"):
                    self.assertRegex(card.source, r"^InterviewForge Hot100 #[1-9]\d*$")
                    self.assertEqual(ids(card.source)[0], card.id)
                else:
                    link = urlsplit(card.source)
                    self.assertEqual(link.scheme, "https")
                    self.assertIn(link.hostname, {
                        "algs4.cs.princeton.edu", "www.rfc-editor.org", "pages.cs.wisc.edu",
                        "man7.org", "docs.kernel.org", "docs.oracle.com", "github.com", "dev.mysql.com",
                    })
                    self.assertTrue(link.path.strip("/"))

    def test_every_card_reachable(self):
        for card in cards._CARDS:
            with self.subTest(card=card.id):
                cue = card.cues.split()[0].replace("&", "与")
                row = cards.lookup(cue)[0]
                self.assertEqual(row, {"id": card.id, "fact": card.fact, "source": card.source})

    def test_spoken_questions(self):
        cases = {
            "有序数组里，怎么用二分找到左边界？": "algo.binary_search",
            "和为 K 的连续子数组有多少个？": "algo.prefix_sum",
            "穿插个问题，零一背包为什么倒序呢": "algo.knapsack",
            "给我解释一下有向图的拓扑排序": "algo.topological",
            "怎么判断一个链表里到底有没有环": "ds.cycle",
            "说说每天的温度这类题为什么用单调栈": "ds.monotonic_stack",
            "怎样用堆拿到前 K 大？": "ds.heap",
            "二叉树可不可以按层来输出": "algo.bfs",
            "这个 T，C，P 为啥要 3 次握手": "net.handshake",
            "怎么把域名解析成地址呢": "net.dns",
            "浏览器收到 HTTP 304 应该怎么办": "net.http_cache",
            "进程间的几种通信方式能讲讲吗": "os.ipc",
            "那死锁出现要同时满足什么条件": "os.deadlock",
            "讲讲 Linux 的 e poll 边缘触发": "os.epoll",
            "Java 里，为什么 volatile 还不能保证自增安全": "java.volatile",
            "线程池的核心线程都在工作时来了新任务怎么办": "java.pool",
            "双亲委派到底先由谁加载呢": "java.loader",
            "数据库事务的隔离级别怎么分": "db.isolation",
            "数据库索引的最左匹配是什么原则": "db.leftmost",
            "说一下 M V C C 的原理": "db.mvcc",
            "听说数据库里用的是 B 加树，为什么": "db.btree",
            "一条慢 SQL 怎么分析": "db.explain",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(ids(query)[0], expected)

    def test_asr_and_spelling(self):
        for spelling in ("LRU", "ＬＲＵ", "l r u", "L、R、U", "最近最少使用"):
            with self.subTest(spelling=spelling):
                self.assertEqual(ids(spelling + " 缓存是怎么做的"), ["ds.lru"])
        for spelling in ("B+树", "Ｂ＋树", "b plus tree", "B 加 数"):
            with self.subTest(spelling=spelling):
                self.assertEqual(ids(spelling), ["db.btree"])
        self.assertEqual(ids("讲讲二叉树的曾序遍历"), ["algo.bfs"])

    def test_problem_numbers_need_context(self):
        for question in ("#146", "LC 0146", "力扣一四六", "第一百四十六题"):
            with self.subTest(question=question):
                self.assertEqual(ids(question), ["ds.lru"])
        self.assertEqual(ids("第一百零二题"), ["algo.bfs"])
        self.assertEqual(ids("力扣第十五题"), ["algo.two_pointers"])
        for text in ("146", "我有 146 元", "C# 3.0", "第零百一题", "第3次", "#146.5", "LC99999"):
            with self.subTest(text=text):
                self.assertEqual(ids(text), [])

    def test_distinguishes_nearby_topics(self):
        self.assertEqual(ids("TCP 的滑动窗口"), ["net.window"])
        self.assertEqual(ids("用滑动窗口处理不重复子串"), ["algo.window"])
        self.assertEqual(ids("HTTP强缓存和协商缓存"), ["net.http_cache"])
        self.assertEqual(ids("ConcurrentHashMap 有什么特点"), ["java.concurrent_map"])
        self.assertEqual(ids("HTTPs 原理"), ["net.https"])
        self.assertEqual(ids("HTTP/2 如何多路复用"), ["net.http2"])
        self.assertEqual(ids("两数之和"), ["algo.two_sum"])
        self.assertEqual(ids("三数之和"), ["algo.two_pointers"])

    def test_non_technical_and_partial_input(self):
        for text in (
            "", "   ", "。。。？", "嗯然后呢", "明天下雨吗", "请你帮我清理手机缓存",
            "进度如何", "我的上一条消息是什么", "查一下书末的索引", "我爬楼梯时腿疼",
            "我在准备 Java 面试", "这个网络有点慢", "缓存", "内存", "算法", "二叉",
            "case", "podcast", "https://example.org/HashMap", "Python 的垃圾回收",
        ):
            with self.subTest(text=text):
                self.assertEqual(cards.lookup(text), [])

    def test_multiple_topics_deterministic_and_capped(self):
        self.assertCountEqual(ids("比较 LRU 和 LFU"), ["ds.lru", "ds.lfu"])
        self.assertCountEqual(ids("DFS 和 BFS 怎么选"), ["algo.bfs", "algo.dfs"])
        query = "请说下拓扑排序、进程和线程、死锁、线程池、最左前缀"
        first = ids(query)
        self.assertEqual(len(first), 3)
        self.assertEqual(len(set(first)), 3)
        self.assertEqual(first, ids(query))

    def test_fresh_results_and_no_echo(self):
        answer = cards.lookup("临时测试标记XYZ，如何反转单链表")
        self.assertNotIn("XYZ", str(answer))
        answer[0]["fact"] = "changed"
        self.assertNotEqual(cards.lookup("反转链表")[0]["fact"], "changed")


if __name__ == "__main__":
    unittest.main()
