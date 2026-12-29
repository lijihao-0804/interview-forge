# JVM：内存区域、垃圾回收与类加载

> 目标读者：已学完《Java 核心》《Java 并发编程》、准备大厂校招或夯实底层功底的 Java 后端同学。  
> 适用版本：以 **HotSpot JDK 17（LTS）** 为主，同时标注 JDK 8 历史考点与 JDK 21/24 新特性（如分代 ZGC、紧凑对象头）。  
> 阅读方式：第一遍按顺序通读第 2~12 章；面试冲刺重点复习第 3、6、7、9、11 章；考前直接刷第 13 章自测表。  
> 配套关系：并发课里的 JMM、锁升级、`ThreadLocal` 会在这里看到 HotSpot 底层实现；本课专注 JVM 运行时，不重复讲 Java 语法。

## 1. 怎么用这份笔记

- **先搭骨架**：第 2~4 章讲清运行时数据区和对象的一生，这是后面所有 GC 和 OOM 讨论的地基；
- **吃透核心**：第 5~9 章是 JVM 面试主战场（可达性分析、GC 算法、G1/ZGC 收集器、分代晋升、类加载与双亲委派），不仅要记住结论，还要能讲清设计动机和工程代价；
- **会查会调**：第 10~12 章给出真正在线上用得上的命令（`jstat`/`jmap`/`jstack`/`jcmd`）、GC 日志读法、OOM 排查路径和调优方法论；
- **边看边练**：文内嵌有交互演示模块和可直接用 `javac --release 17` / `java` 跑通的短小示例，亲手试一遍比死记硬背有效得多。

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

JVM 是 Java 后端面试中区分度最高的一块内容。它考察的不是你会不会写业务代码，而是你清不清楚“代码跑起来之后，内存从哪来、对象怎么生和死、类怎么加载、线上出问题怎么定位”。

### 2.1 高频考点与面试权重

| 主题 | 大厂高频考点 | 面试权重 |
|---|---|---|
| 运行时数据区 | 堆/栈/方法区划分、元空间 vs 永久代、直接内存、哪些区域会 OOM | ★★★★★ |
| 对象生命周期 | `new` 的五步流程、对象头 Mark Word、指针压缩、逃逸分析 | ★★★★ |
| 存活判定 | 可达性分析、GC Roots、安全点与 OopMap、四种引用 | ★★★★ |
| GC 算法 | 标记-清除/复制/整理、分代假说、卡表/记忆集、三色标记与漏标 | ★★★★ |
| 垃圾收集器 | Parallel、CMS、G1、ZGC 原理对比与选型决策 | ★★★★★ |
| 分配与晋升 | TLAB、Eden 优先、大对象、动态年龄判定、空间分配担保 | ★★★ |
| 类加载机制 | 五阶段生命周期、主动/被动引用、双亲委派与打破方式（SPI/Tomcat） | ★★★★ |
| 工具与参数 | `jps`/`jstat`/`jmap`/`jstack`/`jcmd`、`-Xlog:gc*`、堆外内存预算 | ★★★★ |
| OOM 排查 | 堆/栈/元空间/直接内存 OOM 定位流程、泄漏 vs 溢出判据 | ★★★★ |
| JVM 调优 | 吞吐/延迟/内存权衡、GC 日志分析、单变量验证方法论 | ★★★★ |

### 2.2 知识体系总览

```mermaid
flowchart TD
    root["JVM 核心体系"] --> a["运行时数据区"]
    root --> b["对象生命周期"]
    root --> c["垃圾回收 GC"]
    root --> d["类加载机制"]
    root --> e["诊断与调优"]
    a --> a1["堆 / 虚拟机栈 / 元空间 / 直接内存"]
    b --> b1["创建流程 / 内存布局 / 访问定位"]
    c --> c1["存活判定 / 三大算法 / G1 与 ZGC"]
    d --> d1["加载五阶段 / 双亲委派 / SPI 与热部署"]
    e --> e1["jstat 与 jmap / OOM 排查 / 参数调优"]
```

### 2.3 三句话建立底层直觉

1. **先问内存归属，再谈问题**：遇到任何 JVM 现象，先确认这块数据在堆、栈、元空间还是堆外直接内存，以及谁持有它的引用；
2. **GC 的本质是按对象寿命分类处理**：绝大多数对象朝生夕灭，新生代用复制算法快进快出，老年代用整理/并发算法低频回收，不同收集器只是调度节奏和停顿代价的权衡；
3. **参数永远服务于业务目标**：吞吐量、单次停顿、内存占用三者不可兼得，没有放之四海而皆准的“神级参数”，必须先测量再调整。

### 2.4 面试回答的三个层次

校招面试不要只背一句定义，尽量按**“机制 → 为什么 → 边界/代价”**三层展开：

- **类加载**：先答“加载→验证→准备→解析→初始化”与双亲委派，再答“为什么 JDBC/Tomcat 需要打破双亲委派、怎么打破（TCCL / 重写 `loadClass`）”；
- **GC 原理**：先答“可达性分析 + 三色标记”，再答“并发标记漏标的两个条件、SATB 和增量更新分别拦哪一条、浮动垃圾的代价”；
- **OOM 排查**：先区分报错指向哪个区域，再答“如何用 `-XX:+HeapDumpOnOutOfMemoryError` 或 `jmap` 拿现场、用 MAT 沿 GC Roots 找泄漏链”。

### 2.5 常见边界与面试追问

**问：JMM（Java 内存模型）和 JVM 运行时数据区有什么区别？**

答：两者完全不是同一层面的概念。
- **JMM** 是 Java 语言规范层面的**并发抽象模型**：它通过主内存、工作内存和 happens-before 规则，解决“一个线程的写操作何时对另一个线程可见”以及指令重排序问题，与物理内存怎么分区无关；
- **JVM 运行时数据区**是 **HotSpot 虚拟机的内存实现结构**：它把进程内存划分为堆、虚拟机栈、本地方法栈、方法区（元空间）、程序计数器，回答的是“对象、栈帧、类信息分别存放在哪”。

面试里把两者混为一谈是常见扣分点，记住一句话：**JMM 管线程间可见性，运行时数据区管数据存放位置**。

---

## 3. 运行时数据区

JVM 在执行 Java 程序时，会把管理的内存划分为几个职责明确的区域。面试开场常考：“画出 JVM 运行时数据区，说明哪些线程共享、哪些私有、哪些会 OOM。”

### 3.1 运行时数据区总览

```mermaid
flowchart TD
    subgraph 线程共享
        heap["堆 Heap<br/>对象实例 / 数组 / 字符串常量池"]
        metaspace["方法区（元空间 Metaspace）<br/>类元信息 / 运行时常量池 / 方法字节码"]
        dm["直接内存 Direct Memory<br/>NIO DirectByteBuffer（堆外，常一并考察）"]
    end
    subgraph 线程私有
        pc["程序计数器 Program Counter"]
        vms["虚拟机栈 VM Stack<br/>栈帧：局部变量表 / 操作数栈 / 动态链接 / 返回地址"]
        nms["本地方法栈 Native Method Stack"]
    end
```

| 区域 | 线程归属 | 存放内容 | 可能抛出的异常 |
|---|---|---|---|
| 程序计数器 | 线程私有 | 当前线程**下一条**要执行的字节码指令地址 | **唯一不会 OOM** |
| 虚拟机栈 | 线程私有 | 每个方法调用对应一个栈帧 | `StackOverflowError` / `OutOfMemoryError` |
| 本地方法栈 | 线程私有 | 执行 `native` 方法所需的栈空间（HotSpot 中与虚拟机栈合二为一） | 同虚拟机栈 |
| 堆（Heap） | 线程共享 | 对象实例、数组、字符串常量池（JDK 7+）、静态变量实例（JDK 7+） | `OutOfMemoryError: Java heap space` |
| 方法区（元空间） | 线程共享 | 类元信息（Klass）、运行时常量池、方法字节码、JIT 编译代码等 | `OutOfMemoryError: Metaspace` |
| 直接内存 | 线程共享 | `ByteBuffer.allocateDirect`、Netty 堆外内存（不属于规范内运行时数据区） | `OutOfMemoryError: Direct buffer memory` |

记忆窍门：**线程私有的都和“执行进度与调用现场”有关，线程共享的都和“数据与类元数据存储”有关。**

### 3.2 虚拟机栈与栈帧

每个线程启动时都会分配一个私有的虚拟机栈（大小由 `-Xss` 控制，x64 Linux 默认通常为 1 MB）。每调用一个方法就压入一个**栈帧（Stack Frame）**，方法返回或抛出未捕获异常时栈帧弹出。

一个栈帧包含四部分：

| 组成部分 | 作用 | 细节与考点 |
|---|---|---|
| 局部变量表 | 存放方法参数和方法内局部变量 | 以槽（Slot，32 位）为单位；`long`/`double` 占 2 个槽；实例方法的 0 号槽固定存放 `this` |
| 操作数栈 | 字节码指令运算的临时工作区 | JVM 是基于栈的指令集架构，运算指令从操作数栈弹数、算完压回 |
| 动态链接 | 指向运行时常量池中该方法的符号引用 | 支持运行期动态分派（多态方法调用） |
| 方法返回地址 | 方法正常返回或异常退出后恢复上层调用者的位置 | 恢复上层帧的程序计数器，并把返回值压入调用者的操作数栈 |

用 `javap -c` 看一段最简单的方法字节码，就能直观看到局部变量表和操作数栈如何配合：

```java
public class StackFrameDemo {
    static int add(int a, int b) {
        int c = a + b;
        return c * 2;
    }
}
```

编译后执行 `javap -c StackFrameDemo`，`add` 方法的核心指令如下：

```text
0: iload_0      // 把局部变量表 0 号槽（a）压入操作数栈
1: iload_1      // 把局部变量表 1 号槽（b）压入操作数栈
2: iadd         // 弹出栈顶两个 int 相加，结果压回操作数栈
3: istore_2     // 弹出结果存入局部变量表 2 号槽（c）
4: iload_2      // 把 c 重新压入操作数栈
5: iconst_2     // 把常量 2 压入操作数栈
6: imul         // 弹出相乘，结果压回操作数栈
7: ireturn      // 弹出栈顶结果返回给调用者
```

<!--lab:vm-frames-->

当递归没有正确出口，或者单帧局部变量过多导致调用深度超过 `-Xss` 限制时，就会抛出 `StackOverflowError`。如果线程数无限增长，系统无法再为新线程分配栈空间，则会抛出 `OutOfMemoryError: unable to create new native thread`。

<!--lab:vm-depth-->

### 3.3 堆（Heap）

堆是 JVM 管理的内存中最大的一块，也是 **GC 的主战场**：

