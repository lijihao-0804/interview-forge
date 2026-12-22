# Java 并发编程：线程、锁、JMM 与高并发基础

## 1. 怎么用这份笔记

你给判题系统提交了一份答案。浏览器转了两秒，显示超时。你又点一次，后台出现两条扣费记录，管理员却只在任务列表里看见一行。沿着这一次点击，我们会遇见几乎所有重要的 Java 并发问题。

先约定实验环境。使用 JDK 21 或 25，无第三方依赖。完整程序以类名命名，保存为 UTF-8 文件，例如 `java Ticket.java` 直接运行，或 `javac -encoding UTF-8 Ticket.java` 后执行 `java Ticket`。其余方法片段用来替换局部逻辑。模拟评测只计算数字或等待信号，不执行用户代码。真实判题需要隔离执行环境，线程池无法承担这项职责。

### 把一次运行变成证据

准备三张纸。第一张记对象身份，两个变量能否指向同一个对象？第二张画时间，沿每个线程向下读，把一次复合操作拆成读、判断、写。第三张记账，列出每个分支拿走了什么，正常、失败、取消各由谁归还。读到一个新工具，试着指出它能擦掉哪一行错误交错。

第一次先跑 Ticket 和 Lost，再读到监视器。第二次带着“任务究竟有没有被接受”看容器、线程池和 Future。最后把异步链换成虚拟线程，复用同一套超时与限流测试。做过项目的读者可以先做第 18 章的故障卷；凡是只能答出类名的题，都值得回到对应章节手画一次执行过程。

实验里有两类预期。用门闩约束过的程序可以断言结果；调度、耗时和采样只能给出观察方法。连跑一万次没出错，也无法证明另一种合法执行不存在。反过来，想否定一个“总是安全”的实现，只需构造一条符合规范的坏路径。

## 目录

目录沿请求流组织。前四课跟踪数据从入口到工作线程的旅程，接下来五课决定谁能修改它，再往后讨论任务从接纳到终止的整个生命周期。编号沿用课内引用，复习时可以从故障直接跳转。

