# JVM：内存区域、垃圾回收与类加载

订单页上有一句很便宜的计算，单价乘数量。第一次报价要等规则类初始化，第十万次报价可能连临时对象都没有真正造出来。某天团队给报价加了审计，乘法一行没动，进程却开始频繁停顿。我们沿着这三次报价研究虚拟机。

## 1. 怎么用这份笔记

准备一个完整 JDK、一张纸和一个空目录。会写类、循环，知道引用可以赋值给另一个变量，就可以开始。全书用整数分计价，省去浮点舍入干扰。所有程序只在本地调用方法模拟请求，不用数据库、框架或网络。每段带 `public class` 的完整程序按类名存为同名 Java 文件，命令在该目录执行。`javac --release 17 -g 文件名.java` 保留调试表，`java 类名` 运行。代码片段、推演和日志另有说明。

建议第一次读时让纸上始终留着三列。第一列写“当前走到哪条指令”，第二列写“谁还指着这块数据”，第三列写“我用什么证据知道”。读到一处结论就尝试盖住第三列重建它。例如，看到 `new` 能证明 class 文件要求创建对象，要证明机器最终向堆申请了多少字节，还得做分配观测。能分清这两种证据，就不容易把优化猜测当成生产事实。

| 学习轮次 | 动手产物 | 合格标准 |
|---|---|---|
| 第一次走请求，读 0、1、2、7 | 手抄一段字节码，标出类初始化和构造器 | 能解释为何读常量没有启动规则引擎 |
| 第二次跟踪引用，读 3 至 6 | 画出审计开启前后的根路径，计算复制预算 | 能找出一次年轻代回收不能漏掉的旧对象字段 |
| 第三次值班，读 8 至 11 | 对照两份日志，写出一条可被推翻的故障假设 | 能说清执行诊断命令的代价，给出修复验收条件 |

主讲 **Java SE 17 语义和 OpenJDK HotSpot 17**，源码链接固定到 OpenJDK 17 GA，发行版补丁可能改变实现。运行新 JDK 时，`--release` 只约束编译目标和可用 API，并不会把正在工作的收集器、布局或日志降级。JDK 8 的历史题、21 以后的分代 ZGC 和 25 的对象头另作说明。实验中的小堆专为放大现象，故障程序请单独开进程，先读清退出方式。全书 MiB 指 2 的 20 次方字节，时延用毫秒，速率按墙钟时间算。

## 目录

沿着左列阅读，遇到线上现象也可以从中间一列切入。最后一列是读完应当能独立完成的工作。