- **存放内容**：绝大多数对象实例和数组都在堆上分配（除非被 JIT 逃逸分析优化掉）；JDK 7 起，**字符串常量池**和**类的静态变量**也从方法区迁入了堆；
- **逻辑分代**：传统收集器（Serial/Parallel/CMS）按物理连续的新生代（Eden + S0 + S1）和老年代划分；G1 把堆切成等大的 Region，逻辑分代、物理不再连续；ZGC 在 JDK 21 引入了分代 ZGC；
- **常用参数**：`-Xms`（初始堆）和 `-Xmx`（最大堆）。生产环境通常将两者设为相等（如 `-Xms4g -Xmx4g`），避免运行期动态扩缩容触发额外 GC 和停顿抖动。

### 3.4 方法区与元空间（Metaspace）

方法区是 JVM 规范中的概念，不同版本 HotSpot 的实现不同：

| 维度 | 永久代 PermGen（JDK 7 及以前） | 元空间 Metaspace（JDK 8+） |
|---|---|---|
| 存储位置 | JVM 堆内，与堆共享连续地址空间 | **本地内存（Native Memory）**，不占堆空间 |
| 默认上限 | 受 `-XX:MaxPermSize` 限制，大小难预估 | 默认无上限（仅受机器/容器物理内存限制） |
| 字符串常量池 | JDK 6 在永久代，JDK 7 迁入堆 | 在堆中 |
| 运行时常量池 | 永久代 | 元空间 |
| 关键参数 | `-XX:PermSize` / `-XX:MaxPermSize`（JDK 8 已移除） | `-XX:MetaspaceSize` / `-XX:MaxMetaspaceSize` |

**为什么要拿元空间替代永久代？**
1. 永久代大小极难预估：类元数据数量随动态代理、反射、JSP/脚本增长而变化，设小了频繁 `PermGen space` OOM，设大了浪费堆内存；
2. 永久代与堆耦合导致 GC 调优复杂，且 Oracle 合并 JRockit（本身没有永久代）后顺势统一架构；
3. 字符串常量池在 JDK 7 迁出后，方法区剩下的主要是类元信息，放到本地内存管理更灵活。

**工程坑**：正因为元空间默认没有上限，线上服务务必显式配置 `-XX:MaxMetaspaceSize`（如 `512m`），防止动态类泄漏把宿主机内存吃光触发 OS OOM Killer。

### 3.5 程序计数器与直接内存

- **程序计数器（PC Register）**：占极小一块内存，记录当前线程正在执行的字节码行号（若执行 `native` 方法则值为空）。多线程切换时靠它恢复现场。因为大小固定，它是**唯一不会 OOM** 的区域。
- **直接内存（Direct Memory）**：通过 `ByteBuffer.allocateDirect()` 或 Netty 申请的堆外内存，能减少一次内核态到用户态的数据拷贝（零拷贝基础）。它不受 `-Xmx` 限制，但受 `-XX:MaxDirectMemorySize` 和机器物理内存限制。

### 3.6 面试追问与常见坑

- **问：运行时数据区哪些会 OOM？怎么快速区分？**
  - 答：除程序计数器外都会。看异常后缀就能直接分清：`Java heap space` 是堆；`Metaspace` 是元空间（动态类过多）；`Direct buffer memory` 是堆外直接内存；`unable to create new native thread` 是线程数超限或堆外内存耗尽；`StackOverflowError` 则是单线程栈深度超限（通常是死递归）。
- **问：字符串常量池到底在哪？`String.intern()` 在 JDK 7+ 做了什么优化？**
  - 答：JDK 7 起字符串常量池在**堆**里。调用 `intern()` 时，如果常量池里还没有该字符串，JDK 7+ 不再把整个字符串对象拷贝进永久代，而是只在常量池里记录**指向堆中已有字符串实例的引用**，大幅节省内存。
- **常见坑**：认为 `-Xmx` 就是 Java 进程占用的最大内存。实际上进程真实 RSS = 堆 + 元空间 + 直接内存 + 线程数 × `-Xss` + JIT CodeCache + GC 自身数据结构（如 G1 RSet）。容器环境不留堆外余量极易被 OOM Killed。

---

## 4. 对象的创建、内存布局与访问

写下一句 `new User()` 时，JVM 底层要完成类检查、内存分配、零值初始化、写对象头、执行构造器五步。理解对象头和内存布局，才能打通并发课的 `synchronized` 锁升级和 GC 的分代年龄。

### 4.1 对象的创建流程

```mermaid
flowchart TD
    new["执行 new 指令"] --> check["1. 类加载检查<br/>检查类是否已加载、解析、初始化"]
    check -->|未加载| load["触发类加载（第 9 章）"]
    load --> alloc
    check -->|已加载| alloc["2. 分配内存<br/>TLAB 优先 / 指针碰撞 / 空闲列表"]
    alloc --> zero["3. 初始化零值<br/>实例字段置 0 / false / null"]
    zero --> head["4. 设置对象头<br/>Mark Word + 类型指针 + 数组长度"]
    head --> init["5. 执行构造器 init<br/>按代码初始化字段"]
    init --> done["对象可用"]
```

关键细节：
1. **分配方式取决于堆是否规整**：使用带压缩整理功能的收集器（如 Serial、Parallel、G1 Region 内部）时，空闲内存连续，用**指针碰撞（Bump the Pointer）**，把分界指针往后挪对象大小即可；使用标记-清除（如 CMS）时内存有碎片，需维护**空闲列表（Free List）**；
2. **并发分配的线程安全（TLAB + CAS）**：多线程同时 `new` 对象如果都去抢同一个指针，竞争会非常严重。HotSpot 默认开启 **TLAB（Thread Local Allocation Buffer）**：给每个线程在 Eden 区预先划一小块私有缓冲区，线程优先在自己的 TLAB 里无锁指针碰撞；TLAB 用完或对象太大放不下时，再用 CAS 申请新的 TLAB 或退回公共堆分配；

<!--lab:vm-tlab-->

3. **为什么会有“半初始化对象”**：第 3 步“初始化零值”和第 5 步“执行 `<init>`”是分开的。如果指令重排序把对象引用提前发布给其他线程，别的线程就会看到字段全是 0/null 的半初始化对象——这就是并发课里双重检查锁（DCL）必须加 `volatile` 的底层原因。

### 4.2 对象的内存布局与指针压缩

在 64 位 HotSpot 中，一个普通对象在堆里由三部分组成：

| 部分 | 组成 | 64 位默认大小（开启指针压缩） | 说明 |
|---|---|---|---|
| **对象头（Header）** | Mark Word | 8 字节 | 复用字段：存哈希码、GC 分代年龄（4 bit，最大 15）、锁标志位、偏向/轻量/重量级锁指针 |
| | 类型指针（Klass Pointer） | 4 字节（关闭压缩为 8 字节） | 指向元空间中的类元数据，决定对象属于哪个类 |
| | 数组长度（仅数组对象） | 4 字节 | 记录数组元素个数 |
| **实例数据（Instance Data）** | 父类及本类所有实例字段 | 按字段类型合计 | HotSpot 会按字段宽度重排（如 8B → 4B → 2B → 1B → 引用），减少内部空洞 |
| **对齐填充（Padding）** | 补齐字节 | 0~7 字节 | HotSpot 要求任何对象的总大小必须是 **8 字节的整数倍** |

**手算一个对象有多大**（64 位 + 开启指针压缩）：
- `new Object()`：Mark Word（8B）+ Klass（4B）+ 对齐填充（4B）= **16 字节**；
- 含一个 `int` 的类：Mark Word（8B）+ Klass（4B）+ `int`（4B）= **16 字节**（正好填进原本浪费的 4 字节对齐空洞，所以多加一个 `int` 对象总大小没变！）；
- `new byte[1]`：Mark Word（8B）+ Klass（4B）+ 数组长度（4B）+ 1B 数据 + 7B 填充 = **24 字节**。

<!--lab:vm-layout-->

**为什么 64 位堆小于 32 GB 才推荐指针压缩（CompressedOops）？**
- 64 位地址原本占 8 字节，开启 `-XX:+UseCompressedOops`（默认开启）后引用压缩为 4 字节，既省内存又提高 CPU Cache 命中率；
- 32 位指针本来只能寻址 $2^{32} = 4\text{ G}$ 个地址，但因为 HotSpot 对象按 **8 字节对齐**，地址末 3 位恒为 0，JVM 在寻址时自动左移 3 位（×8），因此 32 位压缩指针能覆盖 $4\text{ G} \times 8\text{ B} = 32\text{ GB}$ 的堆空间；
- 一旦 `-Xmx` 超过 ~32 GB（实际临界点略低于 32 GB），压缩指针自动失效，所有引用瞬间变回 8 字节——有时把堆从 31 GB 调到 33 GB，可用对象容量反而变小了。（注：JDK 24 引入实验性的紧凑对象头 JEP 450，进一步把对象头压到 8 字节。）

### 4.3 对象的访问定位

栈上的局部变量引用如何找到堆里的对象？主流有两种实现：

| 访问方式 | 原理 | 优点 | 缺点 |
|---|---|---|---|
| **句柄池** | 栈引用 → 句柄池（含实例指针 + 类型指针） → 堆对象 | GC 移动对象时只需改句柄里的实例指针，栈引用不用改 | 每次访问多一次间接寻址，且句柄池占额外空间 |
| **直接指针** | 栈引用直接指向堆对象地址（HotSpot 默认） | **访问速度快**（少一次指针跳转） | GC 移动对象时，必须更新所有指向该对象的引用 |

<!--lab:vm-handles-->

### 4.4 逃逸分析：标量替换与锁消除

并非所有 `new` 出来的对象都会落到堆上。JIT（C2 编译器）在编译热点方法时会做**逃逸分析（Escape Analysis）**：判断一个对象是否会“逃出”当前方法或线程（例如作为返回值返回、赋值给静态字段或外部对象的成员变量）。

如果对象**不逃逸**，JIT 可以做两项关键优化：
1. **标量替换（Scalar Replacement，主力优化）**：把聚合对象拆散成若干个基本类型局部变量，直接分配在栈帧或寄存器里，根本不在堆上创建对象，从而彻底免除 GC 压力。（注：HotSpot 实际靠标量替换实现，并没有真正意义上的“完整对象栈上分配”。）
2. **锁消除（Lock Elimination）**：如果对象只在当前线程内部使用（如方法内局部创建的 `StringBuffer`），JIT 确认不可能存在多线程竞争，直接把里面的 `synchronized` 去掉。

相关参数：`-XX:+DoEscapeAnalysis`、`-XX:+EliminateAllocations`、`-XX:+EliminateLocks`（HotSpot 默认全部开启）。

### 4.5 面试追问与常见坑