- [2. 学习地图：并发必考什么](#2-学习地图并发必考什么)
- [3. 线程基础：创建、状态与中断](#3-线程基础创建状态与中断)
- [4. 并发三要素与 Java 内存模型](#4-并发三要素与-java-内存模型)
- [5. volatile 深入](#5-volatile-深入)
- [6. synchronized 原理与锁升级](#6-synchronized-原理与锁升级)
- [7. CAS 与原子类](#7-cas-与原子类)
- [8. AQS 源码精读](#8-aqs-源码精读)
- [9. ReentrantLock 与锁家族](#9-reentrantlock-与锁家族)
- [10. 并发集合](#10-并发集合)
- [11. 线程池 ThreadPoolExecutor 精读](#11-线程池-threadpoolexecutor-精读)
- [12. ThreadLocal 与内存泄漏](#12-threadlocal-与内存泄漏)
- [13. 并发工具类](#13-并发工具类)
- [14. CompletableFuture 与异步编程](#14-completablefuture-与异步编程)
- [15. 死锁、活锁与饥饿](#15-死锁活锁与饥饿)
- [16. 虚拟线程与结构化并发](#16-虚拟线程与结构化并发)
- [17. 高并发实战与排查](#17-高并发实战与排查)
- [18. 高频自测题与参考资料](#18-高频自测题与参考资料)

## 2. 学习地图：并发必考什么

### 2.1 先让一个任务跑通

请求携带租户、提交号和答案。网关根据前两项生成业务键 K。对同一键，重复提交应拿到同一份评测结果。我们暂时假定同一个键总对应同一份答案，稍后再拆掉这个假设。

```mermaid
flowchart LR
    %% narrow: TD
 U[客户端] --> G[入口]
 G --> D{已有记录}
 D -->|有| R[返回状态]
 D -->|无| Q[等待执行]
 Q --> W[评测]
 W --> P[提交结果]
 P --> R
```

先删掉去重、网络和数据库，只留下跨线程传递一份答案和一个结果。Runnable 描述一件做完即可的事，Callable 可以返回值和抛检查异常。Future 像取件凭证，等待它可能阻塞当前线程。

```java
import java.util.concurrent.*;

class Ticket {
    record Job(String key, String answer) {}
    record Score(String key, int points) {}
    public static void main(String[] args) throws Exception {
        var job = new Job("t7/42", "42");
        Callable<Score> work = () ->
            new Score(job.key(), job.answer().equals("42") ? 100 : 0);
        try (var pool = Executors.newFixedThreadPool(2)) {
            Future<Score> receipt = pool.submit(work);
            System.out.println("accepted");
            System.out.println(receipt.get());
        }
    }
}
```

控制台先打印 accepted，再打印 `Score[key=t7/42, points=100]`。两行都由主线程打印。把日志加在 lambda 开头，工作线程完全可能先于 accepted 输出。提交返回、开始执行、返回业务结果是三个事件。这里用固定池只提交一项任务，池的默认排队方式留到第 11 章审查。

将表达式改为 `Integer.parseInt("bad")`。提交仍可能成功，第二行改成未捕获异常栈。沿 cause 往下找 NumberFormatException。若丢掉凭证，主线程就可能打印完 accepted 并正常退出，评测失败埋在凭证里。即使退出时关闭了池，也没人替你核对业务结果。

### 2.2 给“只做一次”下定义

并发允许两个任务的生存期重叠，单核轮转就能做到。并行要求某一刻真有多个计算同时执行。单核也会重复扣费，因为线程可以在检查之后、写入之前让出处理器。

| 时刻 | 请求甲 | 重试乙 | 结果表 |
|---|---|---|---|
| 1 | 查 K 为空 | | 空 |
| 2 | | 查 K 为空 | 空 |
| 3 | 扣一份额度 | | 空 |
| 4 | | 扣一份额度 | 空 |
| 5 | 写 100 | 写同样的 100 | 一行 |

即使表的每次读写都独立安全，最后一行也掩盖了两次外部副作用。需要先争取执行资格。把“没有记录就登记我的凭证”做成一个原子操作，赢者才提交，输者订阅。若赢者在登记与提交之间失败，必须让订阅者知道失败，否则解决了重复，又制造了永远等待。

给系统写四条可核对的约束。

* 同一进程、同一键、同一代最多一个所有者。进程重启、多副本和跨库扣费超出了这个保证。
* 每个已经发出的凭证最终要有成功、失败或取消。在下游可能永久卡死的世界里，这需要额外的截止时间和监督者。
* 同时占用的评测槽不能超过预算。请求放弃等待时，后台可能还占槽。
* 返回成功必须能读到对应版本的完整结果。两个字段分别合法，组合也可能从未存在。

第一和第三条关乎安全性，第二条要求进展，第四条把内存可见性和业务一致性连起来。吞吐量每秒完成多少件，延迟从哪个时刻量到哪个时刻，要另外定义。一个拒掉所有请求的系统，延迟可以很好看。

### 2.3 第一道设计练习

假定甲的网络连接断了，乙用相同 K 查询。甲是否应该取消任务？再给出一条即使只有一台机器也会丢结果的时间线。

**推演。** 如果服务承诺“受理后可查询”，任务属于服务，甲仅拥有自己的等待。断开连接最多移除甲的订阅。若承诺“最后一个观察者离开即可停”，需要让新增订阅与最后一个退出互斥，否则乙可能加入刚要取消的这一代。定义好取消已经开始时新请求是等待旧代退出还是创建新代。

即使只有一个工作线程，先回受理再把任务写入内存队列，进程在这两步之间崩溃就丢单。把顺序倒过来也挡不住内存随进程消失。需要可恢复受理时，先在持久存储中登记键、答案摘要和待办状态，提交事务后再回复；恢复者重扫待办，最终写入按键和代号去重。锁的保护范围到进程为止。

## 3. 线程基础：创建、状态与中断

### 3.1 谁在调用，谁在运行

执行 `new Thread(work)` 只构造对象。对普通平台 Thread 调 `run()` 相当于在当前调用栈中执行方法，异常沿这条栈返回。`start()` 让新的执行流获得调度资格，调用方不会等到任务结束。一个 Thread 对象只能成功启动一次。想重复执行同一段工作，可以重复构造线程或提交任务，先确认任务本身能共享。

继承 Thread 能覆写 run，代价是把任务绑定到线程类型。实现 Runnable 更容易交给不同执行器。把 Callable 包进 FutureTask，既能交给 Thread，又能在另一端取值。所谓三种创建方式，实际上分属三个问题，工作内容、执行载体、结果交接。

```java
import java.util.concurrent.*;

class Life {
    public static void main(String[] args) throws Exception {
        var entered = new CountDownLatch(1);
        var gate = new CountDownLatch(1);
        var task = new FutureTask<String>(() -> {
            entered.countDown();
            try {
                gate.await();
                return "normal";
            } catch (InterruptedException e) {
                boolean cleared = !Thread.currentThread().isInterrupted();
                Thread.currentThread().interrupt();
                return "caught, cleared=" + cleared;
            }
        });
        Thread worker = new Thread(task, "judge-1");
        System.out.println(worker.getState());
        worker.start();
        entered.await();
        worker.interrupt();
        System.out.println(task.get());
        worker.join();
        System.out.println(worker.getState());
    }
}
```

读者可能担心中断到得太快。entered 只证明线程走到了 countDown，不保证已进入 await。若先中断，await 在入口检查到标志；若已阻塞，等待被打断。gate 永不打开，两条路径都输出 NEW、caught, cleared=true、TERMINATED。这个例子故意把中断转成正常字符串，因此 Future 并未取消。生产中如需让上层按失败处理，可以直接让 Callable 抛出 InterruptedException。

把 start 改成 run，主线程会自己等在 gate，后面的 interrupt 永远轮不到执行。做这个变体前先把 await 换成带超时版本。把 task.get 和 join 区分开来，前者观察任务结局，后者确认整个线程结束。复用的工作线程可以在一个任务完成后继续活很久。

### 3.2 把六个状态读成下一步所需的事件

```mermaid
stateDiagram-v2
 [*] --> NEW
 NEW --> RUNNABLE: start
 RUNNABLE --> BLOCKED: 争监视器
 BLOCKED --> RUNNABLE: 取得锁
 RUNNABLE --> WAITING: park或等待
 WAITING --> RUNNABLE: 恢复
 WAITING --> BLOCKED: 重入监视器
 RUNNABLE --> TIMED_WAITING: 限时等待
 TIMED_WAITING --> BLOCKED: 重入监视器
 TIMED_WAITING --> RUNNABLE: 到时或唤醒
 RUNNABLE --> TERMINATED: 退出
```

这是诊断用的简图，采样可能跳过中间状态。Java 的 RUNNABLE 合并了正在执行和等待处理器，还可能出现在本地 I/O 中。看见十个 RUNNABLE 先核对线程 CPU 增量。BLOCKED 特指等待进入对象监视器，包括 wait 醒来后再次进入。ReentrantLock 竞争者通常经 park 显示 WAITING 或 TIMED_WAITING。两者业务上都在等锁，过滤 BLOCKED 会漏掉后者。

| 调用 | 需要预先持锁 | 暂停时释放什么 | 结束等候的线索 |
|---|---|---|---|
| Thread.sleep | 无 | 不释放持有的锁 | 时间、中断 |
| obj.wait | obj 监视器 | 该监视器的全部重入层数 | 通知、中断、超时或虚假唤醒，须重获 |
| t.join | 调用者无需预先持锁 | 不替你释放其他业务锁 | t 结束、中断或限时返回 |
| LockSupport.park | 无 | 不自动释放锁 | 许可、中断或虚假返回 |

sleep 是静态方法，即便写成 `worker.sleep(50)`，睡的也是调用者。join 的限时版本返回后检查 isAlive，别把等待期满解读成目标线程已退出。不要轮询 getState 决定能不能安全读写对象，读到状态再行动之间对方早已可以跑出几百行代码。

<!--lab:jc-states-->

### 3.3 一次取消经过三道门

第一道门，发出请求。interrupt 设置中断状态或触发特定阻塞 API 的中断行为。第二道门，工作代码得有观察点。纯计算按批检查 `Thread.currentThread().isInterrupted()`，它保留标志。静态 `Thread.interrupted()` 查询并清除当前线程标志，连续调用两次通常得到不同结果。第三道门，在一致的边界退出。若已预扣额度，先回滚或登记补偿，再退出。

```java
static void consume(java.util.concurrent.BlockingQueue<Runnable> jobs) {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            Runnable next = jobs.take();
            next.run();
        }
    } catch (InterruptedException stop) {
        Thread.currentThread().interrupt();
    } finally {
        // 仅清理本消费者拥有的资源
    }
}
```

在 take 内被打断，异常路径会清掉标志，方法不能向上抛时恢复标志并离开。若 catch 放进循环，恢复标志后又无条件 take，下一轮可能立即再抛，空队列也能烧满 CPU。已经取出任务时，取消与执行的竞争需要任务自己的协议。这里默认取到就交给 next，且未捕获的运行时异常会终止消费者。面向长驻服务还要定义失败记录和替补机制。

争取 synchronized 入口没有可中断的获取接口。park 因中断返回一般保留标志。某些 I/O 需要关闭资源或由客户端设置读超时，不能把 interrupt 当作通用终止命令。强行中止可能在转账只完成一半时暴露对象。守护线程也不承担关机时的必达工作，最后一个非守护线程结束后 JVM 可以开始退出。

<!--lab:jc-interrupt-->

#### 让中断落在三个不同的入口

评测员已经收到撤离指令，手头却还有一份必须归档的成绩。现在让它带着已设置的中断标志，依次经过监视器、可中断锁和门闩。先不用第二个线程。把发令者和收令者合成一个人，可以消掉“究竟有没有收到”这个变量。第二轮才需要让别的线程占住锁。

```java
import java.util.concurrent.*;
import java.util.concurrent.locks.*;

class RedFlag {
    static void show(String where) {
        System.out.println(where + " " + Thread.currentThread().isInterrupted());
    }
    public static void main(String[] args) {
        var me = Thread.currentThread();
        var lock = new ReentrantLock();
        var open = new CountDownLatch(0);
        Object guard = new Object();
        me.interrupt();
        synchronized (guard) { show("inside"); }
        LockSupport.park();
        show("park");
        try {
            lock.lockInterruptibly();
            try { throw new AssertionError(); }
            finally { lock.unlock(); }
        } catch (InterruptedException e) {
            show("lock");
            me.interrupt();
        }
        try {
            open.await();
            throw new AssertionError();
        } catch (InterruptedException e) {
            show("open");
            me.interrupt();
        }
        System.out.println(Thread.interrupted() + "/" + Thread.interrupted());
    }
}
```

在标准 JDK 上依次读到 `inside true`、`park true`、`lock false`、`open false`、`true/false`。试着只看每次打印之前的最后一个动作。进入空闲监视器并未消耗标志。park 有理由立即返回，也没有替我们清掉它。下一把锁无人持有，获取仍抛异常，因为这个入口先响应中断。门闩甚至从出生起就是开的，await 同样先查中断。最后两次静态调用按从左到右的次序求值，第一次消费了标志，第二次才得到 false。删去第一个 catch 的恢复语句，程序会在开门处抛 AssertionError。那一处失败正好证明上层协议依赖下层是否传递请求。

现在把故事改回两个线程。甲拿着 guard，乙要在里面写一行记录。甲在乙尝试进入前或尝试期间发中断，随后释放 guard。乙进入后若写记录之前只调用一次普通方法，它仍可能把记录写完。要选择“收到就跳过”，可以在进入之后重新检查，但发令仍可能落在检查之后。若产品要精确定义哪一方赢，就把请求状态初值设为 PENDING，撤离与领取分别争取转成 WITHDRAWN 和 CLAIMED。只有一次转换成功，败者读取胜方状态决定如何答复。中断用来让等候者早点回来检查这份记录。第 7 章会提供实现这个裁决的原子操作。

对照 [Thread 的中断契约](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#interrupt())、[LockSupport.park](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html#park())、[ReentrantLock.lockInterruptibly](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html#lockInterruptibly()) 和 [CountDownLatch.await](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html#await())。换其他锁实现要重看它对中断优先级的承诺。

### 3.4 看栈练习

主线程在 `synchronized (ledger)` 内启动子线程并 join；子线程第一句也是 `synchronized (ledger)`。主线程等谁？哪个线程 BLOCKED？把 join 换成 sleep 有用吗？

主线程等待子线程结束，子线程 BLOCKED 等 ledger，主线程仍持有它。sleep 只会把无限环改成定时停顿，醒来时没有得到任何完成保证。应先锁内复制输入，出锁启动和等待，再锁内按版本确认结果仍适用。若复制的是可变列表的引用，子线程依然可能看到后续修改，下一章要处理的就是这一步。

## 4. 并发三要素与 Java 内存模型

### 4.1 先让两个诚实的线程算错账

后台每完成一题就给 finished 加一。两名评测员都只做一次，主线程等两人下班再看总数。即便 finished 用 volatile 修饰，也能让结果稳定等于一。

```java
import java.util.concurrent.*;

class Lost {
    static volatile int finished;
    public static void main(String[] args) throws Exception {
        var read = new CountDownLatch(2);
        Runnable add = () -> {
            int mine = finished;
            read.countDown();
            try {
                read.await();
            } catch (InterruptedException e) {
                throw new AssertionError(e);
            }
            finished = mine + 1;
        };
        Thread a = new Thread(add), b = new Thread(add);
        a.start();
        b.start();
        a.join();
        b.join();
        System.out.println(finished);
    }
}
```

把 `finished++` 拆开，让两个线程读完才许写。这多了一道同步，但未改变“旧值加一再写回”的计算方式。没有门闩时同样的交错也可能发生。

| 步骤 | A 的私有 mine | B 的私有 mine | 共享 finished |
|---|---|---|---|
| 初始 | 未赋值 | 未赋值 | 0 |
| A 读完 | 0 | 未赋值 | 0 |
| B 读完 | 0 | 0 | 0 |
| B 写回 | 0 | 0 | 1 |
| A 写回 | 0 | 0 | 1 |

最后一步 A 没有再读 finished，即使 B 的写立即对全世界可见，A 用的还是 mine。**原子性**要求其他参与者看不到这个更新被插入干扰后的效果。可以给读改写整体上锁，或用 AtomicInteger.incrementAndGet。若门闩留在同一把锁内，第一个拿锁的人会一直等拿不到锁的第二个人。修复算法时也得修复测试装置。

把问题改成“工作线程已写入 100，入口轮询时能否看见”，这叫**可见性**。再增加一个 ready 字段，问“入口看见 ready 时能否保证分数也写好了”，这又需要**有序性**。三个问题互相关联，不能由“用了线程安全类”一句话一起回答。

### 4.2 规范为什么要给读操作划边界

单线程程序中，编译器可以复用寄存器里的值、消除无效写、调整独立运算顺序，只要当前线程的可观察行为符合单线程语义。这个常说的 as-if-serial 约束，不自动替另一个线程安排观察顺序。处理器也有存储缓冲和不同的内存次序。Java 内存模型 JMM 在这些实现之上定义程序允许出现哪些观察结果。

把它画成主内存和工作内存可以帮助入门，但不要从图里推导“每次读都必须到内存条”。堆、虚拟机栈、方法区回答运行时数据放在哪里。JMM 回答一条读可以观察哪个写。栈上的局部引用各自独立，它们指向的对象却可以相同。

```java
// 两个普通字段，初始为 0 和 false
// 线程 A
score = 100;
ready = true;

// 线程 B
if (ready) use(score);
```

沿线程 A 看，两条写有程序顺序；沿 B 看，先判断再读取。跨过两条线的空白，B 读到 true 这件事本身没有为普通字段建立同步。因此不能排除 use(0)。甚至将 if 改成 `while (!ready) {}` 也没有最终退出保证。加一行 println 会改变调度，还可能通过内部同步改变程序，调试时“恢复正常”并不稀奇。

### 4.3 用 happens-before 连一条可检查的路径

记 A → B 表示 A happens-before B。它是偏序，两个动作可能无法比较。若每个冲突访问之间都有恰当顺序，推理会简单得多。冲突指访问同一变量且至少一方写。普通冲突访问缺少 HB 排序是数据竞争的典型情形。即使没有普通数据竞争，检查后再操作仍可能有业务竞态，Lost 就说明了差别。

| 可以画边的起点 | 终点 | 容易画错之处 |
|---|---|---|
| 同一线程中较早动作 | 程序序中后续动作 | 跨线程不能照抄源码顺序 |
| 释放监视器 m | 随后获得 m | 换成同名的另一个对象无效 |
| 写 volatile v | 同步序中随后读 v | 读另一个标志不自动相连 |
| 调用 start | 被启动线程内的动作 | start 后修改输入不在这条保障内 |
| 线程中的全部动作 | 另一线程确认它已终止 | 限时 join 期满不充分 |
| 发起中断 | 检测到该次中断 | 随意一次查询不够 |
| 对象构造器结束 | 该对象终结器开始 | 历史规则，不用终结器管理资源 |
| A → B 且 B → C | A → C | 传递性需要中间边真实存在 |

规范还给默认初始化规定了顺序。读到默认零值和读到业务构造完成的值，是两种不同保障。对普通非 volatile 的 long 和 double，规范仍允许把一次访问拆成两半；即使目标机器整字访问，复合更新的问题仍在。详见 [JLS 17.4、17.5 和 17.7](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html)。

现在把 ready 单独声明为 volatile，只允许一个发布者从 false 写到 true 一次，发布后不再改分数。

```mermaid
flowchart LR
    %% narrow: TD
 subgraph A[评测线程]
 W[写分数] --> V[写就绪]
 end
 subgraph B[入口线程]
 R[读到就绪] --> S[读分数]
 end
 V -->|同一标志| R
```

由传递性 W → S。为什么不能读到旧零值？默认写先于 W，W 又先于 S，中间已经有一次必须被尊重的覆盖写。若另一个线程又写了 80，必须把它也画进去；一条 HB 路径无法替你裁定所有竞争写。

<!--lab:jc-publish-->

#### 给一条读列候选写，别急着画执行时间

把一个分数改成三次写。初始写 D 为 0，评测员写 W1 为 60，公布及格后又写 W2 为 90。复核员只在公布标志为真时读一次 R。这里 flag 是 volatile，score 是普通 int，只有这一个写者。复核员读到 60 究竟算不算读旧？先把源程序摊开。

```text
评测员      W1: score=60   →   V: flag=true   →   W2: score=90
                                   │
                                   │ 同一 volatile 上的交接
                                   ↓
复核员                         F: 读到 true   →   R: 读 score
```

从 V 伸出两条箭头，一条通向 W2，一条经 F 通向 R。两条线有共同起点，并不能让一条线的终点先于另一条线的终点。把每个候选写 w 放到 [JLS 17.4.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5) 的两项筛选里。若 R 先行于 w，排除它。若另有写 w′，同时满足 w 先行于 w′ 且 w′ 先行于 R，也排除 w。这里的“先行”全部按 happens-before 判断。

| R 想取谁的值 | 是否读到了 HB 意义上的未来 | 有没有必经的覆盖写 | 本例裁决 |
|---|---|---|---|
| D 的 0 | 没有 | D → W1 → R | 禁止 |
| W1 的 60 | 没有 | W2 与 R 不可比 | 保留 |
| W2 的 90 | 没有 | 没有更晚的写 | 保留 |

对保留下来的值还要给证据。让评测员刚公布就被切走，复核员读完再续写，得到 60。让评测员一口气做完再换人，得到 90。两条普通顺序执行足以证明可能性。只通过头两项筛选，通常还不能宣布任意组合合法。规范还要求同一执行中所有读写彼此相容，满足线程内语义、同步序一致性以及因果性等条件，见 [17.4.7 至 17.4.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.7)。

如果负责人坚持公布之后只许看到 60，该把 W2 提前到 V 之前吗？这样反倒只许看到 90。把 W2 移到另一份草稿，交给复核员的是不再改动的 v1，才保得住公布时的值。反过来，若复核员必须等最终分数，给第二次写单独的完成信号或等评测员终止，再读取。两种修改各去掉一个允许结果，方向恰好相反。

再把 F 的结果改成 false，仍强行读取 score。此时 60 是否违法？评测员写完 60，没来得及公布，复核员就可以先读到 false 再读到 60。把 false 解释成“尚未有人动过这份数据”，会在撤回、重复派发等代码里产生新的错判。条件不成立只够让这个分支停止使用结果。

### 4.4 不要遗漏库提供的边

回看 Ticket。构造 Job 在提交前，执行器保证提交前动作先于任务执行，异步计算的动作又先于对应 Future.get 成功返回之后的动作。主线程可以安全使用结果。若构造参数换成 ArrayList，提交后继续往里塞测试点，后续 add 没搭上这趟车。安全发布解决交接瞬间，后续共享修改仍需协议。

同理，放入并发队列前的写可经对应元素的取出交接，countDown 之前的动作可经成功 await 交接。注意“对应元素”和“成功”。poll 返回 null 没取到那条消息，超时的 await 返回 false 也没有证明整批已完成。集中查阅 [java.util.concurrent 包的内存一致性说明](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html)。

final 有特别的构造期保证。构造时不让 this 逸出，另一线程即便通过有问题的方式拿到引用，也能享受正确构造的 final 字段初始化语义，包含一定范围的可达初始化状态。它不保证那个引用何时能被读到，也不冻结此后的可变集合。构造器里把 this 注册到已经运行的事件总线，回调可能在字段赋值前执行。用工厂先构造再注册，随后按队列或锁协议交接，证明更短。

#### final 的保护能沿引用走多远

把成绩对象的构造过程缩成两行。`final int[] scores` 在构造器里接收 `new int[]{80}`，普通字段 `int rank` 随后赋 3。构造器不让 this 逸出，结束后写者把对象放在一个普通静态字段中。读者只读一次静态字段到局部变量 r，若非空，再读 r.scores[0] 和 r.rank。先假定此后没有任何人改数组。

| 观察 | 能否排除 | 推理起点 |
|---|---|---|
| r 为 null | 不能 | 普通共享引用没有保证及时可见 |
| r 非空但 scores 为 null | 能 | 正确构造的 final 引用 |
| r 非空，沿 scores 读到初始 0 | 能 | 通过 final 字段解引用到构造期已写好的数组元素 |
| r 非空，rank 为 0 | 不能 | 它是另一个普通字段，不在这条解引用路径上 |

尤其留意最后一行。读取 final 字段不是给整个接收对象做了一次通用 acquire。按 [JLS 17.5.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.5.1) 的构造冻结和解引用规则，沿这条路径看见初始化数组，与读同一对象上的其他普通字段是两件事。实际设计仍应用正常同步发布，让读者能可靠获得整份对象。

把条件改成写者发布后又把 scores[0] 改为 90。读者可能看到 80 或 90，不能说 final 锁住了数组内容。再把数组预先单独放在另一个普通静态字段 raw 中，读者根本不经 r.scores 而用 raw 查分，刚才针对那条解引用链的证明也不能直接搬过去。用笔从取引用的位置一直连到取元素的位置，比只看字段声明更可靠。

### 4.5 纸上实验，两个零从哪里来

普通 int x、y 初值都是 0。甲执行 `x=1; a=y;`，乙执行 `y=1; b=x;`，主线程 join 两者后读 a、b。可以同时为零吗？若 x、y 都是 volatile 呢？

普通版本允许同时为零。若坚持用一条保持各线程程序顺序的串行时间线解释，就得让甲读先于乙写，乙读先于甲写，再连上两条程序序，得到一个环。这正好说明无同步程序不能总按顺序一致性去模拟。join 把两人的结果带回主线程，没有给两人之间补边。

volatile 版本中，四个相关同步动作要能排成与程序序一致的同步序。两次都读初值要求两次读都在对方写前，刚才的环使它不可能。只把 a、b 改为 volatile 则没有解决 x、y 的竞争。实测看不见双零时，能报告的结论只限于这次环境和样本。

<!--lab:jc-orders-->

#### 把四种结果装进同一个计数器

手算时最容易偷加的边是“主线程先 start 甲，所以甲先写”。为了反复试验，我们让两个常驻线程每轮各做两步，主线程只在轮次之间清场。用三方屏障的第一次会合宣布本轮变量已清零，第二次会合收齐本轮输出。两次之间不要调用日志、随机数生成器或额外锁。只改变 x、y 的访问模式，输出位置一直用普通字段。

```java
import java.lang.invoke.*;
import java.util.Arrays;
import java.util.concurrent.*;

class CrossRead {
    static int x, y, a, b;
    static final VarHandle X, Y;
    static {
        try {
            var l = MethodHandles.lookup();
            X = l.findStaticVarHandle(CrossRead.class, "x", int.class);
            Y = l.findStaticVarHandle(CrossRead.class, "y", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
    static final int N = 50000;
    static final CyclicBarrier phase = new CyclicBarrier(3, () -> {});
    static void meet() {
        try { phase.await(10, TimeUnit.SECONDS); }
        catch (Exception e) { throw new AssertionError(e); }
    }
    static int act(VarHandle out, VarHandle in, int mode) {
        if (mode == 0) {
            out.set(1);
            return (int) in.get();
        }
        if (mode == 1) {
            out.setRelease(1);
            return (int) in.getAcquire();
        }
        out.setVolatile(1);
        return (int) in.getVolatile();
    }
    static void runSide(boolean left, int mode) {
        for (int i = 0; i < N; i++) {
            meet();
            if (left) a = act(X, Y, mode);
            else b = act(Y, X, mode);
            meet();
        }
    }
    public static void main(String[] args) throws Exception {
        for (int m = 0; m < 3; m++) {
            int mode = m;
            int[] count = new int[4];
            Thread l = new Thread(() -> runSide(true, mode));
            Thread r = new Thread(() -> runSide(false, mode));
            l.start();
            r.start();
            for (int i = 0; i < N; i++) {
                x = y = 0;
                a = b = -1;
                meet();
                meet();
                if ((a & ~1) != 0 || (b & ~1) != 0) throw new AssertionError();
                count[2 * a + b]++;
            }
            l.join();
            r.join();
            System.out.println(mode + " " + Arrays.toString(count));
            if (mode == 2 && count[0] != 0) throw new AssertionError();
        }
    }
}
```

按二进制读下标。`2*a+b` 把甲放在高位，所以第 1 号格表示甲没看到乙、乙看到了甲。最右一格只要求两人都先写再让对方读到，无须分辨哪次写先执行。每行总和应为 50000，若不是，先查计数和异常退出。-1 是输出哨兵，能帮你发现有一侧忘写。输入和输出故意分开放，不能先把 a 当临时变量再让乙通过它找本轮编号。

| 模式 | 00 | 01 的一条证据 | 10 的一条证据 | 11 的一条证据 |
|---|---|---|---|---|
| 0 普通访问 | 允许 | 甲跑完再跑乙 | 乙跑完再跑甲 | 两写后两读 |
| 1 release 与 acquire | 不应排除 | 同左侧顺序执行 | 乙先做完 | 两写后两读 |
| 2 volatile | 禁止 | 甲先做完 | 乙先做完 | 两写后两读 |

为什么模式 1 不能照抄模式 2 的反证？若读都取自清零，两个 acquire 都没接到对方这轮的 release。各自变量上的观察顺序可以画成两行。

```text
x 线    清零 → 乙读到 0 → 甲写 1
y 线    清零 → 甲读到 0 → 乙写 1
```

图上箭头表示各位置为解释这组观察所需的先后，别把读初值到对方写的箭头画成 HB。模式 2 要把两行塞入同一同步序，同时保留甲写 x 在读 y 之前、乙写 y 在读 x 之前，沿任意一点走都会回到自己。模式 1 缺的正是这个跨位置的全序要求。普通版本中还可以从因果性想一遍，两次写都是常数 1，无须靠对方读出 1 才能产生，读零也都有独立的初始化来源。对照 [VarHandle 类说明中的访问顺序](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/VarHandle.html) 和 [JLS 同步序](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.4)。

**检验夹具本身。** 把一次 meet 记成一条竖线。左边三个人各自做什么都要等右边的人齐了才能开始下一段。这里采用标准 [CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html)，构造时写成 `new CyclicBarrier(3, () -> {})`，显式画出每次抵达前的动作到屏障动作、再到成功返回后动作的文档路径。若把一次会合插在 out 写和 in 读之间，并让主线程也增加一次会合，两个写都将先行于两个读，三行应全落到 11。若只让工人多等一次，三个参与者对轮号的理解就分裂了。最后会超时，前面还可能先读到哨兵。

再试一种貌似无害的修改。把主线程清零移到第二次 meet 之前。现在清零与本轮访问竞争，即使两个工人全用 volatile 访问，夹具还在普通写同一位置。原来的“两次读初值”可能其实是“读到下一次重置”。凡是测试声称观测到规范禁止的结果，先逐条列出所有写者，连回收、初始化和测试驱动本身也算上。

这个程序擅长审计边界，未必擅长撞见稀有结果。屏障放行后两条线程可能相隔很久才拿到处理器。相邻静态字段的位置、解释执行与编译后执行的比例也会变化。报告时记下 JDK 构建号、体系结构、模式和四格原数，不用零次命中推算不可能性。若要扩大硬件与编译配置覆盖面，可对照 [OpenJDK jcstress 样例](https://github.com/openjdk/jcstress/tree/master/jcstress-samples)，把 act 的两侧分别写成 actor，每份状态只做一次实验，结果分类沿用本表。

Windows x64、HotSpot 25+37 的一次记录如下。第二列与第三列相差一千多次也不违反任一约束。对照组在三处 return 之前各插入一次 meet，主线程计数前增加一次 meet。读者可以用最后一行验收改动。

| 运行 | 00 | 01 | 10 | 11 |
|---|---:|---:|---:|---:|
| 普通 | 0 | 25276 | 24715 | 9 |
| 单向交接 | 0 | 25148 | 24843 | 9 |
| volatile | 0 | 26315 | 23679 | 6 |
| 加屏障后三种模式各自的读数 | 0 | 0 | 0 | 50000 |

对照组做了十几万次额外会合，运行慢一些很正常。真正值得看的是原来占绝大多数的两格都消失了。这比两组都从未出现过的 00 更能检验这次改动有没有摆对位置。

同一台机器再次启动进程，未改程序，得到以下记录。第 1 模式里的 1 正是一次双零。若把首轮“零次命中”当成该模式的保证，第二次运行就能推翻它。

| 复跑 | 00 | 01 | 10 | 11 |
|---|---:|---:|---:|---:|
| 普通 | 0 | 25357 | 24632 | 11 |
| 单向交接 | 1 | 25427 | 24565 | 7 |
| volatile | 0 | 24468 | 25529 | 3 |

再算中间一行，1+25427+24565+7=50000。这份汇总只能证明该轮观察到一次，没记录当时的编译层次，也没有硬件事件轨迹，不能用它决定究竟是哪条机器指令造成了这次观察。若要在不增加工人之间同步的条件下留下轮次，可让主线程在第二次会合之后将下标记到它自己的数组，全部结束再输出。

## 5. volatile 深入

### 5.1 发布一份规则，还是发布两个数字

运营希望不停机修改评测超时和重试次数。原规则为 100 毫秒、重试 2 次，新规则为 300 毫秒、不重试，忽略开销时两者最长都用 300 毫秒。两个 volatile 字段能否维持这个上限？

| 动作 | timeout | retries | 读者带走的值 |
|---|---|---|---|
| 起点 | 100 | 2 | |
| 写者先调长时间 | 300 | 2 | |
| 读者取走两个字段 | 300 | 2 | 300、2 |
| 写者关闭重试 | 300 | 0 | |

读者最坏会尝试三次，每次 300 毫秒。每次访问都遵守 volatile，900 毫秒的组合却从未经过审批。调换写入顺序能消除这一个窗口，却可能被跨版本的两次读取重新拼接。把业务上不可分离的内容放进一份对象，发布时只替换一根引用。

```java
import java.util.concurrent.CountDownLatch;

class Policy {
    record Rule(int millis, int retries) {
        int budget() { return millis * (1 + retries); }
    }
    static volatile Rule current = new Rule(100, 2);
    public static void main(String[] args) throws Exception {
        var firstRead = new CountDownLatch(1);
        var changed = new CountDownLatch(1);
        Thread update = new Thread(() -> {
            try {
                firstRead.await();
                current = new Rule(300, 0);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } finally {
                changed.countDown();
            }
        });
        update.start();
        Rule snapshot = current;
        int attempts = snapshot.retries() + 1;
        firstRead.countDown();
        changed.await();
        System.out.println(current.millis() * attempts);
        System.out.println(snapshot.budget());
        System.out.println(current.budget());
        update.join();
    }
}
```

依次输出 900、300、300。第一行故意混用两代，第二行贯彻请求开始时的规则，第三行观察当前版本。门闩本身已提供同步，这项实验验证快照边界，无法单独证明 volatile 的必要性。去掉门闩做常驻配置时，volatile 负责让更新与后续读取有同步关系，局部变量负责一次请求只读一次引用。

record 自动生成的字段是 final，里面若装数组，调用者仍能通过访问器改元素。集合先做 `List.copyOf`，若元素也可变还得复制元素或限定所有权。小心“先发布引用，再向对象补字段”，volatile 写只携带其前面的动作。

<!--lab:jc-increment-->

### 5.2 acquire 与 release 究竟约束哪一侧

把发布想成把之前完成的写交给下一位。写者先填普通字段，再 release 发布；读者先 acquire 接收，再用字段。Java volatile 还具有同步序要求。仅用“禁止重排”四个字容易误以为整段代码被封住了。

```text
发布者     payload = data       可被带出的写
           ready = true         volatile 写
接收者     if (ready)           volatile 读
               use(payload)     受保护的后续读
```

先读 payload 到局部变量，再检查 ready，最后使用那个局部变量，读得太早；先把 ready 置真再计算 payload，发得太早。两种错误在单核交错下就能暴露，无须猜测硬件。

阅读编译器资料时，LoadLoad、LoadStore、StoreStore、StoreLoad 分别描述前后两个访问类别之间的顺序限制。保守讲解常画成 volatile 写前 StoreStore、写后 StoreLoad，读后 LoadLoad 与 LoadStore。拿这张图理解约束方向即可。具体指令取决于架构、编译层级和相邻操作，屏障会合并或由原有指令承担。不能由一行 Java 数出固定几条汇编，更不能推导出一次磁盘刷写。

若用 VarHandle，plain、opaque、acquire/release、volatile 具有不同契约。把 setVolatile/getVolatile 直接换成 setRelease/getAcquire 之前，要检查算法只依赖单向交接，还是还依赖上一章双零题中的全序。没有证明和测量时，优先选择容易审查的版本。参见 [VarHandle 访问模式](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/VarHandle.html)。

#### 重用一格内存，需要第二次交接

一次发布已经会了。现在规定只准预先创建一个工作区，里面放一道题的序号和校验字。生产者每写完一道就把 ready 置真，消费者读到真后取走两个数。为了复用，生产者下一轮先把 ready 置假，改两个数，再置真。这套方案即使每次都能准确看到最新标志也会失败。

| 时刻 | 生产者 | 消费者 |
|---|---|---|
| 1 | 写入 7 和 -8，发布真 | |
| 2 | | 收到真，读取序号 7 |
| 3 | 置假，写入 8 和 -9，发布真 | |
| 4 | | 读取校验字 -9，再查仍为真 |

两次读标志都真，`~7` 却不等于 -9。若消费者只取快照且允许丢题，换成不可变对象即可。这里要求题号从 1 到 N 不缺不重，生产者需要等对面确认。把标志改名叫 full，给两次翻转各指定唯一的写者。

```text
空  →  生产者拥有写权限  →  发布满
↑                             ↓
发布空  ←  消费者完成复制  ←  收到满
```

```java
class Handoff {
    int id, check;
    volatile boolean full;
    static final int N = 100000;

    void send() {
        for (int i = 1; i <= N; i++) {
            while (full) Thread.onSpinWait();
            id = i;
            check = ~i;
            full = true;
        }
    }
    public static void main(String[] args) throws Exception {
        var box = new Handoff();
        Thread producer = new Thread(box::send);
        producer.setDaemon(true);
        producer.start();
        long sum = 0;
        for (int i = 1; i <= N; i++) {
            while (!box.full) Thread.onSpinWait();
            int n = box.id, c = box.check;
            box.full = false;
            if (n != i || c != ~n) throw new AssertionError(i);
            sum += n;
        }
        producer.join();
        System.out.println(sum);
    }
}
```

预期 5000050000，验算 `100000 × 100001 ÷ 2`，用 int 累加会溢出。校验和与逐项断言各查不同的错误。把第 7、8 题互换总和不变，单题的校验也对，只有 n 与期望序号的比较能抓住。消费者在发布空之后做检查仍然安全，因为检查的两个操作数已在它的局部变量中。若工作区里存的是 byte[]，取出引用再发布空，后面才解析数组内容，生产者就可能正在覆盖同一片空间。要么把复制深入到数据，要么推迟确认。

把第 k 轮夹在两支箭头之间。上一轮消费者复制 → 写空 → 本轮生产者读空 → 覆写。本轮生产者写数据 → 写满 → 消费者读满 → 复制。第一支保护读完之前没人覆盖，第二支保护写完之前没人拿走。为何生产者不能连续两次读到最初的空？它自己的上一轮写满在程序序里位于两次读之间，volatile 同步序不能把第二次读移到这次写满前面。没有对方写空，它只能继续等。这个证明也指出了适用人数，第二名生产者完全可能和第一名同时读到空，两人之间缺少抢占动作。

试把 `full=false` 提到读取 check 前，纸上重放第 7 题。消费者读 7 后先还空，生产者被允许写 8，接着消费者读到 -9。若想稳定重现，在提前还空之后让消费者等一只门闩，生产者写完第 8 题再打开它，仅在第 7、8 两个特定位置加钩子。不能让每一轮生产者都等消费完成才发布满，否则夹具会自己锁死。实验出现断言后后台生产者随进程结束，正式代码还要有停止协议。这个忙等程序依赖双方得到调度，若改错后不再输出，应终止独立实验进程。等待时间不可控时用第 9 章的 Mailbox。`Thread.onSpinWait` 只给运行时提示，去掉它不会删掉证明中的边，详见 [Thread.onSpinWait](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#onSpinWait())。

### 5.3 从延迟初始化推导双重检查

创建规则编译器很贵。第一次请求才需要，以后读路径尽量短。若在外面判空后直接进锁创建，甲乙都可能在锁外读到 null，排队各创建一次。于是在锁里再查。若只在锁里同步写，快路径读没有获取同一把锁，普通字段的初始化仍缺一条发布边。

```java
final class CompilerCache {
    private static volatile CompilerCache instance;
    private int tableSize;
    private CompilerCache() { tableSize = 256; }

    static CompilerCache get() {
        CompilerCache local = instance;
        if (local == null) {
            synchronized (CompilerCache.class) {
                local = instance;
                if (local == null) {
                    local = new CompilerCache();
                    instance = local;
                }
            }
        }
        return local;
    }
}
```

第一次检查省掉已初始化后的加锁，第二次检查拒绝重复构造，锁负责单写者，volatile 把已完成构造交给走快路径的读者。local 让快路径只读一次共享引用。不要把“分配、初始化、赋引用”当成语言要求下必然发生某种特定指令交换，关键在普通发布缺少保证。

若只需要随类加载器存在的一个实例，可将 `static final CompilerCache VALUE = new CompilerCache();` 放入静态嵌套 Holder，在 get 中返回 Holder.VALUE。类初始化协议承担同步。初始化抛错时类会进入错误状态，后续访问不会按业务退避策略重新构造。需要失败可重试时要另建状态机。

#### 规则每次都完整，为什么版本还能倒退

只允许一个人修改配置时，读者拿一份不可变快照就可以工作。现在有两个刷新来源，定时线程每分钟加载一次，管理端在紧急修订时立即推送。定时线程先向配置库发出查询，得到第 8 版，但构建索引需两秒。管理端后来得到第 9 版，小补丁只需十毫秒。定时线程最后才做 volatile 写。读者从未拿到破损对象，却先看到 9 再看到 8。

先列三个不同要求。读者不能同时用两代字段，靠一次读引用。构造好的数组和索引必须可见，靠构造完成后的安全发布。已经生效的版本不能被较早版本覆盖，需要写者在发布前共同决定本次更新是否还适用。增加第三项时，读路径不一定得变慢。

```java
import java.util.concurrent.*;

class Revision {
    record Rules(long version, int timeout) {}
    private volatile Rules current = new Rules(7, 100);
    Rules read() { return current; }

    synchronized boolean publish(Rules ready) {
        if (ready.version() <= current.version()) return false;
        current = ready;
        return true;
    }

    static void test(boolean guarded) throws Exception {
        var cache = new Revision();
        var checked = new CountDownLatch(1);
        var resume = new CountDownLatch(1);
        var slow = new FutureTask<>(() -> {
            var next = new Rules(8, 200);
            boolean newer = next.version() > cache.read().version();
            checked.countDown();
            resume.await();
            if (guarded) return cache.publish(next);
            if (newer) cache.current = next;
            return newer;
        });
        new Thread(slow).start();
        checked.await();
        try {
            cache.publish(new Rules(9, 50));
            System.out.println("during=" + cache.read().version());
        } finally { resume.countDown(); }
        System.out.println("installed=" + slow.get() + " end=" + cache.read().version());
    }
    public static void main(String[] args) throws Exception {
        test(false);
        test(true);
    }
}
```

按顺序输出 `during=9`、`installed=true end=8`、`during=9`、`installed=false end=9`。第一轮的变量 newer 曾经为真。管理端 publish 即使持有监视器，也拦不住另一个不用它的写者。第二轮定时线程入锁后重新对比，先前的布尔值不参与裁决。把构建索引的慢操作挪到锁外不会让这项对比过期，因为对比从未离开受保护的最后一步。这里假设构建只依赖输入版本本身。若第 9 版是“把第 8 版的第三项改掉”这种增量，就还需验证基线已到 8，不能从 7 直接套差量。

为什么 current 仍保留 volatile？写者之间靠进入同一对象的 synchronized 方法排队，read 没有获取这个对象。给写者的锁去掉会失去比较和安装的整体性，给引用的 volatile 去掉则失去快路径使用的发布边。这两处各有自己的读者。只有把所有 read 也改成获取相同监视器，才可以重新论证普通字段方案。用门闩跑本实验时别试图靠删 volatile 检验可见性，门闩和结果交接已经提供了附加关系。

**让发布日志也经得起复核。** 现在定时线程锁内成功安装 8，刚退出就被切走。管理端安装 9 并打印，定时线程回来再打印 8。日志顺序为 9、8，实际有效版本没有倒退。要区分它与第一轮故障，可以在同一保护区内保存 `(previousVersion, installedVersion)`，出锁再打印。若看到两条 8→9、7→8，按前驱可以还原无回退的历史。若看到 9→8 才有回退证据。拒绝路径记录 observedVersion 和 candidateVersion，说明过期的是哪份输入。把打印放进锁也能收窄窗口，却让慢日志参与每次发布的持锁时间。

这一套规则还隐含了版本号由谁发。若两个来源各自从 1 递增，9 和 8 并不保证谁新。若同版本可以对应两个不同的超时值，简单忽略等号会掩盖数据不一致。应由权威来源给出可比较的版本，同版同内容作为重复传输处理，同版不同内容进入冲突处理。若管理端有意回滚，可把旧内容重新签发成第 10 版。这样读者仍能以单调序号判断本地是否落后，同时允许内容恢复到历史值。

#### 失败的首次初始化会留下什么

把上面的可刷新规则与只构造一次的编译器并排看。对于后者，Holder 很简洁，但运维希望第一次读取词典失败后，第二次请求自动重试。先用下面的程序验证静态初始化的失败状态，运行两次时要分清一次 main 内的两次调用和两个独立 JVM。

```java
class InitOnce {
    static int calls;
    static int build() {
        if (++calls == 1) throw new IllegalStateException("not ready");
        return 42;
    }
    static class Holder {
        static final int TABLE = build();
    }
    public static void main(String[] args) {
        for (int i = 0; i < 2; i++) {
            try { System.out.println(Holder.TABLE); }
            catch (LinkageError e) {
                System.out.println(e.getClass().getSimpleName() + "/" + calls);
            }
        }
        System.out.println(build());
    }
}
```

预期 `ExceptionInInitializerError/1`、`NoClassDefFoundError/1`、42。第二行经常让人跑去查 classpath。实际上第一行已经证明找到了 Holder 并进入初始化。build 抛的是 RuntimeException，初始化协议将它包装并把这个类置为错误状态。第二次主动使用同一个类时不会再运行初始化器。直接调用外层类的 build 却能成功，因为失败的是 Holder 的初始化。换独立 JVM 重跑又会从 1 开始。按 [JLS 12.4.2 第 5、11、12 步](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.4.2) 对照，不要把所有初始化异常都当作可安全吞掉的启动噪声。这里 catch LinkageError 只用于打印两个不同阶段的错误。

若改用前面的双重检查，构造器抛出异常后，赋给 instance 的语句还没执行，下一位进入者仍看见 null，因而可以重新尝试。代价是下游持续不可用时，排队的人可能依次发起相同的失败请求。还要决定失败后多久再试、是否缓存失败、谁负责下一次尝试。可把状态拆成尚未加载、正在加载、可用、失败且未到重试时刻。进入失败态时记录单调时钟下的失败起点；只允许越过退避时长的第一位请求建立新一代加载凭证。其他请求共享这一代结果。第 10 章的 Flights 就能承接这个设计。

### 5.4 停机练习

设 `volatile boolean running = true`，消费者在 `while (running) queue.take().run();`，管理线程写 false 后 join。为什么空闲服务反而停不下来？

消费者进入 take 后没有再次读取 running。可见性要等到实际执行读才发挥作用。可让管理方置位后 interrupt 消费者，捕获异常时按停机协议退出；若要排空，先停止生产、等待已在途生产者，再按消费者数量放终止消息，并确认队列次序保证它们排在旧任务之后。优先队列中终止消息可能越过正常任务。多个写者若同时做“还没停就执行清理”，检查与写入还得合并成 compareAndSet 或锁内转换。

## 6. synchronized 原理与锁升级

### 6.1 先标出锁住的对象

最后一个评测槽由两个入口共同争用。把判断和扣减放进同一个 synchronized 方法后，为什么偶尔仍然超卖？先画引用。若剩余名额是 static，而每个请求都新建一个控制器，双方获取的是不同的 this。

| 写法 | 进入哪把监视器 | 与谁互斥 |
|---|---|---|
| 实例同步方法 | 当前接收者 | 同一对象的其他同步方法及锁住它的代码块 |
| 静态同步方法 | 声明类对应的 Class 对象 | 锁住该 Class 对象的代码 |
| `synchronized (guard)` | 表达式当次求值的对象 | 选择同一身份的参与者 |

普通方法仍能读写对象，JVM 不会自动封锁字段。两个 equals 相等的键也未必是同一对象。避免锁字符串常量、缓存的包装数和会重赋值的字段。私有 final guard 可以防止外部代码无意参与排队。若数据按租户分片，锁也要随同一租户的状态一起管理，不能在还有等待者时悄悄换一把。

### 6.2 从一个会丢通知的实现修起

入口申请槽位，没位置就等，评测完成时归还。错误版本先在同步块里检查，退出同步块，稍后再进另一个同步块 wait。两次获取之间可能已经归还并 notify。通知不会为未来的等待者存一张票，等候者就睡在一个明明有空位的系统里。

```java
class Slots {
    private final int capacity;
    private int free;

    Slots(int capacity) {
        if (capacity <= 0) throw new IllegalArgumentException();
        this.capacity = free = capacity;
    }
    synchronized void acquire() throws InterruptedException {
        while (free == 0) wait();
        --free;
    }
    synchronized void release() {
        if (free == capacity) throw new IllegalStateException();
        ++free;
        notifyAll();
    }
    synchronized int available() { return free; }

    public static void main(String[] args) throws Exception {
        var slots = new Slots(1);
        slots.acquire();
        Thread child = new Thread(() -> {
            try {
                slots.acquire();
                try {
                    System.out.println(slots.available());
                } finally {
                    slots.release();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
        child.start();
        slots.release();
        child.join();
        System.out.println(slots.available());
    }
}
```

输出 0、1。若主线程先归还，子线程第一次检查就通过。若子线程先到，它在持有 this 时检查条件，wait 把它纳入等待集并释放这把监视器，归还者才能进入。两种路径都没有检查与登记之间的空档。这里约定每次成功获取只归还一次。上限检查只能发现部分错误，持有两个槽时甲归还两次仍可能通过。需要查滥用时返回带一次性关闭标记的租约，并记录持有人。

```mermaid
sequenceDiagram
 participant A as 申请者
 participant M as 监视器
 participant B as 归还者
 A->>M: 持锁检查为零
 A->>M: wait 入集并解锁
 B->>M: 获取并增加名额
 B->>M: notifyAll
 B->>M: 退出同步块
 A->>M: 重获并复查
```

notifyAll 时 B 仍持锁。如果它在通知后又进行网络调用，A 仍须等。wait 释放的是调用对象那把锁，持有的其他锁原封不动。若进入同一监视器三次，wait 暂时释放全部三层，返回前恢复相同深度。未持有相应监视器调用 wait 或 notify 会抛 IllegalMonitorStateException。

### 6.3 把 while 改成 if 会发生什么

两个申请者已等候，归还者只归还一个。通知后甲先重获，把 free 从 1 改为 0。乙随后重获，如果从 if 后继续，直接扣成 -1。即使只唤醒一个，也可能有新到的丙先夺走名额，还要考虑虚假唤醒。正确的判断依据始终是锁内谓词 `free > 0`。若增加关闭开关，谓词应变成“可用或已关闭”，关闭时也要唤醒等待者，否则可能永远等不到下次归还。

只有一种条件且能证明任意被选者都适合推进时，notify 才容易论证。把有界队列的生产者和消费者都塞进同一个等待集，notify 可能叫到同类。notifyAll 配合循环简单可靠，代价是一次归还可能唤起大量无效竞争。第 9 章将两类人分开等待。

<!--lab:jc-monitor-->

#### 用一次受控中断观察 wait 为何迟迟没有抛出来

值班人员记录到第 5 秒发出中断，第 12 秒才进入 catch。可能是等待者反应慢，也可能是它早就退出等待集，只是还没拿回监视器。下面反过来设计一项实验，让管理者持有监视器直到采样完毕。等待者在外层和内层分别进入同一个对象，catch 在最内层。用 Thread.holdsLock 检查当前线程能否声称持有监视器。

```java
import java.util.concurrent.*;

class ReturnTrip {
    static final Object gate = new Object();
    static final CountDownLatch entered = new CountDownLatch(1);
    static boolean stop;
    static String waitInside() {
        synchronized (gate) {
            synchronized (gate) {
                entered.countDown();
                try {
                    while (!stop) gate.wait();
                    return "normal";
                } catch (InterruptedException e) {
                    return "caught locked=" + Thread.holdsLock(gate)
                        + " flag=" + Thread.currentThread().isInterrupted();
                }
            }
        }
    }
    public static void main(String[] args) throws Exception {
        var task = new FutureTask<>(ReturnTrip::waitInside);
        Thread t = new Thread(task);
        t.setDaemon(true);
        t.start();
        entered.await();
        synchronized (gate) {
            t.interrupt();
            long start = System.nanoTime();
            while (t.getState() != Thread.State.BLOCKED
                    && System.nanoTime() - start < 2_000_000_000L)
                Thread.yield();
            System.out.println(t.getState() + " done=" + task.isDone());
        }
        System.out.println(task.get(5, TimeUnit.SECONDS));
    }
}
```

在常见的 HotSpot 运行中先看到 `BLOCKED done=false`，再看到 `caught locked=true flag=false`。把状态当采样，真正需要坚持的是持锁时等待者不能从 wait 的重获步骤穿过去。若等待者在管理者拿锁之前因虚假唤醒参与重入，它仍要在循环里重查 stop，管理者持锁期间无法越过这道门。极少数时序下，中断发生在虚假返回的重获过程中，下一次 wait 才会在入口发现中断。不要仅凭一次 BLOCKED 声称一定已从哪个内部函数返回。

先删去内层 synchronized，只留外层，输出仍应相同。holdsLock 只能回答有无，不能直接报告深度。双层版本能正常离开两层而没有监视器所有权异常，正是值得额外检查的结果。再把管理者的 interrupt 换成锁内 `stop=true; gate.notifyAll();`，第二行应变为 normal。若管理者在同一临界区直接 task.get 等它报告成功，会重新制造“等别人拿我还没放的锁”的环。对照 [JLS 17.2.1 的释放与重入步骤](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.2.1) 以及 [17.2.4 的通知与中断竞争](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.2.4)。

#### 把等待集画成两列，解释一次没有丢失却没有用处的通知

单槽队列若只用一个监视器，会有两类谓词。生产者等“空”，消费者等“满”。现在只有两个生产者 P、Q 和两个消费者 C、D，每个人只执行一次。先让 C 和 D 在空槽上等待。P 放入第一份货，notify 选中 C。C 还没拿到监视器，Q 抢先进入，看见槽满，也去等待。此刻等待集里有 D 和 Q，C 已经从等待集移出，正在争监视器。

| 轮次 | 持锁者执行的动作 | 槽 | 仍在等待集中的人 | 已通知、待重入 |
|---|---|---|---|---|
| 1 | C、D 依次检查并等待 | 空 | C、D | 无 |
| 2 | P 放货，通知 C | 满 | D | C |
| 3 | Q 检查到满并等待 | 满 | D、Q | C |
| 4 | C 取货，通知 D | 空 | Q | D |
| 5 | D 再检查，仍空，再次等待 | 空 | Q、D | 无 |

表中第 4 步合法，因为 [JLS 17.2.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.2.2) 没有要求 notify 挑中将来能满足业务条件的人。第 5 步 D 完全遵守 while 复查规则，队列也没有负库存。P 和 C 已经完成，不再有别的活动线程。Q 有资格放货却还在睡，D 在等它放货。在没有额外唤醒或中断的执行中，系统就此停住。这个反例不需要虚假唤醒，也没有一次通知发生在等待者登记之前。

将第 4 步改为 notifyAll。无论 Q 和 D 谁先重入，D 都不能从空槽取货，Q 都有机会在得到调度后填入第二份。若 D 先回去睡，Q 放货后的广播还会叫到 D。若 Q 先放货，D 重入后检查到满，直接取走。两条路径分别对应“通知到达时还在等待集”和“通知到达时已经在争锁”。只看通知次数无法区分，最终要查谓词和能够改变它的人。

也可以保留每次只叫一人的成本，把人放到两个条件队列中。C 取货只在等空位的队列找人，D 不在候选中，Q 才是正确的接收者。若新需求允许关机，关闭使两类人的等待都失去原来的意义，必须同时处理两列。第 9 章 Mailbox 的两次 signalAll 正好对应这里的两列。以后遇到等待者不动，先把“谁有能力改变条件”和“谁能收到这次通知”分别列出来，两张表没有交集时，增加等待时间解决不了问题。

### 6.4 从字节码走到 HotSpot

把上面的 Slots 编译后执行 `javap -c -v Slots`，在 acquire 的 flags 里找 ACC_SYNCHRONIZED。再把 available 改成普通方法，方法体写 `synchronized (this) { return free; }`。后者通常看到 monitorenter、正常路径的 monitorexit 和异常处理路径的退出逻辑。同步方法由调用与返回机制管理进入退出。两种方式在异常逃离时都会释放相应层次的锁，却都不会替业务撤销已完成的扣减。

重入解决的是同一线程在持锁调用链中再次进入的问题。计数从 1 增至 2，内层退出只减回 1，外层完全退出后别人才有机会。两个不同对象交叉调用仍可能死锁。锁既提供互斥，也通过释放与后续获取形成可见性；只把写方法同步而给读路径留后门，会丢掉第二项性质。

早期 HotSpot 为优化连续由同一线程获取的场景，曾让对象头的 Mark Word 记录偏向信息。换线程可能触发撤销或重偏向。经典栈锁路径在栈帧保存锁记录，尝试用 CAS 建立关联，竞争加剧时可能膨胀到 ObjectMonitor。运行时还能自旋、消除不逃逸对象上的锁、合并相邻临界区，也可在满足条件后回收空闲监视器。用一次竞争推断永久重量级，或拿某一版对象头位图解释所有 JVM，都越过了证据。

下方演示对应以 JDK 8 为代表的早期 HotSpot 偏向锁与栈锁模型，[JEP 374](https://openjdk.org/jeps/374) 从 JDK 15 起默认禁用偏向锁，现代运行时不必依次经过图中的各级。

<!--demo:锁升级可视化.html-->

### 6.5 设计题，缩短临界区能否改变正确性

有人把“锁内生成报表并上传”改成“锁内拿到列表引用，锁外遍历上传”。原来其他请求要等整次上传，现在它们会同时改列表。只缩短耗时却破坏了快照。可在锁内复制不可变报表行和版本，出锁后上传至版本化地址，回锁检查当前版本才更新最新地址。若业务允许历史报表，保留旧地址也合法。若外部系统只有一个覆盖地址，锁外的慢上传可能覆盖新上传，必须把版本检查推到存储端或按键串行写出。

#### 一次“清理闲锁”的优化怎样让同一个租户同时进来两人

假设只给正在活跃的租户留锁。入口执行 `Object g = guards.computeIfAbsent(k, x -> new Object())`，接着 synchronized(g)，离开后 `guards.remove(k,g)`。表用 ConcurrentHashMap，删除也检查了值，为什么仍会重叠？因为离开临界区的时刻与最后一位使用者放弃引用的时刻不相同。

| 步骤 | 甲 | 乙 | 丙 | 表内 |
|---|---|---|---|---|
| 1 | 获取 g1 并进入 | | | g1 |
| 2 | | 取到 g1，尚未进入 | | g1 |
| 3 | 退出并按值移除 | | | 空 |
| 4 | | 进入 g1 | | 空 |
| 5 | | 仍在处理 | 新建 g2 并进入 | g2 |

第 3 步检查 `Thread.holdsLock(g1)` 无济于事，那只能回答甲自己是否持有。换 ReentrantLock 再查一次有没有排队者也不够，乙可能刚从表里取到引用就被抢占，尚未调用任何锁方法。现在把甲的前两步预先在主线程做完，乙的局部变量也先在主线程取好后传给它，固定这个窗口。

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

class TwoGuards {
    public static void main(String[] args) throws Exception {
        var locks = new ConcurrentHashMap<String, Object>();
        Object first = locks.computeIfAbsent("t", k -> new Object());
        Object saved;
        synchronized (first) { saved = locks.get("t"); }
        locks.remove("t", first);
        Object second = locks.computeIfAbsent("t", k -> new Object());
        var inside = new AtomicInteger();
        var entered = new CountDownLatch(1);
        var out = new CountDownLatch(1);
        Thread b = new Thread(() -> {
            synchronized (saved) {
                inside.incrementAndGet();
                try {
                    entered.countDown();
                    out.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally { inside.decrementAndGet(); }
            }
        });
        b.start();
        try {
            entered.await();
            System.out.println("same=" + (saved == second));
            if (saved != second) {
                synchronized (second) {
                    System.out.println("inside=" + inside.incrementAndGet());
                    inside.decrementAndGet();
                }
            }
        } finally { out.countDown(); }
        b.join();
    }
}
```

预期 same=false，inside=2。若去掉删除，出现 same=true，代码特意跳过第二次进入。为什么不直接在修复版也进入？乙还等着主线程在 finally 放行，主线程又等乙退出同一监视器。测试设计必须允许正确实现串行执行。更完整的测试可让第三条线程负责放行，两个工作线程分别尝试进入并更新峰值，保证两把相同的锁时峰值只能为 1。

**第一种修复，以空间换简单。** 创建 64 个终身不替换的私有对象，用稳定键的 `hashCode() & 63` 选择。即便散列为负，掩码结果也在 0 到 63 内。同键一定选同一把，不同键可能互相等待。若有 128 个同样热的租户，不代表每把锁一定管两个租户，先看散列低位分布。分片数上线后也不能直接热切换。若原掩码 63，散列 70 的租户落在 6；把掩码改成 127 后落在 70。还有使用者拿着 6 时换表，刚才那张错误时间表就又出现了。

**第二种修复，以登记次数决定寿命。** 要求每个使用者先在按键原子操作内取出或创建 Cell，并在同一操作中把 users 加一。拿着 Cell 去等监视器，退出临界区后在外层 finally 再用同一键的原子操作减一，只有计数归零时删除。users 要包括尚未尝试进入的人。按上表重算，甲和乙登记后为 2，甲离开只降到 1，丙只能找到 g1，登记后又变成 2。若乙迟至甲删除后才开始登记，它从没取得过 g1，也只会得到新锁。所有参与者都必须经过这一登记，不能把 Cell 暴露给缓存层长期复用。

推导里最窄的一步是第一次登记。写成 `computeIfAbsent(...).users.incrementAndGet()` 仍有空档，旧一代在取到 Cell 和增加计数之间可能已经被摘掉。把 users 改成原子整数只能让加法完整。接下来还要检查嵌套取锁时是否计算每次借用、发生异常时计数是否归还，以及有无回调反向拿另一把锁。规则只涉及很短的内存更新时，可以直接改成第 10 章的按键 compute，把独立监视器整个省掉。参见 [JLS 14.19 的监视器表达式求值](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.19) 和 [ConcurrentHashMap 的原子更新契约](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html#compute(K,java.util.function.BiFunction))。

## 7. CAS 与原子类

### 7.1 为什么 decrementAndGet 仍会超卖

假设没位置就立即拒绝。有人把 Slots 的 free 换成 AtomicInteger，代码成了 `if (free.get() > 0) { free.decrementAndGet(); return true; }`。从 1 出发，甲乙都通过判断，再各做一次完全原子的减法，得到 0 和 -1。把减法换得再快也不改变这条路径。

需要的操作是“当我读到的前提仍成立时才把新值放进去”。CAS 有目标位置、预期值和更新值，比较和条件替换对其他参与者表现为一个不可分的动作。失败说明这轮计算不能提交，重新读前提。成功的那一刻可以作为整个申请对外生效的时刻，称为线性化点。

```java
import java.util.concurrent.atomic.AtomicInteger;

class Quota {
    private final AtomicInteger free = new AtomicInteger(1);

    boolean reserve() {
        for (;;) {
            int before = free.get();
            if (before <= 0) return false;
            if (free.compareAndSet(before, before - 1)) return true;
        }
    }
    public static void main(String[] args) throws Exception {
        var q = new Quota();
        var wins = new AtomicInteger();
        Runnable apply = () -> {
            if (q.reserve()) wins.incrementAndGet();
        };
        Thread a = new Thread(apply), b = new Thread(apply);
        a.start();
        b.start();
        a.join();
        b.join();
        System.out.println(wins.get() + "/" + q.free.get());
    }
}
```

输出 1/0。甲乙同时读到 1，甲成功后乙的 CAS 看到 0，乙重读才返回 false。若乙开始时已经是 0，失败的线性化点就在那次读。即使返回前有人归还，也可解释成申请在归还之前发生。线性化要求把每个操作安放在它的调用和返回之间，同时尊重互不重叠操作的先后；没有要求返回时世界停在原地。

把条件换成“至少剩 n 个”时，先拒绝 n 非正的参数，再在循环内判断 `before < n`，通过后做差。若重试只更新预期值，不重算新值，可能把别人刚归还的份额抹掉。用 `compareAndExchange` 可以拿到操作时观察到的见证值，减少某些路径的重新读取，但仍须重算。

### 7.2 一次失败值多少钱

用全局锁时，竞争者可能被挂起，持锁者若迟迟不运行，大家一起停。用上面的强 CAS 循环，某次因为值变化而失败通常意味着有别的更新取得进展。系统能前进，某一个线程却可能次次失败。这是无锁进展和每个调用都能在有限步内完成的无等待保证之间的距离。整个服务还包含 I/O、分配和队列，不能仅因有一处 CAS 就宣称整个服务无锁。

争用集中在同一条缓存行时，多个核轮流取得写权限，失败者消耗计算和一致性流量。Thread.onSpinWait 是提示，不会交出业务资源，也不建立同步边。短时间冲突可试有限重试和退避，长时间等评测槽通常该挂起、排队或快速失败。对比时同时记录每次成功的尝试数、CPU 时间与等待分布。

```java
// 错误示意，函数可能被重新调用
free.updateAndGet(old -> {
    audit("reserve");
    return Math.max(0, old - 1);
});
```

即使最终只写一次，audit 也可能执行多次，甚至 old 已为零仍审计。传入 updateAndGet 或 accumulateAndGet 的函数应能无副作用地重复计算。成功后再审计可消除重试造成的重复，却仍有进程在成功与写日志之间崩溃的窗口。账务需要把业务变化和待发事件放进可恢复的同一提交协议。

<!--lab:jc-cas-->

#### 强制两个提交者拿到同一份旧余额

现在有 5 个位置，甲要 4 个，乙要 3 个。两人同时读到 5 时，都有一份算术正确的候选余额。最终合法结果只能是剩 1 或剩 2。先人为约定甲先提交，试验中让乙把第一次失败时的见证值打印出来。这样既不用估计竞争概率，也能看见重算分支是否真的经过。

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

class Witness {
    public static void main(String[] args) throws Exception {
        var balance = new AtomicInteger(5);
        var sampled = new CountDownLatch(1);
        var won = new CountDownLatch(1);
        int ask = args.length == 0 ? 3 : 1;
        var second = new FutureTask<>(() -> {
            int before = balance.get();
            sampled.countDown();
            won.await();
            int attempts = 0;
            while (before >= ask) {
                int next = before - ask;
                int actual = balance.compareAndExchange(before, next);
                attempts++;
                System.out.println(before + " -> " + next + " saw " + actual);
                if (actual == before) return "yes/" + attempts;
                before = actual;
            }
            return "no/" + attempts;
        });
        new Thread(second).start();
        sampled.await();
        try {
            if (!balance.compareAndSet(5, 1)) throw new AssertionError();
        } finally { won.countDown(); }
        System.out.println(second.get() + " left=" + balance.get());
    }
}
```

默认输出 `5 -> 2 saw 1` 和 `no/1 left=1`。这里实际观察值 1 让本轮比较失败，也为下一轮提供了判断依据。乙发现不足就退出，没有第二次 CAS。加参数后乙只要 1 个，依次得到 `5 -> 4 saw 1`、`1 -> 0 saw 1`、`yes/2 left=0`。两轮都看见 1，第一次是失败，第二次是成功。判断依据是返回值与**本轮预期值**相等，不能拿它去比较新值。按 [AtomicInteger.compareAndExchange](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html#compareAndExchange(int,int))，成功时返回的也是交换前观察到的值。

做一次故障注入，把 next 的定义移到 while 前，其他不动。加参数的第二轮变成 `1 -> 4 saw 1`，比较照样成功。乙声称拿了 1，甲已经拿了 4，柜台还剩 4。按 `5 = 甲取走 + 乙取走 + 剩余` 验算立刻发现多出 4。这里没有一次原子操作返回错误，错误在于新值依赖的旧状态已被换掉。凡是重试时复用的派生字段，都要问它是来自固定输入还是来自共享快照。

最后把账目换成成本。某次采样中，业务发起 100 次申请，20 次初读就不足，60 次首试成功，15 次失败一次后成功，5 次失败一次后发现不足。实际提交尝试共 `60 + 15×2 + 5 = 95`，其中成功 75，比较失败 20。每个成功平均摊 95/75≈1.27 次尝试。若只统计最终成功路径则是 90/75=1.20。第一次指标包含那些白做了比较的败者，第二次更接近成功调用自己的重试成本。把 25 次业务拒绝都当 CAS 失败，甚至拿它们推断缓存争用，就混淆了库存不足和竞争。

### 7.3 当一个 A 已经换了身份

免费槽位从 1 变 0 再回到 1，若只关心现在有没有槽，旧预期值仍能使用。换成回收评测缓冲区的栈，问题就变了。初始链为 A → B → C，弹栈者先记住头 A 和后继 B，打算把头改成 B。

| 步骤 | 慢线程 | 快线程 | 栈顶开始的链 |
|---|---|---|---|
| 1 | 记住 A 和 B | | A → B → C |
| 2 | 停顿 | 弹 A | B → C |
| 3 | | 弹 B，交给用户 | C |
| 4 | | 把同一 A 压回 | A → C |
| 5 | CAS(A,B) 成功 | | B 被错误放回 |

引用 A 的身份确实没变，A.next 却变了。垃圾回收可以让慢线程持有的 Java 对象继续存活，挡不住程序主动复用同一节点。AtomicReference 按引用身份比较，不调用 equals。若每次都创建新的不可变节点且不重新挂回旧节点，身份本身也可承担代号作用。

```java
import java.util.concurrent.atomic.*;

class Generation {
    public static void main(String[] args) {
        Object a = new Object(), b = new Object();
        var plain = new AtomicReference<>(a);
        var stamped = new AtomicStampedReference<>(a, 10);
        int[] stamp = new int[1];
        Object seen = stamped.get(stamp);
        plain.set(b);
        stamped.compareAndSet(a, b, 10, 11);
        plain.set(a);
        stamped.compareAndSet(b, a, 11, 12);
        System.out.println(plain.compareAndSet(seen, b));
        System.out.println(stamped.compareAndSet(seen, b, stamp[0], 13));
    }
}
```

用一个线程按坏交错逐步重放，输出 true、false。`get(stamp)` 一次取得配对的引用与版本；分两次调用 getReference 和 getStamp 可能跨过一次更新。所有写路径必须推进代号，int 也会回绕。AtomicMarkableReference 只附一个布尔位，适合表达逻辑删除，翻转两次就恢复原值，无法标识任意多代。

<!--lab:jc-aba-->

### 7.4 热计数器和业务余额分开

| 需要回答的问题 | 可选表示 | 不能顺带得到的性质 |
|---|---|---|
| 谁拿到下一张票 | AtomicLong.getAndIncrement | 溢出保护、跨进程唯一 |
| 某个索引增加一次 | AtomicIntegerArray | 整个数组一致快照 |
| 已有对象的一个字段 | 原子字段更新器或 VarHandle | 任意普通写都遵守更新协议 |
| 状态、名额和代号一起改 | AtomicReference 加不可变对象 | 更新函数只运行一次 |
| 每秒成功多少次 | LongAdder | 并发中的精确余额 |
| 累积观测最大值 | LongAccumulator 配合 max | 非结合运算的固定顺序 |

LongAdder 的思路是把热写分散。低竞争时尝试更新 base，争用后可使用分散的 Cell，线程根据探针选择位置，碰撞时调整或扩展。sum 把 base 与各槽相加，不会暂停所有写者。读取槽一后写者更新槽一，读取槽二前另一个写者更新槽二，结果可能混合两个时刻。尤其有增有减时，和甚至不一定对应某个瞬间。等全部写者 join 再 sum 则可以核对总数。sumThenReset 也不适合与持续写入一起划精确结算窗口。

**练习。** 给每个租户一个当天剩余额度，还要同时限制全站额度，两个 Quota 先后 reserve 可行吗？

若允许短暂占用，先占全站、再占租户，失败补回，并在异常和取消路径维护一次性归还，可以实现保守准入。但别的请求会因半完成的预留被拒，外部读取还会看见中间态。若要求外界只观察同时成功或同时失败，选择固定顺序拿两把锁并让读取也遵守协议，或用不可变总状态做一次 CAS。后者每次复制整张大租户表的成本往往使它只适合小范围状态。

#### 把两个余额放进一次比较，写出读者也能遵守的合同

承接练习，先限制为一个租户与全站的两条余额。规则为租户不够时不许动全站，反过来也一样。另有一次只扣全站的维护占用。读者想审计从初始时刻到现在，租户用了几份，维护用了几份。如果把全站和租户的扣减分别放在两个 AtomicInteger 上，读者能否靠多读几次修好？

假设初始全站 10、租户 6。租户成功申请 3 后应为 7、3。读者可能在两次扣减之间得到 7、6，倒推租户用了 0，维护用了 3。这一状态在“维护可以占用”的世界里恰好很像真的。即使增加“全站不少于租户”的校验也能通过。两次连续采样相同仍然没用，写者可能停在这两个动作之间很久。需要的是让中间态根本不在对外发布的历史里。

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;

class Joint {
    record Stock(int site, int tenant, int maintenance, long rev) {
        void check() {
            if (site < 0 || tenant < 0 || maintenance < 0
                    || 10 - site != 6 - tenant + maintenance)
                throw new AssertionError(this);
        }
    }
    private final AtomicReference<Stock> now =
        new AtomicReference<>(new Stock(10, 6, 0, 0));

    boolean take(int n, boolean admin) {
        if (n <= 0) throw new IllegalArgumentException();
        for (;;) {
            Stock s = now.get();
            if (s.site() < n || (!admin && s.tenant() < n)) return false;
            var next = new Stock(s.site() - n,
                admin ? s.tenant() : s.tenant() - n,
                admin ? s.maintenance() + n : s.maintenance(), s.rev() + 1);
            next.check();
            if (now.compareAndSet(s, next)) return true;
        }
    }
    public static void main(String[] args) throws Exception {
        var q = new Joint();
        var start = new CountDownLatch(1);
        try (var p = Executors.newFixedThreadPool(2)) {
            var t = p.submit(() -> { start.await(); return q.take(6, false); });
            var m = p.submit(() -> { start.await(); return q.take(5, true); });
            start.countDown();
            boolean a = t.get(), b = m.get();
            Stock end = q.now.get();
            end.check();
            System.out.println(a + "/" + b + " " + end);
            if (a == b || end.rev() != 1) throw new AssertionError();
        }
    }
}
```

| 谁先提交 | site | tenant | maintenance | rev | 对方为何失败 |
|---|---:|---:|---:|---:|---|
| 租户 | 4 | 0 | 0 | 1 | 维护需要 5 |
| 维护 | 5 | 6 | 5 | 1 | 租户需要 6 |

第二行特意出现了 site 小于 tenant。租户额度代表自己至多还能申请多少，全站余额限制这次实际能拿到多少，两者之间没有固定大小关系。把上面想当然的校验加进 check 反而会拒绝合法路径。正确等式从初始量出发，全站减少量 = 租户减少量 + 维护累计量。租户申请 n 使等式两端同时加 n，维护申请 n 也使两端同时加 n，失败不改变任何字段。于是从初始成立可以逐步推出每次成功之后都成立。实际代码里的上限 10 还保证 maintenance 不会溢出，推广到长期累计时要单独定义溢出处理。

**读者也有一行容易写错。** 需要两列时先 `Stock s = now.get()`，再取 s.site 和 s.tenant。若先读 now.get().site，等租户扣完再读 now.get().tenant，拼出的 10、0 暗示租户用了 6 而全站没动。即使每次提交都通过 check，这份报告仍错。第 5 章单次读取快照的要求在 CAS 方案中完全保留。

有人想省掉失败时新建的 Stock，把 s 改成普通可变类，先原地减余额，再 `compareAndSet(s,s)`。这个改动破坏两个条件。第一，未提交时，所有指向 s 的读者就能看到修改。第二，别的写者原地更新并不改变引用，CAS 仍可能匹配。新建不可变对象既为读者保留旧版，又为写者提供本轮读取的身份。当前示例的 rev 只用于审计，实际比较的是 [AtomicReference.compareAndSet 的引用身份](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html#compareAndSet(V,V))。

#### 用一个确定的交错区别精确结算与吞吐统计

回到 LongAdder。设两个逻辑槽初值为 5、5，采集者先读左槽 5。生产者给左槽加 3，总数变为 13；随后给右槽减 3，总数回到 10。采集者这才读右槽 2，得到 7。所有真实总数依次是 10、13、10，从来没有 7。这个例子是把分槽读取展开的算术模型，没有假设能通过公开 API 指定某个线程一定使用某个槽。查 [LongAdder.sum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html#sum())，并发更新期间没有原子快照保证。

如果每次都是加一，刚才这种读出低于起点总量的路径就不成立了，为什么仍不直接按秒清算？假设采集器把当前计数器从旧对象指向新对象，立即读取旧对象的 sum。某线程在切换前已读到旧引用，切换后才执行 increment，旧值已被报出，新值也不会包含这次增量。这与下一章之后会遇到的旧队列追加是同一条引用寿命问题。需要精确分窗时可在接纳事件时确定所属窗口，等待该窗口所有已登记写者完成后封存，再汇总。若只需要趋势，持续累计、在看板上按两个采样点做差更简单，但要明确重启归零和跨采样边界的误差。

把计数和金额分开以后，仍要给读者一个可操作的验收时刻。假设每轮由 4 个固定写者各执行 250 次，全部完成后停在屏障上，不再写当前计数器。最后抵达者在屏障动作里读取 sum，预期 1000，重置后才允许下一轮继续。若把读取和重置移到某个参与者从 await 返回之后，另一参与者可能已经写入下一轮的第一笔。此时即便最终两轮相加仍是 2000，也可能分成 1001 和 999。验收用例必须逐轮检查，不能只比总和。对照第 13 章 Rounds，把普通数组换成加法器，就能在同一分界上检验两个方案。

最后给测试者留一条区分故障来源的线索。若每轮结果偶尔互补地偏高、偏低，先查窗口重叠。若排空后累计数仍偏小，查写者是否根本没启动、是否写进了已经摘除的旧实例。若累计数反而偏大，给每次业务成功分配独立编号，比对一次成功是否触发多次重试回调。三个判断都以所有写者已经离开当前窗口为前提。

## 8. AQS 源码精读

### 8.1 从 CAS 循环中找出缺的部分

上一章 reserve 没槽就返回。产品现在允许最多等 50 毫秒。你可以不停读表直到时间耗尽，但几百个请求这样做，真正负责归还槽的线程反而抢不到 CPU。于是尝试“失败就 park，归还时 unpark 一个”。很快会遇见四个问题。

1. 等待者的 Thread 存在哪儿，谁排在前面？
2. 刚决定睡，归还已经发生，谁保证这次通知没丢？
3. 队首超时离开，后面还有没有人能动？
4. 一次释放多个名额，叫醒一个后如何继续传播？

AbstractQueuedSynchronizer 把排队、阻塞、超时、中断、恢复做成通用流程，把资源含义交给子类。先看 [AQS 的公开契约](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html)，再读 [OpenJDK 25 的实现](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java)。本章按这一版追踪。旧文章里的 Node.SIGNAL、addWaiter、acquireQueued 和这里的节点状态、统一 acquire 循环属于不同源码代际。

### 8.2 先写一个不用自己排队的开关

评测器必须等词典加载完成才能接活。门关闭时 state=0，打开后永久为 1。所有等待者都能通过，适合共享模式。

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

class StartGate {
    private static final class Sync extends AbstractQueuedSynchronizer {
        protected int tryAcquireShared(int ignored) {
            return getState() == 1 ? 1 : -1;
        }
        protected boolean tryReleaseShared(int ignored) {
            return compareAndSetState(0, 1);
        }
    }
    private final Sync sync = new Sync();
    void await() throws InterruptedException {
        sync.acquireSharedInterruptibly(1);
    }
    void open() { sync.releaseShared(1); }

    static String dictionary;
    public static void main(String[] args) throws Exception {
        var gate = new StartGate();
        Runnable reader = () -> {
            try {
                gate.await();
                System.out.println(dictionary);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        };
        Thread a = new Thread(reader), b = new Thread(reader);
        a.start();
        b.start();
        dictionary = "v7";
        gate.open();
        gate.open();
        a.join();
        b.join();
    }
}
```

两行 v7，顺序任意。dictionary 是普通字段，加载线程先写它，再成功转换同步状态；读者取得开放状态后才访问。第一次 open 需要启动传播，重复 open 没有新转换。若把 dictionary 赋值放到第一次 open 之后，第二次 open 并不能修复已通过的读者。实际项目已有 CountDownLatch(1)，自己写是为了看清职责。

AQS 提供 volatile int state 和 getState、setState、compareAndSetState。独占所有者记录来自父类 AbstractOwnableSynchronizer，设置 owner 不能替代原子获取。try 方法要短且线程安全，通常只检查和改变状态；在里面自己无限等待会让框架根本没机会处理超时。

| 模板调用的钩子 | 返回值怎样解释 | 例子 |
|---|---|---|
| tryAcquire | true 表示本次独占获取成功 | 可重入锁第一次进入或重入 |
| tryRelease | true 表示完全释放 | 重入两次后第一次解锁返回 false |
| tryAcquireShared | 负数失败，零成功但无后余，正数成功且后继可能成功 | 信号量尝试扣许可后的余额 |
| tryReleaseShared | true 表示这次释放可能让等待者通过 | 门闩计数刚好归零 |
| isHeldExclusively | 当前线程是否独占持有 | 条件队列检查所有权 |

共享返回值是给框架的协议，不能把正数理解成框架一定准确唤醒那么多个线程。共享也不等于读操作，Semaphore 的共享获取通常会写 state。

### 8.3 跟随一个失败者走到队尾

换成独占锁。A 已持锁，B、C 依次到来。同步队列借鉴 CLH 思想，有 head、tail 和前后链接。head 通常是哨兵或成功获取后留下的节点。没有竞争时队列甚至还没初始化。A 不一定在队列里，不能用 head.waiter 推断持有人。

```mermaid
flowchart LR
 A[持有者 A] -.-> S[state 为 1]
 H[head] --> B[B 等待]
 B --> C[C 等待]
 C -.prev.-> B
 B -.prev.-> H
 T[tail] --> C
```

从 public acquire(int) 开始，快速尝试不成功才进入更完整的获取流程。阅读内部同名重载时先遮住计时和取消分支，保留这条主线。

```text
循环
    若未入队或前驱为 head，尝试获取
        成功且已排在最前，推进 head，断开旧链接，返回
        成功且未排队，直接返回
    队列还未初始化，尝试建哨兵
    否则若尚无节点，创建对应模式的节点
    否则若尚未链接，尝试追加到 tail
    否则若应短暂重试，继续尝试
    否则若未声明等待，设置 WAITING 再循环
    否则 park，返回后清状态并处理中断
```

为什么创建节点之后还可能重新试锁？创建和链接期间持有人可能已经释放。能直接成功就省掉排队。已有前驱且尚未轮到自己时，不让整条队伍同时冲击 state。接近队首时还会处理前驱是否正在变成 head，或已经被取消。

入队也不是一次性更新三根指针。B 先把自己的 prev 指向观察到的旧尾 H，CAS 将 tail 从 H 改为 B，成功后补 H.next=B。若 C 同时拿旧 H 做 CAS，只有一人成功，失败者撤回暂设的前驱再试。于是出现一个重要窗口，沿 tail.prev 已能找到前驱，沿 head.next 还可能找不到新节点。读监控时队长只能做估计，不能看一次 getQueueLength 决定下一次 acquire 是否会阻塞。

<!--lab:jc-aqs-->

### 8.4 三个最容易丢唤醒的窗口

假设 A 最后一层 unlock 先把状态释放，再通过 signalNext 检查头部后继。B 还没有真正停下。把释放插入不同位置。

| A 在何时释放 | A 可能看见什么 | B 为什么还有机会 |
|---|---|---|
| B 刚 CAS 成尾，还没补 next | head.next 为空 | B 链接后还会再试获取 |
| B 已经失败，尚未设置 WAITING | B 没标记等待 | 设置标志之后会重新检查资格和状态 |
| B 已设置 WAITING、复查失败，即将 park | 可以清等待位并 unpark | 提前发出的许可可供接下来的 park 消耗 |
| B 已 park | 等待中的节点 | 唤醒后仍回到获取循环 |

```mermaid
sequenceDiagram
 participant B as 等待者 B
 participant S as 同步器
 participant A as 持有者 A
 B->>S: 获取失败并入队
 B->>S: 设置 WAITING
 B->>S: 再试失败
 A->>S: 完全释放
 A->>B: unpark
 B->>B: park 消耗许可
 B->>S: 再试获取
```

LockSupport 给每个线程至多一个许可。连续 unpark 两次不会攒下两次通行权，park 也可能无理由返回。中断还可能让以后每次 park 都立刻返回。因此许可负责让等待者有机会检查条件，是否真的可用以同步状态为准。写自制协议时，若在登记和 park 之间调用另一个也使用 park 的组件，提前给的许可还可能被消耗。

现在插入 D。A 已清状态，B 还在等待调度，D 用非公平路径抢先成功。B 醒来读到锁忙，再次进入等待。**唤醒与交付所有权之间还隔着一次成功获取。** 公平策略放在哪里？队列提供前驱信息，子类的获取策略决定新来者是否要检查前面有人。仅凭 FIFO 链表无法承诺线程执行顺序。

#### 把同一次竞争交给两代 AQS

旧项目的故障笔记写着“头节点为负，释放时叫醒 B”。升级后你打开调试器，看见头节点为零、B 为正，第一反应是通知标志丢了。先固定源码坐标。旧列选 [OpenJDK 11 GA 的 AQS](https://github.com/openjdk/jdk/blob/jdk-11-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L385-L412)，新列选 [OpenJDK 25 GA 的 AQS](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L463-L489)。同名文件最好左右并排打开。以下只讨论正常分配节点、没有超时的独占竞争，先不要把条件队列的状态填进来。

| 问题 | 11 GA | 25 GA |
|---|---|---|
| 线程引用在哪 | Node.thread | Node.waiter |
| B 表示自己准备等 | 把前驱的 waitStatus 设为 SIGNAL，值 -1 | 把自己的 status 设为 WAITING，值 1 |
| 取消的判别方向 | CANCELLED 为 1，大于零 | CANCELLED 为 int 符号位，负数 |
| 条件等待 | CONDITION 为 -2 | COND 为 2，可同 WAITING 按位组合 |
| 共享传播的特殊记号 | PROPAGATE 为 -3 | 在推进头后检查共享后继 |
| 寻找该叫醒谁 | unparkSuccessor | signalNext，另有清理协助 |

在纸上摆 H、B、C 三张卡。A 占锁，不入图。让 B 先停稳，再让 C 停稳。旧版的 B 先经 addWaiter 入队，在 acquireQueued 中发现前驱是 H，仍未拿到锁。走进 [shouldParkAfterFailedAcquire](https://github.com/openjdk/jdk/blob/jdk-11-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L844-L872)，第一次看到 H 为零，尝试写 -1，这一次方法返回 false。回外层还会试。第二次见 H 已经是 -1，才允许进入 parkAndCheckInterrupt。C 入队后同样在 B 身上写 -1。把每张卡的下半部填好。

```text
11     H[-1]   →   B[-1]   →   C[0]
       为B留记号     为C留记号      暂无后继要求通知

25     H[0]    →   B[1]    →   C[1]
                    自己要等        自己要等
```

问“谁在睡”时，旧版最后一张卡尤其容易读反。C 完全可以睡着，C 自己的 0 只说明还没替下一个人记下通知要求。新版两个 1 都说明声明过等待，仍不能证明采样那一刻已经进入内核阻塞。现在让 A 完全释放锁。旧版清 H 的负状态并尝试唤醒 B，新版 [signalNext](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L642-L659) 直接查看 H.next，清 B 的 WAITING 位并 unpark 它。现在把 B 推到 head。旧版 B 身上为 C 保留的 SIGNAL 仍然有用，新版等待要求留在 C 自己身上。B 再释放时两张图都能把人找到。

给旧图加一个细节。若 H.next 缺失或指向已取消者，[unparkSuccessor](https://github.com/openjdk/jdk/blob/jdk-11-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L685-L708) 会从 tail 向前走。假定队列是 H、B 已取消、C 有效、D 有效。逆向遇到 D 时暂存 D，遇到 C 又替换成 C，跳过 B，走到 H 停止。选择的是离 H 最近的有效候选。若读成“倒着找，遇到第一个就 break”，你会预测 D 被唤醒。新版普通 signalNext 里没有这段倒扫，不能据此断言新版不再反向遍历。下一小节要换一个调用栈找它。

### 8.5 节点离开与共享传播

B 限时申请失败，C 仍在它后面。仅把 B 的线程引用清空，C 就可能永远认为前面有人。现代实现会标记取消，清理路径从尾部利用前驱关系尝试修复链接，必要时触发新的通知。多个线程可能同时清理，因此源码中存在看起来重复的验证和重试。查看某个瞬间的 next 为空，不足以判定整条链损坏。

普通 acquire 在等待期间遇到中断，可以记录中断、继续参与竞争，成功后再恢复标志。acquireInterruptibly 则提供退出路径。限时版本还要按剩余时间决定继续等待还是取消。业务若要求请求过期后尽快离开队列，选错入口会让本来已经放弃的请求继续占位置。

再看 StartGate。打开时 releaseShared 触发后继检查。一个共享节点成功成为头部后，还可通知后继共享节点，使通过机会传播。CountDownLatch 归零后人人能过，Semaphore 只有两个许可就只有相应数量能扣减成功。被唤醒次数、成功获取次数、剩余资源数量是三项不同的统计。

#### 删除中间人时先修哪一根箭头

沿 [25 GA 的 cleanQueue 和 cancelAcquire](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L825-L879) 再摆一次 H、B、C。只让 B 取消。先把链表的两种方向分开画，源码局部名 q 是本次正在审查的节点，s 是已经看过的后继，p 是前驱。

```text
初始正向    H.next = B       B.next = C
初始反向    C.prev = B       B.prev = H
扫描至 B    p = H            q = B          s = C
```

第一步，取消路径清掉 B 的 waiter，把 status 置为取消。B 已不该再获锁，链表却还包含 B。第二步，从尾向前扫，走到这组三元组，必须确认后继还指向正在处理的节点。若此时 C 也取消，连 s 本身都未必可靠，重新取样比在过期链条上连续改指针安全。第三步，本例有后继，尝试把 C.prev 从 B 改到 H，再尝试把 H.next 从 B 改到 C。两次之间，正向还有 B，反向已经越过 B。检查源码里用于修复前向链接的另一个分支，它容许别的清理线程帮忙。若 p 已在头部位置，还会检查通知新后继。

把释放插到两次改链之间。A 看见的可能还是 B，B 的 waiter 已空，这次释放不能指望直接叫到 C。若修链的人只关心最后列表漂亮，接好就走，C 可能从此等不到下一次释放。头部附近补一次信号解决的恰好是“资源已经空闲，之前通知对象却已经走了”。重复通知只能让 C 多检查一次，状态转换仍由 tryAcquire 裁决。再让 C 也离开，B 成了尾，此时没有 s.prev 可以改，源码改为尝试把 tail 从 q 退回 p。若 D 抢先追加，tail 比较失败，必须按有后继的情形重算。

旧版要从 [cancelAcquire](https://github.com/openjdk/jdk/blob/jdk-11-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L789-L834) 阅读。跳过取消前驱后，有机会把可承担通知责任的有效前驱接到后继上。靠近头或不能安全交接时，直接尝试唤醒后继重新竞争。用同一题对照两版，验收条件是剩余等待者仍有重新检查的机会，不要求观察到退队瞬间所有指针同时一致。应用也不应反射修改队列去“清僵尸”。

#### 为什么共享获取返回零也值得继续读源码

想象初始许可为零，B、C 各等一份。两名归还者分别交回一份，B 恰好在两次归还之间扣走第一份。第一名归还者叫醒 B，B 成功时余额为零，准备推进 head。第二名归还者此时仍看到旧 H，而且 H 上的 SIGNAL 已经被清掉。若把共享传播写成“只在余额大于零时继续叫人”，又把归还写成“看见 SIGNAL 才办事”，第二份许可可能空着，C 却一直沉睡。

| 插入位置 | 余额 | 旧版 H 的可能状态 | B 手里保留的成功返回值 |
|---|---:|---|---:|
| 第一次释放叫醒 B 后 | 1 | 0 | 尚未取得 |
| B 扣完尚未换头 | 0 | 0 | 0 |
| 第二次释放处理旧 H | 1 | PROPAGATE | 0 |
| B 换头后 | 1 | 旧头的负状态可用于判断 | 0 |

对照 [11 GA 的 doReleaseShared 与 setHeadAndPropagate](https://github.com/openjdk/jdk/blob/jdk-11-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L717-L780)。前者在头状态为零时尝试留 PROPAGATE，头变动还会重查。后者除了看本次返回值，还检查前后头节点的负状态，并结合后继模式决定是否继续。这张表只挑了一个合法窗口，B 身上原来为 C 记的 SIGNAL 也可能让检查通过。不要把 PROPAGATE 当成额外一份许可。

再读 [25 GA 的 acquire 循环](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L705-L805)。用笔圈出 `tryAcquireShared(arg) >= 0`，再找到成功推进头时的 signalNextIfShared。这里把零和正数一起归入成功，传播时检查后继类型。哪怕第二名归还者没来，C 也可能醒来，扣不到再等。若把自定义同步器写成“既然唤醒我，肯定有份”，一次额外检查就会变成超发。公开钩子仍应按负、零、正的文档语义返回，避免把这一版对返回值的用法固化为子类假设。

### 8.6 Condition 为什么还需要另一条队列

工作线程已取得队列锁，却发现任务队列空了。继续持锁等，生产者就无法添加。ConditionObject 记录的是“等某个谓词成立”的人；同步队列记录的是“现在要竞争锁”的人。

```mermaid
flowchart LR
    %% narrow: TD
 L[持锁] -->|await| C[条件队列]
 C -->|signal 或取消转移| Q[同步队列]
 Q -->|重获| R[恢复持有层数]
 R --> P{谓词成立}
 P -->|否| C
 P -->|是| W[取任务]
```

await 在锁的保护下登记条件节点，保存同步状态并完全释放。signal 由持锁者把合适的等待节点转往同步竞争路径，发信者仍可继续改数据。等待者要按原有持锁层数重新取得锁，才能从 await 正常返回或处理相应中断。超时和通知竞争时也要解决谁取得转移权。不能看到一个超时时刻就假定方法已经返回，因为重新排队拿锁也会耗时。

**源码练习。** 若自定义可重入锁的 tryRelease 每减一层都返回 true，会怎样？若 tryAcquire 永远只将 state 从 0 改为 1，忽略传入的 arg 呢？

第一处会在锁仍被占用时错误报告完全释放，引入不必要的唤醒，还会破坏依赖释放语义的上层逻辑。第二处在普通单次进入测试中容易漏掉。线程持有两层后 await，恢复时框架要求一次重新取得保存的两层。只恢复一层，退出内层即意外开放外层临界区，外层再解锁还可能抛异常。写测试必须覆盖重入后等待、被中断、再次获取与最终解锁。

<!--lab:jc-condition-->

#### 不打开私有字段，观察排在中间的人离开

让 A 持有公平锁，依次放入 B、C、D。中断 C 之后等它退出，A 才放锁。这样可以先检验撤离有没有错误地放开 A 的锁，再检验原来排在 C 后面的 D 能不能从尾部走完。选择公平锁是为了压低插队干扰。把一次结果作为这个交错的证据即可，不能由它测量调度公平性。

```java
import java.util.concurrent.*;
import java.util.concurrent.locks.*;

class SkipOne {
    static final ReentrantLock lock = new ReentrantLock(true);
    static final ConcurrentLinkedQueue<String> events = new ConcurrentLinkedQueue<>();
    static Thread enqueue(String name) {
        Thread t = new Thread(() -> {
            try {
                lock.lockInterruptibly();
                try { events.add(name); }
                finally { lock.unlock(); }
            } catch (InterruptedException e) {
                events.add("-" + name);
            }
        }, name);
        t.setDaemon(true);
        t.start();
        long begin = System.nanoTime();
        while (!lock.hasQueuedThread(t)) {
            if (System.nanoTime() - begin > 5_000_000_000L)
                throw new AssertionError(name);
            Thread.yield();
        }
        return t;
    }
    public static void main(String[] args) throws Exception {
        Thread b, d;
        lock.lock();
        try {
            b = enqueue("B");
            Thread c = enqueue("C");
            d = enqueue("D");
            c.interrupt();
            c.join(5000);
            if (c.isAlive() || !lock.isHeldByCurrentThread())
                throw new AssertionError();
            System.out.println(events);
        } finally {
            lock.unlock();
        }
        b.join(5000);
        d.join(5000);
        if (b.isAlive() || d.isAlive()) throw new AssertionError();
        System.out.println(events);
    }
}
```

正常输出 `[-C]`、`[-C, B, D]`。第一行若出现 B 或 D，先确认是否把锁错误地改成了每个任务各建一把。第二行若少 D，查看是守卫超时还是根本没启动 D。再把中断目标改成 b，同时把第一次 join 和 isAlive 改为检查 b，把 c 提升到外层并在末尾等待 c、d。预期变成 `[-B]`、`[-B, C, D]`。两轮分别覆盖中间取消与紧邻头取消。

若把 lockInterruptibly 换成 lock，必须同时改掉 checked catch。保留第一次限时 join，观察 C 在 A 未释放时仍活着，再放开 A，记录 C 进入后 `isInterrupted()`。普通获取允许继续排队，捕获标志与响应撤离需要调用者参与。此时若还保留“必须在 A 解锁之前退出”的无限 join，实验自身就制造了第 15 章要查的等待环。参考 [ReentrantLock 的队列监测方法](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html#hasQueuedThread(java.lang.Thread))，它只能报告查询时的情况。

## 9. ReentrantLock 与锁家族

### 9.1 等不到锁也要能回话

入口只有 80 毫秒预算。若用 synchronized，线程可能把全部时间花在进入同步块之前。ReentrantLock 把“怎样等”暴露成不同的操作。它与 synchronized 一样有互斥、重入和成功释放再获取的内存语义，多出来的灵活性也要求你自己维护释放路径。

| 入口 | 锁忙时 | 使用情境 |
|---|---|---|
| lock() | 继续等待，中断不能让本次申请直接失败退出 | 必须完成的短更新 |
| lockInterruptibly() | 可以响应中断抛出异常 | 可撤销的后台等待 |
| tryLock() | 立即返回 false | 合并一轮可跳过的刷新 |
| tryLock(t, unit) | 等到成功、超时或中断 | 请求有剩余时间 |

```java
boolean record(long nanos) throws InterruptedException {
    if (!lock.tryLock(nanos, java.util.concurrent.TimeUnit.NANOSECONDS))
        return false;
    try {
        completed++;
        return true;
    } finally {
        lock.unlock();
    }
}
```

try 从成功获取之后开始。若把获取放在 try 内而 finally 无条件解锁，申请中断时会用 IllegalMonitorStateException 覆盖原异常。更隐蔽的情况是外层已经持有同一把重入锁，错误的 unlock 消耗了外层的层数。失败的 tryLock 没有成功获取所提供的可见性，因而也不要在失败分支直接读 completed 当快照。

公平构造 `new ReentrantLock(true)` 会在竞争时偏向久等的线程。已有持有者重入无需重新排队；无参数 tryLock 即便在公平锁上仍可插队。想尝试一次又尊重公平策略，可以考虑带时间的零等待调用，注意它还会处理中断。公平会减少某些极端等待，代价可能是当前能立刻运行的线程要等被唤醒者调度。看吞吐也要看不同请求的等待分位数。

#### 把通知和中断排出两个相反的次序

轮到复核员取任务。它重入了两层锁，发现还没开门，于是 await。管理者既可以通知开门，也可以要求撤离。即使发出 interrupt 的时间更早，等待者也得有机会**处理**它，才能赢得条件节点的转移权。实验要约束的是处理顺序。只写两句 `t.interrupt(); c.signal();` 还不够。

在 ReentrantLock 上有一个可观测的中间状态。管理者拿着锁，可以检查目标是否已经排入锁的同步队列。若先 interrupt，暂不 signal，管理者一直持锁，等待者处理取消后想拿回锁，只能排队。反过来，若先 signal 并确认入队，再 interrupt，中断碰到的就是已经转移的节点。这里把队列检查当作固定实现上的实验探针，给它五秒保护时间。生产代码不靠探针决定是否通知。

```java
import java.util.concurrent.*;
import java.util.concurrent.locks.*;

class Turn {
    static void run(boolean signalFirst) throws Exception {
        var lock = new ReentrantLock();
        var c = lock.newCondition();
        var entered = new CountDownLatch(1);
        boolean[] open = {false};
        FutureTask<String> result = new FutureTask<>(() -> {
            lock.lock();
            lock.lock();
            try {
                entered.countDown();
                String path;
                try {
                    while (!open[0]) c.await();
                    path = "return";
                } catch (InterruptedException e) {
                    path = "throw";
                }
                return path + " depth=" + lock.getHoldCount()
                    + " flag=" + Thread.currentThread().isInterrupted()
                    + " open=" + open[0];
            } finally {
                lock.unlock();
                lock.unlock();
            }
        });
        Thread t = new Thread(result);
        t.setDaemon(true);
        t.start();
        if (!entered.await(5, TimeUnit.SECONDS)) throw new AssertionError();
        lock.lock();
        try {
            if (!lock.hasWaiters(c)) throw new AssertionError("not waiting");
            open[0] = true;
            if (signalFirst) c.signal();
            else t.interrupt();
            long start = System.nanoTime();
            while (!lock.hasQueuedThread(t)) {
                if (System.nanoTime() - start > 5_000_000_000L)
                    throw new AssertionError("transfer");
                Thread.yield();
            }
            if (signalFirst) t.interrupt();
            else c.signal();
            System.out.println("before unlock done=" + result.isDone());
        } finally {
            lock.unlock();
        }
        System.out.println(result.get(5, TimeUnit.SECONDS));
        t.join();
    }
    public static void main(String[] args) throws Exception {
        run(false);
        run(true);
    }
}
```

先找 entered 和 lock 的组合。单独等 entered，管理者可能在 await 调用前就醒来。它还得获得锁，而等待者是在两层锁内报告 entered 的。管理者得以进入时，等待者已通过 await 完全释放。接着在同一把锁内确认条件队列，排除从未登记的情况。open 只由锁内访问，不需要 volatile。监测超时表示夹具未取得所需证据，不能把它算作任一业务结局。

```text
before unlock done=false
throw depth=2 flag=false open=true
before unlock done=false
return depth=2 flag=true open=true
```

第一轮为什么已经开门还抛异常？开门是谓词，谁从条件等待中带走节点是另一个决定。管理者先写 open=true，但未发通知，等待者处理了中断。它重获两层锁后才能把异常抛到 catch，因此也能看到开门。第二轮 signal 转移完成，中断没能撤销这次转移。重新取得锁，看到标志，循环发现已开门，正常退出。若删掉写 open 的那行，第二轮可能从第一次 await 正常回来，却在下一轮 await 入口因中断抛错。只记最后的异常就会误判第一次竞赛。

```text
取消先赢    条件中 → 自己撤销条件资格 → 重新争锁 → 恢复两层 → 抛出
通知先赢    条件中 → 发信人转移节点   → 重新争锁 → 恢复两层 → 带标志返回
```

把这两条路径交还给第 8 章的两份源码。旧版 [transferForSignal 与 transferAfterCancelledWait](https://github.com/openjdk/jdk/blob/jdk-11-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L1713-L1758) 都试图把 CONDITION 改成 0。撤销方失败时，对方可能已抢到转移权却没完成入队，因而还要等节点可在同步队列识别。再在 checkInterruptWhileWaiting 中找 THROW_IE 和 REINTERRUPT。新版 [doSignal](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L1546-L1566) 和 [await](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/locks/AbstractQueuedSynchronizer.java#L1734-L1772) 争的是 COND 位，原子清位时返回的旧值能告诉调用者自己是否拿到了它。通知胜出会入队，撤销胜出走重新获取路径，不要求它总是先排一次队。本实验故意持锁，才把这条路径逼进排队。

对照 [Condition.await](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html#await())。接口允许实现优先响应中断，此时若还有别的等待者，需要把相应信号转给其他人。实验给出的精确两行针对上述实现与单次中断。catch 在此消费异常是为了读取标志，业务层通常向上传递或恢复后退出。若同时有两个取件人，已经收到通知的甲在业务代码里自愿退出，而乙仍在条件队列，就不能再指望 Condition 知道这个新决定。下一节需要先定义拿到货与放弃的分界。

本节两轮在 Windows x64 的 HotSpot 25+37 与 JBR 11.0.16 上都得到了前面列出的四行结果。旧版源码坐标取上游 11 GA，运行使用的 11 系发行版含后续补丁，两份证据只对照可观察行为。单独用 25 的编译器执行 `javac --release 11 Turn.java`，再用 11 的 java 运行即可复查。第 8 章的 StartGate 和 SkipOne 也可这样交叉运行。

### 9.2 自己做一个能关闭的单槽队列

单槽意味着最多缓存一份待评答案。空时消费者等 notEmpty，满时生产者等 notFull。关闭以后拒绝新任务，已放进去的仍可被取走，取完返回 null。禁止存 null，才能让这个结束信号没有歧义。

```java
import java.util.Objects;
import java.util.concurrent.locks.*;

class Mailbox<T> {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();
    private T item;
    private boolean closed;

    void put(T value) throws InterruptedException {
        Objects.requireNonNull(value);
        lock.lockInterruptibly();
        try {
            while (!closed && item != null) notFull.await();
            if (closed) throw new IllegalStateException("closed");
            item = value;
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    T take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!closed && item == null) notEmpty.await();
            if (item == null) return null;
            T result = item;
            item = null;
            notFull.signal();
            return result;
        } finally {
            lock.unlock();
        }
    }

    void close() {
        lock.lock();
        try {
            closed = true;
            notFull.signalAll();
            notEmpty.signalAll();
        } finally {
            lock.unlock();
        }
    }

    public static void main(String[] args) throws Exception {
        var box = new Mailbox<Integer>();
        box.put(42);
        box.close();
        System.out.println(box.take());
        System.out.println(box.take());
    }
}
```

输出 42、null。这里先用串行测试固定关闭语义。再安排两个消费者同时 take，主线程只 put 一次就 close。一个消费者得到 42，另一个得到 null，谁拿到 42 不确定。关闭时要广播两个条件，因为即便一个空位都没增加，所有等空位的生产者也都有事情可做了，即发现关闭并失败退出。

一次 put 只添加一项，叫醒一个同类消费者通常足够。若消费者各带不同条件，比如必须一次取够三份才能运行，唤醒那个要三份的人可能留下一个明明能取一份却睡着的人。可以按需求分组，或者广播并让各自复查。条件队列的设计从业务谓词出发。

加超时最常见的错误是在每轮 while 里重新等待 80 毫秒。awaitNanos 返回剩余预算的估计值，可以回填给下一轮。若获取锁也计入预算，先记录 `System.nanoTime()`，限时获取后再减掉消耗。条件满足和到时同时发生时要规定优先级。若需求是过期任务绝不进入外部评测，还需要在实际发起调用前再次检查截止时间。

<!--lab:jc-ring-->

#### 给 Mailbox 写一份有优先级的限时合同

接口评审会上有人提出“超时就返回 null”。先试着给调用者写循环。它收到 null 后该继续下一轮，还是认为队列已经永久结束？把这两种退出合并，消费端就可能在短时空闲时永久下线。这里约定 null 只表示关闭且排空，超时抛 TimeoutException。进入临界区之后，已存在的货物优先，其次是永久关闭，最后才检查时间。没有取得锁则无法安全检查货物，直接报获取超时。

将以下方法放入 Mailbox 类内。参数单位固定为纳秒。调用者用 `TimeUnit.MILLISECONDS.toNanos(80)` 做换算。以相对时间差计算，假定方法寿命和预算都远小于 long 纳秒的正上限。

```java
T pollFor(long budget) throws InterruptedException,
                              java.util.concurrent.TimeoutException {
    if (budget < 0) throw new IllegalArgumentException();
    long begin = System.nanoTime();
    if (!lock.tryLock(budget, java.util.concurrent.TimeUnit.NANOSECONDS))
        throw new java.util.concurrent.TimeoutException("lock");
    try {
        for (;;) {
            if (item != null) {
                T x = item;
                item = null;
                notFull.signal();
                return x;
            }
            if (closed) return null;
            long left = budget - (System.nanoTime() - begin);
            if (left <= 0)
                throw new java.util.concurrent.TimeoutException("empty");
            notEmpty.awaitNanos(left);
        }
    } finally {
        lock.unlock();
    }
}
```

用纸笔跑一次。预算 80 ms，拿锁花了 17，第一次只许等 63。第 43 ms 生产者通知，另一位取件人先到，自己第 55 ms 重获时货已被拿走。下一轮只剩 25。第 79 ms 又来一件，生产者持锁忙到第 96 ms。此时若货仍在，本合同允许返回它。若第 96 ms 才拿回一把空锁而队列仍开着，就抛 empty。两条路径都可能晚于第 80 ms 才返回。API 的限时等待无法替调度器承诺实时响应，尤其要把重新获取锁的时间算进去。参阅 [awaitNanos 的返回值与重获条件](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html#awaitNanos(long))。

把下面的测试另存为 MailboxCheck.java，与改过的 Mailbox.java 同目录编译。零预算排除了机器速度的干扰，无竞争时带时间的 tryLock 仍可即时成功。

```java
class MailboxCheck {
    public static void main(String[] args) throws Exception {
        var m = new Mailbox<Integer>();
        try {
            m.pollFor(0);
            throw new AssertionError();
        } catch (java.util.concurrent.TimeoutException e) {
            System.out.println(e.getMessage());
        }
        m.put(9);
        m.close();
        System.out.println(m.pollFor(0));
        System.out.println(m.pollFor(0));
    }
}
```

依次是 empty、9、null。若需求改成“过期宁可不取”，先定义在锁内哪个时刻采样到期，然后把判断移到取货前。还需要处理一个不明显的责任。假设两人都在等一件货，生产者只叫醒甲。甲重获时发现自己过期，不取也不通知就退出。队列满着，生产者不会再投新货，乙可能一直睡。甲发现有货却决定离开时应在锁内向 notEmpty 补一个信号，或改变通知策略，并把检查写进测试。比较这条路径与上面的中断实验，前者是应用自行放弃，后者由等待实现处理。

### 9.3 读多写少也有两种读法

判题规则有一份主表和一份由它构造的索引。写者替换时，读者不能看到旧索引配新主表。最先考虑第 5 章的不可变整体；如果每次都要复制巨大结构，试读写锁。多个读者能并行，写者需要排除其他读者和写者。读锁之间不互斥，在读路径里顺手更新命中次数要另做同步。

```java
// 字段 rw 为 ReentrantReadWriteLock，缓存值是不可变对象
Rule current() {
    var read = rw.readLock();
    var write = rw.writeLock();
    read.lock();
    try {
        if (valid) return cached;
    } finally {
        read.unlock();
    }
    write.lock();
    try {
        if (!valid) {
            cached = rebuildLocally();
            valid = true;
        }
        read.lock();
    } finally {
        write.unlock();
    }
    try {
        return cached;
    } finally {
        read.unlock();
    }
}
```

读锁内发现失效，先释放再竞争写锁。两个读者若各持一层读锁直接等写锁，就会互相挡住，单个读者也不能靠这种方式升级。释放造成空档，所以拿写锁后再查一次。末段先取读锁再释放写锁叫降级，后续读阶段不会被另一写者插进来。这里只返回不可变引用时，完全可以在写锁里直接 return cached；保留降级步骤是为了展示接下来还需在一致视图下查多项索引时的写法。

<!--lab:jc-rw-->

读锁仍有共享计数更新的成本。临界区若只读两个数字，排队和计数开销可能比计算还大。StampedLock 提供一种试读后验证的方式。

```java
import java.util.concurrent.locks.StampedLock;

class Pair {
    private final StampedLock lock = new StampedLock();
    private int passed, total;

    void accept(boolean ok) {
        long s = lock.writeLock();
        try {
            total++;
            if (ok) passed++;
        } finally {
            lock.unlockWrite(s);
        }
    }
    double ratio() {
        long s = lock.tryOptimisticRead();
        int p = passed, t = total;
        if (!lock.validate(s)) {
            s = lock.readLock();
            try {
                p = passed;
                t = total;
            } finally {
                lock.unlockRead(s);
            }
        }
        return t == 0 ? 0.0 : (double) p / t;
    }
    public static void main(String[] args) {
        var x = new Pair();
        x.accept(true);
        x.accept(false);
        System.out.println(x.ratio());
    }
}
```

结果 0.5。写锁已被占用时试读可能拿到零戳，验证会失败。试读不阻止写者，两个局部数在验证前可能不一致，验证通过才用。若改成先按读到的长度访问另一个数组，越界异常可能在 validate 前就发生，验证来不及救。若拿到的是可变树根，验证后再遍历仍可能与新写者冲突。复杂对象图宜用真正的读锁或不可变快照。

StampedLock 不可重入。持有写戳后调用内部再取写锁的方法，可能把自己锁住。tryConvertToWriteLock 可尝试转换，失败返回零，别覆盖尚须释放的原戳。锁戳用于匹配操作，不能当长期业务版本号。

**练习。** 缓存更新要下载远程词典，放在写锁内会怎样？放在锁外又要补什么？

写锁内下载会挡住全部读取，下载重试还会放大尾延迟。锁外下载要把“谁负责刷新”单独登记，允许其他人沿用旧快照或等待同一份下载结果。发布前核对原始版本，避免慢下载覆盖新版本；下载失败要清除本轮登记并通知订阅者。这引出下一章的按键协作。

<!--lab:jc-stamp-->

## 10. 并发集合

### 10.1 一个键的原子操作有多大

判题入口原本写成如下两行。就算 jobs 是 ConcurrentHashMap，两个请求仍可分别创建凭证并派发评测。

```java
if (!jobs.containsKey(key))
    jobs.put(key, startExpensiveJob(key));
```

改成 `jobs.putIfAbsent(key, startExpensiveJob(key))` 也不对。Java 在调用方法之前会把实参求好值，竞争资格之前已把任务发出。想一想盖章流程，应该先登记一张空白凭证，赢得登记权的人填结果。其他人取得同一凭证后等待。

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

class Flights {
    private final ConcurrentHashMap<String, CompletableFuture<Integer>> live =
        new ConcurrentHashMap<>();
    private final Executor executor;
    final AtomicInteger starts = new AtomicInteger();

    Flights(Executor executor) { this.executor = executor; }

    CompletionStage<Integer> score(String key) {
        var mine = new CompletableFuture<Integer>();
        var old = live.putIfAbsent(key, mine);
        if (old != null) return old.minimalCompletionStage();
        try {
            executor.execute(() -> {
                try {
                    starts.incrementAndGet();
                    mine.complete(Integer.parseInt(key));
                } catch (RuntimeException ex) {
                    mine.completeExceptionally(ex);
                } catch (Error error) {
                    mine.completeExceptionally(error);
                    throw error;
                } finally {
                    live.remove(key, mine);
                }
            });
        } catch (RejectedExecutionException rejected) {
            live.remove(key, mine);
            mine.completeExceptionally(rejected);
        }
        return mine.minimalCompletionStage();
    }

    public static void main(String[] args) {
        var pending = new ArrayBlockingQueue<Runnable>(1);
        Flights f = new Flights(pending::add);
        var a = f.score("42");
        var b = f.score("42");
        pending.remove().run();
        System.out.println(a.toCompletableFuture().join());
        System.out.println(b.toCompletableFuture().join());
        System.out.println(f.starts.get());
    }
}
```

运行得到 42、42、1。这里把数字字符串当作任务键与输入，刻意用一个手动执行器把“接纳”和“启动”分开。pending::add 只用于这个能装下唯一任务的测试，满时 add 抛 IllegalStateException，不符合上面生产分支约定的拒绝异常。真实接入应选明确抛 RejectedExecutionException 的执行器，并管理关闭时尚未运行的任务。

逐行检查更重要的三件事。第一，putIfAbsent 返回 null 才拥有新任务，已有任务的订阅者只拿受限视图，避免一个调用方直接 complete 别人的共享对象。第二，完成会触发依赖回调，慢的同步回调可能推迟 finally，期间新来者仍能拿到已完成结果。第三，`remove(key, mine)` 只摘本代。假如管理线程已清表并登记新版，旧任务的 finally 不会误删新版。

```mermaid
sequenceDiagram
 participant A as 入口甲
 participant M as 在途表
 participant B as 入口乙
 participant W as 工作线程
 A->>M: 登记 F
 M-->>A: 无旧值
 B->>M: 尝试登记 G
 M-->>B: 返回 F
 A->>W: 提交
 W-->>A: 完成 F
 W-->>B: 同一结果
 W->>M: 按键和值删除
```

这只合并在途请求。把第三次调用放到 run 之后，需要再驱动一次 pending，starts 会变为 2。若业务要求一天内重试都拿到首次结果，要另建带保留期的完成记录。生产键至少包含租户和业务提交号，还应校验输入摘要和规则版本，避免把相同号下不同答案合并。多进程再用唯一约束和条件更新接力。

### 10.2 从一次 get 追到扩容中的新表

HashMap 的普通读写缺少并发修改协议。Collections.synchronizedMap 用同一互斥入口包装操作，遍历时通常还须在包装对象上同步整个过程。ConcurrentHashMap 则把大量互不相关的访问分散开。面试谈“锁分段”先标版本，JDK 7 的经典实现使用 Segment，JDK 8 以来的主流 OpenJDK 实现改成以表槽和桶为中心。

1. 通过散列扰动把高位的信息混入低位。容量为二次幂时，索引可由 `(n - 1) & hash` 得到。键的 equals 与 hashCode 在存放期间必须稳定。
2. 要写的桶为空，尝试 CAS 安装首节点。失败说明已有别人推进，回到循环重新判断。
3. 普通非空桶常以桶首为同步对象，拿到监视器后再次确认数组该槽仍指向它。等待期间可能已经迁移或换头，锁住旧头无法保护新桶。
4. 若撞到转发节点，表示这一段正在或已经迁移，更新线程可协助搬迁。读者按转发信息去新表继续找。
5. 普通链过长会考虑树化。常见实现常量为 TREEIFY_THRESHOLD 8、UNTREEIFY_THRESHOLD 6、MIN_TREEIFY_CAPACITY 64。具体触发取决于插入计数、表容量、拆分与删除路径。小表优先扩容，别写成“第八次 put 必变树”。

举个能手算的迁移。旧容量 16，散列低五位为 00101 和 10101 的两个键都落在 5。扩为 32，新增的高一位参与掩码，前者仍在 5，后者移到 21。于是旧桶可分成原位置和原位置加旧容量两组。分段领取迁移区间能让不同线程协作，旧槽装上转发节点后，迟到访问仍有路可循。

```mermaid
flowchart LR
 O[旧槽 5] --> F[转发节点]
 F --> T[新表]
 T --> L[槽 5]
 T --> H[槽 21]
```

get 通常不去拿更新者的桶监视器，依靠具有相应内存语义的表槽访问、节点字段和转发查找。树桶还有自己的协调逻辑。具体布局可以沿 [ConcurrentHashMap 源码](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/ConcurrentHashMap.java) 的 get、putVal、transfer 和 TreeBin 读。对应用真正有用的契约是某键非空检索结果与相应插入或更新之间的内存一致性。不能由此推出两次 get 跨键组成事务。

<!--lab:jc-bins-->

#### 让两个不同的键互相拖住

用 `"Aa"` 与 `"BB"` 作为两位租户。按 [String.hashCode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#hashCode()) 的 31 进制多项式，前者是 65×31+97，后者是 66×31+66，都是 2112。字符串并不相等，但相同散列经相同扰动后仍相同。在空表上让第一位的 computeIfAbsent 卡在一次本地门闩上，第二位 put 另一键，第三位只 get 第一键。下面不依赖固定的等待毫秒数来断言阻塞，直接采样平台线程状态，并设置观察上限。

```java
import java.util.concurrent.*;

class Collision {
    public static void main(String[] args) throws Exception {
        var map = new ConcurrentHashMap<String, Integer>();
        var inside = new CountDownLatch(1);
        var finish = new CountDownLatch(1);
        var a = new FutureTask<>(() -> map.computeIfAbsent("Aa", k -> {
            inside.countDown();
            try { finish.await(); }
            catch (InterruptedException e) { throw new IllegalStateException(e); }
            return 1;
        }));
        String key = args.length == 0 ? "BB" : "BC";
        var b = new FutureTask<>(() -> map.put(key, 2));
        Thread writer = new Thread(b);
        new Thread(a).start();
        try {
            inside.await();
            writer.start();
            long start = System.nanoTime();
            while (!b.isDone() && writer.getState() != Thread.State.BLOCKED
                    && System.nanoTime() - start < 2_000_000_000L)
                Thread.yield();
            System.out.println("get=" + map.get("Aa") + " done=" + b.isDone()
                + " state=" + writer.getState());
        } finally {
            finish.countDown();
        }
        System.out.println(a.get() + "/" + b.get() + "/" + map.size());
    }
}
```

在 [25 GA 的 computeIfAbsent](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/ConcurrentHashMap.java#L1707-L1790) 中找 ReservationNode。初始槽空，计算方持有占位节点的监视器，通过 CAS 装入它，再执行映射函数。此时 get 尚无可返回的正式值，另一写者走到同槽的更新路径却要等占位者离开。典型第一行是 `get=null done=false state=BLOCKED`。第二行 `1/null/2` 中 null 是 put 的旧值。能进同一桶并不使两个键变成同一个键。

传入任意参数改用 BC，散列增一，低位不同。当前默认表初始化后这两个键分槽，常能看到 done=true，状态可能仍 RUNNABLE 或已 TERMINATED。终态仍是 1/null/2。若观察超过两秒，先查调度和版本，不要把一次 RUNNABLE 解释成必定没有竞争。此例专门把慢动作放进回调来暴露影响范围。正式实现应像 Flights 那样尽快安装凭证并离开表内路径。特别不要在回调里等待另一项必须更新同桶才能完成的工作。

### 10.3 映射安全，值还会出错

```java
// 错误版本，只有建立映射受保护
groups.computeIfAbsent(tenant, k -> new ArrayList<>()).add(job);
```

两个线程拿到的是同一个 ArrayList，并发 add 仍可能互相覆盖。可改成并发队列作为值，或按键 compute 产生新的不可变列表。后者适合小列表，复制成本随长度增长。若有人能删除整个租户条目，即便队列本身线程安全，刚拿到旧队列的线程也可能向一个已从表中摘掉的队列添加，表内读者再也看不见它。删除和追加要服从同一个生命周期协议。

ConcurrentHashMap 的 computeIfAbsent 适合短小的本地构造，比如 `counts.computeIfAbsent(k, x -> new LongAdder()).increment()`。计算返回 null 不建立映射，抛异常也不会把半成品留下，后来的调用仍可重算。计算过程中其他更新可能等待，避免长 RPC 或回调修改这张表。Flights 把真正昂贵的计算搬到了登记之外。

禁止 null 键值让 get 的 null 可以明确表达没有对应值。若允许存 null，还要再查 containsKey 才能分清，两次访问之间映射可能变化。需要缓存“查过但没有”的结果时，可放显式的空结果对象，配合较短的负缓存有效期。size、isEmpty、迭代在变化中只适合观测，`if (live.size() < limit) put(...)` 不能作为硬容量控制。

#### 两次 add 都成功，为什么只导出一份答案

判题结束后要按租户把结果交给导出器。约定一次 drain 取走调用时切下的那批，其后的追加留给下一批。允许某项出现在本轮或下轮，不允许两轮都找不到。先改用 ConcurrentLinkedQueue，下面把最坏窗口故意留到下一次方法调用。调用栈里暂存的 q 就是生产者被切走时仍握着的引用。用单线程重放还有一个好处，若结果仍错，便可以直接排除“CPU 没看见写入”。

```java
import java.util.*;
import java.util.concurrent.*;

class Detached {
    record Batch(int count) {}
    public static void main(String[] args) {
        var m = new ConcurrentHashMap<String, ConcurrentLinkedQueue<Integer>>();
        var q = m.computeIfAbsent("t", k -> new ConcurrentLinkedQueue<>());
        q.add(41);
        var held = m.get("t");
        var out = m.remove("t");
        System.out.println("export=" + out.poll() + " end=" + out.poll());
        System.out.println("added=" + held.add(42));
        System.out.println("old=" + held + " table=" + m);

        var batches = new ConcurrentHashMap<String, Batch>();
        var old = new Batch(1);
        var fresh = new Batch(1);
        batches.put("t", old);
        batches.put("t", fresh);
        System.out.println((old == fresh) + "/" + old.equals(fresh));
        System.out.println("removed=" + batches.remove("t", old));
    }
}
```

前半段得到 `export=41 end=null`、`added=true`、`old=[42] table={}`。导出器已经读到结尾并返回。42 进入的队列完全正常，只是下一轮从表中出发走不到那里。把 held 和 out 看成两条指向旧队列的边，remove 切掉的是第三条边。最后两个局部变量离开作用域且再没有其他引用时，42 连同旧队列就具备了被回收的条件。

```text
取引用后      表[t]  ─┐
                     ├→ Q1 [41]
             held  ─┘

摘取并排空后   表[t]  → 缺席        out → Q1 [] ← held
生产者续跑后   表[t]  → 缺席              Q1 [42] ← held
```

后半段是第二个陷阱。输出 `false/true` 和 `removed=true`。有人记住 Flights 的二参数 remove，换成一个表示当前数量的 record，旧批次完成时仍然删掉了新批次。因为 [ConcurrentMap.remove(key,value)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html#remove(java.lang.Object,java.lang.Object)) 使用值相等语义。查 [25 GA 的 replaceNode](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/ConcurrentHashMap.java#L1124-L1175)，引用相同能通过，非空期望值 equals 当前值也能通过。示例 Flights 使用普通 CompletableFuture 实例，沿用 Object 的身份相等。换成值对象可以把不重复的代号放进相等比较，也可以在 computeIfPresent 内显式用 `current == mine` 决定是否返回 null。若复用同一对象代表不同批次，身份也不够用。

#### 修复时先列出允许的两种串行历史

把追加 42 记作 A，取整批记作 D。若 A 在 D 前，D 必须得到 [41,42]，下次取空。若 D 在 A 前，D 得到 [41]，下次得到 [42]。两件事重叠只能增加选择这两行中任一行的自由，不能产生第三个答案。要做到这一点，把“选中当前队列”和“把 42 放进去”合进同一次按键操作。所有值保持私有，取走后生产者不得再握着它。

```java
import java.util.*;
import java.util.concurrent.*;

class Batches {
    private final ConcurrentHashMap<String, ArrayList<Integer>> live =
        new ConcurrentHashMap<>();
    void add(String k, int id) {
        live.compute(k, (key, list) -> {
            if (list == null) list = new ArrayList<>();
            list.add(id);
            return list;
        });
    }
    List<Integer> drain(String k) {
        var x = live.remove(k);
        return x == null ? List.of() : List.copyOf(x);
    }
    public static void main(String[] args) throws Exception {
        int together = 0, separate = 0;
        try (var pool = Executors.newFixedThreadPool(2)) {
            for (int i = 0; i < 1000; i++) {
                var box = new Batches();
                box.add("t", 41);
                var go = new CountDownLatch(1);
                var a = pool.submit(() -> {
                    go.await();
                    box.add("t", 42);
                    return true;
                });
                var d = pool.submit(() -> {
                    go.await();
                    return box.drain("t");
                });
                go.countDown();
                a.get();
                var first = d.get();
                var second = box.drain("t");
                if (first.equals(List.of(41, 42)) && second.isEmpty()) together++;
                else if (first.equals(List.of(41)) && second.equals(List.of(42)))
                    separate++;
                else throw new AssertionError(first + "/" + second);
            }
        }
        System.out.println(together + separate);
    }
}
```

验收是 1000，不要求两个桶各 500。为什么值退回普通 ArrayList 反而安全？在 [ConcurrentHashMap.compute](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html#compute(K,java.util.function.BiFunction)) 的原子调用内，对同一键的追加互斥，删除也只能在一次更新之前或之后生效。删除前所有修改都已经完成，删除后下一次 compute 面对空键，创建另一个列表。drain 拿到独占权后才复制，复制时不占用表内更新路径。这里依赖具体类的实现契约，不把任意 Map 的默认 compute 当锁。

现在加入只读管理接口 `return List.copyOf(live.get(k));`。这一步已经破坏证明。普通 get 可以拿到仍在表里的表项，复制过程没参加按键更新协议，恰好与 add 重叠时，复制到什么就没有设计保证。若确实需要随时查看，可让写者每次构造不可变新值并发布。假设每批 1000 项，第 i 次构建要复制 i 个引用，总计约 500500 个引用位置，最终一次才复制只用 1000 个。读写比、批长以及能否接受只读统计决定选哪一版。

另一个常被忽略的假设是回调可能失败。若在 list.add 后再调用校验方法并抛异常，原映射仍指向同一列表，已经加进去的项不会因 compute 抛错自动倒回。把可能失败的参数校验移到前面，或构造完成新列表后才返回。导出失败也是单独的协议，remove 交给了内存中的导出器，不能证明文件已落盘。需要重试时保留待导出批次及唯一批号，不能简单 put 回原键覆盖期间累积的新批。

### 10.4 监听器和任务队列为何不该共用容器

评测结果要通知少量监听器。CopyOnWriteArrayList 更新时串行构造新的数组版本并发布，迭代器持有创建时的数组。通知途中注销自己不会破坏这轮遍历，代价是注销返回后旧轮次仍可能回调它。元素对象没有被深复制，长时间持有迭代器还会让旧数组和其中的引用继续存活。

```java
import java.util.concurrent.CopyOnWriteArrayList;

class ListView {
    public static void main(String[] args) {
        var listeners = new CopyOnWriteArrayList<String>();
        listeners.add("mail");
        var round = listeners.iterator();
        listeners.set(0, "sms");
        round.forEachRemaining(System.out::println);
        System.out.println(listeners.get(0));
    }
}
```

输出 mail、sms。若业务要求撤销授权后绝不能再发送，仅从列表删除不够。发送端需要再次检查授权，并明确定义与已在途发送的先后。频繁增删的任务队列若每次复制整张数组，会把写放大和 GC 成本带到热路径。

| 队列 | 容量与交接 | 值得注意的等待点 |
|---|---|---|
| ArrayBlockingQueue | 固定数组、环形下标，常见实现一锁两条件 | 入队出队共享锁，可选公平 |
| LinkedBlockingQueue | 链节点，默认上限 Integer.MAX_VALUE | 两端常用不同锁，原子计数协调空满转换 |
| SynchronousQueue | 零存储，生产者和消费者直接配对 | 没有等待的接收者时立即 offer 可失败 |
| PriorityBlockingQueue | 按比较器取，逻辑无界 | 同优先级不保证 FIFO，低优先级可能饥饿 |
| DelayQueue | 过期元素才能取，逻辑无界 | size 非零也可能 poll 为空 |
| ConcurrentLinkedQueue | 非阻塞链式队列 | 无内建容量背压，空轮询会消耗 CPU |

满时 add 抛异常，offer 立即给布尔值，put 可以一直等待，限时 offer 可让入口遵守预算。空时 remove 抛异常，poll 返回 null，take 等待，限时 poll 到期返回 null。peek 只观察，下一刻未必还能 remove 到同一元素。队列不允许 null，为空结果保留了清晰信号。

**练习。** 想让同一租户按提交顺序完成，选 FIFO 队列再开四个工作线程够吗？

不够。队首先被甲取走的慢题仍可能最后完成。先定义提交顺序的裁定点，再按租户路由到串行消费者，或每个键只允许一个活跃任务，完成后派发下一个。不同租户可并行，热租户要有自己的容量限制。若仅要求展示有序，也可以并行算完后按序号暂存，等缺口补齐再发布，但必须处理缺号失败与缓存上限。

<!--lab:jc-copy-->

## 11. 线程池 ThreadPoolExecutor 精读

### 11.1 先决定过载时谁付账

上午入口每秒送来 80 份答案，评测器每秒完成 100 份。中午活动开始，每秒到达 160 份，完成能力保持不变。忽略波动，十秒就积压 600 份。即使活动马上结束，恢复到每秒 80 份，净消化能力也只有每秒 20 份，要再过 30 秒才排清。队列能把短突发摊到未来，持续超载只会把拒绝改造成更晚发生的超时。

这组数是推演输入。判断自己系统能否承受时，先测单项任务保留多少内存、下游同时允许多少请求、调用者最多愿意等多久。排队时一个 Runnable 可能通过闭包保留完整请求体、用户会话和回调链。按每份独占 256 KiB 估算，600 份就是 150 MiB，还没算线程和其他对象。

Executor 只规定 execute 接收任务。ExecutorService 增加 submit、批量调用与关闭。AbstractExecutorService 提供把工作包装成 RunnableFuture 再交给 execute 的常用实现。ThreadPoolExecutor 管理工作线程、队列和接纳。理解这个分层，才能发现“被拒绝的对象”和“原始业务任务”为什么长得不同。

```java
var pool = new ThreadPoolExecutor(
    2, 4, 30, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(8),
    Thread.ofPlatform().name("judge-", 1).factory(),
    new ThreadPoolExecutor.AbortPolicy());
```

| 参数 | 对这里的解释 | 修改前先确认 |
|---|---|---|
| corePoolSize | 优先增至两个 worker | 默认按需创建，可预启动 |
| maximumPoolSize | 通常最多四个池内 worker | 排不进队时才走常规扩容路径 |
| keepAliveTime | 空闲回收等待 30 | 不是任务执行时限 |
| unit | 上一项的单位为秒 | 不要把毫秒配置直接套入 |
| workQueue | 缓冲八项，满时立即 offer 失败 | 队列是否保留大对象 |
| threadFactory | 平台线程，名称带序号 | 创建失败如何监控，退出策略如何设定 |
| handler | 接纳失败抛出拒绝异常 | 谁把异常翻译成业务状态 |

### 11.2 读 execute 时不要跳过第二次检查

查 [ThreadPoolExecutor 源码](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/ThreadPoolExecutor.java)，先沿 execute 跟到 addWorker，再看 runWorker 和 getTask。常见 OpenJDK 实现用 ctl 把运行状态和 worker 数编码在一个整数里。这样一次比较更新就能同时检验“还能不能建”和“目前有几个”。worker 数不是当前忙碌数，也不是队长。

```mermaid
flowchart TD
 A[提交] --> B{少于核心数}
 B -->|是| C{按核心限制创建}
 C -->|成功| X[首任务]
 C -->|失败| D{运行中且入队成功}
 B -->|否| D
 D -->|是| E{复查已关闭且能移除}
 E -->|是| R[拒绝]
 E -->|否| F{无工作线程}
 F -->|是| G[尝试补线程]
 F -->|否| H[已交接]
 D -->|否| I{按最大限制创建}
 I -->|成功| X
 I -->|失败| R
```

第一个分支只比较 worker 数与核心数。即使现有线程恰好空闲，仍可能新建。addWorker 内部还得确认池状态、数量和线程创建结果，不能把入口的一次快照当成承诺。

第二个分支调用的是 offer。标准有界队列满时直接返回 false，execute 不会自动改成 put。成功入队后有两场竞赛。其一，管理线程可能刚刚关闭池，能把该项移除就交给拒绝策略。如果移除失败，任务可能已被取走，贸然再执行一遍就重复了。其二，最后一名工作线程可能已经退出，若复查数量为零，就尝试创建没有首任务的工作线程去取队列。

第三个分支尝试在最大数量限制内直接带任务创建 worker。新 worker 先执行手里的 firstTask，然后才回到队列取活。这解释了一个违反直觉的现象，后到的任务可能绕过先前排队的任务。关闭后通常也会在状态检查中无法接收新首任务，最终归入拒绝处理。

<!--lab:jc-admit-->

#### 把关机准确插到 offer 返回之前

有人在故障记录中看到“已经入队”和“被拒绝”两条日志指向同一命令，判断统计一定重复。沿第二次检查往回看，你需要同时知道入队时刻和 execute 返回时刻。让队列在真正插入后暂停一下，管理线程就有充足时间改变池状态。第一轮没有 worker，第二轮预启动一个并等到任务亲口报告已执行。

```java
import java.util.concurrent.*;

class Recheck {
    static class Q extends ArrayBlockingQueue<Runnable> {
        final CountDownLatch in = new CountDownLatch(1);
        final CountDownLatch out = new CountDownLatch(1);
        Q() { super(1); }
        public boolean offer(Runnable r) {
            boolean ok = super.offer(r);
            if (!ok) throw new AssertionError();
            in.countDown();
            try { out.await(); }
            catch (InterruptedException e) { throw new AssertionError(e); }
            return true;
        }
    }
    static void trial(int core) throws Exception {
        var q = new Q();
        var ran = new CountDownLatch(1);
        var p = new ThreadPoolExecutor(core, 1, 1, TimeUnit.SECONDS, q);
        p.prestartAllCoreThreads();
        var caller = new FutureTask<>(() -> {
            try { p.execute(ran::countDown); return "accepted"; }
            catch (RejectedExecutionException e) { return "rejected"; }
        });
        new Thread(caller).start();
        try {
            if (!q.in.await(5, TimeUnit.SECONDS)) throw new AssertionError();
            if (core == 1 && !ran.await(5, TimeUnit.SECONDS))
                throw new AssertionError();
            p.shutdown();
            System.out.println("queued=" + q.size() + " returned=" + caller.isDone());
        } finally {
            q.out.countDown();
            p.shutdown();
        }
        System.out.println(caller.get() + " runs=" + (1 - ran.getCount()));
        if (!p.awaitTermination(5, TimeUnit.SECONDS)) throw new AssertionError();
    }
    public static void main(String[] args) throws Exception {
        trial(0);
        trial(1);
    }
}
```

把两个轮次叠在一张图里，沿每个参与者的竖线从上往下读。第二轮在关闭前多了一次确切的任务交接。

```mermaid
sequenceDiagram
    participant S as 提交者
    participant Q as 队列
    participant W as 工人
    participant M as 管理者
    S->>Q: 放入命令
    Q->>M: 报告已入队
    opt 仅第二轮
        Q->>W: 取出命令
        W->>M: 报告已运行
    end
    M->>M: 关闭接纳
    M->>S: 允许 offer 返回
    S->>Q: 尝试移除同一命令
```

先检查一个会让实验失效的位置。`super.offer` 已经返回，数组队列的内部锁已经释放，此后才暂停提交者。若改为持有队列内部锁时等放行，第二轮 worker 根本不能取走命令。再看 core=0，池刚构造且没有任何旧任务，提交时不能走小于核心数的分支。补建 worker 的动作还在 offer 返回之后。因此第一轮的命令一定还在队列。第二轮没有这项保证，所以显式等 ran。

| 轮次 | shutdown 后放行前 | 复查能否 remove | 调用者最终看见 |
|---|---|---|---|
| 0 | queued=1 returned=false | 能 | rejected runs=0 |
| 1 | queued=0 returned=false | 不能 | accepted runs=1 |

沿 [25 GA execute](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/ThreadPoolExecutor.java#L1292-L1330) 读一遍短路与。关闭后若成功移除才执行拒绝。第二轮移除失败，任务已经执行。换成 shutdownNow，移除失败还可能表示管理线程已将任务收进返回列表，不能根据 remove 的 false 独自反推任务运行过。再注意 `runs` 是从一次性门闩反推的“至少运行过一次”，若要审计重复执行，另用 AtomicInteger 在任务里逐次递增。

实际打点可以分三层。队列探针记 offer 成功次数，入口按处理器契约记正常返回或显式拒绝，工作代码再记启动次数。以这两轮为一个窗口，成功入队 2，正常返回 1，拒绝 1，启动 1。把成功入队数加拒绝数会得到三个请求，因为同一请求在两处都被计入。若换 CallerRuns，更要把由哪条线程进入任务记下来。

### 11.3 用四张工单锁定每个分支

```java
import java.util.concurrent.*;

class Saturation {
    public static void main(String[] args) throws Exception {
        var started = new CountDownLatch(2);
        var gate = new CountDownLatch(1);
        var p = new ThreadPoolExecutor(1, 2, 5, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(1),
            Thread.ofPlatform().name("judge-", 1).factory(),
            new ThreadPoolExecutor.AbortPolicy());
        Runnable hold = () -> {
            started.countDown();
            try { gate.await(); }
            catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        };
        try {
            p.execute(hold);                          // A
            Future<Integer> b = p.submit(() -> 2);    // B
            p.execute(hold);                          // C
            if (!started.await(5, TimeUnit.SECONDS)) throw new AssertionError();
            System.out.println(p.getPoolSize() + "/" + p.getQueue().size());
            System.out.println("B done=" + b.isDone());
            try {
                p.execute(() -> System.out.println("D"));
            } catch (RejectedExecutionException expected) {
                System.out.println("rejected");
            }
            p.setRejectedExecutionHandler(new ThreadPoolExecutor.DiscardPolicy());
            Future<Integer> lost = p.submit(() -> 5);
            try {
                lost.get(20, TimeUnit.MILLISECONDS);
            } catch (TimeoutException expected) {
                System.out.println("lost done=" + lost.isDone());
                lost.cancel(false);
            }
            gate.countDown();
            System.out.println(b.get());
        } finally {
            gate.countDown();
            p.shutdownNow();
        }
    }
}
```

在工作线程正常启动的环境里，预期依次看到 `2/1`、`B done=false`、rejected、`lost done=false` 和 2。这里的 20 毫秒用于限制实验等待，任务不完成由拒绝路径决定，机器快慢不会让那项丢失的任务突然跑起来。

| 到达 | 池内线程 | 队中任务 | 解释 |
|---|---|---|---|
| A | 1 | 空 | 直接作为第一个 worker 的首任务 |
| B | 1 | B | 达到核心数，入队成功 |
| C | 2 | B | 无法入队，第二个 worker 直接带走 C |
| D | 2 | B | 无法创建，拒绝处理器抛异常 |
| 第五项 | 2 | B | 包装好的 FutureTask 被处理器静默丢弃 |

如果换成无界 LinkedBlockingQueue，C 会排在 B 后面，只有 A 到达 started，实验守卫会超时。要做这个变体，先把 started 初值改成 1，调整后续预期并在等待排队结果前放行 A。换 SynchronousQueue 时没有缓冲位，B 可能成为第二名 worker 的首任务；它很快返回，C 能否当场交接取决于时序。为了固定分支，应让 B 也等待 gate。

### 11.4 拒绝策略其实是调用方协议

**AbortPolicy** 让调用点得到 RejectedExecutionException。submit 在 execute 抛错时不会正常返回 Future。Flights 中别的线程已经能订阅共享凭证，所以失败分支必须完成它并清表。若是同步入口，可以返回明确的过载结果，携带重试建议，并对重试做次数限制和随机退避。

**CallerRunsPolicy** 在尚未关闭时让提交线程自己 run。若入口单线程循环生产，干活时确实不能继续提交，产生反馈。但若一百个入口线程都代跑，池外还会多出一百个并发下游调用。更危险的是事件循环提交阻塞 RPC，整个连接组都跟着停。关闭后这项策略可直接丢弃，不能假定总会执行。代跑还改变 ThreadLocal 所在的线程。

**DiscardPolicy** 静默忽略。submit 先建立 FutureTask，execute 正常返回就会把它交给调用方。若没有任何人 run、cancel 或完成它，get 可以永远等待。只在允许丢失、没有等待者、且另有丢失统计的工作上考虑。

**DiscardOldestPolicy** 在运行时尝试移掉队头再重新提交。队头未必是业务上最旧的一项，优先队列可能恰好丢掉最重要的项。被踢掉的 Future 也需要终止。零容量队列没有可移除的缓冲项，持续饱和下重新提交可能反复进入拒绝处理。不要把自动重试理解成系统容量增加。

<!--lab:jc-reject-->

### 11.5 一个工作线程怎样活过多轮任务

runWorker 先取首任务，再循环调用 getTask。Worker 自身借助 AQS 的非重入互斥区分执行任务和空闲等候，方便 shutdown 针对空闲者发中断。任务执行前后还有 beforeExecute、afterExecute 扩展点，钩子抛异常也可能使工作线程提前结束。

execute 直接运行普通 Runnable，未捕获运行时异常通常沿工作线程栈抛出，线程可能异常退出，池根据状态和需求补人。submit 通常使用 FutureTask，任务异常保存在内部，外面 run 正常返回，afterExecute 的 Throwable 参数因而可能为 null。做统一观测时对已完成的 Future 取结果，单独识别 CancellationException 和 ExecutionException 的 cause；不要在工作线程里对任意未完成 Future 无界等待。

getTask 根据当前数量和 allowCoreThreadTimeOut 决定限时 poll 还是 take。超过核心数量的空闲线程可以超时退出，开启核心超时需要正的保活时间。池里没有一张永久贴在某个线程上的“核心员工证”，判断针对当下数量。线程工厂若一直返回 null，可能出现任务已入队却没有工作线程的情况，监控应覆盖队列最老年龄与实际完成增量。

| 常用工厂 | 隐含的积压位置 | 用之前的约束 |
|---|---|---|
| newFixedThreadPool | 固定 worker，近乎无界队列 | 上游已限任务数或任务集合很小 |
| newSingleThreadExecutor | 一个慢任务阻塞整条队伍 | 有串行需求且能限制积压 |
| newCachedThreadPool | 直接交接，最大线程数极大 | 入口有可靠并发界限，任务短 |
| newScheduledThreadPool | 延迟任务积压 | 控制注册数，审查取消后的移除 |

周期任务还要选语义。固定频率以计划时刻为基准，落后后可能紧接着再跑；固定延迟从上轮结束算起。同一个周期任务的连续执行不会彼此重叠，但一次未处理异常可抑制后续执行。定时扫表突然消失时，查 ScheduledFuture 的异常，不能只看线程还活不活。

### 11.6 关机时把每张凭证结清

```mermaid
stateDiagram-v2
 RUNNING --> SHUTDOWN: shutdown
 RUNNING --> STOP: shutdownNow
 SHUTDOWN --> STOP: shutdownNow
 SHUTDOWN --> TIDYING: 排空且无人
 STOP --> TIDYING: 无人
 TIDYING --> TERMINATED: 钩子完成
```

shutdown 停止接纳，继续处理已提交工作。shutdownNow 尝试中断活动任务并移出尚未启动的队列项。两者都不能保证某个忽略中断的远端操作立刻结束。awaitTermination 只负责等，返回 false 就是仍未证实终止。

```java
static void abandon(java.util.List<Runnable> drained) {
    for (Runnable r : drained) {
        if (r instanceof java.util.concurrent.Future<?> f) f.cancel(false);
        // 业务包装任务还需要根据自己的映射完成外部凭证
    }
}

static boolean stop(java.util.concurrent.ExecutorService p)
        throws InterruptedException {
    p.shutdown();
    try {
        if (p.awaitTermination(5, java.util.concurrent.TimeUnit.SECONDS))
            return true;
        abandon(p.shutdownNow());
        return p.awaitTermination(5, java.util.concurrent.TimeUnit.SECONDS);
    } catch (InterruptedException e) {
        abandon(p.shutdownNow());
        throw e;
    }
}
```

这是直接提交 FutureTask 时的最小骨架。Flights 投递的是 lambda，外部持有 CompletableFuture，取消队列项并不会自动完成那张凭证。应把键、所属代、结果和未启动回收方法装进可识别的命令对象，或维护登记表。关闭流程先封入口，再等生产者停止，回收未启动，给运行中任务截止时间，最后报告仍存活的任务。不要在池内任务中等待同一个池终止，它自己就是最后一道障碍。

**容量练习。** 核心 4，最大 8，队列 20，全部任务启动后都阻塞且无任务退出，顺序提交 29 项。哪项最先遭拒？若核心线程已全部预启动呢？

空池时 1 到 4 直接启动，5 到 24 排队，25 到 28 直接启动，第 29 项被拒。预启动时前几次提交先走队列，空闲线程能否及时取走取决于调度。如果生产者很快，队列可能在四个核心线程都没取到任务前就满了，拒绝可能更早出现。容量上限可以推导，瞬时接纳数量仍受交接时机影响。用门闩确认四个核心都拿到任务后再灌队列，才能恢复确定的测试条件。

更多边界可对照 [线程池参数与排队策略](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)。

<!--lab:jc-shutdown-->

## 12. ThreadLocal 与内存泄漏

### 12.1 让两位用户先后坐上同一把椅子

日志打印用户号时，有人不想把参数穿过六层方法，就用一个静态 ThreadLocal。单独测试每个请求都对，放进池里后，匿名请求却以管理员身份写日志。这个事故不需要两条线程同时执行。

```java
import java.util.concurrent.*;

class ContextLeak {
    static final ThreadLocal<String> user = new ThreadLocal<>();
    public static void main(String[] args) throws Exception {
        try (var p = Executors.newSingleThreadExecutor()) {
            p.submit(() -> user.set("admin")).get();
            user.remove();
            System.out.println(p.submit(user::get).get());
            p.submit(user::remove).get();
            System.out.println(p.submit(user::get).get());
        }
    }
}
```

输出 admin、null。第一次 remove 发生在主线程，只会清主线程那一份。工作线程完成任务后还要等下一份工作，直到让它自己执行 remove，旧身份才消失。这里用单工作线程固定复用关系，换大池以后可能几百次才撞到一次。

<!--lab:jc-local-->

### 12.2 沿强引用走到真正的保留者

```mermaid
flowchart LR
    %% narrow: TD
 P[存活线程] --> M[ThreadLocalMap]
 M --> E[Entry]
 E -.弱引用.-> K[ThreadLocal 键]
 E --> V[上下文值]
 V --> G[关联对象]
```

在常见 OpenJDK 实现里，ThreadLocal.get 先找当前线程，再找线程自己的映射。键用于定位槽位，碰撞时沿表探测。一个静态键可以被许多线程使用，每条线程找到自己表里的值。若 withInitial 返回同一个全局可变 HashMap，表项分开了，值依然共享，任何线程都可能改到别人的数据。

要把两类事故分开。

* 键是 static final，长期可达。值不会因为键被回收而失效。上例的身份串用属于这种情况，同一键反复 set 通常替换旧值，不意味着每次请求都会永久多留一个对象。
* 每次请求临时 new 一个键，离开方法后没有其他强引用指向它。GC 可能清掉弱键，Entry 到 value 仍然是强引用。后续部分 get、set、remove 路径会顺带清理过期槽，但没有固定回收期限。一个长期空闲线程恰恰可能长期不再触发表操作。

把值换成某插件的对象，引用链可能一路连到旧类加载器。排查堆时找 Thread 到 threadLocals 再到 Entry.value 的强引用路径，区分空键、活键和不断增长的值容器。调用 System.gc 既不能保证立刻收集，也不会自动切断强引用。参考 [ThreadLocal 实现](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/lang/ThreadLocal.java)。

<!--lab:jc-retain-->

#### 顺着一次探测解释“明明在用线程，旧对象怎么还在”

把 [25 GA 的 ThreadLocalMap](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/lang/ThreadLocal.java#L478-L533) 缩成一张假设的八槽表，只为演算线性探测。设三个键的理想索引恰好都是 6。依次插入 K1、K2、K3，实际位置是 6、7、0，1 为空。键 K2 失去外部强引用，某次 GC 清掉弱引用。此刻 7 号格的 Entry 还在，里面的 value 也在。

| 操作 | 访问槽位 | 能否顺路发现 7 |
|---|---|---|
| K1 反复命中 | 6 | 不能 |
| 查找 K3 | 6 → 7，进入清理路径 | 可以 |
| 查另一个理想位置为 3 且立即命中的键 | 3 | 不能 |

为什么不能遇到空键就把 7 号格直接置空返回？K3 的查找从 6 出发，遇见真正的空槽就能结束。若在 7 打洞而不整理后面这串，K3 明明在 0 却再也找不到。读 [expungeStaleEntry](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/lang/ThreadLocal.java#L656-L696)，先清 value 和槽，再沿后面连续的一段走到真正的空槽，顺便清其他失效项并为存活项重新找位置。这里 K3 重新从 6 试，落到刚腾出的 7。探测链决定了一次 get 是否经过垃圾，也决定清理工作可能落在哪一次请求上。

保留量先用数量级检查。64 个工作线程，每条持有一个独有的 2 MiB 缓冲区，满配是 128 MiB。若堆里测得 900 MiB 都由这组线程保留，不能只凭看到一个 static 键就收案。检查每个 value 是否间接挂住多份历史数据、是否存在许多不同的失效键、线程数是否包含旧池。反过来，若所有 value 指向同一份 2 MiB 字节数组，按引用条数乘就会高估 64 倍。做对照时先让队列排空，区分任务闭包仍持有的快照和线程表持有的旧值，再按实际对象身份去重。

### 12.3 异步边界的三次动作

在提交者捕获不可变快照，执行时安装，离开时恢复。为什么不总是 finally remove？考虑外层已有用户，内层临时切换审计身份，或 CallerRunsPolicy 让任务在入口线程代跑。清空内层时也会擦掉外层。

```java
import java.util.concurrent.*;

class ContextScope {
    record Context(String tenant, String trace) {}
    static final ThreadLocal<Context> local = new ThreadLocal<>();

    static void install(Context c) {
        if (c == null) local.remove();
        else local.set(c);
    }
    static Runnable wrap(Runnable action) {
        Context captured = local.get();
        return () -> {
            Context previous = local.get();
            try {
                install(captured);
                action.run();
            } finally {
                install(previous);
            }
        };
    }
    public static void main(String[] args) throws Exception {
        install(new Context("t7", "A"));
        Runnable r = wrap(() -> System.out.println(local.get().trace()));
        install(new Context("t8", "B"));
        try (var p = Executors.newSingleThreadExecutor()) {
            r.run();
            System.out.println(local.get().trace());
            p.submit(r).get();
            System.out.println(p.submit(local::get).get());
        } finally {
            local.remove();
        }
    }
}
```

依次得到 A、B、A、null。约定 null 代表未绑定，若业务要区分显式 null、无值和有初始值，需要额外表示。外层必须保证干净，包装器会忠实恢复既有污染。线程复用的最外层入口可建立并在 finally 清空自己的上下文，嵌套逻辑则恢复旧值。

捕获时机也会改变结果。预先包装好一个任务再让不同用户重复提交，会反复传播第一位用户。每次提交都应重新捕获。长队列会延长快照寿命，通常只带租户标识、追踪号和必要的截止时间，别把整个 HTTP 请求、连接或可变事务对象带过去。授权是否仍有效要在实际执行业务时按规则复核。

#### 跟踪三个线程身份，找出是谁采错了快照

网关提交查询时租户是 A，连接池回调线程正在处理 B，真正运行后续映射的是常驻线程 W。有人给 Executor 加了包装器，在 execute 入口捕获当前租户，测试已完成的凭证时一切正常。问题是 thenApplyAsync 在注册当时就一定调用 execute 吗？先画两条路径。

```text
已完成    A 登记映射 → A 调用 execute → W 运行映射
未完成    A 登记映射 → 暂存依赖
                      B 完成源阶段 → B 调用 execute → W 运行映射
```

若第二条路径出现，包装器能把 B 精确无误地送进 W。每个 finally 都做对了，业务依旧选错租户。下面把三个人的身份设成容易认出的字符串。W 上故意预放一个旧值，检验包装后既能看到正确请求又能恢复原现场。两个分支之间只改源阶段的完成时机。

```java
import java.util.concurrent.*;
import java.util.function.Function;

class Capture {
    static final ThreadLocal<String> who = new ThreadLocal<>();
    static void set(String s) {
        if (s == null) who.remove();
        else who.set(s);
    }
    static Runnable under(String value, Runnable action) {
        return () -> {
            String old = who.get();
            try { set(value); action.run(); }
            finally { set(old); }
        };
    }
    static Function<Integer, String> bind() {
        String owner = who.get();
        return value -> {
            String old = who.get();
            try {
                set(owner);
                if (value < 0) throw new IllegalArgumentException();
                return who.get() + value;
            } finally { set(old); }
        };
    }
    static void trial(boolean early, ExecutorService worker,
                      ExecutorService finisher) throws Exception {
        set("A");
        var root = new CompletableFuture<Integer>();
        if (early) root.complete(7);
        Executor wrapped = action -> worker.execute(under(who.get(), action));
        var late = root.thenApplyAsync(i -> who.get() + i, wrapped);
        var bound = root.thenApplyAsync(bind(), worker);
        if (!early) finisher.submit(under("B", () -> root.complete(7))).get();
        System.out.println(late.get() + "/" + bound.get() + "/"
            + worker.submit(who::get).get() + "/" + who.get());
    }
    public static void main(String[] args) throws Exception {
        try (var w = Executors.newSingleThreadExecutor();
             var f = Executors.newSingleThreadExecutor()) {
            w.submit(() -> who.set("W")).get();
            trial(true, w, f);
            trial(false, w, f);
            var bad = CompletableFuture.completedFuture(-1).thenApplyAsync(bind(), w);
            try { bad.join(); }
            catch (CompletionException e) {
                System.out.println(e.getCause().getClass().getSimpleName()
                    + "/" + w.submit(who::get).get());
            }
            w.submit(who::remove).get();
        } finally { who.remove(); }
    }
}
```

在 JDK 25 的普通 CompletableFuture 上，预期依次为 `A7/A7/W/A`、`B7/A7/W/A`、`IllegalArgumentException/W`。第一列是执行器收到工作时采集的上下文，第二列是用户登记映射时采集的上下文。第三列的 W 来自追加的一次独立探针。为什么不直接在 get 返回时宣布恢复完成？一个执行器包装的 Runnable 可能先让内部阶段完成，再执行外面的 finally。向同一单线程池提交探针并取回结果，确保前一个 Runnable 已经完整退栈。用两线程池做这个探针就失去针对性，可能抽到另一位工人。

再看 bind 后面的括号。`thenApplyAsync(bind(), worker)` 先在 A 的调用栈运行 bind，返回捕获了 owner 的函数。若重构成 `thenApplyAsync(i -> bind().apply(i), worker)`，真正执行 bind 的人变成 W，第二列会受 W 的历史污染。可在两行之间切换，给测试加 `if (!bound.get().equals("A7")) throw new AssertionError();`，验证改写确实被抓到。对照 [25 GA 的 uniApplyStage](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/CompletableFuture.java#L678-L715) 和 [postComplete](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/CompletableFuture.java#L513-L543)。这里选择没有其他完成竞争者的手动源，复杂图中不要依赖固定线程触发调度。

**把事故还原成一张日志表。** 如果只记 W 的名字，四次映射看起来没有差别。给每次注册分配 continuationId，再在三处记同一编号。下面是第二轮错误分支的示意记录，字段是脱敏代号。

| 编号 | 事件 | 当前上下文 | 应服务租户 | 结论 |
|---|---|---|---|---|
| 8 | register | A | A | 入口正确 |
| 8 | execute | B | A | 捕获点已经偏离 |
| 8 | route | B | A | 错误传到资源选择 |
| 8 | next probe | W | 无 | 原现场被恢复 |

若 register 和 execute 均为 A，route 却为 W，优先查执行时是否绕过包装、是否先取连接后安装。若 route 为 A 而数据库会话仍为 B，查连接复用和会话重置。若只有探针异常，查异常退出是否漏掉清理。这样可用首次偏离的位置缩小范围。正式请求即使采用绑定，也宜把资源路由所需的租户显式传给方法，避免把诊断字段当作授权依据。

### 12.4 为什么继承和请求传播是两回事

InheritableThreadLocal 默认在创建子线程时继承值，默认 childValue 可能只是复用对象引用。让固定池在 A 请求里首次创建线程，就可能继承 A。后来 B 使用同一 worker，根本没有第二次创建事件。若预先启动所有线程，它们又可能继承初始化线程的环境。给子线程一份可变对象的浅引用，还会引入真正的并发写冲突。

虚拟线程每任务一个时，线程结束后通常不再跨请求复用这张表，仍可能有海量同时存活的表。每个线程缓存一个大解析器的旧优化会改变内存预算。JDK 25 的 [Scoped Values](https://openjdk.org/jeps/506) 提供有词法范围的只读绑定，适合从入口传到下层调用。绑定只读不表示值对象不可变，也不要假定任意线程池都会自动传播。下面独立程序需要 JDK 25。

```java
class ScopedTrace {
    static final ScopedValue<String> TRACE = ScopedValue.newInstance();
    public static void main(String[] args) {
        ScopedValue.where(TRACE, "outer").run(() -> {
            ScopedValue.where(TRACE, "inner").run(
                () -> System.out.println(TRACE.get()));
            System.out.println(TRACE.get());
        });
        System.out.println(TRACE.isBound());
    }
}
```

输出 inner、outer、false。内层结束自动恢复，外层结束解绑。可见范围和调用栈一致时，省掉手写恢复逻辑。

**排错练习。** 日志里 trace 一直正确，异步写库偶尔用错租户。凭这一项能排除上下文问题吗？

不能。追踪组件可能单独包装了日志上下文，数据源路由读的是另一只 ThreadLocal。给提交、工作开始、取连接三处同时记录脱敏后的租户、任务代号与线程名，比较快照是否在正确边界安装。还要检查连接是否在切换上下文前已经从池中借出，以及归还时是否重置会话状态。线程局部变量只管理一条引用路径。

#### 让作用域穿过一次 fork，再换成普通提交

继续使用 ScopedTrace 中的 TRACE。若希望下层方法读到入口的词法绑定，先看调用树是否真的跟随入口。以下对照在 JDK 25 使用预览的 StructuredTaskScope，ScopedValue 本身在这一版已正式发布。编译运行沿用 `javac --enable-preview --release 25 ScopeTree.java` 和 `java --enable-preview ScopeTree`。

```java
import java.util.concurrent.*;

class ScopeTree {
    static final ScopedValue<String> trace = ScopedValue.newInstance();
    static String read() { return trace.orElse("none"); }
    public static void main(String[] args) throws Exception {
        try (var pool = Executors.newSingleThreadExecutor()) {
            System.out.println(pool.submit(ScopeTree::read).get());
            String result = ScopedValue.where(trace, "A").call(() -> {
                try (var scope = StructuredTaskScope.open()) {
                    var child = scope.fork(ScopeTree::read);
                    var foreign = pool.submit(ScopeTree::read);
                    scope.join();
                    return read() + "/" + child.get() + "/" + foreign.get();
                }
            });
            System.out.println(result);
            System.out.println(read());
        }
    }
}
```

第一行 none 还负责把池线程提前创建好。第二行 A/A/none，第三行 none。结构化作用域在绑定内部打开，子任务继承它捕获的绑定。复用池的任务没有拿到这条调用链上的绑定。若要让池中任务读到 A，先在入口把 `String snapshot = read();` 存好，再提交 `() -> ScopedValue.where(trace, snapshot).call(ScopeTree::read)`。下一次裸提交仍应是 none。绑定范围和任务执行范围需要明确接上。参见 [ScopedValue 的跨线程继承](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) 和 [JEP 505](https://openjdk.org/jeps/505)。

这项练习还可以倒过来用。若某个库偷偷创建普通线程或把工作转交到另一个池，它可能在第一次 read 时就得到 none。对授权必需的租户，缺失时应拒绝继续访问，别用上一次请求或公共管理员作默认身份。对纯诊断用的 trace，则可产生明确标识为新根的记录。两个字段即使用了同一种传播工具，缺失处理也可以完全不同。

## 13. 并发工具类

### 13.1 看清到底在等什么

判题服务从单题扩展到整场比赛。开始前需要等三份词典加载，每道题占一个外部执行槽，每轮排名要等各分片交卷，写日志时还想把装满的缓冲区交给另一个线程。四处都可以看到 await 或阻塞，真正要维护的状态却不一样。

| 场景 | 哪个事件能使线程继续 | 工具 | 状态能否重复使用 |
|---|---|---|---|
| 加载就绪 | 最后一次完成报告 | CountDownLatch | 归零后常开 |
| 一轮排名 | 本轮约定人数全部抵达 | CyclicBarrier | 正常过关进入新一代 |
| 访问沙箱 | 得到足够许可 | Semaphore | 归还后再用 |
| 双缓冲 | 另一方带着对象到达 | Exchanger | 配对后可再次交换 |
| 分片动态加入 | 当期注册者完成到达 | Phaser | 可跨多个阶段 |

选工具前先画缺席者。词典加载失败，也许应该报告完成并让主线程检查错误；排名少一块，则不能发布一份看似完整的榜单。如何处理失败决定了哪个信号有资格打开门。

### 13.2 结束计数不能当作成功计数

```java
import java.util.concurrent.*;

class Warmup {
    public static void main(String[] args) throws Exception {
        var done = new CountDownLatch(3);
        var errors = new ConcurrentLinkedQueue<Integer>();
        int[] rows = new int[3];
        try (var pool = Executors.newFixedThreadPool(2)) {
            for (int i = 0; i < rows.length; i++) {
                int slot = i;
                pool.execute(() -> {
                    try {
                        if (slot == 1) throw new IllegalArgumentException();
                        rows[slot] = slot + 10;
                    } catch (IllegalArgumentException ex) {
                        errors.add(slot);
                    } finally {
                        done.countDown();
                    }
                });
            }
            if (!done.await(5, TimeUnit.SECONDS)) throw new TimeoutException();
            System.out.println(java.util.Arrays.toString(rows));
            System.out.println("failed=" + errors);
        }
    }
}
```

正常调度下输出 [10, 0, 12] 和 failed=[1]。两名工人能处理三件，因为完成一件后可以去拿下一件。每个数组位置只有一个写者，最后经门闩交给主线程，没用原子数组。若大家都向同一个 ArrayList 追加，门闩只保障最后的交接，不能防止追加过程互相破坏。

把 countDown 从 finally 移到成功路径，主线程会因词典 1 的失败等到超时。反过来如果提交阶段就被拒绝，任务内部的 finally 根本到不了。用预先设好的总数时，拒绝方也要登记错误并代表未启动项扣一次计数。重复 countDown 不会把计数减成负数，却可能使另一个还没结束的任务被提前当成完成。计数器不核验报告人身份。

若只想等“最先返回的两个成功结果”，单个门闩不足以表达所有失败后已不可能成功的状态。可以用 ExecutorCompletionService 按完成顺序拿凭证，维护成功数和剩余数，成功数加剩余数不足目标时提前失败。完成顺序与提交顺序是两种有意不同的消费策略。

<!--lab:jc-latch-->

### 13.3 屏障把参与者留在现场

每轮两台分片各写一个数，最后抵达者执行汇总，然后所有人才能写下一轮。CyclicBarrier 的 barrier action 在放行之前执行，刚好保护这一轮读取。

```java
import java.util.concurrent.*;

class Rounds {
    public static void main(String[] args) throws Exception {
        int[] parts = new int[2];
        var barrier = new CyclicBarrier(2,
            () -> System.out.println(parts[0] + parts[1]));
        try (var pool = Executors.newFixedThreadPool(2)) {
            Callable<Void> left = () -> {
                for (int r = 1; r <= 2; r++) {
                    parts[0] = r;
                    barrier.await(5, TimeUnit.SECONDS);
                }
                return null;
            };
            Callable<Void> right = () -> {
                for (int r = 1; r <= 2; r++) {
                    parts[1] = 10 * r;
                    barrier.await(5, TimeUnit.SECONDS);
                }
                return null;
            };
            var a = pool.submit(left);
            var b = pool.submit(right);
            a.get();
            b.get();
        }
    }
}
```

预期按顺序输出 11、22。若把汇总放到 await 返回之后，指定其中一人负责求和，另一人可能已经把自己的位置改成第二轮数据。解决方式包括在屏障动作中计算、使用分代数组，或者多设一道“读完才重用”的屏障。

把池缩到一名工人。左任务停在第一轮，右任务排队，没人能把右边叫上来。超时时左方通常收到 TimeoutException，同代其他参与者可能收到 BrokenBarrierException。中断、超时、屏障动作失败都可能打破一代，别在 catch 中无条件 reset 然后假装旧成员都会准时到下一轮。先结束这一代任务再组织下一批更好推理。Phaser 能动态注册与 arriveAndDeregister，但注册了又悄悄退出仍会让其他人等不到。

<!--lab:jc-barrier-->

### 13.4 许可限制在途量，时间窗口限制速率

下游只允许四路并发，入口却有一百个工作线程。可以让许多任务先做本地准备，仅在真正调用下游时占用许可。

```java
static <T> T limited(java.util.concurrent.Semaphore seats,
                     java.util.concurrent.Callable<T> call) throws Exception {
    if (!seats.tryAcquire(50, java.util.concurrent.TimeUnit.MILLISECONDS))
        throw new java.util.concurrent.TimeoutException("no seat");
    try {
        return call.call();
    } finally {
        seats.release();
    }
}
```

这个方法假设 call 返回或抛出时，受限资源已经用完。若 call 只发起异步操作并返回 Future，finally 在网络请求还没结束时就归还了额度。应把归还挂到真正的底层完成信号，还要覆盖启动失败。若调用方给自己的等待视图加了超时，不能拿这个派生视图的完成当底层释放信号。

Semaphore 没有“只有持有者才能释放”的所有者检查，跨线程接力合法，重复 release 也可能把容量偷偷增大。要保持 `可用许可 + 已借未还 = 初始总量`，必须定义每次借用的唯一归还路径。无参数 tryAcquire 可以绕开公平等待，批量申请时还要考虑队首要四个、后面只要一个的取舍。

四个许可，每次占 10 毫秒，理想饱和时每秒约能完成 400 次；每次占 1 秒时只剩约 4 次。可见限制同时执行数无法保证“每秒最多 100 次”。如果下游同时规定每秒配额，用基于时间补充的令牌桶等速率控制，另配并发上限。多个副本各持四张本地票也不能自动共享全局四张票。

<!--lab:jc-permits-->

#### 队首需要三张票，柜台明明还有两张

一张长题要独占三台沙箱，短题只要一台。系统用公平 Semaphore，当前有两台空闲，长题已经排队。后到短题调用哪个入口，决定它能不能立即开工。为了不用等待时间猜队首是否到达，派生一个只用于观测的信号量，暴露受保护的队列快照。主线程在看到长题入队后才做两次试取。

```java
import java.util.concurrent.*;

class HeadOfLine {
    static class Seats extends Semaphore {
        Seats() { super(2, true); }
        boolean contains(Thread t) { return getQueuedThreads().contains(t); }
    }
    public static void main(String[] args) throws Exception {
        var s = new Seats();
        var job = new FutureTask<>(() -> {
            s.acquire(3);
            try { return s.availablePermits(); }
            finally { s.release(3); }
        });
        Thread head = new Thread(job);
        head.setDaemon(true);
        head.start();
        long start = System.nanoTime();
        while (!s.contains(head)) {
            if (System.nanoTime() - start > 5_000_000_000L)
                throw new AssertionError();
            Thread.yield();
        }
        boolean fair = s.tryAcquire(1, 0, TimeUnit.NANOSECONDS);
        if (fair) s.release();
        boolean fast = s.tryAcquire(1);
        if (fast) s.release();
        System.out.println(fair + "/" + fast + " left=" + s.availablePermits());
        s.release();
        System.out.println("inside=" + job.get(5, TimeUnit.SECONDS)
            + " end=" + s.availablePermits());
    }
}
```

正常输出 `false/true left=2` 和 `inside=0 end=3`。把构造时的 2 理解成三台设备里还有一台被管理者占着，最后的单次 release 表示那台设备上线。公平的限时试取即便传零也会看已有等待者。无等待重载允许插队，能拿一张，实验立刻归还它。对照 [Semaphore 的公平性说明](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html) 与 [25 GA 的 FairSync](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/Semaphore.java#L238-L264)。初始许可并非不可突破的容量字段，若管理员再错误上线一次，余额还会增加。

算一笔调度账。第三台还要 40 ms 才能归还，短题严格占一台 10 ms。不允许绕过时，前两台最多闲置 80 台毫秒。若能精准安排两路短题各连续四份，到第 40 ms 正好都空，理论上可多做八份。改成每份 11 ms，连续四份要到第 44 ms 才能交还。若按“只要有空就取”的策略在第 44 ms 又立即派发，长题的起点还会继续后移。公平策略保护等待次序，无限插队则可能使大请求一直攒不够。业务可给短题有限的旁路预算，或为大任务预留固定时段，并同时观察设备空闲时间和大任务最老等待年龄。

### 13.5 两个人交换对象意味着交换使用权

```java
import java.util.concurrent.*;

class Swap {
    public static void main(String[] args) throws Exception {
        var x = new Exchanger<StringBuilder>();
        try (var p = Executors.newFixedThreadPool(2)) {
            var writer = p.submit(() ->
                x.exchange(new StringBuilder("42"), 5, TimeUnit.SECONDS).length());
            var reader = p.submit(() ->
                x.exchange(new StringBuilder(), 5, TimeUnit.SECONDS).toString());
            System.out.println(writer.get());
            System.out.println(reader.get());
        }
    }
}
```

得到 0 和 42。双方交换引用，没复制内容。写者拿到空缓冲后继续填，读者处理刚收到的满缓冲。若写者仍持有旧引用并继续 append，StringBuilder 仍会被并发修改。交换协议要求交出后停止访问。多于两名参与者时不能把任意配对当作固定路由。

**综合练习。** 四个分片共用两个许可，每个分片在持有许可时 await 同一个四人屏障。把工作线程从四个加到四十个可以救活吗？

不能。到场的两人各占一张票并等待第三、第四人，后两人连票都拿不到。增加线程没有增加许可。先在许可范围内完成外部访问，把结果保存到独占位置并归还票，再去屏障。若屏障动作本身还要访问下游，要重新计算所需的资源顺序。下一章把这种“等齐后继续”的逻辑变成依赖关系，让工作线程有机会去干别的事。

## 14. CompletableFuture 与异步编程

### 14.1 凭证有结局，计算有生存期

Future.get 把结果带回调用者，但调用者在此期间不能继续当前流程。限时 get 到点抛 TimeoutException，仅结束本次等待。任务以后仍能正常完成，可以再次 get。任务自己抛异常时 get 抛 ExecutionException，取消则可能直接抛 CancellationException。等待线程被中断是第四种情况，别把所有异常都翻译成“判题失败”。

```java
import java.util.concurrent.*;

class Patience {
    public static void main(String[] args) throws Exception {
        var gate = new CountDownLatch(1);
        var entered = new CountDownLatch(1);
        var exited = new CountDownLatch(1);
        try (var pool = Executors.newSingleThreadExecutor()) {
            Future<Integer> f = pool.submit(() -> {
                try {
                    entered.countDown();
                    gate.await();
                    return 42;
                } finally {
                    exited.countDown();
                }
            });
            try {
                entered.await();
                try {
                    f.get(10, TimeUnit.MILLISECONDS);
                } catch (TimeoutException e) {
                    System.out.println("timeout done=" + f.isDone());
                }
                System.out.println("cancel=" + f.cancel(false));
                System.out.println("done=" + f.isDone());
                System.out.println("exited=" + (exited.getCount() == 0));
            } finally {
                gate.countDown();
            }
            exited.await();
        }
    }
}
```

在上述标准线程池的 FutureTask 实现中，输出 timeout done=false、cancel=true、done=true、exited=false。任务已开始但还没写入最终结果，cancel(false) 能将凭证转为取消状态，同时不去中断执行线程。gate 打开后业务仍会走到 return，结果无法再交付给这个 Future。换 cancel(true) 会尝试中断正在等待的线程，exited 的采样就取决于调度。其他 Future 实现对运行中取消的支持要看具体契约。

从这里开始画两条时间线。上面是等待者能看见的完成，下面是实际占用资源的工作。拿上面一条结束的时间去统计下面一条的服务时间，会在大量取消时把系统误判成突然变快。

### 14.2 用结果类型来推导依赖图

一次请求先解析题号。规则查询和历史成绩查询互不依赖，可以同时发出；规则返回后才知道用哪个评测器；新成绩与历史成绩都到齐后取最大值。把每一步写成“输入类型 → 输出类型”。

```mermaid
flowchart LR
    %% narrow: TD
 K[题号] --> R[读规则]
 K --> H[查历史]
 R --> J[评测]
 J --> C[合并]
 H --> C
 C --> O[响应]
```

```java
import java.util.concurrent.*;

class Pipeline {
    static CompletableFuture<Integer> judge(int weight, Executor cpu) {
        return CompletableFuture.supplyAsync(() -> weight * 20, cpu);
    }

    public static void main(String[] args) throws Exception {
        try (var io = Executors.newFixedThreadPool(2);
             var cpu = Executors.newFixedThreadPool(1)) {
            var rule = CompletableFuture.supplyAsync(() -> "4", io);
            var history = CompletableFuture.supplyAsync(() -> 75, io);
            var score = rule.thenApply(Integer::parseInt)
                            .thenCompose(w -> judge(w, cpu));
            var best = score.thenCombine(history, Math::max);
            var observed = best.whenComplete((v, ex) ->
                System.out.println(ex == null ? "best=" + v : "failed"));
            System.out.println(observed.get(5, TimeUnit.SECONDS));
        }
    }
}
```

输出 best=80、80。主线程等 observed，所以第一行发生在第二行之前。若改等 best，旁边的观察回调可能还没结束。thenApply 把 String 映成 Integer。若对 judge 再用 thenApply，拿到的是 `CompletableFuture<CompletableFuture<Integer>>`，外层完成只说明已取得内层凭证。thenCompose 接受返回阶段的函数，把下一段接到内层真正的结果。thenCombine 对两个已启动的分支做汇合，不会自动替你启动写在另一个尚未执行的回调里的工作。

非 Async 版本的动作可能由完成前一阶段的线程执行，也可能在登记依赖时由当前线程直接运行。例如对 completedFuture 追加耗时的 thenApply，调用方甚至要等变换算完才能拿到返回阶段。没有业务理由时把非异步回调保持短小。需要切换执行器就明确传入 thenApplyAsync 等方法；给 supplyAsync 指定过池，并不意味着后续无参 Async 方法继承它。

在 Java 21 的普通 CompletableFuture 上，默认异步执行设施通常是 ForkJoinPool.commonPool，公共池并行度不足二时文档另有新建线程的后备行为。自定义子类和其他 JDK 版本要看相应契约。阻塞下游不要无意挤占无关模块共用的执行资源。参见 [Java 21 CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)。

**版本核对。** 在 [25 GA 的 CompletableFuture](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/CompletableFuture.java#L474-L479) 搜索 ASYNC_POOL，初始化调用的是 [ForkJoinPool.asyncCommonPool](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/ForkJoinPool.java#L3120-L3136)。对照 [21 GA 的默认池选择](https://github.com/openjdk/jdk/blob/jdk-21-ga/src/java.base/share/classes/java/util/concurrent/CompletableFuture.java)，不要把旧版低并行度时每任务新线程的分支照抄进新版容量估算。需要隔离时给各条涉及阻塞的边传入明确的执行器，并把执行器关闭时机安排到最后一条可能派发的边之后。

<!--lab:jc-future-->

### 14.3 异常如何绕过后续节点

把上例字符串改成 "bad"。parseInt 失败后，judge 不会运行，history 已经启动，不能由失败反推出它自动停了。combine 的正常合并函数不会收到合法的两份输入。whenComplete 会看到异常，若它只记录日志，返回阶段通常仍异常完成。get 包装成 ExecutionException，join 对一般异常完成则抛未检查的 CompletionException。两者都要沿 cause 找业务根因，取消还需单独处理。

| 想做的事情 | 方法 | 对后续阶段的影响 |
|---|---|---|
| 成功后变换 | thenApply | 失败沿链传播 |
| 只在失败时恢复 | exceptionally | 返回替代值后下游看到正常结果 |
| 成败都变成新类型 | handle | 返回值定义下一阶段结果 |
| 只想记录指标 | whenComplete | 动作正常返回时保留原结局 |
| 失败后改走异步备用源 | exceptionallyCompose | 拼接备用阶段 |

若观察回调自己抛错，原来正常的阶段也可能在派生阶段变成失败。原阶段已经失败时，whenComplete 的原异常优先。不要让写日志的故障反过来篡改业务。用 exceptionally 返回 0 给历史成绩降级也需要业务授权，“尚无历史”和“存储不可用”可能导致完全不同的排名处理。

allOf 返回的是 Void 阶段，要从各输入中取实际值；等所有输入完成才完成，其中一个异常并不保证立刻失败返回。anyOf 以某个率先完成的结局推进，失败也可能先到，不能实现“第一个成功”。空的 allOf 已完成，空的 anyOf 没有任何输入能触发它。批量调用还得考虑创建一万份 Future 的瞬间，allOf 自身不限制并发。

```java
import java.util.concurrent.*;
import java.util.List;

class Collect {
    record Outcome(Integer value, boolean failed) {}
    public static void main(String[] args) {
        var inputs = List.of(CompletableFuture.completedFuture(42),
            CompletableFuture.<Integer>failedFuture(new IllegalStateException()));
        var safe = inputs.stream()
            .map(f -> f.handle((v, e) -> new Outcome(v, e != null)))
            .toList();
        CompletableFuture.allOf(safe.toArray(CompletableFuture[]::new)).join();
        System.out.println(safe.stream().map(CompletableFuture::join).toList());
    }
}
```

结果按输入顺序包含 (42, false) 和 (null, true)。先把每项失败转换成数据，再等待全部，就不会因为一次异常丢掉其他成功值。真实程序可保留错误码和任务键，区分取消、超时和业务失败。若在 allOf 后才尝试正常 thenApply 收集部分结果，异常路径根本进不去。

<!--lab:jc-recover-->

#### 异常沿哪一条边传播

把“评测出错，写日志也出错”拆成三个对象。原始分数 root，接上审计动作得到 audit，从原始分数另接一个页面变换得到 page。评审时经常有人在 audit 上加降级，然后认为 page 也能拿到降级值。画出登记时每个方法点号左边的对象就能排除这个误读。

```text
             ┌→ audit  → shown
root  ───────┤
             └→ page
```

每条边只把自己的输入变成自己的输出。给 root 两种结局，给审计动作两种结局，先不放任何线程进去。我们故意让审计在输入失败时也可能失败，看哪个异常最终能从 join 拿到。为了方便读表，这里只对 CompletionException 解一层，错误对象使用短消息标识。

```java
import java.util.concurrent.*;

class Branches {
    static String read(CompletableFuture<?> f) {
        try { return String.valueOf(f.join()); }
        catch (CancellationException x) { return "direct-cancel"; }
        catch (CompletionException x) {
            Throwable c = x.getCause();
            return c instanceof CancellationException ? "via-cancel" : c.getMessage();
        }
    }
    static void trial(boolean badInput, boolean badAudit) {
        var root = new CompletableFuture<Integer>();
        var audit = root.whenComplete((v, e) -> {
            if (badAudit) throw new IllegalStateException("log");
        });
        var shown = audit.exceptionally(e -> -1);
        var page = root.thenApply(i -> i + 1);
        if (badInput) root.completeExceptionally(new IllegalArgumentException("rule"));
        else root.complete(7);
        System.out.printf("%s %s %s %s%n", read(root), read(audit),
            read(shown), read(page));
    }
    public static void main(String[] args) {
        trial(false, false);
        trial(false, true);
        trial(true, false);
        trial(true, true);
        var x = new CompletableFuture<Integer>();
        var y = x.thenApply(i -> i + 1);
        x.cancel(false);
        System.out.println(read(x) + "/" + read(y));
        System.out.println(x.isCancelled() + "/" + y.isCancelled());
    }
}
```

| 输入和审计 | root | audit | shown | page |
|---|---|---|---|---|
| 都成功 | 7 | 7 | 7 | 8 |
| 仅审计失败 | 7 | log | -1 | 8 |
| 仅规则失败 | rule | rule | -1 | rule |
| 都失败 | rule | rule | -1 | rule |

第二行揭示了一个产品决定。业务若要求审计成功才能显示分数，page 接错了上游，应接在 audit 之后。若只想记录指标，页面可以继续从 root 派生，但必须给审计失败单独安排可观测的出口。第三行和第四行的表完全相同，因为 [CompletionStage.whenComplete](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html#whenComplete(java.util.function.BiConsumer)) 在双重异常时优先保留上游异常。单靠主错误码无法统计审计自身的故障。

到 [25 GA 的 uniWhenComplete](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/CompletableFuture.java#L869-L898) 里找 x。它初始为 null，输入若为异常结局就取得原异常，随后才调用观察函数。观察又抛出不同的异常时，这份实现会尝试把它加入原异常的 suppressed 列表。用普通 IllegalArgumentException 做本例时，可在第四轮结束后检查原错误对象的 `getSuppressed().length`。注意这里可能直接改变同一 Throwable 的附加信息，两个分支的阶段结局各自独立，携带的对象却并未复制。不要依赖所有实现、所有异常类型都保留这条附加信息。真正重要的审计故障要在审计动作内部明确记录。

最后两行在标准实现为 `direct-cancel/via-cancel` 和 `true/false`。源直接取消，依赖未执行正常函数，收到以 CancellationException 为原因的异常完成。若监控只检查末端 isCancelled，父级取消会流入普通错误桶。若又给末端挂一个无条件 exceptionally，这些样本甚至可能全进成功桶。可先按阶段记录“此节点是否直接取消”，再在异常路径沿已知的 CompletionException、ExecutionException 包装向里查。遇到业务异常就保留它及原链，别把任意 cause 一路剥到底丢掉外层业务语义。对照 [CompletableFuture.cancel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html#cancel(boolean))。

#### 双路查分，只要第一个成功

两处镜像都能提供历史成绩。主源先失败时，仍希望备用源有机会。备用源也失败时，需要把两份失败都留下。先写出两条判据。见到任一成功，就能确定最终成功。只见到一份失败，既不能给默认分也不能宣告总失败。一般化到 N 路，失败计数到 N 才能判负。这里输入是已发出的有限集合，允许正常返回 null，空集合立刻拒绝。

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

class FirstGood {
    static <T> CompletableFuture<T> pick(List<CompletableFuture<T>> inputs) {
        var sources = List.copyOf(inputs);
        if (sources.isEmpty()) throw new IllegalArgumentException("empty");
        var answer = new CompletableFuture<T>();
        var left = new AtomicInteger(sources.size());
        Throwable[] errors = new Throwable[sources.size()];
        for (int i = 0; i < sources.size(); i++) {
            int slot = i;
            sources.get(i).whenComplete((value, error) -> {
                if (error == null) {
                    answer.complete(value);
                } else {
                    errors[slot] = error;
                    if (left.decrementAndGet() == 0) {
                        var all = new IllegalStateException("no source");
                        for (Throwable e : errors) all.addSuppressed(e);
                        answer.completeExceptionally(all);
                    }
                }
            });
        }
        return answer;
    }
    public static void main(String[] args) {
        var a = new CompletableFuture<Integer>();
        var b = new CompletableFuture<Integer>();
        var race = CompletableFuture.anyOf(a, b);
        var best = pick(List.of(a, b));
        a.completeExceptionally(new IllegalArgumentException("A"));
        System.out.println(race.isCompletedExceptionally() + "/" + best.isDone());
        b.complete(82);
        System.out.println(best.join());
        var c = CompletableFuture.<Integer>failedFuture(new IllegalStateException("C"));
        try { pick(List.of(c, a)).join(); }
        catch (CompletionException ex) {
            for (var e : ex.getCause().getSuppressed())
                System.out.println(e.getMessage());
        }
    }
}
```

结果为 `true/false`、82、C、A。最后一次调用的 A 早已失败，为什么打印 C 在 A 前？每个输入有自己的槽，汇总固定按列表次序。即使调用 pick 时所有阶段都已结束，也没有从回调顺序推回历史完成时间。所谓第一个成功，这里精确定义为**第一个成功完成 answer 的回调**。两个同时成功时无法承诺哪个镜像更早在远端算完。若必须按版本新旧选取，就要等待足够的信息再裁决。

为什么没有用线程安全列表？第 i 个回调独占写 errors[i]，写完才对同一个 AtomicInteger 做一次递减。按 [AtomicInteger.decrementAndGet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html#decrementAndGet()) 指向的原子读改写语义，各次递减前的写经同一计数器传给后面的递减者。最后看到 0 的线程可以读所有槽。若把写槽放到递减之后，甲把 2 减到 1 后停住，乙减到 0 汇总时就可能向 addSuppressed 传入 null，触发异常。这里 whenComplete 的返回阶段又没有被保留，answer 可能悬空。这个变体只在带限时 get 的测试中试验。

还有三个边界。第一，left 只在失败时减少，准确含义是“还没有报告失败的输入数”，成功后不再用它推算仍在运行的请求。第二，输入取消在这个策略中算一路不可用；若取消表示整次用户操作作废，应该另有上层信号。第三，获胜不会摘掉挂在其他输入上的回调，某一路永久不结束时可能继续持有共享结果和错误数组。每个镜像仍需自己的资源期限。此处把可写 answer 交给测试驱动，作为共享服务对外暴露时要像 Flights 那样限制调用者权限。

### 14.4 两个调用方不能共用一只超时钟

Flights 中甲只愿等 20 毫秒，乙愿等一秒。对共享 CompletableFuture 直接调用 orTimeout 会修改并返回同一个对象。甲的短超时可能提前让乙也失败。completeOnTimeout 同样修改接收者，只是改成正常默认值。

```java
import java.util.concurrent.*;

class SeparateWait {
    public static void main(String[] args) {
        var shared = new CompletableFuture<Integer>();
        var a = shared.copy().orTimeout(20, TimeUnit.MILLISECONDS);
        var b = shared.copy();
        try {
            a.join();
        } catch (CompletionException e) {
            System.out.println(e.getCause().getClass().getSimpleName());
        }
        System.out.println(shared.isDone());
        shared.complete(42);
        System.out.println(b.join());
    }
}
```

依次是 TimeoutException、false、42。底层任务由服务所有，甲的派生阶段有自己的结局。CompletableFuture.cancel 的 mayInterruptIfRunning 参数不用于控制底层计算。若服务真要终止远程工作，必须保留能发出中断或取消的实际任务句柄，向客户端传递期限，并让下游支持取消或幂等收尾。

把 200 毫秒拆成排队、查规则、计算、写回，每层都从头给 200 毫秒，会把总预算放大。进程内以同一个单调时钟的起点和总时长计算剩余值，剩余非正就不再派发。跨进程不要直接传本机 nanoTime 读数，传协议规定的期限或剩余时长并处理传输消耗。

### 14.5 把计算拆给工作窃取池

前面是异步依赖。另一类问题是已拿到一大批本地结果，想把独立计算拆小。ForkJoinPool 的 worker 通常有本地双端队列，默认模式倾向先处理自己最近推入的子任务，空闲者从另一端窃取较早的工作。较早的工作往往还代表一大片子树，偷一次就可能分摊很多计算。

```java
import java.util.concurrent.*;

class Sum extends RecursiveTask<Long> {
    final int lo, hi;
    Sum(int lo, int hi) { this.lo = lo; this.hi = hi; }
    protected Long compute() {
        if (hi - lo <= 256) {
            long s = 0;
            for (int i = lo; i < hi; i++) s += i;
            return s;
        }
        int mid = lo + (hi - lo) / 2;
        var left = new Sum(lo, mid);
        left.fork();
        long right = new Sum(mid, hi).compute();
        return right + left.join();
    }
    public static void main(String[] args) {
        try (var pool = new ForkJoinPool(2)) {
            System.out.println(pool.invoke(new Sum(1, 10001)));
        }
    }
}
```

区间左闭右开，结果 50005000。只 fork 一边，当前线程自己计算另一边。阈值太小，装箱、分配、入队和合并开销可能压倒加法。这个例子用等差数列方便校验，不代表并行会快过公式或顺序循环。池能在部分 join 路径帮助推进其他工作，却无法推断所有外部阻塞依赖。ManagedBlocker 可向池声明某些阻塞，仍需控制外部并发。

**链路练习。** 两个任务都在同一个单线程固定池里。甲在池内 submit 乙然后 join 乙的 CompletableFuture，乙负责完成它。为什么 thenCompose 有可能救场？

甲必须先从当前 Runnable 返回，唯一的 worker 才能执行乙。把甲改成返回乙的阶段，并让外部用 thenCompose 连接后续，甲不再占住线程等结果。若在返回前仍先调用 join，或在同一个 worker 的外层又做一次同步等待，换了 API 名字也没有拆掉依赖环。

<!--lab:jc-steal-->

## 15. 死锁、活锁与饥饿

### 15.1 一张没有 CPU 热点的故障单

评测成功后要把预留额度转为已使用，同时把任务改为完成。结算代码先锁账户再锁任务；撤销代码从任务页面出发，先锁任务再退额度。两条路径单独跑完全正常，压测时偶尔出现两名工作线程再也没有完成记录。

| 时刻 | 结算线程 A | 撤销线程 B |
|---|---|---|
| 1 | 获得账户锁 | |
| 2 | | 获得任务锁 |
| 3 | 等任务锁，仍持账户锁 | |
| 4 | | 等账户锁，仍持任务锁 |

```mermaid
flowchart LR
    %% narrow: TD
 A[结算] -->|等待| J[任务锁]
 J -->|持有者| B[撤销]
 B -->|等待| M[账户锁]
 M -->|持有者| A
```

沿箭头从一个线程走回自己。资源独占、持有并等待、不能由外界随意剥夺、形成环路，四个条件都具备。在这组单实例锁上，如果没有超时、中断退出或别的解除路径，这就是死锁。若资源节点代表有许多份许可的池，还要看有没有别的持有者能归还，单凭一条图上的环就下结论可能太早。

### 15.2 让程序自己出具证据

用两把 ReentrantLock 做可中断的第二次获取，让检测者在取证后能够收尾。两个线程各拿一把锁才允许继续，消除靠 sleep 猜交错的偶然性。请在独立 Java 进程中运行。

```java
import java.lang.management.*;
import java.util.concurrent.*;
import java.util.concurrent.locks.*;

class Cycle {
    static final CountDownLatch both = new CountDownLatch(2);

    static void work(ReentrantLock first, ReentrantLock second) {
        first.lock();
        try {
            both.countDown();
            both.await();
            second.lockInterruptibly();
            try {
                // 若另一方已退出，可能在清理阶段进入这里
            } finally {
                second.unlock();
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } finally {
            first.unlock();
        }
    }

    public static void main(String[] args) throws Exception {
        var bean = ManagementFactory.getThreadMXBean();
        if (!bean.isSynchronizerUsageSupported()) {
            System.out.println("unsupported");
            return;
        }
        var account = new ReentrantLock();
        var job = new ReentrantLock();
        var a = new Thread(() -> work(account, job), "settle");
        var b = new Thread(() -> work(job, account), "cancel");
        a.start();
        b.start();
        try {
            if (!both.await(5, TimeUnit.SECONDS)) throw new AssertionError();
            long start = System.nanoTime();
            long[] ids;
            while ((ids = bean.findDeadlockedThreads()) == null) {
                if (System.nanoTime() - start > 5_000_000_000L)
                    throw new AssertionError("no cycle observed");
                Thread.sleep(10);
            }
            for (var t : bean.getThreadInfo(ids, 12))
                System.out.println(t.getThreadName() + " waits for "
                    + t.getLockOwnerName() + " " + t.getThreadState());
        } finally {
            a.interrupt();
            b.interrupt();
            a.join();
            b.join();
        }
    }
}
```

在支持相应监控的 HotSpot 上，通常看见 settle waits for cancel WAITING 和反向的一行，顺序可变。检测到循环的瞬间和采样线程状态的瞬间可能不同，核心证据是相反的所有者关系。finally 中先发出两次中断再 join。某个线程可能刚好拿到另一方释放的锁，因而必须保留正常获得后的解锁。

findMonitorDeadlockedThreads 只查对象监视器，findDeadlockedThreads 还可查可拥有同步器。标准 [ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html) 的线程监控面向平台线程。没有返回环，不代表程序一定能前进。尤其别把例子里的第二把锁简单改成 synchronized 后指望 interrupt 依旧能解围。

### 15.3 从一次线程转储还原等待图

对有诊断权限的目标 JVM，在相应运行环境执行以下命令。先用进程命令行核对实例，容器内外的 PID 可能不一样。1234 是占位值。

```text
jcmd -l
jcmd 1234 Thread.print -l
jstack -l 1234
```

先选一组同名业务线程。监视器竞争常出现 waiting to lock 与 locked，按对象标识在同一份转储里配对。AQS 路径看 parking to wait for、ReentrantLock 的同步器对象以及 Locked ownable synchronizers 区段。不要因两处都写 ReentrantLock 就认为是同一实例，也不要把不同时间转储里的内存地址当作永久业务编号。

```text
示意，省略运行时帧
settle   等待 JobLock      持有 AccountLock    settleResult
cancel   等待 AccountLock  持有 JobLock        cancelJob
audit    等待 AccountLock  无                  readBalance
```

audit 受影响却没有在环上。把所有等待者都算成根因会使修复范围失控。隔一段时间再取几份样本，与完成数、池队长、下游连接占用对齐。若同一持有人一直在 socket read，其他人排在它后面，没有反向边，优先怀疑慢 I/O 拖长持锁。若线程都停在 Future.get，而对应生产者还在同一池队列里，需要把 worker 槽位也当成资源节点。

<!--lab:jc-cycle-->

#### 检测器没有找到环，再把能运行代码的位置补上

下面是一次可以在纸上逐行复核的池内等待事故。设 core=max=2，FIFO 缓冲为 4，默认显式拒绝。两个父任务 P1、P2 先各占一名工人，互相确认已经启动，再各自派发两份子题。每个父任务按提交次序等待自己的子题。给任务和工人分开编号，下面按事件先后列一份示意日志。时间是同一进程的相对毫秒值。

```text
t=00 worker=w1 job=P1 event=start
t=01 worker=w2 job=P2 event=start
t=02 worker=w1 job=A  parent=P1 event=enqueue
t=03 worker=w2 job=C  parent=P2 event=enqueue
t=04 worker=w1 job=B  parent=P1 event=enqueue
t=05 worker=w2 job=D  parent=P2 event=enqueue
t=06 worker=w1 job=P1 event=wait target=A
t=07 worker=w2 job=P2 event=wait target=C
t=50 pool=judge workers=2 active=2 queued=4 completed=0 rejected=0
t=90 pool=judge workers=2 active=2 queued=4 completed=0 rejected=0
```

第一步，从 enqueue 减去 start，列出尚未启动的子题。按日志顺序是 A、C、B、D。第二步，从 start 减去父任务结束，列出被占的工人。两名都在。第三步，把每次 wait 连到真正负责产出结果的任务，最后再问它要靠谁运行。

```mermaid
flowchart LR
    P1[父任务一] -->|等结果| A[子题 A]
    P2[父任务二] -->|等结果| C[子题 C]
    A -->|需要一名| W[可用工人]
    C -->|需要一名| W
    W -->|被占用| P1
    W -->|被占用| P2
```

图中 W 有两份资源，因此单走左半圈还不足以判死。若 P2 可以独立完成，它归还的工人就能跑 A。现在右半边也在等，所有可能释放 W 的人都依赖 W 上的新工作。再确认没有限时退出、外部帮助执行、备用池或其他生产者，就能确定在既定协议下不能继续。B、D 虽然也堵在队列中，却不需要画进最小证据图。普通 Future 等待不会给 JVM 一条“这个结果必须由队列里的 A 产生”的可拥有锁边，因而 [ThreadMXBean.findDeadlockedThreads](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html#findDeadlockedThreads()) 查不到这些业务依赖。

**加一名工人做反事实检验。** 若只把 maximum 从 2 改成 3，四项仍全部进入容量 4 的队列，没有一次 offer 失败，额外工人不会因这四项自动出生。若在这份现场把 core 提到 3 并确保第三名工人启动，它可以先取 A，P1 接下来等 B。第三人再取 C，P2 转去等 D，最后 B、D 也能完成。推演假定子题都能独立完成，不再继续派发下一层。临时多给一个位置能解释为何现场松动，不能证明下一次来了三个父任务仍安全。

再试一个经常在现场产生错觉的改动。把队列缩成 2，最大仍为 2，拒绝策略改为 CallerRuns。按上面的到达顺序，A、C 在队列里，B、D 被两位父任务亲自跑完。两人随后分别等 A、C，环仍然存在。此时完成的子任务增加了两项，控制台一度有活动，但最关键的两份结果没有生产者。若把入队顺序换成 B、D 先入队，A、C 代跑，父任务也只会在下一次 get 时停住。增加一段忙碌不等于解除依赖。

**把一次等待改成一次交接。** 父任务拿到两个阶段之后，构造组合阶段，登记后续处理，随即从当前 Runnable 返回。此时结束的是父任务的派发工作，业务请求仍处于未完成。原日志需要多一类事件，叫 dispatch-end。验收时应该看到至少一条 dispatch-end 在相应的子题 start 之前，且不要求业务 complete 也在前。若指标系统只认工作线程离开 run 就算请求成功，改造后几乎所有请求都会被提前报成成功。

同一张图也能用来区分饥饿。假设两次采样之间 completed 从 10000 增加到 10200，低优先级队头从等待 20 秒变成 30 秒。池显然还能产出，不能再沿用“所有工人都无法释放”的结论。分别记录该类的入队量、启动量和最老未启动时间。若 10 秒里该类新来 5 件、启动 0 件，积压就净增 5 件。给低优先级保留一个可执行位置，再看它的启动量能否恢复，同时检查高优先级的时限。只有总吞吐量，没有分组年龄，最容易漏掉这种故障。

### 15.4 先消掉环，再决定要不要等

最简单的修复是给所有资源定义全序。例如先账户后任务，同类按不可变唯一编号升序。一个线程沿严格递增序列申请，就不可能走一圈回到更小编号。排序必须覆盖回调、异常补偿和新加的管理入口。若两个资源实际是同一个对象，先处理自转账语义。若只按 hashCode 排序，碰撞时两个方向仍可能形成相反顺序。

```java
// 假设 Account.id 全局唯一，同一账户使用同一实例
static void transfer(Account from, Account to, long n) {
    if (n <= 0) throw new IllegalArgumentException();
    if (from == to) return;
    Account first = from.id < to.id ? from : to;
    Account second = first == from ? to : from;
    synchronized (first) {
        synchronized (second) {
            if (from.balance < n) throw new IllegalStateException();
            long next = Math.addExact(to.balance, n);
            from.balance -= n;
            to.balance = next;
        }
    }
}
```

细看加法顺序。如果先扣款再让 addExact 在收款端抛溢出异常，两把锁都会正常释放，钱却少了。先检验所有可能失败的条件，再做不会抛的状态写入。这里假设余额非负且其他读写也遵守相同协议。不同实例代表同一数据库账户时，JVM 锁无法代替数据库事务。

无法建立顺序时可限时尝试第二把锁，失败必释放第一把，退避放在释放之后。双方若同时拿第一把、同时失败、同时退让、又同时重试，产生的是活锁。CPU 有活动，完成量为零，重试计数上涨。随机退避能降低同步重碰概率，仍要有总截止时间和最大次数。

饥饿则是其他任务持续取得进展，某一类任务始终轮不到。严格优先队列中低优先级的最老年龄持续增长，全局吞吐却很正常。可以对等待时间做优先级老化、分租户配额或保留一部分处理能力。公平锁对池外的调度和排队无能为力。

**排障练习。** 16 个工作线程都在等连接，数据库只忙 4 路，连接池声称已借完 16 个，为什么仍可能是应用内循环等待？

借出不等于正在执行 SQL。检查是否有任务拿着第一个连接又申请第二个，或者事务持连接等子任务，而子任务也要连接。用连接借出栈、事务开始时间和任务父子号补全等待图。先试在外部等待前结束事务，或让一项工作只占一份连接。直接扩大连接池可能只是把同一问题推迟到更高并发。

<!--lab:jc-livelock-->

## 16. 虚拟线程与结构化并发

### 16.1 为什么等网络也要付线程费

假设每秒到达 1000 个查询，每次平均占用请求线程 200 毫秒，其中只计算 2 毫秒。稳定条件下平均有约 200 个请求在途，计算消耗约为每秒 2 个 CPU 秒。用一请求一平台线程时，要给大量等待中的工作保留系统线程。异步回调能减少阻塞线程，但会把一个直线流程拆成许多回调。虚拟线程允许继续用顺序代码表达等待，同时改变等待期间占用载体的方式。

[JEP 444](https://openjdk.org/jeps/444) 使虚拟线程在 JDK 21 成为正式特性。平台线程通常对应操作系统线程。虚拟线程由 JVM 调度，挂载到称为 carrier 的平台线程上执行；许多支持的阻塞操作可以让它卸载，保存继续执行所需的栈状态，等条件满足再挂载。恢复时载体可以变，代码看到的 Thread.currentThread 仍是原虚拟线程。

```mermaid
sequenceDiagram
 participant V as 请求甲
 participant C as 载体
 participant B as 请求乙
 participant IO as 网络
 V->>C: 挂载执行
 V->>IO: 发出读取
 V-->>C: 等待时卸载
 B->>C: 使用载体
 IO-->>V: 就绪
 V->>C: 等待再次调度
```

这里的 M:N 描述许多逻辑线程与较少平台线程的映射。载体仍由操作系统调度。持续计算不产生可卸载的等待点，把一个大循环交给一万个虚拟线程不会多出一万个核。也不能假设虚拟线程会按固定时间片公平轮转。虚拟线程是守护线程，主流程需要 join、get 或用受控作用域等待结果。

### 16.2 让两百个请求争四个槽位

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

class VirtualJudge {
    public static void main(String[] args) throws Exception {
        var seats = new Semaphore(4);
        var active = new AtomicInteger();
        var peak = new AtomicInteger();
        var results = new ArrayList<Future<Boolean>>();
        try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 200; i++) {
                results.add(pool.submit(() -> {
                    seats.acquire();
                    try {
                        int now = active.incrementAndGet();
                        try {
                            peak.accumulateAndGet(now, Math::max);
                            Thread.sleep(5);
                            return Thread.currentThread().isVirtual();
                        } finally {
                            active.decrementAndGet();
                        }
                    } finally {
                        seats.release();
                    }
                }));
            }
            int virtual = 0;
            for (var f : results) if (f.get()) virtual++;
            System.out.println("virtual=" + virtual);
            System.out.println("peak=" + peak.get() + " free=" + seats.availablePermits());
        }
    }
}
```

预期 virtual=200，峰值在 1 到 4 之间，结尾 free=4。不要强求峰值正好等于 4。用 `Executors.newFixedThreadPool(8)` 再跑，virtual 变成 0，资源上限仍是 4。这说明服务的硬约束放在了资源使用位置。单项任务也可用 `Thread.startVirtualThread(work)` 或 `Thread.ofVirtual().name("judge").start(work)`，随后显式等待。

为什么不用固定大小的虚拟线程池？虚拟线程便宜，通常为每个任务创建一个，借助明确的许可限制稀缺资源。这样读缓存与排队等数据库的请求不必争一组笼统的工作名额。但仍要控制入口总在途数。若两百万个请求都已带着答案正文进入内存等四个许可，即便等待本身很轻，正文也可能压垮堆。应在读取大负载或派生大量子任务前限制接纳，并为许可等待设置期限。

#### 四个下游席位，最多允许多少人排队

让 200 个虚拟线程都能停在同一扇门前，只解决了下游同时服务几个人的问题。现在加一条预算，允许本进程最多留住 12 份已接纳任务，包括正在用下游的 4 份。不能把第二只信号量初始化为 8 再让所有人先取它，那样连实际执行者也算进 8，系统最多只接纳 8。也不能先创建全部线程、读完答案，再让它们去争 12 个入口名额，那时输入对象已经在内存里了。

把资源画成包含关系。外层从接纳一直到任务退出，内层只覆盖实际使用下游的部分。两个集合在同一时刻满足以下关系。

```text
外层  已接纳未退出 = 等调度 + 做准备 + 等下游 + 用下游 + 做收尾
内层  用下游 ≤ 4
外层  已接纳未退出 ≤ 12
```

按以下顺序读图。入口没有余量就结束；拿到入口名额才提交。沿着已接纳的分支往下，每条退出路径都要经过外层归还点。图只画正常交接、拒绝和可中断等待。

```mermaid
flowchart TD
    A{入口有名额} -->|无| R[拒绝]
    A -->|取得| B{提交成功}
    B -->|否| X[入口归还名额]
    B -->|是| C{取得下游许可}
    C -->|等待中断| Y[任务归还入口名额]
    C -->|是| D[使用下游]
    D --> E[归还下游许可]
    E --> Y
```

因此只有恰好四个都在使用时，其他位置总数才至多八个。若业务要独立保证等待队列永不超过八个，必须把进入那条队列单独建模。下面先比较限制外层与不限制外层的区别。保持到达数、下游许可数和等待条件完全相同。为了使结果可以精确核对，先让四位使用者停住，入口把全批投完再放开。没有任一工作可以偷偷完成并返还入口名额。

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

class TwoDoors {
    static void burst(int cap) throws Exception {
        var admission = new Semaphore(cap);
        var seats = new Semaphore(4);
        var full = new CountDownLatch(4);
        var finish = new CountDownLatch(1);
        var started = new AtomicInteger();
        var work = new ArrayList<Future<Integer>>();
        int reject = 0;
        try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            try {
                for (int i = 0; i < 200; i++) {
                    if (!admission.tryAcquire()) {
                        reject++;
                        continue;
                    }
                    Future<Integer> f;
                    try {
                        f = pool.submit(() -> {
                            try {
                                started.incrementAndGet();
                                seats.acquire();
                                try {
                                    full.countDown();
                                    finish.await();
                                    return 1;
                                } finally { seats.release(); }
                            } finally { admission.release(); }
                        });
                    } catch (RejectedExecutionException ex) {
                        admission.release();
                        reject++;
                        continue;
                    }
                    work.add(f);
                }
                if (!full.await(5, TimeUnit.SECONDS)) throw new AssertionError();
                System.out.printf("in=%d refused=%d busy=%d started=%d%n",
                    work.size(), reject, 4 - seats.availablePermits(), started.get());
            } finally { finish.countDown(); }
            int ok = 0;
            for (var f : work) ok += f.get();
            System.out.printf("ok=%d free=%d/%d%n",
                ok, admission.availablePermits(), seats.availablePermits());
            if (ok + reject != 200 || admission.availablePermits() != cap
                    || seats.availablePermits() != 4) throw new AssertionError();
        }
    }
    public static void main(String[] args) throws Exception {
        burst(200);
        burst(12);
    }
}
```

| cap | in | refused | busy | started 的合法范围 | 排空后 free |
|---:|---:|---:|---:|---|---|
| 200 | 200 | 0 | 4 | 4 到 200 | 200/4 |
| 12 | 12 | 188 | 4 | 4 到 12 | 12/4 |

本机 25+37 一轮运行中，两组 started 恰好都为 5，第一组已经接纳 200 项，第二组却只接纳 12 项。仅采样这一处埋点，几乎看不出两组在滞留任务数量上的差距。

按正常创建线程且无外部中断推导。full 归零保证至少四个人到达内层，finish 尚未打开保证这四个人没有离开。started 在 acquire 之前增加，读到 157 时最多能说有 157 人执行过这一行，其中 4 人已经占座。其余 153 人可能还在调用前、信号量内部或准备挂起。还有 43 个已接纳任务尚未执行到计数点。把 196 叫作“此刻 park 的线程数”就超过了证据。

**顺着代码查归还权。** admission 在入口成功取得，任务交接前若被显式拒绝，由入口归还。正常提交后工作线程负责这一份，因而外层 finally 包住 seats.acquire。假设一人在等 seats 时被打断，内层 try 还没进，不会多还下游票，外层仍还入口票。若已拿到下游票才被打断，两个 finally 依次执行。把 finish.countDown 放到 try-with-resources 外面会怎样？退出 try 时 close 等工作结束，工作又等下一行打开门，循环等待就发生在编译器生成的收尾路径上。查 [ExecutorService.close](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#close()) 和 [虚拟线程逐任务执行器](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#newVirtualThreadPerTaskExecutor())。

这里不把任务凭证交给外部，也不会在执行前撤掉已提交工作。若接入能撤走未启动项的调度器，入口票早于任务体取得，必须给未启动路径另设回收者，并与任务启动互斥裁决。外层限制也只约束活跃工作。实验为了汇总保留全部已完成 Future，持续流量下要及时消费和释放它们，否则任务限得住，历史结果照样增长。

#### 用两笔预算挑选外层容量

假设每份答案解码后独占 768 KiB，任务元数据和临时对象另占 256 KiB，最多可分给这些对象 48 MiB。按每项 1 MiB 得出内存给的上限 48。另有 4 个下游席位，每次严格占 25 ms，同时到达，空系统开始，不考虑其他时间，必须在 85 ms 内完成。每席只能做完 `floor(85/25)=3` 项，共 12 项。第 13 项最快在第 100 ms 完成。按较紧的一条，先试外层 12。若其他请求已经占着四席且各还要 20 ms，新一批在 45、70、95 ms 才分波完成，只有前八个能赶上。固定上限不能代替每个任务的剩余时间检查。

现在把服务时间改成均值 25 ms、偶尔 200 ms。上面的波次表失去确定性。仍可直接用真实占用区间重放，把每个席位下次可用时间写在纸上，每次挑最小者，加上本项耗时后写回。给四席依次喂入 200、25、25、25、25、25、25、25、25、25、25、25。第 25 ms 完成三项，第 50 和 75 ms 又各三项，剩下两个短任务第 100 ms 才完成，长任务第 200 ms 完成。85 ms 内只有 9 项。此序列专为展示长任务占席构造，样本均值已经变化，不能拿这组数声称只改变了方差。要隔离方差，下一轮可用 100 加上十个 18 和一个 20，合计仍为 300 ms，按同一规则再排一次。

该拒谁也要有业务依据。若 188 份拒绝都立即无退避重试，外层只是把队列搬回入口。可以给调用者明确过载答复，把每个租户允许的并发与全局席位分开，记录首次尝试与重试次数。若任务必须受理，把入口改为有持久化和容量控制的待办，并让用户查进度。虚拟线程适合廉价表达等待，[JEP 444 的使用建议](https://openjdk.org/jeps/444) 也明确讨论了用信号量保护受限资源。等待期限和过载时对用户的承诺还得由服务决定。

### 16.3 把锁竞争与钉住分开观察

在 JDK 21 的典型 HotSpot 上，虚拟线程在 synchronized 区域内发生某些阻塞时，可能无法卸载，连同载体一起阻塞，称为 pinning。本地方法或外部函数调用也需要关注。关键是不能卸载的持续时间与频率，一次极短内存更新和持锁等 5 秒网络的代价差别很大。

[JEP 491](https://openjdk.org/jeps/491) 在 JDK 24 改造了监视器相关实现，消除了由 synchronized 导致的这类主要钉住问题。仍可能存在与 native 等路径相关的钉住。更重要的是，卸载载体不会自动释放业务锁。试着分两组实验。

```java
class Pins {
    public static void main(String[] args) throws Exception {
        Object shared = new Object();
        boolean same = args.length > 0;
        try (var p = java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
            var tasks = new java.util.ArrayList<java.util.concurrent.Future<?>>();
            for (int i = 0; i < 12; i++) {
                Object monitor = same ? shared : new Object();
                tasks.add(p.submit(() -> {
                    synchronized (monitor) {
                        Thread.sleep(20);
                    }
                    return null;
                }));
            }
            for (var task : tasks) task.get();
        }
        System.out.println("done");
    }
}
```

无参数时每个任务有自己的监视器，传入 same 时所有任务争同一把。两组都应输出 done。后一组的临界区必然串行，不论 JDK 如何调度载体。前一组消除了业务互斥，更适合对照运行时差异。JDK 21 可用 `java -Djdk.tracePinnedThreads=full Pins.java` 辅助定位，结合 JFR 的 jdk.VirtualThreadPinned 事件分析。JDK 24 起旧追踪属性不再是有效的诊断依据。事件阈值、编译优化和采样条件都会影响能看见的记录，不能保证每次 sleep 都有一条事件。

若确认 JDK 21 的某把热点监视器内必须阻塞，可先缩小临界区，必要时评估显式锁。升级后仍应把慢 I/O 移出共享临界区。排查大量虚拟线程时，可用 `jcmd 1234 Thread.dump_to_file -format=json threads.json` 获取专用转储，注意文件在目标 JVM 所在环境产生。普通平台线程快照无法代表全部虚拟请求。

<!--lab:jc-carriers-->

### 16.4 把两个子查询的寿命系回请求

并发读“规则”和“授权”。若授权失败，规则查询已无价值。裸 Future 写法按列表顺序 get，若先等很慢的规则，就可能很晚才发现授权早已失败。还需要在父任务中断、一个子任务失败、另一项还未提交成功等各条路径处理剩余工作。

结构化并发把子任务的创建、汇合与收尾约束在父作用域中。下面是 **JDK 25 第五次预览** 的独立例子，需执行 `javac --enable-preview --release 25 Family.java` 和 `java --enable-preview Family`。JDK 21 的 [JEP 453](https://openjdk.org/jeps/453) 使用不同 API，不能照搬。此处以 [JEP 505](https://openjdk.org/jeps/505) 为准。

```java
import java.util.concurrent.StructuredTaskScope;

class Family {
    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.open()) {
            var rule = scope.fork(() -> "v7");
            var allowed = scope.fork(() -> Boolean.TRUE);
            scope.join();
            System.out.println(rule.get() + "/" + allowed.get());
        }
    }
}
```

输出 v7/true。默认策略等待全体成功或在子任务失败时引发失败处理并取消未完成者。把授权逻辑改为抛出 SecurityException，观察 join 的失败路径。返回 Boolean.FALSE 仍是一次正常完成，要让授权拒绝终止同组工作，必须显式编码拒绝语义。作用域关闭会等子线程结束，忽略中断的下游仍可能拖延退出。结构化作用域帮你明确谁拥有谁，无法替你撤销已经发送的外部写请求。

**迁移练习。** 原来 32 个平台线程隐式限制了数据库并发，迁移后连接池等待飙升。应先扩大载体线程数吗？

先画旧系统的门。原池最多让 32 项工作进入业务体，新执行器可能让全部请求抵达连接池。若数据库服务能力没变，增加载体不能提高可用连接数。先恢复入口预算和取连接期限，进一步按远端资源分别设许可，观察连接持有时间、等待者数、请求堆占用与成功吞吐。CPU 密集的评分阶段仍可交给并行度受控的计算池。

#### 在 close 两侧各拍一次，判断子任务是否收尾

把授权拒绝换成可观察的失败。规则查询明确报告已经启动，随后等待一只永远不会正常打开的门。授权分支必须等它报告之后才抛异常。这样能排除“另一个分支尚未创建就已失败”的解释。下面仍然使用 JDK 25 预览，按 Family 的命令把类名换成 FamilyFail。

```java
import java.util.concurrent.*;

class FamilyFail {
    public static void main(String[] args) throws Exception {
        var reading = new CountDownLatch(1);
        var never = new CountDownLatch(1);
        var cleaned = new CountDownLatch(1);
        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> {
                try {
                    reading.countDown();
                    never.await();
                    return "v7";
                } finally {
                    cleaned.countDown();
                }
            });
            scope.fork((Callable<Boolean>) () -> {
                reading.await();
                throw new SecurityException("denied");
            });
            try {
                scope.join();
                throw new AssertionError();
            } catch (StructuredTaskScope.FailedException e) {
                System.out.println(e.getCause().getClass().getSimpleName());
                System.out.println("at join=" + cleaned.getCount());
            }
        }
        System.out.println("after close=" + cleaned.getCount());
    }
}
```

预期看到 SecurityException，最后是 `after close=0`。中间一行不要固定为 0 或 1。join 已经能报告失败时，另一条线程可能还没完成 finally。若看到 0，也只能证明它已经执行 countDown，不能单凭这一行确认线程已经终止。真正拥有等待子线程结束义务的是作用域的 close，见 [JDK 25 StructuredTaskScope 的 join 与 close](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)。

若把授权改成返回 false，这个实验将没有人去打开 never。做变体时应同时把规则分支改为带上限的 `never.await(100, TimeUnit.MILLISECONDS)`，并移除 join 之后的失败断言。此时两个任务都正常交卷，调用者仍要检查授权布尔值。由此可以确定，若希望同组其余读请求尽早停止，拒绝判断必须发生在能影响汇合策略的地方，不能等所有查询都结束再解释这个 false。

## 17. 高并发实战与排查

### 17.1 从请求的出生到资源的归还

现在拼装判题服务。先画出每次交接时谁拥有工作，再决定用哪个执行器。客户端可以断线，后台任务可以在队列里过期，数据库也可能在提交成功之后丢失响应。只记一行“耗时 320 毫秒”无法回答哪一层拖住了请求。

```mermaid
flowchart TD
 A[校验身份和键] --> B{已有同代}
 B -->|有| V[独立等待视图]
 B -->|无| C[登记在途凭证]
 C --> P{有界池接纳}
 P -->|拒绝| F[失败并清表]
 P -->|接纳| D{仍有预算}
 D -->|否| F
 D -->|是| E[取得下游许可]
 E --> R[评测并归还]
 R --> W[按版本提交]
 W --> S[完成凭证]
 S --> X[清理本代]
 C -.-> V
```

图画的是主路径。拿不到许可、评测抛错、提交结果不确定都要单独建分支。尤其是提交结果不确定，网关读超时并不能证明存储没有落账。重试前按键查询或用幂等写确认，不能把它与执行前就被拒绝混成同一种失败。

给请求分配 requestId，给业务提交分配 jobKey，给同一键的每次执行尝试分配 generation。两个重试会产生两个 requestId，可能共享一个 jobKey 和一次评测。只按请求数看任务完成率，合并做得越好，统计看起来反而越差。

| 时间点 | 在哪里写入 | 可以解答的问题 |
|---|---|---|
| t0 | 入口收到请求 | 端到端的起点 |
| t1 | 所有者尝试提交 | 校验、查重用了多久 |
| t2 | 工作代码第一行 | 从派发到开始等了多久 |
| t3 | 获得下游许可 | 是在等资源还是在用资源 |
| t4 | 释放下游资源 | 真实占用多长 |
| t5 | 结果提交确认 | 写回有没有拖慢 |
| t6 | 调用者结束等待 | 用户看见多少延迟 |

用同一进程的 nanoTime 差计算时长。派发到启动的 t2−t1 包含线程创建和交接，不是纯队列驻留时间。t6 可以早于 t4，合并请求还可能在 t2 之后才进入系统。不要把每个阶段的 p99 相加充当端到端 p99，排在最慢百分之一的可能根本不是同一批请求。按请求先算总耗时再排序。

### 17.2 从两种守恒关系估容量

先算 CPU。设平均每项真正占用处理器 C 秒，占住一条工作线程但未使用处理器的时间 W 秒。每条繁忙线程平均占用一个核的比例约为 `C / (C + W)`。可用核数 N，目标利用率 U，希望所有线程消耗约 N × U 个核，解出起始线程数。

```text
T × C / (C + W) ≈ N × U
T ≈ N × U × (1 + W / C)
```

取 N=8、U=0.75、C=5 ms、W=15 ms，得到 24 条。每条每秒理想处理 50 项，合计约 1200 项。再从 CPU 看，6 个核每秒供给 6 个 CPU 秒，除以每项 0.005 CPU 秒，同样得到 1200。若每项有多个并行子任务，应统计总 CPU 消耗，不能拿最长子任务的墙钟时间代替。

再算外部资源。若每项都要独占一条连接 15 毫秒，总共 12 条连接，即使没有其他开销，长期能力也只有约 12 / 0.015 = 800 项每秒。盲目配置 24 条乃至更多工作线程，可能只是把等待挪到连接池。测得的 W 如果已经包含大量过载排队，再把它带回公式，会推出“越堵越加线程”的错误反馈。先在未拥塞区间测服务需求。

第二种关系来自稳定系统的长期平均。若单位时间通过 λ 项，每项平均逗留 D 秒，平均在途量 L = λD。想象把每个请求的起止区间涂在时间轴上，所有区间长度之和除以观察时间，就是任一时刻平均叠了几层。边界效应可以忽略时，同一个和也等于完成数乘平均时长。

每秒成功完成 600 项，平均系统时间 40 毫秒，平均在途 24 项。若只观察队列，入队速率每秒 600 项、平均等待 10 毫秒，平均队长才是 6。两个平均值都不是队列容量建议。长尾、突发和允许拒绝率决定需要留多少余地。若平均完成能力约每秒 800 项，前面已有 80 项等待，粗略清空这批旧项就要约 100 毫秒。只剩 30 毫秒预算的新任务应考虑提前拒绝，不要等它占完队列再宣布超时。

<!--lab:jc-capacity-->

### 17.3 一个本机可复核的负载发生器

下面用固定计划间隔投递，四名 worker，每件模拟占用 20 毫秒，缓冲八件。任务不访问网络。结果按“被拒、完成、被中断”记账，并记录每个成功任务的派发等待与总时长。时间单位统一到纳秒再换算，避免短耗时在计算前被截断。每项用独占数组下标，主线程等全部已提交 Future 交接完结果再读。

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.locks.LockSupport;

class Load {
    static double percentile(long[] samples, double p) {
        long[] a = Arrays.stream(samples).filter(x -> x >= 0).sorted().toArray();
        if (a.length == 0) return Double.NaN;
        return a[(int) Math.ceil(p * a.length) - 1] / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        int gapMs = args.length == 0 ? 2 : Integer.parseInt(args[0]);
        if (gapMs < 0 || gapMs > 100) throw new IllegalArgumentException();
        int n = 240;
        long[] wait = new long[n], total = new long[n], drift = new long[n];
        Arrays.fill(wait, -1);
        Arrays.fill(total, -1);
        var pool = new ThreadPoolExecutor(4, 4, 1, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(8), new ThreadPoolExecutor.AbortPolicy());
        var interrupted = new AtomicInteger();
        var accepted = new ArrayList<Future<?>>();
        int rejected = 0;
        pool.prestartAllCoreThreads();
        long origin = System.nanoTime();
        try {
            for (int i = 0; i < n; i++) {
                int id = i;
                long planned = origin + i * gapMs * 1_000_000L;
                long left;
                while ((left = planned - System.nanoTime()) > 0) {
                    LockSupport.parkNanos(left);
                    if (Thread.interrupted()) throw new InterruptedException();
                }
                long sent = System.nanoTime();
                drift[id] = sent - planned;
                try {
                    accepted.add(pool.submit(() -> {
                        long start = System.nanoTime();
                        try {
                            Thread.sleep(20);
                            wait[id] = start - sent;
                            total[id] = System.nanoTime() - sent;
                        } catch (InterruptedException e) {
                            interrupted.incrementAndGet();
                            Thread.currentThread().interrupt();
                        }
                    }));
                } catch (RejectedExecutionException e) {
                    rejected++;
                }
            }
            pool.shutdown();
            for (var f : accepted) f.get(5, TimeUnit.SECONDS);
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) throw new TimeoutException();
        } finally {
            pool.shutdownNow();
        }
        long ok = Arrays.stream(total).filter(x -> x >= 0).count();
        if (ok + rejected + interrupted.get() != n) throw new AssertionError();
        double seconds = (System.nanoTime() - origin) / 1e9;
        System.out.printf(Locale.ROOT, "ok=%d reject=%d interrupted=%d rate=%.1f%n",
            ok, rejected, interrupted.get(), ok / seconds);
        System.out.printf(Locale.ROOT,
            "ms drift99=%.2f wait99=%.2f total50=%.2f total99=%.2f%n",
            percentile(drift, .99), percentile(wait, .99),
            percentile(total, .50), percentile(total, .99));
    }
}
```

编译后依次执行 `java Load 10`、`java Load 5`、`java Load 2`、`java Load 0`。每次都先核对 240 项守恒。输出 rate 是包含启动投递和排空尾巴的成功数每秒，时间分位数仅覆盖成功项，drift 覆盖所有尝试。用排序后第 `ceil(p × n)` 个观测值表示分位点，240 个样本的 p99 只取决于很少几个尾部样本，适合教学对照。

| 参数 | 计划到达 | 先做预测，再看实测 |
|---|---|---|
| 10 | 每秒 100 项 | 多数时间应留有处理余量 |
| 5 | 每秒 200 项 | 接近只按 sleep 算出的理想能力，额外开销会显现 |
| 2 | 每秒 500 项 | 若发压跟得上，预计明显拒绝 |
| 0 | 尽快发出一批 | 观察突发接纳与排队，不能换算成稳定到达率 |

这里有意没有给一张固定的“正确跑分”。线程唤醒精度、JIT、桌面负载都会改结果。drift99 大说明发生器没有准时发出，迟到后还会追赶形成小突发。若入口按计划应该在 10 毫秒发出，实际在 30 毫秒才发，total 没包括这 20 毫秒。要评价按时服务能力，还应按项计算完成减计划时刻。

把循环改成每提交一项就 get，会变成并发度一的闭环发生器。系统越慢，发来的请求越少，拥塞期间本应到达的请求从样本里消失。固定数量并发用户的闭环测试有价值，但用于估计固定外部到达率下的排队时，会遗漏一部分受影响者。正式压测应分预热、稳态、阶梯加压、持续过载、恢复五段，单独记录各段；对照组每轮只改变一个因素，并保持输入分布和资源配额一致。

#### 让一条承诺直接出现在输出中

现在替用户加一个判分条件。“每 100 次计划请求中至少 95 次在计划时刻之后 60 ms 内完成。”被拒也占分母。Load 已经保留了必要数据，不用给每项任务多加一把锁。把下面的语句放在 main 尾部、原有两条 printf 之后，仍用 Load 这个类名，重新编译。等待与总时长均为负哨兵时，不能拿它们参与减法。

```java
long[] scheduled = new long[n], service = new long[n];
Arrays.fill(scheduled, -1);
Arrays.fill(service, -1);
int onTime = 0, bySend = 0;
long area = 0;
for (int i = 0; i < n; i++) {
    if (total[i] < 0) continue;
    scheduled[i] = drift[i] + total[i];
    service[i] = total[i] - wait[i];
    if (scheduled[i] <= 60_000_000L) onTime++;
    if (total[i] <= 60_000_000L) bySend++;
    area += total[i];
}
System.out.printf(Locale.ROOT,
    "bySend=%d onTime=%d late=%d good=%.2f%% L=%.2f service50=%.2f plan99=%.2f%n",
    bySend, onTime, ok - onTime, 100.0 * onTime / n,
    area / 1e9 / seconds, percentile(service, .50), percentile(scheduled, .99));
```

先手算三条。单位均为毫秒，第一项计划在 10，实际在 17 送达，30 启动，73 完成。第二项计划 12，实际 18，25 启动，52 完成。第三项计划 14，实际 19，直接拒绝。

| 项 | drift | wait | service | total | scheduled | 按计划合格 |
|---|---:|---:|---:|---:|---:|---|
| 1 | 7 | 13 | 43 | 56 | 63 | 否 |
| 2 | 6 | 7 | 27 | 34 | 40 | 是 |
| 3 | 5 | 缺 | 缺 | 缺 | 缺 | 否 |

这批 bySend=2，onTime=1，late=1，good 只有 33.33%。按成功项取 total99 是 56，看板上完全可以同时出现绿色的耗时和红色的达标率。三项 drift 的 p99 是 7，wait 的 p99 是 13，恰好都来自第一项。若第二项改为第 42 ms 才启动，仍在 52 完成，wait99 变为 24，service99 仍是 43，两者之和 67 已经超过最大的实际 total。按下标先做减法就能避免把两个不同请求拼成一个慢请求。

L 的分子是两段成功请求从 sent 到完成的时间面积，本例 90 请求毫秒。若从零观察到第 100 ms，平均有 0.90 个后来成功的请求处于该区间。也可以分段算，17 到 18 一件，18 到 52 两件，52 到 73 一件，合计 1+68+21=90。用成功速率 20/s 乘成功平均时长 0.045 s，仍为 0.90。这里每条区间都完整落在窗口内，所以是直接求和恒等式。在线仪表盘按分钟切窗时，上分钟开始、本分钟才结束的请求只能贡献窗内的部分，不能把整段时间都压到结束分钟。

### 17.4 用一次反事实实验定位瓶颈

先把队列从 8 改成 80，其余不动。只要短暂过载能装下更多，拒绝可能减少，成功项等待却会显著拉长。若用户期限 60 毫秒，把迟于期限的结果单列，比较按时成功数。接着恢复队列，把池从 4 改成 8，并在 sleep 外加只有四份许可的 Semaphore。理论上模拟下游的峰值吞吐几乎不变，等待却从队列搬进了 worker。只盯队长会得出错误的优化结论。

| 共同现象 | 再取哪一份证据 | 如何做有区分力的验证 |
|---|---|---|
| CPU 高，完成慢 | 热栈、CPU 样本、重试数 | 降低并行度，看是否减少 CAS 或重试竞争 |
| CPU 低，队列长 | 线程转储、许可和连接等待 | 对照隔离一个慢下游，检查其他类别能否恢复 |
| 队列短，响应仍慢 | 入口、CallerRuns、同步回调栈 | 分开计量提交耗时和真正执行耗时 |
| 堆持续增大 | 旧代保留链、队列最老年龄 | 停止投递并排空，观察仍被谁引用 |
| 超时很多，下游不降 | 实际活动数、取消到退出的间隔 | 对齐超时请求与下游真正释放事件 |
| 总体正常，某租户长尾 | 分租户等待与拒绝 | 限制热租户，验证是否发生饥饿 |

对自己有权限诊断的 JVM，可先用 `jcmd 1234 help` 确认命令支持，再采集有边界的记录。以下路径相对于目标 JVM，预先确认空间和访问权限。

```text
jcmd 1234 Thread.print -l
jcmd 1234 JFR.start name=judge settings=profile duration=60s filename=judge.jfr
jfr summary judge.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark,jdk.SocketRead judge.jfr
```

第三行要等录制结束后执行。JavaMonitorEnter 反映监视器进入竞争，ThreadPark 可能来自锁、队列、Future 或空闲 worker，SocketRead 还要区分正常等待和超预算。事件有采样与时长阈值，记录里没有某类事件未必代表从未发生。结合 JDK Mission Control 查看时段和调用栈；若已部署并获准使用 Arthas，可用 thread 查看热点与阻塞，Linux 上也可用 top -H 对照平台线程的十六进制 nid。不同操作系统和虚拟线程场景不要硬套这个编号映射。线程转储和飞行记录可能包含业务信息，应控制留存。

<!--lab:jc-backlog-->

#### 复盘一组真实输出，先解释拒绝率为何会骗人

以下为 Windows x64、HotSpot 25+37 的单次教学记录。每组独立启动进程，240 项，不做预热，固定四个预启动工作线程，使用上节增补的统计。复现时可把 `new ArrayBlockingQueue<>(8)` 改成 `new ArrayBlockingQueue<>(Integer.parseInt(args[1]))`，第二个命令行参数传 8 或 80。修改后每次都要带两个参数。先看计数表，每行的拒绝、按时、迟交应能还原输入量。

| 间隔 ms / 队列 | 成功 | 拒绝 | 从送出算合格 | 从计划算合格 | 迟交 | good | rate 每秒 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 10 / 8 | 240 | 0 | 240 | 240 | 0 | 100.00% | 99.0 |
| 5 / 8 | 230 | 10 | 176 | 163 | 67 | 67.92% | 182.5 |
| 2 / 8 | 100 | 140 | 65 | 50 | 50 | 20.83% | 184.9 |
| 0 / 8 | 12 | 228 | 8 | 7 | 5 | 2.92% | 123.2 |
| 2 / 80 | 172 | 68 | 11 | 11 | 161 | 4.58% | 189.7 |

再看同一批的时间表。除最右列外单位都是毫秒。plan99 和 total99 均只给最终成功的那部分取分位数。

| 间隔 / 队列 | drift99 | wait99 | service50 | total50 | total99 | plan99 | L |
|---|---:|---:|---:|---:|---:|---:|---:|
| 10 / 8 | 6.34 | 1.24 | 20.53 | 20.73 | 32.59 | 33.81 | 2.12 |
| 5 / 8 | 6.73 | 45.17 | 21.07 | 54.22 | 66.71 | 68.97 | 9.19 |
| 2 / 8 | 6.17 | 42.17 | 20.44 | 59.10 | 62.71 | 63.44 | 10.57 |
| 0 / 8 | 19.33 | 51.16 | 21.20 | 46.41 | 72.05 | 88.43 | 6.03 |
| 2 / 80 | 5.17 | 409.95 | 20.44 | 295.89 | 430.57 | 431.19 | 52.69 |

**第一遍，只做算术检查。** 以 2 / 8 为例。100 个成功里 50 个按时，另 50 个迟交，加 140 个拒绝正好 240。若把分母错用成功数，得到 50%，相对计划总量真正达标只有 20.83%。65 与 50 的差表示有 15 项从 sent 起算合格，加入发生器迟到后越界。这里不知道它们分别迟了多少，无法从 drift99 直接还原这 15 项。要进一步追查，按 id 输出满足 `total[i] <= 60000000 && scheduled[i] > 60000000` 的行。

**第二遍，反算时间。** 小队列总观察时长约 `100/184.9=0.541 s`。计划从第一项到最后一项只跨 239×2=478 ms，差约 63 ms，含最后的实际投递偏差、排空和驱动收尾。大队列总观察时长约 `172/189.7=0.907 s`，尾巴约 429 ms。两次都按同一计划送 240 项，后者花了更多时间完成更多已经迟交的任务。rate 的分母随实验变化，直接比较完成数不能得出服务速度快了 72%。

**第三遍，估量等待在哪里。** 以 20.44 ms 的中位服务时长当作同长任务估值，四个线程消化 80 项需 20 波，约 409 ms。实测 wait99 为 409.95，数量级相符。换回 8 项，约 41 ms，实测 42.17。用中位数只作粗估，不能代替期望值，也不能从一次吻合推出每项服务时间相同。再从 L 除以 rate，得到两组成功样本的平均 total 约 57.2 ms 与 277.8 ms。它们与表中中位数接近却不相等，正好可以检查有没有误把 p50 填进平均值公式。

**第四遍，决定下一次改动。** 目标是 95% 按时，240 项至少要 228 项合格。最后一项计划在 478 ms，它的截止是 538 ms。从首项开始的 538 ms 内，若每个任务严格需要 20 ms，四人即使一直满载，也只能做完 `4×floor(538/20)=104` 项。这个宽松上界连 228 的一半都不到。按同样简化模型，至少需要 `ceil(228/26)=9` 路，这是必要条件，还没算各自更早的期限、到达间隔和额外耗时。若下游只给四席，再加线程也过不了这个界。应当先改变到达承诺、降低服务需求或取得更多真实资源。把队列长度做得更精确无法跨越这条算术限制。

最后回看 0 / 8。这里 p99 在 12 个成功样本中取第 12 个，恰好是最大值。只有一项变慢就能明显改变它。全批计划在同一时刻发送，后面的请求却要等待前面的提交和异常构造，drift 本身也变成负载的一部分。在同一台机器复测时可每组独立跑五轮，交替运行小队列与大队列，保留每轮原始计数。若要报告合并 p99，应合并逐项时长后重排；若报告五轮 p99 的中位数，明确那是五个分位数的中位数。计时边界可回查 [System.nanoTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime())，诊断命令见 [JDK 25 jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html) 和 [jfr](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)。

### 17.5 上线前最后一次故障注入

给 Flights 的执行器换成只有一名工人、一个排队位置的池。A 拿住 gate，B 在队列中，C 提交时被拒，同键 C 的另一位订阅者可能已取到凭证。此时触发 shutdownNow，再放行 A。请列出至少三种不同的收尾义务。

**解题。** C 的拥有者捕获拒绝后要异常完成共享凭证，并只移除自己的映射。若稍晚的重试已创建新代，旧代不应再触碰新代。B 会以未启动命令的形式返回，原始 Flights 的 finally 永远不会运行，需要额外的登记回收机制。A 收到中断可能退出，也可能继续。只有确认评测资源真正不用时才能归还槽位，若写回已发出还得核对结果。

验收时停掉新流量，等到系统静止，在途表应为空，许可应归位，每个已发出的凭证都有结局。再按任务代号核对外部写入最多一次。若工人仍未退出，记录具体代号和已持资源，不能用清空 Map 假装关机成功。

#### 给未启动的工作补一个可以调用的出口

把上题真正跑一遍。只替换 Flights 的投递层，保留“登记空白结果，赢家才派发”的做法。设计限制先写明。此处使用一个私有 ThreadPoolExecutor、AbortPolicy、标准 FIFO 队列，直接 execute 自己的命令。没有装饰器替换它，没有外部代码可以调用它的 run。管理者只回收 shutdownNow 实际交还的对象。这样，谁从队列取走某个对象，就决定谁负责它的结局。另设 started 和 hold 只是为了固定第一项的位置。

```java
import java.util.concurrent.*;

class Drain {
    private final ThreadPoolExecutor pool = new ThreadPoolExecutor(
        1, 1, 0, TimeUnit.SECONDS, new ArrayBlockingQueue<>(1),
        new ThreadPoolExecutor.AbortPolicy());
    private final ConcurrentHashMap<String, Cmd> live = new ConcurrentHashMap<>();
    private final CountDownLatch started = new CountDownLatch(1);
    private final CountDownLatch hold = new CountDownLatch(1);

    private final class Cmd implements Runnable {
        final String key;
        final CompletableFuture<String> result = new CompletableFuture<>();
        Cmd(String key) { this.key = key; }
        void fail(Throwable reason) {
            live.remove(key, this);
            result.completeExceptionally(reason);
        }
        public void run() {
            try {
                if (key.equals("A")) {
                    started.countDown();
                    hold.await();
                }
                result.complete("ok");
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                fail(ex);
            } catch (RuntimeException | Error ex) {
                fail(ex);
                throw ex;
            } finally {
                live.remove(key, this);
            }
        }
    }
    CompletableFuture<String> send(String key) {
        var cmd = new Cmd(key);
        var prior = live.putIfAbsent(key, cmd);
        if (prior != null) return prior.result.copy();
        try { pool.execute(cmd); }
        catch (RejectedExecutionException e) { cmd.fail(e); }
        return cmd.result.copy();
    }
    void stop() {
        for (Runnable r : pool.shutdownNow()) {
            Cmd cmd = (Cmd) r;
            cmd.fail(new IllegalStateException("drained"));
        }
    }
    static String state(CompletableFuture<String> f) throws Exception {
        try { return f.get(5, TimeUnit.SECONDS); }
        catch (ExecutionException e) { return e.getCause().getClass().getSimpleName(); }
    }
    public static void main(String[] args) throws Exception {
        var s = new Drain();
        try {
            var a = s.send("A");
            if (!s.started.await(5, TimeUnit.SECONDS)) throw new AssertionError();
            var b = s.send("B");
            var b2 = s.send("B");
            var c = s.send("C");
            System.out.println(s.live.size() + "/" + s.pool.getQueue().size());
            s.stop();
            System.out.println(state(a) + "/" + state(b) + "/" + state(b2)
                + "/" + state(c));
            if (!s.pool.awaitTermination(5, TimeUnit.SECONDS)) throw new AssertionError();
            System.out.println(s.live.size());
        } finally {
            s.stop();
            s.hold.countDown();
        }
    }
}
```

预期第一行 2/1。四次调用，A、B、C 三个键，B 的两位订阅者只用一个排队位置，C 已显式被拒并清理。第二行顺次为 InterruptedException、IllegalStateException、IllegalStateException、RejectedExecutionException。前者来自工作栈，中间两项来自同一条被取回的命令，最后一项来自提交栈。最后一行 0。真实故障注入也要区分哪条栈负责结束哪一笔登记。

现在只改 `pool.execute(cmd)` 为 `pool.submit(cmd)`，先不要运行，画出队列项的类。标准 [AbstractExecutorService.submit](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/concurrent/AbstractExecutorService.java) 会先经 newTaskFor 包成 RunnableFuture，再 execute 包装物。stop 的强转将失效，队列里再也找不到直接可调用的 Cmd。设计上可让投递适配器保存包装物到命令的关系，或者继续用不改变对象的直接投递并在类型边界限制调用者。这也解释了为什么不能把上面几行强转代码复制进接收任意任务的公共池。

读者还可以试着让管理者在 execute 复查前把任务取走。对照第 11 章的 Recheck，若复查发现队列已空，提交栈可能正常返回，管理者却已经把结果置为失败。这两条日志相容。此时若统计系统规定凡是 execute 返回都算业务成功，就会多报一件。最终统计应以结果阶段为准，并另记交接途径。

这个最小程序没有并发关闭入口的屏障，调用 send 的线程也可能还在登记途中，故只在单一生产者停止后验表。另一个限制是 complete 会运行同步依赖。若 B 的订阅者在回调里等待另一个尚未回收的队列项，管理者可能卡在第一条 fail。工程中限制同步回调的工作量，把需要等其他结果的计算改成依赖组合，单独验证关闭期间后续执行器仍能接纳。关闭协议必须覆盖回调层。具体的返回列表语义见 [ThreadPoolExecutor.shutdownNow](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html#shutdownNow())。

### 工单 417 · 调用方超时以后，谁还在执行扣库存 {#case-417}

工单 417 中，顾客提交了请求 `R417`，网关只愿意等 100 ms。第 104 ms，工作线程才向数据库发送扣库存语句。这两个时间戳来自一次教学演练。现在你需要审查一个改动，开发者在捕获超时后加了 `future.cancel(true)`，并准备给顾客显示“下单失败，请重新下单”。

#### 在图上标出能撤销的边界

假定调用方通过线程池提交任务，工作线程使用独立的数据库连接。先把“谁在等谁”和“谁能改变什么”写清楚。

```mermaid
sequenceDiagram
    participant C as 等待线程
    participant F as Future
    participant W as 工作线程
    participant D as 订单库
    C->>F: 限时等待
    W->>D: 发出更新
    F-->>C: 等待超时
    C->>F: 请求取消
    F-->>W: 尝试中断
    D-->>W: 更新已执行
    W->>D: 提交或回滚
    Note over C,D: 调用方必须再查业务结果
```

这里特意把发出更新移到超时之前，构造比原始时间线更不利的交错。超时前请求还在队列、刚取得连接、已发出更新、已提交却未返回，调用方都可能收到一样的 `TimeoutException`。异常只能证明限时等待没有拿到结果。取消会尝试改变计算的状态，能否及时中断已运行的任务还取决于执行环境和任务本身。数据库也不会因为一个 JVM 中的 Future 状态改变而自动回滚。

#### 不靠 sleep，稳定复现“已取消，业务仍完成”

把下面保存为 `LateCommit.java`，用 JDK 17 或更高版本执行 `java LateCommit.java`。两个闩锁把可能只持续几微秒的窗口撑开，便于逐行检查。`ledger` 模拟由外部系统决定的业务结果，程序没有连接真实数据库。

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class LateCommit {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        CountDownLatch sent = new CountDownLatch(1);
        CountDownLatch decide = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicInteger ledger = new AtomicInteger();
        try {
            Future<Integer> result = pool.submit(() -> {
                sent.countDown();
                boolean interrupted = false;
                try {
                    for (;;) {
                        try {
                            decide.await();
                            break;
                        } catch (InterruptedException ex) {
                            // 故意模拟已受理、无法靠本地中断撤销的操作
                            interrupted = true;
                        }
                    }
                    return ledger.incrementAndGet();
                } finally {
                    if (interrupted) Thread.currentThread().interrupt();
                    finished.countDown();
                }
            });
            sent.await();
            try {
                result.get(1, TimeUnit.MILLISECONDS);
                throw new AssertionError("尚未允许完成");
            } catch (TimeoutException expected) {
                System.out.println("超时后 isDone=" + result.isDone());
            }
            System.out.println("cancel=" + result.cancel(true));
            decide.countDown();
            finished.await();
            System.out.println("已取消=" + result.isCancelled()
                    + " 已记账=" + ledger.get());
            try {
                result.get();
            } catch (CancellationException expected) {
                System.out.println("无法再从 Future 取回结果");
            }
        } finally {
            decide.countDown();
            pool.shutdownNow();
        }
    }
}
```

为什么能预测第一行一定是 `false`？主线程要等 `get` 返回或者抛异常才会打开 `decide`。任务在此之前不能完成。即使把等待时间从 1 ms 改到 1 秒，仍然超时。这个实验把操作顺序从机器性能里分离出来了。

标准线程池采用的 Future 在这个交错下接受取消请求。最后能同时观察到 `已取消=true` 和 `已记账=1`。主线程等的是 `finished`，它由任务在业务动作结束后的 `finally` 中释放。若把这一行替换成轮询 `isDone()`，主线程可能先读到 0，误以为没有发生业务效果。更麻烦的是，假如允许任务在开始前被取消，任务体根本不会进入，放在任务内部的 `finally` 也没有机会释放闩锁。本例用 `sent.await()` 排除了这种情形。

这个故意忽略取消直到外部操作结束的循环只用于反例。普通可取消的本地计算应在安全边界响应中断，退出并释放占用的资源。遇到已发往远端的写操作，要另行确认其结果。还要注意 [Future 的接口约定](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html) 与具体实现之间的差别，不能把这里对标准线程池的观察直接套给任意异步框架。

<!--lab:jc-case-->

#### 给队列里的任务也算一份截止时间

线上超时常常发生在没人执行任务的时候。把线程池缩成 2 个工作线程，队列里已有 4 个任务，刚开始运行的两个任务也都需要 35 ms。新任务与它们同价，队列先进先出，不扩容，忽略调度开销。

| 时段 | 工作线程 1 | 工作线程 2 | R417 的位置 |
|---|---|---|---|
| 0–35 ms | A | B | 排在 C、D、E、F 之后 |
| 35–70 ms | C | D | 排在 E、F 之后 |
| 70–105 ms | E | F | 队首 |
| 105–140 ms | R417 | 空闲 | 已开始，调用方已超时 |

即使审核耗时严格等于 35 ms，百分之百符合单次调用预算，排队后的总时延仍达 140 ms。把队列长度从 4 改成 40 可以让这次提交更容易被接纳，也可以让更多请求在失效后才开始。要同时记录提交时刻、开始时刻、写入前的剩余预算和最终影响的行数，单看线程池拒绝计数推不出这张表。

在同一个 JVM 中可把入口的 `System.nanoTime()` 和允许的总时长传到工作线程，按 `budgetNanos - (System.nanoTime() - started)` 算剩余时间。第一次取连接前检查一次，进入昂贵操作前再检查一次。传到另一台机器要约定剩余预算和传输耗时的处理，不能直接让对方比较这台机器的 `nanoTime` 数值。即使最后一次检查通过，线程仍可能在检查后暂停，所以这也无法替代数据库幂等约束。

#### 交付给下一班的处理表

| 可以证明的状态 | 对顾客说什么 | 服务端要做什么 |
|---|---|---|
| 任务在受理前就被拒绝，且没有其他同号请求 | 这次提交未受理 | 限流，保留原有请求号供重试 |
| 已受理，业务结果未知 | 正在确认订单 | 用原请求号查权威记录，避免自动换号 |
| 查到同号同参数的已提交订单 | 展示原订单 | 返回原订单号，禁止重复扣减 |
| 已确认没有业务效果，过期任务也不能再提交 | 本次未成功 | 按产品约定允许重试或重新报价 |

如果使用 [ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) 的静默丢弃策略，提交者可能拿到一个永远不会完成的 Future。若改成让提交线程执行，网关事件循环又可能被慢任务占住。请在纸上把这两种策略分别代入表格。前一种缺少可靠的拒绝信号，后一种改变了执行线程和隔离边界。对于需要明确反馈的订单入口，显式拒绝并记录请求号通常更容易核实。

复盘还差最后一块时间证据。工作线程没有运行的那 60 ms，会不会是 JVM 把所有线程都停下来了？

> **跨书实训 2 / 8**　[上一篇 · 机器很闲，订单线程为什么等了 60 毫秒](04-操作系统.md#case-417)　·　[下一篇 · 一张延迟曲线能给垃圾回收定责吗](03-JVM.md#case-417)

## 18. 高频自测题与参考资料

### 18.1 闭卷推演，一次超时引出的六个故障

先遮住后面的解析。你接手的判题服务有三台副本，每台四个工作线程和一个容量为八的 FIFO 队列。每个副本有一个本地在途表。当前实现可以简化成下列伪代码。每个独立问题都从原始版本出发。

```text
请求到达
    把用户放入 ThreadLocal
    若表中没有 key
        建立共享结果 f，写入表
        提交评测任务
            读取 ThreadLocal 确定租户
            若 free 大于零，原子减一
            向同一个池提交两份子评测，依次 get
            写入数据库，完成 f
            归还 free，删除 key
    返回表中结果并直接设置 100 ms 超时
```

1. 写出两个请求在同一副本得到两张凭证的交错。再写出完全没有并发也可能取不到凭证的执行。
2. 假设 free 是 AtomicInteger，数据库最多允许全站 6 路。单副本怎么超卖？三台副本各用六张 Semaphore 票又会怎样？
3. 四个父任务都已运行，每个先提交两项再等待。此时队列长度、活动线程、CPU 和拒绝统计可能同时呈现什么现象？
4. 用户甲开始等待，90 毫秒后乙加入同一凭证。甲到时后乙还能享有从自己加入时起算的完整 100 毫秒吗？数据库写入是否因此停止？
5. 运维把拒绝策略换成 CallerRunsPolicy，有些测试忽然能读到正确租户，能否说明修复有效？
6. 现在要求用户重试不会二次扣费，进程重启后仍能查询。仅替换 ConcurrentHashMap 的方法够不够？写出恢复过程。

### 18.2 逐条把错误定位到一个动作

**第一题，登记和回取之间都存在窗口。** 甲乙依次判空，都创建新对象，甲写 F1，乙覆盖成 F2，若两者各自派发就重复工作；若甲最后再查表还可能拿走 F2，使 F1 的错误难以追踪。单请求也可能遇到工作线程飞快完成并删除，入口最后一次 get 得到 null。先 putIfAbsent 选择凭证，保留局部变量，返回它的只读视图。清理用带值的 remove，拒绝也完成凭证。

**第二题，操作范围和部署范围各错了一层。** 两人都读到 1，再各减一，单机就能到 -1。用 CAS 循环或信号量把检查与借用合在一起，失败时不得继续执行或归还未借的票。三台各六票合计可能 18 路。固定三副本时可保守切成每台两份，但滚动发布期间要核实实际副本数，闲置配额也无法自动转移。若要全局共享，优先在实际资源入口集中限制并定义超时与故障回收。

**第三题，拒绝数为零也能彻底停住。** 四个父任务各投两项，正好装满八个位置，尚未发生第九次入队。四个 worker 仍算活跃，实际都在等子任务，CPU 可以很低。此时盲目扩大队列使更多任务接受后被困。改为异步组合，让父工作释放线程，或安排独立子任务执行资源并审查反向依赖。若把所有层都改成虚拟线程，父任务持有数据库许可等待子任务取相同许可的环仍需拆掉。

**第四题，给谁设的超时就改变谁的结局。** 若两人对同一 CompletableFuture 直接 orTimeout，先到的定时动作可能在乙只等了 10 毫秒时把共享结果异常完成。后来的真实 complete 会返回 false，仍然可能已经写库。每位观察者在副本视图上设置独立期限，服务方另有任务总期限。数据库层按键处理重试，不根据 HTTP 超时推断回滚。

**第五题，执行位置改变掩盖了上下文丢失。** 池未饱和时工作线程看自己的表，可能为空或残留旧值；饱和后提交线程代跑，恰好读到入口设置的用户。一次运行成功反而说明程序依赖调度。把租户和业务键作为不可变任务参数，在入口校验，日志上下文单独捕获与恢复。两种路径都要测试，关闭时还要验证未运行任务的归宿。

**第六题，先确定承诺持久化的时刻。** 使用租户与业务号的唯一约束，在提交事务中登记输入摘要和待办。重复键读现有记录，摘要不同则报告冲突。工作者条件领取任务并得到新代号，写回时核对代号，避免超时后旧执行者覆盖新结果。若账本和结果同库，把按业务键唯一的扣费流水和结果更新放入同一事务。若外部计费系统独立，用可恢复事件和对方支持的幂等键，超时后查询确认。后台扫描未完成工作，恢复时允许重新计算，仍约束最终业务效果。若对方既不支持幂等也不能查询，单靠本地锁无法证明外部只扣一次。

### 18.3 第二轮，把源码说成可检验的预测

**内存题。** 线程甲运行 `data=42; flag=true;`，乙先读 data 存到 x，再读 volatile flag 为真。能否断言 x=42？把 data 改成 AtomicInteger 能否改变结论？

不能。乙先读 0，甲完成两次写，乙再读 true 就是一条合法的顺序执行。即使第一次读替换成原子 get，也没有让它挪到接收发布之后。正确顺序是先读标志再读数据，并限制发布后写入。若不断更新规则，直接发布不可变快照更清楚。

**同步器题。** A 连续 lock 两次，B 已入队。A 第一次 unlock 后，B 是否一定从 park 返回？第二次之后呢？B 能否先于新来的 C 进入？

正常重入计数从 2 降到 1，未完全释放，不要求唤醒。即便因中断或虚假返回醒来也不能据此进入。第二次降到零才触发释放通知逻辑，B 可能尚未真正 park，也可能需要等调度。非公平路径下 C 可能先成功，公平路径还要看 C 使用的是不是允许插队的无参 tryLock。

**版本题。** 哪些说法经不起换版本？“每次进入 synchronized 先偏向”“AQS 一定把前驱设成 SIGNAL”“虚拟线程在所有 JDK 中只要进监视器就钉住”“JDK 21 的结构化并发直接使用 JDK 25 的 open”。

四句都不能当作跨版本契约。先讲互斥与释放可见性，再交代偏向锁的历史；讲队列时指出具体标志属于哪一代实现；分析钉住时分别检查运行版本、阻塞位置和业务锁持有时长；预览 API 需要匹配编译器和运行时。版本信息缺席时，先回答语义，再说明哪部分需要补版本。

**容量题。** 生产报告显示平均队长 30，成功吞吐每秒 500 项。能直接宣布平均排队 60 毫秒吗？若另有每秒 100 个排队后取消的请求呢？

只有队长统计和通过速率对应同一稳定边界才能相除。如果 500 项全部经过队列，另有 100 项入队后取消，且没有其他出路，队列总离开率约每秒 600，全部入队者平均停留约 50 毫秒。单独成功者等多久还需要分组统计。若有首任务直接交接跳过队列，连 500 这个数都不能原样套用。

### 18.4 三十分钟复习路线

前十分钟在纸上重画 Lost、Generation 和 AQS 等待窗口，分别圈出丢更新、历史变化和可能遗漏通知的位置。第二个十分钟默写 Saturation 的五次提交，解释为什么后到者先执行，给每次拒绝安排凭证结局。最后十分钟拿 Cycle 的等待图和 Load 的结果做诊断，先指出能确定的事实，再给出下一项能排除某个假设的测量。

自评时把每个答案拆成四格。第一格写共享的对象与保护范围，第二格给一条具体交错，第三格说明保证来自哪条语言或库契约，第四格列出取消、拒绝或版本变化后仍需补的处理。某一格填不出来，就回到对应实验改一行代码，先预测再运行。

### 18.5 按问题查资料

* 判断一条读是否合法，查 [JLS 第 17 章](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html#jls-17.4)。跨线程交接再查 [并发包的内存一致性条款](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html)。读 API 时留意正常返回、成功获取和对应元素这些限定词。
* 需要解释具体竞争窗口，下载与运行环境匹配的 OpenJDK 源码或直接阅读 JDK 的 lib/src.zip。先从使用者 ReentrantLock 到同步器，再从 ThreadPoolExecutor.execute 到 getTask。把实现中的快捷分支与必须保障的公共行为分开做笔记。
* 复查虚拟线程演进时按 [JEP 444](https://openjdk.org/jeps/444)、[JEP 491](https://openjdk.org/jeps/491)、[JEP 505](https://openjdk.org/jeps/505)、[JEP 506](https://openjdk.org/jeps/506) 阅读，分别核实线程、监视器、任务作用域和上下文绑定。
* 深入并发设计可读 Brian Goetz 等的《Java 并发编程实战》，着重对照安全发布、任务取消和活跃性；方腾飞等的《Java 并发编程的艺术》适合配合历史实现阅读。《Effective Java》第 3 版并发章节和阿里巴巴《Java 开发手册》适合做代码审查练习，逐条写出规约防范的失败方式。
* 查缺补漏可用 [JavaGuide 并发专题](https://javaguide.cn/java/concurrent/) 和 [并发面试题整理](https://interview.javaguide.cn/java/java-concurrent.html)。涉及底层字段与默认行为时回到目标版本核实。若要进一步研究极少出现的内存交错，可用 [OpenJDK jcstress](https://openjdk.org/projects/code-tools/jcstress/) 设计允许与禁止结果；微基准使用 [JMH](https://openjdk.org/projects/code-tools/jmh/)，把预热、进程隔离与结果消费纳入实验。微基准不能替代整条请求链的过载与恢复测试。

最后回到那次重复点击。现在你应当能把两次请求的等待、一次或多次实际执行、最终唯一的扣费记录分别画出来。若三条线上每一次取得资格、每一次交接和每一个失败出口都能找到负责它的代码，这份并发设计才有了可以审查的依据。