| 入口 | 现场问题 | 验收 |
|---|---|---|
| [2. 学习地图：JVM 考什么](#2-学习地图jvm-考什么) | 第一次为何不同 | 跑出两种生命周期 |
| [3. 运行时数据区](#3-运行时数据区) | 一次调用带走了什么 | 还原操作数栈 |
| [4. 对象的创建、内存布局与访问](#4-对象的创建内存布局与访问) | 数组为何比负载大 | 手算对齐并测量 |
| [5. 垃圾回收基础：哪些对象需要回收](#5-垃圾回收基础哪些对象需要回收) | 请求结束还活着吗 | 排除假根路径 |
| [6. 垃圾回收算法与分代收集](#6-垃圾回收算法与分代收集) | 能只收一小块吗 | 模拟搬迁和漏标 |
| [7. 垃圾收集器：Serial 到 ZGC](#7-垃圾收集器serial-到-zgc) | 并发为何仍停顿 | 区分暂停和等待 |
| [8. 内存分配与回收策略](#8-内存分配与回收策略) | 临时对象去了哪 | 比较分配与晋升 |
| [9. 类加载机制与双亲委派](#9-类加载机制与双亲委派) | 插件为何不能转换 | 重现类型隔离 |
| [10. JVM 工具与常用参数](#10-jvm-工具与常用参数) | 首先采什么 | 对齐一次回收 |
| [11. OOM 排查实战](#11-oom-排查实战) | 哪个额度耗尽 | 区分堆、元空间和本地资源 |
| [12. JVM 调优思路与案例](#12-jvm-调优思路与案例) | 改动真的有效吗 | 设计对照和回滚 |
| [13. 高频自测题与参考资料](#13-高频自测题与参考资料) | 如何应对追问 | 从现象论证到验证 |

---

## 2. 学习地图：JVM 考什么

### 2.1 先让一次请求跑完

产品要求报价结果立刻返回，审计可选。工程师先写了一个内存版，把需要审计的报价放进列表，打算稍后批量写出。先别急着找漏洞，逐行看它做了哪些承诺。

```java
import java.util.ArrayList;
import java.util.List;

public class Quote {
    static final List<Ticket> audit = new ArrayList<>();

    static class Rules {
        static final int VERSION = 7;
        static int fee = read();
        static int read() {
            System.out.println("load fee");
            return 3;
        }
    }

    static class Ticket {
        final int cents;
        final byte[] detail;
        Ticket(int cents, int bytes) {
            this.cents = cents;
            this.detail = new byte[bytes];
        }
    }

    static int price(int unit, int count) {
        return Math.addExact(Math.multiplyExact(unit, count), Rules.fee);
    }

    static int handle(int unit, int count, boolean keep) {
        Ticket t = new Ticket(price(unit, count), 4096);
        if (keep) audit.add(t);
        return t.cents;
    }

    public static void main(String[] args) {
        System.out.println(Rules.VERSION);
        System.out.println(handle(120, 2, false));
        System.out.println(handle(120, 2, true));
        System.out.println(audit.size());
    }
}
```

```bash
javac --release 17 -g Quote.java
java Quote
javap -c -v -p Quote
```

控制台依次出现 `7`、`load fee`、`243`、`243`、`1`。请在纸上给每一行找一条打印语句。最容易错的是第二行，外层的 `println` 要先算出参数，参数求值需要读 `fee`，初始化里的打印先发生。`VERSION` 在编译时已经有答案。再启动一次进程还会看到那行提示，连续两次调用却只出现一次。将来的插件实验会进一步缩小“一次”的范围。

这里故意用了 `Math.multiplyExact`。把第一次调用的 `120` 改成 `Integer.MAX_VALUE`，乘法溢出抛出 `ArithmeticException`，不会悄悄算成负价格；在这次全新运行中甚至来不及读 `fee`。还没执行构造器，是否已经执行过 `new` 指令？把这个疑问留到反汇编。示例假定数量、单价已经校验，使用单线程列表只为看清引用方向，生产共享写入还需要并发控制和持久化协议。

### 2.2 从源文件到一次返回

`javac` 为外部类和两个嵌套类分别生成 class 文件。可以把 class 文件想成一种带类型信息、指令和引用表的二进制格式。字节码给出如何算，引用表记录要找谁。磁盘里没有写死这次运行中列表对象的地址。启动器选择入口，虚拟机借助加载器取得类定义，检查格式和指令是否合法，为运行做准备。直到程序主动使用某些类，初始化才必须完成。解析某些符号可以更早，也可以推迟，不能把所有类想成开机时一次性加载完毕。

```mermaid
sequenceDiagram
    participant M as main
    participant Q as handle
    participant R as Rules
    participant H as 堆
    M->>Q: 120 × 2
    Q->>H: new Ticket
    Q->>R: 首读 fee
    R->>R: 初始化
    R-->>Q: 3
    Q->>H: 构造并关联数组
    opt 开审计
        Q->>H: 列表记录引用
    end
    Q-->>M: 243
```

图中画的是字节码语义，略去 `price` 这一层调用。HotSpot 可以先解释执行，收集分支走向、接收者类型等信息，热点方法经分层编译后用本地机器码执行。常见的 C1 较快生成代码并可收集信息，C2 可以花更多时间内联、消除冗余检查。长循环还可能通过 OSR 在方法没返回时切入已编译循环。某个“这里只会出现一种实现”的优化假设失效时，虚拟机可反优化，恢复解释执行所需状态。这里的热度与触发策略由实现决定，运行两次 `handle` 并不保证发生编译。

用 `java -Xint Quote` 再跑，观察功能输出。解释模式方便核对语义，却改变了性能。用 `java -Xlog:class+load=info,class+init=info Quote`，筛出含 `Quote` 的记录，对照 `load fee`。共享归档、启动器和系统类会带来大量无关行。把类加载消息当作初始化成功证据，会漏掉第 9 章的故障。

#### 把正在运行的文件和正在读的文件对上

第一次跟读时，最难发现的错误是改过源代码，运行结果却来自另一份 class。做一个可以自证的构建。以下命令在包含 Quote.java 的实验目录执行，使用两个从未用过的输出目录。后面的章节仍可照原命令在当前目录编译。

```powershell
javac --release 17 -g -d debug17 Quote.java
javac --release 17 -g:none -d bare17 Quote.java
Get-ChildItem debug17
javap -classpath debug17 -sysinfo -p -v Quote
javap -classpath bare17 -sysinfo -p -v Quote
java -cp debug17 "-Xlog:class+load=info:file=origin.log" Quote
Select-String -Path origin.log -SimpleMatch 'Quote'
```

先指认三个文件。`Quote.class` 能描述外部类里有哪些成员类，却不装着两个成员类的全部指令。要看数组在哪里分配，继续执行 `javap -classpath debug17 -c -p 'Quote$Ticket'`。单引号很重要，PowerShell 在双引号里会尝试展开美元符号开头的变量，结果可能让你又读了一遍外部类。类名交给启动器时不写 .class 后缀，指定类路径时写包目录的根。这里没有包名，所以根下直接就是这三个文件。

接着比三个位置。`Classfile` 后面是反汇编器实际读的路径，日志的 source 给出本次加载来源，两者的目录应对应。`major version` 都应为 61，对应 Java 17 的普通 class。最后，找到 price 的 Code 区，两份都能看见乘法调用，只有带调试信息的版本给出参数名与源行对应表。把 bare17 版本的乘法改错的说法无法解释这个差异，编译器只是省了供人定位的资料。可按 [javap 选项](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html) 和 [class 文件版本表](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html#jvms-4.1) 逐项核对。

再做一次刻意的错配。在一份单独副本中把手续费改为 4，重新编译到 bare17，保持 debug17 原样。在 Windows 上分别执行 `java -cp "debug17;bare17" Quote` 和 `java -cp "bare17;debug17" Quote`，其他常见 Unix 环境把分隔符改为冒号。这里两个目录都是普通应用类路径，均包含完整的一组类。前者两次 243，后者两次 244。现在只反汇编外部类的 price，能看出到底收几分吗？两边都读同一个名字的字段，区别在实际加载的 Rules 的 read 方法中。追到最终提供数据的那份文件，才算解释完差异。以后在模块、容器或插件环境里，再给文件加一列“谁定义了这个类”。

### 2.3 两次完全相同的价格，留下不同的账

第一次把一个整数送回调用者。整数不反向指向保存它的对象。若没有其他引用，即便 `Ticket` 和数组实际分配过，调用结束后它们也可以失去可达性。第二次，列表持有一条新的边。外层 `Quote` 仍被应用使用，静态字段持有列表，列表的内部数组持有票据，票据持有明细。没有任何代码会在“业务已经返回”这个时刻自动删除列表项。

假设每秒保留 256 张，每张明细 4096 字节，光明细的净增量就是 1 MiB/s。一分钟后至少 60 MiB。第一版只有一个读者，没有消费者，所以这里可以用流入速率直接推存量。若写出线程每秒成功确认并移除 240 张，持续有积压时净增量降为每秒 16 张，约 3.75 MiB/min。若队列已空，不能继续减到负数。稍后我们会把这笔账拿去和 GC 日志核对。

| 问题 | 观测量 | 常见误读 |
|---|---|---|
| 每秒造多少 | 分配字节增量除以时间 | 净占用不变就没有分配 |
| 有多少仍需保留 | 可比回收后的占用、根路径、待写数量 | 当前 used 全是活对象 |
| 进程还吃得下吗 | 容器记账、驻留页、各内存池与余量 | 设置了 Xmx 就限制住进程 |
| 用户等了多久 | 到达至响应的分布、排队与暂停时间线 | 平均暂停等于请求 P99 |

### 2.4 第一份作业

把第二次调用也改成 `false`，再把数组改为 8192 字节。预测输出和内存，说明哪些预测能用 `println` 证明。

**推演。** 规则依旧读一次，两次价格都为 243，最后一行变成 0。两次逻辑上的数组负载合计从 8192 变成 16384 字节，列表最终保留的明细负载从 4096 降为 0。打印只能直接验证价格、初始化副作用和列表长度；堆上是否还躺着待回收的数组、编译器是否省掉分配，都不能从最后一行推出。后面每次做实验都要给结论加上这样的证据边界。

## 3. 运行时数据区

### 3.1 把一次乘法放进线程

设两个平台线程同时给不同订单算价。它们可以共用 `price` 的代码和同一个 `Rules`，但各自的单价、数量、算到哪一步都不能互相覆盖。[JVMS 第 2 章](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-2.html)从这种执行需求规定了抽象数据区。先画归属，再问具体用哪一片物理内存实现。

```mermaid
flowchart LR
    %% narrow: TD
    subgraph T["线程 A"]
        P["pc"]
        F["price 帧"] --> C["handle 帧"]
    end
    subgraph U["线程 B"]
        B["自己的帧链"]
    end
    F --> K["Quote 运行时常量池"]
    B --> K
    C --> O["Ticket 实例"]
    O --> D["byte 数组"]
    K --> M["已解析的成员信息"]
```

* **pc 寄存器**记录当前线程执行的 JVM 指令位置。执行 native 方法时规范规定其值未定义。把它类比书签即可，别假定它永远对应源码行，一个源代码行可以生成许多条指令。
* **Java 虚拟机栈**承载一次次调用的帧。调用进入压帧，正常返回或异常向外传播时离开。规范允许帧在堆上分配，也不要求栈内存连续。**本地方法栈**服务于 native 等执行需要，HotSpot 的平台线程可以在同一底层线程栈上交替出现 Java 和本地帧。
* **堆**是所有线程共享的实例与数组的逻辑分配区。共享只说明可被多个线程访问。线程 A 的局部变量引用一个堆对象，并不自动把引用交给线程 B。
* **方法区**保存每个类的结构，如字段与方法资料、方法代码和运行时常量池。它在规范中逻辑上属于堆，具体放在哪里由实现决定。运行时常量池按类或接口建立，帧持有指向当前方法所属类运行时常量池的引用，为动态链接提供上下文。

线程私有和数据私有是两回事。两个请求各自在局部变量中保存 `audit` 的引用副本，仍然可能同时改同一个列表。解决可见性、有序性和数据竞争，要回到 Java 内存模型的 happens-before 关系。调大栈、启用并发收集器都不会给 `ArrayList.add` 加锁。

### 3.2 反汇编就是一份可执行的算草

在第 2 章的输出里找 `static int price`。以下用符号名代替会随编译改变的常量池编号，右侧中括号列出**操作完成后**的栈，最右是栈顶。

```text
descriptor: (II)I
stack=2, locals=2, args_size=2
0: iload_0                       [120]
1: iload_1                       [120, 2]
2: invokestatic multiplyExact    [240]
5: getstatic Rules.fee:I         [240, 3]
8: invokestatic addExact         [243]
11: ireturn                      []
```

调用者先把两个参数按顺序压上自己的操作数栈。进入静态方法，参数落到被调用者的局部变量表第 0、1 槽。`iload_0` 复制槽中的值，槽仍在。`invokestatic` 根据描述符知道取走两个 int，把运算结果送回一个 int。`getstatic` 不需要对象接收者，第一次执行可能先完成类初始化，原来的 240 仍要保存。`ireturn` 将整数交给上一帧，这一帧的工作结束。

为什么偏移量从 2 跳到 5？指令本身一个字节，后面两个字节合成常量池索引。偏移量按字节计。`stack=2` 是这段代码操作数栈所需的最大深度，和调用了几层方法无关。`locals=2` 也无法折算成固定的本机帧字节数。帧还需要支持返回、动态链接、异常处理，编译器可能把值放在寄存器中，甚至把几个方法内联到一起。

试着给实例方法 `long bill(int unit, long n, Object ctx)` 排槽。第 0 槽是 `this`，1 是 unit，2 和 3 是 n，4 是 ctx。long 和 double 占两个局部变量槽，在操作数栈深度中贡献两个单位。引用即使在某台机器上是 64 位，也只占一个这样的槽。编译时不再重叠的变量生命周期还可以复用槽。`javap -l` 的 LocalVariableTable 是可选调试信息，去掉 `-g` 也不会让局部变量机制消失。

<!--lab:vm-frames-->

#### 从一个有汇合点的例子反推 stack 和 locals

直线程序容易给人一个错觉，照着输出从上往下把每条指令都算一次就行。报价现在允许缺省手续费。数组为空时取 3，否则取第一个元素。请先在纸上为两条路径分别求和，再打开反汇编。

```java
public class Flow {
    static long total(int[] fees, long base) {
        int extra = fees.length == 0 ? 3 : fees[0];
        return base + extra;
    }
    static int guarded(int[] fees) {
        try {
            return 100 / fees[0];
        } catch (ArithmeticException e) {
            return -1;
        } catch (RuntimeException e) {
            return -2;
        }
    }
    public static void main(String[] args) {
        for (int[] f : new int[][]{{}, {0}, {4}})
            System.out.println(total(f, 240) + "/" + guarded(f));
        System.out.println(guarded(null));
    }
}
```

执行 `javac --release 17 -g Flow.java` 和 `javap -v -p Flow`。不用从第一行常量池开始读。搜索 total 的声明，确认紧跟的是 `([IJ)J`。从左向右吃完一个类型再读下一个。左方括号和 I 合为一个 int 数组类型，J 是 long，右括号以后还有一个 J。数组即使有一万个元素也只把一个引用放在槽 0，base 占 1、2，extra 从 3 开始。下面是本例 javac 的指令，给跳转处多留一列。

```text
位置   指令          执行后栈上的值          下一位置
 0    aload_0       [fees]                  1
 1    arraylength   [长度]                  2
 2    ifne 9        []                      非零去 9，否则去 5
 5    iconst_3      [3]                     6
 6    goto 12       [3]                     12
 9    aload_0       [fees]                 10
10    iconst_0      [fees,0]               11
11    iaload        [fees[0]]              12
12    istore_3      []                     13
13    lload_1       [base]                 14
14    iload_3       [base,extra]           15
15    i2l           [base,(long)extra]     16
16    ladd          [和]                   17
17    lreturn       []                     返回
```

沿空数组走，2 消耗长度 0，5 压入 3，6 直接跳到 12。沿非空数组走，2 消耗非零长度，9 再取一次数组引用，因为第一次取出的引用已经被 arraylength 消耗了。11 弹出下标和数组引用，压回元素。两路抵达 12 **之前**，栈里都恰有一个 int。它们的具体值可以不同。若把 6 想象成直接落到 9，第二路上会多垫一个 3，抵达同一条指令时高度就不一致。验证器需要能为这个入口给出统一的类型状态。

容易漏算的是 15。数值 4 变成 4L 后纸上仍只有两项，但 base 和转换后的 extra 各占两单位，最高峰为 4。16 消耗四单位，压回两单位，17 再拿走两单位。检查 `stack=4, locals=4`。两者恰好相等纯属巧合。若把计算换成 `return base;`，保留 extra 的赋值，常见 javac 输出仍要四个局部槽，操作数栈最多只需两单位。比较时留意编译器是否保留了数组访问，它可能抛异常。

再回头看 `StackMapTable`。这里常见第一条 same 帧对应 9，沿用初始局部类型并给出空栈。下一条带一个 int 的帧对应 12。若看到 frame_type 为 66，先从 66 减 64 得偏移增量 2，再用上一位置 9 加 2 **再加 1**，还原 12。第一帧从隐含的初始位置 −1 起算。不要把 66 当作指令位置。局部变量调试表里 extra 的有效范围通常从 13 才开始，恰好是写槽之后。验证表、变量名表、实际运行时的值，这三者现在可以分别指出来了。编码见 [JVMS 4.7.4](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html#jvms-4.7.4)，每条指令的弹压规则见 [JVMS 6.5](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-6.html#jvms-6.5)。

最后运行 `java Flow`，应有 `243/-2`、`240/-1`、`244/25`、`-2`。斜杠右侧故意保留了两条不同的异常路线，稍后再拆。

### 3.3 沿着一条 Fieldref 找字段

```text
Fieldref       #A.#B
  #A Class           -> Utf8 Quote$Rules
  #B NameAndType     -> Utf8 fee + Utf8 I
```

这是一棵索引树，实际的 A、B 为数字。`Quote$Rules` 是二进制名称在这里的表示，`I` 表示 int，`[B` 是 byte 数组，`Ljava/lang/String;` 是对象引用。方法描述符 `(IIZ)I` 表示接收两个 int 和一个 boolean，返回 int。方法重载选择已经反映在符号引用中。对虚方法，解析出被引用的方法后，执行时仍可能根据接收者实际类型选择覆盖实现。解析和动态分派回答的是两个问题。

磁盘常量池的 `Utf8` 条目可以描述名字、描述符或文字内容，不能每看到一个就数作一个堆里的 String。运行时常量池可以保存解析结果。字符串字面量还涉及驻留语义，同值字面量共享规范化的字符串实例。下面的实验把三个容易同名的“池”拆开。

```java
public class PoolProbe {
    public static void main(String[] args) {
        String a = "quo" + "te";
        String b = new String("quote");
        String c = args[0] + "te";
        System.out.println(a == "quote");
        System.out.println(a == b);
        System.out.println(a == c);
        System.out.println(a == c.intern());
        System.out.println(a.equals(c));
    }
}
```

运行 `java PoolProbe quo`，依次是 true、false、false、true、true。第一行的拼接是常量表达式，第三行需要运行时输入，最后一行比较内容。`intern` 返回规范化引用，原变量 c 并未被重新赋值。用 `javap -v PoolProbe` 找 `ldc` 与 `invokedynamic`，在常见 javac 17 输出中后者连接字符串拼接调用点，BootstrapMethods 给出引导方法。此处的 bootstrap method 与启动类加载器是两个概念。可对照 [class 文件的常量池格式](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html#jvms-4.4)。

#### 调用点先选签名，接收者再选实现

设规则库原本支持任何 Number，会员规则专门处理 Integer。读者常预言只要金额对象实际是 Integer，运行时总会自动走最精确的重载。让两个引用装同一个对象，只改变编译器在调用处能看到的类型。

```java
public class SelectFee {
    static class Base {
        int fee(Number x)  { return 1; }
        int fee(Integer x) { return 2; }
    }
    static class Vip extends Base {
        @Override int fee(Number x) { return 3; }
        int parent(Number x) { return super.fee(x); }
    }
    public static void main(String[] args) {
        Vip v = new Vip();
        Base b = v;
        Integer i = 120;
        Number n = i;
        System.out.println(b.fee(n));
        System.out.println(b.fee(i));
        System.out.println(v.parent(i));
        System.out.println(((Base)v).fee((Number)i));
    }
}
```

按开头的约定编译，执行 `javap -p -c -s SelectFee 'SelectFee$Vip'`。先遮住输出数字，给每条调用写下括号内的类型。第三行要再进入 parent 看一次。表中省略包名。

| 表达式 | 编译时确定的入口 | 本次怎样到达方法体 | 值 |
|---|---|---|---:|
| b.fee(n) | Base.fee(Number) | invokevirtual 在 Vip 找到覆盖 | 3 |
| b.fee(i) | Base.fee(Integer) | Vip 未覆盖这个签名，沿用 Base | 2 |
| v.parent(i) 内部 | Base.fee(Number) | invokespecial 按 super 调用 | 1 |
| 转型后再调用 | Base.fee(Number) | 接收者实际仍是 Vip | 3 |

为什么最后一行转了两次却只有一次改变结果选择？把 v 当成 Base 使用没有造出新的 Base 实例。把 i 显式看作 Number 却改变了重载解析时的候选适用性。编译器不允许把任意 Number 隐式缩为 Integer，因而只能选较宽的形参。到了运行时，虚拟机无须遍历所有同名重载再比较实参。对照 [JLS 15.12 的两个阶段](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12) 与 [JVMS 5.4.6 方法选择](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html#jvms-5.4.6)。

把 Vip 的覆盖改为 `int fee(Integer x) { return 4; }`，删去原来的 Number 覆盖，保留 parent。答案应变成 1、4、1、1。main 的调用描述符无须变化。若改动后声称“重载也在运行时决定”，请找出第一条调用在哪一步获得了尝试 Integer 入口的机会。它从来没有这个步骤。

#### 泛型接口的调用点为什么找得到一个看似不存在的方法

现在不让每个规则都接收 Number。文本规则只接受字符串，调用者希望拿回的也是字符串。先假定自己是编译器，只生成开发者亲手写的两个 apply 声明，看看会缺什么。

```java
public class Bridge {
    interface Rule<T> { T apply(T x); }
    static class Text implements Rule<String> {
        public String apply(String x) {
            System.out.println("body");
            return x.trim();
        }
    }
    static String run(Rule<String> r, String s) {
        return r.apply(s);
    }
    public static void main(String[] args) {
        Rule<String> r = new Text();
        System.out.println(run(r, " 243 "));
        Rule raw = r;
        try {
            raw.apply(9);
        } catch (ClassCastException e) {
            System.out.println(e.getStackTrace()[0].getMethodName());
        }
        for (var m : Text.class.getDeclaredMethods())
            System.out.println(m.getParameterTypes()[0].getSimpleName()
                    + "/" + m.isBridge() + "/" + m.isSynthetic());
    }
}
```

```powershell
javac --release 17 -g -Xlint:unchecked Bridge.java
javap -c -v -p 'Bridge$Rule' 'Bridge$Text' Bridge
java Bridge
```

保留那条 unchecked 警告。它指出主动放弃类型检查的位置。先只读 Rule 的描述符。T 没写上界，擦除后用 Object 表示。若声明为 `T extends Number`，就要用 Number，多个界取最左界的擦除。泛型声明还可由 Signature 属性保存，工具能读回某些泛型信息。这与虚拟机用描述符匹配调用完全可以同时成立。可核对 [JLS 4.6 擦除](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.6) 和 [Signature 属性](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html#jvms-4.7.9)。

第二步，抄下 Text 中人写的方法。String 是具体类，擦除后仍然是 String。于是有了缺口。

```text
调用者按接口寻找  apply:(Ljava/lang/Object;)Ljava/lang/Object;
实现者手写的方法  apply:(Ljava/lang/String;)Ljava/lang/String;
```

在源码里，代入 T 为 String 后方法确实覆盖了接口。若生成文件里只有第二行，虚拟机按第一行的名字和描述符根本找不到对应实现。javac 在 Text 里补上第一种形状的入口，标为 `ACC_BRIDGE, ACC_SYNTHETIC`。它很短，正好够做一次参数转换和一次转调。以下把三段输出接起来，左列是各自方法内的偏移，互相独立。

```text
run
 0 aload_0                   [r]
 1 aload_1                   [r,s]
 2 invokeinterface ... 2     [返回的 Object]
 7 checkcast String          [按 String 使用的同一引用]
10 areturn

Text.apply(Object)
 0 aload_0                   [this]
 1 aload_1                   [this,x]
 2 checkcast String          [this,经检查的 x]
 5 invokevirtual apply:(String)String
 8 areturn
```

这里 `invokeinterface` 占五字节。除操作码和两字节索引外还有计数与一个零字节。计数 2 含接收者和一个引用参数。试把另一个接口的方法写为 `void put(long x)`，同一计数应为 3，因为 long 贡献两个单位。不要把它解成“接口有两个方法”。两个 checkcast 各自保护哪一边，可以沿着下图读出来。

```mermaid
sequenceDiagram
    participant A as run
    participant B as Text 的桥入口
    participant C as Text 的字符串方法
    A->>B: 传入 Object
    B->>B: 入参转 String
    B->>C: 调用窄签名
    C-->>B: String
    B-->>A: 按 Object 返回
    A->>A: 结果转 String
```

正常路径打印 body 和 243。第二次调用先把 9 装箱，仍能满足 Object 入口。桥内第 2 字节位置的转换失败，连第二声 body 都没有，捕获分支打印 apply。最后两行分别有 `String/false/false` 和 `Object/true/true`，反射枚举的顺序不作保证。若用反射扫描规则并按方法名登记，直接把两行算成两条业务规则就重复了。也不能无条件丢掉任何同名方法，前一个例子里的重载是真实的。先识别桥，再按框架支持的签名和覆盖关系建表。[Oracle 的桥方法说明](https://docs.oracle.com/javase/tutorial/java/generics/bridgeMethods.html) 和 [Method.isBridge](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html#isBridge()) 可用来检查这个决定。

**把异常搬到调用方。** 保留 run，另在 Bridge 内添加下面的类。在 main 末尾加 `Rule<String> bad = new Wrong(); System.out.println(run(bad, "x"));`，再带警告编译。

```java
static class Wrong implements Rule {
    public Object apply(Object x) { return 9; }
}
```

这次有未经检查的赋值。Wrong 自己就提供 Object 入口，输入字符串能正常进去，输出 Integer 也符合它的描述符。真正发现违约的是 run 的返回值转换，栈顶应变成 Bridge.run。若把 run 改为返回 Object，且调用方直接以 Object 接收，检查还可能根本不出现。由此形成一种读故障栈的方法。先定位失败指令在入参端还是返回端，再向前找第一次未经检查的转换、原生类型调用或反射写入。栈顶定位的是发现错误的位置，制造错误的代码可能早已执行完毕。

### 3.4 从 throw 到上一个调用者

给 `handle` 外面包一层下列方法并用上述溢出入参调用。演示用负数作为失败标记，业务接口应有明确错误类型。

```java
static int checked(int u, int n) {
    try {
        return handle(u, n, true);
    } catch (ArithmeticException ex) {
        return -1;
    }
}
```

打开 `javap -c -v` 中的 Exception table，按当前指令偏移查找覆盖它的范围，起点包含、终点不包含，再检查异常是否匹配。`multiplyExact` 抛出异常后，`price`、`handle` 都没有处理器，逐层异常退出。到 `checked` 找到匹配项后，操作数栈被清空，只有异常引用被压入，处理器通常用 `astore` 存它。之前暂存的单价不会跟着异常一起成为新的计算输入。若构造器或其他副作用早已发生，退栈也不会回滚数据库或删除列表项。

调试时还会看到 StackMapTable。它提供字节码验证需要的类型状态，比如分支汇合时某槽应为哪类值。第 5 章的 OopMap 解决运行时扫描机器寄存器和栈中引用的问题。两张表处于不同阶段，不能从 class 文件里直接读出某次 GC 的全部根。

#### 同一条源码行如何分出三种失败

回到 Flow.guarded。查 `javap -c -v Flow` 中这一段，把右侧注释遮掉。常见 javac 输出的主体为 `0 bipush 100`、`2 aload_0`、`3 iconst_0`、`4 iaload`、`5 idiv`、`6 ireturn`。从 0 到 5 的最后一步之前，除数还留在栈顶。若 fees 是 null，4 先因空引用失败。若 fees 是空数组，4 检查下标失败。若第一个值为零，4 成功，5 才失败。三者可以显示同一源码行。

| 抛出点 | 失败前栈 | 第一项 ArithmeticException | 第二项 RuntimeException |
|---|---|---|---|
| 4，null | 100、null、0 | 类型不符 | 接收 |
| 4，长度零 | 100、数组、0 | 类型不符 | 接收 |
| 5，元素零 | 100、0 | 接收 | 不再查找 |

本例两条保护范围都是 `[0,6)`，第一目标通常为 7，第二为 10。把空数组的失败路径接到 10，处理器入口深度只有 1，异常对象取代了刚才的三个操作数。`astore_1` 之后深度为 0，再用 `bipush -2` 建立新的返回值。用这种接法就能解释为什么两个处理器可以复用同一个局部槽。两条路径没有同时存活的两个 e。表项按顺序查找，Java 源码若把 RuntimeException 放在前面，后面的子类型捕获将不可达，javac 就会拒绝。可核对 [Code 属性的异常表](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html#jvms-4.7.3)。

再把方法调用写成 `guarded(new int[Integer.parseInt("x")])`。即使把 guarded 里的捕获扩大到 Exception，本次也不会得到 −2。参数表达式在调用者执行，失败时还没有进入 guarded。排查“明明写了 catch”的问题，先确认异常对应哪一帧的哪一个受保护区间。

### 3.5 HotSpot 进程里的几本账

| 观察对象 | 在常见 HotSpot 17 中寻找 | 主要变化原因 |
|---|---|---|
| Ticket、明细、Class 镜像、静态引用所指的列表 | Java 堆 | 实例数量、引用关系 |
| 类的方法与字段元数据、常量池元数据 | 本地 Metaspace，启用压缩类指针时另关注类空间 | 类定义数量及其加载器寿命 |
| 热点方法编译后的机器码 | Code Cache | 编译层级、失效与清理 |
| 平台线程调用栈 | 本地线程栈 | 线程数、调用深度、触及的页 |
| DirectByteBuffer 包装对象和数据 | 包装对象在堆，直接分配的数据通常在堆外 | 容量、视图、池化和清理进度 |

HotSpot 8 移除了永久代，参见 [JEP 122](https://openjdk.org/jeps/122)。静态字段在 HotSpot 可借助堆中的类镜像存储，别把静态列表的所有元素都计入元空间。`int[]` 再大也不会因为变量带 static 就跑到 Metaspace。反过来，请求一直创建新类，哪怕每类只产生一个很小的实例，也会消耗本地内存。

平台线程超过允许栈深度通常抛 `StackOverflowError`。若虚拟机栈可动态扩展而扩展内存不足，或创建线程时无法获得所需栈，规范还有 `OutOfMemoryError` 分支。`java -Xss512k ...` 指定的是线程栈大小选项，不能拿线程数乘它当作实际 RSS。JDK 21 的[虚拟线程](https://openjdk.org/jeps/444)可以把栈以块的形式保存在堆中并挂载到载体线程，别给每个虚拟线程机械预算一个完整平台线程栈。

<!--lab:vm-depth-->

### 3.6 自己检查帧图

**题目。** 把 `price` 改为 `return unit * count + Rules.fee;`。是否节省两个变量槽？返回值相同能否说明可以上线？

**解答。** 两个参数的槽仍然要用。两个静态调用会相应变成 `imul`、`iadd`，操作数栈依次仍可以是两个因子、积、积和费、和，最大深度还是 2。极端输入不再抛出原本的异常，整数按固定位宽截断，错误价格还可能被记入审计。即便压测变快，功能已变。要优化这一段，先保留边界测试，再看 JIT 是否已经内联了数学方法，不能把字节码少两条调用等同于线上少两个物理帧。

## 4. 对象的创建、内存布局与访问

### 4.1 看见构造器之前

回到 `new Ticket(price(unit, count), 4096)`。读 Java 源码时很容易从括号内的乘法开始。换到字节码，先出现的是下面这段序列。符号 u 代表还没完成初始化的同一个对象，t 代表初始化后可用的引用。

```text
new           Quote$Ticket        [u]
dup                               [u, u]
iload_0                           [u, u, 120]
iload_1                           [u, u, 120, 2]
invokestatic  price:(II)I         [u, u, 243]
sipush        4096                [u, u, 243, 4096]
invokespecial <init>:(II)V        [t]
astore_3                          []
```

`new` 的操作数指向类符号引用。执行它需要解析目标，检查能否实例化并按需初始化类。首次使用 `Ticket` 与首次使用 `Rules` 是两个事件。`dup` 复制的是栈顶引用，两个 u 指向同一个待初始化实例。构造器描述符结尾的 V 表示 void，调用会消耗一个接收者和两个参数。没有 `dup`，构造完成后就没有这里需要存入槽 3 的那个引用。验证器对未初始化引用有专门限制，别把它当成随便可调用方法的成品。

在 `price` 抛异常的版本中，语义上已执行 `new`，却没有执行 `Ticket.<init>`，自然也没执行构造器内的 `newarray byte`。如果分配本身先失败，参数求值甚至不会开始。可对照 [JLS 15.9.4 创建表达式的求值次序](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.9.4) 和 [JVMS 指令集](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-6.html)。

```mermaid
flowchart TD
    A["解析与类初始化"] --> B["取得实例空间"]
    B --> C["默认字段值"]
    C --> D["实参求值"]
    D --> E["调用构造器"]
    E --> F["创建明细数组"]
    D -->|异常| G["离开当前路径"]
    F --> H["按需发布"]
```

默认值为何重要？假如父类构造器调用可覆盖的方法，运行时可能进入子类的实现，此时子类字段初始化器尚未执行。先预测下面的输出。

```java
public class Early {
    static class Base {
        Base() { show(); }
        void show() {}
    }
    static class Child extends Base {
        int fee = 3;
        @Override void show() { System.out.println(fee); }
    }
    public static void main(String[] args) {
        new Child().show();
    }
}
```

输出 0 和 3。`super()` 调用过程中已经按实际接收者选择了 `Child.show`，读到的是 int 的默认值。返回子类构造流程后才写入 3。这也是构造期间避免调用可覆盖方法、避免把 `this` 注册给外部回调的具体理由。默认清零是一项可观察语义，具体可以预先清零一片内存，也可由编译器证明某些清零紧接着就会被覆盖而省掉。

### 4.2 很多线程同时 new，地址怎么分

设可用空间连续，`top` 是下一段空闲位置，`end` 是边界。若还剩 64 字节，申请对齐后的 24 字节，交出旧 top 再增加 24 就完成了，余 40 字节。两个线程同时读同一个 top 会领到同一地址，因此共享分配必须协调。可以用 CAS 竞争某一段，也可以把协调频率从每个对象降为每一批空间。

HotSpot 常用 TLAB（Thread-Local Allocation Buffer）。在典型 G1 年轻代分配路径里，每个分配线程先从堆领一段缓冲，自己在其中推进指针。一个对象写入 `audit` 后其他线程可以通过正确发布取得它，TLAB 并不提供对象访问隔离。TLAB 耗尽也不意味着年轻代耗尽。

```text
线程甲  [ 已用 40 ][ 余 24 ]       申请 32
线程乙  [ 已用 16 ][ 余 48 ]       申请 16
共享区  [     可再领取的空间     ]
```

甲不能直接拿乙的余量。若甲剩余部分值得保留，可以让这次请求走缓冲外路径，下一个小对象仍在原缓冲里放；若尾部很小，可以退休旧缓冲再申请。过大的对象还可能走专门路径。遇到无法提供空间的慢路径才可能协调回收、重试或失败。使用空闲链表的分配器还需要从分散空洞里找合适的块。所谓“指针碰撞还是空闲列表”，取决于眼前管理的空间，不能给整个进程只贴一个标签。

读 [HotSpot 17 memAllocator.cpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/shared/memAllocator.cpp)，按 `mem_allocate`、`allocate_inside_tlab_slow`、`allocate_outside_tlab` 搜索。看返回空指针后由哪一级重试，再看 `ObjAllocator::initialize` 及对象头的设置。这个文件很适合读通用分配路径，热点代码可能直接内联快速分配，不能指望在 C++ 慢路径下断点就数到全部对象。第 8 章还会看到根本不需要分配的情况。

<!--lab:vm-tlab-->

#### 用一次分配失败检验对 TLAB 的理解

把示意图换成逐次记账。设每块可用 128 字节，大小已经扣除分配器自己的保留部分，初始两线程各持一块。教学策略规定，放不下时若剩余量大于 16 就保留旧块，单独向共享区申请本次对象，否则退休并领新块。超过 128 的申请一律单独走共享区。所有输入都是对齐后的大小。先推甲的 24、96、24、120、16，再插入乙的两个 64。

| 甲的申请 | 旧余量 | 动作 | 结束余量 | 新增共享申请字节 |
|---:|---:|---|---:|---:|
| 24 | 128 | 本地推进 | 104 | 0 |
| 96 | 104 | 本地推进 | 8 | 0 |
| 24 | 8 | 浪费 8，领 128，再推进 | 104 | 128 |
| 120 | 104 | 单独申请，保留缓冲 | 104 | 120 |
| 16 | 104 | 继续使用旧块 | 88 | 0 |

核算甲至今拿走的空间。初始 128 加后续 248 共 376。对象合计 280，退休浪费 8，当前可用 88，三项相加回到 376。乙正好用完自己的 128，不改变甲任一行的判断。若把甲的 120 提到最前，余 8，接着为 24 换块，96 用完后又剩 8，再为 24 换块，最后放 16。新账是 384，其中 280 给对象，16 浪费，88 尚可用。相同的大小直方图可以产生不同的换块和浪费。拿到线上平均对象大小，不能直接除出精确 refill 次数。

再拿原始票据代入。票的 24 和明细的 4112 是两次独立申请。刚好只剩 24 时，完全可能先成功创建票据外壳，数组走另一条路径。若第二次申请最终失败，构造器异常退出，本例并未把票加入审计。若构造器先把 this 写进注册表，失败却可能遗留字段尚为默认值的实例。对照 `javap -c -p 'Quote$Ticket'`，找到 `newarray byte` 和紧随其后的 `putfield detail`。数组申请失败时，后者还没有发生。

真实 HotSpot 会调整缓冲大小与允许浪费量，在快速路径之外还有采样、保留尾部等安排。可从 [ThreadLocalAllocBuffer 的定义](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/shared/threadLocalAllocBuffer.hpp) 找 `free`、`refill_waste_limit`、`record_slow_allocation`，再回上面的 memAllocator 看比较发生在何处。把教学阈值 16 换成源码中的变量后，还要统一 HeapWord 与字节的单位。64 位构建中一个 HeapWord 通常为 8 字节，不能因压缩引用为 4 字节就把所有计数都乘 4。

### 4.3 画出 4096 字节之外的东西

先限定模型，64 位 HotSpot、传统对象头、压缩类指针和压缩普通对象引用均打开、对象按 8 字节对齐、无额外填充注解。下表是这一配置下的典型布局，字段先后顺序由实现安排。

| 相对起点 | Ticket | byte[4096] |
|---|---|---|
| 0 至 7 | Mark Word | Mark Word |
| 8 至 11 | 类指针编码 | 类指针编码 |
| 12 至 15 | cents | 数组长度 |
| 16 起 | 4 字节 detail 引用 | 4096 字节内容 |
| 尾部 | 补齐 4 字节 | 已对齐 |
| 浅大小 | 24 字节 | 4112 字节 |

Mark Word 在不同状态下复用位来表达锁相关状态、对象年龄、身份哈希等信息。身份哈希可以按需产生，不能把对象头图中的空位当成已经计算好的 `hashCode()`。类指针指向描述实例类型的元数据，与普通字段里的对象引用分属两类编码。老资料中偏向锁的位图有版本条件，见 [JEP 374](https://openjdk.org/jeps/374)。[JEP 450](https://openjdk.org/jeps/450) 在 24 引入实验性紧凑对象头，[JEP 519](https://openjdk.org/jeps/519) 在 25 将其转为产品功能，使用时重新测量。

对齐函数可写成 `align(n,a) = ceil(n / a) × a`，这里做实数除法后向上取整。普通对象合计 20 补到 24，数组合计 4112，二者共 4136。列表里还需要一个引用槽，按已用槽估算再加 4，内部数组本身还有头和未用容量。增长时新旧数组可能短暂并存。想精确算整批内存，要把这些共享结构只计一次。

为什么常听到压缩引用有 32 GiB 这道线？8 字节对齐意味着合法起点低三位为零，编码可用 32 位表示相对基址的单位数。概念上解码为 `base + (n << 3)`，另处理 null。理论跨度是 2 的 32 次方乘 8，恰为 32 GiB。地址保留方式、堆位置、对齐选项和收集器会影响实际选择。改为 16 字节对齐可以扩大编码跨度，却可能让上述 24 字节对象膨胀为 32。判断用 `java -XX:+PrintFlagsFinal -version` 查 `UseCompressedOops`、`UseCompressedClassPointers` 和 `ObjectAlignmentInBytes`，不能只读 Xmx。

<!--lab:vm-layout-->

### 4.4 不引入依赖测一遍

用 JDK 自带的 Java agent 获得 Instrumentation。创建 `SizeProbe.java`，同一个类既做启动代理又做主程序。与第 2 章放在同一目录。

```java
import java.lang.instrument.Instrumentation;

public class SizeProbe {
    static Instrumentation inst;
    public static void premain(String options, Instrumentation i) {
        inst = i;
    }
    static void show(Object x) {
        System.out.println(x.getClass().getName() + " " + inst.getObjectSize(x));
    }
    public static void main(String[] args) {
        Quote.Ticket t = new Quote.Ticket(243, 4096);
        show(t);
        show(t.detail);
        show(new byte[4097]);
        show(new Object[3]);
    }
}
```

在 PowerShell 执行，清单行需要换行，使用 ASCII 避免字节序标记。

```powershell
javac --release 17 -g Quote.java SizeProbe.java
Set-Content -Encoding ascii agent.mf 'Premain-Class: SizeProbe'
jar --create --file size.jar --manifest agent.mf SizeProbe.class
java -Xmx128m -XX:+UseG1GC -javaagent:size.jar SizeProbe
```

在前述模型下预期数值依次为 24、4112、4120、32。多一个字节触发了下一个对齐边界。`Object[3]` 只有三个初始为 null 的槽，没自动构造三个对象。试把最后一条命令增加 `-XX:-UseCompressedOops`，重点观察引用数组。即便槽从 4 变成 8，一个已带尾部填充的对象也不一定等比例放大。[getObjectSize 的约定](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html#getObjectSize(java.lang.Object))只给实现相关的近似浅大小，不能单凭这组值反推出每个字段的偏移。

#### 用阶梯反求槽宽，再计算一批订单

仅得到 32 还无法唯一决定头与槽宽。假如有人提出一个错误模型，数组头占 8，引用宽 8，那么三个引用也恰好得到 32。怎样用最少的试验区分它们？先测空数组，再测偶数个引用。对齐会遮住一次小增长，跨过完整的对齐周期再做差就能消去这部分干扰。

```java
import java.util.IdentityHashMap;

public class Ledger {
    static long size(Object x) {
        return SizeProbe.inst.getObjectSize(x);
    }
    static long graph(Quote.Ticket[] a) {
        var seen = new IdentityHashMap<Object, Boolean>();
        long bytes = size(a);
        for (var t : a) {
            if (t == null || seen.put(t, true) != null) continue;
            bytes += size(t);
            if (seen.put(t.detail, true) == null) bytes += size(t.detail);
        }
        return bytes;
    }
    public static void main(String[] args) {
        for (int n = 0; n <= 9; n++)
            System.out.println(n + " " + size(new Object[n])
                    + " " + size(new byte[n]));
        Quote.Ticket[] a = new Quote.Ticket[1024];
        for (int i = 0; i < 800; i++)
            a[i] = new Quote.Ticket(243, i % 4 == 0 ? 4097 : 15);
        System.out.println(graph(a));
        for (int i = 800; i < 1024; i++) a[i] = a[i - 800];
        System.out.println(graph(a));
        java.util.Arrays.fill(a, 0, 800, null);
        System.out.println(graph(a));
    }
}
```

保留上一个实验的 size.jar，执行 `javac --release 17 -g Ledger.java`，再运行 `java -Xmx128m -XX:+UseG1GC -javaagent:size.jar Ledger`。程序明确知道可走的边只有根数组到票、票到 detail，空槽略过。去重按对象身份，不能用订单金额做键。换成按金额实现 equals 的票据后，[IdentityHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/IdentityHashMap.html) 仍会把两张同价但独立的票分开。临时建立的 seen 自己也分配内存，却不属于待测图。

| n | Object 数组浅大小 | byte 数组浅大小 | 能排除的解释 |
|---:|---:|---:|---|
| 0 | 16 | 16 | 空数组免费 |
| 1 | 24 | 24 | 第一个元素能放进已有空位 |
| 2 | 24 | 24 | 第二个引用一定再付 8 字节 |
| 3 | 32 | 24 | 两种数组元素等宽 |
| 8 | 48 | 24 | 一个引用占一个对齐单位 |
| 9 | 56 | 32 | 每加一个字节总大小就加一 |

用 8 和 0 两行相减，引用数组多 32，字节数组多 8。按当前模型两端都恰好在边界上，斜率分别是 4 和 1。空数组浅大小 16 包括可能的填充，单凭这一项无法反推长度字段具体从哪一个字节开始。下面用这组参数给三次 graph 预填答案。

1. 根数组按容量算，`16 + 1024 × 4 = 4112`。800 张里每四张一张长票，共 200 张，单张 `24 + 4120 = 4144`。另有 600 张短票，单张 `24 + align(16 + 15, 8) = 56`。合计 `4112 + 828800 + 33600 = 866512` 字节。
2. 补满剩余 224 个槽只复制引用。槽的空间在第一行已经全付过钱，票也全都见过，所以仍为 866512。若直方图工具报告又多了 224 张，请检查用了两次不同的运行、算入其他根，还是在补槽时误写成 new。
3. 擦掉前 800 个槽，后 224 个槽仍指向原先下标 0 到 223 的对象。剩 56 张长票、168 张短票，结果为 `4112 + 232064 + 9408 = 245584`。消失的部分是 620928 字节。即便系统尚未发生任何 GC，这个图的大小也已经改变。

这组数还可以反推业务限额。若给此结构 1 MiB，仍固定长短比例，去掉根数组后余 1044464 字节。每四张要 `4144 + 3 × 56 = 4312` 字节，能装 242 组即 968 张，余 960 字节。第 969 张恰好是长票，装不下，虽然数组还有 56 个空槽。若允许任意顺序，连续出现 253 张长票就已超出预算，因为 252 张用 1044288 字节，余 176。用平均值做容量预测可以，按它兑现硬上限则会被输入顺序击穿。入口应在取得实际长度后，按将要增加的字节和条数同时判断，并把并发预订纳入同一次受保护的更新。

**改变一个参数复算。** 增加 `-XX:ObjectAlignmentInBytes=16` 并确认压缩选项仍开着、传统头仍生效。根数组 4112 可整除 16，不变。票从 24 变 32，长数组 4113 向上取整到 4128，短数组 31 向上取整到 32。首轮多出 `800 × 8 + 200 × 8 = 8000`，应为 874512。若结果不同，先用 SizeProbe 独立测票与数组，再按分项替换。这个方法还能识别紧凑对象头、不同收集器和对齐共同改变时哪一项贡献最大。

最后把 graph 的名字读准确。它求的是由指定根按指定边可达的浅大小并集。若另一个队列也持有后 224 张，断开整个 a 后，第三轮的 245584 里只有 4112 能归功于这次断开。对象图能走到多少，与该根独自负责留住多少，需要两道不同的计算。

把估算结果带回最初的报价程序时，再做一次结构核对。Ledger 直接拥有一个定长票据数组，Quote 则是列表对象间接持有一个内部数组。不能把 Ledger 的 4112 字节根数组原封不动记在任意一份 ArrayList 上。实际容量未查明时，可以先报告已知部分的下界，注明未计入列表本体、未使用槽和扩容重叠。这样即便换成另一种容器，票据与明细那一列仍可独立复算。

### 4.5 对象搬家，引用怎么办

读 `t.detail[0]` 至少涉及两层关系。先由 t 找到票据，根据解析所得字段位置读出数组引用，再根据数组的元素基址和下标取字节；Java 还要求空引用和越界得到规定的异常。常见 HotSpot 普通 Java 引用采用直接指向对象的方式，可能需要解码，特定 GC 还会插入读屏障。另一种设计是让引用指向稳定句柄，句柄再指向对象。后者搬迁时可改句柄，但多一层间接访问。JNI 的本地引用也有句柄管理，不要据此推论所有 Java 字段都采用句柄池。

若 t 和列表槽都指向同一张票，复制时第一次发现它的工作线程要建立旧地址到新地址的转发关系。第二次沿另一条路遇到旧地址时要得到同一份新对象，不能复制出两个彼此独立的票据。对象移动前后的 `==` 语义必须保持。下一章追引用，第 6 章再把转发表填出来。

**练习。** 100 张票共用一个 4096 字节只读模板，另有一个全局模板缓存。删掉所有票可以释放多少？假设没有其他票据引用，忽略列表结构。

**解答。** 票据合计 2400 字节，模板只算一次，总图为 6512 字节。缓存仍在，释放机会只有 2400 字节。若每张票都独占自己的数组，结果变成 413600 字节。共享节省内存的前提是内容不会被某张票改写，`final byte[]` 只禁止字段改指别处，不能保护数组元素。

<!--lab:vm-handles-->

## 5. 垃圾回收基础：哪些对象需要回收

### 5.1 从根出发走一遍，比数引用更有用

让请求结束后留下两个互相指向的临时节点 A、B。每个节点都被另一个引用，简单引用计数永远不为零。再放一张只被一个列表槽指向的票 T。若列表仍能从运行中的程序到达，T 必须留下；A、B 即使彼此需要，程序已没有入口可以再次得到它们。追踪式回收关心的是从有效起点沿可用边能走到哪里。

```mermaid
flowchart LR
    %% narrow: TD
    R["存活类镜像"] --> L["audit"]
    L --> E["elementData"]
    E --> T["票据 T"]
    F["活动帧"] --> T
    T --> D["明细"]
    A["临时 A"] --> B["临时 B"]
    B --> A
```

用一个待访问队列模拟。先把有效根给出的对象入队，出队一个就把它尚未发现的强引用目标标记并入队。第一次看到 T 时就记下已发现，第二次无需再沿它展开。队列清空，A 和 B 都没被发现。这种遍历不需要找到所有环。真实收集器还要处理特殊引用、并发变化和局部收集范围。

常见入口有活动线程执行状态中的有效引用、JNI 局部或强全局句柄、虚拟机内部持有的引用，以及通过存活类到达的静态字段。分析工具有时直接把系统类或线程标成根。自定义加载器、类镜像和静态对象形成一个没有外部入口的环，仍然可能整体卸载。把所有 static 永久涂成黑色，就无法解释热部署后的内存变化。

再用橡皮擦做两次操作。方法返回先擦去活动帧到 T 的边，T 仍可从列表到达。然后执行 `audit.clear()`，ArrayList 会把用过的引用槽置空，这时才切断剩余路径。若另一个异步任务捕获了 T，还要再追一条路径。`clear` 通常保留 backing array 容量，明细消失后直方图里仍有较大的 `Object[]` 很合理。

<!--lab:vm-roots-->

#### 为图加一个根，重新计算谁支配谁

给第 4 章最后的问题做一份小到可以穷举的快照。把线程和静态入口都接到一个虚拟根 R。A 是两个元素的审计数组，B 是一个元素的重试数组。T、U 各是 24 字节的票，各有一个 4112 字节的独占明细 D、E。按前章布局两个根数组恰好都是 24 字节。这里没有其他边。

```text
R → A → T → D
    A → U → E
R → B → U
```

若每一行都从左读到右，很容易把 U 和 E 加两次。做三张集合卡片。第一张写从 A 出发能走到 A、T、D、U、E，共 8296 字节。第二张写 B、U、E，共 4160。第三张写交集 U、E，共 4136。因此全图是 `8296 + 4160 − 4136 = 8320`。换一种验算，四个 24 加两个 4112 也得 8320。

现在假想 A 整体消失。幸存集合就是第二张，减少 4160。只删 B 则只少 24。同时删 A、B 却少 8320，比两个单独收益相加多 4136。原因在于联合删除才切断最后一条通向 U 的路径。若运维方案要求只停重试模块就省下 4 KiB，这张图已经足以否决方案。若问清空 A 的元素而保留数组，收益还要从 4160 中扣去 24。

把原图换画成直接支配树。对每个对象要求所有从 R 过来的路径都得经过某节点，在满足条件的严格支配者里取离它最近的一个作为父亲。U 可以绕开 A，也可以绕开 B，所以挂到 R 下面。原图没有 R 直接引用 U 的字段。

```mermaid
flowchart TD
    R["虚拟根"] --> A["审计数组 A"]
    R --> B["重试数组 B"]
    R --> U["票 U"]
    A --> T["票 T"]
    T --> D["明细 D"]
    U --> E["明细 E"]
```

沿树向下加浅大小，A 的子树得 4160，B 得 24，U 得 4136。恰好与删点实验一致。树上的父子关系描述必经关系，真正要修改哪个槽，还得回原图找入引用。若再加一条线程到 D 的路径，D 不再由 T 支配，A 的子树立即缩成 48，即便 A 的出边一条也没改。读快照时应把“谁支配它”和“谁直接握着它”分开查。见 [Eclipse MAT 对支配树的定义](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/concepts/dominatortree.html)。

### 5.2 机器怎么认识引用

假设寄存器里一个整数恰好等于某对象地址。把它当引用，可能让垃圾活得更久；若移动对象后还去改那个整数，订单号就被破坏了。精确式回收必须区分普通值与真正的对象引用。解释执行可以依据方法和当前位置的类型状态，编译代码则可能把局部变量放在寄存器、栈槽里或优化掉。

HotSpot 在需要检查执行状态的位置为编译代码保留 OopMap 等信息。扫描时结合当前机器代码位置找到哪些寄存器或栈槽保存对象引用。可从 [oopMap.cpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/compiler/oopMap.cpp) 搜 `oops_do`，观察它如何结合帧和寄存器映射访问引用。优化后的引用可能在源码作用域结束之前就已经不再活跃。写一个超长方法并在末尾手动把所有局部变量赋 null，往往既没有解决真实的强引用，也不是可靠的存活实验。

需要全局一致状态的操作会请求安全点。执行 Java 代码的线程在适当的位置检查请求；已进入受管理阻塞或本地执行状态的线程可以按状态转换协议处理，回到 Java 前要遵守检查。不是每条指令都能立刻停，也不必等每个睡眠线程自然醒来。读取安全点日志要分清两段时间。

```mermaid
sequenceDiagram
    participant V as VM
    participant A as 工作线程甲
    participant B as 工作线程乙
    V->>V: 请求安全点
    A-->>V: 到达可停位置
    B->>B: 继续至轮询点
    B-->>V: 状态安全
    V->>V: 执行暂停操作
    V-->>A: 恢复
    V-->>B: 恢复
```

甲比乙早停，二者感受的等待时间可能不同。若日志中 `Reaching safepoint` 很长而 `At safepoint` 很短，应查调度、CPU 限额、轮询和线程状态。只优化复制字节数可能收效甚微。安全点还可以为非 GC 操作服务，不能把每次暂停都记在收集器头上。

### 5.3 降低边的强度会怎样

规定缓存没有命中时可以重算价格。我们想让缓存不再无限延长票据寿命。Java 的 `java.lang.ref` 允许把某条边包装成特殊引用。请先区分包装对象和它指向的目标，队列中出现的是包装对象。

| 程序只剩这种路径时 | 应用如何取值 | 可以依赖什么 |
|---|---|---|
| 普通强引用 | 正常读取 | 只要仍强可达，目标不能被回收 |
| SoftReference | `get()` 可返回 null | 对软可达对象的软引用在虚拟机抛 OOME 前有清除保证，具体时机没有命中率承诺 |
| WeakReference | `get()` 可返回 null | GC 判定弱可达时按规则清除，不保证下一次局部回收一定检查它 |
| PhantomReference | `get()` 总为 null | 配合队列观察虚可达处理，不能复活目标或据此断定物理内存已归还 |

读取软缓存的正确步骤是 `byte[] data = cache.get()`，判断局部变量 data 是否为 null，再使用这个强引用。连续两次 `get()` 中间目标可能已经被清除。对于有明确大小和延迟要求的报价缓存，显式容量、权重、过期与重建并发限制更可控。内存紧张时大量软缓存一起失效，恰好可能把数据库推向更高峰值。

下面用手动清除把“目标已取不到”和“包装对象已入队”分开验证，避免把 `System.gc()` 当成同步测试接口。

```java
import java.lang.ref.*;

public class RefProbe {
    public static void main(String[] args) {
        Object target = new Object();
        ReferenceQueue<Object> q = new ReferenceQueue<>();
        WeakReference<Object> w = new WeakReference<>(target, q);
        System.out.println(w.get() == target);
        w.clear();
        System.out.println(w.get() == null);
        System.out.println(q.poll() == null);
        System.out.println(w.enqueue());
        System.out.println(q.poll() == w);
        Reference.reachabilityFence(target);
    }
}
```

五行都是 true。`clear` 本身不入队，手动 `enqueue` 后取到 w。末尾的 fence 保证 target 至少活到该点，因此实验还反证“入队必然说明目标已被回收”。切换到自动观察时，保留 w 本身，去掉手工清除、入队和末尾 fence，释放 target 的强引用，尝试有超时的 `q.remove(500)`。超时只能说窗口内没收到通知。详见 [Reference API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/Reference.html) 和[可达性定义](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/package-summary.html)。

<!--lab:vm-refs-->

#### 弱缓存晚到的通知，会不会把新票删掉

上一段已经能把清除和入队分开。把这点放进实际缓存会遇到一个更隐蔽的时序。订单 42 的旧结果被清了，清理线程还没处理队列，另一个线程已经重新计算并放回同一键。此时只凭通知里的订单号删除，会误删刚写入的结果。用显式入队做确定性重放，不需要赌两次 GC 的相对时刻。

```java
import java.lang.ref.*;
import java.util.concurrent.ConcurrentHashMap;

public class LateNotice {
    static class Item extends WeakReference<byte[]> {
        final int id;
        Item(int id, byte[] value, ReferenceQueue<byte[]> q) {
            super(value, q);
            this.id = id;
        }
    }
    static void replay(boolean conditional) {
        var map = new ConcurrentHashMap<Integer, Item>();
        var q = new ReferenceQueue<byte[]>();
        byte[] before = {1}, after = {2};
        Item old = new Item(42, before, q);
        map.put(42, old);
        old.clear();
        old.enqueue();
        Item fresh = new Item(42, after, q);
        map.put(42, fresh);
        Item notice = (Item)q.poll();
        if (conditional) map.remove(notice.id, notice);
        else map.remove(notice.id);
        System.out.println(map.get(42) == fresh);
        Reference.reachabilityFence(before);
        Reference.reachabilityFence(after);
    }
    public static void main(String[] args) {
        replay(false);
        replay(true);
    }
}
```

输出 false、true。第一轮在收到旧通知后按键删了新条目。第二轮使用 [ConcurrentHashMap 的条件移除](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html#remove(java.lang.Object,java.lang.Object))，原子检查当前映射是否仍匹配通知携带的包装对象。本例 Item 沿用 Object 的相等判断，两个时代的包装对象并不相等。若自己覆盖 equals 只比较订单号，错误会重新出现。改成先 get 对比、再单参数 remove 也有竞态，别的线程可以在两次操作之间替换映射。

再数一遍哪些空间由弱引用控制。若一百万个不同订单各放一个 Item，明细即使都已经被清除，键、表节点和 Item 仍然可以从 map 到达。只有消费通知并删掉仍对应旧版本的条目，或者靠显式淘汰，索引才会缩小。若清理每秒只处理 500 个新失效键，而每秒有 800 个不同键失效且没有其他出口，一分钟就多约 18000 个待处理项。给诊断面板同时加上缓存键数、有效命中数、通知消费速率和后台任务失败次数，才能区分“内容释放了”和“索引也退下来了”。

### 5.4 真实的弱键陷阱

同事把请求信息放进 `ThreadLocal`，认为请求结束后键是弱引用，必然清空。画出一个长寿命工作线程。

```text
Thread -> threadLocals -> table -> Entry -> value -> Ticket -> byte[]
                                    |
                                    +-- weak --> ThreadLocal
```

如果键是静态常量并且类仍然存活，键根本不会消失。即便每次临时创建键并丢掉它，Entry 的 value 仍是强边。键变为 null 后，后续某些探测、插入或清理操作有机会清走过期项，空闲线程可能很久不走这条路径。看 [ThreadLocal.java](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/java.base/share/classes/java/lang/ThreadLocal.java) 的 `Entry extends WeakReference`、`expungeStaleEntry` 与 `cleanSomeSlots`，找出何时写空 value。相似的陷阱还有 WeakHashMap 的值反向强引用键，导致键经值又变成强可达。

```java
public class ContextProbe {
    static final ThreadLocal<String> current = new ThreadLocal<>();
    static void first(boolean clean) {
        current.set("order-A");
        try {
            throw new IllegalStateException("write failed");
        } finally {
            if (clean) current.remove();
        }
    }
    public static void main(String[] args) {
        for (boolean clean : new boolean[]{false, true}) {
            try { first(clean); }
            catch (IllegalStateException expected) { }
            System.out.println(current.get());
            current.remove();
        }
    }
}
```

在同一线程模拟下一次请求，先输出 order-A，再输出 null。一次遗漏同时造成数据串单和对象滞留。这个固定键若总被覆盖，通常每线程只残留最后一个值；若值本身是持续追加的列表，后果完全不同。嵌套调用需要恢复上层上下文，不能在内层无条件删除外层仍要用的值。跨线程任务要明确传递哪些数据，并在实际执行任务的线程上清理。

#### 从同时存在的两条强路径中逐条撤掉一条

ContextProbe 还留下一处疑问。真实线程池里，一张票能同时被工作线程与尚未执行的任务留住吗？下面只用一个线程，先让它放好上下文并阻塞，再把捕获同一份明细的任务排进队列。主线程不保留明细本身，利用两个业务入口直接核对内容，不等待 GC 给答案。

```java
import java.util.concurrent.*;

public class TwoOwners {
    static final ThreadLocal<byte[]> local = new ThreadLocal<>();
    static Future<Integer> install(ExecutorService pool, boolean clean,
            CountDownLatch ready, CountDownLatch resume)
            throws Exception {
        byte[] data = new byte[4096];
        data[0] = 7;
        pool.execute(() -> {
            local.set(data);
            ready.countDown();
            try {
                resume.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } finally {
                if (clean) local.remove();
            }
        });
        if (!ready.await(5, TimeUnit.SECONDS)) throw new TimeoutException();
        return pool.submit(() -> {
            try {
                return (local.get() == data ? 100 : 0) + data[0];
            } finally {
                local.remove();
            }
        });
    }
    public static void main(String[] args) throws Exception {
        for (boolean clean : new boolean[]{false, true}) {
            CountDownLatch ready = new CountDownLatch(1);
            CountDownLatch resume = new CountDownLatch(1);
            ExecutorService pool = Executors.newSingleThreadExecutor();
            try {
                Future<Integer> result = install(pool, clean, ready, resume);
                System.out.println(result.isDone());
                resume.countDown();
                System.out.println(result.get(5, TimeUnit.SECONDS));
            } finally {
                resume.countDown();
                pool.shutdownNow();
            }
        }
    }
}
```

为什么每轮都要重新创建两个门闩？它们都是一次性的，第一轮之后已降到零。若改为两轮共享，第二轮的 isDone 可能为真，也可能为假。即使碰巧两次都为假也没有证明第二轮同样阻塞。按上面的写法，在无超时、中断的正常执行中，两轮分别打印 false、107 和 false、7。第一次 false 的理由是唯一执行线程尚未释放，第二个任务无法开始。107 里的一百分说明入口 local 与任务捕获的引用相同。第二轮前一个任务退出时已经移除 local，后一个任务照样能读到 7。若把后一个任务也改成不捕获 data，只返回 `local.get() == null ? 0 : 100`，结果改为 100 和 0。这里故意让第二个任务在 finally 里再清一次，避免把诊断代码自己变成长寿命所有者。

画图时还要多画第一任务自身的捕获字段。在它阻塞期间，除了 ThreadLocal 和排队任务，正在执行的 Runnable 也可能保留 data。对某个瞬间只列两条可解释结果的路径，不能声称已经穷尽全部强边。这个实验用“仍能读到”证明至少有一条路径，用单线程执行顺序和门闩保证检查时机。它没有观测何时真正回收。顺序保证见 [单线程执行器](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Executors.html#newSingleThreadExecutor()) 和 [CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html)。

### 5.5 文件句柄不能靠运气

一个本地资源可能只对应堆中几十字节的包装对象。即使文件描述符快耗尽，堆仍很空，GC 没有足够理由及时运行。优先把释放动作绑定到 `AutoCloseable` 和 try-with-resources。`finalize` 可能拖延、产生复活甚至不运行，JDK 18 起[弃用并计划移除](https://openjdk.org/jeps/421)。Cleaner 可作为兜底，清理动作若捕获外层 `this`，会自己持有需要清理的对象。应使用独立静态状态，释放动作可安全重复调用或由同一个 Cleanable 协调。

**章末推理。** 线程池有 80 个空闲线程，各自保留最后一张不同的票，每张含 2 MiB 数组。清空审计列表后监控下降很少，是否能判定 `clear` 失效？

**解答。** 线程路径单独就能保住 160 MiB 负载。如果列表里原来恰好也是这 80 张，删边前后负载不变。先查线程到 Entry.value 的强路径，按实例身份核对是否和列表重合，再修复异常分支清理并让相同线程执行新版本任务。只从主线程调用 `remove` 不能清工作线程。若消除这批路径后仍高，继续找异步队列和缓存。一次最短根路径并不证明只有一条路径。

## 6. 垃圾回收算法与分代收集

### 6.1 把一小块堆当成练习纸

上章解决了“哪些要留”。现在有一段 16 格的内存，每格代表一个对齐单位。X、Y、Z 不再可达，A、B、C 仍然存活。假定每个对象要求连续空间，暂时忽略对象头和元数据开销。

```text
下标   0 1 2 3 4 5 6 7 8 9 a b c d e f
原始   A A X X B B B Y Y C C Z Z Z Z .
清除   A A . . B B B . . C C . . . . .
整理   A A B B B C C . . . . . . . . .
```

标记从根走图，把 A、B、C 起点在位图里记下来。**清除**扫描后把未标记对象对应区间归还分配器，相邻空闲块可以合并。合并后总空闲 9 格，最大块却只有 5 格。申请连续 6 格失败。这是外部碎片；对象为对齐在内部补齐的 4 字节，是另一种浪费。清除通常不要求立刻把每个死对象的每个字节写成零。

<!--lab:vm-holes-->

**整理**给活对象排新位置，保持顺序时 A 仍从 0 开始，B 从 4 改到 2，C 从 9 改到 5。要修正根和堆内的引用，还要注意目标区和来源区重叠时不能覆盖尚未读出的数据。完成后空闲尾部连续 9 格。下次分配容易，代价是这次要规划移动、更新入口并搬数据。

<!--lab:vm-compact-->

**复制**靠另一段可用空间把访问到的活对象迁走，旧区整体重用。如果只有 7 格存活，就只需给这 7 格安排落点，未必逐个处理每个死对象。最朴素的等大双半区交换牺牲一半容量，适合存活率低的负载；实际分代和分区方案可以向其他区域要空间，但一定得回答“万一这次全活怎么办”。

| 选择 | 主要工作 | 容易踩到的边界 |
|---|---|---|
| 标记后清除 | 追踪及识别空闲区间 | 大量不连续空洞，查找与合并成本 |
| 标记后整理 | 追踪、位置计算、修正、移动 | 活数据很大时搬迁昂贵 |
| 从选区复制 | 找所有入口、复制存活对象、更新引用 | 缺少目标空间或要扫描很多外部入口 |

### 6.2 手做一次广度优先复制

设根 R1 指 A，R2 指 B。A 的两个字段分别指向 B 和 C，B 又指回 A。把空的目标区开头记作 0，设置两个游标，`free` 表示下次复制的位置，`scan` 表示第一个还没扫描字段的副本。现在按顺序处理根。

| 动作 | 转发记录，旧起点到新起点 | scan | free |
|---|---|---:|---:|
| 复制 R1 指向的 A，改 R1 | 0→0 | 0 | 2 |
| 复制 R2 指向的 B，改 R2 | 4→2 | 0 | 5 |
| 扫描 A，B 已有副本，只复制 C | 9→5 | 2 | 7 |
| 扫描 B，回边指向新 A | 无新增 | 5 | 7 |
| 扫描无引用的 C | 无新增 | 7 | 7 |

表里的 0→0 是两个不同空间的相对位置。`scan == free` 时没有待扫描副本了。环不会导致死循环，因为对象一经复制便能查到转发位置。这个过程是理解 Cheney 复制算法的简化模型。并行疏散有多个工作队列和竞争，需要保证两个线程发现同一对象时最终只认一个成功发布的副本。并发移动还要解决业务线程正在读取旧引用的问题。

<!--lab:vm-copy-->

#### 把转发表落实为可检验的不变量

上一张表里根先指向 A 再指向 B。如果并行工作者先见到 B，是否必须等待 A？把旧地址写成整数，新空间也用整数编号。对每个旧对象只保留大小和一串引用，先忽略非引用字段。我们要检查的是同一旧对象的所有引用最终指向同一副本，副本区间不重叠，所有根能走到的对象都被处理。相对顺序无需和上一张表相同。

```java
import java.util.*;

public class Evacuate {
    record Obj(int size, int[] refs) {}
    final Map<Integer, Obj> src = Map.of(
        0, new Obj(2, new int[]{4, 9}),
        4, new Obj(3, new int[]{0}),
        9, new Obj(2, new int[]{}),
        11, new Obj(3, new int[]{11}));
    final Map<Integer, Integer> forward = new LinkedHashMap<>();
    final Map<Integer, Obj> dst = new TreeMap<>();
    int free, scan;
    final int capacity;
    Evacuate(int n) { capacity = n; }
    int copy(int old) {
        Integer hit = forward.get(old);
        if (hit != null) return hit;
        Obj o = src.get(old);
        if (o.size() > capacity - free)
            throw new IllegalStateException("need " + o.size() + " at " + free);
        int p = free;
        free += o.size();
        dst.put(p, new Obj(o.size(), o.refs().clone()));
        forward.put(old, p);
        return p;
    }
    void run(int[] roots) {
        for (int i = 0; i < roots.length; i++) roots[i] = copy(roots[i]);
        while (scan < free) {
            Obj o = dst.get(scan);
            int[] r = o.refs();
            for (int j = 0; j < r.length; j++) r[j] = copy(r[j]);
            scan += o.size();
        }
        for (var e : forward.entrySet()) {
            int[] before = src.get(e.getKey()).refs();
            int[] after = dst.get(e.getValue()).refs();
            for (int i = 0; i < before.length; i++)
                if (after[i] != forward.get(before[i])) throw new AssertionError();
        }
        System.out.println(forward + " roots=" + Arrays.toString(roots));
    }
    public static void main(String[] args) {
        new Evacuate(7).run(new int[]{0, 4});
        new Evacuate(7).run(new int[]{4, 0, 4});
        try { new Evacuate(6).run(new int[]{0, 4}); }
        catch (IllegalStateException ex) { System.out.println(ex.getMessage()); }
    }
}
```

这里的“格”只收取抽象复制费用，引用数组放在模拟器自己的内存中。11 是一个无根的自环。预期三行如下。

```text
{0=0, 4=2, 9=5} roots=[0, 2]
{4=0, 0=3, 9=5} roots=[0, 3, 0]
need 2 at 5
```

从第二行倒推。B 先来，占新空间 0、1、2，A 从 3 开始。第三个根重复指向 B，复用 0。检查命中不能用“新地址大于零”，否则恰好漏掉第一个副本。扫描 B，旧引用 0 表示 A，翻译成新引用 3。扫描 A，第一个字段原来是 4，现在是 0。若没有克隆字段数组，改副本会同时篡改原图，最后就失去可供核验的底稿。地址只是相对数，什么时候按旧空间解释、什么时候按新空间解释，必须由算法决定。

可以给 while 写一个逐步成立的证明。区间 `[0,scan)` 已经全是翻译好的引用，`[scan,free)` 都有副本但还欠字段扫描，`[free,capacity)` 没被分配。每轮把一个正大小的对象从中间段移到第一段，可能在中间段尾端追加新副本。每个旧起点至多追加一次，因而有限图不会无限追加。若结束后仍有某个可达对象没副本，沿一条最短根路径找第一个漏掉的对象。它要么直接在根中，要么前驱已经扫描过，这两种情况都应调用 copy，矛盾。证明依赖的条件是根集合完整、扫描器没有漏字段、期间图不变并且容量充足。

第三行恰好推翻最后一个条件。此时两个根已经改过，A 的一部分字段也可能改过，抛错后直接把旧空间整段丢弃将造成损坏。实验通过废弃整个模拟器来结束，真实虚拟机必须保有一致的可继续执行状态。第 7 章讲的疏散失败正需要处理已经搬走与留在原地的对象同时存在的局面。

### 6.3 报价服务为什么可以少扫一些

假设绝大多数临时票在一次请求内死亡，少量审计票要跨过很多次回收。每次为了清理新票都遍历历史审计，成本会越来越大。弱分代假说描述了这种“很多对象很快死亡”的经验，强分代假说则认为熬过多轮的对象往往更难很快死亡。它们是工作负载假设，整个批次一同创建、积压、同时释放时就要重新评估。

传统示意图中，新对象进入 Eden。年轻代收集从 Eden 和 From 中找出幸存者，一部分去 To，另一部分晋升。结束时原 Eden、From 可供重新分配，原 To 成为下一轮的 From。两个 Survivor 角色让本轮来源和目的分离，减少原地空洞管理。不要求每种收集器都保留两段固定地址，更不保证固定 8∶1∶1。

```mermaid
flowchart LR
    %% narrow: TD
    E["Eden"] --> V["幸存对象"]
    F["From"] --> V
    V -->|留在年轻代| T["To"]
    V -->|晋升| O["Old"]
    T -.-> N["下轮 From"]
```

只扫年轻代会遇到一个致命反例。老列表的内部数组已有足够容量，刚刚写入一个年轻票据。调用者退栈，唯一强边来自老数组的第 213 个槽。如果只从线程根开始，遇到老对象就停，年轻票会被误删。如果遇到老对象就展开所有字段，又回到了全堆扫描。

办法是让赋值操作付出少量额外成本。把堆地址按固定跨度划为卡片，卡表记录哪一小段源地址可能发生引用变化。写入 `elements[213] = t` 时，写后屏障可根据**被写槽位**定位源卡，标脏并按策略安排后续处理。回收时扫描候选卡里的引用，过滤掉已覆盖或根本不指向本次收集区的值。卡表粒度粗，会有误报，允许多查，不允许漏掉必要的边。

<!--lab:vm-cards-->

G1 的收集集合可以只包括部分 Region。要找“谁指向区 Y”，光知道“区 O 有写入”还不够。记忆集按目标组织潜在的外来引用位置。可把它理解成 Y 的入边索引，记录某个源区的某些卡可能指进 Y。脏卡队列、并发细化以及暂停中的补充处理共同保证扫描入口完整。不同版本对年轻区域、共享集合和精度有优化，不应假定每个对象都有一份精确反向指针表。

```mermaid
flowchart TD
    S["老数组槽位"] -->|写入| Y["年轻票据"]
    S --> P["写后屏障"]
    P --> C["源卡变脏"]
    C --> R["细化与合并"]
    R --> I["目标区记忆集"]
    I -->|回收时复查| S
```

**小算例。** 教学模型中每卡覆盖 512 字节，每个引用槽 4 字节。忽略头且起点对齐，连续写 128 个槽可能只弄脏一张卡；跨 128 张卡各写一个槽，赋值次数相同，待检查范围却可能大得多。观察日志时即使复制字节数相同，扫描时间仍可能改变。

#### 从一个数组下标算到目标区的入边

把“记录某张卡”改写为能从原始地址验算的查询。教学堆基址 H 对齐到 512 字节。老数组起点为 H 加 96，头 16，每槽 4。槽 i 的相对地址是 `112 + 4i`，卡号是向下取整的 `（112 + 4i）/512`。卡 0 最后一个槽满足 `112 + 4i ≤ 508`，所以 i 最大为 99。下标 100 刚好进入卡 1。下标 213 落在偏移 964，也在卡 1。下标 228 刚到卡 2。如果只给数组起点标卡 0，213 那条边就会漏掉。

假设只有一个外部源区 O，另外两个目标区 Y、Z 各存一些对象。为便于手算，用两个集合 IY、IZ 分别表示“哪些源卡可能指向这个目标区”。再用 D 表示已修改但尚未处理完的卡。教学模型只增加索引项，直到暂停时才检查失效条目。以空数组开始做下面的操作。

| 操作结束后 | D | IY | IZ |
|---|---|---|---|
| 槽 99 写 Y1，100 写 Y2，213 写 Z1 | 0、1 | 空 | 空 |
| 细化卡 1，读到 Y2、Z1 | 0 | 1 | 1 |
| 槽 100 改写 Z2，卡 1 再脏 | 0、1 | 1 | 1 |
| 槽 228 写 Y3 | 0、1、2 | 1 | 1 |

现在只收 Y。若只读 IY，就只查到卡 1，恰好这张卡上的唯一 Y 已经被覆盖。先合并 D 或通过等价流程处理仍在途的更新，才会找到卡 0 和 2。复查当前槽值后，得到 Y1、Y3 两个入口。若同时收 Y、Z，候选卡去重后仍是三张，卡 1 这次有两个有效入口。四个槽、三张卡、两个目标区、四个有效入口，分别回答不同问题。

```text
从写入一侧读    槽 213 → 源卡 1 → 这张卡需要复查
从回收一侧读    要收 Z → 候选有源卡 1 → 查 100、213 等当前槽
从复制一侧读    槽 213 仍指向 Z1 → 查转发 → 把新引用写回 213
```

为什么细化时不能简单地“先读卡，最后宣布这张卡干净”？想象细化线程已读过槽 100，应用又把新目标 Y4 写入 100。若应用看到卡仍脏便省略重复通知，细化线程随后无条件清卡，两个线程都以为另一个已经照顾到这次写。结果 Y4 没进索引，也没有待查卡。正确协议必须让这次写被本次扫描看见，或留下之后可处理的记录。真实实现还要处理队列交接、卡状态变化、内存序和暂停接管。上表把这些操作串行化，不能把它直接改写成并发代码。

读 HotSpot 17 时，可在 [g1RemSet.cpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1RemSet.cpp) 里沿 `refine_card_concurrently`、`merge_heap_roots`、`scan_heap_roots` 分三次查找。第一次只圈出把卡定位到源地址范围的代码，第二次看哪些入口被合并，第三次再找如何访问该范围的引用。扫描从卡中间开始时，起始字节可能属于前一张卡就开始的大对象。需要能够找回对象边界，再依据对象类型识别引用。原始字节数组覆盖几十张卡也没有几十张卡的 Java 引用元素。这个区别解释了为什么等量 Object 数组与 byte 数组不能按字节数直接换算扫描成本。

### 6.4 并发标记怎样丢掉一张票

把对象分为白、灰、黑。白色尚未发现，灰色已发现但引用未扫完，黑色已经扫完。颜色表示遍历进度，用位图加工作队列就可以表达。设黑色 A 是已扫过的热缓存，灰色 B 是待扫描的队列节点，白色 C 是只有 B 指向的票据。工作线程把票从 B 转移给 A。

```text
时刻       A 的字段       B 的字段       标记线程
t0         null           C              A 已扫，B 排队
t1         C              C              不打算再扫 A
t2         C              null           即将扫描 B
t3         C              null           扫完 B，未发现 C
```

<!--lab:vm-colors-->

要形成这次漏标，同时发生了两个变化。已扫的黑对象新增指向白对象的边，原来能够从灰色前沿发现它的路径都被破坏。C 在结束时仍可达，这种错误会破坏内存安全。反过来，保留一张后来就没用的票，只是本轮多留了浮动垃圾。

两种修复思路正好对应两个变化。增量更新可以记录新增关系或使来源再次待扫，让 A 的变化可见。SATB（Snapshot At The Beginning）努力保住开始时的可达集合，在覆盖 B 的字段**之前**记录旧值 C，稍后排空缓冲继续追踪。它无需在开始时复制整张对象图。并发期间新分配的对象还需要专门规则，G1 借助标记开始时区内分配边界等信息处理。标记结束时即便 C 已经从 A 移除，也可能保留到后续周期。

```text
教学伪代码，省略空值、过滤、队列与内存序细节
old = slot.load()
if marking: remember_old(old)
slot.store(value)
if cross_region(slot, value): dirty_card(slot)
```

同一次写入可以既触发 SATB 的旧值处理，又涉及跨区写后的脏卡。前者解决并发快照，后者解决局部回收入口。两者都叫屏障，也都不同于 Java 并发语义里的 volatile 读写。源码对照 [G1BarrierSet 的实现](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1BarrierSet.inline.hpp)，读 `write_ref_field_pre` 和 `write_ref_field_post`，再尝试回答为什么写 null 仍可能有前置工作。

<!--lab:vm-satb-->

#### 两种遗漏能不能用同一个队列修复

转移例子里 A 和 B 若刚好都在 C 的同一区域，赋值并不产生新的跨区边，但标记线程仍会错过 C。把所有写后跨区记录都交给标记器也无济于事。反过来，旧字段原本为 null，在并发标记没有启动时写入一张新的跨区票，SATB 没有旧目标可记，局部收集仍要求能从外部找回新票。用这两个反例检查任何“写屏障就是记录引用”的回答。

下面写一个单线程重放器。给每个对象一个名字，黑色集合表示已扫描，灰色队列表示待扫描。为了突出删除旧边的作用，B 之前先扫描 A，转移后才继续。新边的跨区问题另用一个布尔值表示，故意不把它当作标记根。

```java
import java.util.*;

public class Snapshot {
    static void replay(boolean satb, boolean drop, boolean keepOriginal) {
        Map<String,String> edge = new HashMap<>();
        edge.put("B", "C");
        edge.put("C", "D");
        Set<String> done = new TreeSet<>();
        Deque<String> work = new ArrayDeque<>(List.of("A", "B"));
        done.add(work.removeFirst());
        edge.put("A", "C");
        if (!keepOriginal) {
            if (satb) work.addLast(edge.get("B"));
            edge.remove("B");
        }
        if (drop) {
            if (satb) work.addLast(edge.get("A"));
            edge.remove("A");
        }
        while (!work.isEmpty()) {
            String x = work.removeFirst();
            if (!done.add(x)) continue;
            if (edge.containsKey(x)) work.addLast(edge.get(x));
        }
        System.out.println(done + " liveC=" + edge.containsValue("C"));
    }
    public static void main(String[] args) {
        replay(false, false, false);
        replay(true, false, false);
        replay(true, true, false);
        replay(false, false, true);
    }
}
```

这里 C 后面特意拖着一个 D。若实现只给旧目标打一个“见过”的标记，却从未处理它的出边，D 仍会消失。程序中的 done 是已经展开或在本次循环立即展开的集合，不能在入队时直接塞入 done 又在出队时跳过。`liveC` 只在本图成立，因为所有能指向 C 的对象恰好都是根，不能拿 containsValue 判断任意图的可达性。

| 运行 | 扫描结束 | 结束时 C 可达 | 判断 |
|---|---|---|---|
| 1 | A、B | 是 | C 与 D 都漏了 |
| 2 | A、B、C、D | 是 | 旧边挽救整条链 |
| 3 | A、B、C、D | 否 | 两次记录同一旧目标，只展开一次，留下浮动垃圾 |
| 4 | A、B、C、D | 是 | B 的边还在，黑到白的新边本身不足以造成遗漏 |

再将真实并发的困难加回来。应用线程甲手里还有一小段未交出的旧值缓冲，工作线程乙已经看到公共队列空。此时宣布结束会让第二轮退化为第一轮。结束协议必须把各处可能产生或持有工作的位置都考虑进去，包括取走但尚未展开的工作和未发布的缓冲。HotSpot 17 可查 [SATBMarkQueue](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/shared/satbMarkQueue.cpp) 的过滤、缓冲交接，再在 [G1ConcurrentMark](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1ConcurrentMark.cpp) 里找 remark。过滤已经确定无需再次追踪的值与丢掉尚未检查的一整段缓冲有本质差别。

### 6.5 把局部回收做成反例题

**题目。** 老数组一直指着一张年轻票。应用已不再使用数组，但这轮只收年轻代。票一定会消失吗？若改为先把数组槽写 null，卡表仍脏，是否仍要保留这张票？

**解答。** 局部收集通常不能证明外部老数组已死，扫描到指向票的真实边时会保守地留下它。主动写空后，脏卡只提示“这里要查”，复查读到 null 就没有这条强边了。是否能当轮释放仍取决于其他路径和并发快照。若删除发生在 SATB 标记中，旧值还可能被保留。这正是一次回收与一次业务删除不能逐项对账的原因。

## 7. 垃圾收集器：Serial 到 ZGC

### 7.1 先画执行时间，再记名字

同样要搬 100 份数据，可以让一个 GC 工作线程搬，或让多个线程并行搬。若搬的时候所有业务线程都停下，这两个方案都是 STW（Stop The World）。还可以让一部分追踪或移动与业务同时推进，这叫并发。并发阶段内部照样可以并行。用户在乎最长等了多久，运营还在乎全天能完成多少次报价，这两个目标对 CPU 的使用方式提出了不同要求。

| HotSpot 家族 | 主要组织方式 | 适合先验证的场景 | 要测的代价 |
|---|---|---|---|
| Serial | 典型年轻代单线程复制，老年代停顿整理 | 小堆、资源受限的短任务 | 单次暂停随存活量增长 |
| Parallel | 多线程停顿收集，吞吐优先 | 可容忍阶段性停顿的批处理 | 工作者竞争、长尾暂停 |
| ParNew 与 CMS | 历史组合，年轻代并行复制，老年代并发标记清除 | 阅读旧 JDK 8 事故记录 | 碎片与并发失败 |
| G1 | Region 选区，并发标记，暂停中疏散 | 兼顾尾延迟和吞吐的通用服务 | 跨区扫描、复制与预留 |
| ZGC | 并发标记和迁移，屏障协助访问 | 对长暂停特别敏感且有资源余量 | 并发 CPU、分配等待 |

先运行 `java -Xlog:gc -version` 查看实际选择。[JEP 248](https://openjdk.org/jeps/248) 从 JDK 9 在服务器配置上将默认改为 G1，资源受限环境仍要核实。JDK 8 常见服务器配置使用 Parallel，不能从历史默认推出现有容器的选择。不同发行版对 Shenandoah 等收集器的支持也不同，比较前看目标发行包。

老事故里出现 CMS 时，沿着初始标记暂停、并发标记、重新标记暂停、并发清除理解主流程。业务继续分配，清除还没交回足够空间就可能出现 concurrent mode failure，进入前台收集；即使总空闲尚可，也可能因连续块不足而分配困难。历史调参试图提前启动就是为并发过程留时间。CMS 在 9 废弃、14 移除，参见 [JEP 363](https://openjdk.org/jeps/363)。不要在 17 的启动脚本里沿用 CMS 参数。

<!--lab:vm-workers-->

### 7.2 G1 在哪一刻搬对象

设一块教学用堆分成 12 个等大 Region，E 是 Eden，S 是 Survivor，O 是老区，点为空闲。E、S、O 是角色，地址不必各自连续。一次年轻代收集把年轻区纳入 Collection Set，简称 CSet。若本轮还选择了部分老区，就进入 Mixed 的情形。

```text
收集前      E E O1 . S O2 E . O3 . . .
混合候选    * *    . * *  * .    . . .
```

这里 O2 的大部分对象已死，O1 和 O3 仍很满。复制出 O2 的少数活对象就能收回较多空间，因此值得选。若 O2 的外来引用特别多，扫描成本可能抵消好处。实际策略会根据历史成本、存活估计、候选条件和暂停目标综合决定。所谓 Garbage First 是在约束下争取回收收益，绝非每轮按垃圾字节数从大到小扫完整堆。

```mermaid
flowchart TD
    Y["普通 Young"] --> S["Concurrent Start 暂停"]
    S --> M["并发标记"]
    M --> R["Remark 暂停"]
    R --> C["清理及 Cleanup 暂停"]
    C -->|候选足够| P["Prepare Mixed"]
    P --> X["Mixed 暂停"]
    X -->|仍有收益| X
    X --> Y
    C -->|收益不足| Y
```

读图要留意两条并行的时间线。应用持续消耗 Eden，标记周期进行中仍可有年轻代暂停。另一条时间线估算老区存活度。达到启动条件时，一次 Young 暂停顺带完成并发周期启动工作。根区域扫描等工作与后续年轻代回收存在先后约束。并发标记追踪对象图；Remark 暂停完成剩余标记和引用处理等；清理阶段有并发工作和短暂停顿，决定是否值得进入空间回收阶段。部分完全空的区域可较早释放，无需等到每个老区都参加 Mixed。

Mixed 的含义是同一次疏散同时覆盖年轻区和一部分老区。它不是整堆 Full GC。每次选区后，在暂停窗口里找根、合并待扫描的堆入口、扫描引用、复制幸存对象、修正引用、处理收尾。G1 并发标记并不意味着普通对象的疏散也和应用并发。对照 [Oracle 17 G1 工作周期](https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-g1-garbage-collector1.html)。

<!--lab:vm-regions-->

#### 先在区内划线，再给老区估价

并发标记回答的是某次快照的问题。设 O2 大小 1 MiB，以 KiB 为单位，标记开始时 top 在 768，记录当时的分配边界 TAMS（top at mark start）。结束核算时 top 已经推进到 896。为了单独讨论边界，假定这是本轮角色始终未变的普通老区，区内顺序追加，无重新分配、疏散失败或特殊大对象。把它画成三段。

```text
0                   768         896       1024 KiB
| 快照前已分配部分    | 新追加部分 | 未用尾部 |
                      ↑           ↑
                   起始边界      当前 top
```

在左段从位图与对象大小累计出标记存活 288 KiB。右侧追加的 128 KiB 按这条模型路径隐式计活，得到保守存活估计 416 KiB。若只数标记位对应的 288，会错误地把 128 KiB 新对象当成垃圾。若数位图中置位的个数再乘平均对象大小，又会引入大小分布误差。一个置位起点可能属于一张小票，也可能属于它的大数组。

继续把两个经常都叫“收益”的数分开。已分配部分中估计可回收的垃圾是 `896 − 416 = 480 KiB`。若最终恰好搬走 416，整区释放扣掉副本后能提供的区域容量是 `1024 − 416 = 608 KiB`。两者相差的 128 原本就在尾部，能否在不疏散时直接利用取决于分配器。这部分不能再算作刚刚死亡的对象。如果并发期间有 96 KiB 快照对象失去最后一条边，估计还可能偏保守。不能从标记统计精确复原暂停时每一个真实引用。

在 [HotSpot 17 的 HeapRegion 定义](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/heapRegion.hpp) 中查 `top_at_mark_start`、`marked_bytes`、`live_bytes`，先区分上一轮可用结果与本轮正在形成的结果。再查 [并发标记的区统计](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1ConcurrentMark.cpp)。实现中会交换标记信息，区也可能在周期中被回收或改变角色。这里冻结一个区，是为了说明边界的作用。

#### 把一个并发周期排成两列

假设开始时一个根指向幸存区中的票 S，S 指向老区 O2 的对象 P。年轻代随时可能再次收集，若还没沿 S 找到 P 就重用 S 的区，单靠并发线程之后按原地址追踪已经来不及。这是理解根区域扫描约束的切入点。下图只放发生先后，不用线段长度表示耗时。

```mermaid
sequenceDiagram
    participant Y as 疏散工作
    participant M as 并发标记
    participant A as 应用
    Y->>M: 启动周期，留下幸存区入口
    M->>M: 扫根区域，发现老区引用
    A->>A: 创建下一批票
    M-->>Y: 根区域扫描完成
    Y->>Y: 可以进行下一轮年轻代疏散
    M->>M: 在周期内继续追踪老区
    A->>M: 覆盖旧边时留下快照工作
    M->>M: 在 Remark 完成剩余追踪
```

如果下一次年轻代收集很早就有需求，根区域扫描需要先完成。约束只到这一步，后面的大部分标记可以跨越多次年轻代收集。图中应用和并发线程的若干行可交错，遇到暂停时应用不继续写。用 [Oracle 对 G1 标记各阶段的描述](https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-g1-garbage-collector1.html) 核对。看到一次 Concurrent Start，接着好几次 Normal，最后才出现 Remark，不意味着每一个 Normal 都重启了一轮全新标记。

现在再问为何有时 Remark 后根本没有 Mixed。若候选区除全空可直接归还者以外大多很满，为少数空洞去复制大量存活对象，代价可能超过收益。即使进入 Mixed，仍要从当前入口重新找到需要疏散和改写的引用。位图提供的是对象存活估计，无法告诉收集器应用的哪个数组槽里还留着旧地址。这里恰好需要第 6 章的入边索引。

### 7.3 从阶段名倒推工程问题

打开 `-Xlog:gc+phases=debug`。版本不同会调整名称，先把大阶段和子项的包含关系画好。下面按 17 常见输出解释。

| 阶段或子项 | 主要工作 | 报价服务中优先核对 |
|---|---|---|
| Pre Evacuate Collection Set | 准备本次疏散 | 选区规模、准备成本 |
| Merge Heap Roots | 整合待扫描的堆入口 | 脏卡积压、记忆集规模 |
| Ext Root Scanning | 从堆外部入口找引用 | 活动线程及根的规模 |
| Scan Heap Roots | 扫描卡片等堆中入口 | 长寿命数组跨区更新 |
| Object Copy | 复制幸存对象并处理相关引用 | 在途明细、晋升与有效带宽 |
| Post Evacuate Collection Set | 引用处理、释放区域及其他收尾 | 引用对象数量、疏散失败 |

父阶段包含子项。多个 worker 的 Sum 是各线程用时累加，不能把它当成墙钟暂停。设四个线程的某项分别用了 2、2、2、9 ms，Sum 为 15 ms，平均 3.75 ms；等待最慢工作者就可能要接近 9 ms。若 Max 远高于 Avg，考虑负载倾斜、调度和 CPU 限额，继续看其他阶段及系统指标。不能仅凭一项最大值就定性。

读 [G1 的暂停执行代码](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1CollectedHeap.cpp) 时先找 `do_collection_pause_at_safepoint`，再沿 `evacuate_initial_collection_set` 找根扫描和疏散。接着打开 [g1Policy.cpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1Policy.cpp) 搜 `predict`，区分“如何估价”和“如何执行”。把方法职责写在日志边上，比背十几个选项有效。

**一次预算练习。** 假设历史样本估计某次暂停基础成本 6 ms，年轻区还需 12 ms，目标 30 ms。三个可选老区的预计花费为 4、7、8 ms，净回收 6、7、5 MiB。按收益/时间排序，前两个合计 11 ms，预估总计 29 ms，能收回 13 MiB。若本轮年轻对象突然大量存活，年轻部分实际花 25 ms，光基础加年轻就超标。这是教学估算，真实策略还有最小进度等约束。`-XX:MaxGCPauseMillis` 是软目标，目标更紧可能令年轻区更小、暂停更频繁。

### 7.4 三种“空间不够”不能混着治

**找不到连续区。** G1 对达到半个 Region 量级的大对象使用 Humongous 路径。精确边界要看版本源码，HotSpot 17 的 `is_humongous` 对按 HeapWord 计的对象大小使用严格大于阈值判断，见 [g1CollectedHeap.hpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1CollectedHeap.hpp)。计算包含对象头和对齐。Region 为 1 MiB 时，`byte[524288]` 加头已超过半区。一个总长 2.1 MiB 的对象需要三个连续区，最后一段尾部通常不能分给普通对象。四个分散的空闲区也未必能满足它。部分大对象能被较早回收，不能认为都必须等 Full GC。

**疏散落点不足。** 复制要先得到目标空间才有机会释放来源。`To-space exhausted` 表示疏散中可用目标空间吃紧，部分对象可能留在原地，需要额外修复工作。此时要一起检查堆余量、突然升高的幸存率和晋升，以及是否有大数组争用空区。疏散失败不必然在同一条日志后立刻出现 Full GC。

**回收速度落后。** 设老区净消耗 80 MiB/s，从启动标记到有足够空间返回需要 3 s，中间就要约 240 MiB，尚未计尖峰和疏散预留。若启动时实际可支配的余量仅 150 MiB，单纯调低暂停目标救不了这笔账。G1 的自适应 IHOP 会根据历史分配和周期耗时等调整启动时机。`InitiatingHeapOccupancyPercent` 在启用自适应时有初始引导作用，不能当成全过程固定的堆使用率开关。参阅 [G1 调优指南](https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-garbage-collector-tuning.html)。

#### 同样空出三个区，为什么一个方案能搬另一个不能

给一次 Mixed 配三个全空目标区，每区 1024 KiB，没有其他可接纳副本的位置。年轻幸存者要留在 Survivor 的有 900 KiB，晋升的有 800 KiB，候选老区甲、乙分别估计要搬 416、640 KiB。暂不计并行分配尾部，并假定对象足够小能按总量装箱，同角色可以共享目标。来源区在成功前都不算落点。

| 选择 | Survivor 需求 | Old 需求 | 分别向上取整所需区数 |
|---|---:|---:|---:|
| 只收年轻区 | 900 | 800 | 1 + 1 |
| 再加甲 | 900 | 1216 | 1 + 2 |
| 再加甲、乙 | 900 | 1856 | 1 + 2 |

最后一行看似正好，老区余 192，幸存区余 124。现在有 220 KiB 原预计死亡的对象需要直接晋升。总需求 `900 + 2076 = 2976 KiB` 仍小于 3072，Old 却要第三个区。把剩余 124 KiB 当成通用现金会错误地通过这张预算单。若撤下乙，Old 降到 1436，能放进两个区。若额外存活的 220 全部要进 Survivor，则 Survivor 变成 1120，Old 仍为 1856，同样需要四区。真实策略还有幸存失败后转入老区等选择，后一种情况若允许把溢出的 96 移到 Old，理论上又能放下。首先说清允许怎样改变去向，才能判断容量是否足够。

再给第二个方案加一道对象不可拆分的限制。两个老目标各剩 300 KiB 时来了一个普通的 400 KiB 对象，合计仍余 600，单个目标却放不下。小对象近似在这里失效。若对象为 600 KiB，按本例区大小又要转入大对象问题，不能继续使用同一个装箱规则。实际收集器会尝试其他分配路径、处理失败对象和自适应调整，表中没有复刻其决策器。对照 [G1ParScanThreadState 的复制和失败处理](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1ParScanThreadState.cpp) 找 `copy_to_survivor_space` 与 `handle_evacuation_failure_par`。重点读失败后怎样防止别的工作者把同一旧对象误当成未处理对象。

#### 只差一个字节的边界实验

用固定的 1 MiB 区验证“半区”到底是按负载还是按整个对象算。传统 16 字节数组基址、8 字节对齐下，负载 524272 加头恰好 524288。再加一个字节则向上对齐到 524296。HotSpot 17 这条严格大于的判断应区分这两批数组。不要靠一次小分配是否引起 GC 来判定，在数组仍被引用时制造足够的普通分配以输出区域统计。

```java
public class Boundary {
    static final byte[][] keep = new byte[8][];
    static volatile byte[] last;
    public static void main(String[] args) {
        int n = Integer.parseInt(args[0]);
        for (int i = 0; i < keep.length; i++) keep[i] = new byte[n];
        for (int i = 0; i < 4096; i++) last = new byte[16384];
        System.out.println(keep.length + " x " + keep[0].length);
    }
}
```

```powershell
javac --release 17 -g Boundary.java
foreach ($n in 524272,524273,1048576) {
    java -Xms32m -Xmx32m -XX:+UseG1GC -XX:G1HeapRegionSize=1m "-Xlog:gc+heap=info,gc+init=info:file=b-$n.log" Boundary $n
    Select-String -Path "b-$n.log" -Pattern 'Heap Region Size|Humongous regions' | Select-Object -Last 4
}
```

三批业务数组对大对象区的预期贡献依次为 0、8、16 个区。最后一批负载刚好一整区，加头后每个数组多要一个区，八个数组末尾浪费合计 `8 × (1048576 − 16)` 字节。对照多轮中数组全部创建后的稳定行，启动时还没填满 keep 的行会偏小，运行环境的其他大对象也可能抬高基线。若第一、二批没有分开，先用第 4 章 agent 测两个数组的浅大小，再核对实际区大小、对象头和当前 JDK 源码的判定。`--release 17` 不会锁定这些参数。

反问一句，第一批没有大对象区就一定更省吗？第一批对象需要普通分配空间，幸存时还可能在疏散中占用落点，两个恰好半区的对象也不保证总被紧密排到同一区。第二批有明显尾部浪费，却有不同的分配和回收路径。这个实验能判别边界和区需求，选择业务分片长度还需要测复制、峰值并存和编码次数。

### 7.5 ZGC 怎样允许一边读一边搬

想象线程取到旧票地址 p，GC 已经决定迁移这张票。若任由应用向旧位置写入，另一线程却读新位置，就会产生两份不一致的状态。ZGC 把一部分判断放到引用访问路径上。带有元信息的引用可让屏障快速判断当前阶段能否直接使用；需要协助时走慢路径，查找转发信息或参与迁移，返回可用引用，并在适当时修复原引用槽。下面是概念图，各版本的编码和屏障职责不同。

```mermaid
flowchart LR
    %% narrow: TD
    A["加载引用"] --> B{"可直接用"}
    B -->|是| C["访问对象"]
    B -->|否| D["查转发或协助迁移"]
    D --> E["取得有效引用"]
    E --> C
    E -.-> F["按需修复槽位"]
```

以非分代 ZGC 的典型周期理解日志。Pause Mark Start 切换到标记阶段，并发追踪大部分对象；Pause Mark End 尝试完成标记，必要时继续并发工作；并发选择迁移集合，Pause Relocate Start 切换迁移状态，随后进行并发迁移。不要将整条 Garbage Collection 周期的时间当成应用全程停止的时间。同步边界、线程到达安全点和系统调度仍有成本。

分代 ZGC 利用年轻对象死亡率高的现象。它需要发现老到新的边，在写引用时借助存储屏障维护记忆信息，并承担并发标记相关工作；读屏障主要处理访问对象时的地址有效性。不要把 G1 的卡表实现逐行套到分代 ZGC，也不要拿某一版着色指针的位分配当作规范。设计动机及屏障分工见 [JEP 439](https://openjdk.org/jeps/439)。

| 运行版本 | 实验选择 | 阅读旧文章时要改的地方 |
|---|---|---|
| 11 至 14 | 实验阶段，依平台和构建确认支持 | 旧文可能需要解锁实验选项 |
| 15 至 20 | `-XX:+UseZGC` 为非分代 | [JEP 377](https://openjdk.org/jeps/377) 转正 |
| 21、22 | 分代需另加 `-XX:+ZGenerational` | 只开 ZGC 仍走非分代 |
| 23 | 只开 ZGC 默认分代 | [JEP 474](https://openjdk.org/jeps/474) 切换默认模式 |
| 24 起 | `-XX:+UseZGC` | [JEP 490](https://openjdk.org/jeps/490) 移除非分代模式，去掉旧模式开关 |

最后两行说的是**选择 ZGC 后**的行为。即使各段 Pause 都很短，若并发回收还没腾出空间，申请内存的线程也可能发生 Allocation Stall。若 CPU 已被配额卡满，屏障与并发线程还会和业务抢时间。低暂停设计不能给每个请求承诺一个固定时限。

<!--lab:vm-relocate-->

### 7.6 选型答辩

**题目。** 相同堆上，G1 的暂停最长 28 ms，ZGC 最长 1 ms。能否建议所有实例切换？这些数字仅是题设。

**解答。** 先补齐在同一到达速率、请求大小、预热和 CPU 配额下的完成吞吐、超时率、端到端 P99/P999、分配等待、RSS 与 CPU。若 G1 的 28 ms 很少落在慢请求上，瓶颈可能是审计队列；若 ZGC 把暂停压低却让处理能力低于到达速率，排队会不断加长。小堆短任务可把 Serial 或 Parallel 也列入基线。只有在延迟目标得到改善、吞吐与资源预算都能满足、长时间测试没有失速时才逐步放量。第 10 章给出同一程序切换收集器的命令。

## 8. 内存分配与回收策略

### 8.1 先算流量，再看一张票的去向

把审计比例从零调到万分之一。逻辑上每次请求仍创建一张票。假定本轮确实物化了全部票和数组，使用第 4 章测得的 4136 字节，忽略其余分配。每秒 10000 次请求产生 41360000 字节，约 39.44 MiB/s。若每秒只有一份审计被长久保存，长期新增的这部分只有约 4 KiB/s。要是每张票都需等 2 秒才能完成响应，稳态在途量约 20000 张，单这一项就要 78.89 MiB。

这三个数字的单位不同。分配率决定多久填满可分配空间，长期保留率决定基线斜率，平均在途量还受请求时间影响。若下游变慢，堆先变高，再产生更多暂停，暂停又拖慢消费，就可能形成反馈。单看“GC 后堆很大”推不出最初故障点。

```mermaid
flowchart TD
    Q["创建表达式"] --> J{"分配可消除"}
    J -->|是| V["仅保留所需值"]
    J -->|否| H{"G1 大对象"}
    H -->|是| R["连续大对象区"]
    H -->|否| E["普通分配路径"]
    E --> G{"年轻代回收时存活"}
    G -->|否| D["回收空间"]
    G -->|是| S["幸存或晋升"]
```

图中省略了缓冲外分配、失败重试和特殊的 VM 内部分配。TLAB 填满、Eden 空间不足、堆容量不足是三个不同层次的事件。用 `-Xlog:gc+tlab=debug` 查看一轮汇总中的 refills、slow allocs 和 waste，再对照回收次数。一次 refill 通常不会触发一次 GC。很多线程各留一点尾部，节省竞争也会有成本。

### 8.2 对象年龄按什么计时

设 A 在暂停前一刻分配，B 在上一轮暂停刚结束后分配。下次两者都被复制到 Survivor，年龄可以一样。年龄更接近经历了几次相应的幸存复制，与活了几秒没有固定比例。已经晋升的对象也不会每过一轮年轻代 GC 就继续按这个规则累加。

<!--lab:vm-survivors-->

用一张年龄表推导 HotSpot 一条典型路径。假定期望幸存容量 6 MiB，最大阈值 15，统计得到以下数据。

| 新年龄 | 该年龄大小 | 从小到大的累计大小 |
|---:|---:|---:|
| 1 | 2 MiB | 2 MiB |
| 2 | 3 MiB | 5 MiB |
| 3 | 1 MiB | 6 MiB |
| 4 | 2 MiB | 8 MiB |

从 1 开始累计，第一次**超过**目标是在 4 岁，得到候选 4，再受最大阈值上限约束。若上限为 3，采用的值至多为 3。对照 [ageTable.cpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/shared/ageTable.cpp) 的 `compute_tenuring_threshold`，注意 `>` 而非 `>=`。目标大小与收集器给出的 Survivor 容量和 `TargetSurvivorRatio` 有关。表中没有任何单个年龄组超过 6 MiB，累计仍会触发调整。

日志里的 `new threshold` 是计算出来供后续决策使用的值，不能回头断言本轮已经按它移动。具体收集器可能在复制前比较旧年龄，并在成功进入幸存区后才增长年龄。目标空间不足还能导致提前晋升。把 `MaxTenuringThreshold=15` 解读成对象必定第十五次搬入老年代，会同时漏掉动态阈值和空间压力。用 `-Xlog:gc+age=trace` 把相邻多轮对起来。

<!--lab:vm-tenure-->

#### 给同一批票做两轮年龄结算

读到年龄表时最容易把“已经看见的幸存者”和“下一次仍会活着的幸存者”当成同一批数据。假设上一轮结束后有前表的四组，下一轮开始复制前用阈值 4。采用旧年龄小于 4 尝试进入幸存区、否则晋升的教学规则。另有本轮 Eden 新对象 40 MiB，旧年龄记 0。先假设所有落点充足。

| 旧年龄 | 来源 MiB | 到这次暂停仍活 MiB | 新年龄及去向 |
|---:|---:|---:|---|
| 0 | 40 | 4 | 1 岁，4 |
| 1 | 2 | 1 | 2 岁，1 |
| 2 | 3 | 2 | 3 岁，2 |
| 3 | 1 | 1 | 4 岁，1 |
| 4 | 2 | 0.5 | 老区，0.5 |

先验算质量守恒。来源总计 48，本轮死亡 39.5，复制 8.5，其中新年龄表只收录 8，另外 0.5 晋升。若有人拿两张幸存表总量都等于 8 来证明没有晋升，表中已经给出反例。原来 4 岁组消失的 2 MiB 中还有 1.5 死亡，也不能整组算成晋升。

将新表 4、1、2、1 按年龄累加，得到 4、5、7、8。若下次目标仍为 6，阈值变成 3。假如下轮所有这些票都活，按相同规则至少有旧年龄 3 和 4 的共 3 MiB 需要去老区。若在此之前重试完成、四组全被释放，则这张表贡献的晋升为零。年龄表只能帮助估计风险，给不出业务确认的时间。

再取消空间充足假设，假定本轮只能容纳 6 MiB 幸存数据，允许溢出晋升。至少还要把 2 MiB 送往老区，晋升下界变成 2.5。不能直接把新表中最大年龄两组删去凑出 2，真实复制的访问顺序未必按年龄排队。这个区别可从 [HotSpot 17 的复制目标选择](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1ParScanThreadState.inline.hpp) 与 [复制慢路径](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/gc/g1/g1ParScanThreadState.cpp) 对照检查。

### 8.3 晋升不是无条件承诺

传统分代收集要在开始前考虑幸存区容不下时老年代是否能接纳。最保守估计是所有年轻对象都活着，历史平均晋升量能给出更便宜也更冒险的估计。老文章常出现连续空间、历次平均晋升和 HandlePromotionFailure。这是特定年代实现的决策背景，并非现代 HotSpot 所有收集器共同执行的固定流程。

在 G1 里可以做一笔近似预算。一次回收预计存活 52 MiB，能用于 Survivor 的容量按 12 MiB 算，剩余至少 40 MiB 要找别的去处。若可用老区目标仅 32 MiB，即使完全没有填充浪费也差 8 MiB。若按 Region 取整、并行工作线程的局部分配缓冲还有尾部，真实压力更大。释放来源区需要先完成疏散，不能把所有即将回收的垃圾预先算成可用落点。

**为什么不把 Survivor 调得很大？** 固定堆里它会挤占其他空间，可能使 Eden 更快耗尽，而且长期存活的对象反复搬动后仍要晋升。若对象普遍在第 2 轮就死亡，多给一轮幸存机会可能有收益；若所有票都要留一小时，同样的改动可能增加复制成本。观察年龄分布以及老区后续能否回落，才能判断去向是否合理。

<!--lab:vm-reserve-->

### 8.4 一个 new 能否整个消失

先把票据简化为两个整数。若编译器内联了构造器和使用它的方法，看到对象从未传给不可分析的代码、没有身份需求，就可能把字段分解成独立的值。下面两行在逻辑上构造对象，机器码可以只保留乘法。

```java
Pair p = new Pair(unit, count);
return p.unit * p.count;
```

逃逸分析研究对象会被哪些地方观察到。返回引用从当前方法逃逸，但调用方若被一起内联，分析范围变大，仍有机会消除分配。反过来，源码作用域很小也不够，交给未知回调、存到静态字段、复杂的控制流合并等都会影响证明。标量替换可以让字段停留在寄存器或溢出槽里，无须在栈上排出一个连续、有对象头的 Pair。锁消除是另一种可能的优化，局部私有锁若不可能被别的线程竞争，且语义允许，编译器可以去掉同步开销。

HotSpot C2 的经典逃逸分析有流不敏感等限制。第 2 章的 `keep` 只有极小概率为真，仍可能令整条分配路径难以消除。JIT 也可能依据运行历史对极少见分支作推测优化。尤其是 4096 字节数组，不要从“两整数被消掉”推到“所有数组也消掉”。源码入口是 [escape.cpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/opto/escape.cpp) 的 ConnectionGraph。阅读时分别找对象节点、指向关系、逃逸状态和 scalar replaceable 判断，关注哪些操作使候选失去资格。

<!--lab:vm-large-->

#### 一个调用点如何从间接调用变成加法

第 3 章用接口描述符找到了正确的实现。现在让一个接口调用在几十万次请求里都遇到同一个接收者类型，然后只换一次规则。先把语义算出，才知道编译器必须保护什么。

```java
import java.nio.file.Path;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;

public class SwitchFee {
    interface Fee { int add(int x); }
    static final class A implements Fee {
        public int add(int x) { return x + 3; }
    }
    static final class B implements Fee {
        public int add(int x) { return x + 7; }
    }
    static int quote(Fee f, int x) { return f.add(x); }
    static long batch(Fee f) {
        long sum = 0;
        for (int i = 0; i < 500000; i++) sum += quote(f, i);
        return sum;
    }
    public static void main(String[] args) throws Exception {
        Fee a = new A(), b = new B();
        Path file = Path.of(args.length == 0 ? "same.jfr" : "change.jfr");
        try (Recording r = new Recording()) {
            r.enable("jdk.Deoptimization").withStackTrace();
            r.start();
            System.out.println("first=" + batch(a));
            System.out.println("one=" + quote(args.length == 0 ? a : b, 120));
            System.out.println("last=" + batch(args.length == 0 ? a : b));
            r.stop();
            r.dump(file);
        }
        try (RecordingFile in = new RecordingFile(file)) {
            while (in.hasMoreEvents()) {
                var e = in.readEvent();
                if (!e.getEventType().getName().equals("jdk.Deoptimization")) continue;
                var m = e.getValue("method");
                if (m instanceof jdk.jfr.consumer.RecordedMethod method
                        && method.getType().getName().equals("SwitchFee"))
                    System.out.println(method.getName() + " bci=" + e.getInt("bci")
                            + " reason=" + e.getString("reason")
                            + " action=" + e.getString("action"));
            }
        }
    }
}
```

使用带 JFR 的完整 HotSpot JDK。先执行 `jfr metadata --events jdk.Deoptimization` 核对事件与字段，若构建不支持，仍可去掉录制部分，只跑两组计算。两组分别写 same.jfr 和 change.jfr，在空实验目录运行。PowerShell 试验命令如下。

```powershell
javac --release 17 -g SwitchFee.java
javap -c -p SwitchFee
java -Xbatch -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining SwitchFee > same.txt
java -Xbatch -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining SwitchFee change > change.txt
Select-String -Path change.txt -Pattern 'SwitchFee|first=|one=|last=|bci='
jfr print --events jdk.Deoptimization change.jfr
```

第一批求和先算 `500000 × 499999 / 2 = 124999750000`，再加 `500000 × 3` 得 125001250000。对照组 one 为 123，末批与首批相同。换规则后 one 为 127，末批应多两百万，即 125003250000。两个类和两个实例都在预热前准备好，刻意排除了“调用前一刻才加载 B”这个解释。只在切换时创建 B 的写法会把类层次变化与接收者分布变化混在一起。

在 `javap` 里，quote 常见的前三条是 `0 aload_0`、`1 iload_1`、`2 invokeinterface`。反汇编完全没写“把 x 加三”。在解释执行或收集剖面的编译版本里，运行时能积累这个调用点的接收者类型分布。若几乎全是 A，优化编译器可以尝试把 A.add 内联到 quote，甚至再内联进 batch。为保证任意合法输入都正确，可以生成类似这样的控制流。图中略去 null 的异常处理，具体机器码不保证采用此形状。

```mermaid
flowchart TD
    I["取到接收者和 x"] --> G{"接收者属于预期类型 A"}
    G -->|是| F["直接算 x 加 3"]
    G -->|否| S["进入另一条正确路径"]
    S --> C["普通调用或另一种内联实现"]
    S --> D["陷入运行时恢复解释状态"]
```

**看懂为什么值得做。** 如果只有一次间接调用被替换，省的也许只是查目标和调用的成本。内联之后调用者能同时看到循环变量 i 与加法，临时对象的创建和使用也可能相遇。常量传播、冗余检查消除和标量替换才有更大的分析范围。代价是机器码变长、编译花费上升，还需要在能离开优化路径的位置保存足以恢复状态的资料。HotSpot 的分层与代码缓存背景见 [性能增强说明](https://docs.oracle.com/en/java/javase/17/vm/java-hotspot-virtual-machine-performance-enhancements.html)。

#### 把编译编号、字节码位置、反优化事件分别对上

第一次读输出先只圈出 quote 和 batch 的编译行，保留前面各列。常见 HotSpot 分层输出里，编译编号区分生成的代码版本，层级 1 至 3 常由 C1 承担，4 常为 C2。带百分号并附 `@` 字节码位置的通常是 OSR 版本，用于已经在运行的循环。普通入口版和循环中途入口版能同时存在。源码只调用两次 batch，循环却走了一百万步，这就解释了为什么很少进入一个方法也可能值得编译。

第二遍顺着缩进看 PrintInlining。`batch` 下的 `@ ... SwitchFee::quote` 给出 batch 内的调用位置，再下一层 `@ 2 ... A::add` 指向 quote 内的位置。前一个位置可以与后一个不同。若某条记录说 `no static binding`，请继续看后面的高层级编译，有了剖面后结论可能改变。若看到 `inline (hot)`，它描述某次编译的决定，不能保证随后每次都进入这个版本。记录中方法名相同也要按编译任务分组。

第三遍才看 `jdk.Deoptimization`。例如若出现 `quote bci=2 reason=class_check`，就把 bci 2 对回接口调用，结合接收者切换和对照组检查是否与类型检查失败相符。展开原事件再核对 method、compileId、时间和栈。内联情况下，事件描述的字节码方法可能只是编译单元中的一个逻辑帧。不要拿 quote 的所有编译行和每个事件强行一一配对。事件字段可在 [HotSpot 的 JFR 元数据定义](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/jfr/metadata/metadata.xml) 中搜 Deoptimization，录制和读取见 [Recording](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html) 与 [RecordingFile](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)。

`made not entrant` 的字面含义限于这份机器码不再接收新的常规入口。高层级版本替换旧版也能出现这个字样，不能据此证明某个活动帧刚刚因为 B 而退回解释器。另一方面，日志里只有一次事件也无法证明所有后续 B 都很慢。编译器可以重新收集信息，改为同时处理两种类型，或者保留通用调用。即使一条相关事件都没有，只要两组结果正确，也应先考虑没有形成推测、用了慢分支、优化发生在另一个调用者中或录制未覆盖。`-Xbatch` 让编译等待行为发生变化，实验不能据此比较线上耗时。

本书在 Windows HotSpot 25+37 上按上面命令各跑一轮，筛出下面三类记录，同类重复行合并。用 `javap` 复查 batch 的 4 是 `iload_3`，7 是 `if_icmpge`，quote 的 2 是 `invokeinterface`。这里把两份原始输出中实际出现的位置保留下来，方便换版本时重新定位。

| 方法与位置 | reason | action | 同规则组 | 切换组 |
|---|---|---|---|---|
| batch 7 | unstable_if | reinterpret | 有 | 有 |
| quote 2 | class_check | maybe_recompile | 未见 | 有 |
| batch 4 | profile_predicate | maybe_recompile | 未见 | 有 |

第一行落在控制循环退出的条件上，两组都要走到退出分支。第二行才是我们要验证的调用点。第三行虽然位置落在循环头附近，不能把 `iload_3` 解读成 Java 规定的类型检查指令，编译器生成的保护条件也要映射回能恢复执行的字节码位置。只根据三行不能判断一次请求付出了多少时间，也不能从 maybe_recompile 断言已经完成重编译。

#### 反优化时为什么不能把方法从头再跑

把 batch 的某一轮定格在 i 等于 120，假定此前全用 A。进入 quote 前，已经累计 `0 + … + 119 + 120 × 3 = 7500`。现在设这一轮第一次接到 B。为便于推理，想象把 f 换成每轮从数组取出的规则。当前轮的贡献应为 127，下一轮开始时 sum 必须是 7627。若从方法开头重来，不但要恢复原输入，还可能重复已经发出的审计记录。

在一个可能的恢复点，需要还原外层循环进度、已累计的 long、内层调用的接收者和 x、应该恢复的字节码位置。若内联前有三个 Java 方法，机器上可能只有一份优化帧，恢复时可以展开为多个逻辑帧。若某个本来被标量替换的 Pair 在恢复后的代码里还要以对象形式被使用，运行时还可能需要重新物化对象、填回字段并保持别名关系。两个局部引用原来指向同一对象，不能恢复成两个相等却不同的对象。

这与第 5 章的 OopMap 有联系，但仅知道哪些寄存器里是引用还不够。还得知道某个值对应哪个内联作用域的哪个变量，哪些值是常量，哪些对象需要重建，恢复后应继续还是在合适位置重新执行某条指令。查 [HotSpot 17 deoptimization.cpp](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/hotspot/share/runtime/deoptimization.cpp) 中 `fetch_unroll_info`、`realloc_objects`、`unpack_frames`。读源码时把“重新构造执行状态”和“给后续编译留下反馈”分别标色。这个过程要维护 Java 语义，既不能重复已生效的写入，也不能因优化假设失败就向业务抛 ClassCastException。后一种异常是第 3 章显式类型约束被违反时的结果。

**把试验做得更有区分力。** 另起一轮，在第一批循环就按奇偶交替传入 A、B，令同一个 quote 调用点从预热期就见过两种接收者。第一批的附加值为 `250000 × (3 + 7)`，校验和应为 125002250000。若优化日志出现两种类型都有相应内联路径，且晚切换组独有的类型检查事件消失，证据支持“稳定的单一类型历史促成了这次推测”。若仍有事件，先比较 bci 和 reason，循环退出的罕见分支也可能产生事件。不能把所有反优化都算到接口调用头上。

### 8.5 用每线程分配字节做对照

这个程序使用 HotSpot 常见的 `com.sun.management.ThreadMXBean` 扩展。先预热，再在主线程上统计一批操作。volatile 发布使其他线程原则上能观察到每次对象身份；两条路径都返回校验和，避免结果完全没人需要。仅最后一个对象仍被静态字段保留，因此可以同时验证“高分配、低保留”。

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public class EscapeProbe {
    static class Pair {
        final int unit, count;
        Pair(int u, int n) { unit = u; count = n; }
    }
    static volatile Pair last;
    static int local(int x) {
        Pair p = new Pair(x, 2);
        return p.unit * p.count;
    }
    static int publish(int x) {
        Pair p = new Pair(x, 2);
        last = p;
        return p.unit * p.count;
    }
    static long batch(boolean visible, int n) {
        long total = 0;
        for (int i = 0; i < n; i++)
            total += visible ? publish(i) : local(i);
        return total;
    }
    public static void main(String[] args) {
        ThreadMXBean m = ManagementFactory.getPlatformMXBean(ThreadMXBean.class);
        if (m == null || !m.isThreadAllocatedMemorySupported()) return;
        if (!m.isThreadAllocatedMemoryEnabled()) m.setThreadAllocatedMemoryEnabled(true);
        long id = Thread.currentThread().getId();
        for (int i = 0; i < 20; i++) batch(i % 2 == 0, 100000);
        for (boolean v : new boolean[]{false, true}) {
            long before = m.getThreadAllocatedBytes(id);
            long result = batch(v, 1000000);
            long bytes = m.getThreadAllocatedBytes(id) - before;
            System.out.println(v + " sum=" + result + " bytes=" + bytes);
        }
    }
}
```

```bash
javac --release 17 EscapeProbe.java
java -Xmx128m -Xbatch EscapeProbe
java -Xmx128m -Xbatch -XX:-DoEscapeAnalysis EscapeProbe
```

两条路径的校验和应为 `999999000000`，由 0 到 999999 的和乘 2 得到。典型 C2 环境中第一轮 local 的分配量接近零，publish 接近一百万个 Pair；关闭逃逸分析后差距可能缩小。若看不到差距，用 `-XX:+PrintCompilation` 确认是否进入优化编译，重复独立进程并检查编译器、对象头和选项。分配计数是近似统计，后台编译、预热、类初始化和测量边界会带来噪声。这里比较字节，不比较耗时，volatile 发布本身就有额外时间成本。

**作业。** 将 `last` 换成 `static final Pair[] ring = new Pair[128]`，每次写 `ring[x & 127] = p`。假定都物化且最后一批已完成，分配和保留各是多少？

**解答。** 一百万次发布仍可能分配一百万个 Pair，但数组最终至多引用最后 128 个。按 24 字节估算，分配总量约 2400 万字节，保留的 Pair 仅 3072 字节，另加数组自身。环覆盖旧槽后不保证立刻收回旧对象。如果返回的对象还被别的任务保存，128 只是这一个环的引用上限。真实并发环形队列还要处理覆盖未消费数据和可见性问题。

## 9. 类加载机制与双亲委派

### 9.1 把第一次请求慢拆成可以观察的阶段

启动 `java Quote`，系统要找到名为 Quote 的入口类。它还可能提前取得 Ticket 的定义，但不能随意提前执行会打印信息的 `Rules` 初始化。类加载和类初始化之间，至少隔着验证、准备等链接工作。按 [JVMS 第 5 章](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html) 画出主要约束。

```mermaid
flowchart LR
    %% narrow: TD
    A["加载"] --> B["验证"]
    B --> C["准备"]
    C --> E["初始化"]
    C -.-> D["解析符号"]
    E -.-> D
    E --> F["使用"]
    F --> U["可能卸载"]
```

加载得到类的二进制表示并建立运行时类型和相应 Class 对象。字节可以来自目录、JAR、运行时生成或其他受控来源。验证检查 class 格式、类型安全以及指令控制流等，避免例如在需要引用的位置塞入随意整数。准备为静态字段建立存储，赋予默认值。解析把类名、字段名和描述符等符号落实为可用的运行时结果，并检查访问权限。虚拟机可选择积极或惰性解析，报错时机受规范约束。

初始化执行类初始化语义。Java 编译器通常把需要运行的静态字段初始化表达式和静态块按源码次序合成 `<clinit>()V`。这个方法可以不存在。实例构造器 `<init>` 则针对每个实例，可有不同参数。`static final int VERSION = 7` 这类常量变量的值经 ConstantValue 属性表达，在规范初始化流程中先于普通静态初始化代码赋好，不靠 `<clinit>` 中的普通赋值指令。把“所有 final 都在准备阶段执行右边表达式”作为规则，遇到方法返回值就会出错。

### 9.2 四次看起来像读类的操作

```java
public class InitProbe {
    static int trace(String name, int n) {
        System.out.println(name);
        return n;
    }
    static class Parent {
        static final int LIMIT = 8;
        static final Integer BOX = trace("parent", 9);
        static int fee = 3;
    }
    static class Child extends Parent {
        static int value = trace("child", 12);
    }
    public static void main(String[] args) throws Exception {
        System.out.println(Child.LIMIT);
        Class<?> k = Child.class;
        Class.forName(k.getName(), false, k.getClassLoader());
        Child[] a = new Child[2];
        System.out.println(a.length);
        System.out.println(Child.fee);
        System.out.println(Child.value);
    }
}
```

依次输出 `8`、`2`、`parent`、`3`、`child`、`12`。逐行解释比背一串“主动使用”更可靠。

1. 基本类型或 String 的 final 变量由常量表达式初始化，才可能是这里所说的常量变量。`Child.LIMIT` 在客户端可被直接替换为 8。Integer 即便声明 final 也不满足这个类型条件。
2. `Child.class` 得到镜像，不要求执行 Child 的静态初始化。`Class.forName` 的三参数版本传 false 不请求初始化。新建引用数组只创建含两个 null 槽的数组，组件类型也无需因此初始化。
3. `fee` 实际声明在 Parent。用子类名访问继承的静态字段，触发的是声明类初始化。先计算 BOX，打印 parent，再给 fee 赋值。这里没有 child。
4. 读 `Child.value` 才需要初始化 Child，父类已经完成。若第一句就是 `new Child()`，则先完成相关类的初始化，再进入实例构造链。

主动使用还包括调用声明类的静态方法、给静态字段赋值、某些反射操作和特定方法句柄的首次调用等。初始化一个类前也可能要初始化声明默认方法的相关父接口；单独初始化接口不会无条件递归初始化全部父接口。精确范围见 [JLS 12.4](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html#jls-12.4)。

**发布事故练习。** 把限价 8 改为 10，线上只有一部分调用者看到新值。若只替换提供常量的 jar，旧客户端自己的字节码里可能仍是 `bipush 8`。反汇编客户端，检查是否还有 `getstatic`，重新编译依赖方验证。频繁变化的业务配置应有显式读取和刷新协议，别依赖重新加载一个常量类。

<!--lab:vm-init-->

#### 真正做一次只换提供方的发布

用两个文件把客户端和提供方的编译时间隔开。第一次不要给调用者留下能自动重新找到源代码的机会。下列实验用单独的空目录，先存 Limit.java 和 Client.java。

```java
public class Limit {
    public static final int FIXED = 8;
    public static final int READ = read();
    static int read() {
        System.out.println("init");
        return 8;
    }
}
```

```java
public class Client {
    public static void main(String[] args) {
        System.out.println(Limit.FIXED);
        System.out.println(Limit.READ);
    }
}
```

```powershell
javac --release 17 -d lib1 Limit.java
javac --release 17 -cp lib1 -d app1 Client.java
java -cp "app1;lib1" Client
javap -cp app1 -c Client
javap -cp lib1 -p -v Limit
```

输出 8、init、8。先别改客户端。在 Limit.java 中把两个 8 都改成 10，执行下面的命令。这里分号分隔类路径，Unix 环境用冒号。

```powershell
javac --release 17 -d lib2 Limit.java
java -cp "app1;lib2" Client
javac --release 17 -cp lib2 -d app2 Client.java
java -cp "app2;lib2" Client
```

第一次是 8、init、10，第二次才是 10、init、10。两个字段都是 public static final int，差别在于右侧是否为常量表达式。第一版 Client 的第一处参数已是 `bipush 8`，即使 lib2 完整加载也没有机会参与这条指令。第二处仍是 `getstatic Limit.READ:I`。打开 Limit 的 verbose 输出，比较 FIXED 的 ConstantValue、READ 缺少该属性，以及 `static {};` 内实际执行的 `invokestatic read` 和 `putstatic READ`。三个位置须能相互印证。可查 [JLS 13.1 二进制形式](https://docs.oracle.com/javase/specs/jls/se17/html/jls-13.html#jls-13.1) 和 [13.4.9 常量演进](https://docs.oracle.com/javase/specs/jls/se17/html/jls-13.html#jls-13.4.9)。

现在做第三个版本，只把 READ 的声明类型改为 long，保留 read 方法返回 int，编译到 lib3。旧版 Client 在常见 HotSpot 上会先打印 8，随后报 `NoSuchFieldError`。它要求的名字和描述符组合是 READ 与 I，新库只提供 READ 与 J。解析失败在实际读值之前，不能指望先执行新库的初始化来修复链接。用 `javap -s -cp lib3 Limit` 找到 J，就能解释“字段明明还在”的报错。此时重新编译 Client 则会选择 println 的 long 重载。这个实验分别制造了静默旧值和显式链接失败，二者的排查动作并不相同。

#### 父接口的静态字段何时跟着执行

把接口树画成 Root 上有一个默认方法，Leaf 只继承它，Plain 完全无关。实现类同时实现 Leaf 和 Plain。先读程序，试着预测每次 initialize 的调用到底会触发哪些打印。

```java
public class Interfaces {
    static int mark(String s) {
        System.out.println(s);
        return 1;
    }
    interface Root {
        int R = mark("root");
        default int fee() { return R; }
    }
    interface Leaf extends Root {
        int L = mark("leaf");
    }
    interface Plain {
        int P = mark("plain");
    }
    static class Impl implements Leaf, Plain {
        static int value = mark("impl");
    }
    public static void main(String[] args) {
        if (args.length > 0) System.out.println(Leaf.L);
        new Impl();
        System.out.println("after");
        System.out.println(Leaf.L + Plain.P);
    }
}
```

执行 `java Interfaces`，顺序为 root、impl、after、leaf、plain、2。实现类初始化要求处理相关的声明默认方法的祖先接口。搜索会经过 Leaf，但 Leaf 自己没有声明默认方法，Root 有。执行 `java Interfaces first`，先出现 leaf、1，然后才是 root、impl、after、plain、2。单独初始化 Leaf 没有顺带执行 Root。最后一次加法从左向右求值，已完成的 Leaf 不再执行第二次。把 Root 的 default 方法删除，再跑无参数版本，root 甚至可以从输出中完全消失。

注意口头规则中的“声明”二字。只继承方法与自己给出 default 方法体不同。编译器还可能生成源码中看不见的合成默认方法，因此面对泛型接口层次先用第 3 章的方法检查 class，再根据 [JLS 12.4.1](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html#jls-12.4.1) 预测顺序。不能从源码里数 default 关键字就断定初始化次数。

### 9.3 初始化的锁、递归和失败

两个线程同时第一次调用规则引擎。规范为每个类或接口规定初始化锁及状态。一个线程获得初始化资格，设置正在初始化的线程后释放该锁，进行所需初始化；另一个线程发现不同线程正在初始化，则等待完成并重新检查。成功后发布初始化完成状态并通知等待者。实现可以优化锁路径，但必须保留相应的 happens-before 效果。不能把这个过程理解成用户静态块始终持有 `synchronized(Rules.class)`。

```mermaid
sequenceDiagram
    participant A as 请求甲
    participant K as 类状态
    participant B as 请求乙
    A->>K: 登记由甲初始化
    B->>K: 发现甲正在执行
    K-->>B: 等待完成
    A->>A: 读取规则
    A->>K: 成功或错误
    K-->>B: 唤醒并复查
```

同一个线程递归触发正在初始化的类时，不能等自己。试运行下面的程序，观察默认值如何穿过方法调用，以及第一次异常和第二次的区别。

```java
public class BrokenRules {
    static class Order {
        static int first = peek();
        static int second = 7;
        static int peek() { return second; }
    }
    static class Bad {
        static int fee = Integer.parseInt("three");
    }
    public static void main(String[] args) {
        System.out.println(Order.first + "/" + Order.second);
        for (int i = 0; i < 2; i++) {
            try { System.out.println(Bad.fee); }
            catch (LinkageError e) {
                System.out.println(e.getClass().getSimpleName());
            }
        }
    }
}
```

`first` 初始化时通过方法读到 second 的默认 0，接着 second 才变成 7。第一行是 `0/7`。第一次读取 Bad.fee 抛出的 NumberFormatException 不属于 Error，通常包装为 `ExceptionInInitializerError`。该类进入错误状态，第二次主动使用得到 `NoClassDefFoundError`。若原本抛的就是 Error，包装规则不同。排障必须找**最早**的异常和 cause，第二次的消息不能证明磁盘缺少 Bad.class。同一个已失败的类不会因为配置文件后来修好而自动再初始化。

如果甲初始化 A 要用 B，乙初始化 B 又要用 A，就可能互等。更隐蔽的版本是在静态块里启动异步任务并等待，任务反过来调用这个类的静态方法。线程转储要查类初始化等待和任务依赖，即使普通 monitor 死锁检查没有报告环。把远程 I/O、线程等待和需要重试的加载过程移到可观测的启动阶段，定义超时、失败策略和就绪条件。类初始化适合一次性构造简单、确定的状态。

<!--lab:vm-early-->

#### 两个请求同时遇到坏配置，谁拿到原始原因

BrokenRules 只有一个调用者。线上第一条告警却常常是另一个请求收到的 NoClassDefFoundError。构造一个确定由甲进入初始化的现场。门闩属于已经在执行 main 的外部类，不能放进 Bad 再通过 Bad 去取，否则控制实验的线程本身也要等待初始化。

```java
import java.util.concurrent.*;

public class InitRace {
    static final CountDownLatch inside = new CountDownLatch(1);
    static final CountDownLatch about = new CountDownLatch(1);
    static final CountDownLatch go = new CountDownLatch(1);
    static int read() {
        inside.countDown();
        try {
            if (!go.await(10, TimeUnit.SECONDS)) throw new AssertionError("timeout");
        } catch (InterruptedException e) {
            throw new AssertionError(e);
        }
        return Integer.parseInt("bad");
    }
    static class Bad { static int value = read(); }
    static String attempt() {
        try { return "value=" + Bad.value; }
        catch (LinkageError e) {
            if (e instanceof ExceptionInInitializerError)
                return e.getClass().getSimpleName() + "/" +
                        e.getCause().getClass().getSimpleName();
            return e.getClass().getSimpleName();
        }
    }
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<String> a = pool.submit(InitRace::attempt);
            if (!inside.await(5, TimeUnit.SECONDS)) throw new TimeoutException();
            Future<String> b = pool.submit(() -> {
                about.countDown();
                return attempt();
            });
            if (!about.await(5, TimeUnit.SECONDS)) throw new TimeoutException();
            go.countDown();
            System.out.println(a.get(5, TimeUnit.SECONDS));
            System.out.println(b.get(5, TimeUnit.SECONDS));
            System.out.println(attempt());
        } finally {
            go.countDown();
            pool.shutdownNow();
        }
    }
}
```

正常调度且未超时时，第一行 `ExceptionInInitializerError/NumberFormatException`，第二、三行均为 `NoClassDefFoundError`。inside 保证甲已在执行静态字段初始化，about 只保证乙已走到调用前。主线程放行时，乙可能已经阻塞，也可能还没执行到 getstatic。两种排程都得第二行。若要证明真实等待时间，需要另看线程状态和时间记录，不能把门闩打开到打印之间的差值都说成初始化锁耗时。

按 [JLS 12.4.2](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html#jls-12.4.2) 把状态转移写成一张表。第二次执行失败的类操作时，不是再次调用 read 然后把错误改个名字。

| 当前状态 | 来者 | 后续动作 |
|---|---|---|
| 已准备、未开始 | 甲 | 登记甲，进入所需父类型和本类的初始化 |
| 正由甲初始化 | 甲自己递归 | 本次初始化请求正常返回，字段可能尚未赋值 |
| 正由甲初始化 | 乙 | 等待后重新检查 |
| 已完成 | 任意 | 使用完成状态 |
| 错误 | 任意后续主动使用者 | 抛出 NoClassDefFoundError |

把 read 最后一行改成 `return 3;`，三行都成 value=3。再改成 `throw new AssertionError("bad");`，甲不再经过 LinkageError 捕获，`a.get` 会抛出以 AssertionError 为原因的 ExecutionException，main 不会照常打印后两行。若想同时观察乙，把 attempt 的捕获在本地试验中临时改为 `catch (Error e)`，甲打印 AssertionError，乙仍看到错误状态。这里局部捕获只为显示实验结果，不能据此让业务吞掉全部 Error。还可把失败移到父类，子类第一次初始化在父类失败处中止，即便子类静态块一行也没执行，它也可能已经被标记错误。先找最早发生的失败，比逐个检查随后点名的类更有效。

### 9.4 父加载器究竟帮了什么忙

JDK 8 常见启动、扩展、应用三层称呼。JDK 9 模块化后使用平台加载器替代扩展加载器的位置，运行时镜像、模块可读性与导出规则也发生变化，见 [JEP 261](https://openjdk.org/jeps/261)。`String.class.getClassLoader()` 返回 null 通常表示由启动加载器定义。应用加载器不保证是 URLClassLoader，旧插件系统强转可能直接失败。

读 [ClassLoader.java](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/java.base/share/classes/java/lang/ClassLoader.java) 的两参数 `loadClass`。默认算法在相应类加载锁内先 `findLoadedClass`，再尝试父加载器或启动加载器，父方找不到才调用本加载器的 `findClass`，按 resolve 参数决定是否链接。父关系是一条委派路径，同一个加载器没有两个父亲。模块化内建加载器还有按模块定位等逻辑，默认实现不等于所有加载器必须采取的唯一路线。

```mermaid
flowchart TD
    A["请求类型名"] --> B{"已加载"}
    B -->|是| R["返回 Class"]
    B -->|否| C["请父方加载"]
    C -->|成功| R
    C -->|找不到| D["本地 findClass"]
    D -->|找到字节| E["defineClass"]
    E --> R
    D -->|缺失| F["ClassNotFoundException"]
```

请求加载的可能只是发起加载器，真正调用定义逻辑的才是定义加载器。普通具名类的运行时身份由二进制名称与定义加载器共同决定。两个子加载器都问父方并拿到同一个接口，可以交换实现。若各自定义了接口副本，接口的全限定名完全一样也无法互换。包访问还涉及运行时包身份和模块访问限制。

<!--lab:vm-delegate-->

### 9.5 亲手造出一个 Ticket 不能转成 Ticket 的现场

单独使用一个无依赖的公开类型，避开嵌套类的宿主关系，文件名 `LoaderProbe.java`。只对这一个名字绕过父优先，其他类仍交给父方。正常扩展优先考虑只实现 `findClass`；这里专为演示局部子优先才重写 `loadClass`。

```java
import java.nio.file.Files;
import java.nio.file.Path;

public class LoaderProbe {
    static final class One extends ClassLoader {
        final byte[] bytes;
        One(byte[] bytes) { this.bytes = bytes; }
        @Override protected Class<?> loadClass(String name, boolean resolve)
                throws ClassNotFoundException {
            if (!name.equals("LoaderProbe")) return super.loadClass(name, resolve);
            synchronized (getClassLoadingLock(name)) {
                Class<?> c = findLoadedClass(name);
                if (c == null) c = defineClass(name, bytes, 0, bytes.length);
                if (resolve) resolveClass(c);
                return c;
            }
        }
    }
    public static void main(String[] args) throws Exception {
        byte[] b = Files.readAllBytes(Path.of("LoaderProbe.class"));
        One left = new One(b);
        Class<?> x = left.loadClass("LoaderProbe");
        Class<?> y = new One(b).loadClass("LoaderProbe");
        Object value = x.getConstructor().newInstance();
        System.out.println(x == left.loadClass("LoaderProbe"));
        System.out.println(x.getName().equals(y.getName()));
        System.out.println(x == y);
        System.out.println(y.isInstance(value));
        try { y.cast(value); }
        catch (ClassCastException e) { System.out.println("different loaders"); }
    }
}
```

两个 true，随后两个 false，最后是 different loaders。左右使用的是同一份字节。把两处特殊加载都改为 `super.loadClass` 让父方找到应用目录的类型，再预测结果。此时 x、y 都来自应用加载器，后两个判断也为 true，转换不再报错。若去掉 `findLoadedClass` 并尝试在同一加载器重复定义同名类，反而会遇到 LinkageError。

<!--lab:vm-identity-->

### 9.6 从 JDBC 驱动到热部署

共享框架的代码要发现部署在应用里的数据库驱动。按框架自身的定义加载器向上找，通常看不到应用提供者。`ServiceLoader.load(Service.class)` 这个常用重载使用当前线程上下文类加载器（TCCL）寻找提供者。传统类路径提供者可以在 `META-INF/services/接口全名` 列出实现，命名模块还涉及 uses/provides。JDBC 的自动驱动发现可以借这套 SPI 机制，最后还要考虑驱动可见性、注册状态和 URL 匹配。出现 `No suitable driver` 不能只判为类路径漏包。见 [ServiceLoader API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html)。

TCCL 改变了查找起点，选中的加载器本身仍可父优先。容器为不同应用隔离依赖时，则可能对部分实现类优先本地查找，给平台类和共享契约保留父优先。OSGi 等系统还可能按包的导入导出关系选择来源。遇到版本冲突，应打印接口、实现、调用方各自的 `getClassLoader()`、`getModule()` 和代码来源，而不只比对 jar 名。

```java
Thread worker = Thread.currentThread();
ClassLoader old = worker.getContextClassLoader();
try {
    worker.setContextClassLoader(pluginLoader);
    // 在这里执行需要该查找上下文的同步发现逻辑
} finally {
    worker.setContextClassLoader(old);
}
```

片段中的 pluginLoader 由容器提供。若在此期间创建了继承上下文的新线程，单纯恢复当前线程仍可能留下一条指向旧插件的路径。重部署要停止旧任务、释放注册、清线程上下文和宿主缓存。关闭 URLClassLoader 主要释放其打开的资源，不能强制类马上卸载。

**验收题。** 同一个插件部署十次，类名不变，Metaspace 逐次上升。是否一定是每次生成了不同字节码？

**解答。** 上面的实验已经证明相同字节也能定义不同类型。按加载器实例分组查看重复类，找旧加载器到宿主线程、静态注册表的强路径。若十轮只剩当前一组但总类数仍涨，再查当前加载器是否持续生成新代理。卸载需要加载器能够被回收，还要等支持类卸载的收集时机。第 11 章会用同一个 One 观察这两本内存账。

#### 从失败的类型转换到能替换的插件

LoaderProbe 有意让两边什么都不共享。真实报价引擎希望正好相反，宿主能对两代实现调用同一入口，而实现的静态状态互不污染。把契约、实现、宿主分别存成 Tariff.java、Regional.java、Host.java。使用全新的实验目录，运行时故意不把插件目录加到应用类路径。

```java
public interface Tariff {
    int next();
}
```

```java
public class Regional implements Tariff {
    private static int issued;
    public int next() { return ++issued; }
}
```

```java
import java.net.*;
import java.nio.file.Path;

public class Host {
    static Tariff create(ClassLoader loader) throws Exception {
        Class<?> type = Class.forName("Regional", true, loader);
        System.out.println(type.getClassLoader() == loader);
        System.out.println(type.getInterfaces()[0] == Tariff.class);
        return Tariff.class.cast(type.getConstructor().newInstance());
    }
    public static void main(String[] args) throws Exception {
        URL[] urls = {Path.of("plugin").toUri().toURL()};
        ClassLoader parent = Tariff.class.getClassLoader();
        try (var left = new URLClassLoader(urls, parent);
             var right = new URLClassLoader(urls, parent)) {
            Tariff a = create(left), b = create(right);
            System.out.println(a.getClass() == b.getClass());
            System.out.println(a.next() + "/" + b.next() + "/" + a.next());
        }
    }
}
```

```powershell
javac --release 17 -d hostbin Tariff.java Host.java
javac --release 17 -cp hostbin -d plugin Regional.java
java -cp hostbin Host
java -cp "hostbin;plugin" Host
```

第一次应有四个 true，随后 false 和 1/1/2。两次 Class.forName 指定的加载器分别定义了 Regional，在链接它的接口时却都从 parent 获得同一个 Tariff。各自的 issued 从零开始。第二次的两对判断都是 false、true，最后出现 true 和 1/2/3。父加载器已有能力找到实现，两个子加载器都把相同的类型带了回来。接口调用仍全部成功，隔离却已经丢失。只写“能不能 cast”的验收会漏掉这个问题。

```text
应用加载器       Tariff 和 Host
                 ↑           ↑
插件加载器甲    Regional甲    |
插件加载器乙                Regional乙
```

再做一次相反方向的破坏。把 Tariff.class 也复制进 plugin，让两个 URLClassLoader 的 parent 改为 `ClassLoader.getPlatformClassLoader()`，仍用 `java -cp hostbin Host`。第一对判断变为 true、false，接着在宿主 cast 处失败。只复制接口却不改变父关系时，默认父优先仍可能复用宿主接口。只改父关系却漏放接口时，则可能在定义实现所需的接口解析阶段就失败，根本走不到 cast。两次破坏的失败点分别对应“看不见契约”和“看见了另一份契约”。

把插件边界扩大到描述符就能发现另一个隐患。若把 `int next()` 改成 `Ticket next()`，Ticket 也参与边界。哪怕 Tariff 共享了，两侧对方法描述符内 Ticket 的解释也必须满足虚拟机的加载约束，否则可能在链接阶段触发 LinkageError。可核对 [JVMS 5.3.4 加载约束](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html#jvms-5.3.4)。若换成 `List<Ticket>`，描述符只见 List，错误也可能推迟到宿主取出元素时由 checkcast 暴露。契约设计既要检查擦除后的签名，也要检查实际传给宿主的对象图。

最后把故障方向倒过来。即便静态计数已经隔离，宿主若缓存 `a.getClass().getMethod("next")`，关闭加载器也没有删除这条缓存。插件旧版本从业务路由表消失，不等于从宿主对象图消失。[URLClassLoader.close](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLClassLoader.html#close()) 管理加载资源，[JLS 12.7](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html#jls-12.7) 则约束何时允许卸载。第 11 章将用一个比完整插件更小的加载器测试“只保留一个方法会怎样”。

## 10. JVM 工具与常用参数

### 10.1 给报价程序装一个可重复的负载

单次 `Quote` 结束太快。下面让固定数量的槽代表正在等待审计确认的票，每次覆盖最老的一张。它只模拟有界在途数据，真实的审计不能未经确认就覆盖。每 16384 次请求可休眠一小段时间，给另一终端留出观察机会。参数依次为槽数、总请求数、每批休眠毫秒数，使用正槽数和非负休眠值。

```java
public class Traffic {
    static volatile Quote.Ticket[] pending;
    public static void main(String[] args) throws Exception {
        int slots = Integer.parseInt(args[0]);
        int count = Integer.parseInt(args[1]);
        int wait = Integer.parseInt(args[2]);
        pending = new Quote.Ticket[slots];
        long sum = 0;
        System.out.println("pid=" + ProcessHandle.current().pid());
        for (int i = 0; i < count; i++) {
            int cents = Quote.price(120, 2);
            Quote.Ticket t = new Quote.Ticket(cents, 4096);
            t.detail[0] = (byte)i;
            pending[i % slots] = t;
            sum += cents;
            if ((i & 16383) == 16383 && wait > 0) Thread.sleep(wait);
        }
        System.out.println("sum=" + sum);
    }
}
```

```bash
javac --release 17 -g Quote.java Traffic.java
java -Xms128m -Xmx128m -XX:+UseG1GC "-Xlog:gc*,safepoint,gc+age=trace,gc+phases=debug:file=g1.log:uptime,level,tags" Traffic 1024 200000 0
java -Xms128m -Xmx128m -XX:+UseZGC "-Xlog:gc*,safepoint:file=z.log:uptime,level,tags" Traffic 1024 200000 0
```

两次都应看到 `sum=48600000`，明细的逻辑分配负载合计 781.25 MiB，最后由环持有的明细负载仅 4 MiB。进程能用 128 MiB 堆完成这批工作的关键是重复利用空间。短程序在任何机器上的回收次数、速率、暂停上界都不作保证，使用支持相应收集器的发行版。尤其在 JDK 17 与 25，ZGC 模式不同，第 7 章给出了版本表。

### 10.2 按事件归组读日志

先用 PowerShell 缩短阅读范围。`GC(0)` 是本次进程内的事件编号，换进程后不能当全局主键；并发周期中可以夹着别的编号。若首个事件不含所需阶段，换一个完整编号。

```powershell
Select-String -Path g1.log -Pattern 'Using G1|Heap Region Size|Pause Young|Pause Full'
Select-String -Path g1.log -SimpleMatch 'GC(0)'
Select-String -Path z.log -Pattern 'Pause |Allocation Stall|Garbage Collection'
```

以下取自这两条命令在 Windows、64 位 HotSpot 25+37 上的一次运行。为便于阅读，省去部分标签、空格和无关行。它们是读数练习，不能跨机器比较性能。

```text
Heap Region Size: 1M
[0.123s] GC(0) Pause Young (Normal) (G1 Evacuation Pause)
[0.124s] GC(0) Desired survivor size 3145728 bytes, new threshold 15 (max threshold 15)
[0.128s] GC(0) Evacuate Collection Set: 2.51ms
[0.128s] GC(0) Object Copy (ms): Min: 2.24, Avg: 2.25, Max: 2.27, Diff: 0.03, Sum: 6.75, Workers: 3
[0.129s] GC(0) - age 1: 4593128 bytes, 4593128 total
[0.130s] GC(0) Eden regions: 47->0(54)
[0.130s] GC(0) Survivor regions: 0->5(6)
[0.130s] GC(0) Old regions: 2->2
[0.130s] GC(0) Humongous regions: 0->0
[0.130s] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 48M->5M(128M) 6.331ms
[0.145s] GC(1) Desired survivor size 4194304 bytes, new threshold 1 (max threshold 15)
[0.147s] GC(1) Pause Young (Normal) (G1 Evacuation Pause) 59M->6M(128M) 3.057ms
```

第一遍只读最后有容量和时长的行。同一个 GC(0) 的开始和结束算一次，回收前后堆占用显示为 48M 和 5M，当前堆容量 128M，差值约 43 MiB。括号里的数在这个固定堆实验中恰好等于 Xmx。该差值是堆占用的净变化，不是归还操作系统的物理内存，也不表示复制了 43 MiB。

第二遍按区域拆。Eden 清空，Survivor 用了五个区，老区数没变。一个区没装满也占一个区，不能把五个区加上两个老区硬推成 7 MiB 活字节。老区数量不变也不等于老区内部占用逐字节不变。比较年龄表，首轮 age 1 的 4593128 字节超过下一条给出的 4194304 字节目标，下一轮阈值降到 1。这里只保留 1024 张最近的票，下一轮很可能已经全部换过；阈值低不等于首轮这些票全部晋升。

第三遍量时间。三名工作线程 Object Copy 合计 6.75 ms，最大 2.27 ms，所属疏散阶段墙钟 2.51 ms。整次暂停 6.331 ms，不能把整段都归因于复制。相邻安全点事件的 Reaching、At、Leaving 分别是 12000、6402500、8600 ns，合计 6423100 ns，即 6.4231 ms。它覆盖的窗口比 GC 内部计时更宽，二者重叠，不能相加。有些版本日志另列 Cleanup 等字段，应按该版本提供的 Total 核对。

接着换一本日志，注意分代 ZGC 的 Y 与 O。

```text
[0.103s] GC(0) Major Collection (Warmup)
[0.104s] GC(0) Y: Pause Mark Start (Major) 0.180ms
[0.108s] GC(0) Y: Pause Mark End 0.020ms
[0.108s] GC(0) Y: Pause Relocate Start 0.009ms
[0.112s] GC(0) O: Pause Mark End 0.010ms
[0.113s] GC(0) O: Pause Relocate Start 0.007ms
[0.114s] GC(0) Major Collection (Warmup) 14M(11%)->28M(22%) 0.010s
```

这次 Major 周期约 10 ms，列出的暂停合计 0.226 ms。周期结束占用反而比开始多 14M，应用在并发区间仍在分配。单凭这个正增量没法断言本轮完全没回收。日志出现 `Allocation Stalls: 0 ...` 也会命中搜索表达式，要检查实际数值。只搜到单词就发告警会制造假阳性。

<!--lab:vm-log-->

### 10.3 进程还活着，先回答三个小问题

让程序多活一会儿。下面把分批等待加入负载，目的是学习采样命令，不用这次数据推断极限吞吐。第一终端运行，正常情况下约一分钟后自然结束。

```bash
java -Xmx128m -XX:+UseG1GC -XX:NativeMemoryTracking=summary Traffic 1024 1048576 1000
```

第二个终端使用同一用户与匹配版本的 JDK，示例中的 12345 换成第一终端输出的 pid。容器内外的 PID 命名空间可能不同，进程重启后先重新核对。PowerShell 的 `$PID` 是终端自身进程号，不要拿来代替目标。

```powershell
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jstat -gcutil 12345 1000 5
jcmd 12345 Thread.print -l
```

**我连的是谁？** `jcmd -l` 或 `jps -lv` 辅助确认入口。区分启动时输入的选项和 VM 最终采用的选项，必要时 `VM.flags -all`。命令行可能包含凭据，分享前脱敏。Attach 被禁用、用户不一致或命名空间隔离时，先查运行环境已有的监控、日志和导出记录。

**哪一类占用在变化？** `jstat -gcutil` 是间隔采样。常见列 E、O、M 为相应空间利用率，YGC、FGC 为累计次数，YGCT、FGCT 常以秒计。两次间隔 5 秒，YGC 从 10 到 14、YGCT 从 0.08 到 0.12，平均每次约 10 ms；无法由此知道最大一次多长。百分比的分母可能变化，用 `jstat -gc` 看容量和已用字节对应列，注意表头单位。不同收集器可出现缺失列、并发列或不同含义，脚本别按固定位置永久解析。老区涨幅还可能来自大对象，不直接等于晋升量。

**线程在干什么？** 分时保留若干份 `Thread.print -l` 或 `jstack -l`。同一批线程始终停在同一个 monitor 入口，沿锁拥有者查；大量线程等在队列 take 可能只是空闲。RUNNABLE 也可能在本地 I/O，结合 OS 线程 CPU 和栈才能区分。活跃线程在 `Traffic.main` 的 sleep 是这个实验自己安排的。JDK 21 大量虚拟线程场景还应查看 `jcmd 12345 help Thread.dump_to_file`，传统平台线程转储不能完整代表所有虚拟线程。

<!--lab:vm-sample-->

#### 给线程转储找一份可以核对的业务记录

大量线程在等待，既可能是服务没有工作，也可能是服务已经完全接不进来新任务。要把两者分开，需要在转储之外同时知道还有多少任务没开始、工作线程等在队列的哪一端。下面给报价服务加一个容量很小的执行器。它不创建无限线程，也不依赖真实下游。用一个门闩代替尚未到达的审计确认。

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.*;

public class Saturation {
    public static void main(String[] args) throws Exception {
        CountDownLatch entered = new CountDownLatch(4);
        CountDownLatch receipt = new CountDownLatch(1);
        AtomicInteger ids = new AtomicInteger();
        ThreadPoolExecutor p = new ThreadPoolExecutor(2, 4, 30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(3),
                r -> new Thread(r, "audit-" + ids.incrementAndGet()),
                new ThreadPoolExecutor.AbortPolicy());
        List<Future<Integer>> accepted = new ArrayList<>();
        System.out.println("pid=" + ProcessHandle.current().pid());
        try {
            for (int i = 1; i <= 8; i++) {
                int id = i;
                try {
                    accepted.add(p.submit(() -> {
                        entered.countDown();
                        if (!receipt.await(60, TimeUnit.SECONDS))
                            throw new TimeoutException("receipt");
                        return id;
                    }));
                } catch (RejectedExecutionException e) {
                    System.out.println("reject=" + id);
                }
            }
            if (!entered.await(5, TimeUnit.SECONDS)) throw new TimeoutException();
            System.out.println("pool=" + p.getPoolSize() + " queued=" + p.getQueue().size());
            Thread.sleep(args.length == 0 ? 0 : 20000);
            receipt.countDown();
            int sum = 0;
            for (Future<Integer> f : accepted) sum += f.get(5, TimeUnit.SECONDS);
            System.out.println("count=" + accepted.size() + " sum=" + sum);
            Thread.sleep(args.length == 0 ? 0 : 20000);
        } finally {
            receipt.countDown();
            p.shutdownNow();
        }
    }
}
```

先跑 `java Saturation`，在正常调度下会看到 reject=8、pool=4 queued=3、count=7 sum=28。把 1 到 8 写成纸条。按 [ThreadPoolExecutor 的排队规则](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) 走一遍。

| 到达 | 当时的决定 | 创建线程数累计 | 等待任务 |
|---|---|---:|---|
| 1、2 | 尚未达到核心数，创建线程接活 | 2 | 空 |
| 3、4、5 | 达到核心数，尝试入队成功 | 2 | 3、4、5 |
| 6、7 | 队列已满，仍可扩到最大线程数 | 4 | 3、4、5 |
| 8 | 入队失败，扩线程也失败，执行拒绝策略 | 4 | 3、4、5 |

注意 6、7 可以在 3 之前开始。队列自身按先进先出取任务，并不保证所有提交都严格按到达顺序执行。前四个已开始的任务一律要等 receipt，释放前不会有人从队列拿走 3。若把队列换成无界 LinkedBlockingQueue，通常第三个以后就都能入队，根本不会自然扩到四个线程。此时 entered 还在等四人，程序会按设计超时。要试这个变体，先把 entered 改成 2，预期 2 个线程、6 个排队、没有拒绝、最终总和 36。直接改一个参数却不修正观测条件，会把实验装置造成的超时诊断成业务故障。

再执行 `java -XX:NativeMemoryTracking=summary Saturation hold`。第一次看到 pool 行后在另一终端采第一份，看到 count 行后采第二份。两个观察窗口各约 20 秒，错过就重跑，替换样例 pid。

```powershell
jcmd 12345 Thread.print -l > busy.txt
jcmd 12345 VM.native_memory baseline
jcmd 12345 Thread.print -l > idle.txt
jcmd 12345 VM.native_memory summary.diff scale=KB
Select-String -Path busy.txt,idle.txt -Pattern '"audit-' -Context 0,16
```

第一份从 audit 线程往下读。顶部可能是 park，下面应能找到 CountDownLatch.await 和 Saturation 的任务体。用的是带超时的等待，通常显示 TIMED_WAITING。第二份在任务结束之后，线程还没全退出，寻找 ThreadPoolExecutor.getTask 与队列的 take 或 poll。部分线程仍可能是 TIMED_WAITING。两份都看到四个线程且 CPU 很低，第一份却已开始拒绝，第二份可以立刻接活。把两次的线程名、等待对象和第一处业务栈帧并排写，就能说清差异。若第二次只剩两个，先对照非核心线程的空闲回收时间以及自己取样是否晚了。

**怎样把它用在线上。** 先按相同业务栈分组，不能把睡眠中的调度线程与下游等待者混在一起。若三次各有 40 个工作者阻塞在同一调用位置，可能是同一批请求卡住，也可能是大量短等待轮换。核对完成计数差分。十秒内完成数从 12000 涨到 16000 表示仍以每秒 400 个推进，完全不变才支持没有进展，还要排除统计延迟。再把提交数、拒绝数和在途变化接回去。窗口内提交 4500，拒绝 100，完成 4000，若无取消或其他出口，系统中执行加等待应净增 400。若队列只增 360，剩余 40 要么进入运行集合，要么计数口径还缺事件。线程转储能定位等待处，计数差分才能回答吞吐是否跟得上。

若关心本地资源，第二份 NMT 差量也可能几乎为零。基线建立时四个线程已经存在，任务完成不等于立刻销毁线程。要量创建成本，必须把基线移到创建前，并另取线程退出后的样本。不要从“清空任务后 Thread 分类没降”直接断言线程泄漏。

在 Windows HotSpot 25+37 上用这组命令实测，两个窗口都找到了四个 audit 线程。第一份中四个栈含 `CountDownLatch.await`，没有一个含 `ThreadPoolExecutor.getTask`。第二份正好相反。NMT 的 Thread 行显示 `reserved=23621KB, committed=1209KB +4KB`，其中 stack 行为 `reserved=23552KB, committed=1140KB +4KB`。两个 +4KB 有包含关系，不能加成 8KB。差量方向甚至略向上，而七个任务已经全部确认。进程内其他线程也在这份统计中，无法把 4KB 精确分给某个 audit 线程。用这组数核对，最有解释力的变化发生在栈帧和业务完成数上。

### 10.4 把分配现场与保留现场拼起来

JFR 记录一段时间内的事件，可以把分配热点、GC、线程等待和 CPU 样本放在一条轴上。先在上述进程刚启动时执行，等待录制完成后再读文件。

```bash
jcmd 12345 JFR.start name=quote settings=profile duration=15s filename=quote.jfr
jfr summary quote.jfr
jfr print --events jdk.GarbageCollection,jdk.ObjectAllocationSample quote.jfr
```

`profile` 适合有控制的短时诊断，长时运行需评估开销、大小和留存窗口。用 JDK Mission Control 查看分配栈，尝试定位 `Quote$Ticket.<init>` 下的 byte 数组；采样事件的权重和条数不能直接当成逐对象精确计数。若没有采到事件，先看录制配置、事件支持和样本窗口。分配最忙的调用点可能只制造短命对象，保留原因还要继续追引用。

| 取证动作 | 最适合回答 | 风险与限制 |
|---|---|---|
| `jcmd 12345 VM.classloader_stats` | 哪些加载器持有较多类 | 同名加载器需要进一步区分实例 |
| `jcmd 12345 GC.class_histogram` | 哪类实例合计浅大小高 | 可能触发昂贵遍历和回收，无法给出根路径 |
| `jcmd 12345 GC.heap_dump snapshot.hprof` | 谁保住了对象图 | 可能先请求 Full GC，有停顿、磁盘和隐私成本 |
| `jmap -histo:live 12345`、`jmap -dump:live,format=b,file=live.hprof 12345` | 旧环境的存活统计和快照 | live 可能主动改变现场，优先看同版本诊断命令 |
| JMC、VisualVM、Arthas | 录制分析、交互监测或线上定位 | 确认安装和接入权限，动态增强要限制范围与时长 |

先运行 `jcmd 12345 help GC.heap_dump` 看本机选项。包含不可达对象的快照和主动回收后的快照不能直接比较。生产采集前确认副本可摘流、磁盘余量、访问控制、加密与清理计划，避免把含用户内容的堆快照发到公共平台。`GC.run` 和 `System.gc()` 都可能改变现场或被配置影响，常规采样无需主动要求 GC。[JDK 17 jcmd 手册](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html)标有命令影响级别。

若附加受限，也可以在能控制启动参数的本地实验中从启动开始录制。这个办法包含初始化噪声，正好可以练习筛掉录制器自身和类加载产生的分配。

```bash
java -Xmx128m -XX:StartFlightRecording=filename=short.jfr,settings=profile,dumponexit=true Traffic 1024 200000 0
jfr print --events jdk.ObjectAllocationSample short.jfr
```

在这次本机短录制里，先出现了 JFR 内部字符串池使用 ConcurrentHashMap 的分配样本，后面才是大量从 Traffic.main 进入 Quote$Ticket 构造器的栈。若只截第一条就推断业务缓存需要优化，连分配者都认错了。反过来，只录制稳态又可能错过规则引擎冷启动。窗口本身就是诊断条件。

### 10.5 每个选项都对应一个观察问题

| 配置 | 用来控制 | 不能保证 |
|---|---|---|
| `-Xms`、`-Xmx` | 初始与最大 Java 堆 | 不限制总 RSS，扩缩堆也不总要 Full GC |
| `-Xss` | 平台线程栈大小 | 不解决递归环，过小会提前溢出 |
| `-XX:MetaspaceSize` | 初始元数据 GC 高水位相关参数 | 不等于预分配大小，也不是上限 |
| `-XX:MaxMetaspaceSize` | 类元数据空间上限 | 不能修复加载器泄漏 |
| `-XX:MaxDirectMemorySize` | JDK NIO 直接缓冲容量额度 | 不涵盖全部 JNI、映射和本地分配 |
| `-Xmn`、`NewRatio`、`SurvivorRatio` | 某些分代方案的大小与比例 | G1 通常需要保留年轻代自适应空间 |
| `-XX:+HeapDumpOnOutOfMemoryError` | 在支持的 VM OOM 路径自动转储 | 不保证 Java 库抛错或进程被杀时有文件 |

JDK 9 以后用统一日志。需要轮转时可给 `java` 加下列一个完整参数，先创建可写目录，生产应配合实例标识和磁盘配额。JDK 8 的旧组合常见 `-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log`，不要跨版本照搬。可查 [java 启动器选项](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)。

```text
-Xlog:gc*,safepoint:file=gc-%p.log:time,uptime,level,tags:filecount=5,filesize=20M
```

**练习。** 一分钟内 GC 暂停合计 600 ms，业务 P99 为 180 ms。能不能说把 GC 完全消掉，P99 会下降 1%？

**解答。** 600/60000 得到暂停占墙钟时间的 1%，要求区间内暂停不重复计入。慢请求可能集中在某次大暂停之后，也可能全部在等数据库。把每个请求的到达、排队、开始执行、完成时间投到暂停区间上，并检查暂停之后的队列消散。百分位数没有按总时间比例相减的性质。

<!--lab:vm-budget-->

## 11. OOM 排查实战

### 11.1 先判断谁宣告了失败

凌晨报警写的是“报价实例重启”。先查容器终止原因、上次进程的标准错误、应用日志、GC 文件尾部和资源曲线。保留时间、实例 ID、发布版本、有效选项和输入规模。若还有健康副本，先隔离异常实例、限制新增积压，保证证据不会被重启覆盖。不要一上来就在每个副本同时做堆转储。

```mermaid
flowchart TD
    A["请求失败或重启"] --> B{"有 Java 错误"}
    B -->|无| K["查退出原因与系统记录"]
    B -->|有| C["读取完整消息"]
    C --> H["Java 堆与数组"]
    C --> M["类元数据"]
    C --> N["直接内存或线程"]
    H --> D["快照与根路径"]
    M --> L["加载器与卸载"]
    N --> P["本地预算及限额"]
```

| 首条证据 | 优先检查 | 暂时不能断言 |
|---|---|---|
| Java heap space | 活对象、单次请求大小、堆上限 | 一定有泄漏 |
| GC overhead limit exceeded | 适用收集器是否长期忙于回收却释放极少 | 关掉保护就能恢复 |
| Requested array size exceeds VM limit | 长度计算、聚合、单数组实现限制 | 再加几 GiB 就能分配 |
| Metaspace 或 Compressed class space | 类数、加载器、元数据预算与类空间 | 全是堆内实例太多 |
| Direct buffer memory 或 Cannot reserve ... direct buffer memory | NIO 直接缓冲容量与所有者 | 所有堆外用量都来自 NIO |
| unable to create native thread | 平台线程、操作系统与容器任务数上限、本地余量 | 只需扩大堆 |
| StackOverflowError | 递归、栈深、单帧成本 | 这也是 Java 堆 OOM |
| 退出码 137 | 容器事件、内核记录、强制终止来源 | 必然是内核 OOM Kill |

以下实验不需要耗尽整台机器。仅在本地独立进程按给定小额度运行，故障分支预期非零退出。堆转储实验只包含模拟订单，使用独立空目录中的新文件名。不要在有用户数据的 JVM 里执行故障代码。

### 11.2 一份程序重现三种不同的压力

与 Quote.java 和 LoaderProbe.java 放在一起。故意设置有限循环，避免误传选项时无限制造对象。`classes` 分支用于观察，不要求它抛错。

```java
import java.nio.ByteBuffer;
import java.lang.management.*;
import java.nio.file.*;
import java.util.*;

public class Pressure {
    static final List<Object> hold = new ArrayList<>();
    static void pools() {
        for (BufferPoolMXBean p :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            if (p.getName().equals("direct"))
                System.out.println("direct=" + p.getCount() + " cap="
                        + p.getTotalCapacity() + " used=" + p.getMemoryUsed());
        }
    }
    static void classes() throws Exception {
        byte[] b = Files.readAllBytes(Path.of("LoaderProbe.class"));
        ClassLoadingMXBean c = ManagementFactory.getClassLoadingMXBean();
        MemoryPoolMXBean m = ManagementFactory.getMemoryPoolMXBeans().stream()
                .filter(p -> p.getName().equals("Metaspace")).findFirst().orElseThrow();
        for (int i = 0; i < 500; i++) {
            hold.add(new LoaderProbe.One(b).loadClass("LoaderProbe"));
            if (i % 100 == 99)
                System.out.println(hold.size() + " loaded=" + c.getLoadedClassCount()
                        + " meta=" + m.getUsage().getUsed());
        }
        hold.clear();
        System.gc();
        System.out.println("unloaded total=" + c.getUnloadedClassCount());
    }
    public static void main(String[] args) throws Exception {
        switch (args[0]) {
            case "heap" -> {
                for (int i = 0; i < 20000; i++) Quote.handle(120, 2, true);
            }
            case "direct" -> {
                pools();
                for (int i = 0; i < 12; i++) {
                    ByteBuffer block = ByteBuffer.allocateDirect(1024 * 1024);
                    block.limit(16);
                    hold.add(block.slice());
                    pools();
                }
            }
            case "classes" -> classes();
            default -> throw new IllegalArgumentException(args[0]);
        }
    }
}
```

```bash
javac --release 17 -g Quote.java LoaderProbe.java Pressure.java
java -Xmx32m -XX:+UseG1GC -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=quote-small.hprof "-Xlog:gc*:file=pressure.log" Pressure heap
java -Xmx64m -XX:MaxDirectMemorySize=8m Pressure direct
java -Xmx64m -XX:+UseG1GC "-Xlog:class+unload=info:file=unload.log" Pressure classes
```

第一条故障命令中，20000 张票光明细就要 78.125 MiB，32 MiB 显然装不下。第二条命令最多申请 12 MiB 直接缓冲，受 8 MiB 额度限制。第三条把同一类定义在多个加载器中，观察加载量、Metaspace 与最终卸载计数。注意开启类卸载不等于本次一定卸载，显式回收可能被禁用，累计值也包含其他类。

<!--lab:vm-oom-->

### 11.3 从一堆 byte 数组找到应该改的那行代码

打开 pressure.log 末尾，先找失败前正常 Young、Mixed 或 Full 的先后顺序，比较每轮之后还剩多少。再看异常栈。栈顶可能是 `new byte[bytes]`，有时也会是 `ArrayList.grow`。这说明最后一次失败的申请来自哪里，并不说明此前是谁占满了空间。即使有足够磁盘，重复运行若文件已存在也可能无法再次生成转储，应检查错误输出和文件是否可读。

<!--lab:vm-valley-->

在 [Eclipse Memory Analyzer](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/welcome.html) 打开本地 HPROF。先保留原始文件，再按下面的顺序做分析。这里给出依据代码应能验证的图关系，实际对象数取决于运行时。

1. **Histogram** 按浅大小排序，找 `byte[]`、`Quote$Ticket` 和 `Object[]`。同样是 byte 数组，可能来自字符串、压缩缓存或请求明细。筛选接近 4096 长度的数组再看入引用，比只看第一名更有价值。
2. **Dominator Tree** 从保留大小找主要所有者。若从所有根到对象 Y 的每条路径都经过 X，X 支配 Y。假设去掉 X 就一起失去可达性的那部分对象构成它的保留集合。两个兄弟列表共享同一数组时，不能把数组完整计入两边的独占保留量。
3. **Path to GC Roots** 对若干样本检查强路径，先排除仅经弱、软、虚引用的路径干扰，必要时回头分析引用处理。工具常按从目标回根方向显示，自己把箭头还原为引用方向。
4. **回到业务协议**。对照 Quote.handle 的 `audit.add(t)`，找成功写出后删除、失败重试、超时取消和关闭时排空的位置。本例只有加入，根本没有消费路径。Leak Suspects 可提示调查范围，无法替业务决定订单应保留多久。

```text
应用类 Quote
  -> static audit
  -> ArrayList.elementData
  -> Object[] 的第 i 个槽
  -> Quote$Ticket.detail
  -> byte[4096]
```

假如审计必须持久化，粗暴 `clear()` 会丢单。正确修复是确定确认边界，限制未确认条数和总字节，写出成功后解除引用。下游持续失败时进入有上限的重试或可靠的持久队列，明确拒绝或降级语义，按业务 ID 去重。若只是调试采样，可保留小摘要和时间窗口。修复后同速重放、停止输入、等待写出完成，核对队列清空、确认数、重复数和可比回收后的基线。

<!--lab:vm-retained-->

#### 用两张小直方图估计队列里到底多了什么

下面是独立构造的读数题，沿用第 4 章的布局。两次都在同一运行版本、相同采集选项下观测，表中 byte 数组是全堆该类型合计。业务仪表显示未确认数从 1800 增到 3800。先只做差，不把整列都贴成业务对象。

| 类型 | 第一次实例数 | 第二次实例数 | 第一次浅字节 | 第二次浅字节 |
|---|---:|---:|---:|---:|
| Quote$Ticket | 2000 | 4000 | 48000 | 96000 |
| byte 数组 | 12000 | 14100 | 13000000 | 21240000 |

多出的票据为 2000 张，浅大小增量 48000，恰好每张 24。如果都带独占的 4096 字节明细，对应数组应增加 `2000 × 4112 = 8224000`。实际增加 8240000，比这个预测多 16000，数组净增数量还多 100。用“另外有 100 个浅大小 160 的数组”可以解释，但不是唯一解。也可能退出了大量旧字符串又进入少量大块，或部分新增票指向已有模板。差分只给净值，不能把两次快照按内存地址相减来认定具体对象一直活着。

下一步在第二份快照中沿 audit 的实际元素展开，按对象身份统计 Ticket 及其非空 detail 的不同实例数，再检查这些数组的长度。若 3800 个槽有 3800 张不同票、却只有 1900 个不同明细数组，初始假设已经被推翻，应查共享与其他数组来源。若两者均为 3800，选头、中、尾各若干张看根路径，确认是否还有重试队列独立持有。对修复的强检验是让所有已接收的订单都收到确认，监控记下最终数量，随后用可比方式再观察。如果 audit 已空且这些票仍从未完成的 Future 可达，就应继续追完成回调的生命周期。

还有一种更便宜的反证。以当前新增速度每分钟 2000 张估计，票和独占明细合计每分钟 `8272000 / 1048576 ≈ 7.89 MiB`。如果实测进程每分钟增加 150 MiB，且多个回收窗口后堆基线每分钟只多约 8 MiB，即便修完这条队列路径，也没有解释进程的大部分增长。接下来切到直接缓冲、类元数据和线程账，不能把未解释的差额直接冠名为某个库泄漏。

### 11.4 只有 16 字节的视图，为什么留住 1 MiB

`allocateDirect` 分配的缓冲具有 Java 包装对象和本地数据。`limit(16)` 只改变可见范围，`slice()` 创建共享存储视图。视图的 capacity 为 16，原始分配仍须在视图可访问期间保持有效。八个视图逻辑上共能访问 128 字节，却可以保住八块 1 MiB 存储。若程序只需保存 16 字节标识，复制到独立小数组再放入队列，反而可能显著省内存。

沿 [Bits.java](https://github.com/openjdk/jdk/blob/jdk-17%2B35/src/java.base/share/classes/java/nio/Bits.java) 搜 `reserveMemory` 与 `tryReserveMemory`。在这条 NIO 直接分配路径上，容量计数和实际保留内存分开维护。达到额度后实现会尝试等待引用处理、触发清理机会并重试，因此先出现尾延迟再出现 OOM 也合理。把所有视图都强引用在列表里，等待并不能回收仍然可用的原缓冲。库代码主动抛出的 OOM 不应假定一定有自动堆转储。

`BufferPoolMXBean` 中 Count、TotalCapacity、MemoryUsed 分别观察缓冲池计数、容量和实现估计的内存用量。视图不会一一对应新原生分配。映射文件、第三方池和 JNI 直接 malloc 还要查各自统计。Netty 等引用计数池应按库的所有权协议成对移交和释放，不能把剩余 Java 引用数直接当成本地引用计数，也不要通过反射强制清还在用的缓冲。

**再做一次反向验证。** 在 direct 分支中仅把保存视图的那一行改为以下三行，保留原来的循环和小额度。这里只在测试数据中存放摘要。

```java
byte[] summary = new byte[block.remaining()];
block.get(summary);
hold.add(summary);
```

每次都只留下 16 字节堆负载，上一轮的直接缓冲在失去引用后有了清理机会。默认设置下通常能完成 12 轮，直接池计数可能先涨后降，末尾也不要求是零。若改成一边复制一边还保留原始视图，原来的强路径没有消失，故障依旧。用这个对照可以区分“复制本身省内存”和“切断共享大块的引用才省内存”。

#### 先看直接池的分母，再决定查谁

同样是八个 `capacity() == 16` 的视图，底层可能是一块，也可能是八块。让两种情况共存，观察创建视图的动作本身是否让池的容量增加。下面复用 Pressure 的 pools 方法，先编译本章的 Pressure 及其依赖。

```java
import java.nio.ByteBuffer;
import java.util.*;

public class Views {
    static final List<ByteBuffer> views = new ArrayList<>();
    public static void main(String[] args) {
        Pressure.pools();
        ByteBuffer root = ByteBuffer.allocateDirect(1 << 20);
        Pressure.pools();
        for (int i = 0; i < 8; i++) {
            ByteBuffer v = root.slice(i * 16, 16);
            v.put(0, (byte)(i + 1));
            views.add(v);
        }
        Pressure.pools();
        System.out.println(root.get(112));
        for (int i = 0; i < 8; i++)
            views.add(ByteBuffer.allocateDirect(1 << 20).slice(0, 16));
        Pressure.pools();
        System.out.println(views.size());
    }
}
```

执行 `java -Xmx64m -XX:MaxDirectMemorySize=16m Views`。用第一行作基线，若没有其他直接分配，后面三次容量增量应为 1048576、1048576、9437184。写入第八个视图的第零字节，对应原块偏移 112，能读回 8。最后列表有 16 个视图，可见容量合计 256 字节，却对应 9 MiB 原始容量。把重复视图数量翻倍与把原始块数量翻倍，会在不同的计数器上留下证据。

在 [ByteBuffer.slice 的约定](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html#slice(int,int)) 中查共享内容和独立位置，在 [BufferPoolMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/BufferPoolMXBean.html) 中查估计值与容量。生产采样时要给每个池单独记录名字，若内存用量返回不可用值也要保留这个信息。假设直接池容量在 64 MiB 附近不变，映射池容量从 8 增到 520 MiB，RSS 增长 80 MiB。映射容量反映可访问范围，哪些页被触及又是另一件事。先查新增文件映射和页面驻留，不能把 512 减 80 所得差额当成已经被 JVM 回收的直接内存。

### 11.5 Metaspace 为什么以加载器为单位观察

HotSpot 给类加载器关联的元数据分配器提供内存块，类元数据在里面逐步分配。若宿主缓存保存一个插件类的 `Class<?>` 或 Method，就可能让旧加载器连同其定义的其他类一直有效。第 9 章的 `One` 每次都定义同样的名字，Pressure 让 500 个镜像同时有根，因此同名并不节约成一个类的元数据。

观察 `loaded` 应总体上行，但两次读数之差未必恰好 100，监控与打印自身也会加载类。`getTotalLoadedClassCount` 是进程起至今的累计量，卸载后不会下降。要配合当前加载量、累计卸载量和独立的加载器统计。把 `hold.clear()` 暂时注释掉再运行，比较 `unload.log` 中 LoaderProbe 卸载事件。若在自定义加载器上不断定义新名字而加载器永远存活，清实例列表也未必足够。

[JEP 387](https://openjdk.org/jeps/387) 在 16 引入弹性元空间，改进小块分配、空闲块重用与向操作系统归还内存的能力。区分三种数值很关键。

* **reserved** 是保留的虚拟地址空间。看到很大的类空间预留，不代表同样多的 RAM 已被占满。
* **committed** 是已经提交给使用的范围，与实际驻留页没有简单等号。空闲块可以暂留给下一次加载。
* **used** 更接近其中实际使用量。类卸载后 used 降低，committed 或 RSS 不同步下降，单凭这一点不足以证明仍然泄漏。

对比两个版本，若旧加载器数量按发布次数增加，先找线程上下文、静态缓存、定时任务与驱动注册。若加载器稳定，类名却不断带新编号，检查按请求生成代理、脚本和表达式的缓存键。若二者都稳定，只有上限偏低，再基于预热、峰值和热替换时双份类的余量调整容量。

#### 把宿主缓存里的一个 Method 留下来

Pressure.classes 直接保存了 Class，太容易被代码评审发现。实际插件系统更像下面这样，宿主为避免每次查找而缓存反射入口。旧路由切换后，谁也不再调用这些方法，但缓存本身没有失效策略。我们同时建立只作观测的弱引用，避免观察者自己变成另一个强根。

```java
import java.lang.ref.WeakReference;
import java.lang.reflect.Method;
import java.nio.file.*;
import java.util.*;

public class Retire {
    static final List<Method> cache = new ArrayList<>();
    static final List<WeakReference<ClassLoader>> probes = new ArrayList<>();
    static void deploy(byte[] code) throws Exception {
        var loader = new LoaderProbe.One(code);
        Class<?> type = loader.loadClass("LoaderProbe");
        cache.add(type.getDeclaredMethod("main", String[].class));
        probes.add(new WeakReference<>(loader));
    }
    static void snapshot() throws InterruptedException {
        System.gc();
        Thread.sleep(200);
        long seen = probes.stream().filter(p -> p.get() != null).count();
        System.out.println("cache=" + cache.size() + " seen=" + seen);
    }
    public static void main(String[] args) throws Exception {
        byte[] code = Files.readAllBytes(Path.of("LoaderProbe.class"));
        for (int i = 0; i < 100; i++) deploy(code);
        snapshot();
        cache.subList(0, 90).clear();
        snapshot();
        cache.clear();
        snapshot();
    }
}
```

```powershell
javac --release 17 -g LoaderProbe.java Retire.java
java -Xmx64m -XX:+UseG1GC "-Xlog:class+unload=info:file=retire.log" Retire
(Select-String -Path retire.log -Pattern 'unloading class LoaderProbe ').Count
```

第一轮必须解释为什么没创建插件实例也能保住加载器。宿主静态列表强持有 Method，可以随时问它 `getDeclaringClass()`，再从镜像取回定义加载器。即便从没调用过 main，这条路径也成立。probes 里的弱边不负责维持存活。第二轮只删除前 90 个方法，第三轮删除全部，若每轮均及时完成处理，典型输出是 100/100、10/10、0/0，卸载日志累计约 100。若出现 10/100，先记录未清除弱引用的数量，再核实是否有处理机会和其他强边，不能仅靠 200 毫秒超时证明泄漏。弱引用清除与日志打印也没有要求在应用取样时严格同步。

对照命令加 `-XX:+DisableExplicitGC` 重跑，使用不同日志名。负载很小，若根本没有合适的回收机会，最后仍看到 100 完全可能。反过来，在默认设置下把缓存清理改为只清 probes，输出 seen 必然为 0，因为已经没有探针，旧方法却仍然全部留在 cache。这个故意做坏的仪表提醒我们，在线上发布后若监控按新版本标签重新建了时间序列，旧版本数量归零也可能只是丢失了观测对象。

再给一组可核对的值班数据。假设三个时刻的全局累计加载量为 18000、19040、20100，累计卸载量为 2000、3000、4050，则在没有计数读取时差的模型下当前类数为 16000、16040、16050。累计加载增长 2100，但当前只多 50。若每次替换预期卸载约一千个类，这份记录支持大部分旧类已退出，却不能证明每代都没有留下一个关键加载器。将 [ClassLoadingMXBean 的三个计数](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html) 和 VM.classloader_stats 按同一时点配对，再按旧代实例检查。若每代留下一个只定义两个类的加载器，它还可能通过静态缓存压住大量普通堆对象，元空间增幅反而不显眼。

本书在 Windows HotSpot 25+37、64 MiB 最大堆、G1 上各跑一次，按缓存剩余 100、10、0 三个时点读取。默认组 seen 为 100、10、0，日志匹配到 100 条 LoaderProbe 卸载。禁用显式 GC 的组 seen 为 100、100、100。两组相同的清理代码造成了不同的观测结果。若只有最后一组的数据，尚无法区分缓存未清和没有卸载时机。要确认具体泄漏，仍要找到本应退役的那一代到宿主的强路径。

还有一个适合现场快速验证的量。将当前缓存中的方法按 `getDeclaringClass().getClassLoader()` 分组，使用身份去重。若业务上只允许一个活跃版本，清理前后从 100 个降到 10 个，说明至少还有 9 个多余的身份需要解释，不能被“全都叫 LoaderProbe”掩盖。若降到 1 个而弱探针还显示 100，优先分辨暂未处理和缓存外其他入口。诊断时只输出必要的代号和计数，临时分组表用完就释放，否则分组表自己也会让旧加载器无法退出。

### 11.6 堆看起来还空，进程却消失

在第 10 章启用 NMT 的进程上，预热后建立基线，过一段有代表性的负载再取差量。未启用时不能事后恢复这段历史。NMT 本身有开销，细粒度模式在可控环境评估。

```bash
jcmd 12345 VM.native_memory summary scale=KB
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.classloader_stats
jcmd 12345 VM.native_memory summary.diff scale=KB
```

从 Java Heap、Class、Thread、Code、GC、Other 等类别找增长方向。NMT 追踪 HotSpot 管理的内存，不能穷尽第三方本地库和全部进程记账；也不能把 NMT 总计再加上其中已经包含的 Java Heap。若 NMT 大致稳定而容器曲线明显上升，对照 OS 的匿名页、文件页、共享映射、本地库、其他进程和容器的计费范围。参照 [Oracle NMT 说明](https://docs.oracle.com/en/java/javase/17/vm/native-memory-tracking.html)。

**题设。** 容器限额 1024 MiB，业务给堆规划 640 MiB，直接缓冲峰值 160 MiB，元数据和代码合计 90 MiB，线程实际工作集估计 80 MiB，其他本地与 GC 结构 90 MiB。假设口径互斥且峰值重叠，合计 1060 MiB，已经超出 36 MiB，还没留安全余量。这份规划即使 Java 堆没有触顶也可能出事。不要用虚拟地址 reserved 混入这张工作集估算表，实际还要用容器记账验证。

创建平台线程失败时，结合存活线程趋势、线程池队列、容器 pids 限额、系统用户任务限制和本地内存看。无界线程池在下游阻塞时可能越建越多。限制并发、给调用设置超时和背压比减小 `-Xss` 更接近原因。相反，若少数线程反复出现同一串递归栈并报 StackOverflowError，应检查树是否带环、递归终止条件和深度，改为有访问集合的迭代遍历。盲目增栈只会使下次出错更晚并挤压线程预算。

#### 平台线程创建失败，按任务名额与内存分别验算

假定一个 Linux cgroup v2 内只有业务进程和一个辅助进程。下面是教学记录，所有数在同一组的稳定时点读取。业务进程有 420 个系统线程，辅助进程 28 个，`pids.current` 为 448，`pids.max` 为 512。业务自己的平台工作池只有 360 人。为什么 `512 − 360` 算错了？

先把业务工作线程以外的 60 个线程单列，其中可能有 VM、编译、GC、日志与其他线程池。再扣辅助进程的 28，实际只剩 `512 − 448 = 64` 个任务名额。假如一次扩容还想启动 80 个平台线程，即便没有任何其他变化，至少 16 个无法同时存在。如果父级还有限制，余量可能更小。此时只要堆再空也不能借它换到任务名额。反过来，名额还剩 64 也不承诺有足够的本地资源兑现 64 个栈。

以下是 Linux 只读核对示意，先根据目标进程的 cgroup 成员关系与挂载位置定位实际目录。在容器、宿主机、不同命名空间里路径可能不同。示例中的 /sys/fs/cgroup 仅适用于该目录恰好对应目标组的环境，Windows 本机实验不执行这些命令。

```bash
cat /proc/12345/cgroup
grep -E '^(Threads|VmRSS|VmSize):' /proc/12345/status
cat /sys/fs/cgroup/pids.current /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
cat /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

隔一段时间再读，优先看故障窗口内计数有没有增加。若 `pids.events` 中 max 从 5 变 21，说明新增了触及限制的失败事件，应结合上级组与同时运行的进程确认来源。若只看到历史值 21 且没有前样本，不能认定全是本次 Java 进程造成。若读到字符串 max，表示该处没有相应有限上限，还要查祖先约束和其他系统限制。内存侧的 high、max、oom 与 oom_kill 各有定义，越过高水位与确实有任务被杀不同。范围和层级统计见 [Linux 内核 cgroup v2 的 PID 与内存控制器](https://docs.kernel.org/admin-guide/cgroup-v2.html) 及 [进程状态字段](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)。

再设在另一台机器上，任务名额充足，创建 40 个工作线程的受控对照使 NMT Thread 类别 reserved 增 42 MiB、committed 增 6 MiB，同窗口进程 RSS 增 11 MiB。平均每个新线程对应此分类预留增量约 1.05 MiB，提交增量约 154 KiB。不能把 RSS 的 11 全部归给线程，也不能把 6 当作深调用时的上界。下一轮保留相同线程数，让调用路径接近生产最大深度，再检查提交与驻留变化。若线程数稳定但工作集继续增加，检查线程内缓存、每请求本地缓冲及其他分类。若线程数随下游等待持续增长，先找池配置和并发入口。减小栈只影响其中一部分条件，还需要重新覆盖最深的合法调用链。

**值班时先拿什么。** 名额快耗尽时额外启动诊断进程或建立附加线程本身也可能失败。优先保留已有的外部监控、标准错误中的系统原因和容器计数，必要时先限制进入故障副本的新增任务。不要靠不断创建线程直到失败的试验来验证宿主机边界。第 10 章四线程实验已足够验证排队和拒绝的控制逻辑。

### 11.7 值班交接题

**现场。** 两次流量峰值后老区分别升到 65% 和 80%，凌晨只剩 25%。另一个实例每次队列排空且完成可比的老区回收后，仍比上次多 50 MiB。谁更可疑？

**解答。** 第二个更值得先取保留证据，但仍要排除有上限的缓存预热、类加载和样本口径变化。第一个有明显回落，优先检查峰值容量、在途时间和队列。两者都要把百分比换回容量与字节，核对请求结构、缓存条目和类数。泄漏是超过业务寿命仍被持有，溢出是一次资源申请最终失败；合法峰值会溢出，慢泄漏也可以很久没有 OOM。

## 12. JVM 调优思路与案例

### 12.1 把“调快一点”换成一道可验收的题

假设订单团队的要求是：给定请求分布和 CPU、内存限额，持续接收每秒 2000 次报价，端到端 P99 不超过 100 ms，审计不丢失，允许下游有短时抖动。以上全是练习条件。用它们审查三个改动。

* 去掉审计，价格仍对，速度很快。它违反了业务契约。
* 降低压测并发直到 P99 合格。若实际到达速率已经低于目标，结论无效。
* 把 `MaxGCPauseMillis` 改成 100。即使每次 GC 都能做到，业务计算、排队和下游等待还要用时间。暂停目标不能由接口指标照抄。

先定义测量边界。客户端从计划到达时刻开始记，服务端分别记录入队、取得工作线程、规则完成、审计确认和发送结束。区分 offered（计划输入）、accepted（已接受）与 completed（已完成），记录拒绝和超时。只有成功样本的 P99 很容易在最慢请求都超时后“改善”。固定并发、完成一个才发下一个的闭环还会在系统变慢时自动减压，漏测本应在排队的人。

```mermaid
flowchart LR
    %% narrow: TD
    A["计划到达"] --> Q["排队"]
    Q --> B["报价计算"]
    B --> W["审计等待"]
    W --> R["返回"]
    G["暂停窗口"] -.-> B
    G -.-> Q
```

一段暂停可能落在远程 I/O 等待里，两个时间段重叠；它也可能制造排队，让恢复后的请求继续受影响。不能用 `P99(计算) + P99(下游) + P99(GC)` 当作端到端 P99，这些分位点可能来自不同请求。应从每条完整耗时样本计算，并选慢样本回看各段。

<!--lab:vm-tail-->

### 12.2 实测案例一：只扩大在途窗口

第 10 章的 Traffic 能做一个相当干净的对照。固定 50 万次请求、128 MiB 堆、G1、同一个 JDK 和同一组 class 文件。只把数组槽数从 1024 扩到 8192。每轮另开 JVM，交替运行三对。这个例子测完整短任务，包含冷启动，不代表已预热服务。保留每轮不同文件名，方便核对。

```powershell
foreach ($round in 1..3) {
    foreach ($slots in 1024,8192) {
        $file = "g1-$round-$slots.log"
        java -Xms128m -Xmx128m -XX:+UseG1GC "-Xlog:gc:file=$file" Traffic $slots 500000 0
        if ($LASTEXITCODE -ne 0) { throw "failed $file" }
        $durations = foreach ($line in Get-Content $file) {
            if ($line -match 'Pause .*?([0-9.]+)ms$') {
                [double]::Parse($Matches[1], [cultureinfo]::InvariantCulture)
            }
        }
        $file
        $durations | Measure-Object -Sum -Maximum
    }
}
```

这里使用 `-Xlog:gc` 的摘要行，统计含 Pause 且以毫秒数结尾的事件，包括 Young、Remark、Cleanup 等，避免把开始行和并发周期混进去。Windows HotSpot 25+37 的一次对照记录如下，每次都得到 `sum=121500000`。环境中的机器负载与自适应策略会使复现值变化。

| 轮次 | 槽数 | Pause 行数 | 合计 ms | 最大 ms | Full 次数 |
|---|---:|---:|---:|---:|---:|
| 1 | 1024 | 28 | 42.272 | 2.610 | 0 |
| 1 | 8192 | 221 | 645.159 | 13.650 | 0 |
| 2 | 1024 | 28 | 44.328 | 2.538 | 0 |
| 2 | 8192 | 247 | 600.130 | 9.323 | 0 |
| 3 | 1024 | 28 | 39.533 | 2.550 | 0 |
| 3 | 8192 | 233 | 638.319 | 11.927 | 0 |

先别把差异解释成“分配提速”。两边逻辑上都申请 50 万份明细，即 1953.125 MiB。小窗口保住最后 4 MiB 明细，大窗口保住 32 MiB。第三轮的第一次暂停都从显示 48M 开始，前者落到 5M，后者落到 35M。请求生成代码没有变，改变的是新分配的票跨过回收边界的机会。

展开大窗口第三轮的前几个事件，下面仅保留关键字和净占用。请注意编号 4 出现的位置。

```text
GC(0)  Young Normal             48M -> 35M
GC(1)  Young Normal             63M -> 58M
GC(2)  Young Normal             79M -> 80M
GC(3)  Young Concurrent Start   94M -> 95M
GC(5)  Young Normal            105M -> 105M
GC(6)  Young Normal            111M -> 112M
GC(4)  Remark                  114M -> 62M
GC(7)  Young Normal             65M -> 65M
GC(4)  Cleanup                  74M -> 74M
GC(8)  Young Prepare Mixed      84M -> 84M
GC(9)  Young Mixed              97M -> 96M
```

GC(4) 是一个跨越多次暂停的并发周期，按编号排序会破坏真实时间顺序。即使环此刻只保留约 32 MiB 的明细，先前晋升而后被覆盖的对象可能要等老区回收，年轻代暂停后堆使用量就会明显高于环里的对象总量。疏散后统计还受区域占用、分配缓冲尾部和取整影响，`79M -> 80M` 不能直接推为“暂停时业务又申请了 1 MiB”。要量晋升先加 heap、age 和阶段日志。

**现有证据能支持什么？** 在这台机器的这组小堆运行里，窗口变大伴随更多、更重的暂停，而且完全没有 Full GC。它没有证明请求 P99 变成某个数字，程序本身没有网络或独立到达时钟。要验证“复制占主导”，需要对齐两组 `Object Copy`、工作线程分布、疏散字节和年龄；要验证“卡扫描占主导”，要查 `Scan Heap Roots` 等。若简单压低窗口会丢掉待确认订单，应先改成有界并发和明确背压，再重新验证端到端目标。

<!--lab:vm-eden-->

### 12.3 案例二：一次短暂停如何变成一段长队

做一个可手算的流体模型。请求均匀到达，速率 λ 为 2000 次/s，系统正常最大完成速率 μ 为 2200 次/s。无积压时发生一次 50 ms 的全停，期间外部还在发请求，恢复时多了约 100 个待处理请求。恢复后每秒只能净消化 200 个，回到零积压约需 `100 / (2200 - 2000) = 0.5 s`。这半秒是队列消散时间，不是每个人都多等半秒。

若把处理能力提高到 2500 次/s，积压消散约需 0.2 s。反过来，采用新收集器后每次暂停只有 5 ms，但若 CPU 竞争使 μ 降到 1950，队列将持续增加。稳态公式需要 μ 大于 λ，且服务能力近似稳定。现实中的多阶段并行、批量提交、重试和到达突发都要求用真实队列曲线检验。

| 观测 | 可推翻的解释 | 下一项测试 |
|---|---|---|
| 慢请求集中在短暂停之后 | 停顿形成积压，服务余量小 | 降低输入一点，检查消散时间是否按余量变化 |
| 应用慢时 GC 暂停很短 | 分配线程等待或 CPU 被限流 | 查 Allocation Stall、节流、运行队列 |
| GC 增多之前审计确认已变慢 | 下游先积压，票据活过多轮 | 固定下游延时重放，观察在途数先后关系 |
| 所有线程同时卡在首次读取规则 | 初始化串行或依赖环 | 采集栈和类初始化日志，预先初始化对照 |

### 12.4 案例三：从大数组到连续区压力

假设团队把每 300 张票合并为一个 byte 数组以减少写出次数。原始负载 `300 × 4096 = 1228800` 字节，未算头已经超过 1 MiB。G1 区为 1 MiB 时，一个批次至少要两个连续 Region。若同时有 50 批在重试，单聚合数组的区域需求可达 100 MiB，即使真正负载约 58.59 MiB。若原始票据也没释放，两份数据还同时在场。

排查先按时间对齐 `Humongous regions`、并发周期的触发原因、分配栈和重试队列。`G1 Humongous Allocation` 可以是请求启动周期的原因，不能仅凭这个短语宣布已经 Full GC。若多次快照中聚合数组主要被重试任务引用，先给重试设置总字节上限、退避、截止时间和可靠交接。聚合层可尝试流式编码或分段写，不要在最后又把所有段拼成同样大的连续数组。

在本例中 128 张恰好有 524288 字节负载，加头后仍超过半区；若选 120 张，原始负载为 491520 字节，还要核算帧头、签名、压缩最坏膨胀和库的扩容策略。真正需要控制的是**实际分配的数组容量**。即使有效内容只有 480 KiB，倍增扩容也可能申请 1 MiB。增大 `G1HeapRegionSize` 可以改变阈值，但也改变区域数量、选区粒度与尾部浪费。把它作为独立对照，先用日志确认新 Region 大小和对象大小分布。

<!--lab:vm-headroom-->

#### 用一份有上限的批次计划替换经验值

现在给上面的案例加三项明确约束。单张原始负载仍为 4096 字节。编码器每张再写 12 字节长度与序号，整批另有 64 字节头。发送前需要一次独立副本，失败重试期间两份编码数组和全部原票都要保留。假定两份数组恰按需分配，无额外扩容。给整个发送中队列的这部分对象 48 MiB，另外的网络和索引缓冲已从预算中扣除。要求在第 7 章的 1 MiB G1 区和传统布局下，两份编码数组都不超过半区。

先算单批可装上限。对 n 张票，一份编码数组的浅大小是 `align(16 + 64 + 4108n, 8)`。半区本身已经按 8 对齐，所以可先解 `80 + 4108n ≤ 524288`。127 张得到 521796，补齐后 521800。128 张变成 525904，越过阈值。若只把 4096 乘以 128，恰好会漏掉所有协议和布局费用。

取容易分组的 120 张。每份数组 `80 + 4108 × 120 = 493040`，两份共 986080。原票和明细按 4136 计，共 496320。合计 1482400 字节。预算 `48 × 1048576 = 50331648`，同时最多放 33 个这样的完整批次，因为 33 批是 48919200，34 批是 50401600，已经超出 69952 字节。原先的 50 批即便完全避开大对象区，也仍不满足这项容量约束。

```text
接收原票          先登记票与明细
开始编码          给编码数组预订字节
提交下游          发送副本也必须有额度
失败等待重试      未释放的三份数据继续占用额度
确认或可靠移交    解除本地所有权，返还相应额度
```

为什么不能等编码完成再检查队列上限？假设已经有 33 批，剩余 1412448 字节。两个工作者各自在队列外建成两份编码数组，光副本就还要 1972160 字节，检查到超限时峰值已经发生。把并发构建中的数据算回同一预算，或者给构建器单独划出确有上限的工作区，才能让队列边界兑现物理意义。若采用分步预订，还要防止所有批次都拿着原票额度等待最后一份副本，谁都无法完成。一个简单方案是在接纳整批前一次性预留最坏费用，实际少用时退还差额，并为超时和部分失败设计只返还一次的所有权转移。

最后补上吞吐约束。按每秒 2000 张，120 张一批且始终满批，平均每秒要完成约 16.67 批。若占用额度到确认平均 1.5 秒，稳态平均同时占用约 25 批。若平均变成 2.4 秒，就需要 40 批，已超过 33。假设每批占用全程且始终满批，在 2.4 秒条件下，33 批额度只能支撑约 `33 × 120 / 2.4 = 1650` 张每秒。此时把 JVM 参数调到没有一次长暂停也无法兑现输入承诺。要么减少同时保留的副本或更早可靠移交，要么提高下游确认能力，或者在入口明确背压。平均数还没有覆盖长尾、部分满批和重试突发，上线前要用真实批次长度与确认分布再验一次。

### 12.5 给参数改动写一张试验单

**基线。** 记录 JDK 构建、收集器、有效堆、CPU 配额、内存限额、依赖版本、数据集、请求分布与并发模型。启动和预热单列，稳态测试至少横跨足够多的回收周期、缓存过期和一次可复现的突发。看 P999 时同时给出样本量和超时数，1000 次总请求的最尾部只涉及极少数样本。

**一个变量。** 若 G1 正常 Young 的疏散很长但老区平稳，只改暂停目标观察年轻区规模是否按预期变化。若老区回收启动太晚，查 `-Xlog:gc+ihop=debug`、标记耗时与分配速率，再评估余量和提前启动。若已给 G1 固定年轻代大小，先单独移除限制做对照。收集器迁移时去掉原收集器专属选项，并把这种必要差异列在记录里。

**对照入口。** 下面是短任务的两个基线示例，使用同一堆预算，区别仅是收集器。在线目标再单独试第 10 章的 ZGC 命令。对离线任务记录完成相同工作量的墙钟和 CPU，对服务记录相同输入下的延迟分布、失败和积压。

```bash
java -Xms128m -Xmx128m -XX:+UseParallelGC "-Xlog:gc:file=batch-p.log" Traffic 1024 500000 0
java -Xms128m -Xmx128m -XX:+UseG1GC "-Xlog:gc:file=batch-g.log" Traffic 1024 500000 0
```

**保留还是回滚。** 在同等输入下，若延迟改善却超过内存限额、错误上涨、队列不能排空或出现审计缺失，回滚至保存的配置与程序版本。若收益只出现在第一轮，分开看类加载、JIT、磁盘缓存和环境噪声。若多组结果重叠且无法说明机制，保留更易运维的配置。复盘记录原始日志、时间口径和未验证假设，不只摘最快的一轮。

### 12.6 最后一题：扩堆能争取多久

临时给堆增加 600 MiB，假设其中只有 480 MiB 能用于新增待确认明细，其余给回收与其他对象。审计每秒流入 1000 张，流出 900 张，每张明细 4096 字节。能否安全撑到 30 分钟后的下游恢复？

**解答。** 净增每秒 409600 字节，480 MiB 除以这个速率是 1228.8 秒，约 20.48 分钟。它忽略引用、对象头、索引和速率波动，已经小于 30 分钟。若要撑 1800 秒，净增至多约每秒 68.27 张，仅按负载计算也应把流入压到每秒约 968 张以下或提高有效确认速率。真正方案还要计入安全余量和拒绝后的重试流量。扩堆在这里是争取止损时间的手段，不能消掉持续的净增长。

### 工单 417 · 一张延迟曲线能给垃圾回收定责吗 {#case-417}

工单 417 的订单服务在一次 100 ms 的超时后仍然执行了数据库操作。一位同事截到一张图，图上 GC 暂停的尖峰恰好和网关的 p99 同一分钟升高。他据此准备切换垃圾收集器。我们拿同一轮教学演练的原始事件做一次复核。

#### 从分钟缩到毫秒，再从毫秒缩到交集

服务启动时记录了 JVM 正常运行时长和应用单调时钟的对应点。映射后，请求开始时刻对应 JVM 启动后 512.000 s，以下均取相对该点的毫秒数。假设对齐误差不超过 1 ms。日志为便于推算而简化，时间区间已经从暂停结束时刻和实际持续时间还原。这里的并发标记只列工作区间，不包含另列的暂停。

| 事件 | 开始 | 结束 | 证据来自哪里 |
|---|---:|---:|---|
| 应用等审核返回 | 10 | 40 | 调用跟踪 |
| 工作线程可运行但没得到 CPU | 40 | 100 | 调度跟踪 |
| 一次年轻代暂停 | 12 | 18 | GC 日志 |
| 并发标记工作 | 21 | 76 | GC 日志 |
| 一次重新标记暂停 | 76 | 79 | GC 日志 |
| 与重新标记关联的整个安全点 | 75 | 80 | 安全点日志 |
| 另一次年轻代暂停 | 115 | 143 | GC 日志 |

**先回答三个不同的问题。** 网关超时前有哪些暂停？有多少时间与 40 到 100 这段缺口重叠？如果消去这些暂停，用户能快多少？

第一个问题要取暂停集合与请求区间的交集。12–18 和 76–79 都在请求内，加起来 9 ms。若关心包括进入和退出安全点的整段时间，就用 75–80 覆盖较短的 76–79，同一段不能收两次账。再假设第一次暂停没有额外可见开销，两个窗口合计 11 ms。115 ms 才开始的长暂停无论多显眼，都解释不了 100 ms 时已经发生的超时。

第二个问题缩小到线程已就绪的 60 ms。与安全点窗口相交的只有 75–80，共 5 ms。考虑 1 ms 的对齐误差也无法把它扩成 60 ms。并发标记的 55 ms 中，应用线程本来就可能运行。它可能竞争 CPU 和内存带宽，但把 55 ms 全记成停顿会得到错误的结论。

第三个问题无法单凭区间相交回答。一个更小的反事实实验能说清楚原因。假设线程组从 25 ms 一直被限额到 100 ms，即使抹掉 75–80 的暂停，线程依然只能从 100 ms 开始执行。另一种情形是组内预算充足，线程恰好在 77 ms 已经得到了调度机会，此时暂停有可能直接拖慢它。区间重叠只是可能的解释范围，实际节省量取决于其他条件。

```python
def covered(window, spans):
    a, b = window
    right, total = a, 0
    for lo, hi in sorted(spans):
        lo, hi = max(a, lo, right), min(b, hi)
        if hi > lo:
            total += hi - lo
            right = hi
    return total

pauses = [(12, 18), (76, 79), (75, 80), (115, 143)]
print(covered((0, 100), pauses))
print(covered((40, 100), pauses))
assert covered((40, 100), [(20, 40), (100, 101)]) == 0
assert covered((40, 100), [(0, 200), (50, 60)]) == 60
```

输出 11 和 5。区间按左闭右开处理。先排序，再用 `right` 记住已经算过的最右端点。试着删掉 `max` 里的 `right`，两个嵌套窗口会被重复计费。这个小程序还可用于检查有重叠的 RPC、锁等待和 I/O 区间，但请分别计算不同性质的集合。

<!--lab:vm-case-->

#### 再看一次“堆快满了”

同一个 G1 服务的堆上限是 2 GiB。下面是三个相邻的年轻代回收窗口，MiB 统一按 2²⁰ 字节计。表中间隔指上次暂停结束到本次暂停开始。为简化计算，假定这些间隔内没有其他回收、堆缩放和堆外因素。

| 暂停 | 间隔 | 回收前 | 回收后 | 暂停时长 |
|---|---:|---:|---:|---:|
| A | — | 1,760 MiB | 760 MiB | 6 ms |
| B | 0.50 s | 1,780 MiB | 780 MiB | 7 ms |
| C | 0.25 s | 1,800 MiB | 790 MiB | 8 ms |

从 A 后到 B 前，堆占用净增加 1,020 MiB，除以 0.50 s 得到约 2,040 MiB/s。B 后到 C 前同样增加 1,020 MiB，间隔却减半，得到约 4,080 MiB/s。在这些假设下，线索指向单位时间分配增加。每次暂停本身只多了一点，单位时间内可能需要更多次暂停。若固定 8 ms 暂停每 250 ms 应用时间发生一次，暂停占墙钟的近似比例为 `8 / (250 + 8) ≈ 3.1%`。间隔与包含暂停的完整周期不能混用。

回收后的占用从 760 升到 790 MiB 并不能证明泄漏。一次年轻代回收并不检查所有老年代垃圾。大对象、晋升、保留用于缓存的订单模板、正在排队的任务都可能改变这个读数。应该在相近负载、相近收集阶段比较长期趋势，结合类直方图或分配采样，找出增长的对象类型。若请求结束很久后仍有整批请求对象从某个队列可达，保留路径才是值得追的证据。

#### 做一次能区分假设的复测

用 JDK 21 HotSpot 在独立演练环境启动应用时，可以记录如下日志。文件数量和大小都有边界，工作目录必须可写，演练结束后按数据管理规范保管日志。

```text
-Xlog:gc*,safepoint:file=order-gc.log:uptimemillis,level,tags:filecount=4,filesize=16M
```

先确认目标进程、收集器、JVM 版本和启动时刻。复测使用同一请求序列和相同预热条件。第一组只减少审核结果的临时拷贝，第二组只放宽容器 CPU 预算。每组都记下成功吞吐、排队时间、暂停并集、分配率和节流周期。如果减少分配后暂停更稀疏，超时数量却几乎没动，而第二组使就绪等待消失，就得把“减少分配”和“解决这次超时”列为两个独立任务。参阅 [JDK 21 的 G1 调优说明](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector-tuning.html)，再决定是否需要改收集器参数。

最后做一道复核题。假设网关延迟的 p99 为 140 ms，GC 暂停的 p99 为 28 ms，能否向产品经理保证去掉 GC 后 p99 就是 112 ms？两个分位数来自不同事件集合，慢请求与长暂停没有一一配对，即使对每个请求都掌握了独立开销，减掉开销后排序也可能改变。应该先按请求重建时间线，再对复测得到的新分布计算分位数。订单有没有落库则属于另一个证据集合。

> **跨书实训 3 / 8**　[上一篇 · 调用方超时以后，谁还在执行扣库存](02-Java并发编程.md#case-417)　·　[下一篇 · 没有收到提交回执，如何找回那笔订单](06-MySQL.md#case-417)

## 13. 高频自测题与参考资料

### 13.1 一张空白纸上的口试

把第 2 章的 `Quote.handle` 抄到纸上，不看其他代码。先给自己五分钟画出第一次成功调用，再用另一种颜色画第二次开启审计后的引用。下面按面试追问的顺序给出评卷要点。每题先说预测，再给一个反例和一个检查办法。

**一、调用返回 243，为什么看不到一张票跟着返回？**

返回描述符是 I，`ireturn` 交还的是整数。票在当前帧用引用访问，调用结束后没有其他保留路径便可能不可达。开启审计后，列表经内部数组保留它，返回值仍是同一个 int。`javap -c -v` 可证调用约定，堆图才适合看保留路径。若说“栈一弹，对象就释放”，还缺少对堆可达性和实际回收时机的解释。

**二、为什么规则只打印一次？重启后没有这行是不是类没加载？**

同一运行时类正常初始化一次，读非常量静态字段会触发声明类初始化。读编译期常量可以根本不访问该字段。初始化可能已在启动预热中完成，也可能在参数求值时先抛了异常。先看初始化日志与调用顺序。新加载器定义的另一份 Rules 可以再次执行初始化，同名不能证明是同一个类。

**三、把 unit 换成 long，哪些地方跟着变？**

方法描述符中对应参数从 I 变为 J，局部变量表多占一个槽，后续参数槽位移动。乘法重载和返回类型要重新检查，若最终仍返回 int，需要明确受检转换或业务上限。不能只换字段类型就默认溢出策略正确。用边界值做功能测试，反汇编检查实际调用的描述符。

**四、同一张票移动两次，为什么仍能在 IdentityHashMap 里找到？**

移动需要维护对象身份与所有可用引用的一致性。暂停复制可借助转发记录，ZGC 可由屏障协助发现新位置。身份哈希一旦给出必须遵守稳定性要求，不能把它当可解引用的固定地址。普通 HashMap 若依赖的字段被业务修改而查不到，是键相等和哈希契约的另一类问题。

**五、没有显式保存对象，为什么还会保住一个插件？**

线程 TCCL、ThreadLocal 的 value、调用方静态 Method 缓存、未取消的定时器都可能指向插件类型或实例。先查加载器代际和根路径，再做停用、撤销注册和清理前后的对照。只有插件自身的静态环而没有外部根，不能单凭这个环断言永不卸载。

### 13.2 机制推导，禁止只报术语

**六、黑色缓存接到白色票时，标记一定错了吗？**

不一定。若灰色队列仍指向票，扫描它时仍能发现目标。让原来的发现路径全部消失才构成前述漏标场景。SATB 在覆盖那条旧边前记下旧目标，增量更新则可以关注新增边。记忆集解决局部回收如何找到收集集合外的入口，不能只回答一句“写屏障会处理”。

**七、老列表被清空，年轻票为什么还在堆快照里？**

检查是否存在另一条活动栈或任务路径，快照是否包含尚未回收的不可达对象，并发标记是否曾把旧值记录进快照。还要区分列表的 Object 数组和票据的 byte 数组。先确认是哪类对象，再看实例和根，最后核对采样时机。一次手动清空并没有规定 GC 必须立刻归还物理页。

**八、给定 8 字节对齐，32 位引用为什么能覆盖超过 4 GiB？**

以对齐单位编码相对偏移，理论跨度是 2 的 32 次方乘 8 字节。基址、保留位置、收集器、压缩类指针与普通引用的不同设置都要确认。若从小堆升到大堆后相同业务对象占用突然增加，应核实有效压缩选项并用 agent 复测，不能假定多给的空间都能装更多业务数据。

**九、连续写一万个老数组槽，一定比写一千个更慢十倍吗？**

写入量会影响业务时间，GC 扫描成本还看源卡的分布、重复脏化、目标区域和候选过滤。密集写可能集中在少数相邻卡，分散写可能覆盖更多卡。把两种写模式控制为相同存活字节，再比较卡片与扫描阶段。不要用对象数量直接代替引用扫描量。

**十、为何短命对象仍会让 Mixed 增多？**

短命是相对时间。若 Eden 很快填满，业务上只活一秒的对象也可能熬过多轮。幸存区容不下或阈值下降时，部分票较早进入老区，随后失效却要等待后续老区回收。对齐年龄表、在途时间、老区趋势和 Mixed 候选。若大数组直接进入大对象区，则应改走大小分布调查。

**十一、ZGC 日志显示一个周期 80 ms，是否违反 20 ms 的暂停要求？**

周期包含并发工作，抽出各 Pause 行和对应安全点再判断。若暂停合格但请求不合格，查分配等待、CPU 和积压。若只给一个周期总时长，信息不足。反过来 G1 日志写 Young (Mixed) 也不能读成只处理年轻区。

### 13.3 三道需要交出证据的实操题

#### 题 A　把“没有对象”说准确

运行 EscapeProbe，给出两组校验和、分配增量与编译选项，解释结果不一致时如何继续。

**参考记录。** 本书在 HotSpot 25+37 使用第 8 章命令，默认 local 与 publish 的增量分别为 0 和 24000000 字节，关闭逃逸分析后分别为 24000000 和 24000000，四次校验和都是 999999000000。可以说本次测量与局部分配被消除相符。不能据此证明对象整体放到了栈里，或声称所有 JDK 都会优化。若不一致，先查编译层级、平台扩展是否可用、预热和控制流，再复跑独立进程。

#### 题 B　只有两次完整回收，值班人应该做什么

```text
GC(27) Pause Full (G1 Compaction Pause) 31M->31M(32M) 4.523ms
GC(28) Pause Full (G1 Compaction Pause) 31M->31M(32M) 4.360ms
```

**参考分析。** 这是 Pressure heap 本机复现末尾的实际记录，时长不大，显示精度下却几乎没有释放空间。先核对紧接着的 Java heap space，再查转储是否成功。找到从 audit 到 Ticket 的保留路径，检查输入条数与消费者。即使没有代码背景，也只能从两行判断回收后占用接近容量，不能直接定性泄漏。若整批本来就必须同时驻留，应改分批算法或提高合法工作集预算。

#### 题 C　进程堆很小，两份错误报告要分开处理

一份报告说 `Cannot reserve 1048576 bytes of direct buffer memory (allocated: 8388608, limit: 8388608)`，另一份说每次热部署增加一组同名类。分别给出一次最小复现、一个反证和修复验收。

**参考分析。** 前者在 Pressure direct 中保留 16 字节视图，实际计数达到 8 个、容量 8388608 字节后下一次失败。改成只复制小摘要，检查直接容量能否稳定并同时确认内容正确。若直接池一直很小而 RSS 上涨，要扩大到第三方 native 分配和映射排查。后者用 Pressure classes 反复定义，再清除宿主持有的镜像。本机一次运行中卸载日志出现 500 个 LoaderProbe；若真实服务清理后仍有旧加载器，查剩余外部根。若当前类数稳定而累计加载量上升，不能单凭累计量宣告泄漏。

### 13.4 综合答辩：第一次慢、运行久了更慢、最后被杀

试写一个三段式调查方案。第一段只能拿启动与请求时间线，第二段允许采样，第三段才允许对隔离副本做高影响诊断。每段必须写明什么证据会让自己改变方向。

**参考方案。** 先核对首次请求是否在类初始化、连接建立或规则加载等待，检查后续同类请求与预热实例的差别。若慢点发生在每次远程读取，就不再把类初始化当主因。接着对齐到达率、审计确认率、队列字节、分配栈、可比回收后基线、线程状态和容器记账。若 Java 堆平稳而进程增长，优先查直接池、加载器、本地线程与系统记录。若堆明显增长，隔离副本并保存可控快照，查支配树与多条强根。最后以实际退出原因决定是 Java OOM、系统终止还是其他崩溃，不能为了讲一个完整故事就假定三个现象有同一个根因。

修复验收同时看结果正确、审计一致、目标输入下的完成吞吐、延迟分布、错误率、积压消散和内存余量。把“看到了什么”“由此推测什么”“还缺什么证据”分开写，就是一份合格的面试案例和故障交接记录。

### 13.5 带着问题读资料

| 想核实的判断 | 推荐阅读入口 | 阅读任务 |
|---|---|---|
| 哪些是虚拟机必须遵守的语义 | [JVMS 17](https://docs.oracle.com/javase/specs/jvms/se17/html/index.html)、[JLS 17](https://docs.oracle.com/javase/specs/jls/se17/html/index.html) | 用第 2、4、5、6 章核对帧、class 格式、链接与指令，再读 JLS 12 和 15 |
| 一次 G1 或 ZGC 周期怎样发生 | [Oracle 17 GC 调优手册](https://docs.oracle.com/en/java/javase/17/gctuning/)、[分代 ZGC 设计](https://openjdk.org/jeps/439) | 先确认运行版本，再给自己的事件标上暂停与并发 |
| 如何查生产异常 | [Oracle 故障排查手册](https://docs.oracle.com/en/java/javase/17/troubleshoot/)、[Arthas 官方文档](https://arthas.aliyun.com/doc/) | 为每个操作写下所需权限、采集成本与退出方法 |
| 如何从中文资料复习术语 | [JavaGuide 内存区域](https://javaguide.cn/java/jvm/jvm-intro.html)、[垃圾收集器对比](https://javaguide.cn/java/jvm/jvm-garbage-collection.html) | 先自己解释，再核对版本和默认值 |
| 如何系统回顾经典实现 | 周志明《深入理解 Java 虚拟机》第 3 版 | 对照旧收集器、内存分配和类加载章节，用本书所链 JEP 更新版本差异 |

源码阅读建议从一次具体的断言开始。想查“年龄累计刚好等于目标时怎么办”，就只找 ageTable 的比较表达式；想查“明明只存 16 字节，为什么直接池满了”，先找 slice 的所有权再看 Bits 的额度检查。把源码版本、复现命令、观察到的现象和仍不能推出的结论一起记下。下一次换 JDK 时，按相同问题重新验证。