- **问：`Object o = new Object()` 在 64 位 JVM 里占多少字节？**
  - 答：默认开启指针压缩时占 **16 字节**（8B Mark Word + 4B Klass Pointer + 4B 对齐填充）；关闭指针压缩（`-XX:-UseCompressedClassPointers`）时也占 16 字节（8B + 8B，无需填充）。另外栈帧的局部变量表里引用 `o` 本身占 1 个槽（4 字节或 8 字节取决于栈帧槽实现）。
- **问：为什么分代年龄上限是 15？**
  - 答：因为 Mark Word 里留给 GC 分代年龄的字段只有 **4 bit**，最大无符号整数就是 $2^4 - 1 = 15$。所以 `-XX:MaxTenuringThreshold` 设大于 15 会报错或无效。
- **常见坑**：把 `synchronized` 锁升级和对象头割裂开背。其实锁升级（无锁 → 偏向锁[JDK 15 起默认废弃] → 轻量级锁 → 重量级锁）本质就是不断改写对象头里的 **Mark Word**。

---

## 5. 垃圾回收基础：哪些对象需要回收

垃圾回收的第一步是准确回答“哪些对象已经死了”。这一章讲清可达性分析、GC Roots、安全点/OopMap，以及 Java 的四种引用。

### 5.1 引用计数 vs 可达性分析

| 判定算法 | 原理 | 优缺点 |
|---|---|---|
| **引用计数法** | 对象头维护计数器，多一个引用 +1，失效 -1，为 0 即回收 | 实现简单、即时回收；但**无法解决循环引用**（A 引 B、B 引 A，外部已无引用但计数仍为 1），主流 JVM 不采用 |
| **可达性分析** | 从一组称为 **GC Roots** 的根对象出发向下遍历，能到达的存活，不可达的判定可回收 | **HotSpot 采用**；天然解决循环引用，但需要一致性快照（STW） |

**哪些对象可以作为 GC Roots？**（记住“必然活着”的入口）
1. **虚拟机栈**（栈帧局部变量表）中引用的对象（最常见，正在执行的方法参数和局部变量）；
2. **方法区中类静态变量**引用的对象（`static` 字段）；
3. **方法区中常量**引用的对象（如字符串常量池里的引用）；
4. **本地方法栈中 JNI** 引用的对象；
5. **JVM 内部引用**：活跃的 `Thread` 对象、被 `synchronized` 持有的锁对象、系统类加载器、常驻异常对象等。

<!--lab:vm-roots-->

### 5.2 为什么需要 STW？OopMap 与安全点

可达性分析必须在一个**一致性快照**里完成：如果用户线程一边改引用关系、GC 线程一边遍历，就可能把活对象误判成垃圾（程序崩溃）或漏收死对象。因此分析开始时必须暂停所有用户线程，即 **STW（Stop The World）**。

暂停之后，GC 怎么快速知道栈上哪些槽位是对象引用、哪些只是普通 `int` 整数？总不能逐个槽去猜：
- **OopMap（Ordinary Object Pointer Map）**：JIT 编译代码时，会在特定位置生成一份“地图”，精确记录当前栈帧和寄存器里哪些位置存放着对象引用。GC 直接查 OopMap 即可枚举所有根节点，不用扫整个栈；
- **安全点（Safepoint）**：JVM 不会为每条指令都生成 OopMap，只在**方法调用、循环回跳、异常跳转**等位置放置安全点。GC 发起时设一个全局轮询标志，各线程运行到最近的安全点时主动挂起；
- **安全区域（Safe Region）**：如果某个线程正处于 `sleep` 或 `blocked` 状态，跑不到安全点怎么办？它进入阻塞前先标记自己处于“安全区域”（期间引用关系不会变），GC 可以直接跳过它；该线程醒来要离开安全区域时，若 GC 还没结束就等一下再继续。

**工程坑**：如果代码里写了一个超大次数的 `int` 计数循环（HotSpot 默认对 `int` 计数循环做**可数循环优化**，循环体内不插安全点），该线程迟迟进不了安全点，其他所有线程都会在安全点干等它，导致一次极其漫长的 STW（TTL / Safepoint 耗时飙升）。把循环变量改成 `long` 或开启 `-XX:+UseCountedLoopSafepoints` 可以避免。

### 5.3 Java 的四种引用

`java.lang.ref` 包提供了四种强度递减的引用，让开发者可以精细控制对象的生命周期：

| 引用类型 | 回收时机 | 典型用途 |
|---|---|---|
| **强引用（Strong）** | 只要可达，宁可 OOM 也不回收 | 日常 `Object o = new Object()` |
| **软引用（SoftReference）** | 内存不足（即将 OOM 之前）才会被回收 | 内存敏感的缓存（如图片缓存、本地临时缓存） |
| **弱引用（WeakReference）** | **下一次 GC 必定回收**（无论内存是否充足） | `ThreadLocalMap` 的 key、`WeakHashMap` |
| **虚引用（PhantomReference）** | `get()` 永远返回 `null`，无法通过它获取对象 | 对象被回收时收到 `ReferenceQueue` 通知，用于堆外资源清理（如 `Cleaner` / `DirectByteBuffer`） |

一句话口诀：**强不死，软不够才死，弱见 GC 必死，虚死了才通知。**

```java
import java.lang.ref.SoftReference;
import java.lang.ref.WeakReference;

public class RefDemo {
    public static void main(String[] args) {
        SoftReference<byte[]> soft = new SoftReference<>(new byte[1024 * 1024]);
        WeakReference<Object> weak = new WeakReference<>(new Object());
        System.gc(); // 仅建议 JVM 触发 GC，生产代码不要依赖
        System.out.println("soft alive: " + (soft.get() != null));
        System.out.println("weak alive: " + (weak.get() != null));
    }
}
```

<!--lab:vm-refs-->

**弱引用的经典陷阱（`ThreadLocal` / `WeakHashMap` 泄漏）**：
`ThreadLocalMap` 的 `Entry` 把 key（`ThreadLocal` 实例）包装成弱引用，但 **value 依然是强引用**。外部不再引用 `ThreadLocal` 后，下一次 GC 会把 key 清成 `null`，可只要线程池里的核心线程一直活着，`Thread -> ThreadLocalMap -> Entry -> value` 这条强引用链就永远不断，最终导致内存泄漏。所以使用 `ThreadLocal` 必须在 `finally` 中显式调用 `remove()`。

### 5.4 资源清理：别用 `finalize()`

`Object.finalize()` 从 JDK 9 起已被标记弃用（JDK 18 进一步标记为计划移除）。它执行时机不确定、优先级低、可能拖慢 GC 甚至导致对象“复活”。文件句柄、数据库连接、堆外内存等外部资源清理，一律使用 **`try-with-resources`（`AutoCloseable`）**，底层兜底用 JDK 9 引入的 `java.lang.ref.Cleaner`。

### 5.5 面试追问与常见坑

- **问：为什么 `ThreadLocalMap` 的 key 要用弱引用而不是强引用？**
  - 答：如果 key 用强引用，即使业务代码把 `ThreadLocal` 变量置为 `null`，线程池线程里的 map 依然强引用着 key 和 value，两者都无法回收；改用弱引用后，至少 key 能在 GC 时被回收变成 `null`，`ThreadLocalMap` 在后续 `get`/`set`/`remove` 时还能顺手探测清理这些 `key == null` 的脏 Entry，多一层兜底保护。但根本解法还是用完主动 `remove()`。
- **问：软引用一定在 OOM 前一瞬间才回收吗？**
  - 答：不一定。HotSpot 用 `-XX:SoftRefLRUPolicyMSPerMB`（默认 1000 ms/MB）结合当前堆剩余空间和上次访问时间决定是否清理软引用；另外大量软引用集中失效时容易在临界点引发 GC 抖动，线上高并发缓存优先使用 Caffeine 等带容量上限的缓存组件。

---

## 6. 垃圾回收算法与分代收集

三大基础算法（标记-清除、标记-复制、标记-整理）是所有垃圾收集器的积木。把它们的代价模型和并发标记的“三色标记”搞明白，第 7 章的 CMS、G1、ZGC 一看就通。

### 6.1 三种基础 GC 算法

| 算法 | 核心步骤 | 优点 | 缺点 | 适用场景 |
|---|---|---|---|---|
| **标记-清除（Mark-Sweep）** | 标记存活对象 → 原地回收未标记空间 | 实现简单、不移动对象 | 产生大量**内存碎片**，大对象分配失败会提前触发 GC | CMS 老年代 |
| **标记-复制（Mark-Copy）** | 把存活对象复制到另一块空闲区 → 整块清空原区 | **无碎片**、分配只需指针碰撞；耗时只与**存活对象数**成正比 | 空间利用率低（需预留空闲区）；存活率高时复制开销爆炸 | 新生代（Eden + S0/S1） |
| **标记-整理（Mark-Compact）** | 标记存活对象 → 全部向一端滑动紧凑 → 清理边界外空间 | **无碎片**且内存利用率 100% | 移动对象并修正所有引用，STW 停顿较长 | 老年代（Parallel Old / Serial Old） |

<!--lab:vm-holes-->

<!--lab:vm-compact-->

<!--lab:vm-copy-->

**一句话看清选型数学逻辑**：
- 标记-复制的成本是 $O(\text{存活对象数})$；
- 标记-清除与标记-整理的成本与整个区域大小相关。
新生代 95% 以上对象朝生夕灭、存活极少，用复制算法只搬那 5% 最划算；老年代存活率高，复制成本爆炸，只能用整理或清除。

### 6.2 分代收集与跨代引用（卡表 / 记忆集）

```mermaid
flowchart LR
    subgraph 新生代
        E["Eden（约 80%）"] --> S0["Survivor 0（约 10%）"]
        S0 <--> S1["Survivor 1（约 10%）"]
    end
    S1 -->|达龄/动态年龄晋升| O["老年代 Old"]
    E -->|大对象直接进入| O
```

分代收集建立在两条经验假说上：
1. **弱分代假说**：绝大多数对象都是朝生夕灭的；
2. **强分代假说**：熬过越多次 GC 的对象，越难消亡。

**核心难题：跨代引用怎么办？**
Minor GC 只回收新生代，但老年代对象可能持有指向新生代对象的引用（例如全局缓存里塞了一个新创建的对象）。如果 Minor GC 不扫描这些老年代引用，就会把活的新生代对象错误回收；但如果每次 Minor GC 都把整个老年代扫一遍，分代收集就失去了意义。

