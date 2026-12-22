"""Offline InterviewForge public study cards. No files, network or query cache.

The short summaries follow the public Hot100 solutions and the public courses
computer-network-deep, operating-system, java-core, java-concurrency, jvm and
mysql. A source is a site problem number or a reference URL, never fetched here.
"""

import re
import unicodedata
from collections import defaultdict
from typing import NamedTuple


class _Card(NamedTuple):
    id: str
    source: str
    cues: str
    fact: str


def _lc(number: int) -> str:
    return f"InterviewForge Hot100 #{number}"


_ALGS = "https://algs4.cs.princeton.edu/"
_RFC = "https://www.rfc-editor.org/rfc/rfc"
_OS = "https://pages.cs.wisc.edu/~remzi/OSTEP/"
_MAN = "https://man7.org/linux/man-pages/"
_JAVA = "https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/"
_JLS = "https://docs.oracle.com/javase/specs/jls/se21/html/"
_SQL = "https://dev.mysql.com/doc/refman/8.0/en/"

# Space separates alternative cues. An ampersand requires both parts, in
# either order, e.g. “链表里怎么判断有没有环”. Keep broad nouns out on their own.
_CARDS = (
    # Algorithms
    _Card("algo.two_sum", _lc(1),
          "两数之和 俩数之和 两数之合 两数相加&下标 两个数&目标和 twosum",
          "两数之和用哈希表保存已见值及下标。先查 target−当前值，再存当前值，避免同一下标用两次。平均时间 O(n)，空间 O(n)。"),
    _Card("algo.binary_search", _lc(35),
          "二分查找 二分搜索 折半查找 二分法 二分&有序 搜索插入位置 有序数组&插入点 有序数组&插入位置 左闭右开&二分 二分&边界 binarysearch lowerbound",
          "二分查找升序数组中第一个不小于目标的位置。维护 [l,r)，初始 r=n。中点值偏小就令 l=mid+1，否则 r=mid。相遇时返回 l，时间 O(log n)。"),
    _Card("algo.window", _lc(3),
          "无重复字符 最长不重复 不重复&最长子串 滑动窗口 滑窗 算法&滑窗 算法&滑动窗口 不含重复&子串",
          "求无重复字符的最长子串时，滑动窗口右端逐字扩展。遇到重复字符，左端取原位置与该字符上次位置加一的较大值，不能回退。只需一次扫描。"),
    _Card("algo.prefix_sum", _lc(560),
          "前缀和 前缀&子数组 和为k&子数组 子数组和&次数 前缀合 prefixsum",
          "统计和为 k 的连续子数组时，先记空前缀和 0 出现一次。当前前缀和为 s，先累加 s−k 的历史次数，再登记 s。含负数也适用，平均时间 O(n)。"),
    _Card("algo.two_pointers", _lc(15),
          "三数之和 三数之合 三数和为零 双指针 对撞指针 3sum",
          "三数之和先排序，固定一个数，余下区间用双指针相向扫描。和偏小移左端，偏大移右端，命中后跳过重复值。总时间 O(n²)。"),
    _Card("algo.quicksort", _ALGS + "23quicksort/",
          "快速排序 快排 快速排续 quicksort",
          "快速排序按枢轴划分，再分别排两侧。随机选枢轴通常可得期望 O(n log n)，连续极端不均衡会退化到 O(n²)。常见原地版本不稳定。"),
    _Card("algo.mergesort", _ALGS + "22mergesort/",
          "归并排序 归并排续 归并&快排 合并排序 mergesort",
          "归并排序把两半分别排好序，再按序合并。相等时先取左侧可保持稳定。数组常规实现用 O(n) 辅助空间，最坏时间 O(n log n)。"),
    _Card("algo.dp", _lc(70),
          "动态规划 动态规化 状态转移方程 爬楼梯&走法 爬楼梯&算法 爬楼梯&递推 爬楼梯&几种 爬楼梯&台阶 上楼梯&走法 爬楼梯题 爬楼梯&力扣 dp&转移 记忆化搜索 dynamicprogramming",
          "动态规划先定义状态、初值和转移，再按依赖顺序计算。每次爬一或两级时，f(0)=f(1)=1，f(i)=f(i−1)+f(i−2)。只保留前两项即可。"),
    _Card("algo.knapsack", _lc(416),
          "01背包 零一背包 分割等和子集 背包&倒序 背包&逆序",
          "分割等和子集可转成 0/1 背包。总和为奇数时无解，否则判断能否凑到一半。每处理一个数，容量从大到小更新，避免同一项重复使用。"),
    _Card("algo.greedy", _lc(55),
          "贪心算法 贪心策略 跳跃游戏 最远可达 greedyalgorithm",
          "跳跃游戏用贪心维护最远可达下标。只从已可达的位置扩展，当前下标超过边界就失败，边界覆盖终点就成功。时间 O(n)，额外空间 O(1)。"),
    _Card("algo.backtrack", _lc(46),
          "回溯算法 回溯法 回溯思想 回溯&剪枝 全排列 回朔算法 backtracking",
          "用回溯生成互异元素的全排列时，每层选一个未用元素，标记后递归，返回时撤销选择。输出 n! 个长度为 n 的排列需要 O(n·n!) 时间。"),
    _Card("algo.dfs", _lc(200),
          "深度优先 深搜 dfs 岛屿数量 岛屿个数 数岛屿",
          "深度优先搜索（DFS）沿一条路径深入，再回退探索其他分支。数岛屿时每遇到未访问陆地就计数并标记整个四邻域连通块，时间 O(行数×列数)。"),
    _Card("algo.bfs", _lc(102),
          "层序遍历 层次遍历 层级遍历 分层遍历 按层遍历 逐层遍历 二叉树&层序 二叉树&程序遍历 二叉树&一层一层 二叉树&逐层 二叉树&按层 曾序遍历 层叙遍历 广度优先 宽度优先 广搜 bfs",
          "二叉树层序遍历用广度优先搜索（BFS）。根先入队，每轮先记录队列长度，只处理这一层，按左、右顺序把孩子入队。时间 O(n)，队列空间 O(最大层宽)。"),
    _Card("algo.topological", _lc(207),
          "拓扑排序 拓扑序 拓扑排续 课程表&依赖 先修课程 入度&环 有向图&判环 kahn",
          "拓扑排序把入度为零的顶点入队。移出顶点时将各后继入度减一，降为零就入队。若处理数少于顶点数，图中有环。邻接表实现用时 O(V+E)。"),
    _Card("algo.dijkstra", _ALGS + "44sp/",
          "dijkstra 迪杰斯特拉 迪克斯特拉 戴克斯特拉 单源最短路 非负权&最短 最短路径 最短路&松弛",
          "Dijkstra 用于非负边权的单源最短路。每次确定暂定距离最小的未定顶点，再用经过它的路径更新邻点。负权边会破坏这一贪心依据。"),

    # Data structures
    _Card("ds.hash", _lc(706),
          "哈希表 哈西表 哈希冲突 哈希碰撞 散列表 散列冲突 哈希映射 hashtable",
          "哈希表把键映射到桶。不同键可能落在同一桶，拉链法在桶内逐个比较键。分布均匀且负载受控时平均查找 O(1)，单链极端情况为 O(n)。"),
    _Card("ds.lru", _lc(146),
          "lru lrucache 艾尔阿尔优 艾尔阿优 最近最少使用 最久未使用 最近最少访问 最近最少用 缓存淘汰 缓存&双向链表",
          "LRU 淘汰最久未访问的键。哈希表定位节点，双向链表记录新旧。命中或更新就移到表头，超容量删表尾并移除映射。get、put 平均 O(1)。"),
    _Card("ds.lfu", _lc(460),
          "lfu lfucache 最不经常使用 最不常用&缓存 最少使用频率 访问频率&淘汰 频次&缓存 缓存淘汰",
          "LFU 先淘汰访问频次最低的键，同频时淘汰最久未使用的键。用哈希表定位节点，按频次分桶维护双向链表和最低频次，get、put 平均 O(1)。"),
    _Card("ds.reverse_list", _lc(206),
          "反转链表 翻转链表 反转单链表 逆置链表 链表&反转 链表&翻转 链表逆序 链表反向 reverselinkedlist",
          "迭代反转单链表时先保存后继，再让当前节点指向前驱，最后前移两个指针。原头成为尾，循环结束时前驱就是新头。时间 O(n)，额外空间 O(1)。"),
    _Card("ds.cycle", _lc(142),
          "环形链表 链表&环 链表&成圈 快慢指针 floyd判环",
          "链表判环让快慢指针每次分别走两步和一步。快指针到空则无环。相遇后将一个指针移回头部，两者每次各走一步，再相遇处就是环入口。"),
    _Card("ds.queue", _lc(232),
          "栈&队列 栈和对列 两个栈 双栈 先进先出 后进先出 队列&出队 栈&出栈",
          "栈后进先出，队列先进先出。用两个栈实现队列时，入队压入输入栈，出队仅当输出栈为空才整批倒入。每个元素只转移一次，均摊 O(1)。"),
    _Card("ds.monotonic_stack", _lc(739),
          "单调栈 单调递减栈 单调递增栈 每日温度 下一个更大元素 右边第一个更大",
          "每日温度用单调栈保存尚未找到更高温度的下标。遇到更高温时弹出较低温的下标，用下标差作答。每个下标至多进出栈各一次，总时间 O(n)。"),
    _Card("ds.heap", _lc(215),
          "大顶堆 小顶堆 最小堆 最大堆 优先队列 二叉堆 第k大 前k大 topk priorityqueue",
          "用大小为 k 的小顶堆维护最大的 k 个数，堆满后仅当新数大于堆顶才替换。最终堆顶是第 k 大。每次调整 O(log k)，空间 O(k)。"),
    _Card("ds.bst", _lc(98),
          "二叉搜索树 二叉查找树 二叉排序树 搜索二叉树 bst",
          "严格二叉搜索树要求整棵左子树都小于根，整棵右子树都大于根。可递归传递开区间上下界，或验证中序序列严格递增。只比较父子会漏判。"),
    _Card("ds.trie", _lc(208),
          "前缀树 字典树 trie 单词查找树",
          "前缀树沿字符路径共享前缀。路径存在就能匹配前缀，查完整单词还要检查末节点的结束标记。子节点可常数时间定位时，查询耗时 O(单词长度)。"),
    _Card("ds.union_find", _ALGS + "15uf/",
          "并查集 路径压缩&合并 unionfind",
          "并查集用根代表集合。查询两点是否连通就比较根，合并时把一棵树的根接到另一棵树的根。按秩合并配合路径压缩，操作的均摊代价接近常数。"),

    # Networking
    _Card("net.transport", _RFC + "8085.html",
          "tcp&udp udp 用户数据报 tcp协议 tcp tcp&字节流 tcp&面向连接 传输控制协议",
          "TCP 面向连接，提供可靠有序的字节流，不保留消息边界。UDP 保留数据报边界，协议本身不保证送达、去重或顺序。有这些需求时应用需另行处理。"),
    _Card("net.handshake", _RFC + "9293.html#section-3.5",
          "三次握手 3次握手 三次握首 tcp&握手 tcp&建立连接 tcp&建连 syn&ack 半连接队列&握手",
          "TCP 三次握手依次为 SYN、SYN+ACK、ACK。双方各自发送初始序号并确认对方的序号，第三次让服务端知道自己的 SYN 已被对端收到。"),
    _Card("net.close", _RFC + "9293.html#section-3.6",
          "四次挥手 4次挥手 四次挥首 四次分手 tcp&挥手 tcp&关闭连接 tcp&断开连接 timewait closewait 2msl",
          "TCP 两个方向可独立关闭。先收 FIN 的一方可先确认，发完余下数据再发 FIN，因此常见四次挥手。主动关闭方通常在 TIME_WAIT 等 2MSL，可重发末次 ACK 并让旧报文过期。"),
    _Card("net.window", _RFC + "5681.html",
          "拥塞控制 流量控制 拥塞窗口 流控&拥塞 接收窗口 慢启动 tcp&滑动窗口 tcp&滑窗 滑动窗口&流控 滑动窗口&拥塞控制 cwnd rwnd",
          "TCP 流量控制用接收窗口 rwnd 保护接收方，拥塞控制用拥塞窗口 cwnd 限制网络负载。在途数据受两者较小值约束，新增发送量还要扣除已在途的数据。"),
    _Card("net.reliable", _RFC + "9293.html",
          "可靠传输 tcp&可靠 tcp&重传 丢包重传 超时重传 累计确认 tcp&有序",
          "TCP 用字节序号标识数据，累计 ACK 表明下一个期望收到的连续字节序号。未确认的数据可超时重传，接收方依据序号重排、去重后按序交付。"),
    _Card("net.framing", _MAN + "man7/tcp.7.html",
          "粘包 黏包 沾包 tcp&拆包 tcp&半包 tcp&消息边界 字节流&分帧",
          "TCP 按字节交付，一次读取可能只含半条消息，也可能含多条。应用可用固定长度、分隔符或长度前缀定义边界，缓存不足一帧的部分继续读取。"),
    _Card("net.https", _RFC + "9110.html#section-4.2.2",
          "https http&加密 http&明文 tls握手 tls协议 数字证书&网站 安全超文本传输协议",
          "HTTP 本身不提供加密，HTTPS 通过 TLS 保护通信。客户端校验证书信任链及目标主机名，握手协商密钥，随后用对称密钥保护应用数据的机密性和完整性。"),
    _Card("net.http2", _RFC + "9113.html",
          "http2 http二 http二点零 http20 http&版本 http一点一&二 http&多路复用 http&队头阻塞 http&版本区别 http&版本差异",
          "HTTP/2 用带流标识的二进制帧在一条连接上交错传输多个请求和响应。使用 TCP 时，丢包仍可能阻塞同一连接上其他流的数据交付。"),
    _Card("net.http_cache", _RFC + "9111.html",
          "强缓存 协商缓存 强制缓存 http&缓存 浏览器缓存 etag cachecontrol ifnonematch lastmodified 304&缓存 http&304",
          "HTTP 缓存可用 max-age 判断新鲜度。需要验证时可用 If-None-Match 携带 ETag。资源未变时服务端可返回 304，客户端复用已缓存的正文。"),
    _Card("net.dns", _RFC + "1034.html",
          "dns 域名解析 域名系统 递归解析器 域名&递归查询 域名&迭代查询",
          "DNS 将域名解析为资源记录。递归解析器先查缓存，未命中时可从根、顶级域逐级找到权威服务器。A 和 AAAA 分别给出 IPv4 和 IPv6 地址，TTL 限制缓存时长。"),
    _Card("net.websocket", _RFC + "6455.html",
          "websocket 双向通信&浏览器 全双工&浏览器 http&upgrade",
          "经典 WebSocket 先用 HTTP/1.1 Upgrade 握手，成功时服务器返回 101。连接建立后双方均可主动发送带边界的消息，无须为每次推送新建 HTTP 请求。"),

    # Operating systems
    _Card("os.process", _MAN + "man7/pthreads.7.html",
          "进程&线程 进程和线成 进程和县城 线程共享 线程独有 多进程&多线程 线程私有 进程是什么 什么是进程 线程是什么 什么是线程",
          "进程通常拥有独立虚拟地址空间。同一进程的线程共享代码、堆和打开的文件描述符，各有自己的栈、寄存器上下文和程序计数器。共享可变数据需要同步。"),
    _Card("os.deadlock", _OS + "threads-bugs.pdf",
          "死锁 死琐 互相等待&锁 循环等待 环路等待 锁顺序",
          "死锁的四个必要条件是互斥、占有并等待、不可抢占、循环等待。预防时可统一所有线程的加锁顺序，破坏循环等待条件。"),
    _Card("os.memory", "https://docs.kernel.org/mm/page_tables.html",
          "虚拟内存 虚拟地址 逻辑地址&物理地址 内存分页 页表 页号&偏移 tlb 快表",
          "分页把虚拟地址拆成虚拟页号和页内偏移。页表将页号映射到物理页框，偏移保持不变。TLB 缓存最近的地址转换，未命中时仍可能在页表找到有效映射。"),
    _Card("os.page_fault", "https://docs.kernel.org/admin-guide/mm/concepts.html",
          "缺页中断 缺页异常 缺页错误 按需分页 缺页&磁盘 pagefault",
          "访问尚未建立有效映射的页可能触发缺页异常。内核检查访问是否合法，按需分配零页或读入数据，更新映射后重试指令。缺页不一定需要磁盘 I/O。"),
    _Card("os.context", _OS + "cpu-mechanisms.pdf",
          "上下文切换 进程切换 线程切换 进程调度&寄存器 contextswitch",
          "上下文切换要保存当前任务的寄存器、栈指针等执行状态，再恢复另一任务的状态。跨进程时还可能切换地址空间，影响地址转换和缓存命中率。"),
    _Card("os.epoll", _MAN + "man7/epoll.7.html",
          "epoll io多路复用 多路复用&文件描述符 select&poll 边缘触发 水平触发 边沿触发",
          "Linux 的 epoll 维护关注集合和就绪列表。水平触发在仍就绪时可重复通知，边缘触发通常配合非阻塞 I/O，读写到 EAGAIN 再等下一次事件。"),
    _Card("os.sync", _OS + "threads-sema.pdf",
          "信号量 线程同步 互斥锁 互斥量 semaphore mutex 临界区&互斥",
          "互斥锁通常由持锁线程释放，用来串行保护临界区。计数信号量表示可用许可数，获取时消耗许可，不足则等待，释放时归还许可，也可用于线程间通知。"),
    _Card("os.ipc", _MAN + "man7/shm_overview.7.html",
          "进程&通信 进程&通讯 共享内存 管道&进程 ipc机制",
          "进程间通信可用管道、消息队列或共享内存。共享内存让多个进程映射同一片数据，减少重复拷贝，但并发读写时仍需信号量等同步机制。"),
    _Card("os.kernel", _OS + "cpu-mechanisms.pdf",
          "用户态 内核态 系统调用 用户模式&内核 系统调度&特权 syscall",
          "用户态代码通过系统调用受控进入内核态。内核检查参数和权限，完成操作后返回。一次用户态与内核态切换可以始终在同一线程中完成。"),

    # Java
    _Card("java.equals", _JAVA + "lang/Object.html",
          "equals hashcode 哈希码 对象相等 java&双等号 java&等号区别",
          "Java 的 == 比较两个引用是否指向同一对象，equals 可定义逻辑相等。equals 相等的对象必须有相同的 hashCode，哈希码相同却未必相等。重写时要维持这份约定。"),
    _Card("java.list", _JAVA + "util/ArrayList.html",
          "arraylist linkedlist 数组列表&链表 java&动态数组",
          "ArrayList 用动态数组，按下标读取 O(1)，尾部追加均摊 O(1)，中间插入要移动元素。LinkedList 按下标定位通常需遍历，已定位时改链只需 O(1)。"),
    _Card("java.hashmap", "https://github.com/openjdk/jdk/blob/jdk-21%2B35/src/java.base/share/classes/java/util/HashMap.java",
          "hashmap 哈希map 哈希麦普 哈希马普 哈希表&树化 红黑树&扩容 哈希表&扩容",
          "OpenJDK 21 的 HashMap 用数组加链表或红黑树。常规 put 向已有 8 个节点的链桶再插入时尝试树化，数组长度小于 64 则先扩容。它本身不保证线程安全。"),
    _Card("java.concurrent_map", _JAVA + "util/concurrent/ConcurrentHashMap.html",
          "concurrenthashmap 并发哈希表 并发哈希映射 并发map 线程安全&hashmap",
          "ConcurrentHashMap 支持并发读写，普通读取通常无须阻塞。先查再写的两次独立调用仍可能交错，可用 putIfAbsent 或 computeIfAbsent 将单键操作原子化。"),
    _Card("java.volatile", _JLS + "jls-17.html#jls-17.4.5",
          "volatile 沃拉泰尔 可见性&原子性 内存可见性 禁止指令重排 happensbefore java内存模型 jmm",
          "Java 中对 volatile 变量的写先行发生于随后对它的读，保证相应的可见性和有序性。i++ 包含读、改、写，仍需加锁或用 AtomicInteger 保证整体原子性。"),
    _Card("java.monitor", _JLS + "jls-17.html#jls-17.1",
          "synchronized 同步代码块 同步方法 对象监视器 java&内置锁 对象锁&类锁",
          "synchronized 对同一监视器互斥且可重入。实例同步方法锁 this，静态同步方法锁对应的 Class 对象。正常返回或异常退出同步块都会释放该次获取的锁。"),
    _Card("java.lock", _JAVA + "util/concurrent/locks/ReentrantLock.html",
          "reentrantlock 可重入锁 重入锁 公平锁 非公平锁 trylock lockinterruptibly",
          "ReentrantLock 支持可重入、可中断获取、超时尝试和可选公平策略。与 synchronized 相比需要手动释放，通常在加锁成功后进入 try，在 finally 中 unlock。"),
    _Card("java.pool", _JAVA + "util/concurrent/ThreadPoolExecutor.html",
          "线程池 线程持 核心线程数 最大线程数 拒绝策略 任务队列&线程 threadpoolexecutor",
          "ThreadPoolExecutor 通常先创建核心线程，再尝试入队。队列满时才继续建线程直至最大线程数，仍无法接收时执行拒绝策略。无界队列可能让任务持续堆积。"),
    _Card("java.local", _JAVA + "lang/ThreadLocal.html",
          "threadlocal 线程本地变量 线程局部变量 线程变量&泄漏",
          "ThreadLocal 为每个线程分别保存值。线程池复用线程时，未清理的值可能被下一任务读到或长期占用内存。请求结束时宜在 finally 中调用 remove。"),
    _Card("java.cas", _JAVA + "util/concurrent/atomic/AtomicStampedReference.html",
          "cas 比较并交换 比较和交换 比较与交换 aba问题 原子类&自旋 compareandswap",
          "CAS 比较当前值与期望值，相等才原子更新。值从 A 变到 B 再变回 A 时，单比值发现不了中间变化。可把版本戳和值一起比较更新，识别 ABA 问题。"),
    _Card("java.memory", "https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-2.html#jvms-2.5",
          "jvm&内存 jvm&运行时 java&内存区域 java&堆栈 java堆 虚拟机栈 方法区 jvm&分区",
          "JVM 的堆和方法区由线程共享。每个线程有自己的程序计数器和虚拟机栈，调用方法时创建栈帧，保存局部变量、操作数栈等，方法结束时弹出。"),
    _Card("java.gc", _JAVA + "lang/ref/package-summary.html",
          "垃圾回收 垃圾收集器 gc机制 gc算法 可达性分析 gcroots gcroot java&gc jvm&gc java&循环引用",
          "JVM 可从 GC Roots（如活动栈帧中的引用）出发追踪对象。只有彼此强引用、从根不可达的一组对象也可以被回收。失去可达性不代表立即释放。"),
    _Card("java.loader", _JAVA + "lang/ClassLoader.html",
          "双亲委派 双亲委托 类加载器 类加载机制 classloader",
          "ClassLoader 默认加载流程先检查本加载器是否已加载，再委托父加载器，父方找不到时才调用自己的 findClass。自定义加载器可以改变这一委派行为。"),

    # Databases
    _Card("db.btree", _SQL + "innodb-physical-structure.html",
          "b加树 b加数 b家树 逼加树 比加树 bplus树 bplustree b树&索引 b树&区别 数据库索引 数据库&索引原理 mysql&索引 innodb&索引 索引&范围查询 索引&数据结构 索引&底层结构 索引&加快查询",
          "InnoDB 常规索引用 B+ 树。内部节点主要存分隔键和子页指针，扇出大、树高低。叶页按键有序相连，范围查询定位起点后可沿叶页顺序扫描。"),
    _Card("db.clustered", _SQL + "innodb-index-types.html",
          "聚簇索引 聚集索引 聚族索引 主键索引 二级索引 辅助索引 回表 覆盖索引 非聚簇索引",
          "InnoDB 聚簇索引叶节点保存整行。二级索引记录还含主键值，缺列时用它回到聚簇索引取行。查询所需列都在索引内时，覆盖索引通常可省去回表。"),
    _Card("db.leftmost", _SQL + "multiple-column-indexes.html",
          "最左前缀 最左匹配 索引&最左 最左原则 联合索引 联合锁引 组合索引 复合索引 多列索引 索引&失效",
          "联合索引 (a,b,c) 先按 a，再按 b、c 排序。普通查找可利用最左前缀 (a) 或 (a,b)。跳过 b 时，c 通常不能继续缩小连续查找区间，但仍可用于过滤。"),
    _Card("db.acid", _SQL + "mysql-acid.html",
          "acid 事务&特性 事物&四大特性 事务&四大 事务&原子性 数据库事务 事务&持久性",
          "事务的 ACID 指原子性、一致性、隔离性和持久性。操作要么整体提交要么回滚，事务须保持业务约束，并发可见性由隔离级别约束，提交结果应能经受故障。"),
    _Card("db.isolation", _SQL + "innodb-transaction-isolation-levels.html",
          "事务隔离 隔离级别 事务&隔离级别 脏读 幻读 不可重复读 可重复读 rr&rc 读已提交 读提交 读未提交 串行化&事务",
          "隔离级别从读未提交、读已提交、可重复读到串行化。脏读读到未提交值，不可重复读指同一行重读值变了，幻读指同一条件匹配的行集合变了。"),
    _Card("db.mvcc", _SQL + "innodb-consistent-read.html",
          "mvcc 多版本并发 多版本控制 快照读 一致性读 readview 读视图 版本链&事务",
          "InnoDB 的 MVCC 借助读视图判定版本可见性，必要时沿 undo 版本链找旧值。普通快照读在读已提交下每次新建视图，可重复读下通常复用首次快照读的视图。"),
    _Card("db.lock", _SQL + "innodb-locking.html",
          "间隙锁 临键锁 邻键锁 记录锁 nextkeylock gaplock innodb&行锁 mysql&行锁",
          "InnoDB 记录锁锁住索引记录，间隙锁阻止向指定间隙插入。临键锁组合记录和它之前的间隙，可在可重复读下保护范围锁定读，防止范围内插入新记录。"),
    _Card("db.logs", _SQL + "innodb-redo-log.html",
          "redolog undolog binlog 重做日志 回滚日志 二进制日志 mysql&日志 预写日志",
          "InnoDB 的 redo log 用于崩溃后重放页修改，undo log 用来回滚和构造旧版本。MySQL 服务层的 binlog 记录逻辑变更，可用于复制和按时间点恢复。"),
    _Card("db.join", _SQL + "join.html",
          "左连接 左外连接 右连接 内连接 左联接 内联接 leftjoin innerjoin leftouterjoin 数据库&连接查询 sql&join",
          "INNER JOIN 只返回满足条件的匹配行。LEFT JOIN 还保留左表未匹配行，右侧列补 NULL。在 WHERE 中要求右列等于某个非空值，会滤掉这些未匹配行。"),
    _Card("db.explain", _SQL + "explain-output.html",
          "explain 慢查询 慢sql sql优化 优化sql 查询优化 sql&执行计划 mysql&执行计划",
          "MySQL 可用 EXPLAIN 检查执行计划。看 type 了解访问方式，key 看选用的索引，rows 是预计检查行数。结合过滤条件、排序以及实际耗时判断瓶颈。"),
    _Card("db.count", _SQL + "aggregate-functions.html",
          "count星 count列 count字段 count1 count&null count&区别 sql&计数 count去重",
          "SQL 的 COUNT(*) 统计结果行数，COUNT(列) 只统计该列非 NULL 的行，COUNT(DISTINCT 列) 统计不重复的非 NULL 值。COUNT(1) 对每一行都计数。"),
)


