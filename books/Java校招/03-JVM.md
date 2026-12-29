# JVM：内存区域、垃圾回收与类加载

> 目标读者：已学完《Java 核心》《Java 并发编程》、准备大厂校招或夯实底层功底的 Java 后端同学。  
> 适用版本：以 **HotSpot JDK 17（LTS）** 为主，同时标注 JDK 8 历史考点与 JDK 21/24/25 新特性（分代 ZGC、虚拟线程栈、紧凑对象头）。  
> 阅读方式：第一遍按顺序通读第 2~12 章；面试冲刺重点复习第 3、4、6、7、8、9、11 章；考前刷第 13 章自测题。  
> 配套关系：并发课里的 JMM、`synchronized` 锁升级、`ThreadLocal` 泄漏都会在这里看到 HotSpot 的底层实现；本课专注 JVM 运行时机制与线上排查，不重复讲 Java 基础语法。

## 1. 怎么用这份笔记

学习 JVM 最容易走入两个极端：要么死背“堆分新生代老年代、G1 分 Region”这类干瘪口诀，面试官稍微追问一句“为什么”就卡壳；要么一头扎进几千行 C++ 源码，抓不住主线。这份笔记按“**机制原理 → 为什么这样设计 → 工程代价与实操验证**”三层展开：

- **第 2~4 章（地基）**：把运行时数据区、字节码执行栈帧、对象创建流程、64 位对象头 Mark Word、指针压缩与逃逸分析讲透。后面所有锁升级、GC 和 OOM 都建立在这几章之上；
- **第 5~8 章（GC 主战场）**：从可达性分析、OopMap/安全点、四种引用，到三大算法、卡表/记忆集、三色标记漏标推演（SATB vs 增量更新），再到 Serial/Parallel/CMS/G1/ZGC（含 JDK 21 分代 ZGC）/Shenandoah 深度对比，以及分代分配、动态年龄判定和 G1 大对象碎片核算；
- **第 9 章（类加载）**：五阶段生命周期、`<clinit>()` 并发与初始化失败、主动/被动引用、双亲委派机制，以及 JDBC `ServiceLoader`（TCCL）与 Tomcat 如何打破双亲委派；
- **第 10~12 章（线上实战）**：真实 `jstat -gcutil`、`NMT`、`-Xlog:gc*` 日志逐列解读，堆/元空间/直接内存/线程/容器 OOM 排查闭环，以及量化调优方法论与工单 417 实战复盘；
- **边看边验证**：文内嵌有交互演示模块，所有独立 `public class` 代码片段都可以用 `javac --release 17 -g 文件名.java` 编译、`java 类名` 直接运行。

## 目录