**解法：记忆集（Remembered Set）与卡表（Card Table）**
- **卡表**是记忆集最常见的实现：把整个老年代按 **512 字节**划分成一个个“卡页（Card Page）”，用一个字节数组（卡表）一一对应；
- 每当引用字段赋值时，JIT 插入一小段**写屏障（Write Barrier）**代码：只要发现老年代对象引用了新生代对象，就把该老年代对象所在的卡页标记为 **Dirty（脏卡）**；
- Minor GC 时，只需把卡表中标脏的那些 512 字节卡页加入 GC Roots 扫描，无需扫描整个老年代。

<!--lab:vm-cards-->

### 6.3 并发标记：三色标记与漏标修复

为了缩短 STW，CMS、G1、ZGC 都把最耗时的“可达性遍历”放到并发阶段，与用户线程同时运行。业界用**三色标记（Tri-color Marking）**来描述并发标记过程：

- **白色**：尚未被 GC 访问到（标记结束仍为白色 = 垃圾）；
- **灰色**：对象自身已被访问，但它引用的子对象还没扫描完；
- **黑色**：对象自身和它的直接引用都已扫描完（安全存活，不会再重扫）。

<!--lab:vm-colors-->

**并发标记的两类问题**：
1. **多标（浮动垃圾）**：原本标灰/标黑的对象在并发期间断开了引用，本轮不会被回收，变成“浮动垃圾”——**无害**，留到下轮 GC 清理即可；
2. **漏标（致命 Bug）**：存活对象被错误标白并回收，直接导致程序崩溃！

**漏标必须同时满足两个充要条件**（面试必背）：
1. **赋值器插入**了一条从**黑色对象指向白色对象**的新引用；
2. **赋值器删除**了所有从**灰色对象直接或间接指向该白色对象**的引用。

只要用**写屏障**破坏其中任意一条，就能彻底杜绝漏标：

| 解决方案 | 破坏的条件 | 做法 | 代表收集器 |
|---|---|---|---|
| **增量更新（Incremental Update）** | 破坏条件 1（新增黑→白） | 写屏障记录黑色对象新增的引用；重新标记阶段把该黑色对象**重新变灰**，再次扫描它的引用 | CMS |
| **原始快照（SATB, Snapshot-At-The-Beginning）** | 破坏条件 2（删除灰→白） | 写屏障在引用被覆盖/删除前，把**旧引用的目标对象**记入 SATB 队列；重新标记阶段按并发标记开始时的快照补扫 | G1 |

<!--lab:vm-satb-->

**为什么 G1 选 SATB 而 CMS 选增量更新？**
增量更新在重新标记阶段需要把变灰的黑色对象**重新深度扫描**一遍，耗时不可控；SATB 只需扫一遍写屏障记下来的旧引用队列，再配合 RSet 就能快速收尾，更符合 G1“停顿时间可预测”的目标，代价是会产生略多一点的浮动垃圾。

### 6.4 面试追问与常见坑

- **问：Minor GC、Major GC、Mixed GC、Full GC 怎么区分？**
  - **Minor GC / Young GC**：只回收新生代；
  - **Major GC / Old GC**：只回收老年代（目前只有 CMS 存在单独的 Old GC 行为）；
  - **Mixed GC**：G1 特有，回收整个新生代 + **部分**垃圾比例高的老年代 Region；
  - **Full GC**：收集整个 Java 堆和方法区（元空间），停顿最长，线上要重点避免。
- **常见坑**：把 SATB 说成“记录新建立的引用”。错了！**增量更新记录的是新增的黑→白引用，SATB 记录的是被覆盖/删除掉的旧引用**。

---

## 7. 垃圾收集器：Serial 到 ZGC

垃圾收集器是第 6 章算法的工程实现。面试不仅要会对比 Serial、Parallel、CMS、G1、ZGC，更要能根据业务场景给出“目标 → 候选 → 代价”的选型结论。

### 7.1 经典收集器演进一览

| 收集器 | 作用区域 | 算法 | 线程模型 | 特点与定位 |
|---|---|---|---|---|
| **Serial / Serial Old** | 新生代 / 老年代 | 复制 / 整理 | 单线程 STW | 内存占用极小，适合单核/小内存客户端或微容器 |
| **ParNew** | 新生代 | 复制 | 多线程 STW | Serial 的多线程版，曾是 CMS 的新生代搭档（JDK 14 随 CMS 移除） |
| **Parallel Scavenge + Parallel Old** | 新生代 + 老年代 | 复制 + 整理 | 多线程 STW | **JDK 8 默认**；吞吐量优先，无并发写屏障开销，适合离线/批处理 |
| **CMS** | 老年代 | 标记-清除 | 并发 + 短 STW | 低停顿先行者；有碎片和并发失败问题，**JDK 9 弃用、JDK 14 移除** |
| **G1** | 整堆（Region） | 局部复制 + 整体整理 | 并发标记 + 并行回收 | **JDK 9+（含 JDK 17/21）默认**；可预测停顿，服务端通用主力 |
| **ZGC** | 整堆 | 并发整理（着色指针+读屏障） | 几乎全程并发 | JDK 15 正式，JDK 21 引入**分代 ZGC**；亚毫秒停顿，停顿不随堆大小增长 |
| **Shenandoah** | 整堆 | 并发整理（转发指针+读屏障） | 几乎全程并发 | JDK 15 正式（JEP 379），与 ZGC 并列的超低停顿收集器（OpenJDK 提供，Oracle JDK 默认不含） |

并行回收（如 Parallel 和 G1 的转移阶段）并不是加线程就线性加速，最终耗时受限于**最长单条任务的关键路径**和线程同步开销：

<!--lab:vm-workers-->

### 7.2 CMS 的四阶段与三大硬伤（历史高频考点）

虽然 CMS 已在 JDK 14 移除，但面试常拿它和 G1 对比：

```mermaid
flowchart LR
    A["1. 初始标记（短 STW）<br/>仅标记 GC Roots 直接关联对象"] --> B["2. 并发标记<br/>从根向下遍历，与用户线程并发"]
    B --> C["3. 重新标记（短 STW）<br/>增量更新修正并发期间变动"]
    C --> D["4. 并发清除<br/>清理死对象，不移动活对象"]
```

CMS 的三个典型问题：
1. **内存碎片**：基于标记-清除，大对象放不下时不得不触发 Full GC 整理；
2. **并发模式失败（Concurrent Mode Failure）**：并发清除期间用户线程还在疯狂分配，老年代预留空间不够用，被迫退化为单线程 Serial Old 执行超长 Full GC；
3. **CPU 敏感 + 浮动垃圾**：并发阶段默认占用 `(CPU核数 + 3) / 4` 的线程，且并发期间新产生的垃圾只能留到下次回收。

### 7.3 G1（Garbage First）：JDK 9+ 默认收集器

G1 彻底打破了物理连续的分代边界，把整个堆切分成约 2048 个大小相等的 **Region**（1 MB ~ 32 MB，2 的幂次，可用 `-XX:G1HeapRegionSize` 指定）。每个 Region 动态扮演 Eden、Survivor、Old 或 **Humongous（大对象区，存放大小 ≥ 半个 Region 的对象）**。

**G1 为什么能做到“停顿时间可预测”？**
- G1 追踪每个 Region 的垃圾比例和回收耗时，维护一个按**回收价值（单位时间能腾出的空间）**排序的优先级列表；
- 每次 **Mixed GC** 时，根据用户设定的 `-XX:MaxGCPauseMillis`（默认 200 ms）作为时间预算，优先挑“最划算”的老年代 Region 组成回收集（Collection Set, CSet），把存活对象复制到空闲 Region 中——**Region 之间是复制算法，从全局看没有内存碎片**；
- 触发并发标记的阈值由 `-XX:InitiatingHeapOccupancyPercent`（IHOP，默认 45%，JDK 9+ 默认开启动态自适应 IHOP）控制；当可回收垃圾占整堆比例低于 `-XX:G1HeapWastePercent`（默认 5%）时，提前结束本轮 Mixed GC。

<!--lab:vm-regions-->

**G1 的工程代价与常见陷阱**：
1. **额外内存开销大**：每个 Region 都要维护自己的 Remembered Set（RSet）和卡表，通常额外吃掉 **5%~20%** 的内存，因此 **4 GB 以下的小堆用 G1 反而不如 Parallel 划算**；
2. **Evacuation Failure（转移失败 / `to-space exhausted`）**：复制存活对象时找不到空闲 Region，G1 会退化为长时间的 Full GC（JDK 10 起 G1 Full GC 已并行化，但停顿依然远长于正常 Mixed GC）；
3. **Humongous 大对象**：超过半个 Region 的对象直接进 Humongous 区，超过一个 Region 需要找**连续多个空闲 Region**，容易造成空间浪费和提前触发并发标记。

### 7.4 ZGC：着色指针与读屏障

ZGC 的设计目标是把 STW 停顿压到 **1 ms 级别（JDK 16+ 常见 < 1 ms）**，并且**停顿时间不随堆大小（几十 GB 甚至 TB 级）增长**。它能把“移动对象”这种传统收集器必须 STW 的重活做成并发，靠的是两项核心技术：

1. **着色指针（Colored Pointers）**：在 64 位对象指针的高位抽出几个比特位直接存放 GC 状态（如 `Marked0`、`Marked1`、`Remapped`、`Finalizable`），对象是否已标记、是否正在搬迁的信息直接写在引用本身，而不是对象头里；
2. **读屏障（Load Barrier）与自愈（Self-Healing）**：当业务线程从堆里读取一个对象引用时，读屏障只检查指针颜色位。如果发现对象正在或已经被搬迁到新地址，读屏障立刻查转发表拿到新地址，并**顺手把堆里旧的引用槽改成新地址（自愈）**——这样后续再读这个引用就直接走快路径，不再触发慢路径。

<!--lab:vm-relocate-->

**版本演进与代价**：
- JDK 11 实验引入，JDK 15 正式可用（JEP 377），支持最高 16 TB 堆；
- **JDK 21 引入分代 ZGC**（`-XX:+UseZGC -XX:+ZGenerational`，JDK 23 起分代成为 ZGC 默认模式），大幅降低年轻代回收开销和分配停顿，**生产用 ZGC 强烈建议直接上 JDK 21+ 分代 ZGC**；
- 代价：每次从堆读取引用都要经过读屏障，有一定 CPU 吞吐损耗（通常比 G1 低 5%~15%），且为了并发转移需要留出足够的堆余量。

### 7.5 收集器选型决策

面试问“生产怎么选收集器”，按**目标 → 候选 → 代价 → 验证**四步答，千万别背口诀了事：