# Keep only a bounded tail of live transcription. Spaces and punctuation may
# separate spoken letters. Preserve word boundaries so "cas" won't match "case".
_TOKENS = re.compile(r"[a-z]+|[0-9]+|[\u3400-\u9fff]")
_QUESTION = re.compile(
    r"(?:(?<![a-z])(?:lc|leetcode)|力扣|力口|题号|(?<![a-z])#|第(?=[0-9零一二三四五六七八九十百]+题))"
    r"(?:第)?([0-9]+|[零一二三四五六七八九十百]+)(?![0-9零一二三四五六七八九十百千万]|\.\d)"
)
_URL = re.compile(r"https?://[^\s，。！？、]+")
_DIGITS = "零一二三四五六七八九"


def _spoken(number: str) -> str:
    """Canonical Chinese reading for the site's one- to three-digit IDs."""
    h, t, u = (int(c) for c in number.zfill(3))
    out = _DIGITS[h] + "百" if h else ""
    if t:
        out += ("" if not h and t == 1 else _DIGITS[t]) + "十"
    elif h and u:
        out += "零"
    return out + (_DIGITS[u] if u else "")


def _grams(text: str) -> set[str]:
    return {text[i:i + n] for n in (2, 3) for i in range(len(text) - n + 1)}


def _build_index():
    # Use broad terms only when no more precise cues match the utterance.
    general = {"tcp", "tcp协议", "数据库事务", "数据库索引", "mysql&索引", "innodb&索引"}
    # Postings are built once. A query touches only overlapping cards. Count
    # each gram once, so repeating a filler or term cannot inflate its score.
    by_number = {}
    cues = []
    postings = defaultdict(list)
    for i, card in enumerate(_CARDS):
        if card.source.startswith("InterviewForge"):
            number = card.source.split("#")[1]
            by_number[number] = by_number[_spoken(number)] = i
            by_number["".join(_DIGITS[int(n)] for n in number)] = i
        alternatives = []
        grams = _grams(card.fact.lower())
        for cue in card.cues.split():
            parts = tuple(cue.split("&"))
            strength = 1 if cue in general else min(8, sum(map(len, parts)))
            alternatives.append((parts, strength))
            for term in parts:
                grams.update(_grams(term))
        cues.append(sorted(alternatives, key=lambda alt: -alt[1]))
        for gram in grams:
            postings[gram].append(i)
    return by_number, cues, dict(postings)