- [2. 学习地图：JVM 考什么](#2-学习地图jvm-考什么)
- [3. 运行时数据区](#3-运行时数据区)
- [4. 对象的创建、内存布局与访问](#4-对象的创建内存布局与访问)
- [5. 垃圾回收基础：哪些对象需要回收](#5-垃圾回收基础哪些对象需要回收)
- [6. 垃圾回收算法与分代收集](#6-垃圾回收算法与分代收集)
- [7. 垃圾收集器：Serial 到 ZGC](#7-垃圾收集器serial-到-zgc)
- [8. 内存分配与回收策略](#8-内存分配与回收策略)
- [9. 类加载机制与双亲委派](#9-类加载机制与双亲委派)
- [10. JVM 工具与常用参数](#10-jvm-工具与常用参数)
- [11. OOM 排查实战](#11-oom-排查实战)
- [12. JVM 调优思路与案例](#12-jvm-调优思路与案例)
- [13. 高频自测题与参考资料](#13-高频自测题与参考资料)

---

## 2. 学习地图：JVM 考什么

JVM 是 Java 后端面试中区分度最高的一块内容。业务 CRUD 大家都会写，但一旦线上出现接口毛刺、老年代飙升、容器被 `kill -9`，或者面试官问到“为什么 32 GB 以上指针压缩会失效”“G1 和分代 ZGC 怎么选”，就需要真正理解代码跑在虚拟机里的底层行为。

### 2.1 高频考点与面试权重

| 主题 | 大厂高频考点 | 面试权重 |
|---|---|---|
| 运行时数据区 | 堆/栈/方法区划分、栈帧结构、元空间 vs 永久代、直接内存、哪些区域会 OOM | ★★★★★ |
| 对象生命周期 | `new` 的五步流程、64 位 Mark Word 位图、指针压缩 32 GB 临界点、逃逸分析与标量替换 | ★★★★☆ |
| 存活判定 | 可达性分析、GC Roots、OopMap 与安全点、四种引用及 `ThreadLocal` 泄漏 | ★★★★☆ |
| GC 算法 | 标记-清除/复制/整理、Cheney 复制、卡表与记忆集、三色标记漏标与 SATB/增量更新 | ★★★★★ |
| 垃圾收集器 | Parallel、CMS、G1（RSet/Mixed GC）、ZGC（着色指针/读屏障/JDK 21 分代）、Shenandoah | ★★★★★ |
| 分配与晋升 | TLAB、Eden/S0/S1 轮换、动态年龄判定、空间分配担保、G1 Humongous 碎片 | ★★★★☆ |
| 类加载机制 | 五阶段、`<clinit>()` 线程安全与失败、主动/被动引用、双亲委派与 SPI/Tomcat 打破 | ★★★★★ |
| 工具与参数 | `jstat`/`jstack`/`jmap`/`jcmd`、`-Xlog:gc*`、NMT、容器堆外内存预算 | ★★★★☆ |
| OOM 排查 | 堆/元空间/直接内存/线程/137 定位流程、MAT 支配树、泄漏 vs 溢出判据 | ★★★★☆ |
| JVM 调优 | 吞吐/延迟/内存权衡、排队论尾延迟、单变量对照验证 | ★★★★☆ |

### 2.2 知识体系总览

```mermaid
flowchart TD
    root["JVM 核心体系"] --> a["运行时数据区"]
    root --> b["对象生命周期"]
    root --> c["垃圾回收 GC"]
    root --> d["类加载机制"]
    root --> e["诊断与调优"]
    a --> a1["堆 / 虚拟机栈 / 元空间 / 直接内存 / CodeCache"]
    b --> b1["创建五步 / TLAB / Mark Word / 指针压缩 / 逃逸分析"]
    c --> c1["GC Roots / 三色标记 / G1 与分代 ZGC / 动态年龄"]
    d --> d1["加载五阶段 / 双亲委派 / TCCL 与热部署"]
    e --> e1["jstat 与 NMT / MAT 排查 OOM / 单变量调优"]
```

### 2.3 一段 Java 代码是如何跑起来的：解释执行与分层编译

很多同学以为 JVM 就是“把字节码一行行解释执行”，这只说对了一半。现代 HotSpot 虚拟机采用**解释器 + JIT 即时编译器（分层编译 Tiered Compilation）**的混合执行引擎：

```mermaid
flowchart LR
    src[".java 源码"] -->|javac 前端编译| cls[".class 字节码"]
    cls -->|类加载器| rt["元空间 + 运行时常量池"]
    rt --> interp["Tier 0：模板解释器<br/>启动快、收集热点与类型 Profile"]
    interp -->|调用次数/回边次数达阈值| c1["Tier 1~3：C1 编译器<br/>编译快、基础优化 + 继续收集 Profile"]
    c1 -->|热点方法| c2["Tier 4：C2 编译器<br/>深度优化：内联、逃逸分析、标量替换、锁消除"]
    c2 -.->|推测假设失效：反优化 Deopt| interp
```

理解这四个执行概念，后面读逃逸分析和性能排查会顺畅得多：

1. **为什么不一开始全部编译成机器码？** 编译本身消耗 CPU 和时间（尤其 C2 优化非常重）。解释器让程序启动极快，同时在运行中收集真实的分支概率、接口实际实现类（Type Profile）等运行时信息；
2. **OSR（On-Stack Replacement，栈上替换）**：如果一个方法只调用了一次，但里面有一个执行 100 万次的 `for` 循环，JVM 不会傻等方法返回才编译，而是直接编译循环体，在循环执行中途把栈帧无缝切换到编译后的本地机器码上；
3. **激进推测优化与反优化（Deoptimization）**：比如一个接口 `PayService.pay()` 在前 10 万次调用中实际传入的全是 `AlipayImpl`，C2 编译器会大胆做一个类型守护检查（Class Check），然后把 `AlipayImpl.pay()` 直接**内联**进调用方，消除虚方法分派开销。哪天突然来了个 `WechatPayImpl`，类型检查失败，JVM 就触发**反优化**，安全退回解释执行并恢复完整栈帧状态，绝不会算错业务结果；
4. **验证手段**：用 `java -Xint Main` 可强制纯解释执行（用于排查是否 JIT 优化导致的行为差异）；用 `-XX:+PrintCompilation` 可观察哪些方法进入了 C1（层级 1~3）和 C2（层级 4），带 `%` 的就是 OSR 编译。

### 2.4 建立底层直觉的四条原则

1. **先问内存归属，再谈问题**：遇到任何内存上涨或 OOM，先确认这块数据在堆、栈、元空间、CodeCache 还是堆外直接内存，以及是谁持有它的强引用；
2. **区分“分配速率”与“存活基线”**：每秒分配 500 MiB 临时对象并不可怕，只要它们在请求结束前死掉，新生代回收很快；真正危险的是每秒净留存 5 MiB 死不掉的对象，10 分钟就能把老年代撑爆；
3. **GC 的本质是按对象寿命分类交易**：新生代用复制算法快进快出，老年代用整理或并发算法低频回收；不同收集器只是在**吞吐量、单次停顿、内存余量**之间做不同取舍；
4. **拿证据说话，不凭感觉调参**：把“感觉 GC 很慢”换成 `-Xlog:gc*`、`jstat` 增量和 MAT 支配树证据，每次只改一个变量做对照验证。

### 2.5 常见边界与面试追问

**问：JMM（Java 内存模型）和 JVM 运行时数据区有什么区别？**

答：两者完全不在同一个维度上。
- **JMM（Java Memory Model）** 是 Java 语言规范层面的**并发内存语义抽象**：它定义了主内存、线程工作内存以及 `happens-before` 规则，解决的是多线程读写共享变量时的**可见性、原子性和有序性**问题，并不对应具体的物理内存分区；
- **JVM 运行时数据区**是 **HotSpot 虚拟机的内存布局划分**：它把进程管理的内存分成堆、虚拟机栈、本地方法栈、方法区（元空间）、程序计数器，回答的是“对象、栈帧、类元数据分别存在哪里”。

顺带一提：**线程私有 ≠ 数据私有**。两个线程各自在自己的虚拟机栈局部变量表里保存了同一个 `ArrayList` 的引用副本，它们修改的仍然是堆上同一份对象，并发安全依然要靠 JMM 和同步机制解决。

---

## 3. 运行时数据区

JVM 在执行 Java 程序时，会把管理的内存划分为职责明确的几个区域。面试开场高频题：“画出 JVM 运行时数据区，说明哪些线程共享、哪些私有、分别存什么、哪些会 OOM。”

### 3.1 运行时数据区总览

```mermaid
flowchart TD
    subgraph 线程共享["线程共享（随进程创建/销毁）"]
        heap["堆 Heap<br/>对象实例 / 数组 / 字符串常量池 / 静态变量实例"]
        metaspace["方法区（HotSpot 8+ 为元空间 Metaspace）<br/>类元信息 Klass / 运行时常量池 / 方法字节码"]
        codecache["代码缓存 Code Cache<br/>JIT 编译后的本地机器码"]
        dm["直接内存 Direct Memory（堆外，非规范内但必考）<br/>NIO DirectByteBuffer / Netty 堆外池"]
    end
    subgraph 线程私有["线程私有（随线程创建/销毁）"]
        pc["程序计数器 Program Counter"]
        vms["虚拟机栈 VM Stack<br/>栈帧：局部变量表 / 操作数栈 / 动态链接 / 返回地址"]
        nms["本地方法栈 Native Method Stack"]
    end
```

| 区域 | 线程归属 | 存放内容 | HotSpot 17 物理位置 | 可能抛出的异常 |
|---|---|---|---|---|
| **程序计数器** | 线程私有 | 当前线程**下一条**要执行的字节码指令地址（执行 `native` 方法时为 `undefined`） | 线程本地寄存器/内存 | **唯一不会 OOM** |
| **虚拟机栈** | 线程私有 | Java 方法调用栈帧 | 本地线程栈（`-Xss`） | `StackOverflowError` / `OutOfMemoryError` |
| **本地方法栈** | 线程私有 | `native` 方法调用栈（HotSpot 中与虚拟机栈合二为一） | 本地线程栈 | 同虚拟机栈 |
| **堆（Heap）** | 线程共享 | 对象实例、数组、字符串常量池（JDK 7+）、类静态变量（JDK 7+） | 连续/分区虚拟地址（`-Xms`/`-Xmx`） | `OutOfMemoryError: Java heap space` |
| **方法区（元空间）** | 线程共享 | 类元数据（Klass）、运行时常量池、方法元信息 | **本地内存 Native Memory**（`-XX:MaxMetaspaceSize`） | `OutOfMemoryError: Metaspace` / `Compressed class space` |
| **Code Cache** | 线程共享 | C1/C2 JIT 编译生成的本地机器码 | 本地内存（`-XX:ReservedCodeCacheSize`） | 满后停止 JIT 编译（退化解释执行，性能暴跌） |
| **直接内存** | 线程共享 | `ByteBuffer.allocateDirect` 等堆外缓冲区 | 本地内存（`-XX:MaxDirectMemorySize`） | `OutOfMemoryError: Direct buffer memory` |

记忆窍门：**线程私有的都和“执行进度与调用现场”绑定，线程共享的都和“对象数据与类代码存储”绑定。**

### 3.2 虚拟机栈与栈帧详解

每个平台线程启动时都会分配一个私有的虚拟机栈（大小由 `-Xss` 控制，x64 Linux 默认通常为 1 MiB）。每调用一个方法就压入一个**栈帧（Stack Frame）**，正常 `return` 或抛出未捕获异常时栈帧弹出。

一个栈帧由四部分组成：

| 组成部分 | 作用 | 底层细节与高频考点 |
|---|---|---|
| **局部变量表** | 存放方法参数和方法内局部变量 | 以 **Slot（变量槽，32 位）** 为单位；`boolean/byte/char/short/int/float/reference` 各占 1 槽，**`long` 和 `double` 占 2 个连续槽**；**实例方法的 0 号槽固定存放 `this`**，静态方法没有 `this`；作用域结束的局部变量槽可被后续变量**复用** |
| **操作数栈** | 字节码指令运算的临时工作区 | JVM 是基于栈的指令集架构，算术、方法传参、返回值都通过操作数栈弹压完成；最大深度在编译期写入 class 文件的 `max_stack` |
| **动态链接** | 指向当前方法所属类运行时常量池的引用 | 支持运行期把符号引用转为直接引用（多态虚方法分派依赖它） |
| **方法返回地址** | 记录调用者的 PC 位置，以便返回时恢复现场 | 正常退出时把返回值压入调用者操作数栈；异常退出时通过异常表查找处理器，不压返回值 |

#### 用 `javap -v` 手推一次带分支汇合的操作数栈

很多同学只看过 `a + b` 这种直线字节码，但真正理解栈帧要看一个带 `long`（占 2 槽）和条件分支的例子：

```java
public class FrameTrace {
    static long calc(int[] fees, long base) {
        int extra = (fees.length == 0) ? 3 : fees[0];
        return base + extra;
    }
}
```

用 `javac --release 17 -g FrameTrace.java` 编译，执行 `javap -c -v FrameTrace`，方法描述符为 `([IJ)J`（`[I` 表示 `int[]`，`J` 表示 `long`）。先看局部变量表排槽：
- Slot 0：`fees`（数组引用，不管数组有一万个元素，局部变量表只存 1 个引用，占 1 槽）
- Slot 1~2：`base`（`long`，占 2 槽）
- Slot 3：`extra`（`int`，占 1 槽）
共 `locals=4`。再逐条看字节码与操作数栈变化（右侧中括号为指令执行后的栈状态，最右是栈顶）：

```text
偏移  指令            执行后操作数栈          说明
 0:   aload_0        [fees]                 压入 0 号槽的数组引用
 1:   arraylength    [len]                  弹出数组引用，压入长度 int
 2:   ifne 9         []                     长度 != 0 跳到偏移 9，否则继续执行 5
 5:   iconst_3       [3]                    空数组分支：压入常量 3
 6:   goto 12        [3]                    跳到汇合点 12
 9:   aload_0        [fees]                 非空分支：重新压入 fees（上次已被 arraylength 消耗）
10:   iconst_0       [fees, 0]              压入下标 0
11:   iaload         [fees[0]]              弹出下标与数组，压入 int 元素
12:   istore_3       []                     汇合点：弹出栈顶 int 存入 3 号槽（extra）
13:   lload_1        [base(2单位)]           压入 1~2 号槽的 long
14:   iload_3        [base, extra]          压入 3 号槽的 int
15:   i2l            [base, (long)extra]    int 转 long，此时栈深达到峰值 2 + 2 = 4！
16:   ladd           [sum(2单位)]            弹出两个 long 相加，压回一个 long
17:   lreturn        []                     返回 long 给调用者
```

这里有三个容易忽略的细节：
1. **为什么偏移量不是连续的 0、1、2、3？** 因为偏移量按字节计，`ifne 9` 本身 1 字节 + 2 字节跳转偏移，共占 3 字节，所以下一条指令从 5 开始；
2. **`stack=4` 怎么算出来的？** 偏移 15 执行 `i2l` 后，栈里同时有两个 `long`（各占 2 单位深度），所以最大深度是 4；
3. **`StackMapTable` 的作用**：两条分支在偏移 12 汇合前，栈上都恰好有 1 个 `int`；类验证阶段校验字节码合法性就是靠 class 文件里记录的 `StackMapTable`，无需在加载时跑一遍数据流推演。

<!--lab:vm-frames-->

#### 异常表（Exception Table）与方法退栈

当代码里有 `try-catch` 时，JVM 并不会在正常执行路径上增加任何额外指令，而是在字节码末尾生成一张 **Exception table**。每条记录包含 `[from, to)` 字节码偏移区间、捕获的异常类型和跳转目标 `target`：
- 一旦某条指令抛出异常，JVM 按顺序扫描当前帧的异常表，找到第一个覆盖当前 PC 且异常类型匹配的条目，**清空当前操作数栈**，把异常对象引用压入栈顶，然后跳到 `target` 执行 `catch` 块；
- 如果当前帧没匹配到，就立刻弹出当前栈帧，把异常抛给上一层调用者继续查表，直到被捕获或导致线程终止。

#### 栈溢出、线程栈与 JDK 21 虚拟线程

- **`StackOverflowError`**：单线程方法调用深度超过 `-Xss` 允许的栈空间（最常见原因是无终止条件的递归，或互相调用导致循环递归）；
- **`OutOfMemoryError: unable to create new native thread`**：创建新平台线程时，操作系统或容器无法分配新的线程栈内存（或触及 `ulimit -u` / cgroup `pids.max` 上限）；
- **JDK 21 虚拟线程（JEP 444）的栈差异**：传统平台线程（Platform Thread）1:1 绑定 OS 内核线程，每个线程都预留一块独立的本地栈；而 JDK 21 的虚拟线程把栈帧以 **Stack Chunk 对象**的形式保存在 **Java 堆**中，挂起时卸下、恢复时挂载到载体线程（Carrier Thread），因此单机轻松创建几十万个虚拟线程也不会因为 `-Xss` 把堆外内存撑爆。

<!--lab:vm-depth-->

### 3.3 动态链接：静态分派、动态分派与泛型桥接方法

运行时常量池里存着大量的**符号引用**（例如 `Methodref: Base.fee:(Ljava/lang/Number;)I`）。面试常考一个看似简单却极易踩坑的问题：**方法重载（Overload）和方法重写（Override）在 JVM 底层有什么区别？**

```java
public class DispatchDemo {
    static class Base {
        int fee(Number x)  { return 1; }
        int fee(Integer x) { return 2; }
    }
    static class Vip extends Base {
        @Override int fee(Number x) { return 3; }
    }
    public static void main(String[] args) {
        Base b = new Vip();
        Number n = Integer.valueOf(100);
        Integer i = Integer.valueOf(100);
        System.out.println(b.fee(n)); // 输出 3
        System.out.println(b.fee(i)); // 输出 2
    }
}
```

- **静态分派（重载）在编译期决定**：编译器只看变量的**静态类型**（声明类型）。`b.fee(n)` 里 `n` 的声明类型是 `Number`，所以字节码里写死了 `invokevirtual Base.fee:(Ljava/lang/Number;)I`；而 `b.fee(i)` 写死了 `Base.fee:(Ljava/lang/Integer;)I`；
- **动态分派（重写）在运行期决定**：执行 `invokevirtual` 时，JVM 取出接收者 `b` 在堆里的**实际类型**（`Vip`），在 `Vip` 的虚方法表（vtable）里找对应签名的方法：`fee(Number)` 被 `Vip` 重写了，所以返回 3；`fee(Integer)` `Vip` 没重写，沿用父类 `Base` 的实现，返回 2。

**顺带理解泛型擦除后的桥接方法（Bridge Method）**：
假设接口 `interface Rule<T> { T apply(T x); }`，实现类 `class TextRule implements Rule<String> { public String apply(String x) { ... } }`。
由于 Java 泛型在编译期擦除，接口 `Rule` 在字节码里的签名其实是 `apply(Object)Object`，而 `TextRule` 手写的是 `apply(String)String`，签名根本对不上！为了维持多态，**`javac` 会自动在 `TextRule` 里生成一个 `ACC_BRIDGE + ACC_SYNTHETIC` 的桥接方法** `Object apply(Object x)`，里面先做 `checkcast String`，再转调 `apply(String)`。这也是为什么用反射 `getDeclaredMethods()` 扫描泛型实现类时，会看到两个同名 `apply` 方法，框架扫描时通常需要用 `method.isBridge()` 过滤掉桥接方法。

### 3.4 堆（Heap）与字符串常量池

堆是 JVM 管理的内存中最大的一块，所有线程共享，也是 **GC 的主战场**：

- **存放内容**：几乎所有对象实例和数组都在堆上分配（除非被 JIT 逃逸分析做标量替换优化掉）；
- **逻辑分代**：Serial/Parallel/CMS 采用物理连续的新生代（Eden + S0 + S1）和老年代；G1 把堆切成等大的 Region，逻辑分代、物理不再连续；ZGC 在 JDK 21 正式引入分代 ZGC；
- **常用参数**：`-Xms`（初始堆）和 `-Xmx`（最大堆）。在线服务生产环境强烈建议设为相等（如 `-Xms4g -Xmx4g`），防止运行期反复向 OS 申请或归还内存触发额外 GC 抖动。

#### 字符串常量池（StringTable）与 `intern()` 变迁

面试极高频考点：下面几行代码在 JDK 7+ 中分别输出什么？

```java
public class StringPoolDemo {
    public static void main(String[] args) {
        String a = "ja" + "va";              // 编译期常量折叠，等价于字面量 "java"
        String b = new String("java");       // 堆上新建 String 对象，内部 value 复用常量池数组
        String c = new StringBuilder("inter").append("view").toString(); // 堆上新对象，常量池里原本没有 "interview"
        System.out.println(c.intern() == c); // JDK 7+ 输出 true！
        System.out.println(a == b);          // false
        System.out.println(a == b.intern()); // true
    }
}
```

- **JDK 6**：字符串常量池在**永久代**。调用 `c.intern()` 时如果常量池里没有，会把堆里的字符串对象**复制一份**放进永久代，返回永久代副本的地址，所以 `c.intern() == c` 为 `false`；
- **JDK 7+（含 JDK 8/17/21）**：字符串常量池迁入了**堆**中（底层是一个固定桶数的哈希表 `StringTable`，可通过 `-XX:StringTableSize` 调整桶数，JDK 11+ 默认 65536）。调用 `c.intern()` 时，如果池里还没有，JVM **不再复制对象，而是直接在池里记下指向堆中 `c` 的引用**，因此 `c.intern() == c` 返回 `true`（注意：如果是 `"java"` 这种 JVM 启动时就已经加载进常量池的字符串，`intern()` 返回的是池里已有的引用，所以 `==` 为 `false`）。

### 3.5 方法区与元空间（Metaspace）

方法区是 JVM 规范里的逻辑概念，HotSpot 在 JDK 8 用**元空间（Metaspace）**彻底取代了永久代（PermGen，JEP 122）：

| 维度 | 永久代 PermGen（JDK 7 及以前） | 元空间 Metaspace（JDK 8+） |
|---|---|---|
| 存储位置 | JVM 堆内，与堆共享连续地址 | **本地内存（Native Memory）**，不占 `-Xmx` |
| 默认上限 | 受 `-XX:MaxPermSize` 限制 | 默认无上限（受限于机器/容器物理内存） |
| 字符串常量池 & 静态变量 | JDK 6 在永久代，JDK 7 迁入堆 | 均在**堆**中（静态字段存放在堆里的 `Class` 镜像对象中） |
| 关键参数 | `-XX:PermSize` / `-XX:MaxPermSize`（已移除） | `-XX:MetaspaceSize` / `-XX:MaxMetaspaceSize` |
| 垃圾回收 | 依赖 Full GC，调优复杂 | 按类加载器分块管理；JDK 16 引入弹性元空间（JEP 387）可更及时归还空闲块给 OS |

**两个极易踩的工程坑**：
1. **`-XX:MetaspaceSize` 不是初始分配大小！** 它是触发首次元空间 Full GC 的**高水位阈值**（x64 Server 默认仅约 21 MB）。如果服务启动就要加载几万个类，把 `-XX:MetaspaceSize` 保持默认会导致启动期间连续触发好几次 Full GC 扩容。生产建议把 `-XX:MetaspaceSize` 和 `-XX:MaxMetaspaceSize` 一起设成合理值（如 `256m`~`512m`），既消除启动期扩容 GC，又防止动态类泄漏把宿主机内存吃光；
2. **Compressed Class Space（压缩类空间）**：开启 `-XX:+UseCompressedClassPointers`（64 位默认开启）时，类的 `Klass` 元数据单独存放在元空间内一块连续区域，默认上限 1 GiB（`-XX:CompressedClassSpaceSize`），其余方法字节码、常量池元数据在普通 Metaspace 里。

### 3.6 程序计数器与直接内存

- **程序计数器（PC Register）**：每个线程独享，只保存下一条字节码指令偏移量，体积微小且大小恒定，是**唯一不会抛出 `OutOfMemoryError`** 的区域；
- **直接内存（Direct Memory）**：不属于 JVM 规范内的运行时数据区，但 NIO `ByteBuffer.allocateDirect()`、Netty 堆外池、MappedByteBuffer 大量使用它，避免数据在 Java 堆和操作系统内核态之间来回拷贝。它不受 `-Xmx` 限制，受 `-XX:MaxDirectMemorySize`（默认近似等于 `-Xmx`）和物理内存限制。

### 3.7 面试追问与常见坑

- **问：静态变量到底存在方法区还是堆里？**
  - 答：要分版本，也要分清楚“引用”和“对象”。JDK 7 之前静态变量存在永久代；**JDK 7+ 起，类的静态字段跟随着 `java.lang.Class` 镜像对象一起存放在 Java 堆中**，而静态变量指向的实例（如 `static List<Order> list = new ArrayList<>()`）自然也在堆里。元空间里只存字段的元信息描述（名字、类型、修饰符）。
- **问：为什么把 `-Xmx` 设成容器内存的 90% 很容易被杀？**
  - 答：因为 Java 进程真实 RSS = **Java 堆（`-Xmx`）+ 元空间 + 直接内存 + 线程数 × 实际触及的栈页 + JIT CodeCache + GC 自身数据结构（如 G1 RSet/卡表）+ 本地库（glibc/JNI）**。只看 `-Xmx` 不留堆外余量，在容器里极易触发 Linux OOM Killer（退出码 137）。

---

## 4. 对象的创建、内存布局与访问

写下一句 `new Order(1001, 299)` 时，JVM 底层并不是一步到位，而是依次经历类加载检查、内存分配、零值初始化、设置对象头、执行构造器五步。这一章把 64 位 Mark Word 位图、TLAB 并发分配、指针压缩和逃逸分析全部拆开讲透。

### 4.1 对象的创建五步流程与字节码真相

先看 `Order o = new Order(1001, 299);` 编译后的字节码：

```text
0: new           #2    // 1. 类加载检查 + 2. 堆分配内存 + 3. 零值初始化 + 4. 写对象头，压入未初始化引用 u
3: dup                 // 复制栈顶引用 u，因为下一步 invokespecial 会消耗掉一个 u
4: sipush        1001  // 压入参数 1
7: sipush        299   // 压入参数 2
10: invokespecial #3   // 5. 调用构造器 Order.<init>:(II)V，消耗一个 u 和两个参数
13: astore_1           // 把留下的已完成初始化的引用存入局部变量表 1 号槽 o
```

```mermaid
flowchart TD
    new["执行 new 指令"] --> check["1. 类加载检查<br/>检查类是否已加载、解析、初始化"]
    check -->|未加载| load["触发类加载（第 9 章）"]
    load --> alloc
    check -->|已加载| alloc["2. 分配内存<br/>TLAB 优先 / 指针碰撞 / 空闲列表"]
    alloc --> zero["3. 初始化零值<br/>实例字段置 0 / false / null"]
    zero --> head["4. 设置对象头<br/>Mark Word + 类型指针 + 数组长度"]
    head --> init["5. 执行构造器 &lt;init&gt;<br/>按代码初始化字段与构造块"]
    init --> done["对象完整可用"]
```

两个高频工程关联：
1. **为什么双重检查锁（DCL）单例必须加 `volatile`？** 因为 `instance = new Singleton()` 在底层分成了“分配内存并清零（步骤 2~4）”“执行 `<init>` 初始化字段（步骤 5）”“把引用赋值给 `instance`”三步。如果没有 `volatile` 禁止指令重排序，JIT 可能把引用赋值排到 `<init>` 之前，导致另一个线程拿到一个**字段全是 0/null 的半初始化对象**；
2. **为什么父类构造器里绝对不要调用可被子类重写的方法？** 因为执行 `super()` 时，子类字段还停留在步骤 3 的零值状态，但动态分派已经指向子类的重写方法了——子类方法里读到的全是未初始化的 `0` 或 `null`。

### 4.2 多线程并发分配：指针碰撞、空闲列表与 TLAB

#### 分配方式取决于堆是否规整
- **指针碰撞（Bump the Pointer）**：当使用带压缩整理的收集器（Serial、Parallel、G1 单个 Region 内部）时，已用内存和空闲内存严格分界，中间放一个 `top` 指针。分配 $N$ 字节只需把 `top` 往后挪 $N$ 字节即可，速度极快；
- **空闲列表（Free List）**：当使用标记-清除收集器（如 CMS 老年代）时，空闲内存分散成碎片，JVM 必须维护一张链表记录可用块，分配时遍历查找合适大小的空洞并更新链表。

#### 并发安全：TLAB（Thread-Local Allocation Buffer）
如果 100 个业务线程同时在 Eden 区里抢同一个 `top` 指针，哪怕用 CAS 乐观锁也会产生严重的总线缓存行乒乓效应。HotSpot 默认开启 **TLAB**（`-XX:+UseTLAB`）：
- 每个线程在 Eden 区预先向堆领取一小块**私有分配缓冲区**（默认约占 Eden 的 1%，并随线程分配速率动态调整）；
- 线程创建小对象时，直接在自己的 TLAB 里做**无锁指针碰撞**，完全没有线程竞争；
- **TLAB 只是分配隔离，不是访问隔离**：一旦对象被发布到共享集合里，其他线程依然可以正常访问它。

**TLAB 放不下时怎么办？** 取决于剩余空间与 `refill_waste_limit`（允许浪费阈值）的比较。举个简化数值例子（假设某线程 TLAB 可用 128 字节，允许最大浪费 16 字节）：

| 申请大小（已对齐） | 当前 TLAB 剩余 | JVM 决策 | 结束后剩余 | 共享堆申请 |
|---:|---:|---|---:|---:|
| 24 B | 128 B | TLAB 内无锁指针碰撞 | 104 B | 0 |
| 96 B | 104 B | TLAB 内无锁指针碰撞 | 8 B | 0 |
| 24 B | 8 B | 8 B ≤ 16 B（浪费可接受）：**退休旧 TLAB**，CAS 领新 128 B TLAB 再分配 | 104 B | 128 B |
| 120 B | 104 B | 104 B > 16 B（直接丢掉太浪费）：**保留旧 TLAB**，本次 120 B 走慢路径直接 CAS 在 Eden 公共区分配 | 104 B | 120 B |
| 16 B | 104 B | 继续复用保留下来的旧 TLAB | 88 B | 0 |

如果连 Eden 公共区也放不下，才会触发一次 Minor GC。用 `-Xlog:gc+tlab=debug` 可以看到每个线程的 TLAB `refills`、`slow allocs` 和浪费比例。

<!--lab:vm-tlab-->

### 4.3 对象的内存布局与 64 位 Mark Word 位图

在 64 位 HotSpot 虚拟机中，一个对象在堆里由三部分组成：**对象头（Header）+ 实例数据（Instance Data）+ 对齐填充（Padding）**。

#### 64 位 HotSpot Mark Word 完整位布局（核心必考）

对象头中的 **Mark Word** 占 **8 字节（64 bit）**。为了节省内存，HotSpot 把它设计成一个高度复用的位字段——对象处于不同锁状态或 GC 状态时，这 64 bit 存的含义完全不同（以 HotSpot 64 位经典布局为例，从高位 bit 63 到低位 bit 0）：

```text
|<---------------------------- 64 bits (8 Bytes) ---------------------------->|
| 56 bits (高位)                                      | 8 bits (低位)          |

1. 无锁（Normal / Unlocked）：
| unused:25 | identity_hashcode:31 | unused:1 | age:4 | biased_lock:0 | 01    |

2. 偏向锁（Biased，JDK 15 起默认废弃 JEP 374，JDK 18+ 移除逻辑）：
| JavaThread*:54           | epoch:2          | age:4 | biased_lock:1 | 01    |

3. 轻量级锁（Lightweight Locked）：
| ptr_to_lock_record (指向栈帧中 Lock Record 的指针):62                | 00    |

4. 重量级锁（Heavyweight Locked）：
| ptr_to_heavyweight_monitor (指向 ObjectMonitor 的指针):62            | 10    |

5. GC 标记（Marked for GC）：
| (空 / GC 内部转发指针 Forwarding Pointer):62                         | 11    |
```

这张位图直接回答了面试中四道超高频追问：
1. **为什么分代年龄最大值是 15？** 因为 `age` 只占 **4 bit**，无符号最大值就是 $2^4 - 1 = 15$，所以 `-XX:MaxTenuringThreshold` 不能超过 15；
2. **为什么计算过 `identityHashCode` 的对象无法进入偏向锁？** 看第 1 行和第 2 行：`identity_hashcode` 占了 31 bit，一旦调用 `Object.hashCode()`（未重写）或 `System.identityHashCode()` 把哈希值写进 Mark Word，就没有地方再放 54 bit 的偏向线程指针 `JavaThread*` 了；如果对象正处于偏向锁状态又调用了 `identityHashCode`，会直接撤销偏向锁并膨胀为重量级锁（把哈希值转移到 `ObjectMonitor` 里保管）；
3. **轻量级锁/重量级锁期间，原本的哈希码和 GC 年龄去哪了？** 升级轻量级锁时，JVM 会把原 Mark Word 拷贝一份（Displaced Mark Word）存到当前线程栈帧的 `Lock Record` 里；升级重量级锁时存到 `ObjectMonitor` 的 `_header` 字段里，解锁后再写回对象头；
4. **JDK 24/25 的紧凑对象头（Compact Object Headers, JEP 450 / JEP 519）**：为了进一步压榨内存，HotSpot 把压缩后的 Klass Pointer 也塞进了 64 bit 的 Mark Word 里，普通对象头从 12 字节直接压缩到 **8 字节**，小对象密集的微服务可省下 10%~20% 的堆内存。

#### 对象整体结构与字段重排

| 部分 | 组成 | 64 位默认（开启指针压缩） | 64 位关闭指针压缩 | 说明 |
|---|---|---|---|---|
| **对象头** | Mark Word | 8 B | 8 B | 锁状态、哈希码、GC 年龄 |
| | 类型指针（Klass Pointer） | 4 B | 8 B | 指向元空间里的类元数据 `Klass` |
| | 数组长度（仅数组对象） | 4 B | 4 B | 记录数组元素个数 |
| **实例数据** | 父类及本类所有实例字段 | 按字段合计 | 按字段合计 | HotSpot 默认按宽度降序重排：`long/double(8B)` → `int/float(4B)` → `short/char(2B)` → `byte/boolean(1B)` → `reference`，尽量填满对齐空洞 |
| **对齐填充** | Padding | 0~7 B | 0~7 B | 任何对象的总大小必须是 **8 字节的整数倍**（`align(n, 8) = ceil(n / 8) × 8`） |

#### 手算对象大小（64 位 + 默认开启指针压缩）

- `new Object()`：Mark Word (8B) + Klass (4B) + Padding (4B) = **16 B**；
- `class Order { int id; byte[] payload; }`：Mark Word (8B) + Klass (4B) + `int id` (4B，恰好填进原本的 4B 空洞) + `payload` 引用 (4B) + Padding (4B) = **24 B**；
- `new byte[4096]`：Mark Word (8B) + Klass (4B) + Length (4B) + 4096B 数据 = **4112 B**（恰好是 8 的倍数）；
- `new byte[4097]`：16B + 4097B = 4113B → 向上 8 字节对齐 = **4120 B**（多 1 字节多花 8 字节）；
- `new Object[3]`：16B + 3 × 4B = 28B → 向上对齐 = **32 B**（注意：空槽只占引用宽度，不自动创建元素对象）。

用 JDK 自带的 `java.lang.instrument.Instrumentation#getObjectSize(obj)`（或 JOL 工具 `ClassLayout.parseInstance(obj).toPrintable()`）可以直接在本地验证上述数字。

#### 为什么 64 位堆超过 32 GB 时指针压缩（CompressedOops）会失效？

64 位机器原生指针占 8 字节，开启 `-XX:+UseCompressedOops`（默认开启）后，堆中普通对象引用压缩为 4 字节（32 位），不仅省内存，还能让 CPU L1/L2 Cache 装下更多对象引用。
- 32 位整数原本只能表示 $2^{32} = 4\text{ G}$ 个地址；
- 但 HotSpot 强制每个对象按 **8 字节对齐**，意味着合法对象起始地址的二进制**末 3 位恒为 `000`**；
- JVM 存引用时右移 3 位（丢掉末尾 3 个 0），读取时再左移 3 位解码：`address = base + (oop << 3)`。这样 32 位就能寻址 $2^{32} \times 8\text{ B} = 32\text{ GB}$ 的堆空间；
- 一旦 `-Xmx` 超过 ~32 GB（实际临界点略低于 32 GB，受 Zero-based 寻址和操作系统虚拟地址布局影响），压缩指针自动关闭，所有引用瞬间从 4 字节膨胀为 8 字节——**线上经常出现“把 `-Xmx` 从 31 GB 调到 34 GB，可用对象容量反而变小、GC 更频繁”的反直觉现象**。
- 如果确实需要 32~64 GB 堆又想保压缩指针，可以配合 `-XX:ObjectAlignmentInBytes=16` 把对齐粒度提到 16 字节（跨度扩到 64 GB），但代价是小对象的对齐填充浪费会增大（比如 24 B 对象膨胀为 32 B），需要实测权衡。

<!--lab:vm-layout-->

### 4.4 对象的访问定位

Java 栈帧里的引用变量 `o` 如何定位到堆里的对象实例？JVM 规范没有写死实现，主流有两种方案：

| 访问方式 | 指针路径 | 优点 | 缺点 |
|---|---|---|---|
| **句柄池（Handle）** | 栈引用 → 句柄池（含实例数据指针 + 类型数据指针） → 堆对象 & 元空间 | GC 移动对象时只需修改句柄里的实例指针，栈引用不用改 | 每次访问多一次间接寻址；句柄池本身占额外内存 |
| **直接指针（Direct Pointer）** | 栈引用 → 堆对象（对象头内含 Klass Pointer 指向元空间） | **访问速度快**，少一次指针跳转（**HotSpot 默认采用**） | GC 移动对象时，必须通过转发表或屏障更新所有指向该对象的引用 |

<!--lab:vm-handles-->

### 4.5 逃逸分析：标量替换与锁消除

很多同学以为“只要写了 `new`，对象就一定在堆上分配”。在 HotSpot C2 编译器优化后，这并不一定成立。

JIT 编译热点方法时会做**逃逸分析（Escape Analysis）**，判断对象的作用域：
- **不逃逸（NoEscape）**：对象只在当前方法内部创建和使用，既没有被 `return` 出去，也没有赋值给静态字段或外部对象的成员变量，更没有传给外部未知方法；
- **方法逃逸（ArgEscape）**：对象作为参数传给别的方法（如果被调方法被内联了，仍可能降级为不逃逸）；
- **线程逃逸（GlobalEscape）**：对象被其他线程可见（如存入静态变量、实例字段或跨线程队列）。

针对**不逃逸**的对象，C2 会做两项威力巨大的优化：
1. **标量替换（Scalar Replacement，主力优化）**：Java 中的基本类型和引用叫**标量**（不可再分），对象叫**聚合量**。如果对象不逃逸，C2 直接把对象拆散成它的几个基本类型字段，放进 CPU 寄存器或当前栈帧的局部变量槽里，**根本不在堆上分配对象，也没有对象头开销，更不会触发 GC**！（注：HotSpot 靠标量替换实现免堆分配，并没有真正意义上的“完整对象栈上分配”。）
2. **锁消除（Lock Elimination）**：如果对象只在单线程内使用，不可能被其他线程竞争，C2 会直接把同步锁去掉（例如方法内部局部创建并使用的 `StringBuffer.append()`）。

#### 用一段真实代码验证逃逸分析与标量替换

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public class EscapeAnalysisDemo {
    static class Point {
        final int x, y;
        Point(int x, int y) { this.x = x; this.y = y; }
    }

    static volatile Point escaped; // 全局静态字段，用于强制制造线程逃逸

    // 场景 1：Point 不逃逸，C2 会将其标量替换为局部变量 x 和 y，堆分配为 0
    static int noEscape(int i) {
        Point p = new Point(i, i + 1);
        return p.x + p.y;
    }

    // 场景 2：Point 赋值给静态字段，发生线程逃逸，必须在堆上真实分配
    static int withEscape(int i) {
        Point p = new Point(i, i + 1);
        escaped = p;
        return p.x + p.y;
    }

    static long runBatch(boolean escape, int count) {
        long sum = 0;
        for (int i = 0; i < count; i++) {
            sum += escape ? withEscape(i) : noEscape(i);
        }
        return sum;
    }

    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getPlatformMXBean(ThreadMXBean.class);
        long tid = Thread.currentThread().getId();

        // 充分预热，触发 C2 分层编译与内联
        for (int i = 0; i < 20; i++) {
            runBatch(i % 2 == 0, 100_000);
        }

        for (boolean escape : new boolean[]{false, true}) {
            long before = bean.getThreadAllocatedBytes(tid);
            long sum = runBatch(escape, 1_000_000);
            long allocated = bean.getThreadAllocatedBytes(tid) - before;
            System.out.printf("escape=%-5s sum=%d allocated=%d bytes%n", escape, sum, allocated);
        }
    }
}
```

用下面两组命令对比运行（`Point` 在 64 位压缩指针下占 24 字节：8B Mark Word + 4B Klass + 4B `x` + 4B `y` + 4B Padding）：

```bash
javac --release 17 EscapeAnalysisDemo.java
# 默认开启逃逸分析（-XX:+DoEscapeAnalysis -XX:+EliminateAllocations）
java -Xmx128m -Xbatch EscapeAnalysisDemo
# 预期输出：
# escape=false sum=1000000000000 allocated=0 bytes
# escape=true  sum=1000000000000 allocated=24000000 bytes

# 手动关闭逃逸分析再跑一次
java -Xmx128m -Xbatch -XX:-DoEscapeAnalysis EscapeAnalysisDemo
# 预期输出：
# escape=false sum=1000000000000 allocated=24000000 bytes
# escape=true  sum=1000000000000 allocated=24000000 bytes
```

**为什么业务代码里很多“看似局部”的对象没有被标量替换？**
HotSpot C2 的经典逃逸分析是**流不敏感（flow-insensitive）**的：只要方法里有一条极少走到的 `if (debug) logList.add(p)` 分支让 `p` 逃逸，或者方法太大没能内联、或者对象是超过 64 个元素的大数组（`-XX:EliminateAllocationArraySizeLimit=64`），C2 就会放弃标量替换，老老实实回堆分配。

### 4.6 面试追问与常见坑

- **问：`Object o = new Object()` 在 64 位 JVM 里到底占多少字节？**
  - 答：默认开启压缩类指针时：8B Mark Word + 4B Klass Pointer + 4B 对齐填充 = **16 字节**；关闭压缩类指针（`-XX:-UseCompressedClassPointers`）时：8B Mark Word + 8B Klass Pointer = **16 字节**（刚好对齐无需填充）。别忘了如果是问“这行代码一共占多少”，栈帧局部变量表里引用 `o` 还占 1 个槽。
- **问：标量替换后对象没在堆上创建，那如果运行中突然触发反优化（Deoptimization），解释器需要这个对象怎么办？**
  - 答：C2 编译时会在安全点元数据里记录标量替换的映射关系；一旦发生反优化退回解释执行，JVM 会在 `Deoptimization::realloc_objects` 里把这些寄存器/栈槽里的标量字段**重新在堆上物化（Re-materialize）**成真正的对象，保证 Java 语义完全一致。

---

## 5. 垃圾回收基础：哪些对象需要回收

垃圾回收的第一步，是准确且安全地回答“堆里哪些对象已经死了”。这一章讲清可达性分析、GC Roots、OopMap 与安全点、Java 四种引用及 `ThreadLocal` 泄漏原理。

### 5.1 引用计数 vs 可达性分析

| 判定算法 | 核心原理 | 优点 | 致命缺陷 / 代价 |
|---|---|---|---|
| **引用计数法** | 对象头维护引用计数器，多一个引用 +1，失效 -1，为 0 立即回收 | 实现简单、即时回收、无全局停顿 | **无法解决循环引用**（A 引 B、B 引 A，外部已无任何路径但计数仍为 1）；并发修改计数器有额外同步开销，主流 JVM 不采用 |
| **可达性分析** | 从一组称为 **GC Roots** 的根对象出发沿引用链向下遍历，能到达的存活，不可达的判定可回收 | **HotSpot 采用**；天然免疫任何循环引用 | 遍历起点和一致性维护需要 STW 或读写屏障配合 |

**哪些对象可以作为 GC Roots？**（记住“必然活着、作为程序执行入口”的五类对象）：
1. **虚拟机栈**（栈帧局部变量表）中引用的对象：当前所有正在执行的方法的参数、局部变量；
2. **方法区中类静态变量**引用的对象（`static` 字段）；
3. **方法区中常量**引用的对象（如字符串常量池里的引用）；
4. **本地方法栈中 JNI**（Native 方法）引用的对象；
5. **JVM 内部引用**：活跃的 `Thread` 对象、被 `synchronized` 持有的锁对象、系统类加载器、常驻异常对象（如 `NullPointerException`、`OutOfMemoryError`）。

**容易忽略的边界**：并不是所有 `static` 字段都永远不会回收！如果一个自定义类加载器（如热部署插件加载器）本身失去外部引用，它加载的 `Class` 对象和里面的 `static` 集合即使内部互相引用，整体也与根断开，依然可以被卸载回收。

<!--lab:vm-roots-->

#### 支配树直觉：为什么“切断一个引用”未必释放全部内存

排查泄漏时经常遇到多条强路径指向同一批大对象的情况：

```text
GC Root -> 审计列表 A -> 订单 T1 -> 4 KB 详情 D1
        -> 审计列表 A -> 订单 T2 -> 4 KB 详情 D2
GC Root -> 重试队列 B -> 订单 T2
```

- 订单 `T1` 和 `D1` 的所有根路径都必须经过 `A`，所以我们说 **`A` 支配（Dominate）`T1` 和 `D1`**——只要清空 `A`，`T1` 和 `D1` 立刻就能被回收；
- 订单 `T2` 和 `D2` 同时被 `A` 和 `B` 持有，绕开 `A` 还能从 `B` 走到 `T2`，所以 `A` **不支配** `T2`。单独清空 `A` 根本释放不了 `T2` 和 `D2`，必须把 `A` 和 `B` 两条强边同时切断。这就是第 11 章用 MAT 看 **Dominator Tree（支配树）** 和 **Retained Heap（保留堆）** 的数学基础。

### 5.2 精确式 GC：OopMap、安全点与安全区域

可达性分析必须在逻辑上的**一致性快照**里进行：如果用户线程一边修改对象引用，GC 线程一边扫描，就可能把活对象误判成垃圾或把整数误当成指针去改写。因此枚举根节点时需要暂停用户线程，即 **STW（Stop The World）**。

#### 1. OopMap：让 GC 不用盲扫整个栈
线程栈里既有对象引用（`reference`），又有普通整数（`int`/`long`）。如果某整数恰好等于堆里某个地址，误当引用去移动对象就会直接破坏业务数据。HotSpot 是**精确式 GC（Exact GC）**：
- JIT 编译机器码时，会在特定指令位置生成一张 **OopMap（Ordinary Object Pointer Map）**，精确记录当前栈帧哪些偏移量、哪些 CPU 寄存器里存着对象引用；
- GC 枚举根节点时直接查 OopMap，毫秒级拿到全部根引用，完全不需要逐槽扫描整个线程栈。

#### 2. 安全点（Safepoint）：线程在哪里停下来
JVM 不可能为每条机器指令都生成 OopMap（元数据会爆炸），只在能防止线程“长时间执行不停顿”的关键位置插入安全点轮询（Safepoint Poll）：
- **方法调用结束 / 方法返回前**；
- **循环回跳（Loop Back-edge）处**；
- **异常跳转处**。

HotSpot 采用**主动式中断**：GC 需要 STW 时，在内存中设置一个全局轮询页不可读（或轮询标志位）；各业务线程运行到最近的安全点时主动检测该标志，发现被置位就自行挂起，等待所有线程到达安全点后，VM 线程才开始执行 GC。

```mermaid
sequenceDiagram
    participant VM as VM Thread
    participant T1 as 业务线程 1
    participant T2 as 业务线程 2（长循环）
    VM->>VM: 发起 Safepoint 请求（设轮询标志）
    T1-->>VM: 很快到达安全点并挂起
    Note over T1,T2: T1 已停，但必须干等 T2（Reaching safepoint / TTSP）
    T2->>T2: 跑完当前循环块，到达安全点轮询
    T2-->>VM: 挂起，全员到达！
    VM->>VM: 执行 GC 暂停工作（At safepoint）
    VM-->>T1: 恢复运行
    VM-->>T2: 恢复运行
```

**线上经典坑：可数循环导致的超长 TTSP（Time To SafePoint）**
HotSpot C2 为了性能，默认认为用 `int` 做循环变量且步长为常量的循环（Counted Loop，如 `for (int i = 0; i < 100_000_000; i++)`）很快就能跑完，**默认不在循环体内插安全点**！如果循环体很重或次数极大，该线程会拖着全进程几十个已经停下来的线程一起干等几百毫秒甚至几秒——在 `-Xlog:safepoint` 日志里表现为 **`Reaching safepoint` 极长，但 `At safepoint`（真正 GC 耗时）极短**。解法：把循环变量改成 `long`（不可数循环会插安全点），或加上 `-XX:+UseCountedLoopSafepoints`（JDK 10+ 引入的 Loop Strip Mining 已默认缓解了大部分场景）。

#### 3. 安全区域（Safe Region）
如果线程正处于 `Thread.sleep()`、`LockSupport.park()` 或阻塞在 Socket I/O 上，根本跑不到安全点指令怎么办？线程进入这类阻塞态时，会标记自己进入**安全区域**（期间它的引用关系不可能变化），GC 发起时直接忽略它；当它被唤醒准备离开安全区域时，先检查 GC 是否正在进行，如果还在进行就等 GC 结束后再恢复执行。

### 5.3 Java 的四种引用与 `ReferenceQueue`

`java.lang.ref` 包提供了四种强度递减的引用，让程序在“必须留住”和“内存紧张时可丢弃”之间做精细控制：

| 引用类型 | 回收时机 | `get()` 行为 | 典型工程用途 |
|---|---|---|---|
| **强引用（Strong）** | 只要强可达，宁可 OOM 也不回收 | 正常返回对象 | 日常 `Object o = new Object()` |
| **软引用（SoftReference）** | 内存不足（即将 OOM 前）才会被清除 | 未清除前返回对象，清除后返回 `null` | 内存敏感的本地缓存（注意抖动风险） |
| **弱引用（WeakReference）** | **下一次 GC 扫描到它时必定清除**（无论内存是否充足） | 未清除前返回对象，清除后返回 `null` | `ThreadLocalMap` 的 key、`WeakHashMap`、元数据映射 |
| **虚引用（PhantomReference）** | 随时可能被回收，**完全不影响对象寿命** | **`get()` 永远返回 `null`** | 必须配合 `ReferenceQueue`，在对象被回收时收到通知，执行堆外资源释放（如 `DirectByteBuffer` 的 `Cleaner`） |

一句话口诀：**强不死，软不够才死，弱见 GC 必死，虚死了才通知。**

#### 软/弱引用的两个真实工程细节

1. **读取软/弱引用必须先赋给局部强引用**：
   ```java
   byte[] data = softRef.get(); // 先用局部变量强引用接住
   if (data != null) {
       process(data);           // 安全使用
   }
   // 错误写法：if (softRef.get() != null) { process(softRef.get()); }
   // 两次 get() 之间可能刚好发生 GC，第二次 get() 抛出 NullPointerException！
   ```
2. **用 `ReferenceQueue` 清理弱缓存索引时的竞态坑**：
   如果用 `ConcurrentHashMap<String, WeakValue>` 做缓存，旧值被 GC 回收后包装对象进入 `ReferenceQueue`，后台清理线程从队列取出通知去删 map 里的键。如果此时业务线程已经给同一个 key 写入了新值，清理线程直接调 `map.remove(key)` 会把**刚写入的新值误删**！正确做法是使用条件原子移除：**`map.remove(notice.key, notice)`**，只有当前映射值仍是那个旧的 `WeakReference` 实例时才删除。

<!--lab:vm-refs-->

### 5.4 `ThreadLocal` 弱键泄漏与 `WeakHashMap` 陷阱

很多同学以为“既然 `ThreadLocalMap` 的 key 是弱引用，请求结束就一定自动回收不会泄漏”，这是面试里最常被追问的坑。画出线程池里一条长寿命工作线程的引用链：

```text
Thread (核心线程长期存活)
  └── threadLocals (ThreadLocalMap)
        └── table[] (Entry 数组)
              └── Entry (extends WeakReference<ThreadLocal<?>>)
                    ├── referent ──(弱引用)──> ThreadLocal 实例
                    └── value    ──(强引用)──> 业务大对象（如 2 MB 上下文）
```

这里有两层风险：
1. **如果 `ThreadLocal` 是 `static final` 常量**：只要类没卸载，key 本身被静态字段强引用着，弱引用根本不会断！如果不调用 `remove()`，不仅内存不释放，下一个复用该线程的请求还会读到上一个用户的脏数据（串单事故）；
2. **如果 `ThreadLocal` 是局部临时创建后丢弃的**：下一次 GC 会把 `Entry` 的弱引用 key 清为 `null`，但 `Entry.value` 依然被 `Thread -> ThreadLocalMap -> Entry` 这条**强引用链**死死拉住！虽然 `ThreadLocalMap` 在后续 `get()`/`set()`/`remove()` 时会顺带调用 `expungeStaleEntry()` 清理 `key == null` 的脏槽，但如果该线程一直空闲或只读别的 key，这块内存就会长期泄漏。

**铁律**：使用 `ThreadLocal` 务必配合 `try { ... } finally { local.remove(); }`。类似地，使用 `WeakHashMap` 时也要防止 **value 反向强引用 key**，否则 key 经 value 变成强可达，永远无法被回收。

### 5.5 外部资源清理：为什么彻底告别 `finalize()`

文件描述符、Socket、堆外内存等本地资源，在 Java 堆里往往只对应一个几十字节的包装对象。即使本地句柄快耗尽了，Java 堆还很空，GC 根本不会触发。
- **`Object.finalize()`**：JDK 9 弃用、JDK 18 正式标记为计划移除（JEP 421）。它在低优先级的单线程 `Finalizer` 线程中执行，时机不可控、容易阻塞整个队列、甚至能在 `finalize()` 里把 `this` 重新赋给静态变量让对象“复活”；
- **正确姿势**：业务代码一律实现 `AutoCloseable` 并用 **`try-with-resources`** 确定性释放；底层框架兜底清理使用 JDK 9 引入的 **`java.lang.ref.Cleaner`**（基于 `PhantomReference`），且传给 `Cleaner` 的清理动作必须是**独立静态类**，绝不能捕获外层 `this`（否则清理动作自己强引用了目标对象，目标永远不可达不了）。

### 5.6 面试追问与常见坑

- **问：软引用真的非要等到 OOM 前一瞬间才清理吗？**
  - 答：不是。HotSpot 用 `-XX:SoftRefLRUPolicyMSPerMB`（默认 `1000` ms/MB）结合当前堆空闲 MB 数和软引用上次访问时间来计算存活窗口。另外，内存吃紧时大批软引用集中失效容易把流量瞬间打穿到数据库（缓存雪崩），线上高并发本地缓存优先用 Caffeine 等带明确容量上限和 LRU/W-TinyLFU 淘汰策略的组件。
- **问：调用 `System.gc()` 会立刻同步完成垃圾回收吗？**
  - 答：不一定。它只是向 JVM 发出一次建议（且生产通常会配 `-XX:+DisableExplicitGC` 直接禁用它，但要注意这会影响旧版 NIO 直接内存依赖 `System.gc()` 触发清理的路径）。

---

## 6. 垃圾回收算法与分代收集

三大基础算法（标记-清除、标记-复制、标记-整理）和并发标记的“三色标记”是所有现代垃圾收集器的底层积木。把这章吃透，第 7 章看 CMS、G1、ZGC、Shenandoah 就是降维打击。

### 6.1 三种基础 GC 算法与代价模型

假设一段 16 格内存里，`A`、`B`、`C` 存活，`X`、`Y`、`Z` 已死：

```text
下标    0 1 2 3 4 5 6 7 8 9 a b c d e f
回收前  A A X X B B B Y Y C C Z Z Z Z .
清除后  A A . . B B B . . C C . . . . .   <-- 空闲 9 格，但最大连续块仅 5 格（外部碎片）
整理后  A A B B B C C . . . . . . . . .   <-- 空闲 9 格完全连续，分配只需指针碰撞
```

| 算法 | 核心步骤 | 优点 | 缺点 | 适用场景 |
|---|---|---|---|---|
| **标记-清除（Mark-Sweep）** | 标记存活对象 → 将未标记区间归还空闲链表 | 实现简单、不移动对象、无需修正引用 | 产生大量**外部碎片**，导致大对象分配失败提前触发 GC；分配需遍历空闲链表 | CMS 老年代 |
| **标记-复制（Mark-Copy）** | 将存活对象复制到另一块干净空闲区 → 整块清空原区 | **无碎片**、分配只需指针碰撞；耗时为 $O(\text{存活对象数})$ | 需预留额外空闲区（空间利用率低）；存活率高时复制成本爆炸 | 新生代（Eden + S0/S1）、G1 Region 间疏散 |
| **标记-整理（Mark-Compact）** | 标记存活对象 → 全部向一端滑动紧凑 → 修正所有引用并清理边界外空间 | **无碎片**且内存利用率 100% | 移动对象并更新全堆/栈引用，STW 停顿较长 | 老年代（Serial Old / Parallel Old / G1 Full GC） |

<!--lab:vm-holes-->

<!--lab:vm-compact-->

#### 深入一步：Cheney 广度优先复制算法是怎么工作的？

复制算法不仅要把对象搬走，还要保证“原来指向旧地址的引用全部改成新地址”，并且遇到循环引用（A 指 B，B 指 A）时不能死循环。经典实现是 **Cheney BFS 算法**，在目标空闲区维护两个指针：
- **`free`**：下一个可放置副本的空闲位置；
- **`scan`**：第一个尚未扫描内部引用字段的副本位置。

假设根 `R1 -> A`（大小 2，引用 B、C），`R2 -> B`（大小 3，引用 A），`C`（大小 2，无引用）：
1. 处理根 `R1`：复制 `A` 到目标区偏移 `0`，在旧 `A` 的对象头写上**转发指针（Forwarding Pointer：`oldA -> 0`）**，改写 `R1 = 0`，`free` 推进到 `2`；
2. 处理根 `R2`：复制 `B` 到偏移 `2`，写转发指针 `oldB -> 2`，改写 `R2 = 2`，`free` 推进到 `5`；
3. 扫描 `scan=0`（即新 `A` 的字段）：发现引用的 `B` 已有转发指针 `2`，直接改字段为 `2`（不重复复制）；发现 `C` 未复制，把 `C` 复制到偏移 `5`，写转发指针 `oldC -> 5`，`free` 推进到 `7`，`scan` 推进到 `2`；
4. 扫描 `scan=2`（新 `B`）：回边指向 `A`，查转发指针改为 `0`，`scan` 推进到 `5`；
5. 扫描 `scan=5`（新 `C`）：无引用字段，`scan` 推进到 `7`。此时 **`scan == free`**，复制彻底完成！

<!--lab:vm-copy-->

### 6.2 分代收集与跨代引用：卡表（Card Table）与记忆集（RSet）

分代收集建立在两条统计规律之上：
- **弱分代假说**：绝大多数对象都是朝生夕灭的（90%~98% 的对象活不过第一次 Minor GC）；
- **强分代假说**：熬过越多次 GC 的对象，越难消亡。

据此，新生代存活极少，用**标记-复制**（只搬那 2%~10%）最划算；老年代存活率高，用**标记-整理**或**并发标记-清除/分区复制**更合适。

```mermaid
flowchart LR
    subgraph 新生代["新生代（标记-复制）"]
        E["Eden（约 80%）"] --> S0["Survivor 0（约 10%）"]
        S0 <--> S1["Survivor 1（约 10%）"]
    end
    S1 -->|达龄 / 动态年龄晋升| O["老年代 Old"]
    E -->|大对象直接进入| O
```

#### 核心难题：跨代引用怎么避免全堆扫描？
Minor GC 只回收新生代，但如果老年代的某个全局 `HashMap` 里刚刚塞进了一个新生代对象 `Y`，Minor GC 时如果不把这条老年代引用当成根，`Y` 就会被误删！可如果每次 Minor GC 都把整个 10 GB 的老年代扫一遍，分代收集就失去了意义。

**解法：记忆集（Remembered Set）+ 卡表（Card Table）+ 写后屏障（Post-Write Barrier）**
1. **卡表结构**：HotSpot 把整个堆按 **512 字节**划分成一个个**卡页（Card Page）**，在堆外维护一个字节数组 `byte[] card_table`（1 字节对应 512 字节堆内存，仅占堆容量的 1/512，即 1 GB 堆只需 2 MB 卡表）；
2. **卡号计算**：任意堆地址 `addr` 对应的卡表下标只需一次右移：**`card_index = addr >> 9`**（因为 $2^9 = 512$）；
3. **写后屏障（Post-Write Barrier）**：JIT 编译引用赋值指令（如 `oldObj.field = youngObj`）时，在赋值后自动插入几条机器指令：判断如果属于跨代（老→新）引用，就把被写字段所在卡页对应的卡表字节标记为 **`Dirty`（值为 0）**；
4. **Minor GC 扫描**：只需遍历卡表，找出所有标脏的卡页，把这些 512 字节卡页里的对象作为额外 GC Roots 加入扫描，彻底免除了扫描整个老年代的开销。

**一个隐藏的性能细节（伪共享 False Sharing）**：
现代 CPU 缓存行是 **64 字节**，而卡表 1 字节对应 512 字节堆内存，所以 **1 个 64 字节的卡表缓存行覆盖了整整 32 KB 的堆内存**！高并发下如果多个线程同时修改这 32 KB 内不同老年代对象的引用，就会反复写同一个卡表缓存行导致严重的缓存行乒乓。HotSpot 提供 `-XX:+UseCondCardMark`（条件卡标记）：写屏障先读卡表字节，如果已经是脏的就不再执行写操作，以多一次读换取减少高并发写冲突。

<!--lab:vm-cards-->

### 6.3 并发标记：三色标记与漏标推演（SATB vs 增量更新）

为了避免标记阶段超长 STW，CMS、G1、ZGC 都把可达性遍历放到**并发标记**阶段，让 GC 线程和业务线程（赋值器 Mutator）同时跑。业界用**三色标记（Tri-color Marking）**抽象这一过程：

- **白色**：尚未被 GC 访问到（标记结束仍为白色 = 垃圾，会被回收）；
- **灰色**：对象自身已被访问，但它内部的引用字段还没全部扫描完（正躺在工作队列里）；
- **黑色**：对象自身和它直接引用的所有子对象都已扫描完毕（确定存活，不会再回头重扫）。

<!--lab:vm-colors-->

#### 并发标记的两类偏差
1. **多标（浮动垃圾 Floating Garbage）**：对象已经标灰/标黑了，随后业务线程把它的引用断开了。本轮它不会被回收，成了“浮动垃圾”——**安全无害**，只是稍微多占一点内存，留到下一轮 GC 清理即可；
2. **漏标（致命 Bug）**：存活对象在标记结束时仍是白色，被 GC 错误回收，直接导致程序读到悬空指针或崩溃！

#### 手把手推演：`A -> B -> C` 漏标现场

设想堆里有四个对象：`A`、`B`、`C`、`D`。初始引用关系为 `B.ref = C`，`C.ref = D`（`C` 后面还挂着对象 `D`）。并发标记进行到中途：

```text
时刻 t0（初始态）：
  [黑 A] (已扫完，A.ref = null)
  [灰 B] (待扫描，B.ref = C) ──> [白 C] ──> [白 D]

时刻 t1（业务线程执行 A.ref = C）：
  [黑 A] ──(新引用)──> [白 C] ──> [白 D]
  [灰 B] ───────────> [白 C]
  注意：此时因为 A 已经是黑色，GC 不会回头再扫描 A！

时刻 t2（业务线程执行 B.ref = null）：
  [黑 A] ───────────> [白 C] ──> [白 D]
  [灰 B] (B.ref = null，断开了通往 C 的路径！)

时刻 t3（GC 线程扫描 B）：
  GC 扫描完 B，发现 B 没有任何引用，把 B 标黑。
  灰色队列清空，并发标记结束！
  最终结果：C 和 D 依然被活对象 A 强引用着，却都是白色 —— 致命漏标！
```

从上面的推演可以一眼看出，**漏标发生必须同时满足以下两个充要条件**（Wilson 定理，面试必背）：
1. **条件一**：赋值器插入了一条或多条从**黑色对象指向白色对象**的新引用（`t1: A.ref = C`）；
2. **条件二**：赋值器删除了全部从**灰色对象直接或间接指向该白色对象**的引用（`t2: B.ref = null`）。

只要用写屏障**破坏其中任意一个条件**，就能从数学上彻底杜绝漏标！两大主流方案正好分别拦截条件一和条件二：

#### 方案一：增量更新（Incremental Update）—— CMS 采用，破坏条件一
- **拦截点**：在 `t1` 执行 `A.ref = C` 时，**写后屏障（Post-Write Barrier）**检测到是“黑对象指向白对象”的新引用，立刻把黑对象 `A` 记录进增量更新队列（逻辑上把 **`A` 重新变灰**）；
- **Remark 阶段修复**：重新标记（短 STW）时，以 `A` 为根**重新深度扫描 `A` 的所有引用字段**，于是顺着 `A.ref` 发现 `C`，再顺着 `C.ref` 发现 `D`，把 `C` 和 `D` 全部标黑，挽救成功！
- **代价**：Remark 阶段必须重扫被重新变灰的黑色对象（如果 `A` 是一个包含 10 万个槽的 `Object[]`，重扫耗时不可控，容易拖长 Remark STW）。

#### 方案二：原始快照（SATB, Snapshot-At-The-Beginning）—— G1 / 分代 ZGC 采用，破坏条件二
- **拦截点**：在 `t2` 执行 `B.ref = null`（覆盖旧引用）**之前**，**写前屏障（Pre-Write Barrier）**先把旧值 `C` 读出来，压入线程本地的 **SATB 缓冲区**，然后再把 `B.ref` 改成 `null`；
  ```text
  // SATB 写前屏障伪代码（HotSpot G1BarrierSet::write_ref_field_pre）
  void pre_write_barrier(oop* field) {
      if (gc_marking_active) {
          oop old_val = *field;          // 1. 覆盖前先取出旧值 C
          if (old_val != NULL) {
              satb_queue.enqueue(old_val); // 2. 把 C 记入 SATB 队列，保证旧图快照不断裂
          }
      }
  }
  ```
- **Remark 阶段修复**：重新标记（短 STW）时，只需要排空各线程的 SATB 队列，把里面的旧值 `C` 标灰并向下追踪（发现 `D`），**完全不需要回头重扫黑色对象 `A`**！
- **并发期间新分配的对象怎么办？** 它们在并发标记开始时的“原始快照”里根本不存在。G1 为每个 Region 维护一个指针 **TAMS（Top At Mark Start）**，记录并发标记开始时的分配位置；并发期间在 TAMS 之上新分配的对象**默认全部隐式视为存活（直接算黑色）**，不参与本轮回收。
- **代价**：如果 `t2` 之后业务线程又把 `A.ref = null` 断开了，`C` 和 `D` 其实已经真死了，但因为 SATB 队列里记下了 `C`，本轮它们依然会被保留下来成为**浮动垃圾**。

| 对比维度 | 增量更新（Incremental Update） | 原始快照（SATB） |
|---|---|---|
| **破坏的条件** | 条件 1（新增黑 → 白） | 条件 2（删除灰 → 白） |
| **写屏障类型** | 写后屏障（记录新增引用） | **写前屏障**（覆盖前记录**旧引用**） |
| **Remark 阶段工作** | 把变灰的黑对象重新深度扫描 | 排空 SATB 队列，扫描旧值及其子图 |
| **STW 可控性** | 较差（重扫大对象/大数组耗时不可控） | **极佳**（契合 G1 可预测停顿目标） |
| **浮动垃圾** | 较少 | 略多（本轮快照里原本活、中途死的对象留到下轮） |
| **代表收集器** | CMS | G1、Shenandoah、分代 ZGC |

<!--lab:vm-satb-->

### 6.4 面试追问与常见坑

- **问：Minor GC、Major GC、Mixed GC、Full GC 到底怎么区分？**
  - **Minor GC / Young GC**：只收集新生代（Eden + Survivor）；
  - **Major GC / Old GC**：只收集老年代（严格说只有 CMS 存在单独的 Old GC，日常口语常与 Full GC 混用，面试时主动澄清更显专业）；
  - **Mixed GC**：G1 特有，同时收集**整个新生代 + 部分垃圾比例最高的老年代 Region**；
  - **Full GC**：收集**整个 Java 堆 + 方法区（元空间）**，停顿最长，线上必须严防。
- **问：如果 `A` 和 `B` 都在同一个 Region 里，写后屏障（卡表）能替代 SATB 解决漏标吗？**
  - 答：绝对不能！卡表/记忆集只记录**跨代或跨 Region** 的引用，同 Region 内的赋值根本不触发跨区脏卡；而且卡表解决的是“局部回收找不到外部入口”，SATB 解决的是“并发标记漏标”，两个屏障职责完全不同（G1 的一次引用赋值可以同时触发写前 SATB 屏障和写后跨区脏卡屏障）。

---

## 7. 垃圾收集器：Serial 到 ZGC

垃圾收集器是第 6 章算法的工程落地。面试不仅要会背收集器表格，更要讲清 **G1 的 RSet 与 Mixed GC 完整流程**、**ZGC 的 6 阶段与着色指针/读屏障自愈**、**JDK 21 分代 ZGC 为什么取消了多重映射**，以及 **Shenandoah 的 LRB**。

### 7.1 经典收集器演进全景

| 收集器 | 作用区域 | 核心算法 | 线程模型 | 定位与版本状态 |
|---|---|---|---|---|
| **Serial / Serial Old** | 新生代 / 老年代 | 复制 / 整理 | 单线程 STW | 内存开销极小，适合单核/几百 MB 小堆微容器 |
| **ParNew** | 新生代 | 复制 | 多线程 STW | Serial 多线程版，曾专配 CMS（JDK 14 随 CMS 移除） |
| **Parallel Scavenge + Parallel Old** | 新生代 + 老年代 | 复制 + 整理 | 多线程 STW | **JDK 8 默认**；吞吐量优先，无并发屏障开销，适合批处理/离线计算 |
| **CMS** | 老年代 | 标记-清除 | 并发 + 短 STW | 低停顿先驱；有碎片与并发失败硬伤，**JDK 9 弃用、JDK 14 移除（JEP 363）** |
| **G1** | 整堆（Region） | 局部复制 + 整体整理 | 并发标记 + 并行疏散 | **JDK 9+（含 JDK 17/21）默认**；可预测停顿，服务端通用主力 |
| **ZGC** | 整堆（Page） | 并发整理（着色指针+读屏障） | 几乎全程并发 | JDK 15 正式（JEP 377）；**JDK 21 引入分代 ZGC（JEP 439）**，亚毫秒停顿，停顿与堆大小解耦 |
| **Shenandoah** | 整堆（Region） | 并发整理（LRB 读屏障） | 几乎全程并发 | JDK 15 正式（JEP 379）；OpenJDK 低延迟收集器，支持指针压缩与 32 位 |

**并行回收的一个工程常识**：多线程并行回收（Parallel / G1 Object Copy）的墙钟停顿时间**不是“总工作量 ÷ 线程数”**，而是受限于**最慢那个 Worker 线程的关键路径**。比如 4 个 Worker 分别耗时 `2ms、2ms、2ms、9ms`，虽然平均仅 `3.75ms`，但全进程依然要停 `9ms`（典型原因是单个超大对象数组无法拆分给多个 Worker，或宿主机 CPU 限流导致某个线程被调度挂起）。

<!--lab:vm-workers-->

### 7.2 CMS 的四阶段与三大硬伤（历史高频对比题）

虽然 CMS 已在 JDK 14 移除，但面试极爱拿它和 G1 做架构对比：

```mermaid
flowchart LR
    A["1. 初始标记（短 STW）<br/>仅标记 GC Roots 直接关联的对象"] --> B["2. 并发标记<br/>从根向下遍历对象图，与业务并发"]
    B --> C["3. 重新标记（短 STW）<br/>用增量更新修正并发期间变动"]
    C --> D["4. 并发清除<br/>原地清理死对象，不移动活对象"]
```

CMS 最终被淘汰的三大结构性硬伤：
1. **内存碎片**：基于标记-清除，老年代空洞越来越多，总空闲足够却放不下一个连续大对象，被迫触发长时间 Full GC 压缩整理；
2. **并发模式失败（Concurrent Mode Failure）**：并发清除期间业务线程还在不停把对象晋升到老年代，如果老年代预留空间（`-XX:CMSInitiatingOccupancyFraction`）不够用，CMS 直接失败，**退化为单线程 Serial Old 执行超长 Full GC**（几秒到几十秒的线上雪崩）；
3. **CPU 敏感与浮动垃圾**：并发阶段默认吃掉 `(CPU核数 + 3) / 4` 的核心；且并发期间产生的浮动垃圾只能留到下次回收。

### 7.3 G1（Garbage First）：JDK 9+ 默认收集器深度剖析

G1 彻底打破了传统连续分代的物理边界，把整个堆划分为约 **2048 个大小相等的 Region**（每个 Region 大小必须是 1 MB ~ 32 MB 之间的 2 的幂次，可用 `-XX:G1HeapRegionSize` 指定）。每个 Region 动态扮演四种角色之一：**Eden、Survivor、Old、Humongous（存放大小 > 半个 Region 的巨型对象）**。

#### 1. G1 的 RSet（Remembered Set）：“Points-Into” 结构与卡表协作
G1 每次回收只挑一部分 Region 组成**回收集（Collection Set, CSet）**，而不是扫整个堆。为了快速找到“堆里其他 Region 谁指向了当前 Region”，每个 Region 都维护自己的 **RSet**。

- **Points-Into（谁指向我）设计**：与传统卡表“我指向谁（Points-Out）”不同，Region `Y` 的 RSet 记录的是**“有哪些其他 Region（如 Region `O`）的哪些 512B 卡页里包含指向 `Y` 的引用”**；
- **三级粒度（Per-Region Table, PRT）**：为了控制 RSet 内存膨胀，G1 为每个外部源 Region 按引用密度动态升级存储结构：
  1. **稀松表（Sparse）**：哈希表直接存源 Region 内的脏卡号；
  2. **细粒度（Fine）**：源 Region 对应一个位图（BitMap），每位代表一张 512B 卡页；
  3. **粗粒度（Coarse）**：位图溢出后，只用 1 bit 标记“整个源 Region 可能指向我”（回收时不得不扫整个源 Region）；
- **写后屏障 + 脏卡队列 + 并发细化（Concurrent Refinement）**：业务线程执行跨 Region 赋值时，写后屏障先标脏全局卡表，再把脏卡指针放进线程私有的 **Dirty Card Queue（DCQ）**；满后交给后台 **Refinement 线程**异步扫描这些脏卡，更新对应目标 Region 的 RSet。回收停顿前的 `Merge Heap Roots` 阶段只需处理队列里还没来得及细化的那一点残留脏卡即可；
- **代价**：这套 RSet + 卡表机制通常要吃掉额外 **5%~20%** 的堆外内存（取决于跨 Region 引用密度），这也是为什么 **4 GB 以下小堆用 G1 反而不一定比 Parallel 划算**。

#### 2. G1 的 Young GC 完整阶段（全 STW，多线程并行）
当 Eden Region 填满时触发 Young GC（仅回收 Eden + Survivor Region）：
1. **Pre Evacuate Collection Set**：准备回收集、初始化并行扫描状态；
2. **Merge Heap Roots**：把尚未细化的脏卡队列合并进本次待扫描的堆入口；
3. **Ext Root Scanning**：扫描线程栈 OopMap、静态变量、JNI 等外部 GC Roots；
4. **Scan Heap Roots**：扫描目标 Region 的 RSet，找出所有老年代指向新生代的引用；
5. **Object Copy（最耗时主体）**：多线程并行把存活对象复制到空的 Survivor Region 或晋升到 Old Region，同时利用转发指针更新所有引用；
6. **Post Evacuate Collection Set**：处理软/弱/虚引用（Reference Processing）、释放已清空的旧 Eden/Survivor Region、更新年龄表与预测模型。

#### 3. G1 的并发标记周期与 Mixed GC 完整流程
当老年代占用达到阈值 **IHOP**（`-XX:InitiatingHeapOccupancyPercent`，默认 45%，JDK 9+ 默认开启自适应动态 IHOP）时，G1 启动并发标记周期，随后进入 Mixed GC 回收高垃圾比例的老年代 Region：

```mermaid
flowchart TD
    Y["常规 Young GC"] -->|老年代占比达 IHOP| CS["1. Concurrent Start（STW）<br/>借一次 Young GC 顺带标记 GC Roots（初始标记）"]
    CS --> RR["2. Root Region Scanning（并发）<br/>扫描刚生成的 Survivor 区指向老年代的引用<br/>（必须在下次 Young GC 前完成）"]
    RR --> CM["3. Concurrent Marking（并发）<br/>全局三色标记，用 SATB 写前屏障防漏标 + TAMS 保新对象"]
    CM --> RM["4. Remark（短 STW）<br/>排空 SATB 队列、处理弱引用、卸载无用类、统计各区存活率"]
    RM --> CL["5. Cleanup（短 STW）<br/>直接释放 100% 全空的老年代 Region，筛选高价值候选老区"]
    CL -->|可回收垃圾 > G1HeapWastePercent| PM["6. Prepare Mixed（Young GC）<br/>锁定候选老区列表，准备进入混合回收"]
    PM --> MX["7. Mixed GC（多次 STW，默认最多 8 次）<br/>同时疏散：全部年轻代 + 按 MaxGCPauseMillis 挑选的最划算老区"]
    MX -->|仍有达标老区| MX
    MX -->|垃圾低于 5% 阈值| Y
```

**G1 停顿预测的秘密**：Mixed GC 并不是一口气把所有老年代全收完，而是把老年代 Region 按**“回收价值 = 可回收垃圾字节数 / 预估复制耗时”**从高到低排序，在 `-XX:MaxGCPauseMillis`（默认 200 ms，软目标）的预算内挑性价比最高的若干个老区加入 CSet；当剩余可回收垃圾占整堆比例低于 `-XX:G1HeapWastePercent`（默认 5%）时直接停止 Mixed GC，省去无谓搬迁。

#### 4. G1 的三种典型失速场景
1. **Humongous 大对象压力**：对象大小（含头与对齐）**超过半个 Region** 直接分配到 Humongous 区（逻辑属老年代）；超过 1 个 Region 需找**连续多个空闲 Region**，容易造成内部浪费和提前触发并发周期；
2. **`To-space exhausted`（转移失败 / Evacuation Failure）**：复制存活对象时找不到空闲目标 Region，部分对象被迫留在原地修复，紧接着极易退化为长时间的 **Pause Full (G1 Compaction Pause)**（JDK 10 起 G1 Full GC 已并行化，但停顿依然远长于正常 Mixed GC）；
3. **并发标记跑不过业务分配**：如果老年代净增长速度太快，在并发标记还没跑完、Mixed GC 还没腾出空间之前堆就写满了，同样会退化为 Full GC。

<!--lab:vm-regions-->

### 7.4 ZGC：着色指针、读屏障自愈与 JDK 21 分代 ZGC

ZGC 的设计目标是把 STW 停顿压到 **亚毫秒级（JDK 16+ 常见 < 0.5 ms）**，并且**停顿时间完全不随堆大小（16 GB 还是 16 TB）增长**。它把传统收集器里最耗时的“对象搬迁（Relocation）”也做成了与业务线程完全并发。

#### 1. ZGC 的 6 个完整阶段（以经典非分代 ZGC 周期为例）

```mermaid
flowchart LR
    P1["1. Pause Mark Start<br/>（极短 STW）<br/>仅切换标记视图/扫描极少根"] --> C1["2. Concurrent Mark / Remap<br/>（并发）<br/>并发三色标记 + 顺手修复上一轮未更新的旧指针"]
    C1 --> P2["3. Pause Mark End<br/>（极短 STW）<br/>同步标记收尾"]
    P2 --> C2["4. Concurrent Prepare for Relocate<br/>（并发）<br/>选出重分配集 Relocation Set、建转发表"]
    C2 --> P3["5. Pause Relocate Start<br/>（极短 STW）<br/>仅迁移 GC Roots 直接引用的对象"]
    P3 --> C3["6. Concurrent Relocate<br/>（并发）<br/>并发把重分配集里的存活对象搬到新页，登记转发表"]
```

注意：**3 次 Pause 全都是亚毫秒级**，因为它们只扫线程栈根或做状态切换，绝对不扫描整个对象图，也不批量复制存活对象！

#### 2. 着色指针 + 转发表 + 读屏障自愈（Self-Healing）完整推演

在并发迁移（阶段 6）期间，GC 正在把对象 `X` 从旧地址 `0x1000` 搬到新地址 `0x8000`，如果业务线程恰好在此时读取 `obj.field`（里面存着旧地址 `0x1000`），ZGC 怎么保证业务线程绝不会读到旧数据或写丢数据？

先看经典 ZGC 64 位**着色指针（Colored Pointer）**的位布局（JDK 15+ 支持最高 16 TB 堆，44 bit 对象地址）：

```text
|<---------------------------- 64 bits ---------------------------->|
| 16 bits 未使用 | 4 bits 颜色元数据 | 44 bits 对象实际地址（最高 16 TB）|
                  ├── Finalizable
                  ├── Remapped（已修正/无需重映射）
                  ├── Marked1（本轮/上轮标记视图）
                  └── Marked0（本轮/上轮标记视图）
```

GC 状态直接藏在**指针的高位**，而不是对象头里！现在逐步跟踪业务线程执行 `Order o = holder.order;` 时发生的**读屏障自愈（Load Barrier Self-Healing）**：

1. **快速路径检查**：业务线程从堆槽 `holder.order` 加载出一个着色指针 `p`（地址 `0x1000`，颜色位是上一轮的“坏颜色” `Bad Color`）。JIT 插入的**读屏障（仅需一条 `test` + 条件跳转指令）**检查 `p` 的颜色位是否匹配当前周期的“好颜色（Good Color）”。如果匹配，直接走快路径返回，几乎零开销；
2. **触发慢路径**：发现 `p` 是坏颜色，说明 `p` 指向的对象**可能**位于本轮的重分配集里！读屏障进入慢路径，查询该页对应的**转发表（Forwarding Table）**：
   - **情况 A（GC 已经搬完了）**：转发表里已有记录 `0x1000 -> 0x8000`，拿到新地址 `0x8000`；
   - **情况 B（GC 还没来得及搬）**：业务线程不干等，**亲自协助把 `X` 从 `0x1000` 复制到新页 `0x8000`**，并用 CAS 原子写入转发表 `0x1000 -> 0x8000`（如果与 GC 线程竞争失败，就用对方 CAS 成功的地址，保证全进程只认唯一一份新副本）；
3. **指针自愈（Self-Healing）**：把新地址 `0x8000` 染上当前的“好颜色”，**顺手用 CAS 把堆里 `holder.order` 这个槽位原地更新为新指针 `0x8000`（好颜色）**，然后把新指针返回给业务代码！
4. **后续访问零慢路径**：下次任何线程再读取 `holder.order`，拿到的已经是好颜色的新地址 `0x8000`，直接命中快路径！而且一旦本页所有存活对象搬迁完毕，旧页立刻可以回收复用，**无需等全堆所有旧指针全部改完**（残留的旧指针留到下一轮并发标记时顺手 Remap 修复，或在业务下次读到时自愈）。

#### 3. 经典 ZGC 的多重映射 vs JDK 21 分代 ZGC（重要版本演进！）

很多旧资料讲 ZGC 时只讲“多重映射（Multi-Mapping）”，但 **JDK 21 分代 ZGC（JEP 439）在底层做了彻底重构**：

| 对比维度 | 经典非分代 ZGC（JDK 11 ~ JDK 20） | JDK 21+ 分代 ZGC（Generational ZGC, JEP 439） |
|---|---|---|
| **虚拟内存多重映射** | **有**：因为对象地址带了 3 个互斥颜色位（`Marked0`/`Marked1`/`Remapped`），同一物理页必须映射到 3 个不同虚拟地址视图，导致 `top`/`ps` 看到的 RSS/虚拟内存统计虚高 3 倍，且消耗大量页表 | **彻底取消多重映射！** 指针在加载到 CPU 寄存器经过读屏障后直接去掉颜色位（无色地址），不再需要 3 份虚拟地址映射，RSS 统计恢复正常 |
| **分代能力** | 无分代，每次 GC 都必须扫描整个堆，高分配率下极易出现 Allocation Stall（分配停顿） | **划分年轻代与老年代**：高频并发回收朝生夕灭的年轻代，大幅降低 CPU 开销和内存余量需求 |
| **屏障机制** | 只有**读屏障（Load Barrier）** | **读屏障 + 写屏障（Store Barrier）**：读屏障负责并发迁移与指针自愈；**写屏障**负责维护**记忆集（Remembered Set，每个老年代页配位图记录跨代指针）**以及执行 SATB 并发标记 |
| **开启方式** | `-XX:+UseZGC` | JDK 21/22：`-XX:+UseZGC -XX:+ZGenerational`<br/>**JDK 23（JEP 474）**：`-XX:+UseZGC` **默认开启分代**<br/>**JDK 24（JEP 490）**：**彻底移除非分代 ZGC**，只保留分代模式 |

**ZGC 的代价**：尽管停顿压到了亚毫秒，但读写屏障会消耗额外的 CPU（吞吐量通常比 G1 低约 5%~15%），且为了防止并发回收赶不上业务分配速率（触发 **Allocation Stall**，让业务线程卡住等内存），ZGC 需要比 G1 留出更充裕的堆内存余量。

<!--lab:vm-relocate-->

### 7.5 Shenandoah GC：Load-Reference Barrier（LRB）

Shenandoah（由 Red Hat 主导，JDK 15 通过 JEP 379 转正，OpenJDK 标准发行版提供，Oracle JDK 默认不包含）是与 ZGC 齐名的超低停顿并发整理收集器。它同样基于 **Region 分区**，但在并发移动对象时走了另一条技术路线：

- **不需要着色指针，支持 32 位与指针压缩**：ZGC 强依赖 64 位指针的高位染色（因此不支持 `CompressedOops`），而 Shenandoah 把转发指针直接存放在对象头的 **Mark Word** 里，因此兼容指针压缩；
- **Load-Reference Barrier（LRB，加载引用屏障）**：JDK 13 起，Shenandoah 用 LRB 取代了早期的 Brooks 转发指针读写双屏障。它的核心不变式是 **Strong To-Space Invariant（强目标空间不变式）**——每当业务线程从堆里加载一个对象引用时，LRB 检查该对象是否位于正在疏散的 Region；如果是，就立刻查 Mark Word 里的转发指针（或亲自协助复制）并直接返回**新空间（To-Space）的地址**。由于业务线程手里拿到的永远是最新副本，写操作无需再加昂贵的写转发屏障。

### 7.6 垃圾收集器选型决策矩阵

面试问“线上怎么选垃圾收集器”，切忌直接甩一句“用 G1/ZGC”，按 **“业务目标 → 候选方案 → 必须接受的代价 → 压测验证”** 四步回答：

| 业务场景 | 推荐收集器 | 核心理由 | 必须接受的代价 |
|---|---|---|---|
| **离线计算 / 批处理 / 小堆微服务（< 4 GB）** | **Parallel GC** | 无并发读写屏障，吞吐量最高，无 RSet 额外内存开销 | 单次 Full GC 停顿较长（百 ms 到秒级） |
| **绝大多数在线微服务（堆 4 ~ 32 GB）** | **G1 GC（默认）** | 停顿可控（几十 ms）、无内存碎片、JDK 17/21 生态极其成熟稳定 | RSet 占 5%~20% 堆外内存；需防范大对象和 `to-space exhausted` |
| **交易 / 风控 / 网关 / 超大堆（> 32 GB 或 P99 < 10 ms）** | **JDK 21+ 分代 ZGC** | 亚毫秒级 STW，停顿不随堆大小增长；取消多重映射后内存友好 | 读写屏障消耗 5%~15% CPU 吞吐；需留足堆余量防 Allocation Stall |

### 7.7 面试追问与常见坑

- **问：G1 和 CMS 的核心区别是什么？**
  - 答：六个维度：① 堆布局（连续分代 vs 等大 Region）；② 回收算法（标记-清除有碎片 vs Region 间复制全局无碎片）；③ 停顿控制（CMS 尽力而为 vs G1 按 `MaxGCPauseMillis` 挑高价值老区做 Mixed GC）；④ 并发漏标方案（增量更新 vs SATB）；⑤ 内存开销（G1 RSet 额外占 5%~20% 内存）；⑥ 版本状态（CMS 已在 JDK 14 移除，G1 是 JDK 9+ 默认）。
- **问：ZGC 日志里显示一次 GC 周期耗时 80 ms，是不是违背了“停顿不超过 1 ms”的承诺？**
  - 答：完全不是！这 80 ms 是整个并发回收周期（包含并发标记、并发迁移）的墙钟时间，期间业务线程都在正常跑；真正让业务停顿的是里面的 `Pause Mark Start`、`Pause Mark End`、`Pause Relocate Start` 这几次亚毫秒 STW。不过如果日志里出现了 `Allocation Stall`，那才是业务线程真正被卡住等待内存的信号。

---

## 8. 内存分配与回收策略

对象不是随便找块空地塞进去的，HotSpot 有一套精密的新生代分配、Survivor 轮换、动态年龄晋升与空间担保规则。线上出现“老年代涨得飞快、Full GC 频繁”，根因往往不是内存泄漏，而是这一章讲的**过早晋升（Premature Promotion）**或**大对象碎片**。

### 8.1 三个不能混为一谈的内存指标

分析任何线上内存问题，先把这三个量分开算：
- **分配速率（Allocation Rate）**：每秒新创建多少 MB 对象（比如每秒 5,000 次请求，每次造 40 KB 临时对象，分配速率约 200 MB/s）。分配速率决定 **Eden 多久填满一次（Minor GC 频率）**；
- **在途工作集（In-Flight Working Set）**：当前正在处理、还没返回响应的请求所持有的对象总量。如果平均响应时间从 50 ms 恶化到 2 s，在途请求数暴涨 40 倍，原本活不过一次 Minor GC 的短命对象突然全部存活下来，直接把 Survivor 冲垮；
- **长期存活基线（Live Set）**：静态缓存、连接池、元数据等长期常驻的对象总量，它决定老年代的最低水位。

### 8.2 Eden 优先、两块 Survivor 轮换与多轮年龄推演

1. **对象优先在 Eden 分配**（先走线程私有的 TLAB）。当 Eden 空间不足时，触发一次 **Minor GC / Young GC**；
2. **两块 Survivor（From / To，即 S0 / S1）交替轮换**：Minor GC 把 Eden 和 From 区存活的对象复制到干净的 To 区，然后一次性清空 Eden 和 From，最后 From 与 To 互换角色。默认 `Eden : S0 : S1 = 8 : 1 : 1`（`-XX:SurvivorRatio=8`），只留出 10% 新生代作为空闲拷贝目标，就换来了完全无碎片的高速分配；
3. **长期存活对象晋升老年代**：对象在 Eden 出生时年龄为 0，每熬过一次 Minor GC 并成功复制到 Survivor，对象头 Mark Word 里的 4 bit 年龄就 **+1**；当年龄达到 `-XX:MaxTenuringThreshold`（Parallel/G1 默认 15，CMS 默认 6）时，在下一次 Minor GC 中晋升老年代。

<!--lab:vm-survivors-->

#### 多轮 Eden → S0 → S1 轮换与 `-Xlog:gc+age=trace` 真实日志对照

假设新生代配了 100 MB（Eden 80 MB、S0 10 MB、S1 10 MB），`MaxTenuringThreshold=15`，`TargetSurvivorRatio=50`（期望 Survivor 目标占用 = **5 MB**）。追踪连续三轮 Minor GC 的对象流向：

- **第 1 轮 Minor GC（Eden + S0 → S1）**：
  - 80 MB Eden 填满，其中 78 MB 已死，2 MB 存活；S0 为空。
  - 2 MB 存活对象复制到 S1，年龄全部变为 **Age 1**；Eden 清空，S1 成为新的 From。
  - 此时年龄表：`Age 1 = 2 MB`（≤ 目标 5 MB），计算下轮阈值 `new threshold = 15`。
- **第 2 轮 Minor GC（Eden + S1 → S0）**：
  - Eden 再次填满，2 MB 存活复制到 S0（变为 **Age 1**）；
  - S1 中原本 2 MB 的 Age 1 对象全部存活，复制到 S0（变为 **Age 2**）；Eden 和 S1 清空。
  - 此时年龄表：`Age 1 = 2 MB`，`Age 2 = 2 MB`，累计 `4 MB`（≤ 目标 5 MB），下轮阈值仍为 `15`。
- **第 3 轮 Minor GC（Eden + S0 → S1）**：
  - Eden 又有 2 MB 存活复制到 S1（变为 **Age 1**）；
  - S0 的 Age 1（2 MB）变为 **Age 2**，Age 2（2 MB）变为 **Age 3**，全部复制到 S1。
  - 此时 S1 总计 6 MB！年龄表累计到 Age 3 时 **6 MB > 5 MB**，触发**动态年龄判定**，JVM 立刻把下轮晋升阈值下调为 **`new threshold = 3`**！
- **第 4 轮 Minor GC（Eden + S1 → S0 + Old）**：
  - 扫描 S1 时，发现那批 2 MB 的 **Age 3** 对象已满足 `age >= 3`，**直接晋升到老年代（Old）**，不再复制进 S0！

在生产环境加上 **`-Xlog:gc+age=trace`**，就能在 GC 日志里亲眼看到每一轮的年龄分布和阈值变化：

```text
[12.405s][debug][gc,age] GC(14) Desired survivor size 5242880 bytes, new threshold 15 (max threshold 15)
[12.405s][trace][gc,age] GC(14) Age table with threshold 15 (max threshold 15)
[12.405s][trace][gc,age] GC(14) - age   1:    2097152 bytes,    2097152 total
[12.405s][trace][gc,age] GC(14) - age   2:    2097152 bytes,    4194304 total

[15.812s][debug][gc,age] GC(15) Desired survivor size 5242880 bytes, new threshold 3 (max threshold 15)
[15.812s][trace][gc,age] GC(15) Age table with threshold 3 (max threshold 15)
[15.812s][trace][gc,age] GC(15) - age   1:    2097152 bytes,    2097152 total
[15.812s][trace][gc,age] GC(15) - age   2:    2097152 bytes,    4194304 total
[15.812s][trace][gc,age] GC(15) - age   3:    2097152 bytes,    6291456 total
```

注意日志里的 `Desired survivor size 5242880 bytes` 正好是 5 MiB（`5 × 1024 × 1024`），而 `GC(15)` 算出的 `new threshold 3` 是供**下一次 `GC(16)`** 使用的晋升门槛。

### 8.3 动态对象年龄判定（面试与调优高频坑）

把上面第 3 轮的规则抽象成公式：HotSpot 并不是傻等对象熬到 15 岁才晋升，而是在每次 Minor GC 结束后按 `ageTable.cpp` 中的 `compute_tenuring_threshold()` 执行累加判断：

1. 计算期望目标容量：`desired_survivor_size = Survivor容量 × TargetSurvivorRatio / 100`（`-XX:TargetSurvivorRatio` 默认为 `50`，即 50%）；
2. 从 **Age 1 开始从小到大**依次累加每个年龄段对象的总字节数 `total`；
3. 当累加到年龄 $k$ 时，**第一次严格超过**目标容量（注意源码判断是 **`total > desired_survivor_size`**，严格大于而非大于等于），就将下轮晋升阈值设为 **`min(k, MaxTenuringThreshold)`**；
4. 下一次 Minor GC 时，所有**年龄 $\ge k$** 的对象全部直接晋升老年代！

再核对一遍上面的数值算例：

| 年龄 | 该年龄对象大小 | 从 1 岁起累计大小 | 与目标 5 MB 比较 |
|---:|---:|---:|---|
| Age 1 | 2 MB | 2 MB | 2 ≤ 5，继续 |
| Age 2 | 2 MB | 4 MB | 4 ≤ 5，继续 |
| Age 3 | 2 MB | **6 MB** | **6 > 5，命中！`new threshold = 3`** |

**哪怕没有任何单个年龄组超过 5 MB，只要 1~3 岁累加超过 5 MB，Age ≥ 3 依然会被批量晋升！**
这就是线上最常见的**过早晋升（Premature Promotion）**根因：如果 Survivor 配得太小，某次请求高峰期刚好多存活了 6 MB 临时对象，导致 `new threshold` 直接跌到 `1`，接下来一大批原本只活 2 秒的请求对象全被“踢”进老年代，老年代迅速飙满并引发频繁 Mixed GC / Full GC。

<!--lab:vm-tenure-->

### 8.4 空间分配担保与疏散余量核算

Minor GC 开始前，JVM 必须兜底最坏情况：万一这次新生代所有对象全都活着、To Survivor 根本装不下，溢出对象必须直接送进老年代，老年代装得下吗？

- **传统分代收集器（JDK 6u24 起固定规则，`-XX:HandlePromotionFailure` 已废弃）**：
  1. 先检查：**老年代最大可用连续空间 > 新生代所有对象总空间**？如果成立，Minor GC 绝对安全，直接执行；
  2. 如果不成立，再检查：**老年代最大可用连续空间 > 历次晋升到老年代对象的平均大小**？如果成立，允许冒险执行一次 Minor GC（若实际晋升超过可用空间导致**担保失败**，再退化为一次 **Full GC**）；
  3. 如果连历史平均晋升量都装不下，不再冒险，直接触发 **Full GC** 腾出老年代空间。
- **G1 中的疏散落点预算**：
  G1 没有物理连续的“老年代空间”，而是按 Region 分配落点。假设某次 Young GC 预计存活 52 MiB，其中 12 MiB 留在 Survivor，剩余 40 MiB 需要晋升到 Old Region。如果当前堆里可用的空闲 Region 只有 32 MiB，哪怕正在回收的 Eden Region 里有 200 MiB 垃圾，也必须先复制完才能释放来源区——结果就会立刻触发 **`To-space exhausted`（转移失败）**。这就是为什么 G1 必须通过 `-XX:G1ReservePercent`（默认 10%）保留一块应急空闲区。

<!--lab:vm-reserve-->

### 8.5 大对象直接进老年代与 G1 Humongous 内部碎片核算

大对象（典型如超大 `byte[]`、未分页查询的超大 `List`、大 JSON 字符串）如果在 Eden 和 Survivor 之间来回复制，不仅浪费大量 CPU 带宽，还极易瞬间撑爆 Survivor 触发动态年龄判定，把其他无辜短命对象一起挤进老年代。

#### 1. 传统收集器：`-XX:PretenureSizeThreshold`
- **Serial 和 ParNew** 支持通过 `-XX:PretenureSizeThreshold=3145728`（单位字节，如 3 MB）指定大对象阈值，超过该值的对象直接分配在老年代；
- **大坑警告**：**Parallel Scavenge 和 G1 都不识别 `-XX:PretenureSizeThreshold`！** 面试里千万别说“在 G1 里配 `PretenureSizeThreshold` 控制大对象”。

#### 2. G1 的 Humongous（巨型对象）与内部碎片精确计算
在 G1 中，判断大对象的唯一标准是 **Region 大小的一半**（HotSpot 17 源码 `is_humongous` 判定为**对象总大小严格大于 `RegionSize / 2`**，注意：**对象总大小 = 对象头 + 负载数据 + 8 字节对齐填充**！）。

来看两组震撼的内部碎片算例（假设堆 8 GB，G1 默认自动划分为 2048 个 Region，每个 **`Region = 4 MB`**，因此 Humongous 阈值 = **`2 MB`**）：

| 对象实际大小（含头与对齐） | 是否 Humongous | 占用 Region 数 | 实际占用堆空间 | **内部碎片浪费（不可分配给其他对象！）** | 空间浪费率 |
|---:|---|---:|---:|---:|---:|
| **2.1 MB** | 是（> 2 MB） | **1 个**（4 MB） | 4.0 MB | **`4.0 - 2.1 = 1.9 MB`** | **47.5%** |
| **4.1 MB** | 是（> 2 MB） | **2 个连续**（8 MB） | 8.0 MB | **`8.0 - 4.1 = 3.9 MB`** | **48.75%** |
| **1.9 MB** | 否（≤ 2 MB） | 普通 Eden 分配 | 1.9 MB | 0（同区剩余空间可继续分给其他对象） | 0% |

看明白上面第一行了吗？仅仅为了存一个 **2.1 MB** 的 `byte[]`，G1 必须划出整整一个 **4 MB 的 Humongous Region**，尾部白白浪费掉 **1.9 MB**，而且这 1.9 MB 绝不能再分给其他普通对象！如果线上并发有 500 个这样的 2.1 MB 临时缓存数组，业务实际数据只有 1.05 GB，却会直接吃掉 **2.0 GB** 堆内存，甚至因为找不到连续空闲 Region 提前引爆 Full GC。

**工程治理思路**：
1. **业务层优先切片/流式处理**：避免构造超过半个 Region 的巨型连续数组（例如把大报文拆成 64 KB 分段或用 `ByteBuffer` 流式写出）；
2. **调大 `-XX:G1HeapRegionSize`**：如果业务确实不可避免地存在大量 2.1 MB 对象，把 Region 从 4 MB 调到 **8 MB**（阈值变为 4 MB），2.1 MB 对象就退回了普通 Eden 对象，彻底消除 Humongous 碎片（但要同步压测 Region 变大后对 Mixed GC 选区粒度的影响）。

<!--lab:vm-large-->

### 8.6 面试追问与常见坑

- **问：一个对象到底有哪几种路径会进入老年代？**
  - 答：精确四条路径：① 年龄达到 `-XX:MaxTenuringThreshold`；② 触发**动态年龄判定**（Survivor 中 Age 1~k 累加超过 `TargetSurvivorRatio`）；③ Minor GC 存活对象装不进 To Survivor，通过**空间分配担保**直接溢出进老年代；④ **大对象**直接进入老年代（Serial/ParNew 超过 `PretenureSizeThreshold`，G1 超过半个 Region 进入 Humongous 区）。
- **问：为什么不干脆把 Survivor 调得非常大（比如 `Eden:S0:S1 = 2:1:1`）来彻底消灭过早晋升？**
  - 答：固定新生代容量下，Survivor 变大必然挤压 Eden 空间，导致 Eden 更快填满、Minor GC 频率翻倍；而且如果是真正要活几十分钟的长生命周期对象，放大 Survivor 只会让它在 S0/S1 之间白白多复制好几轮，最后还是得进老年代，反而增加了拷贝耗时。调优前必须先看 `-Xlog:gc+age=trace` 里的年龄分布。

---

## 9. 类加载机制与双亲委派

一个 `.class` 字节码文件是如何变成 JVM 里可以 `new` 的运行时类型的？为什么静态代码块并发绝对线程安全？为什么自己写个 `java.lang.String` 替换不掉 JDK 的？为什么 JDBC 和 Tomcat 又必须打破双亲委派？这一章全部讲透。

### 9.1 类加载的完整五阶段生命周期

```mermaid
flowchart LR
    A["1. 加载<br/>Loading"] --> B["2. 验证<br/>Verification"]
    B --> C["3. 准备<br/>Preparation"]
    C --> D["4. 解析<br/>Resolution"]
    D --> E["5. 初始化<br/>Initialization"]
    E --> F["使用"]
    F --> G["卸载"]
```

其中**验证、准备、解析**合称**连接（Linking）**。注意：解析阶段不一定严格发生在初始化之前，为了支持 Java 的运行时动态绑定，JVM 允许在初始化之后再按需执行惰性解析。

| 阶段 | 核心动作 | 关键细节与高频考点 |
|---|---|---|
| **1. 加载** | 按全限定名获取二进制字节流 → 转化为元空间的 `Klass` 数据结构 → 在**堆**中生成对应的 `java.lang.Class` 对象作为访问入口 | 字节流来源极灵活：磁盘 `.class`、JAR、网络、运行时动态生成（JDK 动态代理、CGLIB/ASM、Lambda） |
| **2. 验证** | 校验字节码合法性与安全性，防止恶意构造的字节码破坏虚拟机 | 四层验证：文件格式（魔数 `0xCAFEBABE`、主次版本号如 Java 17 为 61）→ 元数据 → 字节码（借助 `StackMapTable`）→ 符号引用 |
| **3. 准备** | 为**类变量（`static` 字段）**分配存储并赋予**零值**（`0`/`false`/`null`） | **`static int a = 123;`** 此时 `a = 0`；但 **`static final int B = 123;`**（基本类型或 `String` 的编译期常量，带 `ConstantValue` 属性）在准备阶段**直接赋值为 123** |
| **4. 解析** | 把常量池里的符号引用替换为直接引用（内存地址或偏移量） | 包含类/接口、字段、类方法、接口方法四类解析 |
| **5. 初始化** | 执行编译器自动合成的类构造器 **`<clinit>()`**，真正运行用户的静态赋值和 `static {}` 块 | 严格按源码书写顺序合并；**JVM 保证 `<clinit>()` 在多线程并发下自动加锁同步且只执行一次** |

### 9.2 主动引用 vs 被动引用（何时触发初始化？）

JVM 规范（JLS 12.4）明确规定，只有遇到**主动引用**时，才必须立即触发类的初始化（执行 `<clinit>()`）：
1. 遇到 `new`、`getstatic`、`putstatic`、`invokestatic` 四条字节码指令（实例化、读写非常量静态字段、调用静态方法）；
2. 反射调用（如 `Class.forName("com.example.Demo")`）；
3. 初始化子类时，若其父类尚未初始化，必须**先触发父类初始化**；
4. JVM 启动时包含 `main()` 方法的主类；
5. `MethodHandle` 解析，或实现类初始化时其父接口**声明了 `default` 默认方法**（该父接口会被顺带初始化）。

#### 四种经典“被动引用”（绝不会触发目标类初始化）

```java
public class PassiveInitDemo {
    static class Parent {
        static int VALUE = 42;
        static { System.out.println("Parent <clinit>"); }
    }
    static class Child extends Parent {
        static final int CONST = 100;                        // 编译期常量
        static final Integer BOXED = Integer.valueOf(200);   // 非编译期常量（运行期计算）
        static { System.out.println("Child <clinit>"); }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(Child.CONST);                     // 1. 编译期常量已内联，不初始化 Child（也不初始化 Parent）
        Class<?> c = Child.class;                            // 2. 类字面量仅加载，不初始化
        Class.forName(c.getName(), false, c.getClassLoader()); // 3. initialize=false，不初始化
        Child[] arr = new Child[4];                          // 4. 创建数组只触发数组类 [LChild;，不初始化 Child
        System.out.println(Child.VALUE);                     // 5. 子类访问父类静态字段，只初始化声明类 Parent，不初始化 Child！
        System.out.println("---- 分界线 ----");
        System.out.println(Child.BOXED);                     // 主动引用：触发 Child 初始化！
    }
}
```

运行输出：
```text
100
Parent <clinit>
42
---- 分界线 ----
Child <clinit>
200
```

**编译期常量的线上发版大坑**：如果公共二方包 `common.jar` 里写了 `public static final int MAX_RETRY = 3;`，业务方 `app.jar` 编译时会把 `3` 直接硬编码成 `iconst_3` 写进自己的字节码！后续如果只升级 `common.jar` 把 `MAX_RETRY` 改成 `5` 而不重新编译 `app.jar`，线上跑出来的依然是旧值 `3`！频繁变更的配置绝不要用 `public static final` 常量直接暴露。

<!--lab:vm-init-->

### 9.3 `<clinit>()` 的并发锁、初始化顺序坑与失败传染

`<clinit>()` 是面试和线上故障的双重高发区。看下面这段把“准备阶段零值”和“初始化失败状态转移”同时暴露出来的代码：

```java
public class ClinitTrapDemo {
    // 坑 1：静态字段在准备阶段先置 0，<clinit> 按源码顺序执行
    static class OrderTrap {
        static int first = peek(); // 此时 second 还是准备阶段的零值 0！
        static int second = 7;
        static int peek() { return second; }
    }

    // 坑 2：<clinit> 抛异常后的类状态不可逆
    static class BrokenConfig {
        static int threshold = Integer.parseInt("not-a-number");
    }

    public static void main(String[] args) {
        System.out.println(OrderTrap.first + "/" + OrderTrap.second); // 输出 0/7

        for (int i = 1; i <= 2; i++) {
            try {
                System.out.println(BrokenConfig.threshold);
            } catch (Throwable t) {
                System.out.println("第 " + i + " 次调用抛出: " + t.getClass().getSimpleName());
            }
        }
    }
}
```

运行输出：
```text
0/7
第 1 次调用抛出: ExceptionInInitializerError
第 2 次调用抛出: NoClassDefFoundError
```

**线上排障黄金经验**：
- 第一次触发 `BrokenConfig` 初始化时，`<clinit>()` 抛出 `NumberFormatException`，JVM 将其包装为 **`ExceptionInInitializerError`**，并永久把该类的初始化状态标记为 **`Erroneous`（错误）**；
- 之后任何线程再次使用 `BrokenConfig`，JVM 不会重试初始化，而是直接甩出 **`NoClassDefFoundError`**！
- 因此线上看到满屏 `NoClassDefFoundError`，**千万别盲目以为是少打了个 jar 包**，一定要往前翻应用启动日志，找到**最早出现的那条 `ExceptionInInitializerError`** 及其 `Caused by` 才是真凶！
- 另外，JVM 为每个类的初始化维护了初始化锁：如果线程 A 在类 A 的静态块里等待异步线程 B 完成，而线程 B 又去访问类 A 的静态字段，就会触发**类初始化死锁**（且常规 `synchronized` 死锁检测工具还扫不出来）。永远不要在 `static {}` 里做远程 I/O 或跨线程阻塞等待。

<!--lab:vm-early-->

### 9.4 内置类加载器与双亲委派模型

JDK 9 引入模块化系统（JPMS, JEP 261）后，内置三层类加载器的名称与职责有所调整：

| 类加载器 | JDK 9+（含 JDK 17/21）职责 | JDK 8 对应名称 | `getClassLoader()` 返回值 |
|---|---|---|---|
| **Bootstrap ClassLoader（启动类加载器）** | C++ 实现，加载核心模块（`java.base` 等，`java.lang.*`） | Bootstrap（加载 `rt.jar`） | `null` |
| **Platform ClassLoader（平台类加载器）** | 加载平台扩展模块（`java.sql`、`java.xml`、`java.scripting` 等） | Extension ClassLoader（加载 `ext` 目录） | `PlatformClassLoader` |
| **Application ClassLoader（应用类加载器）** | 加载 `classpath` / 模块路径下的业务代码与第三方依赖 | Application ClassLoader（注意：JDK 9+ 不再是 `URLClassLoader` 子类，强转会报错！） | `AppClassLoader` |

**双亲委派模型（Parent Delegation）核心流程**：
当一个类加载器收到类加载请求时，**不先自己加载，而是先把请求向上委派给父加载器**；层层向上直到启动类加载器；只有当父加载器反馈“在自己搜索范围内找不到这个类”（抛出 `ClassNotFoundException`）时，子加载器才调用自己的 `findClass()` 尝试加载。

```mermaid
flowchart TD
    req["自定义 ClassLoader 收到加载请求"] --> chk{"findLoadedClass<br/>已加载过？"}
    chk -->|是| ret["直接返回 Class"]
    chk -->|否| app["向上委派 AppClassLoader"]
    app --> plat["向上委派 PlatformClassLoader"]
    plat --> boot["向上委派 BootstrapClassLoader"]
    boot -->|找到| ret
    boot -->|找不到，向下回退| plat2["Platform.findClass()"]
    plat2 -->|找不到，向下回退| app2["App.findClass()"]
    app2 -->|找不到，向下回退| custom["自定义 findClass() -> defineClass()"]
```

<!--lab:vm-delegate-->

**双亲委派的两大不可替代价值**：
1. **沙箱安全，防止核心 API 被篡改**：即使有人恶意在项目里写一个 `java.lang.String`，加载请求也会一路委派给 Bootstrap，最终加载的永远是 JDK 官方的 `String`，恶意类根本没有机会生效；
2. **保证类的全局唯一性**：避免同一个基础类被不同加载器反复加载，引发类型混乱。

### 9.5 类的唯一性与隔离实操

在 JVM 中，**判断两个类是否“相等”，必须同时满足两个条件：类的全限定名相同 + 由同一个定义类加载器（Defining ClassLoader）加载**。

哪怕是同一份 `.class` 字节码文件，只要被两个不同的自定义类加载器各自 `defineClass()` 出来，它们在 JVM 里就是两个完全不同的类型：

```java
import java.nio.file.Files;
import java.nio.file.Path;

public class ClassIdentityDemo {
    static final class IsolatedLoader extends ClassLoader {
        private final byte[] bytes;
        IsolatedLoader(byte[] bytes) { this.bytes = bytes; }

        @Override
        protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
            // 仅对当前测试类绕过双亲委派，其他类（如 java.lang.Object）仍交由父加载器
            if (!name.equals("ClassIdentityDemo")) {
                return super.loadClass(name, resolve);
            }
            synchronized (getClassLoadingLock(name)) {
                Class<?> c = findLoadedClass(name);
                if (c == null) c = defineClass(name, bytes, 0, bytes.length);
                if (resolve) resolveClass(c);
                return c;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] code = Files.readAllBytes(Path.of("ClassIdentityDemo.class"));
        Class<?> c1 = new IsolatedLoader(code).loadClass("ClassIdentityDemo");
        Class<?> c2 = new IsolatedLoader(code).loadClass("ClassIdentityDemo");
        Object obj1 = c1.getDeclaredConstructor().newInstance();

        System.out.println("类名相同: " + c1.getName().equals(c2.getName())); // true
        System.out.println("类对象相等: " + (c1 == c2));                       // false
        System.out.println("isInstance: " + c2.isInstance(obj1));            // false
        // c2.cast(obj1); // 抛出 ClassCastException！
    }
}
```

**自定义类加载器的黄金法则**：
- 想**遵守双亲委派**（只是从加密文件、数据库或网络读取字节码）：**只重写 `findClass()`**；
- 明确要**打破双亲委派**（实现子优先隔离加载）：才需要**重写 `loadClass()`**。

<!--lab:vm-identity-->

### 9.6 为什么要打破双亲委派？JDBC（TCCL）与 Tomcat 源码级拆解

双亲委派虽然安全，但在框架扩展、多应用隔离和热部署场景下会遇到天花板。业界有三大经典打破方式：

#### 1. JDBC 与 SPI 机制：线程上下文类加载器（TCCL）
**矛盾在哪？** `java.sql.DriverManager` 位于 JDK 的 `java.sql` 模块，由**启动/平台类加载器**加载；但真正的数据库驱动实现类（如 `com.mysql.cj.jdbc.Driver`）放在业务应用的 `classpath` 里，只有下层的 **`AppClassLoader`** 才能看见！按照双亲委派，上层加载器绝不能向下委派，那 `DriverManager` 怎么把 MySQL 驱动加载进来？

**解法：SPI（`ServiceLoader`）+ 线程上下文类加载器（Thread Context ClassLoader, TCCL）**
在 `java.sql.DriverManager` 的静态初始化块里，调用了 `ServiceLoader.load(Driver.class)`。翻开 `ServiceLoader.load(Class<S> service)` 源码，核心就两行：

```java
// JDK java.util.ServiceLoader 核心逻辑示意
public static <S> ServiceLoader<S> load(Class<S> service) {
    // 关键：绕过调用者（PlatformClassLoader）的层级限制，直接取当前线程的上下文类加载器！
    // 默认情况下，应用线程的 TCCL 就是 AppClassLoader
    ClassLoader cl = Thread.currentThread().getContextClassLoader();
    return ServiceLoader.load(service, cl);
}
```

`ServiceLoader` 拿着 `AppClassLoader` 去扫描 classpath 下所有 jar 包里的 `META-INF/services/java.sql.Driver` 文件，读出 `com.mysql.cj.jdbc.Driver` 并通过 `AppClassLoader` 完成加载与注册——实现了**“父加载器借道当前线程的 TCCL 反向委派给子加载器”**！

**工程实践中的 TCCL 安全切换模板**（插件/容器开发中必须恢复原 TCCL，否则会造成严重的类加载器内存泄漏）：

```java
Thread current = Thread.currentThread();
ClassLoader previous = current.getContextClassLoader();
try {
    current.setContextClassLoader(pluginClassLoader);
    // 在此执行依赖插件类路径的 ServiceLoader.load(...) 或框架反射逻辑
} finally {
    current.setContextClassLoader(previous); // 务必还原，防止工作线程长期滞留旧插件加载器！
}
```

#### 2. Tomcat 等 Web 容器：重写 `loadClass()` 实现子优先隔离
**矛盾在哪？** 同一个 Tomcat 里部署了 `AppA`（依赖 Spring 5）和 `AppB`（依赖 Spring 6）。如果严格按双亲委派都交给公共父加载器加载，两个应用会互相覆盖冲突，而且单个应用无法独立热部署。

**解法**：Tomcat 为每个 Web 应用创建一个独立的 `WebAppClassLoader`，重写 `loadClass()`：
1. 核心 JDK 类（`java.*`、`javax.*` 等）**仍然先委派给父加载器**，守住安全底线；
2. 业务类与三方依赖**优先在自己应用的 `WEB-INF/classes` 和 `WEB-INF/lib` 中加载**；
3. 自己找不到，再向上委派给共享的 `CommonClassLoader`。

```java
// 子优先（Child-First）类加载器典型骨架
@Override
protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
    synchronized (getClassLoadingLock(name)) {
        Class<?> c = findLoadedClass(name);
        if (c == null) {
            // 1. 核心 JDK 类和宿主共享契约接口，必须交由父加载器保证安全与互操作性
            if (name.startsWith("java.") || name.startsWith("com.host.spi.")) {
                return super.loadClass(name, resolve);
            }
            // 2. 其余插件/应用类优先自己加载
            try {
                c = findClass(name);
            } catch (ClassNotFoundException e) {
                // 3. 自己找不到再回退父加载器
                c = super.loadClass(name, false);
            }
        }
        if (resolve) resolveClass(c);
        return c;
    }
}
```

#### 3. OSGi / Arthas / 热部署：网状委派与类卸载
OSGi 支持同级模块按 `Import-Package` / `Export-Package` 网状相互委派；热部署则通过抛弃旧 `ClassLoader`、新建 `ClassLoader` 加载新版字节码来实现替换。

### 9.7 类的卸载条件与热部署 Metaspace 泄漏

面试高频追问：**一个类满足什么条件才能从元空间卸载？**
必须同时满足三条严苛条件（JLS 12.7）：
1. 该类的**所有实例对象**都已被 GC 回收；
2. 加载该类的 **`ClassLoader` 实例本身**已被 GC 回收；
3. 该类对应的 **`java.lang.Class` 对象**在任何地方都没有被强引用（包括反射缓存的 `Method`/`Field`、静态注册表、未清理的 `ThreadLocal` 或 TCCL）。

因此，由 Bootstrap / Platform / AppClassLoader 加载的类在进程生命周期内几乎永不卸载；只有自定义类加载器加载的类（动态代理、Groovy 脚本、插件热部署）才可能卸载。只要宿主缓存里不小心多留了一个插件类的 `Method` 对象（`Method -> declaringClass -> ClassLoader`），就会把整个旧插件几百个类的元空间全部拉住无法回收！

---

## 10. JVM 工具与常用参数

线上排查问题最忌讳“拍脑袋”。这一章给出一套可以直接带去面试和值班的诊断工具箱，配上真实的 **`jstat -gcutil`、`G1/ZGC -Xlog:gc*` 和 `NMT summary` 原始输出逐列拆解**。

### 10.1 常用命令行与可视化工具速查

| 工具 | 核心用途 | 高频命令示例 |
|---|---|---|
| `jps` | 列出本机 Java 进程 PID 与参数 | `jps -lv` |
| `jstat` | 毫秒/秒级实时采样 GC、类加载、JIT 编译统计 | `jstat -gcutil <pid> 1000 10`（每秒 1 次，共 10 次） |
| `jstack` | 导出全量线程栈（查死锁、CPU 飙高、线程阻塞） | `jstack -l <pid> > thread.txt` |
| `jmap` | 查看堆直方图或导出 HPROF 堆转储 | `jmap -histo:live <pid> \| head -n 20`<br/>`jmap -dump:format=b,file=heap.hprof <pid>` |
| `jcmd` | **JDK 7+ 官方全能推荐工具**（覆盖 `jstat`/`jstack`/`jmap`/`jinfo` + NMT + JFR） | `jcmd <pid> GC.heap_info`<br/>`jcmd <pid> Thread.print -l`<br/>`jcmd <pid> VM.native_memory summary`<br/>`jcmd <pid> JFR.start duration=60s filename=rec.jfr` |
| `jinfo` | 查看运行中的生效 JVM 参数 | `jinfo -flags <pid>`（或 `jcmd <pid> VM.flags`） |

**三大线上/离线分析利器**：
- **Eclipse MAT（Memory Analyzer Tool）**：分析 `.hprof` 堆转储的绝对标准（Histogram / Dominator Tree / Path to GC Roots）；
- **Arthas（阿里开源）**：线上无重启热诊断（`dashboard`、`thread -n 3` 找最耗 CPU 线程、`trace` 定位慢方法、`watch` 查实时入参出参、`jad` 反编译线上代码）；
- **JFR（Java Flight Recorder）**：JDK 11+ 免费内置，性能损耗极低（< 1%），能把对象分配热点（`jdk.ObjectAllocationSample`）、GC 事件、锁竞争和 CPU 采样对齐到同一条时间轴上。

### 10.2 读懂真实 `jstat -gcutil` 输出与增量计算

线上怀疑 GC 异常，第一条零风险采样命令就是 `jstat -gcutil <pid> 1000 5`（每秒采样 1 次，连续 5 次）。下面是一份真实的 JDK 17 G1 服务输出：

```text
  S0     S1     E      O      M     CCS    YGC     YGCT    FGC    FGCT    CGC    CGCT     GCT
  0.00 100.00  68.42  41.20  94.85  91.12   142    1.845     0    0.000    12    0.084    1.929
  0.00 100.00  91.15  41.20  94.85  91.12   142    1.845     0    0.000    12    0.084    1.929
  0.00 100.00  12.30  43.85  94.85  91.12   143    1.861     0    0.000    12    0.084    1.945
  0.00 100.00  49.70  43.85  94.85  91.12   143    1.861     0    0.000    12    0.084    1.945
  0.00 100.00  86.10  43.85  94.85  91.12   143    1.861     0    0.000    12    0.084    1.945
```

**逐列看懂关键含义与隐藏坑**：
- `S0` / `S1`：两个 Survivor 区使用率（注意：在 **G1 下，所有 Survivor Region 合在一起按需动态申请，所以常看到 `S0=0.00, S1=100.00`**，这在 G1 里完全正常，别误以为 Survivor 满了！）；
- `E`（Eden）：第 2 秒涨到 `91.15%`，第 3 秒骤降到 `12.30%`，同时 `YGC` 从 `142` 跳到 `143`——说明第 2~3 秒之间发生了一次 Young GC；
- `O`（Old）：第 3 秒 Young GC 后老年代从 `41.20%` 涨到 `43.85%`，说明本次有部分对象晋升或分配了大对象；
- `M`（Metaspace）与 `CCS`（Compressed Class Space）：这里的百分比分母是**当前已提交（committed）容量**，不是 `-XX:MaxMetaspaceSize`！所以看到 `M=94.85%` 完全不必恐慌，用 `jstat -gc` 或 `jcmd <pid> GC.heap_info` 看绝对字节数才是正解；
- `YGC`/`YGCT`、`FGC`/`FGCT`、`CGC`/`CGCT`：分别代表 Young GC、Full GC、并发标记周期（Concurrent GC，如 Remark/Cleanup 停顿）的累计次数和累计耗时（单位：**秒**）；
- **算窗口增量，别看启动至今平均数**：第 2→3 秒 `YGC` +1，`YGCT` 从 `1.845` 增到 `1.861`，单次 Young GC 耗时 = **`0.016 s = 16 ms`**；如果每 3 秒一次 16 ms 的 Young GC，GC 停顿占墙钟比例约 `16 / 3000 ≈ 0.53%`，非常健康。

<!--lab:vm-sample-->

### 10.3 看懂统一 GC 日志（`-Xlog:gc*`）

JDK 9 起统一采用 **`-Xlog`** 替代旧版 `-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:...`。生产推荐配置（带轮转上限，防打满磁盘）：

```bash
-Xlog:gc*,safepoint:file=/logs/gc-%p.log:time,uptime,level,tags:filecount=5,filesize=50M
```

#### 1. G1 详细日志解读（开启 `gc+phases=debug`）

```text
[12.123s][info ][gc,start ] GC(18) Pause Young (Normal) (G1 Evacuation Pause)
[12.128s][debug][gc,phases] GC(18)   Pre Evacuate Collection Set: 0.12ms
[12.128s][debug][gc,phases] GC(18)   Merge Heap Roots: 0.18ms
[12.128s][debug][gc,phases] GC(18)   Evacuate Collection Set: 4.51ms
[12.128s][debug][gc,phases] GC(18)     Ext Root Scanning (ms): Min: 0.21, Avg: 0.24, Max: 0.29, Workers: 4
[12.128s][debug][gc,phases] GC(18)     Scan Heap Roots (ms):   Min: 0.45, Avg: 0.52, Max: 0.61, Workers: 4
[12.128s][debug][gc,phases] GC(18)     Object Copy (ms):       Min: 3.12, Avg: 3.25, Max: 3.48, Workers: 4
[12.128s][debug][gc,phases] GC(18)   Post Evacuate Collection Set: 0.85ms
[12.130s][info ][gc,heap  ] GC(18) Eden regions: 47->0(54)
[12.130s][info ][gc,heap  ] GC(18) Survivor regions: 5->6(7)
[12.130s][info ][gc,heap  ] GC(18) Old regions: 20->21
[12.130s][info ][gc,heap  ] GC(18) Humongous regions: 0->0
[12.130s][info ][gc       ] GC(18) Pause Young (Normal) (G1 Evacuation Pause) 72M->27M(128M) 6.331ms
[12.130s][info ][safepoint] Safepoint "G1CollectForAllocation", Time since last: 145020000 ns, Reaching safepoint: 18000 ns, At safepoint: 6412000 ns, Total: 6430000 ns
```

三步快速读日志：
1. **看摘要行**：`72M->27M(128M) 6.331ms`，回收前占 72 MB，回收后降到 27 MB，当前堆容量 128 MB，本次 STW 6.331 ms；
2. **看子阶段定位瓶颈**：`Object Copy` 占了 3.48 ms（主力开销）；如果 `Scan Heap Roots` 或 `Merge Heap Roots` 暴涨，说明老年代跨区脏卡太多；如果 `Max` 远大于 `Avg`，说明 Worker 负载严重倾斜或宿主机 CPU 争抢；
3. **对照安全点行**：`Reaching safepoint: 18000 ns`（0.018 ms，几乎瞬间停住），`At safepoint: 6.412 ms`（覆盖了 6.331 ms 的 GC）。如果看到 `Reaching safepoint` 高达几百毫秒，立刻去查第 5 章讲的可数循环或系统调度限流！

#### 2. JDK 21+ 分代 ZGC 日志速读

```text
[10.103s][info][gc] GC(5) Major Collection (Warmup)
[10.104s][info][gc] GC(5) Y: Pause Mark Start (Major) 0.140ms
[10.108s][info][gc] GC(5) Y: Pause Mark End 0.018ms
[10.108s][info][gc] GC(5) Y: Pause Relocate Start 0.009ms
[10.112s][info][gc] GC(5) O: Pause Mark End 0.012ms
[10.113s][info][gc] GC(5) O: Pause Relocate Start 0.008ms
[10.114s][info][gc] GC(5) Major Collection (Warmup) 140M(11%)->88M(7%) 0.011s
```

`Y:` 代表年轻代、`O:` 代表老年代。整次并发周期耗时 11 ms，但全部 5 次 STW 加起来仅 **`0.187 ms`**！排查 ZGC 延迟问题时，重点搜索 `Allocation Stall`（业务线程等内存的阻塞事件）。

<!--lab:vm-log-->

### 10.4 用 NMT（Native Memory Tracking）核对堆外总账

排查“堆很空但容器 RSS 暴涨”时，在启动参数加上 **`-XX:NativeMemoryTracking=summary`**（性能开销约 5% 以内），就可以用 `jcmd <pid> VM.native_memory summary scale=MB` 查出 HotSpot 内部每一块本地内存的去向。下面是一份真实的 NMT 输出样例：

```text
Native Memory Tracking:

Total: reserved=6142MB, committed=4685MB
-                 Java Heap (reserved=4096MB, committed=4096MB)
                            (mmap: reserved=4096MB, committed=4096MB)

-                     Class (reserved=1082MB, committed=94MB)
                            (classes #14820)
                            (Metadata:   reserved=64MB, committed=62MB)
                            (Class space: reserved=1018MB, committed=32MB)

-                    Thread (reserved=184MB, committed=42MB)
                            (thread #180)
                            (stack: reserved=180MB, committed=38MB)

-                      Code (reserved=248MB, committed=68MB)
                            (malloc=6MB #19210)
                            (mmap: reserved=242MB, committed=62MB)

-                        GC (reserved=386MB, committed=264MB)
                            (card table + RSet + mark bitmaps)

-                  Internal (reserved=52MB, committed=52MB)
                            (DirectByteBuffer / Unsafe / JVM internal malloc)

-                    Symbol (reserved=24MB, committed=24MB)
-    Native Memory Tracking (reserved=18MB, committed=18MB)
-                     Other (reserved=52MB, committed=27MB)
```

读懂 NMT 的三个关键点：
1. **分清 `reserved` 和 `committed`**：`reserved` 只是向操作系统申请的虚拟地址空间（比如 `Class space` 预留了 1018 MB），不消耗物理 RAM；**`committed`** 才是真正提交给进程使用的内存（接近实际物理内存上限）；
2. **用 `baseline` + `summary.diff` 抓增长凶手**：服务预热稳定后执行 `jcmd <pid> VM.native_memory baseline`，运行半小时后再执行 `jcmd <pid> VM.native_memory summary.diff scale=MB`，每一行后面都会直接标出 `+120MB` 这种增量，一眼锁定是 `Class`、`Thread`、`Internal` 还是 `GC` 在涨；
3. **NMT 的边界**：NMT 只追踪 HotSpot 自身管理的内存（包括 `Java Heap` 也在 Total 里，切勿重复相加！），它**看不到第三方 JNI 库直接调用 C `malloc()` 分配的内存**，也看不到 glibc 内存碎片。

### 10.5 生产必配启动参数与容器内存预算

以 **8 GiB 内存限制的 Docker / K8s 容器**部署 JDK 17 在线微服务为例，一套稳健的生产启动参数模板如下：

```bash
java \
  -Xms4g -Xmx4g \
  -XX:MetaspaceSize=256m -XX:MaxMetaspaceSize=512m \
  -XX:MaxDirectMemorySize=512m \
  -XX:+UseG1GC \
  -XX:MaxGCPauseMillis=100 \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/logs/heap.hprof \
  -Xlog:gc*,safepoint:file=/logs/gc-%p.log:time,uptime,level,tags:filecount=5,filesize=50M \
  -jar app.jar
```

**为什么要把 8 GiB 容器的 `-Xmx` 设为 4~5 GiB，而不是 7 GiB？**
算一笔真实的容器账（所有数字均为峰值工作集）：
- Java 堆（`-Xmx`）：`4,096 MB`
- 元空间（Metaspace）：`~300 MB`
- 直接内存（Netty / NIO DirectBuffer）：`~512 MB`
- 平台线程栈（250 线程 × 实际触及页约 256 KB~512 KB）：`~100 MB`
- JIT CodeCache：`~150 MB`
- G1 自身结构（RSet + 卡表 + 标记位图，约占堆的 10%）：`~400 MB`
- OS Page Cache / glibc / 监控 Agent：`~500 MB`
- **合计：约 `6.06 GiB`**，再留出 ~2 GiB 给流量突发和堆外波动，才能确保容器绝不会被 Linux OOM Killer 无声无息地 `kill -9`！

在容器环境也可以用 **`-XX:MaxRAMPercentage=60.0`** 替代写死的 `-Xmx`，让 JVM 自动读取 cgroup 内存上限按比例分配堆空间。

<!--lab:vm-budget-->

### 10.6 面试追问与常见坑

- **问：线上高峰期直接跑 `jmap -dump:live` 有什么严重后果？**
  - 答：三大生产风险：① **超长 STW 停顿**：4~8 GB 的堆做一次 Dump 往往导致全进程卡死数秒到数十秒，直接引发上游大面积超时雪崩；② **`:live` 参数会先强制触发一次 Full GC**；③ **磁盘打满**：生成的 `.hprof` 文件体积与堆占用相当，可能直接写爆容器根盘。正确姿势是提前配好 `-XX:+HeapDumpOnOutOfMemoryError`，手动 Dump 前必须先**摘除该节点流量**并确认磁盘余量。
- **问：`-Xms` 和 `-Xmx` 为什么要设成一样？**
  - 答：防止 JVM 在运行期根据内存压力动态向操作系统申请扩堆或归还缩堆——每次扩缩堆不仅伴随额外 GC 停顿，还会破坏 G1 收集器的停顿预测基线。

---

## 11. OOM 排查实战

OOM 是线上最常见也最致命的 JVM 故障。面试问“线上遇到 OOM 怎么排查”，千万别只答一句“看日志用 MAT”，要按 **“先定区域 → 区分泄漏还是溢出 → 拿现场追根路径 → 验证修复”** 的完整工程闭环回答。

### 11.1 先定区域：八类常见内存/线程异常对照表

| 首条证据 / 报错信息 | 耗尽的区域 | 常见根因 | 第一步排查动作 |
|---|---|---|---|
| `OutOfMemoryError: Java heap space` | Java 堆 | 内存泄漏（静态集合、`ThreadLocal`、未注销监听）或堆容量不足/一次性加载超大结果集 | `-XX:+HeapDumpOnOutOfMemoryError` + MAT 看 Dominator Tree 与 GC Roots |
| `OutOfMemoryError: GC overhead limit exceeded` | Java 堆（回收风暴） | JVM 花费 >98% 的时间做 GC 却回收不到 2% 的堆空间 | 同堆 OOM，几乎总是泄漏尾声或堆严重不足（关掉检查只会拖成更惨烈的假死） |
| `OutOfMemoryError: Requested array size exceeds VM limit` | 单数组长度上限 | 代码算错数组长度，超过 HotSpot 数组最大允许长度（约 `Integer.MAX_VALUE - 2`） | 检查集合扩容、长度计算溢出或恶意大报文参数 |
| `OutOfMemoryError: Metaspace` / `Compressed class space` | 元空间 / 压缩类空间 | 动态生成类失控（CGLIB `Enhancer` 未缓存、Groovy 脚本）或热部署类加载器泄漏 | `jstat -class` 看 `Loaded` 趋势；`jcmd <pid> VM.classloader_stats` |
| `OutOfMemoryError: Direct buffer memory` | 堆外直接内存 | `ByteBuffer.allocateDirect` / Netty `ByteBuf` 未释放、切片视图滞留大块缓冲，或配额过小 | 查 `-XX:MaxDirectMemorySize`、`BufferPoolMXBean`、Netty `ResourceLeakDetector` |
| `OutOfMemoryError: unable to create new native thread` | 系统线程数 / 堆外栈 | 线程池失控建过多线程，或触及 Linux `ulimit -u` / cgroup `pids.max` / 堆外内存耗尽 | `jstack` 按线程名前缀分组统计；查 `ulimit -u`、`pids.current/pids.max` 与 NMT |
| `StackOverflowError` | 单线程虚拟机栈 | 无出口死递归、循环依赖调用（如双向关联对象 `toString`/`hashCode` 递归） | 直接看异常栈顶循环重复的方法调用链 |
| **无 Java 报错，进程退出码 `137`** | 进程总 RSS 超过容器限额 | Linux 内核 **OOM Killer** 直接发 `SIGKILL`（`128 + 9 = 137`）强杀进程 | 查宿主机 `dmesg -T \| grep -i oom`、容器 `memory.events`，开启 NMT 查堆外增量 |

<!--lab:vm-oom-->

### 11.2 内存泄漏 vs 容量不足：排查第一道分水岭

在动手改代码或扩机器之前，必须先判断是**内存泄漏（Memory Leak）**还是**正常容量不足（Capacity Overflow）**：容量不足靠扩堆、限流或优化大对象就能解决，而内存泄漏扩再大堆也只是推迟爆炸时间。

**核心判据：拉出连续一段时间的老年代使用率曲线（`Old Used`）**
- **锯齿谷底单调抬升**：每次 Full GC 或 Mixed GC 完成后，回落到的最低点（谷底）一次比一次高，哪怕凌晨流量掉到零也降不下去 → **高度怀疑内存泄漏**；
- **随流量起伏、谷底平稳**：低峰期谷底一直稳定在 20%~30%，只是大促高峰期瞬时冲顶 → 往往是**堆容量不足、并发在途工作集过大或缓存预热**。

<!--lab:vm-valley-->

### 11.3 堆 OOM 排查标准五步法（MAT 实战）

1. **保现场**：生产启动参数务必提前配好 `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/logs/heap.hprof`。若需手动取证，先将该实例从负载均衡摘流，再执行 `jcmd <pid> GC.heap_dump /logs/heap.hprof`；
2. **看直方图（Histogram）**：用 MAT 打开 `.hprof`，按 Shallow Heap 排序。**切记：排第一的往往是 `byte[]`、`char[]`、`Object[]` 或 `HashMap$Node`，它们只是受害者/表象**，真正要找的是“谁攥着这几百万个数组不放”；
   - *实战技巧：做两次直方图差分*。假设业务未确认队列多了 2,000 个 `Order`（每张 24 B，浅大小增 48 KB），同时 `byte[]` 浅大小增了 8.24 MB（约 `2,000 × 4,112 B`），两者增量严丝合缝，就能立刻锁定是 `Order.detail` 数组在积压；
3. **看支配树（Dominator Tree）**：按 **Retained Heap（保留堆）** 降序排列。
   - **Shallow Heap（浅堆）**：对象自身占用的字节数（不含它引用的其他对象）；
   - **Retained Heap（保留堆）**：**如果剪断这个对象的引用，能跟着一起被 GC 回收掉的总字节数**。
   支配树会把真正吃内存的大户（比如某个无界静态 `ConcurrentHashMap`、积压的 `ArrayBlockingQueue` 或未清理的 `ThreadLocalMap`）直接顶到第一行！

<!--lab:vm-retained-->

4. **追 GC Roots 强引用路径（Path to GC Roots）**：右键支配树里排第一的大对象 → `Merge Shortest Paths to GC Roots` → 勾选 **`exclude all phantom/weak/soft etc. references`**（过滤掉弱/软/虚引用干扰，只保留强引用链），一路顺藤摸瓜就能看到精确到类名和字段名的泄漏源头：
   ```text
   GC Root (AppClassLoader -> OrderAuditService.class)
     └── static auditBuffer (ArrayList)
           └── elementData (Object[])
                 └── [i] -> Order -> detail (byte[4096])
   ```
5. **修复与压测验收**：常见泄漏代码包括——无界静态集合/本地缓存（必须换 Caffeine 并设 `maximumSize` 与过期时间）、线程池里的 `ThreadLocal` 漏写 `finally { remove(); }`、监听器/回调注册后未注销、未关闭的连接/流。修复后用同等流量压测，确认停止输入后经完整 GC 老年代谷底能回落到基线。

### 11.4 堆外直接内存隐蔽坑：16 字节切片视图锁死 1 MiB 内存

排查 `Direct buffer memory` OOM 时，有一个极隐蔽的坑：**业务缓存里只存了 16 字节的 `ByteBuffer`，却锁死了几百 MB 堆外内存！**

```java
// 危险写法：从 1 MiB 直接缓冲切出一个 16 字节视图并长期缓存
ByteBuffer big = ByteBuffer.allocateDirect(1024 * 1024); // 1 MiB 堆外内存
big.limit(16);
ByteBuffer slice = big.slice(); // 仅可见 16 字节，但内部 att 字段强引用着整个 big！
cache.add(slice);               // big 的 Cleaner 永远无法触发释放！
```

底层原理：`DirectByteBuffer.slice()` 创建的视图对象共享原始内存块，并在内部的 `att`（attachment）字段持有原始 `DirectByteBuffer` 的强引用。只要一个 16 字节的切片视图还留在缓存里，底层整块 1 MiB 堆外内存就绝不会通过 `Cleaner` 归还给操作系统。在 `java.nio.Bits.reserveMemory()` 额度用尽时，线程会先尝试触发 GC 等待清理（导致接口毛刺），重试失败后直接抛出 `Direct buffer memory`。

**修复方式**：如果只需要保留 16 字节摘要，必须拷贝到独立的堆内 `byte[16]` 数组再缓存，彻底切断对原始 `DirectByteBuffer` 的强引用；使用 Netty 时则严格遵守引用计数协议（`ReferenceCountUtil.release(buf)` 成对释放），测试环境开启 `-Dio.netty.leakDetection.level=PARANOID` 抓泄漏。

### 11.5 Metaspace 泄漏排查：为什么“同名类”也能撑爆元空间

如果监控发现 `jstat -class` 里 `Loaded` 不断上涨且 `Unloaded` 几乎不动，或者每次热部署/规则更新后 Metaspace 持续抬升：
1. **分清两种元空间泄漏**：
   - **动态生成新类名**：如 CGLIB `Enhancer.create()` 每次请求都新建代理类、Groovy/Aviator 脚本引擎未开启表达式缓存，导致单个 `AppClassLoader` 下类名带自增编号无限增长；
   - **旧类加载器无法卸载**：热部署/插件系统每次创建新的 `ClassLoader` 定义同名类，但宿主里残留了一条指向旧加载器的强引用（例如缓存了插件类的 `Method` 对象、`ThreadLocal`、未停止的定时线程、或线程 TCCL 没还原），导致整代旧加载器及其定义的几百个类永远卡在元空间里；
2. **排查命令**：用 `jcmd <pid> VM.classloader_stats` 按类加载器实例分组统计加载的类数量和元空间占用；如果看到同一个插件类加载器存在十几个历史实例，直接对堆 Dump 在 MAT 里搜该 `ClassLoader` 子类，沿 `Path to GC Roots` 找到滞留它的宿主字段；
3. **正确理解 Metaspace 的三个数值**：在弹性元空间（JEP 387）下，**`reserved`** 是虚拟地址预留、**`committed`** 是向 OS 提交的块（卸载后空闲块会暂留复用，不会立刻归零）、**`used`** 才是真实元数据用量——排查泄漏重点看 `used` 趋势，不要把 `reserved` 误当成物理内存占用。

### 11.6 堆很空却退出码 137：容器 OOM Killer 与线程创建失败

当应用日志里没有任何 `OutOfMemoryError`，容器却突然重启并报 `Exit Code 137`：
1. **确认是否 OOM Killer**：查宿主机 `dmesg -T | grep -i -E 'oom|killed'` 或容器事件 `cat /sys/fs/cgroup/memory.events`（看 `oom_kill` 计数是否增加）；
2. **用 NMT 锁定 JVM 内部堆外增长**：启动加 `-XX:NativeMemoryTracking=summary`，预热后执行 `jcmd <pid> VM.native_memory baseline`，运行一段时间后执行 `jcmd <pid> VM.native_memory summary.diff scale=MB`，看 `Class`、`Thread`、`Code`、`GC`、`Internal` 哪一项在持续上涨；
3. **NMT 正常但 RSS 还在涨**：说明内存泄漏发生在 **JVM 之外的本地库（JNI / C 层面）**——典型元凶包括 `java.util.zip.Deflater`/`Inflater` 用完没调 `end()`（底层 zlib `malloc` 泄漏）、JNI 图像/加密库泄漏，或 Linux glibc `malloc` 多线程 Arena 内存碎片（可尝试配置 `MALLOC_ARENA_MAX=2` 或切换 `jemalloc` 验证，并用 `pmap -x <pid>` 查看匿名大内存段）；
4. **平台线程创建失败（`unable to create new native thread`）**：别盲目调小 `-Xss`！先查容器 cgroup v2 的 `pids.current` 与 `pids.max`（注意：JVM 自身 GC/JIT/监控线程和同容器辅助进程也占 `pids.current` 名额），再 `jstack` 看是否线程池无界扩张或下游阻塞导致线程堆积。

### 11.7 联动高频题：线上 CPU 突然飙到 100% 怎么排查？

面试常把 CPU 100% 和 OOM 放在一起考，标准四步法必须脱口而出：
1. **`top`**：找到 CPU 占用最高的 Java 进程 PID；
2. **`top -Hp <pid>`**：按 `P` 按 CPU 排序，找到进程内最耗 CPU 的线程十进制 TID；
3. **`printf "%x\n" <tid>`**：把十进制 TID 转成小写十六进制（如 `0x1a3f`）；
4. **`jstack <pid> | grep -A 30 "nid=0x1a3f"`**：定位该线程正在执行的栈帧（或直接用 Arthas `thread -n 3` 一键出结果）：
   - 如果是**业务线程**：看是不是死循环、高频正则回溯、`HashMap` 并发死链（JDK 7）或疯狂序列化/压缩；
   - 如果是 **`GC Thread` / `G1 Conc#`**：说明堆内存快见底了，JVM 正在疯狂 Full GC 救火，立刻切入上面的堆 OOM 排查流程！

---

## 12. JVM 调优思路与案例

JVM 调优不是在网上搜一套“神级参数”粘进启动脚本，而是 **“明确量化目标 → 采集基线数据 → 定位真实瓶颈 → 单变量实验 → 压测验收与回滚预案”**。工程实践里，80% 的 GC 问题是业务代码制造出来的（无界缓存、大对象拷贝、下游慢导致在途请求堆积），调参数只能锦上添花或争取止损时间。

### 12.1 吞吐量、延迟与内存的三角权衡

| 优化目标 | 核心指标 | 调优方向 |
|---|---|---|
| **高吞吐** | 业务时间占总运行时间比例（如 >99%）、QPS | Parallel GC、适当加大堆减少 GC 频率 |
| **低延迟** | P99 / P999 响应时间、单次最大 STW | G1（合理设 `MaxGCPauseMillis`）或 JDK 21+ 分代 ZGC |
| **低内存** | 容器 RSS 占用 | 严控 `-Xmx`、避免大堆元数据开销、及时释放无用引用 |

**两个极易踩的指标陷阱**：
1. **不要把“平均停顿”当成“用户体验”**：一分钟内总停顿同样是 200 ms，分散成 20 次 10 ms 和集中成 1 次 200 ms，吞吐量完全相同，但后者会直接打穿接口的 100 ms P99 SLA；
2. **不要把 `P99(业务) + P99(下游) + P99(GC)` 直接相加当成端到端 P99**：分位数不具备可加性，不同分位点往往来自完全不同的请求，必须按单请求的完整时间线计算。

<!--lab:vm-tail-->

### 12.2 五步调优法与常见症状对策表

1. **定目标**：把“感觉接口有点抖”量化为可验收的 SLA（例如：“4 核 8 GB 容器，峰值 3,000 QPS 下 P99 < 80 ms，Young GC < 30 ms，Full GC = 0”）；
2. **采基线**：开启 `-Xlog:gc*,safepoint,gc+age=trace`，配合 `jstat`、JFR 与应用 RT/CPU/队列监控，记录当前基线数据；
3. **找症状**：对照下表定位真正拖后腿的环节；
4. **单变量对照**：**每次只改一个参数或一处代码**，在相同流量和预热条件下跑对照实验（一次改五个参数，变好变坏根本不知道谁起作用）；
5. **固化与回滚**：确认收益达标且无副作用（无 RSS 飙升、无吞吐下跌）后上线，并保留一键回滚的旧配置。

| 观测现象 | 常见根因 | 针对性对策 |
|---|---|---|
| **Full GC 频繁** | 内存泄漏、过早晋升、大对象频繁分配、显式 `System.gc()` | 先排除泄漏；非泄漏则检查 Survivor 与动态年龄阈值、排查 Humongous 大对象；慎用 `-XX:+DisableExplicitGC`（需确认无依赖它触发堆外回收的旧代码） |
| **Young GC 过于频繁** | Eden 偏小，或请求链路临时对象分配速率过高 | Parallel 可适当调大 `-Xmn`；**G1 切忌强行用 `-Xmn` 锁死年轻代**（会废掉 G1 停顿时间预测自适应，应通过调宽 `MaxGCPauseMillis` 或加大总堆让 G1 自己扩 Eden）；代码层减少无效集合拷贝 |
| **单次 STW 过长** | 大堆配 Parallel、G1 发生 `To-space exhausted` 或 Humongous 碎片 | 切换 G1 或 JDK 21+ 分代 ZGC；G1 适当调大 `-XX:G1HeapRegionSize` 或留足堆余量 |
| **过早晋升（老年代稳步上涨）** | Survivor 太小或下游变慢导致在途请求活过多次 Minor GC | 先查下游耗时与在途数；固定新生代时适当调小 `-XX:SurvivorRatio` 扩大 Survivor，但需观察 Eden 缩小后 Young GC 频率变化 |

<!--lab:vm-eden-->

### 12.3 两个高频实战计算模型

#### 模型一：排队论视角——一次 50 ms 的短暂停如何制造 0.5 秒的长队？
假设服务请求到达速率 $\lambda = 2,000\text{ req/s}$，系统满载最大处理能力 $\mu = 2,200\text{ req/s}$（平时有 200 req/s 的富余能力）：
- 发生一次 **50 ms** 的 STW 暂停，暂停期间外部客户端照常发请求，队列里瞬间积压了 `2,000 × 0.05 = 100` 个请求；
- 恢复运行后，系统每秒最多只能**净消化** `2,200 - 2,000 = 200` 个积压请求；
- 因此把这 100 个积压彻底排空需要 **`100 / 200 = 0.5 秒`**！
- **启示**：如果把收集器换成 ZGC 把停顿压到 1 ms，但 ZGC 的读写屏障多吃了 15% CPU，导致系统最大处理能力 $\mu$ 从 2,200 跌到了 1,950（低于到达速率 $\lambda = 2,000$），队列反而会无限堆积最终雪崩！这就是为什么选型必须同时看**停顿**和**剩余吞吐余量**。

#### 模型二：并发余量（Headroom）与大批量聚合防 Humongous
无论是 G1 的并发标记还是 ZGC 的并发迁移，都必须**在堆彻底写满前**跑完并发阶段。如果老年代净增长 80 MiB/s，而一轮并发标记 + Mixed GC 需要 3 秒才能开始腾出空间，启动并发周期时堆里至少要留出 `80 × 3 = 240 MiB` 以上的空闲余量（再加尖峰和疏散预留），否则必然触发 Full GC 或 Allocation Stall。

同样地，业务里常见“把 300 条 4 KB 订单合并成一个大 `byte[]` 批量写出”的优化：`300 × 4 KB = 1.2 MB`，在 1 MB 的 G1 Region 下直接超过半区（512 KB）甚至跨 2 个连续 Region，如果 50 批同时在重试就会吃掉 100 MB 连续区！把它拆成 **每批 120 条（约 493 KB < 512 KB）** 并给在途总字节设硬上限，就能彻底绕开 Humongous 分配，避免大对象碎片拖垮整个堆。

<!--lab:vm-headroom-->

### 12.4 实战案例复盘：排查故障别急着让 GC 背锅

线上故障里最常见的误判，就是“看到监控面板上 GC 曲线有个尖峰，恰好和网关 P99 同一分钟升高，就拍板切垃圾收集器”。下面通过跨书实训工单 417，演示怎么用毫秒级时间戳和区间并集严谨地给 GC 定责。

### 工单 417 · 一张延迟曲线能给垃圾回收定责吗 {#case-417}

工单 417 的订单服务在一次 100 ms 的超时后仍然执行了数据库操作。一位同事截到一张图，图上 GC 暂停的尖峰恰好和网关的 p99 同一分钟升高。他据此准备切换垃圾收集器。我们拿同一轮演练的原始事件做一次复核。

#### 从分钟缩到毫秒，再从毫秒缩到交集

服务启动时记录了 JVM 正常运行时长和应用单调时钟的对应点。映射后，请求开始时刻对应 JVM 启动后 512.000 s，以下均取相对该点的毫秒数（假设对齐误差不超过 1 ms）。这里的并发标记只列工作区间，不包含另列的暂停。

| 事件 | 开始 (ms) | 结束 (ms) | 证据来自哪里 |
|---|---:|---:|---|
| 应用等审核返回 | 10 | 40 | 调用链跟踪 |
| 工作线程可运行但没得到 CPU | 40 | 100 | 操作系统调度跟踪 |
| 一次年轻代暂停 | 12 | 18 | GC 日志 |
| 并发标记工作 | 21 | 76 | GC 日志 |
| 一次重新标记暂停 | 76 | 79 | GC 日志 |
| 与重新标记关联的整个安全点 | 75 | 80 | 安全点日志 |
| 另一次年轻代暂停 | 115 | 143 | GC 日志 |

依次回答三个关键问题：

1. **网关超时前（0~100 ms）到底有多少 GC 暂停？**
   取暂停集合与 `[0, 100)` 的交集并去重：`12–18`（6 ms）和覆盖了 `76–79` 的完整安全点 `75–80`（5 ms）不能重复计费，合计 **11 ms**。至于 `115–143` 那次 28 ms 的显眼长暂停，发生在 100 ms 超时之后，根本解释不了这次超时。
2. **在线程已就绪却卡住的 60 ms（40~100 ms）里，GC 占了多少？**
   与安全点窗口相交的只有 `75–80`，共 **5 ms**。并发标记的 55 ms 里业务线程本来是可以运行的（最多竞争 CPU 带宽），把它全算成 STW 停顿是典型误判。
3. **如果抹掉这 5 ms 暂停，请求就一定快 5 ms 吗？**
   不一定。如果容器 CPU 配额从 25 ms 到 100 ms 一直处于被限流（CFS Throttling）状态，就算抹掉 `75–80` 这 5 ms 安全点，工作线程依然要等到 100 ms 才能拿到 CPU。区间重叠只能给出“可能影响的上界”，不能替代对照验证。

用一段短代码精确计算左闭右开区间的并集覆盖长度（避免嵌套窗口重复计费）：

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
print(covered((0, 100), pauses))   # 11
print(covered((40, 100), pauses))  # 5
assert covered((40, 100), [(20, 40), (100, 101)]) == 0
assert covered((40, 100), [(0, 200), (50, 60)]) == 60
```

<!--lab:vm-case-->

#### 再看一次“堆快满了”的日志

同一个 G1 服务的堆上限是 2 GiB，下面是相邻三次年轻代回收记录（间隔指上次暂停结束到本次暂停开始）：

| 暂停 | 距上次结束间隔 | 回收前 | 回收后 | 暂停时长 |
|---|---:|---:|---:|---:|
| A | — | 1,760 MiB | 760 MiB | 6 ms |
| B | 0.50 s | 1,780 MiB | 780 MiB | 7 ms |
| C | 0.25 s | 1,800 MiB | 790 MiB | 8 ms |

- 从 A 后到 B 前，净分配 `1,020 MiB / 0.50 s ≈ 2,040 MiB/s`；B 后到 C 前同样分配 1,020 MiB，间隔却减半，分配速率翻倍到 **`≈ 4,080 MiB/s`**。如果保持 8 ms 暂停每 250 ms 应用时间发生一次，暂停占墙钟比例约为 `8 / (250 + 8) ≈ 3.1%`；
- 回收后占用从 760 升到 790 MiB **不足以证明内存泄漏**：单次 Young GC 不回收老年代垃圾，晋升、缓存预热或排队任务都会抬高这个读数。要判断是否泄漏，必须在相近负载下看完整回收后的长期谷底趋势并结合堆转储确认保留路径。

#### 做一次能区分假设的单变量复测

在演练环境开启 GC 与安全点日志：

```text
-Xlog:gc*,safepoint:file=order-gc.log:uptimemillis,level,tags:filecount=4,filesize=16M
```

用相同请求序列和预热条件做两组对照实验：第一组只减少审核结果的临时对象拷贝，第二组只放宽容器 CPU 预算。如果减少分配后暂停更稀疏但超时数几乎没动，而第二组使就绪等待立刻消失，就证明这次超时的主因是 CPU 调度限流，切垃圾收集器根本治不了本。

最后记住一条统计学红线：**不能直接拿“网关 p99（140 ms）减去 GC p99（28 ms）= 112 ms”向业务方承诺收益**——两个分位数来自不同事件集合，慢请求与长暂停未必一一配对，必须按单请求时间线对齐并复测新分布。

> **跨书实训 3 / 8**　[上一篇 · 调用方超时以后，谁还在执行扣库存](02-Java并发编程.md#case-417)　·　[下一篇 · 没有收到提交回执，如何找回那笔订单](06-MySQL.md#case-417)

---

## 13. 高频自测题与参考资料

### 13.1 全书分主题自测表

先遮住右侧“核心要点”口头作答，再核对检查；能顺畅答对八成以上并讲清“为什么”，校招 JVM 这一关就稳了。

| 主题 | 高频面试题 | 核心要点 |
|---|---|---|
| 内存区域 | 运行时数据区分哪几块？哪些共享？ | 堆、方法区（元空间）、CodeCache 共享；虚拟机栈、本地方法栈、程序计数器私有；直接内存常一并考察 |
| 内存区域 | 哪个区域唯一不会 OOM？ | 程序计数器（只存指令偏移量，大小固定） |
| 内存区域 | 元空间和永久代的区别？ | 元空间在本地内存（JDK 8+），取代堆内永久代；字符串常量池与静态变量 JDK 7 已迁入堆 |
| 内存区域 | 栈帧里包含什么？`long` 占几槽？ | 局部变量表（`long`/`double` 占 2 槽，实例方法 0 槽为 `this`）、操作数栈、动态链接、方法返回地址 |
| 对象 | `new` 一个对象的五步流程？ | 类加载检查 → 分配内存（TLAB/指针碰撞/空闲列表）→ 零值初始化 → 设置对象头 → 执行 `<init>` |
| 对象 | 64 位 Mark Word 里存了什么？为什么年龄上限是 15？ | 哈希码（31 bit）、GC 年龄（**4 bit，最大 15**）、锁标志位（2 bit）、偏向/轻量/重量级锁指针 |
| 对象 | 为什么 32 GB 以上指针压缩会失效？ | 4 字节压缩指针寻址 $2^{32}$ 个位置 × 8 字节对象对齐 = 32 GB 上限（`base + (oop << 3)`） |
| 对象 | 逃逸分析能做什么优化？ | 标量替换（主力，拆成基本类型放寄存器/栈，不建堆对象）、锁消除 |
| GC 基础 | 怎么判断对象可回收？GC Roots 有哪些？ | 可达性分析；栈局部变量、静态变量、常量、JNI、活跃线程与同步锁对象 |
| GC 基础 | 四种引用的回收时机？ | 强永不收、软内存不足才收、弱下一次 GC 必收、虚 `get()` 为 `null` 仅作回收通知 |
| GC 基础 | OopMap 和安全点的作用？ | OopMap 精确标出栈/寄存器里的引用位置；安全点让线程协作暂停进入 STW（注意 `int` 可数循环 TTSP 坑） |
| GC 算法 | 三种基础 GC 算法的优缺点？ | 清除有碎片；复制无碎片但依赖低存活率（Cheney BFS + 转发指针）；整理无碎片利用率 100% 但移动耗时 |
| GC 算法 | 卡表/记忆集解决什么问题？ | 写后屏障标记跨代/跨区引用所在的 512B 脏卡（`addr >> 9`），Minor GC 免扫整个老年代 |
| GC 算法 | 三色标记漏标的条件与解法？ | 同时满足“黑→白新引用”且“灰失去白引用”；CMS 用**增量更新**破条件 1，G1 用 **SATB（写前屏障记旧值）**破条件 2 |
| 收集器 | G1 的 RSet 怎么工作？为什么停顿可预测？ | Points-Into 结构（Sparse/Fine/Coarse 三级）+ 并发细化；按回收价值排序老区，在 `MaxGCPauseMillis` 预算内做 Mixed GC |
| 收集器 | ZGC 怎么实现亚毫秒停顿？JDK 21 分代 ZGC 改了什么？ | 6 阶段并发 + 着色指针 + 读屏障自愈；JDK 21 分代 ZGC **取消多重映射**，划分年轻/老年代，引入写屏障与记忆集 |
| 收集器 | Shenandoah 和 ZGC 的核心区别？ | Shenandoah 用 **LRB 读屏障** + 对象头 Mark Word 转发指针（强 To-Space 不变式），支持指针压缩和 32 位 |
| 分配策略 | 动态年龄判定怎么算？G1 Humongous 为什么浪费空间？ | Survivor 中 Age 1~k 累计严格超过 `TargetSurvivorRatio`（默认 50%）则 Age ≥ k 晋升；G1 大于半个 Region 独占整区（如 4 MB 区存 2.1 MB 浪费 1.9 MB） |
| 类加载 | 准备和初始化的区别？`<clinit>` 失败会怎样？ | 准备设零值（编译期 `final` 常量直接赋值），初始化加锁执行 `<clinit>()`；首次失败抛 `ExceptionInInitializerError`，后续全抛 `NoClassDefFoundError` |
| 类加载 | 怎么打破双亲委派？举两个真实例子 | JDBC/SPI 用**线程上下文类加载器（TCCL）**反向委派；Tomcat 重写 `loadClass()` 实现子优先隔离 |
| 诊断工具 | 查 GC、线程、堆、堆外分别用什么命令？ | `jstat -gcutil`、`jstack`、`jcmd GC.heap_dump`、`-Xlog:gc*`、NMT（`VM.native_memory summary.diff`） |
| OOM 排查 | 堆 OOM 怎么分泄漏还是溢出？怎么找泄漏代码？ | 看老年代完整回收后谷底是否单调抬升；MAT 看 Dominator Tree（Retained Heap）+ Path to GC Roots（排除弱引用） |
| 调优 | JVM 调优的正确步骤是什么？ | 量化目标 → 采基线日志 → 定位瓶颈 → 单变量对照实验 → 压测验收与回滚预案 |

### 13.2 深度追问自测（先口述，再核对参考要点）

1. **三色标记与并发**：为什么 G1 选 SATB 而 CMS 选增量更新？如果并发标记期间新分配了一个对象，SATB 怎么保证它不被误删？
   - *要点*：增量更新在 Remark 阶段需要重新深度扫描变灰的黑色对象，耗时不可控；SATB 只需排空写前屏障记录的旧值队列，STW 更可控（代价是略多浮动垃圾）。并发期间新分配的对象位于区域 `TAMS` 指针之上，默认隐式标黑存活。
2. **动态年龄与过早晋升**：Survivor 容量 10 MB，`TargetSurvivorRatio=50`，某次 Minor GC 后 Age 1/2/3 各占 2 MB，下一轮会发生什么？
   - *要点*：目标容量 5 MB，Age 1~3 累计 6 MB > 5 MB，触发动态年龄判定，下轮阈值直接降为 3，下一轮 Minor GC 时所有 Age ≥ 3 的对象全部晋升老年代。
3. **收集器演进**：JDK 21 分代 ZGC 相比经典 ZGC 最大的两个架构变化是什么？为什么说线上容器里传统 ZGC 的 RSS 指标容易让人误判？
   - *要点*：经典 ZGC 用 3 份虚拟地址**多重映射**映射到同一物理页（导致 `top`/`ps` 统计的 RSS 虚高 3 倍）且无分代；JDK 21 分代 ZGC 彻底**取消多重映射**，并划分年轻/老年代、引入**写屏障 + 记忆集**，大幅降低分配停顿和 CPU 开销。
4. **类加载与容器**：为什么宿主缓存里多留了一个插件类的 `Method` 对象，就会导致热部署时 Metaspace 持续泄漏？
   - *要点*：类卸载要求该类的所有实例、`ClassLoader` 和 `Class` 对象全部不可达。`Method` 内部强引用着 `declaringClass`，`Class` 强引用着定义它的 `ClassLoader`，一条 `Method` 缓存就能把整代旧插件几百个类的元空间全部锁死。
5. **容器 OOM（Exit Code 137）**：8 GB 容器配了 `-Xmx6g`，日志里没打 `OutOfMemoryError` 进程就被杀了，怎么定位是哪块内存超标？
   - *要点*：先用 `dmesg` / `memory.events` 确认 Linux OOM Killer；启动加 `-XX:NativeMemoryTracking=summary`，用 `jcmd <pid> VM.native_memory baseline` 和 `summary.diff` 排查 Metaspace、Thread、CodeCache、GC RSet、DirectBuffer；若 NMT 稳定则用 `pmap` 排查 JNI/zlib/glibc 堆外分配。

### 13.3 考前 15 分钟速记框架

- **内存区域**：堆与元空间共享，栈与 PC 私有；PC 唯一不 OOM，元空间与直接内存均在本地内存须设上限；
- **对象一生**：加载检查 → TLAB/堆分配 → 零值 → 64 位对象头（Mark Word 4 bit 年龄 / 压缩指针 32 GB 线）→ `<init>`；不逃逸靠 C2 标量替换免堆分配；
- **垃圾回收**：GC Roots + OopMap/安全点 + 四种引用；新生代复制、老年代整理；512B 卡表防全堆扫、写屏障（增量更新 / SATB）防漏标；
- **收集器选型**：吞吐选 Parallel，通用默认 G1（RSet + Mixed GC），超大堆极低延迟上 JDK 21+ 分代 ZGC（取消多重映射 + 读写屏障）；
- **分配与类加载**：动态年龄防过早晋升，G1 半区防 Humongous 碎片；五阶段 + `<clinit>` 并发锁 + 双亲委派保安全，SPI 用 TCCL、Tomcat 重写 `loadClass()` 打破；
- **排查与调优**：先看报错定区域，泄漏盯老年代谷底抬升 + MAT 支配树追 GC Roots；调优先量化、采基线、单变量验证。

### 13.4 参考资料

- 周志明《深入理解 Java 虚拟机（第 3 版）》——JVM 底层原理经典中文教材
- [Java Virtual Machine Specification (SE 17)](https://docs.oracle.com/javase/specs/jvms/se17/html/index.html) & [Java Language Specification (SE 17)](https://docs.oracle.com/javase/specs/jls/se17/html/index.html)——字节码、栈帧、类加载与初始化权威规范
- [Oracle JDK 21 Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/)——G1 / ZGC / Parallel 官方调优文档
- [Oracle JDK 17 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/17/troubleshoot/)——诊断工具、NMT 与 OOM 排查官方手册
- [JEP 363 (移除 CMS)](https://openjdk.org/jeps/363)、[JEP 377 (ZGC 转正)](https://openjdk.org/jeps/377)、[JEP 379 (Shenandoah)](https://openjdk.org/jeps/379)、[JEP 439 (分代 ZGC)](https://openjdk.org/jeps/439)、[JEP 474 / 490 (ZGC 默认与唯一分代模式)](https://openjdk.org/jeps/490)、[JEP 450 / 519 (紧凑对象头)](https://openjdk.org/jeps/519)
- [Arthas 官方文档](https://arthas.aliyun.com/doc/)——线上无重启诊断实战工具