| 业务诉求 | 推荐收集器 | 为什么选它 | 必须接受的代价 |
|---|---|---|---|
| **吞吐优先**（离线计算、批处理、小堆 < 4 GB） | Parallel GC | 无并发屏障开销，CPU 全力跑业务 | 单次 Full GC 停顿随堆增大而变长 |
| **均衡通用**（绝大多数在线微服务，堆 4~32 GB） | **G1 GC**（默认） | 停顿可控（几十到百 ms）、无碎片、成熟稳定 | RSet 额外占 5%~20% 内存；大对象需留意 Region 大小 |
| **极低延迟 / 超大堆**（交易、风控、堆 > 32 GB 或要求 P99 < 10 ms） | **分代 ZGC**（JDK 21+） | 亚毫秒级停顿，停顿与堆大小解耦 | 读屏障消耗一定 CPU 吞吐；需留出更高堆内存余量 |

### 7.6 面试追问与常见坑

- **问：G1 和 CMS 的核心区别是什么？**
  - 答：六个维度：① 内存布局（连续分代 vs 等大 Region）；② 回收算法（标记-清除有碎片 vs Region 间复制无碎片）；③ 停顿可控性（CMS 尽力而为 vs G1 按 `MaxGCPauseMillis` 挑高价值 Region）；④ 漏标方案（增量更新 vs SATB）；⑤ 内存开销（G1 的 RSet 占更多内存）；⑥ 生命周期（CMS 已在 JDK 14 移除，G1 是官方默认）。
- **问：ZGC 停顿这么低，为什么不把所有服务都换成 ZGC？**
  - 答：天下没有免费午餐。ZGC 的读屏障会带来一定的吞吐损失，且为了保证并发转移不发生分配停顿（Allocation Stall），需要比 G1 更充裕的堆内存余量。对于 2~8 GB 堆、P99 容忍 50~100 ms 的常规微服务，G1 已经足够稳，盲目换 ZGC 反而可能增加机器成本。

---

## 8. 内存分配与回收策略

对象不是随便找块空地放的，HotSpot 有一套明确的新生代分配、Survivor 轮换、晋升老年代与空间担保规则。线上出现“老年代涨得太快、Full GC 频繁”，根源往往就在这一章。

### 8.1 四条核心分配与晋升规则

1. **对象优先在 Eden 分配**（优先走线程私有的 TLAB）。当 Eden 放不下时，触发一次 **Minor GC**；
2. **两块 Survivor（From / To）交替轮换**：Minor GC 把 Eden 和 From 区存活的对象复制到 To 区，然后清空 Eden 和 From，两块 Survivor 交换角色。为什么一定要两块？因为标记-复制必须有一块干净的空区承接存活对象，默认 `Eden:S0:S1 = 8:1:1`（`-XX:SurvivorRatio=8`），只浪费 10% 的新生代空间就换来了完全无碎片；

<!--lab:vm-survivors-->

3. **长期存活对象晋升老年代**：对象在 Eden 出生后，每熬过一次 Minor GC 年龄 +1，达到 `-XX:MaxTenuringThreshold`（Parallel/G1 默认 15，CMS 默认 6）就晋升到老年代；
4. **动态对象年龄判定（面试高频坑）**：并不是非要等到 15 岁才晋升！如果 Survivor 区中，**年龄从 1 到 $k$ 的对象总大小累计超过了 Survivor 空间的一半**（`-XX:TargetSurvivorRatio`，默认 50%），那么所有**年龄 $\ge k$** 的对象都会直接晋升老年代。

<!--lab:vm-tenure-->

### 8.2 空间分配担保

在发生 Minor GC 之前，JVM 必须考虑最坏情况：万一这次新生代对象全部存活、Survivor 根本装不下，都要挤进老年代怎么办？
- 检查规则（JDK 6u24 之后固定策略，`-XX:HandlePromotionFailure` 已失效）：只要**老年代最大可用连续空间 > 新生代所有对象总空间**，或者 **> 历次晋升到老年代对象的平均大小**，就允许冒险执行 Minor GC；
- 否则，直接退化为一次 **Full GC** 来腾出老年代空间；如果冒险执行 Minor GC 后真的担保失败，也会触发 Full GC。

<!--lab:vm-reserve-->

### 8.3 大对象直接进老年代与 G1 Humongous

大对象（典型如超大 `byte[]`、未分页查出来的超大结果集）如果在 Eden 和 Survivor 之间来回复制，成本极高，还容易把 Survivor 瞬间撑爆导致其他短命对象跟着提前晋升。

- **Serial / ParNew**：可通过 `-XX:PretenureSizeThreshold` 指定阈值，超过该大小的对象直接分配到老年代（注意：该参数默认 0，且 **Parallel 和 G1 都不认它**）；
- **G1**：大小 **$\ge$ Region 一半**的对象被判定为 **Humongous（巨型对象）**，直接分配在专门的 Humongous Region（逻辑上属于老年代）；如果对象超过单个 Region，还必须寻找**连续多个空闲 Region**，尾部剩余空间无法复用，容易产生内部浪费甚至因为找不到连续分区而触发 Full GC。

<!--lab:vm-large-->

### 8.4 面试追问与常见坑

- **问：一个对象什么时候会进入老年代？**
  - 答：四条路径：① 年龄达到 `MaxTenuringThreshold`；② 触发**动态年龄判定**（Survivor 中 1~k 岁对象总和超过 50%）；③ Minor GC 后存活对象放不进 To Survivor 区，通过**空间分配担保**直接进老年代；④ **大对象**直接进入老年代（或 G1 的 Humongous 区）。
- **常见坑**：线上看到老年代增速很快，第一反应以为是内存泄漏。其实很可能是 **Survivor 区太小**（比如一个请求的临时对象刚好活过一次 Minor GC，结果把 Survivor 撑过 50% 触发动态年龄判定），导致本该在新生代死掉的短命对象被批量“踢”进了老年代——这就叫**过早晋升（Premature Promotion）**。

---

## 9. 类加载机制与双亲委派

一个 `.class` 字节码文件怎么变成 JVM 里可以 `new` 的类？为什么自己写一个 `java.lang.String` 替换不掉 JDK 的？为什么 JDBC 和 Tomcat 反而要打破双亲委派？这一章把类加载讲透。

### 9.1 类加载的完整生命周期

```mermaid
flowchart LR
    A["1. 加载<br/>Loading"] --> B["2. 验证<br/>Verification"]
    B --> C["3. 准备<br/>Preparation"]
    C --> D["4. 解析<br/>Resolution"]
    D --> E["5. 初始化<br/>Initialization"]
    E --> F["使用"]
    F --> G["卸载"]
```

其中**验证、准备、解析**三步合称为**连接（Linking）**。解析阶段不一定严格在初始化之前，为了支持动态绑定也可以在初始化之后再做。

| 阶段 | 核心动作 | 关键细节与考点 |
|---|---|---|
| **加载** | 通过全限定名获取二进制字节流 → 转为元空间数据结构 → 在堆中生成 `java.lang.Class` 对象 | 字节流来源极灵活：磁盘 `.class`、JAR 包、网络、动态代理（ASM/CGLIB）生成 |
| **验证** | 校验字节码是否符合 JVM 规范，防止恶意字节码破坏虚拟机 | 文件格式（魔数 `0xCAFEBABE`）、元数据、字节码、符号引用四层验证 |
| **准备** | 为**类变量（`static` 字段）**分配内存并设**零值** | `static int a = 123;` 此时 `a = 0`；但 **`static final int B = 123;`（编译期常量）** 在准备阶段直接赋值为 123 |
| **解析** | 把常量池中的符号引用替换为直接引用（内存地址/偏移量） | 涉及类/接口、字段、类方法、接口方法的解析 |
| **初始化** | 执行编译器自动收集生成的类构造器 **`<clinit>()`** | `<clinit>()` 按源码顺序合并所有 `static` 变量赋值语句和 `static {}` 代码块；**JVM 保证 `<clinit>()` 在多线程下加锁且只执行一次** |

### 9.2 主动引用 vs 被动引用（何时触发初始化？）

JVM 规范严格规定，只有遇到**主动引用**时才会立即触发类的初始化（执行 `<clinit>()`）：
1. 遇到 `new`、`getstatic`、`putstatic`、`invokestatic` 字节码指令（即创建实例、读写非编译期常量的静态字段、调用静态方法）；
2. 反射调用（如 `Class.forName("com.example.Demo")`）；
3. 初始化子类时，若其父类尚未初始化，必须**先初始化父类**；
4. 虚拟机启动时包含 `main()` 方法的主类；
5. `MethodHandle` 解析或接口含 `default` 方法且实现类初始化时。

**三种经典“被动引用”（不会触发该类初始化，面试必考）**：
1. **通过子类引用父类的静态字段**：只会触发父类初始化，**不会**触发子类初始化；
2. **通过数组定义来引用类**：如 `Child[] arr = new Child[10];`，不会触发 `Child` 初始化（触发的是数组类 `[LChild;`）；
3. **引用编译期常量**：`static final int MAX = 100;` 在编译期已直接内联进调用方的常量池，引用它不会触发定义类的初始化（注意：如果写成 `static final int MAX = new Random().nextInt()` 这种运行期才能算出的值，就会触发初始化）。

```java
class Parent {
    static int VALUE = 42;
    static { System.out.println("Parent init"); }
}
class Child extends Parent {
    static final int CONST = 100;
    static { System.out.println("Child init"); }
}
public class InitDemo {
    public static void main(String[] args) {
        System.out.println(Child.VALUE); // 只打印 Parent init 和 42，不初始化 Child
        Child[] arr = new Child[4];      // 不初始化 Child
        System.out.println(Child.CONST); // 编译期常量，不初始化 Child
    }
}
```

<!--lab:vm-init-->

**准备阶段与 `<clinit>()` 顺序坑**：静态字段在准备阶段先置零值，然后在 `<clinit>()` 中按**源码书写顺序**赋值。如果一个静态方法或静态构造器在后面的静态字段赋值之前就读取了它，读到的就是准备阶段的零值！

<!--lab:vm-early-->

### 9.3 类加载器与双亲委派模型

JDK 9（模块化）之后的三层内置类加载器：

| 类加载器 | 职责范围 | JDK 8 对应名称 |
|---|---|---|
| **Bootstrap ClassLoader（启动类加载器）** | C++ 实现，加载核心模块（`java.base` 等，`java.lang.*`） | Bootstrap（加载 `rt.jar`） |
| **Platform ClassLoader（平台类加载器）** | 加载平台扩展模块（`java.sql`、`java.xml` 等） | Extension ClassLoader（`ext` 目录） |
| **Application ClassLoader（应用类加载器）** | 加载应用 `classpath` / 模块路径下的业务类和三方依赖 | Application ClassLoader |

**双亲委派工作流程**：当一个类加载器收到类加载请求时，**不先自己加载，而是先把请求向上委派给父加载器**；逐层向上直到启动类加载器；只有当父加载器反馈“找不到这个类”时，子加载器才尝试自己加载。