_BY_NUMBER, _CUES, _POSTINGS = _build_index()


def _contains(query: str, term: str, boundaries: set[int]) -> bool:
    start = query.find(term)
    while start >= 0:
        if start in boundaries and start + len(term) in boundaries:
            return True
        start = query.find(term, start + 1)
    return False


def lookup(text: str) -> list[dict]:
    """Return at most three public facts. No query or result is retained."""
    if not isinstance(text, str) or not text:
        return []
    normalized = unicodedata.normalize("NFKC", text[-1024:]).lower()
    normalized = _URL.sub(" ", normalized).replace("+", "加").replace("*", "星")
    tokens = _TOKENS.findall(normalized)
    query = "".join(tokens)
    boundaries = {0}
    end = 0
    for token in tokens:
        end += len(token)
        boundaries.add(end)

    if not query:
        return []

    scores = {}
    for m in _QUESTION.finditer(re.sub(r"\s+", "", normalized)):
        i = _BY_NUMBER.get(m[1].lstrip("0"))
        if i is not None:
            scores[i] = 100

    overlap = defaultdict(int)
    for gram in _grams(query):
        for i in _POSTINGS.get(gram, ()):
            overlap[i] += len(gram) - 1

    # A bare topic can have a narrower meaning in a named domain. Suppress
    # only the ambiguous cue, keeping independent explicit requests intact.
    skip = set()
    if _contains(query, "tcp", boundaries) or "流控" in query or "拥塞控制" in query:
        skip.update(("滑动窗口", "滑窗"))
    if not _contains(query, "java", boundaries) and not _contains(query, "jvm", boundaries) and any(
        _contains(query, term, boundaries) for term in ("python", "golang", "go", "javascript")
    ):
        skip.update(("垃圾回收", "垃圾收集器", "可达性分析", "gc机制", "gc算法"))

    fallback = {}
    for i, hits in overlap.items():
        # N-gram similarity alone is unsafe for short utterances like “缓存”.
        # Require a full cue. Longer cues and independent evidence win ties.
        best = 0
        for parts, strength in _CUES[i]:
            if len(parts) == 1 and parts[0] in skip:
                continue
            if all(_contains(query, term, boundaries) for term in parts):
                best = strength
                break
        if best == 1:
            fallback[i] = hits
        elif best:
            scores[i] = scores.get(i, 0) + best * 3 + min(hits, 20)

    if not scores:
        scores = fallback

    ranked = sorted(scores, key=lambda i: (-scores[i], i))
    return [
        {"id": card.id, "fact": card.fact, "source": card.source}
        for card in (_CARDS[i] for i in ranked[:3])
    ]