```mermaid
flowchart TD
    app["Application ClassLoader"] -->|1. 向上委派| plat["Platform / Extension ClassLoader"]
    plat -->|2. 向上委派| boot["Bootstrap ClassLoader"]
    boot -->|找到则加载| done["返回 Class 对象"]
    boot -->|找不到，向下回退| plat2["Platform 尝试加载"]
    plat2 -->|找不到，向下回退| app2["Application 尝试加载"]
```

<!--lab:vm-delegate-->

**双亲委派的两个核心价值**：
1. **防止核心 API 被篡改（安全）**：即使你在项目里写了一个 `java.lang.String`，请求也会一路委派给 Bootstrap，最终加载的永远是 JDK 官方的 `String`；
2. **避免类重复加载（唯一性）**：保证同一个类在 JVM 中只被上层加载器加载一次。

### 9.4 类的唯一性与命名空间

在 JVM 里，**判断两个类是否“相等”，必须同时满足：全限定名相同 + 由同一个类加载器加载**。哪怕是完全相同的 `.class` 字节码，只要被两个不同的自定义类加载器分别加载，它们在 JVM 里就是两个互不兼容的类——`instanceof` 返回 `false`，强制类型转换会直接抛出 `ClassCastException`！

<!--lab:vm-identity-->

**自定义类加载器的黄金法则**：
- 如果你想**保留双亲委派**（只是换个地方读字节码，比如从加密文件或网络读取），只重写 **`findClass()`**；
- 只有当你明确要**打破双亲委派**时，才去重写 **`loadClass()`**。

### 9.5 为什么要打破双亲委派？三大典型场景

| 场景 | 为什么双亲委派行不通 | 打破机制 |
|---|---|---|
| **JDBC / SPI 机制** | `java.sql.DriverManager` 由启动/平台加载器加载，但 MySQL 驱动 `com.mysql.cj.jdbc.Driver` 在应用 `classpath` 里，父加载器看不到子加载器的类 | 使用**线程上下文类加载器（TCCL）**：`Thread.currentThread().getContextClassLoader()`（默认是 AppClassLoader）反向委派加载驱动实现 |
| **Tomcat 等 Web 容器** | 同一个 Tomcat 上部署两个应用，可能分别依赖 Spring 5 和 Spring 6，且需要支持单应用热部署 | 每个 WebApp 分配独立的 `WebAppClassLoader`，重写 `loadClass()`：**优先加载自己 `WEB-INF/classes` 和 `WEB-INF/lib`**，找不到再委派给父加载器（核心 `java.*` 仍强制委派保安全） |
| **热部署 / 模块化（OSGi、Arthas）** | 需要动态替换类定义或网状模块依赖 | 丢弃旧类加载器并创建新类加载器加载新版字节码（当旧类加载器及其加载的所有类和实例都不可达时，旧类可从元空间卸载） |

```java
// 打破双亲委派的典型写法（如插件/WebApp 优先加载自身类）
@Override
protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
    synchronized (getClassLoadingLock(name)) {
        Class<?> c = findLoadedClass(name);
        if (c == null) {
            // 核心 JDK 类依然交给父加载器，守住安全底线
            if (name.startsWith("java.")) {
                return super.loadClass(name, resolve);
            }
            try {
                c = findClass(name); // 先尝试自己加载
            } catch (ClassNotFoundException e) {
                c = super.loadClass(name, false); // 找不到再回退双亲委派
            }
        }
        if (resolve) resolveClass(c);
        return c;
    }
}
```

### 9.6 面试追问与常见坑

- **问：`Class.forName()` 和 `ClassLoader.loadClass()` 有什么区别？**
  - 答：`Class.forName(name)` 默认会执行类的**初始化**（执行 `static` 代码块，老版 JDBC 注册驱动就靠它）；`ClassLoader.loadClass(name)` 只完成**加载**（连连接都不一定做），不会触发初始化，直到第一次主动使用该类时才初始化（Spring IOC 的懒加载常用）。
- **问：一个类什么条件下才会被卸载（从元空间回收）？**
  - 答：必须同时满足三个苛刻条件：① 该类所有实例都已被回收；② 加载该类的 `ClassLoader` 实例本身已被回收；③ 该类对应的 `java.lang.Class` 对象没有任何地方被引用（无法通过反射访问）。因此 Bootstrap/App 加载的类几乎永远不会卸载，只有自定义类加载器（如热部署、动态代理类加载器）加载的类才可能被卸载。

---

## 10. JVM 工具与常用参数

线上排查问题不能靠猜。面试问“线上怎么看 GC、怎么查线程、怎么配参数”，能报出准确命令并解释关键指标的含义，立刻和纯背八股的候选人拉开差距。

### 10.1 常用诊断命令速查

| 工具 | 核心用途 | 高频命令示例 |
|---|---|---|
| `jps` | 列出本机 Java 进程及 PID | `jps -lv`（显示主类与 JVM 参数） |
| `jstat` | 实时查看 GC 统计与类加载统计 | `jstat -gcutil <pid> 1000 10`（每秒 1 次，共 10 次） |
| `jstack` | 导出线程栈（查死锁、CPU 飙高、线程阻塞） | `jstack -l <pid> > thread.txt` |
| `jmap` | 查看堆直方图或导出堆转储（Dump） | `jmap -histo:live <pid> \| head -n 20`<br/>`jmap -dump:format=b,file=heap.hprof <pid>` |
| `jcmd` | **JDK 7+ 官方全能推荐工具**，可替代大部分旧命令 | `jcmd <pid> GC.heap_info`<br/>`jcmd <pid> Thread.print`<br/>`jcmd <pid> VM.native_memory summary` |
| `jinfo` | 查看运行中的 JVM 参数 | `jinfo -flags <pid>` |

**图形与线上神器**：
- **MAT（Eclipse Memory Analyzer）**：分析 `.hprof` 堆转储文件的事实标准（看 Histogram、Dominator Tree、Path to GC Roots）；
- **Arthas（阿里开源）**：线上无重启热诊断（`dashboard` 看全局、`thread -n 3` 找最耗 CPU 线程、`trace` 查慢调用、`watch` 查入参出参）；
- **JFR（Java Flight Recorder）**：JDK 11+ 免费内置，开销极低（<1%），适合线上长时间持续采集事件（`jcmd <pid> JFR.start duration=60s filename=rec.jfr`）。

### 10.2 看懂 GC 日志与 `jstat`

JDK 9 起统一使用 **`-Xlog`** 替代旧版 `-XX:+PrintGCDetails`：

```bash
# JDK 17 生产推荐 GC 日志配置（带时间、滚动切割，防止撑爆磁盘）
-Xlog:gc*,safepoint:file=/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=50M
```

一条典型的 G1 Young GC 日志长这样：

```text
[2026-05-01T10:12:03.412+0800][120.412s][info][gc] GC(18) Pause Young (Normal) (G1 Evacuation Pause) 1420M->380M(2048M) 12.456ms
```

读懂四个关键数字：
- `GC(18)`：第 18 次 GC；
- `Pause Young (Normal)`：正常年轻代转移暂停（如果看到 `To-space exhausted` 或 `Pause Full` 就要警觉）；
- `1420M->380M(2048M)`：回收前占 1420 MB，回收后降到 380 MB，总堆 2048 MB；
- `12.456ms`：本次 STW 耗时 12.456 ms。

<!--lab:vm-log-->

用 `jstat -gcutil <pid> 1000` 观察实时趋势时，不要只看累计平均数（一次慢 GC 会被长时间运行稀释），要盯**窗口增量**：
- `O`（老年代使用率）：如果每次 Full GC 后的“谷底”一次比一次高，高度怀疑内存泄漏；
- `YGC`/`YGCT`、`FGC`/`FGCT`：算相邻两次采样的差值，看单位时间内停顿占比是否过高（如超过 5%）。

<!--lab:vm-sample-->

### 10.3 生产必配参数与堆外内存预算

```bash
# 典型在线服务启动模板（JDK 17，容器限额 8 GiB）
java \
  -Xms4g -Xmx4g \
  -XX:MaxMetaspaceSize=512m \
  -XX:MaxDirectMemorySize=512m \
  -XX:+UseG1GC \
  -XX:MaxGCPauseMillis=100 \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/logs/heap.hprof \
  -Xlog:gc*,safepoint:file=/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=50M \
  -jar app.jar
```

**容器环境下最容易踩的坑：只算 `-Xmx`，不算堆外总账！**
一个 Java 进程真实占用的内存 = **堆（`-Xmx`）+ 元空间 + 直接内存 + 线程数 × `-Xss` + CodeCache（默认约 240 MB）+ GC 元数据（G1 RSet 等）+ Native 库开销**。
在 4 GiB 容器里把 `-Xmx` 配成 `3.8g`，服务跑着跑着就会被 Linux OOM Killer 直接 `kill -9`，连 `OutOfMemoryError` 和 `heap.hprof` 都来不及打！通常容器环境下 `-Xmx` 设为容器内存上限的 **50%~70%**（或使用 `-XX:MaxRAMPercentage=65.0`），并配合 `-XX:NativeMemoryTracking=summary` 用 `jcmd <pid> VM.native_memory summary` 核对各块开销。

<!--lab:vm-budget-->

### 10.4 面试追问与常见坑

- **问：线上执行 `jmap -dump` 有什么风险？**
  - 答：三大风险：① **长时间 STW**，堆越大停顿越久（几 GB 堆可能卡顿数秒到数十秒），高峰期直接操作等于制造线上故障，必须先摘流量或低峰期操作；② **文件体积大**，与堆大小相当，可能打满磁盘；③ 如果加了 `:live` 参数，会先强制触发一次 Full GC。更稳妥的做法是提前配好 `-XX:+HeapDumpOnOutOfMemoryError`，或先用低开销的 JFR 采样。
- **问：为什么要把 `-Xms` 和 `-Xmx` 设为一样大？**
  - 答：避免 JVM 在运行期间反复向操作系统申请/归还堆内存；扩容过程本身会触发额外 GC，还会让 G1 的停顿预测基线失真。

---

## 11. OOM 排查实战

OOM 是线上最常见也最致命的 JVM 故障。面试问“遇到 OOM 怎么排查”，不要只背一句“用 MAT 看”，要按**“先定区域 → 分清泄漏还是溢出 → 拿现场找根路径 → 验证修复”**的工程闭环回答。

### 11.1 五类常见 OOM 对照表

| 报错信息 | 耗尽的区域 | 常见根因 | 第一步排查手段 |
|---|---|---|---|
| `Java heap space` | 堆 | 内存泄漏（静态集合、`ThreadLocal`、未关资源）或堆容量不足/一次性大对象 | `-XX:+HeapDumpOnOutOfMemoryError` + MAT 看 Dominator Tree 与 GC Roots |
| `GC overhead limit exceeded` | 堆（回收风暴） | JVM 花费 >98% 时间做 GC 却回收不到 2% 堆空间 | 同堆 OOM，几乎总是堆严重不足或泄漏尾声 |
| `Metaspace` | 元空间 | 动态生成类失控（CGLIB `Enhancer` 未复用、脚本引擎）或热部署类加载器泄漏 | `jstat -class` 看 `Loaded` 是否只增不减；`jcmd <pid> GC.class_stats` |
| `Direct buffer memory` | 直接内存 | `ByteBuffer.allocateDirect` / Netty 堆外内存未释放，或配额过小 | 查 `-XX:MaxDirectMemorySize`、Netty `ByteBuf.release()` 是否成对调用、开启 NMT 追踪 |
| `unable to create new native thread` | 系统线程/堆外栈 | 线程池失控创建过多线程，或超过 Linux `ulimit -u` / `pids.max`、容器内存耗尽 | `jstack` 看线程数与命名来源；检查 `ulimit -u` 和堆外内存余量 |

<!--lab:vm-oom-->

### 11.2 内存泄漏 vs 容量不足：怎么区分？

这是排查堆 OOM 的第一道分水岭——**容量不足可以靠扩堆或限流解决，内存泄漏扩再大堆也只是推迟爆炸**。

判断方法：拉出连续一段时间的老年代使用率曲线（看 GC 日志或监控面板里的 `Old Used`）：
- **锯齿谷底单调抬升**：每次 Full GC 后剩下的“活对象底线”一次比一次高，流量回落后也不下降 → **高度怀疑内存泄漏**；
- **随流量起伏、谷底平稳**：低峰期谷底很低，只是高峰期突然冲顶 → 往往是**容量不足、缓存预热或瞬间大对象峰值**。

<!--lab:vm-valley-->

### 11.3 堆 OOM 排查标准五步法

1. **保现场**：生产启动参数务必提前加上 `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/logs/heap.hprof`。若现场没自动生成，摘除该节点流量后用 `jmap -dump:format=b,file=heap.hprof <pid>` 导出；
2. **看直方图（Histogram）**：用 MAT 打开 `.hprof`，先看哪类对象实例数最多、浅堆（Shallow Heap）最大（注意：满屏 `byte[]` 或 `char[]` 只是表象，它们是被业务对象持有的）；
3. **看支配树（Dominator Tree）**：按 **保留堆（Retained Heap）** 排序。**浅堆**是对象自身占的字节数，**保留堆**是“如果剪断这个对象的引用，能跟着一起被 GC 释放掉的总字节数”——真正吃内存的大户（比如某个全局 `HashMap` 或积压队列）会立刻排在第一行；

<!--lab:vm-retained-->

4. **追 GC Roots 路径（Path to GC Roots）**：右键可疑大对象 → `Merge Shortest Paths to GC Roots` → 勾选 `exclude all phantom/weak/soft etc. references`（排除弱/软/虚引用，只看强引用链），一路顺藤摸瓜就能直接定位到持有它不放的静态字段或线程变量；
5. **修复并压测验证**：常见泄漏代码包括——无界静态集合/本地缓存（没设容量上限和过期策略）、`ThreadLocal` 在线程池里没 `remove()`、连接/流未关闭、监听器注册后未注销。修复后压测观察老年代谷底是否稳定。

### 11.4 堆外与“进程莫名消失”的排查

如果应用日志里**没有任何 `OutOfMemoryError`**，进程却突然退出（退出码 137 = `128 + 9`）：
1. 查宿主机内核日志：`dmesg -T | grep -i -E 'oom|killed'`，确认是否被 Linux OOM Killer 干掉；
2. 如果确认是 OOM Killer，说明 **Java 进程总 RSS 超过了容器/机器限额**；
3. 开启 `-XX:NativeMemoryTracking=summary`（或 `detail`），用 `jcmd <pid> VM.native_memory baseline` 和 `VM.native_memory summary.diff` 对比哪块堆外内存（`Internal`/`Thread`/`Class`/`Code`/`GC`）在持续上涨；
4. 若 NMT 里看不出异常，可能是 JNI/本地库（如压缩库 `Deflater`/`Inflater` 未 `end()`、glibc `malloc` 内存碎片）导致，用 `pmap -x <pid>` 或 `jemalloc` 进一步定位。

### 11.5 面试追问与常见坑

- **问：线上突然 CPU 100% 怎么排查？（常与 OOM 联动考）**
  - 答：经典四步：① `top` 找到 CPU 最高的 Java 进程 PID；② `top -Hp <pid>` 找到最耗 CPU 的线程 TID，把十进制 TID 转十六进制（`printf "%x\n" <tid>`）；③ `jstack <pid> | grep -A 30 <hex_tid>` 查看该线程正在执行什么代码；④ 如果是业务线程，看是不是死循环或高频正则/序列化；如果是 **GC Thread** 占满 CPU，说明堆快满了正在疯狂 Full GC，立刻转入 OOM 排查流程。
- **问：为什么 `ByteBuffer` 视图只有 16 字节，却可能导致 1 MiB 堆外内存无法释放？**
  - 答：`DirectByteBuffer.slice()` 或 `duplicate()` 创建的视图对象内部持有对原始 `DirectByteBuffer` 的强引用（`att` 字段），只要一个小小的切片视图还被缓存攥在手里，整块底层的 1 MiB 直接内存就无法通过 `Cleaner` 回收。同理，长字符串上截取并长期持有的大数组引用也会造成类似问题。

---

## 12. JVM 调优思路与案例

JVM 调优不是“背一套万能参数粘上去”，而是**明确量化目标 → 采集基线数据 → 定位瓶颈 → 单变量调整 → 压测验证**。绝大多数性能问题的根因都在业务代码（大对象、泄漏、锁竞争），JVM 参数只能锦上添花或兜底止损。

### 12.1 吞吐、延迟与内存的权衡

| 目标 | 核心指标 | 调优方向 |
|---|---|---|
| **高吞吐** | 业务执行时间占总时间比例（如 >99%）、QPS | Parallel GC、适当调大堆减少 GC 次数 |
| **低延迟** | P99/P999 响应时间、单次 GC 最大停顿 | G1（合理设 `MaxGCPauseMillis`）或分代 ZGC |
| **低内存** | 进程 RSS 占用 | 控制 `-Xmx`、避免大堆元数据开销、及时释放无用引用 |

**注意区分“平均停顿”和“尾部停顿”**：总停顿时间同样是 200 ms，分成 20 次 10 ms 和集中成 1 次 200 ms，吞吐占比完全相同，但后者会直接打穿在线接口的 P99 延迟 SLA。

<!--lab:vm-tail-->

### 12.2 调优标准流程与典型案例

**五步调优法**：
1. **定目标**：把“感觉有点慢”换成可验收的指标（例如“峰值 QPS 3000 下，P99 < 80 ms，Young GC 停顿 < 30 ms，Full GC = 0”）；
2. **采数据**：开启 `-Xlog:gc*,safepoint:...`、收集 `jstat` 趋势、JFR 采样和应用监控（RT、CPU、线程数）；
3. **找症状**：对照下表定位瓶颈；
4. **单变量实验**：每次只改一个参数或一处代码，记录修改前后的对照组数据（一次改五个参数，出问题根本不知道谁起作用）；
5. **固化与回滚预案**：确认有效后写入上线配置，保留一键回滚参数。

| 现象 | 常见根因 | 针对性对策 |
|---|---|---|
| **Full GC 频繁** | 内存泄漏、过早晋升、大对象频繁分配、显式 `System.gc()` | 先查泄漏；若非泄漏，调大新生代/Survivor 减少晋升，检查大对象；必要时排查显式 GC（注意 `-XX:+DisableExplicitGC` 可能影响依赖 `System.gc()` 触发堆外回收的旧 NIO 代码） |
| **Young GC 过于频繁** | Eden 空间偏小，或请求链路临时对象分配率过高 | 适当调大新生代（Parallel 用 `-Xmn`，G1 尽量不要强行锁死 `-Xmn`，否则会破坏 G1 的停顿预测自适应）；代码层减少无效拷贝和临时集合 |
| **单次停顿过长** | 大堆配 Parallel、G1 发生 `to-space exhausted` 或 Humongous 碎片 | 切 G1/分代 ZGC；G1 适当调大 `-XX:G1HeapRegionSize` 避免频繁 Humongous 分配，或放宽堆余量 |
| **过早晋升（Survivor 溢流）** | Survivor 太小，短命对象熬不过一轮就进老年代 | 固定年轻代总量时适当扩大 Survivor（调小 `-XX:SurvivorRatio`），但要注意这会挤占 Eden 空间，增加 Young GC 频率，需要找平衡点 |

<!--lab:vm-eden-->

**并发回收的余量（Headroom）原则**：无论是 G1 的并发标记还是 ZGC 的并发转移，都必须**在堆彻底写满之前**完成并发阶段。如果分配速率太高、触发阈值（如 IHOP）设得太晚，并发回收赶不上分配速度，就会发生退化停顿（Full GC 或 Allocation Stall）。提前触发并发周期或留足堆余量，是低延迟收集器稳定运行的前提。

<!--lab:vm-headroom-->

### 12.3 典型案例复盘：一次排查别急着背锅给 GC

在真实线上故障里，最常见的误判是“看到监控图上 GC 曲线有个尖峰，就认定是 GC 导致了接口超时，马上准备切收集器”。下面通过跨书实训工单 417，演示怎么用时间戳和区间交集严谨地给 GC 定责。

### 工单 417 · 一张延迟曲线能给垃圾回收定责吗 {#case-417}

工单 417 的订单服务在一次 100 ms 的超时后仍然执行了数据库操作。一位同事截到一张图，图上 GC 暂停的尖峰恰好和网关的 p99 同一分钟升高。他据此准备切换垃圾收集器。我们拿同一轮演练的原始事件做一次复核。

#### 从分钟缩到毫秒，再从毫秒缩到交集

服务启动时记录了 JVM 运行时长和应用单调时钟的对应点。映射后，请求开始时刻对应 JVM 启动后 512.000 s，以下均取相对该点的毫秒数（假设对齐误差不超过 1 ms）。并发标记只列工作区间，不包含另列的暂停。

| 事件 | 开始 (ms) | 结束 (ms) | 证据来源 |
|---|---:|---:|---|
| 应用等审核返回 | 10 | 40 | 调用链跟踪 |
| 工作线程可运行但没拿到 CPU | 40 | 100 | 操作系统调度跟踪 |
| 一次年轻代暂停 | 12 | 18 | GC 日志 |
| 并发标记工作 | 21 | 76 | GC 日志 |
| 一次重新标记暂停 | 76 | 79 | GC 日志 |
| 与重新标记关联的整个安全点 | 75 | 80 | 安全点日志 |
| 另一次年轻代暂停 | 115 | 143 | GC 日志 |

依次回答三个关键问题：

1. **网关超时前（0~100 ms）到底有多少 GC 暂停？**
   取暂停集合与 `[0, 100)` 的交集并去重：`12–18`（6 ms）和覆盖了 `76–79` 的安全点 `75–80`（5 ms）不能重复计费，合计 **11 ms**。至于 `115–143` 那次 28 ms 的显眼长暂停，发生在 100 ms 超时之后，根本解释不了这次超时。
2. **在线程已就绪却卡住的 60 ms（40~100 ms）里，GC 占了多少？**
   与安全点窗口相交的只有 `75–80`，共 **5 ms**。并发标记的 55 ms 里应用线程本来是可以运行的（最多竞争 CPU 带宽），把它全算成 STW 停顿是典型误判。
3. **如果抹掉这 5 ms 暂停，请求就一定快 5 ms 吗？**
   不一定。如果容器 CPU 配额从 25 ms 到 100 ms 一直处于被限流（CFS Throttling）状态，就算没有 `75–80` 这 5 ms 安全点，工作线程依然要等到 100 ms 才能拿到 CPU。区间重叠只能给出“可能影响的上界”，不能替代对照验证。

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
```

<!--lab:vm-case-->

#### 再看一次“堆快满了”的日志

同一个 G1 服务的堆上限是 2 GiB，下面是相邻三次年轻代回收记录：

| 暂停 | 距上次结束间隔 | 回收前 | 回收后 | 暂停时长 |
|---|---:|---:|---:|---:|
| A | — | 1,760 MiB | 760 MiB | 6 ms |
| B | 0.50 s | 1,780 MiB | 780 MiB | 7 ms |
| C | 0.25 s | 1,800 MiB | 790 MiB | 8 ms |

- 从 A 后到 B 前，净分配 1,020 MiB / 0.50 s ≈ 2,040 MiB/s；B 后到 C 前同样分配 1,020 MiB，间隔减半，分配速率翻倍到 ≈ 4,080 MiB/s。如果保持 8 ms 暂停每 250 ms 应用时间发生一次，暂停占墙钟比例约为 `8 / (250 + 8) ≈ 3.1%`；
- 回收后占用从 760 升到 790 MiB **不足以证明内存泄漏**，因为单次 Young GC 不回收老年代垃圾，晋升、缓存预热或排队任务都会抬高这个读数。要判断是否泄漏，必须看相近负载下完整回收后的长期谷底趋势并结合堆转储确认保留路径。

#### 用单变量复测区分假设

在演练环境开启 GC 与安全点日志：

```bash
-Xlog:gc*,safepoint:file=order-gc.log:uptimemillis,level,tags:filecount=4,filesize=16M
```

用相同流量和预热条件做两组对照实验：第一组只减少业务临时对象拷贝，第二组只放宽容器 CPU 限额。如果减少分配后 GC 更稀疏但超时数几乎没变，而放宽 CPU 预算后就绪等待立刻消失，就证明这次超时的主因是 CPU 调度限流，切垃圾收集器根本治不了本。

另外记住一个统计学常识：**不能直接拿“网关 p99（140 ms）减去 GC p99（28 ms）= 112 ms”来承诺优化收益**——两个分位数来自不同事件集合，慢请求和长暂停未必一一对应，必须按单请求时间线对齐并复测。

> **跨书实训 3 / 8**　[上一篇 · 调用方超时以后，谁还在执行扣库存](02-Java并发编程.md#case-417)　·　[下一篇 · 没有收到提交回执，如何找回那笔订单](06-MySQL.md#case-417)

---

## 13. 高频自测题与参考资料

### 13.1 分主题自测表

先盖住右侧“核心要点”口头作答，再核对检查；能顺畅答对八成以上，JVM 这一关就稳了。

| 主题 | 高频面试题 | 核心要点 |
|---|---|---|
| 内存区域 | 运行时数据区分哪几块？哪些共享？ | 堆、方法区（元空间）共享；虚拟机栈、本地方法栈、程序计数器私有；直接内存常一并考察 |
| 内存区域 | 哪个区域唯一不会 OOM？ | 程序计数器（只存指令行号，大小固定） |
| 内存区域 | 元空间和永久代的区别？ | 元空间在本地内存（JDK 8+），取代堆内永久代；字符串常量池 JDK 7 已迁入堆 |
| 内存区域 | 栈帧里包含什么？ | 局部变量表、操作数栈、动态链接、方法返回地址 |
| 对象 | `new` 一个对象的五步流程？ | 类加载检查 → 分配内存（TLAB/指针碰撞/空闲列表）→ 零值初始化 → 设置对象头 → 执行 `<init>` |
| 对象 | 对象头里有什么？ | Mark Word（哈希、4 bit 分代年龄、锁状态）、类型指针（Klass）、数组长度（仅数组） |
| 对象 | 为什么 32 GB 以上指针压缩失效？ | 4 字节压缩指针寻址 4G 个位置 × 8 字节对象对齐 = 32 GB 上限 |
| 对象 | 逃逸分析能做什么优化？ | 标量替换（主力，不建堆对象）、锁消除 |
| GC 基础 | 怎么判断对象可回收？GC Roots 有哪些？ | 可达性分析；栈局部变量、静态变量、常量、JNI、活跃线程与同步锁对象 |
| GC 基础 | 四种引用的回收时机？ | 强永不收、软内存不足才收、弱下一次 GC 必收、虚 `get()` 为 null 仅作回收通知 |
| GC 基础 | OopMap 和安全点的作用？ | OopMap 精确标出栈/寄存器里的引用位置；安全点让线程协作暂停进入 STW |
| GC 算法 | 三种基础 GC 算法的优缺点？ | 清除有碎片；复制无碎片但省时依赖低存活率；整理无碎片且利用率 100% 但移动耗时 |
| GC 算法 | 卡表/记忆集解决什么问题？ | 写屏障标记跨代/跨 Region 引用所在的 512B 脏卡，Minor GC 免扫整个老年代 |
| GC 算法 | 三色标记漏标的条件与解法？ | 同时满足“黑→白新引用”且“灰失去白引用”；CMS 用增量更新破条件 1，G1 用 SATB 破条件 2 |
| 收集器 | JDK 8 和 JDK 17 默认收集器？ | JDK 8：Parallel Scavenge + Parallel Old；JDK 9+/17/21：G1 |
| 收集器 | G1 为什么能做到停顿可预测？ | 堆切等大 Region，按回收价值排序，在 `MaxGCPauseMillis` 预算内优先回收垃圾最多的 Region |
| 收集器 | ZGC 为什么能做到亚毫秒停顿？ | 着色指针 + 读屏障（自愈）实现并发转移，停顿不随堆大小增长；JDK 21 引入分代 ZGC |
| 分配策略 | 对象什么时候进入老年代？ | 达龄（默认 15）、动态年龄判定（Survivor 累计超 50%）、空间担保晋升、大对象直接进入 |
| 类加载 | 类加载五个阶段？准备和初始化的区别？ | 加载→验证→准备→解析→初始化；准备设零值（编译期 `final` 常量直接赋值），初始化执行 `<clinit>()` |
| 类加载 | 什么是双亲委派？有什么好处？ | 向上委派父加载器，找不到再自己加载；防止核心 API 被篡改、避免重复加载 |
| 类加载 | 怎么打破双亲委派？举两个例子 | 重写 `loadClass()`（Tomcat WebApp 隔离热部署）或用 TCCL（JDBC/SPI 反向加载驱动） |
| 诊断工具 | 查 GC、线程、堆分别用什么命令？ | `jstat -gcutil`、`jstack`、`jmap -dump` / `jcmd`、`-Xlog:gc*` |
| OOM 排查 | 堆 OOM 怎么定位？怎么分泄漏还是溢出？ | 堆转储 + MAT 看 Dominator Tree 和 GC Roots 路径；看老年代 GC 后谷底是否单调抬升 |
| 调优 | JVM 调优的第一步是什么？ | 先定目标并测量基线（GC 日志、监控），每次只改一个变量做对照验证 |

### 13.2 深度追问自测（先口述，再回正文核对）

1. **三色标记**：如果只把黑→白的新引用记下来（增量更新），为什么重新标记阶段还要重新扫描那个黑色对象？相比之下 SATB 记录的是旧引用还是新引用？
2. **对象布局与并发**：为什么说 DCL 单例模式需要 `volatile` 和对象的“五步创建流程”直接相关？
3. **收集器选型**：一台 4 核 4 GB 的容器，堆配 2 GB，应该选 G1 还是 Parallel？为什么说“小堆用 G1 未必划算”？
4. **类加载**：两个自定义类加载器加载了完全相同的 `Plugin.class` 字节码，为什么强制类型转换会报 `ClassCastException`？宿主机和插件之间怎么共享接口类型？
5. **容器 OOM**：为什么线上容器 `-Xmx` 设为 3.5 GB（容器限额 4 GB），日志里没报 `OutOfMemoryError`，进程却被 `kill -9` 了？用什么命令排查堆外内存？

### 13.3 考前 15 分钟速记框架

- **内存区域**：堆与元空间共享，栈与 PC 私有；PC 唯一不 OOM，元空间在本地内存须设上限；
- **对象一生**：加载检查 → TLAB/堆分配 → 零值 → 对象头（Mark Word/Klass）→ `<init>`；
- **垃圾回收**：GC Roots 可达性 + 四种引用；新生代复制、老年代整理；卡表防全堆扫、写屏障防漏标；
- **收集器选型**：吞吐选 Parallel，通用默认 G1，超大堆极低延迟上 JDK 21+ 分代 ZGC；
- **类加载**：五阶段 + 主动/被动引用 + 双亲委派保安全；SPI 用 TCCL、Tomcat 重写 `loadClass()` 打破；
- **排查调优**：先看报错定区域，泄漏看谷底抬升、MAT 追 GC Roots；调优先测量、单变量对照验证。

### 13.4 参考资料

- 《深入理解 Java 虚拟机（第 3 版）》（周志明）——JVM 底层原理经典教材
- [Oracle JDK 21 Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/)——官方 G1/ZGC 调优权威文档
- [Oracle JDK 17 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/17/troubleshoot/)——官方诊断工具与 OOM 排查手册
- [JEP 363: Remove the Concurrent Mark Sweep (CMS) Garbage Collector](https://openjdk.org/jeps/363)
- [JEP 377: ZGC: A Scalable Low-Latency Garbage Collector](https://openjdk.org/jeps/377) & [JEP 439: Generational ZGC](https://openjdk.org/jeps/439)
- [Arthas 官方文档](https://arthas.aliyun.com/doc/)——线上诊断实战工具
