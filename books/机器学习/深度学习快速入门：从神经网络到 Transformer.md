# 深度学习：从神经网络到 Transformer 衔接

## 怎么用这份笔记

- 先按 0 学习地图建立主线，再逐阶段阅读；每章开头配结构图，正文保留完整原理、代码与示例。
- 面试前重点看每章的「高频面试题」与最后的查漏补缺章节。
- 例程与命令建议在本地跑一遍，结合 AgentHub / Interview-Forge 项目理解。

## 目录

- [0. 学习地图：深度学习面试考什么](#0-学习地图深度学习面试考什么)
- [1. 神经网络基础](#1-神经网络基础)
- [2. 神经网络是如何训练的](#2-神经网络是如何训练的)
- [3. 深层神经网络的训练技术](#3-深层神经网络的训练技术)
- [4. CNN 卷积神经网络](#4-cnn-卷积神经网络)
- [5. RNN、LSTM 与 GRU：序列建模](#5-rnnlstm-与-gru序列建模)
- [6. Attention 与 Transformer（衔接篇）](#6-attention-与-transformer衔接篇)

## 0. 学习地图：深度学习面试考什么

传统机器学习已经学完，接下来我们正式进入深度学习。

这次课程会按照神经网络的发展逻辑展开：先理解最基础的神经元，再理解多层神经网络如何学习，接着解决网络加深之后出现的问题，最后学习针对图像和序列数据设计的网络结构。

不会将大量高级概念提前混入基础课程。每引入一种新结构，都要先讲清楚它解决了什么问题、为什么这样设计。

### 课程规划

| 模块 | 核心内容 | 解决的问题 |
|--------|--------|--------|
| 第一模块 | 感知机、神经元、MLP、激活函数 | 神经网络是什么 |
| 第二模块 | 前向传播、反向传播、优化器、PyTorch | 神经网络如何学习 |
| 第三模块 | 参数初始化、归一化、Dropout、残差连接 | 深层网络如何稳定训练 |
| 第四模块 | CNN、卷积、池化、感受野 | 如何处理空间结构 |
| 第五模块 | RNN、LSTM、GRU | 如何处理序列与历史信息 |
| 第六模块 | Attention、Self-Attention、Transformer | 如何高效建模序列关系 |
| 第七模块 | 迁移学习、预训练、微调、深度学习实践 | 如何实际使用神经网络 |

整个课程的演进主线：

```text
线性模型（已经学过）
    ↓
感知机：实现简单分类
    ↓
多层感知机 MLP：学习复杂非线性关系
    ↓
反向传播：解决多层网络的参数学习
    ↓
深层神经网络：提高特征表达能力
    ↓
CNN：提取空间特征
    ↓
RNN：处理序列信息
    ↓
LSTM / GRU：改善长期记忆
    ↓
Attention：直接建立不同位置之间的联系
    ↓
Transformer：以注意力为核心构建网络
    ↓
预训练与迁移学习
```

全程继续使用文字、公式、文本框线图和简短代码。深度学习学完之后，再单独系统学习大语言模型。

## 1. 神经网络基础

本模块主要学习感知机、人工神经元、激活函数和多层感知机 MLP。

最重要的是搞清楚一个问题：**为什么多个简单的数学计算单元组合起来，就能够学习复杂的规律？**

### 一、从传统机器学习到神经网络

#### 1.1 回顾线性模型

之前学习的线性回归：

$$
\hat y=w_1x_1+w_2x_2+b
$$

逻辑回归：

$$
\hat y=\sigma(w_1x_1+w_2x_2+b)
$$

这两个模型的核心都是对输入特征进行加权求和。



```mermaid
flowchart TD
    n1["输入 x1 × w1 ┐"]
    n2["├ 求和 + b 输出"]
    n3["输入 x2 × w2 ┘"]
    n1 --> n2
    n2 --> n3
```



实际上，这个结构已经非常接近一个最基础的人工神经元。

神经网络并不是完全不同于传统机器学习的新事物，而是在这种简单计算结构的基础上，通过组合、连接和非线性变换逐步发展出来的。

#### 1.2 传统线性模型的局限

假设我们需要对下面两类数据进行分类。

```text
线性可分的数据：

x2
 ↑
 │ ○ ○ ○       ╱
 │  ○ ○      ╱
 │          ╱
 │        ╱      × ×
 │      ╱       × × ×
 └────────────────────→ x1
```

逻辑回归可以找到一条直线，将两个类别分开。

但是如果数据变成：

```text
非线性可分的数据：

x2
 ↑
 │ × × × × × ×
 │ ×         ×
 │ ×  ○ ○ ○  ×
 │ ×  ○ ○ ○  ×
 │ ×         ×
 │ × × × × × ×
 └────────────────────→ x1
```

无论怎样调整线性模型的权重，都无法用一条直线将两个类别分开。

传统机器学习可以通过多项式特征、SVM 核函数等方式解决这个问题。

神经网络采用另一种思路：**将多个简单计算单元组合起来，并通过训练自动学习适合任务的特征变换。**

### 二、人工神经元与感知机

#### 2.1 人工神经元是什么？

人工神经元（Artificial Neuron）是神经网络最基本的计算单元。

它受到生物神经元接收信号、整合信号、产生输出这一过程的启发。

|  |
|---|
|  |


它主要完成两步计算。

**第一步：线性变换。**

$$
z=w_1x_1+w_2x_2+w_3x_3+b
$$

**第二步：非线性变换。**

$$
a=f(z)
$$

合并起来就是：

$$
\boxed{a=f(w^Tx+b)}
$$

| 符号 | 含义 |
|--------|--------|
| $x$ | 输入特征 |
| $w$ | 权重 Weight |
| $b$ | 偏置 Bias |
| $z$ | 激活前的线性计算结果 |
| $f$ | 激活函数 Activation Function |
| $a$ | 神经元的最终输出 |

整个深度学习最基础的计算公式，就是这一行。

#### 2.2 权重和偏置分别有什么作用？

权重决定每个输入对神经元输出的影响程度。

例如：

$$
z=0.8x_1+0.2x_2-0.5
$$

如果输入为：

```python
x1 = 1
x2 = 0.5
```

那么：

$$
z=0.8\times1+0.2\times0.5-0.5=0.4
$$

偏置则用于调整神经元的整体输出和激活位置。

以一元函数为例：

```text
没有偏置：              有偏置：

y = 2x                 y = 2x + 3

直线必须经过原点        直线可以上下移动
```

如果没有偏置，模型的表达能力会受到限制。

#### 2.3 什么是感知机（Perceptron）？

感知机是一种经典的早期人工神经网络模型，主要用于二分类。

它采用阶跃函数作为激活函数：

$$
f(z)=
\begin{cases}
1,&z\geq0\\
0,&z<0
\end{cases}
$$

<figure class="book-figure"><img src="/assets/charts/dl-01-activation-step.svg?v=20261213c" alt="2.3 什么是感知机（Perceptron）？" loading="lazy"><figcaption>2.3 什么是感知机（Perceptron）？</figcaption></figure>


输入达到某个条件，就输出 1，否则输出 0。

##### 使用感知机实现 AND 逻辑门

AND 的规则是：只有两个输入都是 1，输出才为 1。

| x1 | x2 | 输出 |
|--------|--------|--------|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

假设我们设计一个感知机：

$$
z=x_1+x_2-1.5
$$

再经过阶跃函数。

```python
def perceptron(x1, x2):
    z = x1 + x2 - 1.5
    return int(z >= 0)

print(perceptron(0, 0))  # 0
print(perceptron(0, 1))  # 0
print(perceptron(1, 0))  # 0
print(perceptron(1, 1))  # 1
```

一个简单的神经元，就已经能够实现逻辑运算。

同样，通过调整权重和偏置，一个感知机还可以实现 OR、NOT 等逻辑运算。

#### 2.4 感知机如何学习参数？

刚才的权重和偏置是我们手动设计的，而感知机也可以根据训练数据自动调整这些参数。

经典的感知机学习规则为：

$$
w\leftarrow w+\eta(y-\hat y)x
$$

$$
b\leftarrow b+\eta(y-\hat y)
$$

其中 $\eta$ 为学习率。



```mermaid
flowchart TD
    n1["预测正确"]
    n2["y - ŷ = 0"]
    n3["参数保持不变"]
    n4["实际为1，预测为0"]
    n5["y - ŷ = 1"]
    n6["调整参数，使输出更倾向于1"]
    n7["实际为0，预测为1"]
    n8["y - ŷ = -1"]
    n9["调整参数，使输出更倾向于0"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



这就是一种简单的参数学习机制。

但是单层感知机存在一个重要缺陷，这个缺陷直接推动了多层神经网络的发展。

### 三、XOR 问题：为什么需要多层神经网络？

#### 3.1 什么是 XOR？

XOR 是异或运算：两个输入不同时输出 1，相同时输出 0。

| x1 | x2 | XOR |
|--------|--------|--------|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

画在坐标系中：

<figure class="book-figure"><img src="/assets/charts/dl-02-binary-xor.svg?v=20261213c" alt="3.1 什么是 XOR？" loading="lazy"><figcaption>3.1 什么是 XOR？</figcaption></figure>


你会发现，无论怎样画一条直线，都不能将两个正类与两个负类完全分开。

因此单个感知机无法实现 XOR。

#### 3.2 如何使用多个神经元解决 XOR？

我们可以将复杂问题拆分为多个简单计算。

异或运算可以由 OR、NAND 和 AND 组合实现：

$$
XOR(A,B)=AND(OR(A,B),NAND(A,B))
$$

|  |
|---|
|  |


其中每个逻辑运算都可以由一个感知机完成。

```python
def step(z):
    return int(z >= 0)

def xor(x1, x2):
    h1 = step(x1 + x2 - 0.5)    # OR
    h2 = step(-x1 - x2 + 1.5)   # NAND

    return step(h1 + h2 - 1.5)  # AND

print(xor(0, 0))  # 0
print(xor(0, 1))  # 1
print(xor(1, 0))  # 1
print(xor(1, 1))  # 0
```

这就是一个由三个计算神经元组成的多层网络。

单个神经元只能完成简单判断，而多个神经元可以先提取中间信息，再组合这些信息完成复杂判断。

**隐藏层的意义，就是对原始输入进行中间特征变换，使原本难以解决的问题变得更容易解决。**

这也是理解整个神经网络的关键。

### 四、激活函数（Activation Function）

#### 4.1 为什么神经网络必须引入非线性？

假设我们构建了一个两层神经网络，但是每一层都只有线性计算。

第一层：

$$
h=W_1x+b_1
$$

第二层：

$$
y=W_2h+b_2
$$

将第一层代入第二层：

$$
y=W_2(W_1x+b_1)+b_2
$$

展开：

$$
y=W_2W_1x+W_2b_1+b_2
$$

令：

$$
W'=W_2W_1,\quad b'=W_2b_1+b_2
$$

最终得到：

$$
\boxed{y=W'x+b'}
$$

你会发现，两层线性网络最终仍然等价于一层线性网络。

即使堆叠一百层，结果也是如此。



```mermaid
flowchart TD
    n1["没有非线性激活函数："]
    n2["线性层 线性层 线性层"]
    n3["等价于一个线性层"]
    n4["引入非线性激活函数："]
    n5["线性层 激活函数"]
    n6["线性层"]
    n7["复杂的非线性变换"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



所以，真正赋予多层神经网络复杂表达能力的，是**线性变换与非线性变换的交替组合**。

这就是激活函数存在的根本原因。

#### 4.2 Sigmoid

这是我们在逻辑回归中已经学习过的函数。

$$
f(x)=\frac{1}{1+e^{-x}}
$$

<figure class="book-figure"><img src="/assets/charts/dl-03-activation-sigmoid.svg?v=20261213c" alt="4.2 Sigmoid" loading="lazy"><figcaption>4.2 Sigmoid</figcaption></figure>


它将任意实数映射到 0～1 之间。

```python
import numpy as np

def sigmoid(x):
    return 1 / (1 + np.exp(-x))

print(sigmoid(-2))  # 0.119
print(sigmoid(0))   # 0.5
print(sigmoid(2))   # 0.881
```

##### Sigmoid 有什么问题？

观察它的导数：

$$
f'(x)=f(x)(1-f(x))
$$

| 输入 x | Sigmoid 输出 | 导数 |
|--------|--------|--------|
| \-10 | 0.000045 | 0.000045 |
| \-2 | 0.119 | 0.105 |
| 0 | 0.500 | 0.250 |
| 2 | 0.881 | 0.105 |
| 10 | 0.999955 | 0.000045 |

可以发现，当输入的绝对值比较大时，导数接近 0。

这种区域称为饱和区（Saturation Region）。

<figure class="book-figure"><img src="/assets/charts/dl-04-activation-sigmoid.svg?v=20261213c" alt="Sigmoid 有什么问题？" loading="lazy"><figcaption>Sigmoid 有什么问题？</figcaption></figure>


在饱和区中，即使输入发生较大变化，输出也几乎没有变化。

当网络层数较多时，反向传播需要不断乘上各层的导数，这些很小的数值相乘就会导致梯度越来越小。

这称为**梯度消失（Vanishing Gradient）**。

因此，Sigmoid 现在主要用于二分类输出层和某些门控结构，而不再是普通深层网络隐藏层的首选。

#### 4.3 Tanh

Tanh 是双曲正切函数。

$$
f(x)=\tanh(x)=\frac{e^x-e^{-x}}{e^x+e^{-x}}
$$

它与 Sigmoid 非常相似，但是输出范围为 -1～1。

<figure class="book-figure"><img src="/assets/charts/dl-05-activation-tanh.svg?v=20261213c" alt="4.3 Tanh" loading="lazy"><figcaption>4.3 Tanh</figcaption></figure>


| 输入 | Sigmoid | Tanh |
|--------|--------|--------|
| \-2 | 0.119 | \-0.964 |
| \-1 | 0.269 | \-0.762 |
| 0 | 0.500 | 0 |
| 1 | 0.731 | 0.762 |
| 2 | 0.881 | 0.964 |

Tanh 的优点是以 0 为中心，使隐藏层可以输出正值和负值。

但是它仍然存在饱和区和梯度消失问题。

后面学习 RNN 和 LSTM 时还会遇到 Tanh。

#### 4.4 ReLU：最经典的隐藏层激活函数

ReLU 全称 Rectified Linear Unit，即修正线性单元。

它的公式极其简单：

$$
\boxed{ReLU(x)=\max(0,x)}
$$

<figure class="book-figure"><img src="/assets/charts/dl-06-activation-relu.svg?v=20261213c" alt="4.4 ReLU：最经典的隐藏层激活函数" loading="lazy"><figcaption>4.4 ReLU：最经典的隐藏层激活函数</figcaption></figure>


```python
def relu(x):
    return max(0, x)

print(relu(-2))  # 0
print(relu(0))   # 0
print(relu(3))   # 3
```

##### 为什么这么简单的函数如此重要？

因为 ReLU 具有三个非常好的特点。

**第一，提供非线性表达能力。**

虽然 ReLU 在正数区域是线性的，在负数区域输出 0，但整个函数不是线性的。

**第二，计算简单。**

只需要判断输入是否大于 0，不需要指数计算。

**第三，缓解梯度消失。**

它在非零位置的导数为：

$$
f'(x)=
\begin{cases}
0,&x<0\\
1,&x>0
\end{cases}
$$

当输入为正数时，梯度可以直接通过激活函数，而不像 Sigmoid 那样被不断缩小。

##### ReLU 如何表示复杂曲线？

这是一个非常值得理解的地方。

一个 ReLU 可以构造一个折线拐点：

<figure class="book-figure"><img src="/assets/charts/dl-07-activation-relu.svg?v=20261213c" alt="ReLU 如何表示复杂曲线？" loading="lazy"><figcaption>ReLU 如何表示复杂曲线？</figcaption></figure>


通过偏置，可以改变拐点的位置：

$$
h_1=ReLU(x-1)
$$

$$
h_2=ReLU(x-3)
$$

再通过权重组合多个 ReLU，就可以构造更加复杂的分段线性函数。

例如：

$$
y=ReLU(x-1)-ReLU(x-3)
$$

<figure class="book-figure"><img src="/assets/charts/dl-08-activation-relu.svg?v=20261213c" alt="ReLU 如何表示复杂曲线？" loading="lazy"><figcaption>ReLU 如何表示复杂曲线？</figcaption></figure>


多个神经元可以构造多个拐点，再通过不同层进行组合，从而表达复杂的函数关系。

这就是 ReLU 神经网络能够拟合复杂曲线的直观原因。

#### 4.5 ReLU 的改进：Leaky ReLU、GELU、SiLU

ReLU 存在一个问题：当输入为负数时，输出和梯度都是 0。

如果某个神经元长期处于负数区域，就可能无法继续有效学习。

这称为 Dying ReLU，即神经元死亡问题。

##### Leaky ReLU

为负数区域保留一个较小的斜率。

$$
f(x)=
\begin{cases}
x,&x\geq0\\
0.01x,&x<0
\end{cases}
$$

<figure class="book-figure"><img src="/assets/charts/dl-09-activation-leaky.svg?v=20261213c" alt="Leaky ReLU" loading="lazy"><figcaption>Leaky ReLU</figcaption></figure>


##### GELU 与 SiLU

这两种函数采用更加平滑的非线性变换。

GELU：

$$
GELU(x)=x\Phi(x)
$$

其中 $\Phi(x)$ 是标准正态分布的累积分布函数。

SiLU：

$$
SiLU(x)=x\cdot Sigmoid(x)
$$

它们不像 ReLU 那样直接将所有负数截断为 0，而是平滑地调整输入信号。

后面学习 Transformer 时会再次遇到这些函数。

#### 4.6 常见激活函数总结

| 激活函数 | 输出范围 | 核心特点 | 常见应用 |
|--------|--------|--------|--------|
| Step | 0 或 1 | 硬阈值判断 | 经典感知机 |
| Sigmoid | \(0,1) | 概率转换 | 二分类输出层、门控 |
| Tanh | \(-1,1) | 以0为中心 | RNN、LSTM |
| ReLU | [0,+∞) | 简单、计算高效 | MLP、CNN 隐藏层 |
| Leaky ReLU | 实数 | 负数区域保留梯度 | 改进 ReLU |
| GELU | 实数的子区间 | 平滑非线性 | Transformer |
| SiLU | 实数的子区间 | 平滑门控式变换 | 现代神经网络 |
| Softmax | 概率分布 | 多个类别共同归一化 | 多分类输出层 |

现阶段重点掌握 **Sigmoid、ReLU、Softmax**，其他函数理解设计思想即可。

### 五、多层感知机（MLP）

Multilayer Perceptron，简称 MLP。

MLP 是最基础的现代神经网络结构，也是理解后续各种深度学习网络的起点。

#### 5.1 MLP 的网络结构

```text
输入层          隐藏层1        隐藏层2       输出层

  x1 ●           ● h1           ●
       ╲       ╱   ╲          ╱   ╲
  x2 ● ──────── ● h2 ────────── ● ───→ ● y1
       ╱       ╲   ╱          ╲   ╱
  x3 ●           ● h3           ●
       ╲       ╱
                  ● h4
```

示意图省略了部分连接。

MLP 中主要包含三种层。

| 网络层 | 作用 |
|--------|--------|
| Input Layer 输入层 | 接收原始特征 |
| Hidden Layer 隐藏层 | 对特征进行变换与组合 |
| Output Layer 输出层 | 产生最终预测结果 |

每个隐藏层都可以包含多个神经元。

如果相邻两层中的每个神经元都相互连接，那么这种网络层称为全连接层（Fully Connected Layer），也称 Dense Layer 或 Linear Layer。

#### 5.2 为什么一层需要多个神经元？

假设输入是三个网络指标：



x1：RTT x2：丢包率 x3：接收功率



每个神经元都可以学习不同的权重。

```text
神经元1：

h1 = ReLU(0.8x1 + 0.2x2 - 0.1x3 + b1)

神经元2：

h2 = ReLU(0.1x1 + 0.9x2 - 0.5x3 + b2)

神经元3：

h3 = ReLU(0.3x1 + 0.4x2 - 0.8x3 + b3)
```

由于权重不同，每个神经元对输入具有不同的响应方式。

多个神经元共同构成一组新的特征表示。



```mermaid
flowchart TD
    n1["原始特征："]
    n2["[x1, x2, x3]"]
    n3["第一层神经网络"]
    n4["中间特征："]
    n5["[h1, h2, h3, h4]"]
    n6["第二层神经网络"]
    n7["进一步组合后的特征："]
    n8["[g1, g2]"]
    n9["输出层"]
    n10["预测结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```



这也是深度学习中非常重要的思想：**特征不是全部由人工设计的，而是可以在模型训练过程中自动学习出来。**

#### 5.3 全连接层如何使用矩阵计算？

假设第一层包含 3 个输入特征、4 个输出神经元。

```text
输入：

x = [x1, x2, x3]

输出：

h = [h1, h2, h3, h4]
```

每个神经元都需要 3 个权重和 1 个偏置。

因此：



神经元1：3个权重 + 1个偏置 神经元2：3个权重 + 1个偏置 神经元3：3个权重 + 1个偏置 神经元4：3个权重 + 1个偏置



可以将所有权重组合成矩阵，统一计算。

采用行向量的表示方式：

$$
H=f(XW+b)
$$

维度变化为：



输入 X           权重 W           输出 H

(1, 3)     ×     (3, 4)     =     (1, 4)

+ 偏置 (4,)



如果一次输入 32 个样本：

```text
X：(32, 3)
W：(3, 4)
b：(4,)

H = ReLU(XW + b)

H：(32, 4)
```

这样便能够同时计算一批样本在所有神经元上的输出。

这也是为什么神经网络内部大量使用矩阵乘法。

#### 5.4 网络层数、宽度与参数量

假设有一个网络：



```mermaid
flowchart TD
    n1["输入层 隐藏层1 隐藏层2 输出层"]
    n2["10 64 32 3"]
    n1 --> n2
```



网络的宽度（Width）表示每层神经元的数量。

网络的深度（Depth）通常按照具有计算变换的网络层数衡量，这里有三个全连接层。

##### 如何计算参数量？

全连接层的参数量计算公式：

$$
\boxed{Params=N_{in}N_{out}+N_{out}}
$$

也就是：



权重数量 = 输入维度 × 输出维度 偏置数量 = 输出维度



计算上述网络的参数量：

| 网络层 | 权重 | 偏置 | 参数量 |
|--------|--------|--------|--------|
| Linear(10, 64) | 640 | 64 | 704 |
| Linear(64, 32) | 2048 | 32 | 2080 |
| Linear(32, 3) | 96 | 3 | 99 |
| 合计 | 2784 | 99 | **2883** |

普通 ReLU、Sigmoid 等激活函数本身没有可训练参数。

这也是以后计算神经网络、Transformer 和大模型参数量的基础。

### 六、为什么深度学习需要多个隐藏层？

#### 6.1 浅层网络与深层网络



```mermaid
flowchart TD
    n1["浅层神经网络："]
    n2["输入 隐藏层 输出"]
    n3["深层神经网络："]
    n4["输入 隐藏层1 隐藏层2 隐藏层3 ... 输出"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



单个隐藏层只要足够宽，在一定条件下就能够逼近非常复杂的连续函数。

这就是著名的通用逼近定理（Universal Approximation Theorem）。

那为什么还需要深层网络？

因为深层结构能够通过逐层组合简单特征，更高效地表示某些复杂规律。

#### 6.2 分层特征学习

以图像识别为例，深层视觉网络可以逐渐形成如下特征表示：



```mermaid
flowchart TD
    n1["原始图像像素"]
    n2["第一层：边缘、颜色、方向"]
    n3["第二层：纹理、线条、简单形状"]
    n4["第三层：眼睛、耳朵、轮廓"]
    n5["第四层：完整的对象特征"]
    n6["输出：猫 / 狗 / 汽车"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



高层特征是低层特征的组合。

类似于：

```text
字母 → 单词 → 句子 → 段落
```

这种逐层提取和组合特征的能力，是深度学习的重要优势。

而传统机器学习往往需要先由人设计这些特征，再交给模型进行学习。

| 对比 | 传统机器学习 | 深度学习 |
|--------|--------|--------|
| 特征来源 | 人工构造为主 | 模型自动学习为主 |
| 特征变换 | 通常由独立步骤完成 | 融入网络内部 |
| 典型计算 | 距离、概率、树划分 | 多层矩阵运算与非线性变换 |
| 主要优势 | 简单、高效、适合结构化数据 | 强大的分层特征表达能力 |

### 七、输出层应该如何设计？

神经网络的隐藏层负责提取特征，而输出层需要根据任务进行设计。

这是实际编写神经网络时必须掌握的知识。

#### 7.1 回归任务

例如预测房价、RTT、温度。



```mermaid
flowchart TD
    n1["输入特征"]
    n2["隐藏层"]
    n3["Linear(32, 1)"]
    n4["预测数值：125.8"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



普通回归任务的输出层通常不需要激活函数，直接输出连续数值。

常见损失函数：MSE、MAE。

#### 7.2 二分类任务

例如判断链路是否发生故障。



```mermaid
flowchart TD
    n1["输入特征"]
    n2["隐藏层"]
    n3["Linear(32, 1)"]
    n4["Logit"]
    n5["Sigmoid"]
    n6["故障概率：0.87"]
    n7["阈值判断"]
    n8["故障"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



常见损失函数：二元交叉熵 BCE。

#### 7.3 多分类任务

例如识别正常、拥塞、故障三种互斥状态。



```mermaid
flowchart TD
    n1["输入特征"]
    n2["隐藏层"]
    n3["Linear(32, 3)"]
    n4["Logits："]
    n5["[2.0, 1.0, 0.1]"]
    n6["Softmax"]
    n7["[0.659, 0.242, 0.099]"]
    n8["选择概率最大的类别"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



Softmax 的公式：

$$
p_i=\frac{e^{z_i}}{\sum_j e^{z_j}}
$$

它使所有类别的概率之和等于 1。

常见损失函数：多分类交叉熵。

#### 7.4 多标签分类任务

例如识别一张图片中是否同时包含猫、狗和汽车。



```mermaid
flowchart TD
    n1["三个独立的输出分数"]
    n2["分别执行 Sigmoid"]
    n3["猫： 0.91"]
    n4["狗： 0.87"]
    n5["汽车： 0.03"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



一张图片可以同时包含猫和狗，因此各个标签的概率不需要加起来等于 1。

##### 输出层设计速查表

| 任务 | 输出神经元 | 概率转换 | 常见损失 |
|--------|--------|--------|--------|
| 单目标回归 | 1 | 无 | MSE |
| 二分类 | 1 | Sigmoid | BCE |
| C 类互斥分类 | C | Softmax | Cross Entropy |
| C 类多标签分类 | C | 分别使用 Sigmoid | BCE |

在 PyTorch 中，`CrossEntropyLoss` 和 `BCEWithLogitsLoss` 已经包含相应的概率转换计算，因此训练时通常直接传入原始 Logits。

### 八、使用 PyTorch 搭建第一个神经网络

现在我们只搭建网络结构、观察网络计算过程，下一模块再正式学习如何训练。

假设任务有 10 个输入特征、3 个输出类别。

```python
import torch
import torch.nn as nn

model = nn.Sequential(
    nn.Linear(10, 64),
    nn.ReLU(),

    nn.Linear(64, 32),
    nn.ReLU(),

    nn.Linear(32, 3)
)

# 模拟一批16个样本
X = torch.randn(16, 10)

# 前向计算
logits = model(X)

print(logits.shape)
# torch.Size([16, 3])
```

对应的网络结构：



```mermaid
flowchart TD
    n1["输入 X"]
    n2["(16, 10)"]
    n3["Linear(10, 64)"]
    n4["(16, 64)"]
    n5["ReLU"]
    n6["Linear(64, 32)"]
    n7["(16, 32)"]
    n8["Linear(32, 3)"]
    n9["(16, 3)"]
    n10["输出 Logits"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```



可以发现，激活函数不会改变张量的形状，而全连接层会改变特征维度。

##### 8.1 nn.Sequential 是什么？

它是 PyTorch 提供的顺序容器，将多个网络层按照定义顺序连接起来。

```python
model = nn.Sequential(
    nn.Linear(10, 64),
    nn.ReLU(),
    nn.Linear(64, 3)
)
```

它的执行逻辑相当于：

```python
h = linear1(X)
h = relu(h)
y = linear2(h)
```

##### 8.2 如何使用 nn.Module 自定义模型？

`nn.Sequential` 适合简单的顺序网络。

更复杂的网络通常通过继承 `nn.Module` 进行定义。

```python
import torch.nn as nn

class MLP(nn.Module):

    def __init__(self):
        super().__init__()

        self.fc1 = nn.Linear(10, 64)
        self.fc2 = nn.Linear(64, 32)
        self.fc3 = nn.Linear(32, 3)

        self.relu = nn.ReLU()

    def forward(self, x):

        x = self.relu(self.fc1(x))
        x = self.relu(self.fc2(x))
        x = self.fc3(x)

        return x
```

使用方式：

```python
model = MLP()

X = torch.randn(16, 10)

output = model(X)
```

其中：

| 方法 | 作用 |
|--------|--------|
| `__init__()` | 定义网络层与相关参数 |
| `forward()` | 定义输入如何经过网络 |
| `model(X)` | 执行模型的前向计算 |
| `model.parameters()` | 获取模型的参数 |

后面学习 CNN、RNN、Transformer 时，都离不开 `nn.Module` 这种定义方式。

##### 8.3 查看模型参数

```python
for name, param in model.named_parameters():
    print(name, param.shape)
```

输出：

```text
fc1.weight  torch.Size([64, 10])
fc1.bias    torch.Size([64])

fc2.weight  torch.Size([32, 64])
fc2.bias    torch.Size([32])

fc3.weight  torch.Size([3, 32])
fc3.bias    torch.Size([3])
```

注意，PyTorch 的 `Linear` 层权重按照 `(输出维度, 输入维度)` 存储，所以它实际执行的是：

$$
Y=XW^T+b
$$

计算模型总参数量：

```python
total = sum(p.numel() for p in model.parameters())

print(total)
# 2883
```

与我们之前手动计算的结果完全一致。

### 九、常见神经网络架构的初步认识

有了 MLP 的基础，我们就可以认识后续课程中的几种网络为什么会被设计出来。

| 网络 | 中文名称 | 主要设计思想 |
|--------|--------|--------|
| MLP | 多层感知机 | 全连接与非线性变换 |
| CNN | 卷积神经网络 | 局部连接、权重共享 |
| RNN | 循环神经网络 | 将历史状态传递给下一时刻 |
| LSTM | 长短期记忆网络 | 使用门控机制管理记忆 |
| GRU | 门控循环单元 | 简化循环网络的门控结构 |
| Transformer | Transformer 网络 | 使用注意力建立不同位置之间的联系 |



MLP 全部特征直接进行连接 适合固定维度的数据

CNN 关注局部区域及空间结构 适合图像等具有空间关系的数据

RNN 当前输入 + 历史状态 适合具有顺序关系的数据

Transformer 通过注意力建立元素之间的关系 适合文本、图像、音频等多种数据



这些网络看起来差异很大，但是底层仍然共享很多基本思想：



可训练参数 + 数学运算 + 非线性变换 + 损失函数 + 优化算法



后续学习的重点就是理解它们各自特殊的网络结构，以及这种结构为什么适合特定类型的数据。

### 十、本模块核心面试知识

| 面试问题 | 核心答案 |
|--------|--------|
| 人工神经元的本质是什么？ | 加权求和、偏置与激活函数的组合 |
| 权重和偏置分别有什么作用？ | 控制输入贡献与调整激活位置 |
| 感知机与逻辑回归有什么区别？ | 阶跃函数与 Sigmoid 概率建模，训练目标也不同 |
| 为什么单层感知机无法解决 XOR？ | XOR 是非线性可分问题 |
| 为什么神经网络需要激活函数？ | 引入非线性，避免多层网络退化为单层线性模型 |
| Sigmoid 为什么容易导致梯度消失？ | 饱和区域导数接近0，多层梯度相乘后不断缩小 |
| ReLU 为什么被广泛使用？ | 计算简单、具有非线性、正数区域梯度为1 |
| 什么是 Dying ReLU？ | 神经元长期处于负数区域，梯度为0，难以继续学习 |
| Sigmoid 与 Softmax 有什么区别？ | 独立概率转换与互斥类别概率归一化 |
| 什么是全连接层？ | 每个输出神经元与所有输入特征相连接 |
| 如何计算全连接层参数量？ | 输入维度×输出维度＋输出维度 |
| 为什么需要多个隐藏层？ | 通过逐层组合特征，更高效地表达复杂规律 |
| 深度学习与传统机器学习的核心区别是什么？ | 深度学习能够通过多层网络自动学习层次化特征 |
| Logits 是什么？ | 模型进行概率转换之前的原始预测分数 |

### 十一、本模块知识总结

```mermaid
flowchart TD
    n1["神经网络基础"]
    n2["人工神经元"]
    n1 --> n2
    n3["Weight 权重"]
    n2 --> n3
    n4["Bias 偏置"]
    n2 --> n4
    n5["加权求和"]
    n2 --> n5
    n6["感知机"]
    n1 --> n6
    n7["阶跃函数"]
    n6 --> n7
    n8["线性分类"]
    n6 --> n8
    n9["XOR 局限"]
    n6 --> n9
    n10["激活函数"]
    n1 --> n10
    n11["Sigmoid"]
    n10 --> n11
    n12["Tanh"]
    n10 --> n12
    n13["ReLU"]
    n10 --> n13
    n14["GELU / SiLU"]
    n10 --> n14
    n15["Softmax"]
    n10 --> n15
    n16["多层感知机 MLP"]
    n1 --> n16
    n17["输入层"]
    n16 --> n17
    n18["隐藏层"]
    n16 --> n18
    n19["输出层"]
    n16 --> n19
    n20["全连接层"]
    n16 --> n20
    n21["分层特征学习"]
    n16 --> n21
    n22["PyTorch 基础"]
    n1 --> n22
    n23["nn.Module"]
    n22 --> n23
    n24["nn.Linear"]
    n22 --> n24
    n25["nn.Sequential"]
    n22 --> n25
    n26["forward()"]
    n22 --> n26
    n27["parameters()"]
    n22 --> n27
```

本模块最重要的是理解三个公式：

**神经元计算：**

$$
a=f(w^Tx+b)
$$

**全连接层批量计算：**

$$
H=f(XW+b)
$$

**多层神经网络：**

$$
Y=W_3f(W_2f(W_1x+b_1)+b_2)+b_3
$$

神经网络看起来复杂，但它的基本结构就是不断重复线性变换与非线性变换。

#### 当前学习进度：1 / 7



第一模块  神经网络基础           已完成 第二模块  神经网络训练原理       待学习 第三模块  深层网络训练技术       待学习 第四模块  CNN 卷积神经网络       待学习 第五模块  RNN / LSTM / GRU      待学习 第六模块  Attention / Transformer 待学习 第七模块  迁移学习与实践         待学习



下一模块是**神经网络的训练原理**，重点解决：

- 前向传播究竟计算了什么？
- 损失函数如何衡量模型的预测质量？
- 反向传播如何计算每一层的梯度？
- SGD、Momentum、Adam 如何更新权重？
- Epoch、Batch、Step 之间是什么关系？
- PyTorch 的自动求导机制如何工作？
- `model.train()`、`model.eval()`、`torch.no_grad()` 有什么区别？
- 如何从零搭建、训练、评估并保存一个神经网络？

下一模块将使用一个完整的 PyTorch 训练案例，把这些概念全部串联起来。

第一模块解决了**神经网络如何表达复杂函数**的问题，第二模块则解决**神经网络如何通过数据自动找到这个函数**的问题。

2026/12/13 22:14:45 · gpt-6-2-thinking

## 2. 神经网络是如何训练的

上一模块，我们已经理解了人工神经元、激活函数、全连接层和多层感知机（MLP）。

现在我们知道如何搭建一个神经网络，但此时网络中的权重还没有经过学习，输出结果基本没有实际意义。

**这一模块的核心，就是理解神经网络如何从一组随机初始化的参数，逐渐变成一个具有预测能力的模型。**

整个模块围绕一条主线展开：

| 前向传播 Forward |
|---|
| 计算模型预测结果 |
| 损失函数 Loss |
| 衡量预测错误程度 |
| 反向传播 Backward |
| 计算所有参数梯度 |
| 优化器 Optimizer |
| 根据梯度更新参数 |
|  |


本模块学完之后，你应该能够独立看懂一个基本的 PyTorch 训练程序，并理解其中每一步的作用。

### 一、前向传播（Forward Propagation）

#### 1.1 什么是前向传播？

前向传播就是将输入数据按照神经网络定义的计算顺序，从输入层逐步传递到输出层，最终获得预测结果。

我们先构建一个非常简单的网络：

```text
输入层             隐藏层             输出层

 x1 ● ───────────→ ● h1 ──────┐
     ╲           ╱             │
      ╲         ╱              ├──→ ● ŷ
      ╱         ╲              │
 x2 ● ───────────→ ● h2 ──────┘

 2个输入           2个神经元          1个输出
```

假设输入为：

$$
x=[1,2]
$$

隐藏层包含两个神经元，使用 ReLU 激活函数。

第一个神经元：

$$
h_1=ReLU(0.5x_1+0.3x_2+0.1)
$$

第二个神经元：

$$
h_2=ReLU(-0.4x_1+0.8x_2-0.2)
$$

代入输入：

$$
h_1=ReLU(0.5+0.6+0.1)=1.2
$$

$$
h_2=ReLU(-0.4+1.6-0.2)=1.0
$$

假设输出层计算公式为：

$$
\hat y=0.7h_1+0.5h_2+0.1
$$

那么：

$$
\hat y=0.7\times1.2+0.5\times1+0.1=1.44
$$

整个计算过程：

|  |
|---|
| Linear(2, 2) |
| 输出：[1.2, 1.0] |
| ReLU |
| 输出：[1.2, 1.0] |
| Linear(2, 1) |
| 输出：1.44 |


这就是一次完整的前向传播。

#### 1.2 使用矩阵进行批量前向传播

实际训练时，不会只输入一个样本，而是一次输入一批样本。

假设网络结构为：

```text
10 → 64 → 32 → 3
```

输入 32 个样本：



```mermaid
flowchart TD
    n1["输入 X (32, 10)"]
    n2["全连接层1 (32, 64)"]
    n3["ReLU (32, 64)"]
    n4["全连接层2 (32, 32)"]
    n5["ReLU (32, 32)"]
    n6["全连接层3 (32, 3)"]
    n7["32个样本各自的3个类别分数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



PyTorch 代码：

```python
import torch
import torch.nn as nn

model = nn.Sequential(
    nn.Linear(10, 64),
    nn.ReLU(),
    nn.Linear(64, 32),
    nn.ReLU(),
    nn.Linear(32, 3)
)

X = torch.randn(32, 10)

pred = model(X)

print(pred.shape)  # torch.Size([32, 3])
```

这一行：

```python
pred = model(X)
```

就完成了整个网络的前向传播。

前向传播负责计算预测结果，在这个过程中不会主动更新模型的权重。

### 二、损失函数：告诉模型哪里做得不好

前向传播获得预测结果之后，需要将预测结果与真实标签进行比较。



```mermaid
flowchart TD
    n1["模型预测 ŷ ┐"]
    n2["├ 损失函数 Loss"]
    n3["真实标签 y ┘"]
    n1 --> n2
    n2 --> n3
```



假设真实值为 2，而刚才的模型预测值为 1.44。

使用平方误差：

$$
L=(1.44-2)^2=0.3136
$$

这个损失值告诉我们模型当前预测得有多好。

#### 2.1 不同任务如何选择损失函数？

前面机器学习部分已经学习过损失函数，现在重点理解它们在神经网络中的使用。

| 任务 | 网络输出 | 损失函数 |
|--------|--------|--------|
| 回归 | 连续数值 | MSELoss |
| 二分类 | 1 个 Logit | BCEWithLogitsLoss |
| 多分类 | C 个 Logits | CrossEntropyLoss |
| 多标签分类 | C 个 Logits | BCEWithLogitsLoss |

例如一个三分类任务：



类别0：猫 类别1：狗 类别2：鸟

**模型输出 Logits**：[2.0, 1.0, 0.1]

**经过 Softmax**：[0.659, 0.242, 0.099]

**真实标签**：猫，即类别0

**交叉熵**：-log(0.659) ≈ 0.417



如果下一次训练后，模型对猫的预测概率从 0.659 提升到 0.9，那么 Loss 就会从 0.417 降低到约 0.105。

这就是模型学习时希望实现的目标。

PyTorch 中：

```python
import torch
import torch.nn as nn

logits = torch.tensor([[2.0, 1.0, 0.1]])
labels = torch.tensor([0])

loss_fn = nn.CrossEntropyLoss()

loss = loss_fn(logits, labels)

print(loss.item())  # 约0.417
```

#### 2.2 为什么只有损失函数还不够？

假设网络有 100 万个参数，当前 Loss 为 0.8。

我们虽然知道预测存在错误，但是还不知道：

```mermaid
flowchart TD
    n1["Loss = 0.8"]
    n2["第1个参数应该增大还是减小？"]
    n1 --> n2
    n3["第2个参数应该修改多少？"]
    n1 --> n3
    n4["第3个参数对误差有什么影响？"]
    n1 --> n4
    n5["剩余999997个参数应该怎么办？"]
    n1 --> n5
```

损失函数提供了学习目标，但没有直接告诉我们每个参数应该怎样调整。

因此，需要计算每个参数对应的梯度。

这就引出了神经网络训练最核心的机制：反向传播。

### 三、梯度与梯度下降

#### 3.1 梯度究竟表示什么？

假设一个模型只有一个参数 $w$，损失函数为：

$$
L(w)=(w-3)^2
$$

将不同参数对应的损失画出来：

```text
Loss
  ↑
9 │ ●                             ●
8 │  ╲                           ╱
7 │   ╲                         ╱
6 │    ╲                       ╱
5 │     ╲                     ╱
4 │      ●                   ●
3 │        ╲               ╱
2 │          ╲           ╱
1 │            ●       ●
0 │                ★
  └────────────────────────────────→ w
    0     1     2  3   4     5     6

                   ★ 最优参数
```

我们希望找到使 Loss 最小的位置，也就是 $w=3$。

梯度描述的是损失函数在当前位置的变化方向和变化速度。

$$
\frac{dL}{dw}=2(w-3)
$$

| 当前参数 | 梯度 | 应该如何修改 |
|--------|--------|--------|
| 0 | \-6 | 增大参数 |
| 1 | \-4 | 增大参数 |
| 2 | \-2 | 增大参数 |
| 3 | 0 | 停止更新 |
| 4 | 2 | 减小参数 |
| 5 | 4 | 减小参数 |

负梯度指向局部下降最快的方向。

所以为了减小 Loss，我们沿着负梯度方向调整参数。

#### 3.2 梯度下降如何更新参数？

核心公式：

$$
\boxed{w_{\text{new}}=w_{\text{old}}-\eta\frac{\partial L}{\partial w}}
$$

其中 $\eta$ 是学习率（Learning Rate）。

假设：



初始参数：w = 0 学习率：  lr = 0.1



第一次更新：

$$
w=0-0.1\times(-6)=0.6
$$

第二次更新：

$$
w=0.6-0.1\times(-4.8)=1.08
$$

继续重复：

| 更新次数 | 参数 w | Loss |
|--------|--------|--------|
| 0 | 0.000 | 9.000 |
| 1 | 0.600 | 5.760 |
| 2 | 1.080 | 3.686 |
| 3 | 1.464 | 2.359 |
| 5 | 2.017 | 0.966 |
| 10 | 2.678 | 0.104 |
| 30 | 2.996 | 0.000014 |

```text
Loss
 ↑
9│ ●
 │  ╲
6│   ●
 │     ╲
4│      ●
 │        ●
2│          ●
 │            ●─●─●─●─●──★
0└────────────────────────────→ w
  0                      3.0

  不断调整参数，逐渐接近最低点
```

Python 手写实现：

```python
w = 0.0
lr = 0.1

for step in range(30):

    grad = 2 * (w - 3)

    w = w - lr * grad

    loss = (w - 3) ** 2

    print(w, loss)
```

这就是最基础的梯度下降。

#### 3.3 多个参数怎么办？

神经网络拥有大量参数，因此损失函数实际上是一个高维函数。

$$
L(w_1,w_2,\ldots,w_n)
$$

需要分别计算每个参数对应的偏导数。

$$
\nabla L=
\begin{bmatrix}
\frac{\partial L}{\partial w_1}\\
\frac{\partial L}{\partial w_2}\\
\vdots\\
\frac{\partial L}{\partial w_n}
\end{bmatrix}
$$

这就是梯度向量。

例如：



当前参数：[ 0.5,  0.8, -0.3] 对应梯度：[ 0.2, -0.4,  0.1]

学习率：0.1

更新参数：[0.48, 0.84, -0.31]



所有参数都根据各自的梯度进行更新。

现在问题变成了：神经网络内部有许多层，每个参数都可能间接影响最终结果，应该如何高效计算这些梯度？

### 四、反向传播（Backpropagation）

这是本模块最重要的一部分。

#### 4.1 为什么需要反向传播？

假设我们有一个三层网络。



```mermaid
flowchart TD
    n1["输入 X"]
    n2["第一层 W1"]
    n3["中间特征 H1"]
    n4["第二层 W2"]
    n5["中间特征 H2"]
    n6["第三层 W3"]
    n7["预测结果 ŷ"]
    n8["损失函数 Loss"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



最后一层参数 $W_3$ 会直接影响预测结果。

但是第一层参数 $W_1$ 需要经过许多中间计算才能影响最终 Loss。

```text
W1 → H1 → H2 → ŷ → Loss
```

反向传播就是利用链式求导法则，沿着这些计算关系从后向前计算梯度。

#### 4.2 链式法则是什么？

假设：

$$
y=2x
$$

$$
z=y^2
$$

我们希望知道 $x$ 发生变化时，$z$ 会怎样变化。

可以分成两个部分：

$$
\frac{dy}{dx}=2
$$

$$
\frac{dz}{dy}=2y
$$

然后相乘：

$$
\frac{dz}{dx}
=\frac{dz}{dy}\frac{dy}{dx}
=4y=8x
$$



```mermaid
flowchart TD
    n1["x y z"]
    n2["×2 平方"]
    n3["正向：计算数值"]
    n4["×2 ×2y"]
    n5["反向：计算梯度"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



复杂函数的梯度，可以拆解为多个简单函数的局部导数进行组合。

这就是反向传播的数学基础。

#### 4.3 手动计算一次完整的反向传播

我们设计一个只有两个计算层的网络。



```mermaid
flowchart TD
    n1["前向传播"]
    n2["输入 x [ w1 × x + b1 ] ReLU h"]
    n3["[ w2 × h + b2 ]"]
    n4["ŷ"]
    n5["Loss"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



假设初始参数：

```python
x = 2
y = 3          # 真实值

w1, b1 = 1, 0
w2, b2 = 2, 0
```

##### 第一步：前向传播

隐藏层：

$$
z_1=w_1x+b_1=1\times2+0=2
$$

$$
h=ReLU(z_1)=2
$$

输出层：

$$
\hat y=w_2h+b_2=2\times2+0=4
$$

损失函数采用一半平方误差，方便求导：

$$
L=\frac12(\hat y-y)^2
=\frac12(4-3)^2=0.5
$$



```text
x = 2
z1 = 2
h = 2
Loss = 0.5
```

```mermaid
flowchart TD
    n1["ŷ = 4"]
    n2["真实值 = 3"]
    n1 --> n2
```



##### 第二步：计算输出层梯度

首先计算 Loss 对预测值的梯度：

$$
\frac{\partial L}{\partial\hat y}
=\hat y-y=1
$$

因为：

$$
\hat y=w_2h+b_2
$$

所以：

$$
\frac{\partial\hat y}{\partial w_2}=h=2
$$

根据链式法则：

$$
\frac{\partial L}{\partial w_2}
=1\times2=2
$$

同样可以得到：

$$
\frac{\partial L}{\partial b_2}=1
$$

##### 第三步：计算隐藏层梯度

先计算 Loss 对隐藏层输出的影响：

$$
\frac{\partial L}{\partial h}
=
\frac{\partial L}{\partial\hat y}
\frac{\partial\hat y}{\partial h}
=1\times w_2=2
$$

由于当前 ReLU 的输入为正数，因此导数为 1。

再通过第一层计算：

$$
\frac{\partial L}{\partial w_1}
=2\times1\times x=4
$$

$$
\frac{\partial L}{\partial b_1}
=2\times1=2
$$

最终得到全部参数的梯度：

| 参数 | 当前值 | 梯度 |
|--------|--------|--------|
| w1 | 1 | 4 |
| b1 | 0 | 2 |
| w2 | 2 | 2 |
| b2 | 0 | 1 |

整个过程可以表示为：



```text
x=2 ──→ z1=2 ──→ h=2 ──→ ŷ=4 ──→ Loss=0.5
```

```mermaid
flowchart TD
    n1["前向计算："]
    n2["反向计算："]
    n3["梯度=2 梯度=2 梯度=1"]
    n4["z1 ◀ h ◀ ŷ ◀ Loss"]
    n5["├ w1.grad = 4 ├ w2.grad = 2"]
    n6["└ b1.grad = 2 └ b2.grad = 1"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



可以看出，计算前面网络层的梯度时，可以复用后面已经计算好的中间梯度。

这样就不需要为每个参数重新计算一遍完整的网络。

#### 4.4 第四步：更新参数

设置学习率为 0.05。

$$
w_{\text{new}}=w_{\text{old}}-\eta g
$$

| 参数 | 更新前 | 梯度 | 更新后 |
|--------|--------|--------|--------|
| w1 | 1.00 | 4 | 0.80 |
| b1 | 0.00 | 2 | \-0.10 |
| w2 | 2.00 | 2 | 1.90 |
| b2 | 0.00 | 1 | \-0.05 |

现在使用更新后的参数重新执行前向传播：

$$
h=ReLU(0.8\times2-0.1)=1.5
$$

$$
\hat y=1.9\times1.5-0.05=2.8
$$

新的损失：

$$
L=\frac12(2.8-3)^2=0.02
$$

对比训练前后：



训练前：

预测值：4.0 真实值：3.0 Loss：  0.5

经过一次反向传播与参数更新：

预测值：2.8 真实值：3.0 Loss：  0.02



损失成功下降。

**这就是神经网络学习的完整原理。** 大规模神经网络虽然参数更多、结构更复杂，但底层依然是在不断重复这个过程。

### 五、PyTorch 如何自动计算梯度？

刚才我们手动计算了每个参数的梯度。

但是现代神经网络可能有几百万甚至几百亿个参数，显然不可能手动编写每一个求导公式。

因此，PyTorch 提供了自动求导机制 Autograd。

#### 5.1 计算图（Computational Graph）

假设有以下代码：

```python
a = 2
b = 3

c = a * b
d = c + 4
e = d ** 2
```

这些计算之间存在依赖关系，可以表示为一张计算图。



```text
a = 2 ──┐
b = 3 ──┘             + ──→ d = 10
e = 100
```

```mermaid
flowchart TD
    n1["× c = 6 ┐"]
    n2["4 ┘"]
    n3["平方"]
    n1 --> n2
    n2 --> n3
```



每个运算节点都知道如何计算自身的局部导数。

PyTorch 在执行前向计算时，会记录需要求导的运算关系；执行反向传播时，再沿着计算图计算梯度。

#### 5.2 Autograd 自动求导

```python
import torch

w = torch.tensor(2.0, requires_grad=True)

loss = (w - 3) ** 2

loss.backward()

print(w.grad)
# tensor(-2.)
```

其中：

| 代码 | 作用 |
|--------|--------|
| `requires_grad=True` | 开启梯度跟踪 |
| `loss.backward()` | 执行反向传播 |
| `w.grad` | 获取计算得到的梯度 |

PyTorch 已经自动计算了：

$$
\frac{\partial(w-3)^2}{\partial w}
=2(w-3)=-2
$$

#### 5.3 使用 PyTorch 验证刚才的手算结果

```python
import torch

w1 = torch.tensor(1.0, requires_grad=True)
b1 = torch.tensor(0.0, requires_grad=True)

w2 = torch.tensor(2.0, requires_grad=True)
b2 = torch.tensor(0.0, requires_grad=True)

x = torch.tensor(2.0)
y = torch.tensor(3.0)

# 前向传播
h = torch.relu(w1 * x + b1)
pred = w2 * h + b2

loss = 0.5 * (pred - y) ** 2

# 反向传播
loss.backward()

print(w1.grad)  # tensor(4.)
print(b1.grad)  # tensor(2.)
print(w2.grad)  # tensor(2.)
print(b2.grad)  # tensor(1.)
```

结果与前面手动计算完全一致。



```mermaid
flowchart TD
    n1["手动求导 PyTorch 自动求导"]
    n2["写出数学公式 执行前向传播"]
    n3["使用链式法则 自动记录计算图"]
    n4["分别计算梯度 loss.backward()"]
    n5["获得全部梯度 获得全部梯度"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



#### 5.4 反向传播与梯度下降的区别

这两个概念一定要区分开。

| 概念 | 负责什么 |
|--------|--------|
| 前向传播 | 计算模型预测结果 |
| 损失函数 | 衡量预测错误程度 |
| 反向传播 | 计算每个参数的梯度 |
| 梯度下降 | 根据梯度更新模型参数 |
| 优化器 | 实现具体的参数更新策略 |

对应 PyTorch：

```python
pred = model(X)         # 前向传播
loss = loss_fn(pred, y) # 计算损失
loss.backward()         # 反向传播
optimizer.step()        # 参数更新
```

**反向传播负责计算梯度，优化器负责使用梯度。**

### 六、Batch、Epoch、Step

我们已经知道了如何完成一次参数更新，但实际训练数据可能有几万条甚至几亿条。

这些数据应该如何参与训练？

#### 6.1 三种梯度下降方式

假设训练集有 10000 个样本。

##### BGD：批量梯度下降

每次使用全部训练数据，计算一次梯度。



```mermaid
flowchart TD
    n1["10000个样本"]
    n2["计算平均损失"]
    n3["计算梯度"]
    n4["更新一次参数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



梯度比较稳定，但是一次更新的计算量很大。

##### SGD：随机梯度下降

每次使用一个样本计算梯度。



```mermaid
flowchart TD
    n1["样本1 计算梯度 更新参数"]
    n2["样本2 计算梯度 更新参数"]
    n3["样本3 计算梯度 更新参数"]
    n1 --> n2
    n2 --> n3
```



更新频率很高，但单个样本计算得到的梯度波动较大。

##### Mini-batch SGD：小批量梯度下降

将数据划分为多个小批次，每次使用一个批次计算梯度。



```mermaid
flowchart TD
    n1["全部训练数据"]
    n2["├ Batch 1：100个样本 更新参数"]
    n3["├ Batch 2：100个样本 更新参数"]
    n4["├ Batch 3：100个样本 更新参数"]
    n5["└ Batch 100 更新参数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这种方式兼顾计算效率、显存开销和梯度稳定性，是现代深度学习最常见的训练方式。

| 对比 | BGD | SGD | Mini-batch |
|--------|--------|--------|--------|
| 每次使用样本数 | 全部 | 1个 | 一小批 |
| 梯度稳定性 | 高 | 较低 | 适中 |
| 更新频率 | 低 | 高 | 适中 |
| 深度学习应用 | 较少 | 单样本形式较少 | 非常常见 |

可以通过下面的点图理解三种训练方式的优化轨迹。

```text
BGD：比较平稳

●──→●──→●──→●──→●──→★

SGD：波动较大

●
 ╲    ●       ●
  ●  ╱ ╲     ╱ ╲
   ╲╱   ●───●   ●──→★

Mini-batch：兼顾效率与稳定性

●
 ╲
  ●──●
      ╲
       ●──●──●──→★

★：目标最优区域
```

#### 6.2 Batch Size、Epoch、Step 的关系

这三个是训练中最常见的术语。

| 概念 | 含义 |
|--------|--------|
| Batch | 一批训练数据 |
| Batch Size | 每个批次包含的样本数量 |
| Epoch | 完整遍历一次训练集 |
| Step | 通常指一次优化器参数更新 |

例如：

```python
num_samples = 10000
batch_size = 100
epochs = 3
```

那么：

```text
Epoch 1
├── Batch 1   → Step 1
├── Batch 2   → Step 2
├── ...
└── Batch 100 → Step 100

Epoch 2
├── Batch 1   → Step 101
├── ...
└── Batch 100 → Step 200

Epoch 3
├── Batch 1   → Step 201
├── ...
└── Batch 100 → Step 300
```

在每个 Batch 更新一次参数的常规训练中：

$$
Steps=\left\lceil\frac{N}{BatchSize}\right\rceil\times Epochs
$$

这里假设保留最后一个不足 Batch Size 的批次。

#### 6.3 Batch Size 对训练有什么影响？

| Batch Size | 较小 | 较大 |
|--------|--------|--------|
| 显存占用 | 较低 | 较高 |
| 梯度波动 | 较大 | 较小 |
| 每轮更新次数 | 较多 | 较少 |
| 并行计算效率 | 可能较低 | 通常较高 |

较大的 Batch 能够更充分利用 GPU 并行计算能力；较小的 Batch 则可以降低显存需求，并增加每个 Epoch 的更新次数。

#### 6.4 Dataset 与 DataLoader

PyTorch 中主要使用两个组件管理训练数据。



```mermaid
flowchart TD
    n1["Dataset"]
    n2["负责提供单个样本"]
    n3["DataLoader"]
    n4["负责采样、打乱顺序、组装Batch"]
    n5["神经网络"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



代码：

```python
from torch.utils.data import TensorDataset, DataLoader
import torch

X = torch.randn(1000, 10)
y = torch.randint(0, 3, (1000,))

dataset = TensorDataset(X, y)

loader = DataLoader(
    dataset,
    batch_size=32,
    shuffle=True
)

for X_batch, y_batch in loader:

    print(X_batch.shape)  # (32, 10)
    print(y_batch.shape)  # (32,)

    break
```

`shuffle=True` 表示每次遍历数据集时重新打乱样本顺序，使训练不会过度依赖数据原本的排列顺序。

### 七、学习率与优化器（Optimizer）

#### 7.1 学习率为什么重要？

学习率控制参数更新的幅度。

$$
新参数=旧参数-学习率\times梯度
$$

学习率决定了我们沿梯度方向移动多远。

```text
学习率太小：

●─●─●─●─●─●─●─●─●··········★
每一步走得很慢

学习率合适：

●──────●────●───●──●─★
较快接近最优位置

学习率太大：

             ★ 最优点
             │
●────────────┼────────────→●
  ●←─────────┼─────────────┘
  └──────────┼────────────────→●

不断跨越最优位置，可能发散
```

训练神经网络时，学习率是最重要的超参数之一。

#### 7.2 为什么需要不同的优化器？

普通梯度下降只使用当前梯度。

但是神经网络的损失空间通常非常复杂，不同参数方向上的变化速度也不相同。

```text
                 参数 w2
                    ↑
       ╭─────────────────────╮
       │  ╭───────────────╮  │
       │  │ ╭───────────╮ │  │
       │  │ │     ★     │ │  │
       │  │ ╰───────────╯ │  │
       │  ╰───────────────╯  │
       ╰─────────────────────╯
                             → 参数 w1
```

上图表示一个狭长的损失函数等高线。

在这种情况下，普通梯度下降可能在较陡的方向反复震荡，而在较平缓的方向前进缓慢。

因此，人们设计了 Momentum、Adam 等优化器。

#### 7.3 SGD：最基础的优化器

SGD 根据当前梯度更新参数。

$$
\theta_{t+1}=\theta_t-\eta g_t
$$

PyTorch：

```python
optimizer = torch.optim.SGD(
    model.parameters(),
    lr=0.01
)
```

SGD 的思想简单，优化器额外占用的内存也比较少。

但是普通 SGD 缺少对历史梯度的利用。

#### 7.4 Momentum：动量法

Momentum 希望让参数更新具有一定的惯性。

普通梯度下降：



只考虑当前梯度



Momentum：



当前梯度 + 历史梯度趋势



公式：

$$
v_t=\beta v_{t-1}+g_t
$$

$$
\theta_{t+1}=\theta_t-\eta v_t
$$

其中 $v_t$ 保存历史梯度的累积信息。

```text
普通 SGD：

   ●         ●        ●
    ╲       ╱ ╲      ╱
     ●─────●   ●────●──→★

Momentum：

   ●
    ╲
     ●───●────●─────●──→★
```

如果某个方向上的梯度长期保持一致，Momentum 就会增强该方向上的更新趋势；如果梯度不断正负变化，就可能相互抵消，减少震荡。

PyTorch：

```python
optimizer = torch.optim.SGD(
    model.parameters(),
    lr=0.01,
    momentum=0.9
)
```

#### 7.5 AdaGrad 与 RMSProp：自适应学习率

假设模型存在两个参数：



w1：梯度经常很大

w2：梯度经常很小



如果两个参数完全采用相同的学习率，更新速度可能非常不均衡。

因此可以根据各个参数的历史梯度大小，分别调整它们的有效更新步长。

AdaGrad 和 RMSProp 都采用了这种思想。

| 优化器 | 核心设计 |
|--------|--------|
| AdaGrad | 累积历史梯度平方，调整更新步长 |
| RMSProp | 使用梯度平方的移动平均，避免步长持续缩小 |

这两种算法理解设计思想即可，重点学习下面的 Adam。

#### 7.6 Adam：自适应矩估计

Adam（Adaptive Moment Estimation）结合了两个重要思想。

|  |
|---|
|  |
|  |


它内部维护两组状态。

$$
m_t=\beta_1m_{t-1}+(1-\beta_1)g_t
$$

$$
v_t=\beta_2v_{t-1}+(1-\beta_2)g_t^2
$$

经过偏差校正后，更新参数：

$$
\theta_{t+1}
=\theta_t-\eta
\frac{\hat m_t}{\sqrt{\hat v_t}+\epsilon}
$$

不需要背诵全部公式，重点是理解分子和分母的作用：

- 分子：参考历史梯度的方向和趋势。
- 分母：根据历史梯度的大小调整实际更新幅度。
- 全局学习率：控制整体更新强度。

代码：

```python
optimizer = torch.optim.Adam(
    model.parameters(),
    lr=0.001
)
```

Adam 通常具有较好的初始收敛速度，是搭建基础神经网络时非常常用的优化器。

#### 7.7 AdamW 是什么？

AdamW 在 Adam 的基础上，将权重衰减（Weight Decay）与自适应梯度更新解耦。

权重衰减的作用与之前学习的正则化有关，通过约束模型权重改善泛化能力。



```mermaid
flowchart TD
    n1["Adam："]
    n2["梯度信息 自适应更新 模型参数"]
    n3["AdamW："]
    n4["梯度信息 自适应更新 ┐"]
    n5["├ 模型参数"]
    n6["权重衰减 独立执行 ┘"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



```python
optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=0.001,
    weight_decay=0.01
)
```

后面学习 Transformer 和模型微调时，AdamW 会经常出现。

##### 优化器总结

| 优化器 | 核心思想 | 记忆关键词 |
|--------|--------|--------|
| SGD | 根据当前梯度更新 | 当前方向 |
| Momentum | 引入历史梯度趋势 | 惯性 |
| AdaGrad | 根据累计梯度平方调整步长 | 自适应 |
| RMSProp | 梯度平方移动平均 | 自适应 |
| Adam | 一阶矩与二阶矩估计 | 动量＋自适应 |
| AdamW | Adam 与解耦权重衰减 | 正则化 |

### 八、PyTorch 训练循环：最重要的五行代码

现在我们已经学会了训练所需的全部基本知识。

下面这五行代码是整个 PyTorch 训练过程的核心。

```python
optimizer.zero_grad()

pred = model(X)

loss = loss_fn(pred, y)

loss.backward()

optimizer.step()
```

我们逐行理解。

#### 8.1 `optimizer.zero_grad()`

清除上一次计算的梯度。

为什么需要清除？

因为 PyTorch 默认采用梯度累积机制。

```python
import torch

w = torch.tensor(2.0, requires_grad=True)

(w ** 2).backward()
print(w.grad)  # 4

(w ** 2).backward()
print(w.grad)  # 8
```

第二次反向传播计算出的梯度并没有覆盖第一次的梯度，而是进行了相加。



第一次反向传播：grad = 4

第二次反向传播：grad = 4 + 4 = 8

第三次反向传播：grad = 8 + 4 = 12



因此，普通训练在每次计算新的梯度之前，需要清除旧梯度。

#### 8.2 `pred = model(X)`

执行前向传播。

```text
输入数据 → 神经网络 → 预测结果
```

同时，PyTorch 记录与梯度计算有关的计算图。

#### 8.3 `loss = loss_fn(pred, y)`

将预测结果与真实标签比较，计算损失。

```text
预测结果 + 真实标签 → Loss
```

#### 8.4 `loss.backward()`

从损失函数开始，沿着计算图执行反向传播。



```mermaid
flowchart TD
    n1["Loss"]
    n2["输出层梯度"]
    n3["隐藏层梯度"]
    n4["所有可训练参数的梯度"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



梯度会保存在各个参数的 `.grad` 属性中。

#### 8.5 `optimizer.step()`

读取参数对应的梯度，根据优化算法更新参数。



```mermaid
flowchart TD
    n1["参数 θ + 梯度 grad + 优化策略"]
    n2["新参数 θ'"]
    n1 --> n2
```



##### 完整训练循环

```python
for epoch in range(100):

    for X_batch, y_batch in loader:

        optimizer.zero_grad()

        pred = model(X_batch)

        loss = loss_fn(pred, y_batch)

        loss.backward()

        optimizer.step()
```

两个循环的含义：



外层循环 Epoch 控制整个训练集学习多少遍

内层循环 Batch 控制每次使用多少样本进行参数更新



以后无论学习 CNN、RNN 还是 Transformer，基础训练循环都离不开这套机制。

### 九、训练模式与推理模式

在实际 PyTorch 代码中，经常看到：

```python
model.train()

model.eval()

with torch.no_grad():
    ...
```

它们分别有什么作用？

#### 9.1 `model.train()`：训练模式

将神经网络切换到训练模式。

某些网络层在训练时和推理时具有不同的行为，例如下一模块会学习的 Dropout 和 BatchNorm。

#### 9.2 `model.eval()`：评估模式

将神经网络切换到评估模式，使这些特殊网络层按照推理方式工作。



训练模式：

Dropout：随机关闭部分神经元 BatchNorm：使用当前Batch统计量

评估模式：

Dropout：停止随机丢弃 BatchNorm：通常使用训练阶段积累的统计量



#### 9.3 `torch.no_grad()`：关闭梯度记录

推理时，我们只需要得到模型预测结果，不需要进行反向传播。



```mermaid
flowchart TD
    n1["训练："]
    n2["前向传播"]
    n3["记录计算图"]
    n4["计算梯度"]
    n5["更新参数"]
    n6["推理："]
    n7["获得预测结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



代码：

```python
model.eval()

with torch.no_grad():
    pred = model(X_test)
```

关闭梯度记录可以减少内存和显存占用。

##### 三者的本质区别

| 方法 | 控制对象 | 主要作用 |
|--------|--------|--------|
| `model.train()` | 网络层行为 | 使用训练模式 |
| `model.eval()` | 网络层行为 | 使用评估模式 |
| `torch.no_grad()` | Autograd | 不记录普通梯度计算图 |
| `torch.inference_mode()` | Autograd 等机制 | 更彻底地优化纯推理过程 |

`model.eval()` 不会自动关闭梯度计算，`torch.no_grad()` 也不会自动切换 Dropout、BatchNorm 的行为。

因此实际推理通常同时使用：

```python
model.eval()

with torch.inference_mode():
    result = model(X)
```

### 十、完整实践：训练一个多分类神经网络

现在将整个模块的知识串联起来，使用 PyTorch 完成一个完整的机器学习任务。

我们使用 Iris 鸢尾花数据集。



样本数量：150 输入特征：4 类别数量：3

**输入特征**：花萼长度、花萼宽度 花瓣长度、花瓣宽度

**输出**：预测鸢尾花属于哪一个类别



模型结构：

```text
输入层        隐藏层1       隐藏层2       输出层

  ●             ●             ●
  ●   ───────→  ●  ────────→  ● ───────→ ●
  ●             ●             ●          ●
  ●             ⋮             ⋮          ●

4个特征       32个神经元    16个神经元    3个类别
```

#### 10.1 准备数据

```python
import torch
import torch.nn as nn

from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from torch.utils.data import TensorDataset, DataLoader

torch.manual_seed(42)

X, y = load_iris(return_X_y=True)

# 划分训练集、验证集、测试集
X_train, X_temp, y_train, y_temp = train_test_split(
    X, y, test_size=0.4,
    random_state=42, stratify=y
)

X_val, X_test, y_val, y_test = train_test_split(
    X_temp, y_temp, test_size=0.5,
    random_state=42, stratify=y_temp
)

# 特征标准化
scaler = StandardScaler()

X_train = scaler.fit_transform(X_train)
X_val = scaler.transform(X_val)
X_test = scaler.transform(X_test)

# 转换为Tensor
def to_tensor(X, y):
    return (
        torch.tensor(X, dtype=torch.float32),
        torch.tensor(y, dtype=torch.long)
    )

X_train, y_train = to_tensor(X_train, y_train)
X_val, y_val = to_tensor(X_val, y_val)
X_test, y_test = to_tensor(X_test, y_test)

# 创建DataLoader
loader = DataLoader(
    TensorDataset(X_train, y_train),
    batch_size=16,
    shuffle=True
)
```

数据维度：



训练集：

X_train：(90, 4) y_train：(90,)

验证集：

X_val：(30, 4) y_val：(30,)

测试集：

X_test：(30, 4) y_test：(30,)



#### 10.2 定义模型、损失函数和优化器

```python
model = nn.Sequential(
    nn.Linear(4, 32),
    nn.ReLU(),

    nn.Linear(32, 16),
    nn.ReLU(),

    nn.Linear(16, 3)
)

loss_fn = nn.CrossEntropyLoss()

optimizer = torch.optim.Adam(
    model.parameters(),
    lr=0.01
)
```

网络参数量：

| 网络层 | 参数数量 |
|--------|--------|
| Linear(4,32) | 4×32＋32＝160 |
| Linear(32,16) | 32×16＋16＝528 |
| Linear(16,3) | 16×3＋3＝51 |
| 合计 | 739 |

也就是说，接下来的训练就是不断调整这 739 个参数。

#### 10.3 正式开始训练

```python
for epoch in range(100):

    model.train()

    total_loss = 0

    for X_batch, y_batch in loader:

        optimizer.zero_grad()

        logits = model(X_batch)

        loss = loss_fn(logits, y_batch)

        loss.backward()

        optimizer.step()

        total_loss += loss.item() * len(y_batch)

    train_loss = total_loss / len(X_train)

    # 验证集评估
    model.eval()

    with torch.no_grad():

        val_logits = model(X_val)

        val_loss = loss_fn(val_logits, y_val)

        val_pred = val_logits.argmax(dim=1)

        val_acc = (val_pred == y_val).float().mean()

    if (epoch + 1) % 20 == 0:

        print(
            f"Epoch: {epoch + 1}",
            f"Loss: {train_loss:.4f}",
            f"Val Loss: {val_loss.item():.4f}",
            f"Val Acc: {val_acc.item():.4f}"
        )
```

这段代码包含了完整的训练与验证过程。

##### 为什么使用 `argmax(dim=1)`？

假设模型输出：

```python
logits = torch.tensor([
    [2.1, 0.3, -1.2],
    [0.1, 3.2, 0.5],
    [0.2, 0.3, 4.1]
])
```

每一行代表一个样本，每一列代表一个类别分数。



```mermaid
flowchart TD
    n1["类别0 类别1 类别2"]
    n2["样本1 2.1 0.3 -1.2 类别0"]
    n3["样本2 0.1 3.2 0.5 类别1"]
    n4["样本3 0.2 0.3 4.1 类别2"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



执行：

```python
pred = logits.argmax(dim=1)

print(pred)
# tensor([0, 1, 2])
```

由于 Softmax 不会改变分数的大小排序，所以只想获得预测类别时，可以直接对 Logits 取最大值的位置。

#### 10.4 测试模型

训练结束之后，使用独立测试集进行最终评估。

```python
model.eval()

with torch.inference_mode():

    logits = model(X_test)

    pred = logits.argmax(dim=1)

    accuracy = (pred == y_test).float().mean()

    print("Test Accuracy:", accuracy.item())
```

如果希望查看预测概率：

```python
probs = torch.softmax(logits, dim=1)

print(probs[0])
```

可能得到类似这样的概率：



类别0：0.02 类别1：0.95 类别2：0.03

最终预测：类别1



这里的概率是示意值，实际训练结果由模型运行产生。

### 十一、如何判断神经网络是否学会了？

训练神经网络时，需要同时观察训练集和验证集上的表现。

#### 11.1 正常学习

<figure class="book-figure"><img src="/assets/charts/dl-10-loss-normal.svg?v=20261213c" alt="11.1 正常学习" loading="lazy"><figcaption>11.1 正常学习</figcaption></figure>


训练损失与验证损失都在下降，说明模型正在学习能够泛化的规律。

#### 11.2 欠拟合

<figure class="book-figure"><img src="/assets/charts/dl-11-loss-underfit.svg?v=20261213c" alt="11.2 欠拟合" loading="lazy"><figcaption>11.2 欠拟合</figcaption></figure>


训练损失和验证损失都比较高。

可能原因是模型表达能力不足、训练时间不够、输入特征质量较差或者优化配置不合适。

#### 11.3 过拟合

<figure class="book-figure"><img src="/assets/charts/dl-12-loss-overfit.svg?v=20261213c" alt="11.3 过拟合" loading="lazy"><figcaption>11.3 过拟合</figcaption></figure>


训练损失继续下降，但是验证损失开始上升。

说明模型开始过度拟合训练数据中的特殊规律和噪声。

这也是为什么训练过程中需要验证集，而不是只观察训练集 Loss。

#### 11.4 Loss 不断震荡

<figure class="book-figure"><img src="/assets/charts/dl-13-loss-oscillate.svg?v=20261213c" alt="11.4 Loss 不断震荡" loading="lazy"><figcaption>11.4 Loss 不断震荡</figcaption></figure>


常见原因包括学习率过大、Batch Size 较小、梯度不稳定或者数据尺度差异过大。

| 训练现象 | 优先排查 |
|--------|--------|
| Loss 几乎不下降 | 学习率、模型结构、梯度、数据质量 |
| Loss 剧烈震荡 | 学习率过大、梯度波动 |
| Loss 出现 NaN | 数值溢出、梯度爆炸、非法输入 |
| 训练 Loss 低，验证 Loss 高 | 过拟合、数据分布差异 |
| 训练与验证 Loss 都很高 | 欠拟合、训练不足 |

下一模块将专门学习如何解决这些训练问题。

### 十二、模型保存与加载

神经网络训练结束之后，真正学习到的知识主要存储在模型的参数以及部分网络状态中。

PyTorch 通常使用 `state_dict()` 保存这些内容。

```python
torch.save(
    model.state_dict(),
    "model.pth"
)
```

加载模型时，首先重新构建相同的网络结构，然后加载参数。

```python
model = nn.Sequential(
    nn.Linear(4, 32),
    nn.ReLU(),
    nn.Linear(32, 16),
    nn.ReLU(),
    nn.Linear(16, 3)
)

model.load_state_dict(
    torch.load(
        "model.pth",
        map_location="cpu",
        weights_only=True
    )
)

model.eval()
```



```mermaid
flowchart TD
    n1["模型结构"]
    n2["定义计算方式"]
    n3["├ ┐"]
    n4["加载训练好的参数"]
    n5["└ model.pth"]
    n6["可执行推理的模型"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



前面使用的 `StandardScaler` 也需要一起保存，以保证新数据采用相同的预处理规则。

#### 12.1 Checkpoint 是什么？

如果模型需要训练很长时间，中途停止之后还希望继续训练，就不仅需要保存模型参数，还需要保存优化器状态等信息。

```python
torch.save({
    "epoch": epoch,
    "model": model.state_dict(),
    "optimizer": optimizer.state_dict()
}, "checkpoint.pth")
```

| 保存内容 | 用途 |
|--------|--------|
| 模型参数与状态 | 恢复模型预测能力 |
| 优化器状态 | 恢复 Momentum、Adam 等内部状态 |
| Epoch | 记录当前训练进度 |
| Scheduler 状态 | 恢复学习率调度进度 |

这种训练过程中的状态快照称为 Checkpoint（检查点）。



```mermaid
flowchart TD
    n1["Epoch 1 Epoch 2 ... Epoch 50"]
    n2["保存Checkpoint"]
    n3["训练中断"]
    n4["加载Checkpoint"]
    n5["Epoch 51"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



实际精确恢复训练时，还会记录随机数状态、数据采样进度等信息。

### 十三、重要面试知识点

| 面试问题 | 核心答案 |
|--------|--------|
| 什么是前向传播？ | 输入数据逐层计算，获得模型预测结果 |
| 什么是反向传播？ | 根据链式法则，沿计算图反向计算各参数梯度 |
| 反向传播与梯度下降有什么区别？ | 计算梯度与使用梯度更新参数 |
| 为什么沿负梯度方向更新参数？ | 负梯度是损失函数局部最速下降方向 |
| 什么是计算图？ | 描述运算之间依赖关系的数据结构 |
| Autograd 是什么？ | 根据计算图自动计算梯度的机制 |
| Batch、Epoch、Step 的区别？ | 数据批次、完整遍历次数、参数更新次数 |
| 为什么使用 Mini-batch？ | 平衡梯度稳定性、计算效率与显存占用 |
| Momentum 解决什么问题？ | 利用历史梯度趋势，改善更新方向与震荡问题 |
| Adam 的核心思想是什么？ | 利用梯度一阶矩与二阶矩自适应更新参数 |
| Adam 和 AdamW 的区别？ | AdamW 将权重衰减与自适应梯度更新解耦 |
| 为什么需要 `zero_grad()`？ | PyTorch 默认累积梯度 |
| `backward()` 和 `step()` 的区别？ | 计算参数梯度与实际更新参数 |
| `eval()` 和 `no_grad()` 的区别？ | 切换网络层行为与关闭梯度记录 |
| 为什么训练需要验证集？ | 观察泛化能力，辅助选型和识别过拟合 |
| Checkpoint 是什么？ | 用于恢复模型或继续训练的状态快照 |

### 十四、本模块知识体系总结

```mermaid
flowchart TD
    n1["神经网络训练原理"]
    n2["数据组织"]
    n1 --> n2
    n3["Dataset"]
    n2 --> n3
    n4["DataLoader"]
    n2 --> n4
    n5["Batch Size"]
    n2 --> n5
    n6["Epoch"]
    n2 --> n6
    n7["Step"]
    n2 --> n7
    n8["前向传播"]
    n1 --> n8
    n9["全连接计算"]
    n8 --> n9
    n10["激活函数"]
    n8 --> n10
    n11["模型预测"]
    n8 --> n11
    n12["损失函数"]
    n1 --> n12
    n13["MSE"]
    n12 --> n13
    n14["BCE"]
    n12 --> n14
    n15["Cross Entropy"]
    n12 --> n15
    n16["反向传播"]
    n1 --> n16
    n17["导数与梯度"]
    n16 --> n17
    n18["链式法则"]
    n16 --> n18
    n19["计算图"]
    n16 --> n19
    n20["Autograd"]
    n16 --> n20
    n21["参数优化"]
    n1 --> n21
    n22["学习率"]
    n21 --> n22
    n23["SGD"]
    n21 --> n23
    n24["Momentum"]
    n21 --> n24
    n25["Adam"]
    n21 --> n25
    n26["AdamW"]
    n21 --> n26
    n27["训练工程"]
    n1 --> n27
    n28["train / eval"]
    n27 --> n28
    n29["no_grad / inference_mode"]
    n27 --> n29
    n30["验证与测试"]
    n27 --> n30
    n31["state_dict"]
    n27 --> n31
    n32["Checkpoint"]
    n27 --> n32
```

如果整个模块只记住一个流程，那就是：



```mermaid
flowchart TD
    n1["神经网络训练"]
    n2["输入 X 真实标签 y"]
    n3["model(X)"]
    n4["预测值 loss_fn ┘"]
    n5["Loss"]
    n6["loss.backward()"]
    n7["各参数梯度"]
    n8["optimizer.step()"]
    n9["新模型参数"]
    n10["└ 下一轮训练"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```



#### 当前学习进度：2 / 7

| 模块 | 内容 | 状态 |
|--------|--------|--------|
| 第一模块 | 神经元、感知机、MLP、激活函数 | 已完成 |
| 第二模块 | 前向传播、反向传播、优化器 | 已完成 |
| 第三模块 | 深层网络训练技术 | 下一模块 |
| 第四模块 | CNN 卷积神经网络 | 待学习 |
| 第五模块 | RNN、LSTM、GRU | 待学习 |
| 第六模块 | Attention、Transformer | 待学习 |
| 第七模块 | 预训练、迁移学习与微调 | 待学习 |

**下一模块：深层神经网络为什么难以训练，以及如何解决。**

| 技术 | 解决的问题 |
|--------|--------|
| Xavier、Kaiming 初始化 | 参数初始值如何设置 |
| 梯度消失与梯度爆炸 | 为什么网络加深后难以学习 |
| BatchNorm | 如何稳定中间层的数值尺度 |
| LayerNorm | 如何对单个样本的特征进行归一化 |
| Dropout | 如何缓解过拟合 |
| Residual Connection | 为什么残差连接能够帮助深层网络训练 |
| Gradient Clipping | 如何控制过大的梯度 |
| Warmup、Scheduler | 如何动态调整学习率 |

前两个模块解决了神经网络**如何表达复杂函数、如何学习函数**的问题。

第三模块则解决如何让网络变得更深、更复杂，同时仍然能够稳定有效地完成训练。这些知识也是后面理解 ResNet 和 Transformer 网络设计的直接基础。

2026/12/13 22:20:54 · gpt-6-2-thinking

## 3. 深层神经网络的训练技术

前两个模块，我们已经解决了两个问题：

- 第一模块：神经网络如何通过多层结构表达复杂函数？
- 第二模块：神经网络如何通过反向传播和梯度下降学习参数？

现在进入第三个问题：**为什么神经网络不是简单地堆叠更多层就可以变得更强？深层网络为什么难以训练，又是如何解决的？**

很多现代神经网络的核心设计，包括 ResNet、Transformer，都与这个问题直接相关。

本模块的学习主线：

```mermaid
flowchart TD
    n1["神经网络不断加深"]
    n2["初始参数设置不合理"]
    n1 --> n2
    n3["Xavier / Kaiming 初始化"]
    n2 --> n3
    n4["中间层数值尺度不稳定"]
    n1 --> n4
    n5["BatchNorm / LayerNorm"]
    n4 --> n5
    n6["梯度消失、梯度爆炸"]
    n1 --> n6
    n7["残差连接"]
    n6 --> n7
    n8["梯度裁剪"]
    n6 --> n8
    n9["参数过多，容易过拟合"]
    n1 --> n9
    n10["Dropout"]
    n9 --> n10
    n11["Weight Decay"]
    n9 --> n11
    n12["Early Stopping"]
    n9 --> n12
    n13["参数更新过程不稳定"]
    n1 --> n13
    n14["Warmup"]
    n13 --> n14
    n15["学习率调度"]
    n13 --> n15
```

这些技术不是孤立的知识点，而是围绕**信号传播、梯度传播、泛化能力和优化稳定性**设计出来的。

### 一、为什么深层神经网络难以训练？

#### 1.1 网络加深之后发生了什么？

假设我们有三个不同深度的网络。



```mermaid
flowchart TD
    n1["浅层网络："]
    n2["输入 [L1] [L2] 输出"]
    n3["较深网络："]
    n4["输入 [L1] [L2] [L3] [L4] 输出"]
    n5["深层网络："]
    n6["输入 [L1] [L2] ... [L99] [L100] 输出"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



随着网络层数增加，模型能够进行更多次特征变换，表达能力也随之增强。

但是前向传播和反向传播的路径都变长了。

前向传播时，每一层的输出都会成为下一层的输入。

反向传播时，每一层的梯度都会受到后面网络层的影响。



```mermaid
flowchart TD
    n1["前向传播：传递特征"]
    n2["输入 L1 L2 L3 L4 Loss"]
    n3["反向传播：传递梯度"]
    n4["输入 L1 ◀ L2 ◀ L3 ◀ L4 ◀ Loss"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



这就带来了两个经典问题：梯度消失和梯度爆炸。

#### 1.2 梯度消失（Vanishing Gradient）

根据上一模块学习的链式法则，前面网络层的梯度需要经过多次乘法。

假设每一层传递梯度时，都将梯度缩小为原来的 0.5 倍。

```text
Loss
  │
  ↓ 梯度 = 1
第10层
  │
  ↓ 梯度 = 0.5
第9层
  │
  ↓ 梯度 = 0.25
第8层
  │
  ↓ 梯度 = 0.125
第7层
  │
  ⋮
  ↓ 梯度 ≈ 0.00195
第1层
```

如果经过更多层：

| 连续相乘次数 | 梯度大小 |
|--------|--------|
| 1 | 0.5 |
| 5 | 0.03125 |
| 10 | 0.000977 |
| 20 | 0.000000954 |
| 100 | 约 7.89×10⁻³¹ |

用点图表示：

```text
梯度大小
 ↑
1.0│●
   │ ╲
0.5│  ●
   │    ╲
   │      ●
   │        ●
0.0│──────────●─●─●─●─●─●─●─────
   └───────────────────────────→ 反向传播距离
      输出层                  输入层附近
```

根据梯度下降公式：

$$
w_{\text{new}}=w-\eta g
$$

如果梯度接近 0，那么参数几乎不会发生变化。

最终结果就是：

```text
靠近输入的层       中间层        靠近输出的层

    学不动          学得慢           正常学习

      ● ─────────── ● ─────────────── ●
```

网络虽然有很多层，但前面的层没有得到有效训练。

这就是梯度消失。

#### 1.3 梯度爆炸（Exploding Gradient）

如果每层传递梯度时，都将梯度放大为原来的 2 倍，那么情况就完全相反。

$$
2^{20}=1048576
$$

```text
梯度大小
 ↑
 │                           ●
 │                          ╱
 │                         ╱
 │                       ●
 │                     ╱
 │                  ●
 │            ●──●
 │●──●──●──●
 └───────────────────────────→ 反向传播距离
    输出层                  输入层附近
```

梯度过大意味着参数更新幅度过大，模型可能不断跨过合适的参数区域，导致 Loss 剧烈震荡，甚至出现 `NaN`。

| 对比 | 梯度消失 | 梯度爆炸 |
|--------|--------|--------|
| 梯度大小 | 趋近于0 | 急剧增大 |
| 参数更新 | 非常缓慢 | 过于剧烈 |
| 训练现象 | 前面的层难以学习 | Loss 震荡甚至发散 |
| 共同原因 | 多层梯度连续相乘 | 多层梯度连续相乘 |

接下来学习的参数初始化、归一化、残差连接等技术，都与改善深层网络的信号或梯度传播有关。

### 二、参数初始化（Weight Initialization）

#### 2.1 为什么不能将所有权重初始化为 0？

假设隐藏层有三个完全相同的神经元，所有权重都初始化为 0。

```text
                 ┌── 神经元1：w = [0, 0]
输入 [x1, x2] ───┼── 神经元2：w = [0, 0]
                 └── 神经元3：w = [0, 0]
```

由于初始参数完全相同，它们具有相同的输出。在对称的网络连接与训练条件下，它们还会得到相同的梯度，并保持相同的参数。



**初始化**：神经元1 = 神经元2 = 神经元3

**第一次更新**：神经元1 = 神经元2 = 神经元3

**第二次更新**：神经元1 = 神经元2 = 神经元3



虽然有三个神经元，但它们无法有效学习不同的特征。

这种现象称为对称性问题。

因此，权重通常使用随机初始化，让不同神经元从不同的位置开始学习。

偏置通常可以初始化为 0，因为随机权重已经打破了对称性。

#### 2.2 随机初始化为什么还不够？

假设一个神经元有 100 个输入：

$$
z=w_1x_1+w_2x_2+\cdots+w_{100}x_{100}
$$

如果初始化权重整体过大，经过多层加权求和之后，输出可能越来越大。

如果初始化权重整体过小，输出又可能越来越接近 0。



```mermaid
flowchart TD
    n1["权重尺度太小："]
    n2["输入 [0.5] [0.1] [0.01] [0.001]"]
    n3["权重尺度太大："]
    n4["输入 [2] [10] [100] [10000]"]
    n5["合理的权重尺度："]
    n6["输入 [1.1] [0.9] [1.2] [1.0]"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



因此，初始化不仅要随机，还需要控制随机数的分布和方差。

#### 2.3 Xavier 初始化

Xavier 初始化，也称 Glorot 初始化，主要思想是根据网络层的输入维度和输出维度确定权重的初始尺度。

对于正态分布版本：

$$
Var(W)=\frac{2}{n_{in}+n_{out}}
$$

其中：

- $n_{in}$：输入神经元数量（fan_in）。
- $n_{out}$：输出神经元数量（fan_out）。

例如：



Linear(100, 200)

输入维度：100 输出维度：200

权重方差 = 2 / (100 + 200)



网络连接越多，单个权重的初始尺度通常就应该越小，以避免加权求和之后数值过大。

Xavier 初始化常用于 Tanh 等激活函数，其设计目标是在前向传播和反向传播中维持相对稳定的信号尺度。

```python
import torch.nn as nn

layer = nn.Linear(100, 200)

nn.init.xavier_normal_(layer.weight)
nn.init.zeros_(layer.bias)
```

#### 2.4 Kaiming 初始化（He 初始化）

后来 ReLU 被广泛使用，但 ReLU 有一个特点：



```mermaid
flowchart TD
    n1["输入："]
    n2["[-2, -1, 0, 1, 2]"]
    n3["ReLU"]
    n4["[ 0, 0, 0, 1, 2]"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



负数部分被直接截断为 0。

在输入近似对称的条件下，这会使激活值的二阶矩减小。如果继续使用不合适的初始化尺度，信号可能随着网络加深而不断减弱。

因此，Kaiming 初始化专门针对 ReLU 类激活函数进行了设计。

常用的 fan_in 正态分布版本：

$$
Var(W)=\frac{2}{n_{in}}
$$

```python
layer = nn.Linear(100, 200)

nn.init.kaiming_normal_(
    layer.weight,
    mode="fan_in",
    nonlinearity="relu"
)

nn.init.zeros_(layer.bias)
```

##### 两种初始化的区别

| 对比 | Xavier | Kaiming |
|--------|--------|--------|
| 设计思想 | 平衡输入与输出信号尺度 | 补偿 ReLU 对信号的截断 |
| 常见权重方差 | 2/(fan_in+fan_out) | 2/fan_in |
| 典型激活函数 | Tanh | ReLU、Leaky ReLU |
| 主要作用 | 稳定信号与梯度传播 | 稳定 ReLU 网络的信号传播 |

**参数初始化的本质，是为神经网络选择一个适合开始学习的位置，同时保证信号在网络中能够有效传递。**

### 三、归一化技术（Normalization）

合理的参数初始化解决了训练开始时的问题。

但是随着训练不断进行，参数持续变化，中间层的输出尺度也会发生变化。

这就需要归一化技术。

#### 3.1 为什么中间层需要归一化？

假设神经网络某一层的输出是：



第一次训练：

[0.1, 0.5, -0.3, 0.8]

训练一段时间后：

[100, 500, -300, 800]



后面的网络层需要不断适应前面网络层输出的变化。

如果数值尺度差异过大，可能导致：

- 激活函数进入饱和区。
- 不同参数方向上的梯度尺度差异过大。
- 优化过程变得不稳定。

归一化的基本思想，是将数据调整到相对稳定的数值范围。

$$
\hat x=\frac{x-\mu}{\sqrt{\sigma^2+\epsilon}}
$$

<figure class="book-figure"><img src="/assets/charts/dl-14-vector-other.svg?v=20261213c" alt="3.1 为什么中间层需要归一化？" loading="lazy"><figcaption>3.1 为什么中间层需要归一化？</figcaption></figure>


这与传统机器学习中的标准化非常相似。

区别在于，传统标准化通常处理模型的原始输入，而神经网络中的 Normalization 还可以处理网络内部不断变化的特征。

#### 3.2 BatchNorm（批归一化）

Batch Normalization，简称 BN。

假设一批数据有四个样本，每个样本包含三个特征。



```mermaid
flowchart TD
    n1["特征1 特征2 特征3"]
    n2["样本1 1 10 100"]
    n3["样本2 2 20 200"]
    n4["样本3 3 30 300"]
    n5["样本4 4 40 400"]
    n6["分别计算每列均值和方差"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



BatchNorm 是沿着 Batch 方向进行归一化，即对不同样本的同一个特征进行处理。

<figure class="book-figure"><img src="/assets/charts/dl-15-vector-other.svg?v=20261213c" alt="3.2 BatchNorm（批归一化）" loading="lazy"><figcaption>3.2 BatchNorm（批归一化）</figcaption></figure>


以第一个特征为例：



原始数据：[1, 2, 3, 4]

均值：2.5 标准差：约1.118

归一化后：

[-1.342, -0.447, 0.447, 1.342]



##### 为什么 BatchNorm 还有可训练参数？

如果每一层都被强制限制为均值 0、方差 1，可能会限制模型需要的特征分布。

因此 BatchNorm 在归一化之后，还允许模型学习新的缩放和偏移：

$$
y=\gamma\hat x+\beta
$$

其中：

| 参数 | 作用 |
|--------|--------|
| $\gamma$ | 重新调整特征尺度 |
| $\beta$ | 重新调整特征中心 |



```mermaid
flowchart TD
    n1["原始特征 x"]
    n2["计算均值与方差"]
    n3["归一化 x̂"]
    n4["乘以 γ，再加 β"]
    n5["输出 y"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这样既能够稳定中间层数值，又保留了模型调整特征分布的能力。

##### PyTorch 使用方式

```python
import torch.nn as nn

model = nn.Sequential(
    nn.Linear(10, 64),
    nn.BatchNorm1d(64),
    nn.ReLU(),

    nn.Linear(64, 3)
)
```

经典组合：

```text
Linear → BatchNorm → ReLU
```

在 CNN 中经常使用：

```text
Conv → BatchNorm → ReLU
```

##### 训练和推理时有什么区别？

训练时 BatchNorm 使用当前批次的均值和方差，同时维护运行统计量。

推理时则通常使用训练过程中积累的运行均值和方差。



```mermaid
flowchart TD
    n1["训练模式 model.train()"]
    n2["当前 Batch"]
    n3["计算当前均值、方差"]
    n4["执行归一化"]
    n5["更新运行统计量"]
    n6["推理模式 model.eval()"]
    n7["新样本"]
    n8["读取训练阶段保存的运行统计量"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



这也是上一模块为什么强调推理时需要执行 `model.eval()` 的原因之一。

#### 3.3 LayerNorm（层归一化）

Layer Normalization，简称 LN。

它使用与 BatchNorm 相似的数学公式，但选择了完全不同的归一化方向。

BatchNorm 是对不同样本的同一个特征进行归一化。

LayerNorm 则是在单个样本内部，对指定的特征维度进行归一化。

<figure class="book-figure"><img src="/assets/charts/dl-16-vector-other.svg?v=20261213c" alt="3.3 LayerNorm（层归一化）" loading="lazy"><figcaption>3.3 LayerNorm（层归一化）</figcaption></figure>


假设一个样本的特征为：

```python
x = [1, 2, 3]
```

LayerNorm 就根据这三个数计算均值和方差。

如果有另一个样本：

```python
x = [10, 20, 30]
```

它使用自己的均值和方差进行归一化，与前一个样本没有关系。

##### 为什么 Transformer 使用 LayerNorm？

假设 Transformer 中的输入形状为：



(Batch Size, Sequence Length, Hidden Size)

例如：(32, 128, 768)



代表：



32个文本样本 每个样本128个Token 每个Token具有768维特征



LayerNorm 通常针对每个 Token 的 768 维隐藏特征进行归一化。



```mermaid
flowchart TD
    n1["Token 1：[x1, x2, x3, ... , x768] 独立归一化"]
    n2["Token 2：[x1, x2, x3, ... , x768] 独立归一化"]
    n3["Token 3：[x1, x2, x3, ... , x768] 独立归一化"]
    n1 --> n2
    n2 --> n3
```



它不依赖其他样本的统计信息，也不依赖 Batch Size 的大小。

这非常适合序列模型的训练与逐 Token 推理。

```python
import torch
import torch.nn as nn

X = torch.randn(32, 128, 768)

norm = nn.LayerNorm(768)

Y = norm(X)

print(Y.shape)
# torch.Size([32, 128, 768])
```

#### 3.4 BatchNorm 与 LayerNorm 的本质区别

| 对比 | BatchNorm | LayerNorm |
|--------|--------|--------|
| 归一化方向 | 跨样本的同一特征 | 单个样本内部的特征 |
| 是否依赖 Batch | 训练时依赖 | 不依赖 |
| 是否维护运行统计量 | 通常需要 | 不需要 |
| 训练与推理行为 | 通常不同 | 相同 |
| 典型应用 | CNN | Transformer、序列模型 |

如果是 CNN 中的二维 BatchNorm，通常会对每个通道跨样本及空间位置计算统计量。

#### 3.5 RMSNorm

RMSNorm 是许多大语言模型中常见的归一化方法。

与 LayerNorm 相比，它不执行减均值操作，而是直接根据特征的均方根调整尺度。

$$
RMSNorm(x)=
\gamma\frac{x}
{\sqrt{\frac1d\sum_{i=1}^{d}x_i^2+\epsilon}}
$$



```mermaid
flowchart TD
    n1["LayerNorm："]
    n2["减去均值 除以标准差 缩放与偏移"]
    n3["RMSNorm："]
    n4["除以均方根 缩放"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



现阶段只需要知道它是另一种稳定隐藏特征尺度的归一化设计，后面学习 Transformer 时会再次遇到。

### 四、残差连接（Residual Connection）

这是本模块最重要的网络结构设计，也是理解后续 ResNet 和 Transformer 的直接基础。

#### 4.1 为什么网络越深，训练反而可能越差？

从理论上看，增加网络层数应该可以提高模型的表达能力。

例如，一个 50 层网络完全可以让新增的 30 层只负责原样传递数据，从而达到原来 20 层网络的效果。

但是实际训练中，普通深层网络可能出现以下现象：

```text
训练误差
 ↑
 │ ●
 │  ╲
 │   ●──●──●──●──●   56层普通网络
 │
 │    ○
 │     ╲
 │      ○──○──○──○   20层普通网络
 └────────────────────────→ Epoch
```

更深的网络不仅验证误差更高，甚至训练误差也更高。

这称为网络退化问题（Degradation Problem）。

它说明更深的网络虽然具有更强的表达能力，但优化起来更加困难。

于是 ResNet 提出了一个非常巧妙的设计：残差连接。

#### 4.2 什么是残差连接？

普通网络：

|  |
|---|
| 神经网络 F |


残差网络：

|  |  |
|---|---|
| 神经网络 F |  |
|  |  |
|  |  |


在原有网络的基础上，增加一条绕过中间计算的连接，将输入直接加到输出上。

这个连接称为 Skip Connection（跳跃连接）。

核心公式：

$$
\boxed{y=x+F(x)}
$$

结构虽然非常简单，但影响极大。

#### 4.3 为什么叫残差？

假设我们希望神经网络学习一个目标函数：

$$
H(x)
$$

普通网络需要直接学习：

$$
F(x)=H(x)
$$

残差网络则只需要学习：

$$
F(x)=H(x)-x
$$

即目标输出与原始输入之间的差值。

最终通过相加得到目标结果：

$$
H(x)=x+F(x)
$$

例如，希望将输入 100 转换成输出 103。



```mermaid
flowchart TD
    n1["普通网络："]
    n2["输入100"]
    n3["学习如何输出103"]
    n4["输出103"]
    n5["残差网络："]
    n6["输入100 ┐"]
    n7["只需要学习变化量3"]
    n8["3 (+) ┘"]
    n9["103"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



如果某一层不需要改变输入，它只需要学习：

$$
F(x)=0
$$

就能够实现：

$$
y=x
$$

让网络学习对输入的增量修改，往往比要求每一层重新构造完整的输出更加容易。

#### 4.4 残差连接为什么能够缓解梯度消失？

这是残差连接最核心的优势之一。

普通网络：

$$
y=F(x)
$$

反向传播时：

$$
\frac{\partial y}{\partial x}=F'(x)
$$

如果 $F'(x)$ 很小，梯度就会被严重缩小。

而残差网络：

$$
y=x+F(x)
$$

求导得到：

$$
\boxed{\frac{\partial y}{\partial x}=1+F'(x)}
$$

这里使用标量形式说明原理，多维情况下对应单位矩阵加上残差分支的雅可比矩阵。

关键在于多出了一个 1。



```mermaid
flowchart TD
    n1["普通网络的梯度传播："]
    n2["Loss [×0.1] [×0.1] [×0.1]"]
    n3["梯度：1 0.1 0.01 0.001"]
    n4["残差网络的梯度传播："]
    n5["┌ ┐"]
    n6["直接传播梯度"]
    n7["输入 x ◀─(+) ◀─ F'(x) ◀─ 输出 y"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



当残差分支的导数接近 0 时，恒等分支仍然能够传递梯度。

因此，深层网络不再只能依靠所有复杂网络层的连续乘法来传递梯度。

**残差连接同时改善了前向的信息传递和反向的梯度传播。**

#### 4.5 多个残差模块组合起来



```mermaid
flowchart TD
    n1["x"]
    n2["├ ┐"]
    n3["[F1]"]
    n4["(+) ◀ ┘"]
    n5["[F2]"]
    n6["[F3]"]
    n7["输出"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



网络中的每个模块都可以在原始特征基础上进行增量修改。

这就是残差网络（Residual Network）的基本结构。

#### 4.6 PyTorch 实现残差模块

```python
import torch
import torch.nn as nn

class ResidualBlock(nn.Module):

    def __init__(self, dim):
        super().__init__()

        self.net = nn.Sequential(
            nn.Linear(dim, dim),
            nn.ReLU(),
            nn.Linear(dim, dim)
        )

    def forward(self, x):
        return x + self.net(x)
```

使用：

```python
block = ResidualBlock(128)

X = torch.randn(32, 128)
Y = block(X)

print(Y.shape)
# torch.Size([32, 128])
```

整个残差连接的核心就是：

```python
return x + self.net(x)
```

如果输入和输出维度不同，可以使用 Linear 或 1×1 卷积对跳跃分支进行维度转换，使两个分支能够相加。

#### 4.7 残差连接与普通网络的区别

| 对比 | 普通网络 | 残差网络 |
|--------|--------|--------|
| 学习目标 | 完整的目标变换 | 在输入基础上学习修改量 |
| 输出 | F(x) | x + F(x) |
| 信息传播 | 经过全部中间计算 | 存在直接传递路径 |
| 梯度传播 | 依赖连续链式求导 | 具有额外的恒等梯度路径 |
| 深层训练 | 相对困难 | 更容易优化 |

后面学习 Transformer 时，你会看到这样的代码：

```python
x = x + attention(x)

x = x + ffn(x)
```

它们使用的正是残差连接思想。

### 五、Dropout：让神经网络不要过度依赖某些神经元

前面学习的初始化、归一化和残差连接，主要解决网络难以训练的问题。

但是网络成功训练之后，还可能出现过拟合。

Dropout 就是一种经典的神经网络正则化技术。

#### 5.1 为什么需要 Dropout？

假设神经网络有多个隐藏层神经元。

```text
输入层          隐藏层          输出层

  ●              ●
   ╲            ╱ ╲
  ● ─────────── ● ────────→ ●
   ╱            ╲ ╱
  ●              ●
                 ●
```

训练过程中，网络可能逐渐形成对某些神经元的过度依赖。

例如：



神经元1：负责判断某种特征

神经元2：高度依赖神经元1

神经元3：同样依赖神经元1



如果这些特征只是训练集中的特殊规律，那么模型在新数据上就可能表现不好。

Dropout 的思想是：训练过程中，随机将部分神经元的输出置为 0，让其他神经元也能够承担学习任务。

#### 5.2 Dropout 如何工作？

原始网络：

```text
输入层          隐藏层1         隐藏层2

  ●               ●               ●
  ●               ●               ●
  ●               ●               ●
                  ●               ●
```

第一次训练：

```text
输入层          隐藏层1         隐藏层2

  ●               ●               ×
  ●               ×               ●
  ●               ●               ●
                  ●               ×
```

第二次训练：

```text
输入层          隐藏层1         隐藏层2

  ●               ×               ●
  ●               ●               ●
  ●               ●               ×
                  ×               ●
```

其中 × 表示本次前向传播中被随机关闭的神经元输出。

每次训练使用的网络子结构都可能不同，从而降低神经元之间的过度依赖。

#### 5.3 Dropout 为什么需要缩放？

假设某一层输出为：

```python
x = [2, 4, 6, 8]
```

设置 Dropout 概率为 0.5。

某一次随机丢弃的结果：



原始输出：[2, 4, 6, 8]

随机掩码：[1, 0, 1, 0]

保留结果：[2, 0, 6, 0]



因为一半的输出被置零，所以总体输出的期望尺度会减小。

现代深度学习框架通常使用 Inverted Dropout，在训练阶段对保留下来的数值进行缩放。

$$
y=\frac{x\cdot mask}{1-p}
$$

这里 $p=0.5$。



保留结果：[2, 0, 6, 0]

除以保留概率0.5：

最终输出：[4, 0, 12, 0]



这样可以保持输出期望与原始输出一致。

#### 5.4 训练与推理的区别



```mermaid
flowchart TD
    n1["训练阶段："]
    n2["[x1, x2, x3, x4]"]
    n3["Dropout"]
    n4["[x1', 0, x3', 0]"]
    n5["推理阶段："]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



训练时随机丢弃并缩放，推理时直接使用全部神经元。

代码：

```python
model = nn.Sequential(
    nn.Linear(100, 128),
    nn.ReLU(),
    nn.Dropout(p=0.3),

    nn.Linear(128, 10)
)
```

`p=0.3` 表示每个输出元素有 30% 的概率被置为 0。

#### 5.5 Dropout、L2 正则化与 Early Stopping

这三种技术都可以缓解过拟合，但作用机制不同。

| 方法 | 核心思想 |
|--------|--------|
| Dropout | 随机屏蔽部分神经元输出 |
| L2 正则化 / Weight Decay | 约束模型权重 |
| Early Stopping | 在验证性能开始恶化时停止训练 |

Early Stopping 的思想尤其简单。

<figure class="book-figure"><img src="/assets/charts/dl-17-loss-earlystop.svg?v=20261213c" alt="5.5 Dropout、L2 正则化与 Early Stopping" loading="lazy"><figcaption>5.5 Dropout、L2 正则化与 Early Stopping</figcaption></figure>


当验证损失不再改善时，停止训练，并恢复到验证表现最好的模型参数。

### 六、梯度裁剪（Gradient Clipping）

之前已经知道，梯度爆炸可能导致参数更新幅度过大。

梯度裁剪就是专门用于限制过大梯度的技术。

#### 6.1 基本思想

假设一个模型有两个参数，其梯度为：

$$
g=[6,8]
$$

梯度向量的 L2 范数：

$$
\|g\|=\sqrt{6^2+8^2}=10
$$

如果规定最大梯度范数为 5，就将整个梯度向量按比例缩小：

$$
g'=[3,4]
$$

```text
梯度 g2
 ↑
8│                  ● 原始梯度 (6,8)
 │                ╱
 │              ╱
4│         ● 裁剪后 (3,4)
 │       ╱
 │     ╱
0●──────────────────────────→ 梯度 g1
 0         3        6
```

可以发现：

- 梯度方向保持不变。
- 梯度大小被限制。
- 参数更新不再过于剧烈。

计算公式：

$$
g'=g\cdot\min\left(1,\frac{C}{\|g\|}\right)
$$

其中 C 是允许的最大梯度范数。

#### 6.2 PyTorch 实现

```python
optimizer.zero_grad()

pred = model(X)
loss = loss_fn(pred, y)

loss.backward()

# 梯度裁剪
torch.nn.utils.clip_grad_norm_(
    model.parameters(),
    max_norm=1.0
)

optimizer.step()
```

执行顺序必须理解清楚：



```mermaid
flowchart TD
    n1["前向传播"]
    n2["计算损失"]
    n3["反向传播"]
    n4["获得原始梯度"]
    n5["梯度裁剪"]
    n6["优化器更新参数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



梯度裁剪必须发生在反向传播之后、优化器更新之前。

#### 6.3 两种梯度裁剪方式

| 方法 | 思想 |
|--------|--------|
| Clip by Value | 限制每个梯度元素的数值范围 |
| Clip by Norm | 限制整个梯度向量的范数 |

Clip by Norm 更常用，因为它可以在缩小梯度的同时保留整体更新方向。

梯度裁剪在 RNN、Transformer 等模型的训练中经常使用。

### 七、学习率调度（Learning Rate Scheduling）

上一模块已经学习过学习率。

但是整个训练过程中始终使用相同的学习率，并不是最理想的方案。

#### 7.1 为什么需要动态学习率？

假设模型参数距离最优位置很远。

<figure class="book-figure"><img src="/assets/charts/dl-18-lr-schedule-cosine.svg?v=20261213c" alt="7.1 为什么需要动态学习率？" loading="lazy"><figcaption>7.1 为什么需要动态学习率？</figcaption></figure>


训练前期，希望快速接近最优区域，可以采用相对较大的学习率。

<figure class="book-figure"><img src="/assets/charts/dl-19-lr-schedule-cosine.svg?v=20261213c" alt="7.1 为什么需要动态学习率？" loading="lazy"><figcaption>7.1 为什么需要动态学习率？</figcaption></figure>


训练后期，参数已经接近合适的位置，希望进行更精细的调整。

<figure class="book-figure"><img src="/assets/charts/dl-20-lr-schedule-cosine.svg?v=20261213c" alt="7.1 为什么需要动态学习率？" loading="lazy"><figcaption>7.1 为什么需要动态学习率？</figcaption></figure>


因此可以在训练过程中动态改变学习率。



训练前期：较大的步长，快速搜索

训练后期：较小的步长，精细优化



#### 7.2 Step Decay：分段衰减

每训练一定数量的 Epoch，就降低一次学习率。



```mermaid
flowchart TD
    n1["学习率"]
    n2["0.1 ┐"]
    n3["0.01 └ ┐"]
    n4[".001 └"]
    n5["└ Epoch"]
    n6["0 30 60 90"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



PyTorch：

```python
scheduler = torch.optim.lr_scheduler.StepLR(
    optimizer,
    step_size=30,
    gamma=0.1
)
```

每隔 30 个 Epoch，学习率乘以 0.1。

#### 7.3 Cosine Decay：余弦衰减

使用平滑的余弦曲线，让学习率逐渐减小。

```text
学习率
 ↑
 │●─────●
 │       ╲
 │         ●
 │           ╲
 │             ●
 │               ╲
 │                 ●────●
 └──────────────────────────→ Step
```

相比突然降低学习率的方式，余弦衰减更加平滑。

```python
scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
    optimizer,
    T_max=100,
    eta_min=1e-6
)
```

#### 7.4 Warmup：学习率预热

在深层网络训练初期，模型参数尚未形成稳定的特征表示，优化器的历史梯度统计量也尚未充分建立。

如果直接采用较大的学习率，可能造成过于剧烈的更新。

Warmup 的思想是：**先从较小的学习率开始，逐渐增加到目标学习率。**

<figure class="book-figure"><img src="/assets/charts/dl-21-lr-schedule-warmup.svg?v=20261213c" alt="7.4 Warmup：学习率预热" loading="lazy"><figcaption>7.4 Warmup：学习率预热</figcaption></figure>


#### 7.5 Warmup + Cosine Decay

这是 Transformer 训练中常见的学习率策略。

```text
学习率
 ↑
 │          ●────●
 │        ╱       ╲
 │      ●           ●
 │    ╱               ╲
 │  ●                   ●
 │╱                       ╲___●
 └──────────────────────────────→ Step

  ├───────┤├──────────────────┤
   Warmup       Cosine Decay

  稳定起步       快速学习       精细收敛
```

其完整逻辑：



```mermaid
flowchart TD
    n1["训练初期"]
    n2["较小学习率，逐步预热"]
    n3["训练中期"]
    n4["达到目标学习率，充分学习"]
    n5["训练后期"]
    n6["逐渐降低学习率，精细优化"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



#### 7.6 Optimizer 与 Scheduler 的区别

| 对比 | Optimizer | Scheduler |
|--------|--------|--------|
| 中文 | 优化器 | 学习率调度器 |
| 控制对象 | 模型参数 | 学习率 |
| 核心作用 | 根据梯度更新参数 | 调整参数更新的整体步长 |
| 典型方法 | SGD、Adam、AdamW | StepLR、CosineAnnealingLR |

代码中的对应关系：

```python
for epoch in range(100):

    for X, y in loader:

        optimizer.zero_grad()

        loss = loss_fn(model(X), y)

        loss.backward()

        optimizer.step()

    scheduler.step()
```

这里使用的是按 Epoch 调度的 Scheduler。

### 八、梯度累积（Gradient Accumulation）

这是实际训练较大模型时非常实用的一项技术。

#### 8.1 为什么需要梯度累积？

假设希望使用 Batch Size=128 进行训练，但是显存只能容纳 32 个样本。



目标 Batch Size：128

GPU 可容纳：32

直接训练：显存不足 OOM



由于 PyTorch 的梯度默认会累积，我们可以分四次计算梯度，再统一更新一次参数。

```mermaid
flowchart TD
    n1["Batch 1：32个样本"]
    n2["梯度1"]
    n3["Batch 2：32个样本"]
    n4["梯度2"]
    n5["Batch 3：32个样本"]
    n6["梯度3"]
    n7["Batch 4：32个样本"]
    n8["梯度4"]
    n9["累积平均梯度"]
    n10["更新一次参数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```

因此：

$$
有效BatchSize=MicroBatchSize\times累积次数
$$

例如：

$$
32\times4=128
$$

#### 8.2 Python 实现

```python
accumulation_steps = 4

optimizer.zero_grad()

for step, (X, y) in enumerate(loader):

    loss = loss_fn(model(X), y)

    loss = loss / accumulation_steps

    loss.backward()

    if (step + 1) % accumulation_steps == 0:

        optimizer.step()

        optimizer.zero_grad()
```

这里假设每个批次大小相同，且批次数量能够被 4 整除。

为什么 Loss 需要除以 4？

因为我们希望得到四个小批次的平均梯度，而不是四个梯度直接相加后放大四倍。

| 对比 | 普通训练 | 梯度累积 |
|--------|--------|--------|
| 每个 Batch 反向传播 | 是 | 是 |
| 每个 Batch 更新参数 | 是 | 否 |
| 梯度清除频率 | 每个 Batch | 每次参数更新后 |
| 主要作用 | 正常训练 | 降低大 Batch 的显存需求 |

由于 BatchNorm 等操作依赖实际批次的统计量，梯度累积与一次性处理完整大 Batch 的效果可能存在差异。

### 九、将这些技术组合成一个神经网络

现在，我们把本模块的重要技术串联起来。

设计一个带有 LayerNorm、残差连接和 Dropout 的网络。

| Residual Block |  |
|---|---|
|  |  |
| x ─────────────────┐ |  |
| ↓ |  |
| LayerNorm |  |
| ↓ |  |
| Linear(64,128) |  |
| ↓ |  |
| ReLU |  |
| ↓ |  |
| Dropout |  |
| ↓ |  |
| Linear(128,64) |  |
| ↓ |  |
| (+) ◀──────────────┘ |  |


#### 9.1 定义网络结构

```python
import torch
import torch.nn as nn

class ResidualBlock(nn.Module):

    def __init__(self, dim):
        super().__init__()

        self.norm = nn.LayerNorm(dim)

        self.net = nn.Sequential(
            nn.Linear(dim, dim * 2),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(dim * 2, dim)
        )

    def forward(self, x):

        return x + self.net(self.norm(x))
```

然后将多个模块连接起来：

```python
model = nn.Sequential(
    nn.Linear(10, 64),
    nn.ReLU(),

    ResidualBlock(64),
    ResidualBlock(64),
    ResidualBlock(64),

    nn.Linear(64, 3)
)
```

#### 9.2 定义训练策略

```python
loss_fn = nn.CrossEntropyLoss()

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=0.001,
    weight_decay=0.01
)

scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
    optimizer,
    T_max=100
)
```

#### 9.3 完整训练流程

```python
for epoch in range(100):

    model.train()

    for X, y in loader:

        optimizer.zero_grad()

        logits = model(X)

        loss = loss_fn(logits, y)

        loss.backward()

        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            max_norm=1.0
        )

        optimizer.step()

    scheduler.step()
```

与上一模块的基础训练循环相比，这里增加了更完善的网络结构、正则化和训练策略。

| 使用的技术 | 在这个模型中负责什么 |
|--------|--------|
| ReLU | 提供非线性表达能力 |
| LayerNorm | 稳定中间特征尺度 |
| Residual Connection | 改善信息与梯度传播 |
| Dropout | 缓解过拟合 |
| AdamW | 自适应参数更新与权重衰减 |
| Gradient Clipping | 限制过大的梯度 |
| CosineAnnealingLR | 动态调整学习率 |

实际上，这个残差模块已经具有 Transformer 中前馈网络（FFN）子层的部分结构特点。

后面再加入 Attention，就能进一步理解 Transformer 的基本组成。

### 十、实际训练遇到问题，应该怎么排查？

掌握这些技术之后，需要知道什么时候使用它们。

| 训练现象 | 可能原因 | 优先考虑的方法 |
|--------|--------|--------|
| 初始 Loss 非常大 | 数据尺度、初始化不合理 | 标准化、参数初始化 |
| 前面网络层梯度接近0 | 梯度消失 | ReLU、残差连接、合理初始化 |
| 梯度突然非常大 | 梯度爆炸 | 梯度裁剪、降低学习率 |
| 中间层数值不稳定 | 特征尺度变化 | BatchNorm、LayerNorm |
| Loss 剧烈震荡 | 学习率过大 | 降低学习率、Warmup |
| 训练效果好，验证效果差 | 过拟合 | Dropout、Weight Decay、Early Stopping |
| 后期 Loss 下降缓慢 | 更新步长不合适 | 学习率调度 |
| GPU 显存不足 | Batch Size 过大 | 减小 Batch、梯度累积 |

还可以直接查看每一层的梯度大小：

```python
for name, param in model.named_parameters():

    if param.grad is not None:

        print(
            name,
            param.grad.norm().item()
        )
```

假设观察到：



第一层梯度范数：0.0000001 第二层梯度范数：0.00001 第三层梯度范数：0.001 第四层梯度范数：0.1 输出层梯度范数：1.2



这就是需要排查梯度消失的典型信号。

### 十一、重要面试知识点

| 面试问题 | 核心答案 |
|--------|--------|
| 梯度消失与梯度爆炸是怎么产生的？ | 多层网络反向传播时，梯度通过链式法则连续相乘，导致数值不断缩小或放大 |
| 为什么权重不能全部初始化为0？ | 会使对称神经元难以学习不同特征 |
| Xavier 与 Kaiming 初始化有什么区别？ | Xavier 平衡输入输出尺度，Kaiming 针对 ReLU 的特性调整方差 |
| BatchNorm 的原理是什么？ | 根据批次统计量归一化特征，再进行可学习的缩放和偏移 |
| BatchNorm 与 LayerNorm 有什么区别？ | 跨样本归一化与样本内部特征归一化 |
| Transformer 为什么使用 LayerNorm？ | 不依赖其他样本与批次统计量，适合序列建模 |
| LayerNorm 与 RMSNorm 的区别？ | RMSNorm 不进行减均值操作，直接根据均方根调整尺度 |
| 残差连接的作用是什么？ | 提供直接的信息和梯度传播路径，改善深层网络优化 |
| 为什么残差连接能缓解梯度消失？ | 反向传播中增加恒等梯度路径 |
| Dropout 为什么可以缓解过拟合？ | 随机屏蔽神经元输出，降低特征之间的过度依赖 |
| Dropout 在推理时为什么关闭？ | 使用完整网络，并保持稳定的预测行为 |
| 梯度裁剪是什么？ | 限制梯度大小，避免过大的参数更新 |
| Warmup 有什么作用？ | 逐渐提高初始学习率，使训练平稳起步 |
| 梯度累积有什么作用？ | 通过多个小批次累积梯度，在有限显存下实现更大的有效 Batch Size |

### 十二、本模块知识体系总结

```mermaid
flowchart TD
    n1["深层神经网络训练技术"]
    n2["1. 参数如何初始化？"]
    n1 --> n2
    n3["随机初始化：打破对称性"]
    n2 --> n3
    n4["Xavier：平衡信号尺度"]
    n2 --> n4
    n5["Kaiming：适配ReLU"]
    n2 --> n5
    n6["2. 如何稳定中间特征？"]
    n1 --> n6
    n7["BatchNorm：跨样本归一化"]
    n6 --> n7
    n8["LayerNorm：样本内部归一化"]
    n6 --> n8
    n9["RMSNorm：均方根归一化"]
    n6 --> n9
    n10["3. 如何稳定梯度传播？"]
    n1 --> n10
    n11["ReLU：缓解激活函数饱和问题"]
    n10 --> n11
    n12["残差连接：提供直接传播路径"]
    n10 --> n12
    n13["梯度裁剪：限制过大梯度"]
    n10 --> n13
    n14["4. 如何提高泛化能力？"]
    n1 --> n14
    n15["Dropout"]
    n14 --> n15
    n16["Weight Decay"]
    n14 --> n16
    n17["Early Stopping"]
    n14 --> n17
    n18["5. 如何改善训练过程？"]
    n1 --> n18
    n19["Warmup：稳定起步"]
    n18 --> n19
    n20["Scheduler：动态调整学习率"]
    n18 --> n20
    n21["Gradient Accumulation：降低显存需求"]
    n18 --> n21
```

#### 最重要的六个设计思想

| 技术 | 一句话理解 |
|--------|--------|
| 参数初始化 | 让模型从合适的位置开始学习 |
| Normalization | 让特征以相对稳定的尺度传播 |
| 残差连接 | 让每一层在已有特征基础上进行修改 |
| Dropout | 让网络不要过度依赖某些神经元 |
| 梯度裁剪 | 防止参数一次更新得过于剧烈 |
| 学习率调度 | 在不同训练阶段使用合适的更新步长 |



第一模块  神经网络基础           ██████████ 完成 第二模块  神经网络训练原理       ██████████ 完成 第三模块  深层网络训练技术       ██████████ 完成 第四模块  CNN 卷积神经网络       ░░░░░░░░░░ 第五模块  RNN / LSTM / GRU      ░░░░░░░░░░ 第六模块  Attention / Transformer ░░░░░░░░░░ 第七模块  预训练与迁移学习       ░░░░░░░░░░



前三个模块已经建立了深度学习的通用基础。接下来正式进入不同类型的神经网络架构。

**下一模块：CNN 卷积神经网络。**

重点学习卷积、卷积核、步长、填充、通道、特征图、池化、感受野、权重共享，以及 LeNet、AlexNet、VGG、ResNet 的演进关系。

届时会大量使用点阵图和矩阵计算示例，直观展示卷积核如何在图像上移动、如何提取边缘，以及多个卷积层如何逐渐学习复杂的空间特征。

2026/12/13 22:29:46 · gpt-6-2-thinking

## 4. CNN 卷积神经网络

前三个模块已经建立了深度学习的通用基础，包括神经元、前向传播、反向传播、激活函数、归一化和残差连接。

从这一模块开始，我们正式学习不同的神经网络架构。

CNN（Convolutional Neural Network，卷积神经网络）主要解决一个问题：**如何利用数据中的空间结构，自动提取局部特征，并逐渐组合成复杂特征。**

本模块按照 CNN 的设计逻辑展开：



```mermaid
flowchart TD
    n1["普通全连接网络 MLP"]
    n2["处理图像时参数过多、缺乏空间结构建模"]
    n3["局部连接 + 权重共享"]
    n4["卷积核与卷积层"]
    n5["步长、填充、通道、特征图"]
    n6["池化与下采样"]
    n7["感受野与多层特征提取"]
    n8["完整的 CNN"]
    n9["LeNet AlexNet VGG ResNet"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



### 一、为什么需要 CNN？

#### 1.1 图像在计算机中是什么？

一张灰度图像，本质上就是一个二维矩阵。

例如，下面是一张 5×5 的简化图像：

```text
像素矩阵：                  对应图案：

0  0  1  0  0              ·  ·  ●  ·  ·
0  0  1  0  0              ·  ·  ●  ·  ·
1  1  1  1  1              ●  ●  ●  ●  ●
0  0  1  0  0              ·  ·  ●  ·  ·
0  0  1  0  0              ·  ·  ●  ·  ·
```

这里用 0 表示黑色，1 表示白色。

真实的 8 位灰度图像通常使用 0～255 表示像素亮度。

彩色图像则通常包含 RGB 三个通道。



```mermaid
flowchart TD
    n1["R通道 G通道 B通道"]
    n2["┌ ┐ ┌ ┐ ┌ ┐"]
    n3["红色 绿色 蓝色"]
    n4["强度 强度 强度"]
    n5["└ ┘ └ ┘ └ ┘"]
    n6["彩色图像"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



在 PyTorch 中，图像数据通常使用以下维度表示：



(N, C, H, W)

N：Batch Size，样本数量 C：Channels，通道数量 H：Height，图像高度 W：Width，图像宽度



例如：

```python
X.shape = (32, 3, 224, 224)
```

表示 32 张 RGB 彩色图像，每张图像的大小为 224×224。

#### 1.2 为什么不用 MLP 直接处理图像？

当然可以。将图像展平为一维向量，然后送入全连接网络即可。

```text
原始图像：

● ● ● ●
● ● ● ●
● ● ● ●
● ● ● ●

       ↓ Flatten 展平

● ● ● ● ● ● ● ● ● ● ● ● ● ● ● ●

       ↓

全连接神经网络
```

但是存在三个重要问题。

##### 问题一：参数量太大

一张 224×224 的 RGB 图像具有：

$$
224\times224\times3=150528
$$

个输入特征。

如果第一个隐藏层有 1024 个神经元，仅这一层就需要：

$$
150528\times1024+1024
=154141696
$$

约 **1.54 亿个参数**。

这还只是第一层。

##### 问题二：没有充分利用局部空间关系

图像中的相邻像素通常具有较强关联。

例如，识别一个人的眼睛，首先应该关注眼睛附近的像素，而不是让每个神经元同时处理整张图片。



```mermaid
flowchart TD
    n1["全连接层："]
    n2["整张图片 每一个神经元"]
    n3["更加合理的方式："]
    n4["图片左上区域 神经元1"]
    n5["图片中间区域 神经元2"]
    n6["图片右下区域 神经元3"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



MLP 可以学习空间关系，但其结构没有专门利用图像的二维局部性。

##### 问题三：相同特征出现在不同位置怎么办？

```text
图像 A：                 图像 B：

● ● · · ·               · · · · ·
● ● · · ·               · · · · ·
· · · · ·               · · ● ● ·
· · · · ·               · · ● ● ·
```

两张图像都包含一个相同的方块，只是位置不同。

我们希望同一个特征检测器，无论方块出现在左上角还是右下角，都能够识别它。

CNN 的设计正是围绕这些问题展开的：

| 问题 | CNN 的解决方式 |
|--------|--------|
| 参数量太大 | 局部连接 |
| 图像存在空间结构 | 卷积核提取局部特征 |
| 相同特征出现在不同位置 | 权重共享 |
| 特征逐渐变得复杂 | 多层卷积 |
| 特征图尺寸过大 | 池化、步长下采样 |

### 二、卷积（Convolution）

这是整个 CNN 最核心的部分。

#### 2.1 什么是卷积核？

卷积核（Kernel），也称 Filter，可以理解为一个小型的特征检测器。

假设有一张 5×5 的图像：



输入图像：

1  1  1  0  0 1  1  1  0  0 1  1  1  0  0 1  1  1  0  0 1  1  1  0  0



它的左边是亮色，右边是暗色，中间存在一条垂直边缘。

我们设计一个 3×3 的卷积核：



卷积核 K：

1  0  -1 1  0  -1 1  0  -1



它可以用于检测某个方向上的垂直边缘。

#### 2.2 卷积是如何计算的？

卷积核从图像左上角开始，每次覆盖一个 3×3 的局部区域。

对应位置的元素相乘，再将所有结果相加。

##### 第一次计算



图像局部区域           卷积核

1  1  1               1  0  -1 1  1  1       ×       1  0  -1 1  1  1               1  0  -1

逐元素相乘：

1  0  -1 1  0  -1 1  0  -1

所有元素求和 = 0



输出为 0，表示该区域没有明显的亮暗变化。

##### 第二次计算

卷积核向右移动一个像素。



图像局部区域           卷积核

1  1  0               1  0  -1 1  1  0       ×       1  0  -1 1  1  0               1  0  -1

逐元素相乘：

1  0  0 1  0  0 1  0  0

所有元素求和 = 3



输出为 3，说明这个区域出现了符合卷积核特征的边缘。

##### 第三次计算

继续向右移动。



图像局部区域           卷积核

1  0  0               1  0  -1 1  0  0       ×       1  0  -1 1  0  0               1  0  -1

所有元素相乘求和 = 3



卷积核继续向下移动，直到扫描完全部图像。

最终输出：



```mermaid
flowchart TD
    n1["输入图像 输出矩阵"]
    n2["1 1 1 0 0"]
    n3["1 1 1 0 0 0 3 3"]
    n4["5 × 5 3 × 3"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



这个输出矩阵称为**特征图（Feature Map）**。

它不再直接表示原始像素，而是表示图像各个位置对某种特征的响应程度。

#### 2.3 卷积核如何在图像中移动？



```mermaid
flowchart TD
    n1["第1次计算： 第2次计算："]
    n2["┌ ┐ ┌ ┐"]
    n3["1 1 1 0 0 1 1 1 0 0"]
    n4["└ ┘ └ ┘"]
    n5["第3次计算： 换行继续："]
    n6["┌ ┐"]
    n7["1 1 1 0 0 ┌ ┐"]
    n8["└ ┘ 1 1 1 0 0"]
    n9["1 1 1 0 0 └ ┘"]
    n10["1 1 1 0 0"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```



卷积的计算过程可以概括为：



```mermaid
flowchart TD
    n1["覆盖局部区域"]
    n2["对应元素相乘"]
    n3["将结果相加"]
    n4["得到一个输出值"]
    n5["移动卷积核，重复计算"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



#### 2.4 使用 NumPy 手写卷积

```python
import numpy as np

X = np.array([[1, 1, 1, 0, 0]] * 5)

kernel = np.array([
    [1, 0, -1],
    [1, 0, -1],
    [1, 0, -1]
])

output = np.zeros((3, 3))

for i in range(3):
    for j in range(3):
        region = X[i:i+3, j:j+3]
        output[i, j] = np.sum(region * kernel)

print(output)
```

输出：

```text
[[0. 3. 3.]
 [0. 3. 3.]
 [0. 3. 3.]]
```

PyTorch 中的 `Conv2d` 使用的也是这种滑动窗口、逐元素相乘求和的计算方式，数学上更准确地称为互相关（Cross-Correlation），深度学习中习惯称其为卷积。

#### 2.5 卷积核是人工设计的吗？

刚才我们手动设计了一个垂直边缘检测器。

也可以设计一个水平边缘检测器：



垂直边缘检测器          水平边缘检测器

1  0 -1                1  1  1 1  0 -1                0  0  0 1  0 -1               -1 -1 -1



但在 CNN 中，这些卷积核的数值通常不是人工指定的，而是模型训练得到的。



```mermaid
flowchart TD
    n1["随机初始化卷积核"]
    n2["对图像进行卷积"]
    n3["生成特征图"]
    n4["计算最终分类损失"]
    n5["反向传播计算卷积核梯度"]
    n6["优化器更新卷积核"]
    n7["逐渐形成有效的特征检测器"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



**卷积核中的数值，就是 CNN 需要学习的权重参数。**

### 三、CNN 的两个核心设计：局部连接与权重共享

#### 3.1 局部连接（Local Connectivity）

普通全连接层中，一个神经元需要接收所有输入。

CNN 中，每个输出位置只关注输入中的一个局部区域。

```text
全连接：

● ● ● ● ● ● ● ● ●
 ╲ ╲ ╲ ╲│╱ ╱ ╱ ╱
          ●
      一个输出神经元

局部连接：

● ● ● ● ● ● ● ● ●
 ╲│╱     ╲│╱
  ●       ●

每个输出只关注附近的输入
```

对于一张 224×224 的图像：



全连接神经元：关注整张图像

3×3 卷积核：关注一个3×3的局部区域



这样能够充分利用图像中相邻像素的关联。

#### 3.2 权重共享（Weight Sharing）

一个卷积核扫描整张图像时，在每个位置使用的都是同一组权重。



```mermaid
flowchart TD
    n1["同一个卷积核 K"]
    n2["┌ ┼ ┐"]
    n3["左上角区域 中心区域 右下角区域"]
    n4["特征响应 特征响应 特征响应"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



对于单通道 3×3 卷积核，整个扫描过程只需要 9 个权重，而不是在每个位置重新设置 9 个权重。

这样不仅减少了参数数量，还使同一种特征能够在图像的不同位置被检测到。

这种性质称为平移等变性（Translation Equivariance）。



```mermaid
flowchart TD
    n1["输入中的特征向右移动"]
    n2["特征图中的对应响应也向右移动"]
    n1 --> n2
```



后续通过池化、全局特征汇总等操作，CNN 还可以获得一定程度的平移不变性，即物体位置变化后，最终分类结果仍然比较稳定。

### 四、卷积层的三个重要参数

在 PyTorch 中定义一个卷积层时，经常会看到：

```python
nn.Conv2d(
    in_channels=3,
    out_channels=64,
    kernel_size=3,
    stride=1,
    padding=1
)
```

我们先学习其中三个与空间尺寸有关的参数。

#### 4.1 Kernel Size：卷积核大小

卷积核大小决定每次观察多大的局部区域。

```text
1×1 卷积核       3×3 卷积核       5×5 卷积核

  ●              ● ● ●           ● ● ● ● ●
                 ● ● ●           ● ● ● ● ●
                 ● ● ●           ● ● ● ● ●
                                 ● ● ● ● ●
                                 ● ● ● ● ●
```

| 卷积核 | 主要特点 |
|--------|--------|
| 1×1 | 进行通道之间的信息融合 |
| 3×3 | 提取局部空间特征，最经典 |
| 5×5 | 一次观察更大的区域 |
| 7×7 | 更大范围的空间特征提取 |

卷积核越大，一次能够观察的区域越大，但参数量和计算量也会增加。

#### 4.2 Stride：步长

Stride 决定卷积核每次移动多少个像素。

```text
Stride = 1：

移动位置：0 → 1 → 2 → 3 → 4

●──●──●──●──●
```

```text
Stride = 2：

移动位置：0 → 2 → 4

●─────●─────●
```

以一张 7×7 图像和一个 3×3 卷积核为例：

| 步长 | 输出尺寸 |
|--------|--------|
| Stride=1 | 5×5 |
| Stride=2 | 3×3 |

步长越大，卷积核扫描的位置越少，输出特征图越小。

因此，**增大步长可以实现下采样（Downsampling）**。

#### 4.3 Padding：填充

刚才我们使用 3×3 卷积核扫描 5×5 图像，最终输出只有 3×3。

如果不断堆叠卷积层，图像会越来越小。



```mermaid
flowchart TD
    n1["28×28"]
    n2["3×3卷积"]
    n3["26×26"]
    n4["24×24"]
    n5["22×22"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



为了解决这个问题，可以在图像周围填充像素。

最常见的是 Zero Padding，即零填充。



```mermaid
flowchart TD
    n1["原始图像： Padding=1："]
    n2["0 0 0 0 0"]
    n3["1 2 3 0 1 2 3 0"]
    n4["4 5 6 0 4 5 6 0"]
    n5["7 8 9 0 7 8 9 0"]
    n6["3×3 5×5"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



此时再使用 3×3 卷积核扫描，就能够得到 3×3 的输出。



```mermaid
flowchart TD
    n1["3×3 输入"]
    n2["Padding=1"]
    n3["5×5 填充后的输入"]
    n4["3×3卷积，Stride=1"]
    n5["3×3 输出"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



Padding 的主要作用是：

- 控制输出特征图的大小。
- 让卷积核能够覆盖图像边缘位置。
- 方便堆叠多个卷积层。

#### 4.4 卷积输出尺寸计算公式

这是 CNN 中必须掌握的公式之一。

在普通卷积（Dilation=1）中：

$$
\boxed{
H_{out}=\left\lfloor\frac{H_{in}+2P-K}{S}\right\rfloor+1
}
$$

其中：

| 符号 | 含义 |
|--------|--------|
| $H_{in}$ | 输入尺寸 |
| $H_{out}$ | 输出尺寸 |
| $P$ | Padding |
| $K$ | Kernel Size |
| $S$ | Stride |

宽度的计算方式完全相同。

例如输入为 28×28：

| Kernel | Padding | Stride | 输出尺寸 |
|--------|--------|--------|--------|
| 3 | 0 | 1 | 26×26 |
| 3 | 1 | 1 | 28×28 |
| 3 | 1 | 2 | 14×14 |
| 5 | 0 | 1 | 24×24 |
| 5 | 2 | 1 | 28×28 |

实际设计 CNN 时，非常常见的一组配置是：

```python
nn.Conv2d(
    32, 64,
    kernel_size=3,
    stride=1,
    padding=1
)
```

它能够改变通道数量，同时保持图像的高度和宽度不变。

### 五、通道与多卷积核

这是 CNN 中比较容易混淆、但非常重要的一部分。

前面我们只讨论了单通道输入和单个卷积核。实际 CNN 中，通常会同时使用很多通道和很多卷积核。

#### 5.1 为什么需要多个卷积核？

一个卷积核主要学习一种特征响应。

但是图像中存在很多不同类型的特征。



```mermaid
flowchart TD
    n1["输入图像"]
    n2["┌ ┼ ┐"]
    n3["卷积核1 卷积核2 卷积核3"]
    n4["垂直边缘 水平边缘 纹理"]
    n5["特征图1 特征图2 特征图3"]
    n6["└ ┼ ┘"]
    n7["3通道特征图"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



如果使用 64 个卷积核，就可以生成 64 张特征图。

这些特征图共同构成下一层的输入。



```mermaid
flowchart TD
    n1["输入图像："]
    n2["(1, 28, 28)"]
    n3["32个卷积核"]
    n4["输出特征："]
    n5["(32, 28, 28)"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这里省略了 Batch 维度。

#### 5.2 多通道图像如何进行卷积？

假设输入是一张 RGB 图像：



输入形状：(3, 28, 28)



一个输出卷积核必须同时处理 R、G、B 三个输入通道。

因此，其形状实际上是：



(3, 3, 3)

3个输入通道 每个通道一个3×3的权重矩阵



计算过程：



```mermaid
flowchart TD
    n1["R通道 与 K_R 卷积 响应 R ┐"]
    n2["G通道 与 K_G 卷积 响应 G ┼ 相加 + Bias"]
    n3["B通道 与 K_B 卷积 响应 B ┘ 一张特征图"]
    n1 --> n2
    n2 --> n3
```



所以：

**普通卷积中的一个输出卷积核，会融合所有输入通道的信息，生成一个输出通道。**

如果想得到 64 个输出通道，就需要 64 组这样的卷积核。



```mermaid
flowchart TD
    n1["输入：(3, 224, 224)"]
    n2["卷积核1：(3, 3, 3) 特征图1"]
    n3["卷积核2：(3, 3, 3) 特征图2"]
    n4["卷积核3：(3, 3, 3) 特征图3"]
    n5["..."]
    n6["卷积核64：(3, 3, 3) 特征图64"]
    n7["输出：(64, 224, 224)"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



这里使用 Padding=1、Stride=1。

#### 5.3 如何计算卷积层参数量？

普通卷积层的参数量：

$$
\boxed{
Params=C_{out}\times(C_{in}\times K_h\times K_w+1)
}
$$

其中最后的 1 代表每个输出通道的偏置。

例如：

```python
nn.Conv2d(3, 64, kernel_size=3)
```

参数量：

$$
64\times(3\times3\times3+1)=1792
$$

对比之前的全连接层：

| 网络层 | 参数量 |
|--------|--------|
| Linear(150528, 1024) | 154,141,696 |
| Conv2d(3, 64, 3) | 1,792 |

两者输出结构不同，但这个例子可以直观体现局部连接和权重共享带来的参数效率。

#### 5.4 PyTorch 中的卷积层

```python
import torch
import torch.nn as nn

X = torch.randn(32, 3, 224, 224)

conv = nn.Conv2d(
    in_channels=3,
    out_channels=64,
    kernel_size=3,
    stride=1,
    padding=1
)

Y = conv(X)

print(Y.shape)
# torch.Size([32, 64, 224, 224])

print(conv.weight.shape)
# torch.Size([64, 3, 3, 3])

print(conv.bias.shape)
# torch.Size([64])
```

卷积层权重的四个维度：

```text
(out_channels, in_channels, kernel_height, kernel_width)

       64            3             3              3
```

这是以后阅读 CNN 网络代码时经常遇到的张量结构。

### 六、池化（Pooling）

经过卷积之后，我们已经提取出了图像中的局部特征。

但是，特征图的尺寸可能仍然非常大。

因此需要进一步压缩空间尺寸，同时保留主要特征。

这就引出了池化层。

#### 6.1 Max Pooling：最大池化

最大池化的思想非常简单：从一个局部区域中选出最大值。

假设有一张 4×4 的特征图。

| 1   3 | 2   4 |
|---|---|
| 5   6 | 1   2 |
| 7   2 | 8   3 |
| 1   4 | 2   9 |


使用 2×2 的池化窗口，步长为 2。



左上区域最大值：6 右上区域最大值：4 左下区域最大值：7 右下区域最大值：9



输出：



```mermaid
flowchart TD
    n1["┌ ┐"]
    n2["6 4"]
    n3["7 9"]
    n4["└ ┘"]
    n5["4×4 2×2"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



最大池化保留的是每个局部区域中最强烈的特征响应。

#### 6.2 Average Pooling：平均池化

平均池化不再选择最大值，而是计算局部区域的平均值。



输入区域：

1  3 5  7

Max Pooling：

max(1, 3, 5, 7) = 7

Average Pooling：

(1 + 3 + 5 + 7) / 4 = 4



| 池化方式 | 核心思想 | 特点 |
|--------|--------|--------|
| Max Pooling | 取局部最大值 | 保留最显著的特征 |
| Average Pooling | 取局部平均值 | 保留整体响应信息 |

#### 6.3 为什么池化能够增强位置鲁棒性？

假设某个特征在局部区域内发生了轻微移动。



```mermaid
flowchart TD
    n1["移动前： 移动后："]
    n2["0 8 0 0"]
    n3["0 0 8 0"]
    n4["最大池化 最大池化"]
    n5["8 8"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



虽然特征位置发生了变化，但池化后的输出相同。

因此池化能够让模型对局部位置变化更加稳定。

#### 6.4 PyTorch 实现

```python
X = torch.randn(32, 64, 28, 28)

pool = nn.MaxPool2d(
    kernel_size=2,
    stride=2
)

Y = pool(X)

print(Y.shape)
# torch.Size([32, 64, 14, 14])
```

可以看到：



池化前：(32, 64, 28, 28)

池化后：(32, 64, 14, 14)



池化层通常只改变空间尺寸，不改变通道数量。

普通最大池化和平均池化没有可训练参数。

#### 6.5 卷积与池化的区别

| 对比 | 卷积层 | 池化层 |
|--------|--------|--------|
| 核心作用 | 提取特征 | 汇总局部特征 |
| 是否需要训练 | 卷积核需要训练 | 普通池化不需要 |
| 是否改变通道数 | 可以 | 通常不改变 |
| 是否改变空间尺寸 | 可以 | 通常缩小 |
| 计算方式 | 加权求和 | 最大值或平均值 |

经典 CNN 经常使用以下结构：



```mermaid
flowchart TD
    n1["Conv BatchNorm ReLU Pooling"]
    n2["提取特征 稳定尺度 非线性 压缩尺寸"]
    n1 --> n2
```



### 七、感受野（Receptive Field）

这是理解为什么 CNN 需要堆叠多层卷积的关键。

#### 7.1 什么是感受野？

感受野是指神经网络中某个输出位置能够受到原始输入中多大区域的影响。

例如，一个 3×3 卷积核：

```text
原始图像：

· · · · ·
· ● ● ● ·
· ● ★ ● ·
· ● ● ● ·
· · · · ·

★ 对应输出位置
● 表示它能够观察到的输入区域
```

这个位置的感受野为 3×3。

#### 7.2 堆叠卷积层为什么能够扩大感受野？

假设连续使用两个 3×3 卷积层，步长均为 1。

第一层的每个输出位置能够观察原始图像的 3×3 区域。

第二层再观察第一层输出中的 3×3 区域。

```text
原始图像           第一层特征图        第二层特征图

● ● ● ● ●
● ● ● ● ●           ○ ○ ○
● ● ● ● ●    →      ○ ○ ○      →        ★
● ● ● ● ●           ○ ○ ○
● ● ● ● ●

  5×5区域             3×3区域           1个位置
```

第二层的一个输出位置，实际上能够受到原始图像中 5×5 区域的影响。

继续堆叠：

| 卷积层数量 | 理论感受野 |
|--------|--------|
| 1 层 3×3 | 3×3 |
| 2 层 3×3 | 5×5 |
| 3 层 3×3 | 7×7 |
| 4 层 3×3 | 9×9 |

上述情况均采用步长为 1、无空洞的普通卷积。

如果加入步长为 2 的卷积或池化，后续感受野还能够增长得更快。

#### 7.3 为什么经常使用多个小卷积核，而不是一个大卷积核？

两个 3×3 卷积层的理论感受野，与一个 5×5 卷积层相同。

假设输入和输出通道数量均为 C，忽略偏置：



一个5×5卷积：

参数量 = 25C²

两个3×3卷积：

参数量 = 9C² + 9C² = 18C²



两个 3×3 卷积层不仅参数量更少，还可以在中间加入一次非线性激活函数。



```mermaid
flowchart TD
    n1["方案A："]
    n2["5×5 Conv ReLU"]
    n3["方案B："]
    n4["3×3 Conv ReLU 3×3 Conv ReLU"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



方案 B 具有更多非线性变换，能够表达更加复杂的特征关系。

这也是经典 VGG 网络大量堆叠 3×3 卷积核的设计依据。

### 八、CNN 如何逐层提取复杂特征？

现在我们将卷积核、特征图和感受野串联起来。

假设 CNN 需要识别一张猫的图片。

|  |
|---|
| 第一组卷积层 |
| 提取边缘、颜色、方向 |
| 第二组卷积层 |
| 组合线条、纹理、形状 |
| 第三组卷积层 |
| 组合局部部件特征 |
| 例如耳朵、眼睛、轮廓 |
| 更深层卷积 |
| 形成高层语义特征 |


这就是第一模块讲过的层次化特征学习。

每一层并不是独立观察原始图像，而是在上一层已经提取出的特征基础上，继续组合和提炼。

#### 8.1 为什么 CNN 越深，通道数通常越多？

常见 CNN 的特征维度变化：



```mermaid
flowchart TD
    n1["输入图像"]
    n2["224 × 224 × 3"]
    n3["112 × 112 × 64"]
    n4["56 × 56 × 128"]
    n5["28 × 28 × 256"]
    n6["14 × 14 × 512"]
    n7["7 × 7 × 512"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



观察两个趋势：



```mermaid
flowchart TD
    n1["空间尺寸：224 112 56 28 14 7"]
    n2["不断减小"]
    n3["通道数量： 3 64 128 256 512 512"]
    n4["逐渐增加"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



这是因为浅层主要处理大量局部像素信息，而深层需要表示更加丰富、复杂的特征类型。

可以概括为：

**空间分辨率逐渐降低，特征表示能力逐渐增强。**

### 九、Flatten、全连接层与全局平均池化

经过多层卷积之后，CNN 已经得到了高层特征。

但是如何将这些特征转换为最终的分类结果？

#### 9.1 Flatten：展平

假设最后一层输出：

```text
(Batch, 64, 7, 7)
```

将每个样本的全部特征展平：

$$
64\times7\times7=3136
$$



```mermaid
flowchart TD
    n1["64张7×7特征图"]
    n2["Flatten"]
    n3["3136维特征向量"]
    n4["Linear(3136, 10)"]
    n5["10个类别分数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



代码：

```python
X = torch.randn(32, 64, 7, 7)

X = torch.flatten(X, start_dim=1)

print(X.shape)
# torch.Size([32, 3136])
```

Flatten 不进行特征计算，也没有可训练参数，它只是改变张量形状。

#### 9.2 Global Average Pooling：全局平均池化

简称 GAP。

如果特征图较大，直接展平后连接全连接层，会产生很多参数。

因此另一种设计是：对每个通道的所有空间位置取平均值。



```mermaid
flowchart TD
    n1["特征图1 特征图2"]
    n2["1 2 3 2 4 6"]
    n3["4 5 6 2 4 6"]
    n4["7 8 9 2 4 6"]
    n5["GAP GAP"]
    n6["5 4"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



如果输入有 512 个通道：



```mermaid
flowchart TD
    n1["输入：(512, 7, 7)"]
    n2["全局平均池化"]
    n3["输出：(512, 1, 1)"]
    n4["Flatten"]
    n5["输出：(512,)"]
    n6["Linear(512, 10)"]
    n7["10个类别分数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



PyTorch 实现：

```python
pool = nn.AdaptiveAvgPool2d((1, 1))

X = torch.randn(32, 512, 7, 7)

Y = pool(X)

print(Y.shape)
# torch.Size([32, 512, 1, 1])
```

| 对比 | Flatten | Global Average Pooling |
|--------|--------|--------|
| 处理方式 | 保留全部空间位置 | 每个通道取平均 |
| 512×7×7 输入 | 25088维 | 512维 |
| 空间位置信息 | 保留 | 大幅压缩 |
| 后续全连接参数量 | 较大 | 较小 |

GAP 在 ResNet 等现代视觉网络的分类头中非常常见。

### 十、CNN 中常见的特殊卷积

掌握普通卷积之后，再认识三个常见的改进结构。

#### 10.1 1×1 卷积：通道信息融合

1×1 卷积只观察一个空间位置。

那么它有什么用？

假设该位置有四个通道：



```text
y = w1x1 + w2x2 + w3x3 + w4x4 + b
```

```mermaid
flowchart TD
    n1["同一个空间位置："]
    n2["通道1：x1"]
    n3["通道2：x2"]
    n4["通道3：x3"]
    n5["通道4：x4"]
    n6["1×1卷积"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



它对不同通道的特征进行加权组合。

因此，1×1 卷积本质上是在每个空间位置执行一个共享权重的全连接变换。



```mermaid
flowchart TD
    n1["输入：(256, 28, 28)"]
    n2["Conv2d(256, 64, 1)"]
    n3["输出：(64, 28, 28)"]
    n1 --> n2
    n2 --> n3
```



主要用途是调整通道数量、融合通道信息、降低后续计算成本。

#### 10.2 空洞卷积（Dilated Convolution）

普通卷积核连续观察相邻像素。

空洞卷积则在观察位置之间加入间隔。

```text
普通3×3卷积：          Dilation=2的3×3卷积：

● ● ●                  ● · ● · ●
● ● ●                  · · · · ·
● ● ●                  ● · ● · ●
                       · · · · ·
                       ● · ● · ●

覆盖3×3区域             覆盖5×5区域
9个权重                 仍然是9个权重
```

它能够在不增加卷积核权重数量的情况下扩大感受野。

常用于语义分割、时间序列建模等需要更大范围信息的任务。

#### 10.3 深度可分离卷积（Depthwise Separable Convolution）

普通卷积同时进行空间特征提取和通道融合。

深度可分离卷积将这两个操作拆开。



```mermaid
flowchart TD
    n1["普通卷积："]
    n2["空间特征提取 + 通道融合"]
    n3["一次完成"]
    n4["深度可分离卷积："]
    n5["Depthwise Conv"]
    n6["每个通道独立进行空间卷积"]
    n7["Pointwise Conv（1×1卷积）"]
    n8["融合不同通道的信息"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



例如输入有 64 个通道，输出有 128 个通道，使用 3×3 卷积核。

忽略偏置：



普通卷积：

64 × 128 × 3 × 3 = 73728

深度可分离卷积：

Depthwise：64 × 3 × 3 = 576

Pointwise：64 × 128 = 8192

总参数量：8768



参数量减少约 88%。

这是 MobileNet 等轻量化神经网络的重要设计。

### 十一、经典 CNN 网络的发展历程

学习经典网络不需要记住每一层的详细配置，重点理解它们分别推动了什么技术进步。

#### 11.1 LeNet：建立 CNN 基本结构

LeNet 是早期经典的卷积神经网络，主要用于手写数字识别。



```mermaid
flowchart TD
    n1["输入图像"]
    n2["卷积层"]
    n3["池化层"]
    n4["全连接层"]
    n5["分类结果"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



它建立了经典 CNN 的基本模式：

```text
卷积提取特征 → 下采样 → 分类
```

#### 11.2 AlexNet：让深度 CNN 真正取得突破

AlexNet 在 2012 年 ImageNet 图像识别竞赛中取得突破性成绩，推动了深度学习的发展。

主要特点：

| 技术 | 作用 |
|--------|--------|
| 更深、更宽的 CNN | 提高特征表达能力 |
| ReLU | 改善训练效率 |
| Dropout | 缓解全连接层过拟合 |
| GPU 训练 | 加速大规模神经网络训练 |
| 数据增强 | 提高模型泛化能力 |

AlexNet 证明了大规模数据、GPU 计算和深层神经网络结合起来，能够显著提升图像识别能力。

#### 11.3 VGG：通过小卷积核构建深层网络

VGG 的设计非常规整，大量使用 3×3 卷积和 2×2 最大池化。



```mermaid
flowchart TD
    n1["输入"]
    n2["[3×3 Conv] × 2"]
    n3["MaxPool"]
    n4["[3×3 Conv] × 3"]
    n5["更多卷积层"]
    n6["全连接分类"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



VGG 的核心贡献是展示了如何通过统一的小卷积核不断加深网络。

但是随着网络加深，训练困难和计算成本也逐渐突出。

#### 11.4 GoogLeNet：多尺度特征提取

不同大小的物体可能需要不同范围的特征。

GoogLeNet 提出了 Inception 模块，让多个不同尺寸的卷积并行提取特征。



```mermaid
flowchart TD
    n1["输入"]
    n2["┌ ┬ ┼ ┐"]
    n3["1×1卷积 3×3卷积 5×5卷积 池化"]
    n4["└ ┴ ┼ ┘"]
    n5["通道维度拼接"]
    n6["输出"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



实际模块还会使用 1×1 卷积进行通道降维，减少计算量。

核心思想是：**同时提取不同尺度的特征，再将这些特征进行融合。**

#### 11.5 ResNet：解决深层网络退化问题

上一模块已经学习了残差连接。

ResNet 将残差连接引入 CNN，使非常深的卷积神经网络能够更加有效地训练。

经典 BasicBlock 的简化结构：



```mermaid
flowchart TD
    n1["输入 x ┐"]
    n2["3×3 Conv"]
    n3["BatchNorm"]
    n4["ReLU"]
    n5["(+) ◀ ┘"]
    n6["输出"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



核心公式仍然是：

$$
y=x+F(x)
$$

经典 ResNet 通过不断堆叠残差模块，构造出 ResNet-18、ResNet-34、ResNet-50、ResNet-101 等不同深度的网络。

##### ResNet Bottleneck：瓶颈结构

ResNet-50 等网络使用的经典残差分支：



```mermaid
flowchart TD
    n1["输入：256通道"]
    n2["1×1 Conv：降低至64通道"]
    n3["3×3 Conv：提取空间特征"]
    n4["1×1 Conv：恢复至256通道"]
    n5["与跳跃分支相加"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



先降低通道数量，再进行计算成本较高的 3×3 卷积，最后恢复通道数量。

这样能够降低深层网络的计算成本。

##### 经典网络演进总结

| 网络 | 核心贡献 | 关键词 |
|--------|--------|--------|
| LeNet | 建立 CNN 基本结构 | 卷积＋下采样 |
| AlexNet | 推动大规模深度视觉模型发展 | ReLU、GPU |
| VGG | 通过小卷积核加深网络 | 3×3 卷积 |
| GoogLeNet | 多尺度特征融合 | Inception |
| ResNet | 改善深层网络优化 | 残差连接 |
| MobileNet | 降低模型参数与计算量 | 深度可分离卷积 |

```text
LeNet
  ↓ CNN基本架构
AlexNet
  ↓ 更大规模、更深的网络
VGG
  ↓ 规整的小卷积核堆叠
GoogLeNet
  ↓ 多尺度特征提取
ResNet
  ↓ 深层网络有效训练

另一条优化方向：
MobileNet → 降低计算量，适应资源受限设备
```

### 十二、使用 PyTorch 构建完整 CNN

现在我们将本模块的全部核心知识串联起来，构建一个用于 MNIST 手写数字识别的 CNN。

MNIST 图像大小为 28×28，只有一个灰度通道，需要识别数字 0～9，共十个类别。

#### 12.1 网络结构设计

```text
输入图像
(B, 1, 28, 28)
        ↓
Conv2d(1, 32, 3, padding=1)
(B, 32, 28, 28)
        ↓
BatchNorm + ReLU
(B, 32, 28, 28)
        ↓
MaxPool(2)
(B, 32, 14, 14)
        ↓
Conv2d(32, 64, 3, padding=1)
(B, 64, 14, 14)
        ↓
BatchNorm + ReLU
(B, 64, 14, 14)
        ↓
MaxPool(2)
(B, 64, 7, 7)
        ↓
Flatten
(B, 3136)
        ↓
Linear(3136, 128) + ReLU
(B, 128)
        ↓
Dropout
(B, 128)
        ↓
Linear(128, 10)
(B, 10)
        ↓
10个类别的Logits
```

#### 12.2 定义模型

```python
import torch
import torch.nn as nn

class CNN(nn.Module):

    def __init__(self):
        super().__init__()

        self.features = nn.Sequential(
            nn.Conv2d(1, 32, 3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(),
            nn.MaxPool2d(2),

            nn.Conv2d(32, 64, 3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(),
            nn.MaxPool2d(2)
        )

        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(64 * 7 * 7, 128),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(128, 10)
        )

    def forward(self, x):
        x = self.features(x)
        x = self.classifier(x)
        return x
```

观察这个模型，可以发现 CNN 通常分为两个主要部分：



```mermaid
flowchart TD
    n1["CNN"]
    n2["├ Feature Extractor（特征提取器）"]
    n3["卷积、归一化、激活、池化"]
    n4["└ Classifier（分类器）"]
    n5["展平、全连接、输出类别"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



前者负责提取图像特征，后者负责利用这些特征完成分类。

#### 12.3 验证模型维度

```python
model = CNN()

X = torch.randn(32, 1, 28, 28)

logits = model(X)

print(logits.shape)
# torch.Size([32, 10])

print(sum(p.numel() for p in model.parameters()))
# 421826
```

还可以逐层查看特征图的形状：

```python
x = X

for layer in model.features:
    x = layer(x)
    print(type(layer).__name__, x.shape)
```

这种方法对于学习神经网络结构非常实用。

#### 12.4 训练 CNN

上一模块已经详细讲过训练循环，因此这里只需要将原来的 MLP 替换为 CNN。

```python
from torchvision import datasets, transforms
from torch.utils.data import DataLoader

dataset = datasets.MNIST(
    root="./data",
    train=True,
    download=True,
    transform=transforms.ToTensor()
)

loader = DataLoader(
    dataset,
    batch_size=64,
    shuffle=True
)
```

定义优化器和损失函数：

```python
model = CNN()

loss_fn = nn.CrossEntropyLoss()

optimizer = torch.optim.Adam(
    model.parameters(),
    lr=0.001
)
```

训练代码：

```python
for epoch in range(5):

    model.train()

    for X, y in loader:

        optimizer.zero_grad()

        logits = model(X)

        loss = loss_fn(logits, y)

        loss.backward()

        optimizer.step()
```

整个训练机制与 MLP 完全一致。



```mermaid
flowchart TD
    n1["MLP："]
    n2["Linear ReLU Linear"]
    n3["CrossEntropy"]
    n4["Backward"]
    n5["Optimizer.step()"]
    n6["CNN："]
    n7["Conv ReLU Pool Linear"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



**神经网络架构改变的是前向传播的计算方式，而基本学习机制仍然是损失计算、反向传播与参数更新。**

### 十三、CNN 能够解决哪些任务？

CNN 并不仅仅用于图像分类。

| 任务 | 输入 | 输出 |
|--------|--------|--------|
| 图像分类 | 一张图像 | 整张图像的类别 |
| 目标检测 | 一张图像 | 物体类别和位置 |
| 语义分割 | 一张图像 | 每个像素的类别 |
| 实例分割 | 一张图像 | 每个独立物体的像素区域 |
| 图像去噪 | 含噪图像 | 去噪后的图像 |
| 时间序列分析 | 一维时间序列 | 分类或预测结果 |

它们之间的区别可以通过点阵图理解。

```text
图像分类：

输入图像 → CNN → 猫

目标检测：

┌───────────────────┐
│ ┌─────┐           │
│ │ 猫  │  ┌─────┐  │
│ └─────┘  │ 狗  │  │
│          └─────┘  │
└───────────────────┘

识别是什么，同时识别在哪里。

语义分割：

· · A A A · ·
· A A A A A ·
· · A A A · ·
· B B · B B ·
· B B · B B ·

为每个像素预测所属类别。

实例分割：

· · A A A · ·
· A A A A A ·
· · A A A · ·
· B B · C C ·
· B B · C C ·

进一步区分同一类别的不同物体。
```

#### CNN 不只能处理图像

对于一维数据，还可以使用 `Conv1d`。

例如，对网络 RTT、丢包率、接收功率等时间序列进行特征提取。

```text
原始时间序列：

时间 → t1  t2  t3  t4  t5  t6  t7

RTT    ●───●───●───●───●───●───●

       └───────┘
        卷积窗口

           ↓ 移动

           └───────┘
```

卷积核沿时间维度滑动，可以学习局部变化趋势、突变和短期波动等模式。

```python
# 32个样本，3种监测指标，100个时间点
X = torch.randn(32, 3, 100)

conv = nn.Conv1d(
    in_channels=3,
    out_channels=64,
    kernel_size=5,
    padding=2
)

Y = conv(X)

print(Y.shape)
# torch.Size([32, 64, 100])
```

| 卷积类型 | 输入形状 | 常见应用 |
|--------|--------|--------|
| Conv1d | \(N, C, L) | 信号、时间序列 |
| Conv2d | \(N, C, H, W) | 图像 |
| Conv3d | \(N, C, D, H, W) | 视频、三维医学图像 |

它们共享相同的核心思想：**沿具有局部结构的维度移动特征检测器。**

### 十四、重要面试知识点

| 面试问题 | 核心答案 |
|--------|--------|
| CNN 相比 MLP 有什么优势？ | 利用局部连接和权重共享提取空间特征，同时减少参数量 |
| 什么是卷积核？ | 在局部区域进行共享加权计算的可训练特征检测器 |
| 什么是特征图？ | 卷积核在不同位置产生的特征响应矩阵 |
| 卷积核如何学习？ | 根据任务损失进行反向传播，由优化器更新权重 |
| 什么是权重共享？ | 同一个卷积核在不同空间位置使用相同的参数 |
| Stride 有什么作用？ | 控制卷积核移动间隔和输出空间尺寸 |
| Padding 有什么作用？ | 控制输出尺寸并帮助处理边缘位置 |
| 多通道卷积如何计算？ | 分别计算各输入通道的卷积响应，再求和加偏置 |
| 如何计算卷积层参数量？ | 输出通道数×（输入通道数×卷积核面积＋偏置） |
| 池化的作用是什么？ | 压缩空间尺寸、汇总局部特征 |
| Max Pooling 与 Average Pooling 的区别？ | 保留最强响应与计算平均响应 |
| 什么是感受野？ | 一个输出位置能够受到原始输入多大区域的影响 |
| 为什么堆叠多个3×3卷积？ | 扩大感受野、减少参数并增加非线性表达能力 |
| 1×1卷积有什么作用？ | 融合通道信息、调整通道数量 |
| 什么是空洞卷积？ | 通过间隔采样扩大感受野 |
| 什么是深度可分离卷积？ | 将空间卷积与通道融合拆分，降低计算量 |
| ResNet 为什么能够训练更深的网络？ | 残差连接提供直接的信息和梯度传播路径 |
| GAP 与 Flatten 有什么区别？ | 全局平均汇总空间信息与保留全部空间特征 |

### 十五、本模块知识体系总结

```mermaid
flowchart TD
    n1["CNN 卷积神经网络"]
    n2["核心设计"]
    n1 --> n2
    n3["局部连接"]
    n2 --> n3
    n4["权重共享"]
    n2 --> n4
    n5["层次化特征提取"]
    n2 --> n5
    n6["卷积计算"]
    n1 --> n6
    n7["Kernel：特征检测器"]
    n6 --> n7
    n8["Stride：移动步长"]
    n6 --> n8
    n9["Padding：边缘填充"]
    n6 --> n9
    n10["Channel：特征通道"]
    n6 --> n10
    n11["Feature Map：特征响应"]
    n6 --> n11
    n12["特征处理"]
    n1 --> n12
    n13["ReLU：非线性"]
    n12 --> n13
    n14["BatchNorm：归一化"]
    n12 --> n14
    n15["Pooling：下采样"]
    n12 --> n15
    n16["Receptive Field：感受野"]
    n12 --> n16
    n17["分类输出"]
    n1 --> n17
    n18["Flatten"]
    n17 --> n18
    n19["Global Average Pooling"]
    n17 --> n19
    n20["Linear"]
    n17 --> n20
    n21["特殊卷积"]
    n1 --> n21
    n22["1×1卷积"]
    n21 --> n22
    n23["空洞卷积"]
    n21 --> n23
    n24["深度可分离卷积"]
    n21 --> n24
    n25["经典架构"]
    n1 --> n25
    n26["LeNet"]
    n25 --> n26
    n27["AlexNet"]
    n25 --> n27
    n28["VGG"]
    n25 --> n28
    n29["GoogLeNet"]
    n25 --> n29
    n30["ResNet"]
    n25 --> n30
    n31["MobileNet"]
    n25 --> n31
```

整个模块最需要掌握的三个公式：

**卷积输出尺寸：**

$$
H_{out}=\left\lfloor\frac{H_{in}+2P-K}{S}\right\rfloor+1
$$

**普通卷积层参数量（含偏置）：**

$$
Params=C_{out}(C_{in}K_hK_w+1)
$$

**残差连接：**

$$
y=x+F(x)
$$

最重要的三个思想是：**局部连接降低每个神经元的输入范围，权重共享让同一个特征检测器能够扫描全部位置，多层卷积将简单特征逐渐组合成复杂特征。**

#### 当前学习进度：4 / 7



第一模块  神经网络基础              ██████████ 完成 第二模块  神经网络训练原理          ██████████ 完成 第三模块  深层网络训练技术          ██████████ 完成 第四模块  CNN 卷积神经网络          ██████████ 完成 第五模块  RNN / LSTM / GRU         ░░░░░░░░░░ 第六模块  Attention / Transformer  ░░░░░░░░░░ 第七模块  预训练与迁移学习          ░░░░░░░░░░



**下一模块：RNN、LSTM 与 GRU--序列建模。**

CNN 擅长处理空间位置之间的关系，而 RNN 开始关注时间顺序和历史信息。

下一模块将沿着以下逻辑展开：



```mermaid
flowchart TD
    n1["普通神经网络没有持续的历史状态"]
    n2["RNN：引入隐藏状态，实现记忆"]
    n3["BPTT：沿时间维度反向传播"]
    n4["长期依赖与梯度消失"]
    n5["LSTM：使用遗忘门、输入门、输出门管理记忆"]
    n6["GRU：简化门控结构"]
    n7["循环计算的局限"]
    n8["引出 Attention 与 Transformer"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



这一模块非常重要，因为理解 RNN 和 LSTM 的设计及局限，才能真正理解 Transformer 为什么要放弃传统的循环结构，转而采用注意力机制。

2026/12/13 22:33:34 · gpt-6-2-thinking

## 5. RNN、LSTM 与 GRU：序列建模

上一模块学习了 CNN，它通过卷积核、局部连接和权重共享，充分利用数据的空间结构。

现在我们学习另一类数据：**具有时间顺序或上下文关系的序列数据。**

例如自然语言、语音、股票价格、网络流量、卫星链路 RTT 等。

这些数据有一个共同特点：当前信息的含义往往与之前的信息有关。

本模块按照以下逻辑展开：



```mermaid
flowchart TD
    n1["MLP：独立处理输入"]
    n2["如何利用之前的信息？"]
    n3["RNN：引入隐藏状态，传递历史信息"]
    n4["BPTT：沿时间维度进行反向传播"]
    n5["长期依赖、梯度消失"]
    n6["LSTM：引入记忆单元与门控机制"]
    n7["GRU：简化 LSTM 的门控结构"]
    n8["循环网络的串行计算与信息瓶颈"]
    n9["引出 Attention 与 Transformer"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



本模块最重要的是理解**隐藏状态、长期依赖和门控机制**。理解这三个概念，就基本理解了循环神经网络的发展过程。

### 一、为什么需要序列模型？

#### 1.1 什么是序列数据？

序列数据是按照一定顺序排列，并且不同位置之间存在关联的数据。

| 数据类型 | 序列元素 | 需要学习的关系 |
|--------|--------|--------|
| 自然语言 | 单词、Token | 上下文语义 |
| 语音 | 音频帧 | 发音与时间关系 |
| 股票价格 | 每日价格 | 历史变化趋势 |
| 网络监测 | RTT、丢包率 | 链路状态变化 |
| 视频 | 连续图像帧 | 物体运动关系 |

例如，下面两个 RTT 时间序列：

```text
序列 A：

RTT(ms)
200│                         ●
180│                    ●
160│               ●
140│          ●
120│     ●
100│●
   └────────────────────────────→ 时间

持续上升

序列 B：

RTT(ms)
200│●                        ●
180│    ╲                  ╱
160│     ●        ●       ●
140│       ╲    ╱   ╲   ╱
120│         ●        ●
100│
   └────────────────────────────→ 时间

反复波动
```

两个序列最后时刻的 RTT 都是 200ms，但是它们反映的链路变化规律完全不同。

如果只将最后一个时刻的数值交给模型，就会丢失大量信息。

因此，我们希望模型能够理解数据的历史变化过程。

#### 1.2 MLP、CNN 与 RNN 的区别

MLP 可以将多个历史时刻的数据拼接起来进行预测，CNN 也可以通过一维卷积提取时间特征。

RNN 则专门设计了一种能够持续传递历史信息的结构。

```text
MLP：

[x1, x2, x3, x4] → 全连接网络 → 预测

一次输入固定长度的全部特征

CNN：

x1  x2  x3  x4  x5  x6  x7
└────────┘
   卷积窗口

通过滑动窗口提取局部时间特征

RNN：

x1 → [计算] → 历史状态 h1
                   ↓
x2 ───────────→ [计算] → 历史状态 h2
                              ↓
x3 ──────────────────────→ [计算] → h3

逐步更新历史状态
```

RNN 最核心的设计就是：**当前时刻的计算不仅接收当前输入，还接收之前的计算结果。**

### 二、RNN：循环神经网络

RNN 全称 Recurrent Neural Network。

#### 2.1 RNN 的基本结构

首先回顾普通神经元：

$$
h=f(Wx+b)
$$

普通神经元只接收当前输入。

RNN 在此基础上增加一个输入：上一时刻的隐藏状态。

$$
\boxed{
h_t=\tanh(W_xx_t+W_hh_{t-1}+b)
}
$$

结构如下：

|  |
|---|
| RNN Cell |
| 加权求和 |
| + Tanh |
|  |
|  |
|  |


其中：

| 符号 | 含义 |
|--------|--------|
| $x_t$ | 当前时刻输入 |
| $h_{t-1}$ | 上一时刻隐藏状态 |
| $h_t$ | 当前时刻隐藏状态 |
| $W_x$ | 输入对应的权重矩阵 |
| $W_h$ | 历史状态对应的权重矩阵 |
| $b$ | 偏置 |

隐藏状态（Hidden State）可以理解为模型对已经读取的信息进行压缩后形成的特征表示。

#### 2.2 为什么叫循环神经网络？

RNN 的基本单元具有循环连接。



```mermaid
flowchart TD
    n1["┌ ┐"]
    n2["输入 xt [ RNN Cell ] ─┴ ht"]
    n1 --> n2
```



为了方便理解，可以沿时间维度将其展开。



```mermaid
flowchart TD
    n1["时间 t=1 t=2 t=3 t=4"]
    n2["输入 x1 x2 x3 x4"]
    n3["h0 [RNN] [RNN] [RNN] [RNN]"]
    n4["h1 h2 h3 h4"]
    n5["y1 y2 y3 y4"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这是同一个 RNN 单元在不同时间点被重复使用。

计算过程为：

$$
h_1=f(W_xx_1+W_hh_0+b)
$$

$$
h_2=f(W_xx_2+W_hh_1+b)
$$

$$
h_3=f(W_xx_3+W_hh_2+b)
$$

因此：



h1 包含 x1 的信息

h2 包含 x1、x2 的信息

h3 包含 x1、x2、x3 的信息

h4 包含此前整个序列的信息



随着序列不断输入，隐藏状态不断更新，形成对历史信息的动态表示。

#### 2.3 手动计算一次 RNN

假设我们有一个非常简单的 RNN：

$$
h_t=\tanh(0.5x_t+0.8h_{t-1})
$$

输入序列为：

```python
X = [1, 2, 1]
```

初始隐藏状态为 0。

第一次计算：

$$
h_1=\tanh(0.5\times1+0.8\times0)
\approx0.462
$$

第二次计算：

$$
h_2=\tanh(0.5\times2+0.8\times0.462)
\approx0.879
$$

第三次计算：

$$
h_3=\tanh(0.5\times1+0.8\times0.879)
\approx0.835
$$

观察结果：

| 时刻 | 当前输入 | 上一隐藏状态 | 当前隐藏状态 |
|--------|--------|--------|--------|
| t1 | 1 | 0 | 0.462 |
| t2 | 2 | 0.462 | 0.879 |
| t3 | 1 | 0.879 | 0.835 |

注意，第一次和第三次的输入都是 1，但是输出完全不同。

因为第三次计算已经包含之前的历史信息。



```mermaid
flowchart TD
    n1["相同的输入 x = 1"]
    n2["没有历史信息："]
    n3["1 RNN 0.462"]
    n4["存在历史信息："]
    n5["1 ┐"]
    n6["├ RNN 0.835"]
    n7["历史状态0.879 ┘"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



这就是 RNN 能够进行上下文建模的基本原因。

#### 2.4 使用 Python 手写 RNN

```python
import numpy as np

X = [1, 2, 1]

h = 0

for x in X:
    h = np.tanh(0.5 * x + 0.8 * h)
    print(round(h, 3))
```

输出：

```text
0.462
0.879
0.835
```

整个 RNN 最核心的计算，其实就是：

```python
h = f(x, h)
```

当前输入与历史状态共同决定新的历史状态。

### 三、RNN 中的权重共享与张量维度

#### 3.1 RNN 为什么能够处理不同长度的序列？

RNN 在不同时间点使用相同的参数。



```mermaid
flowchart TD
    n1["x1 x2 x3 x4"]
    n2["[RNN] [RNN] [RNN] [RNN]"]
    n3["Wx Wx Wx Wx"]
    n4["Wh Wh Wh Wh"]
    n5["所有时间步共享同一组权重"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



这与 CNN 的权重共享思想非常相似。

| 模型 | 权重共享方式 |
|--------|--------|
| CNN | 同一个卷积核在不同空间位置重复使用 |
| RNN | 同一个计算单元在不同时间位置重复使用 |

因此，处理长度为 10 和长度为 100 的序列，可以使用同一个 RNN 模型，模型参数数量不会随着序列长度增加。

#### 3.2 Input Size、Hidden Size、Sequence Length

这是阅读 RNN 代码时必须掌握的三个概念。

假设我们收集了某条链路连续 100 个时刻的数据，每个时刻包含三个指标：



RTT      丢包率      接收功率

t1            100       0.01        -30 t2            105       0.02        -31 t3            110       0.03        -32 ... t100          150       0.10        -35



那么：



Input Size      = 3 Sequence Length = 100 Hidden Size     = 64（人为设定）



| 参数 | 含义 |
|--------|--------|
| Input Size | 每个时间点有多少输入特征 |
| Sequence Length | 一个序列有多少时间点 |
| Hidden Size | 隐藏状态向量的维度 |
| Batch Size | 一次处理多少条序列 |
| Num Layers | 堆叠多少层 RNN |

在 PyTorch 中使用 `batch_first=True` 时：



```mermaid
flowchart TD
    n1["输入张量："]
    n2["(Batch Size, Sequence Length, Input Size)"]
    n3["例如：(32, 100, 3)"]
    n4["RNN"]
    n5["输出张量："]
    n6["(32, 100, 64)"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



每个时间点原本只有三个特征，经过 RNN 后，变成了包含历史信息的 64 维特征。

#### 3.3 PyTorch 中的 RNN

```python
import torch
import torch.nn as nn

rnn = nn.RNN(
    input_size=3,
    hidden_size=64,
    num_layers=1,
    batch_first=True
)

X = torch.randn(32, 100, 3)

output, h_n = rnn(X)

print(output.shape)
# torch.Size([32, 100, 64])

print(h_n.shape)
# torch.Size([1, 32, 64])
```

这里返回两个结果。



output：

[h1, h2, h3, ..., h100]

包含最后一层每个时间点的隐藏状态

h_n：

最后一个时间点的隐藏状态 包含每一层 RNN 的最终状态



对于这里的单层、单向 RNN：

```python
output[:, -1, :]
```

与：

```python
h_n[-1]
```

表示相同的最终隐藏状态。

#### 3.4 多层 RNN 是什么？

一个 RNN 层可以进行历史信息建模，多个 RNN 层则可以进一步组合序列特征。



```mermaid
flowchart TD
    n1["第二层 [RNN] [RNN] [RNN]"]
    n2["第一层 [RNN] [RNN] [RNN]"]
    n3["输入 x1 x2 x3"]
    n1 --> n2
    n2 --> n3
```



注意区分两个方向：



水平方向：时间维度，传递历史信息

垂直方向：网络深度，进行特征变换



一个 RNN 处理 100 个时间点，并不代表它是一个具有 100 层独立参数的网络。

### 四、RNN 如何训练：BPTT

RNN 与其他神经网络一样，通过损失函数、反向传播和优化器进行训练。

不过，它的计算图沿时间维度展开，因此反向传播也需要沿时间维度进行。

这称为 BPTT（Backpropagation Through Time），即通过时间反向传播。

#### 4.1 BPTT 的基本原理

假设使用 RNN 根据前四个时刻的数据预测第五个时刻的 RTT。



```mermaid
flowchart TD
    n1["前向传播："]
    n2["x1 x2 x3 x4"]
    n3["[RNN] [RNN] [RNN] [RNN]"]
    n4["预测值"]
    n5["Loss"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



计算损失之后，梯度需要沿时间维度从后向前传播。



反向传播：

[RNN] ◀─── [RNN] ◀─── [RNN] ◀─── [RNN] ◀── Loss

t1          t2          t3          t4



因为所有时间步共享同一组参数，所以来自不同时间步的梯度贡献会汇总到这些共享参数上，最终由优化器进行更新。

#### 4.2 为什么 RNN 容易出现梯度消失？

回顾第三模块，深层网络的梯度需要通过多个计算节点连续相乘。

RNN 虽然可能只有一层，但沿时间展开之后，相当于经过了大量连续计算。

假设梯度每经过一个时间步都会缩小为原来的 0.8 倍。

| 时间距离 | 剩余梯度比例 |
|--------|--------|
| 1 | 0.8 |
| 5 | 0.328 |
| 10 | 0.107 |
| 20 | 0.0115 |
| 50 | 0.000014 |
| 100 | 约 2×10⁻¹⁰ |

```text
梯度大小
 ↑
1.0│●
   │ ╲
0.8│  ●
   │    ●
0.4│       ●
   │          ●
0.0│─────────────●──●──●──●──●────
   └──────────────────────────────→ 时间距离

      近期信息                很早的信息
```

距离当前时刻越远的信息，就越难通过梯度影响模型学习。

这会导致 RNN 在学习长期依赖关系时遇到困难。

### 五、RNN 的核心局限：长期依赖问题

#### 5.1 什么是长期依赖？

假设有一句话：



我出生在中国，后来去了很多国家旅行， 在那里结识了许多朋友，也体验了不同的文化， 但我最熟悉的语言仍然是 ______。



正确预测最后的内容，需要利用很早之前出现的“中国”这一信息。



```mermaid
flowchart TD
    n1["我出生在中国 ... 很长一段内容 ... 最熟悉的语言是？"]
    n2["关键信息 当前预测"]
    n3["└ 长期依赖关系 ┘"]
    n1 --> n2
    n2 --> n3
```



普通 RNN 每次都将之前的状态与新的输入混合，再生成一个新的状态。



```mermaid
flowchart TD
    n1["早期信息"]
    n2["混合新信息"]
    n3["再次混合"]
    n4["..."]
    n5["很久之后的隐藏状态"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



随着处理的信息越来越多，早期信息可能逐渐被覆盖或者衰减。

#### 5.2 如何解决长期依赖问题？

我们希望 RNN 能够区分以下三类信息：



```mermaid
flowchart TD
    n1["值得长期记住的信息"]
    n2["持续保留"]
    n3["已经不重要的信息"]
    n4["主动遗忘"]
    n5["新出现的重要信息"]
    n6["写入记忆"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



普通 RNN 没有专门管理这些行为的结构。

于是，人们设计了 LSTM：通过独立的记忆单元以及门控机制，让模型自己学习什么信息应该记住、什么信息应该遗忘。

这就是 LSTM 的设计出发点。

### 六、LSTM：长短期记忆网络

LSTM（Long Short-Term Memory）是在 RNN 基础上发展出来的循环神经网络。

它最重要的改进有两个：

1. 增加独立的长期记忆状态 Cell State。
2. 使用门控机制控制信息的遗忘、写入和读取。

#### 6.1 LSTM 与 RNN 的结构区别

普通 RNN 只有一个隐藏状态 $h_t$。



```mermaid
flowchart TD
    n1["普通 RNN："]
    n2["h0 [RNN] h1 [RNN] h2"]
    n3["x1 x2"]
    n1 --> n2
    n2 --> n3
```



LSTM 同时维护两个状态：



```mermaid
flowchart TD
    n1["LSTM："]
    n2["长期记忆 C0 [LSTM] C1 [LSTM] C2"]
    n3["短期状态 h0 [LSTM] h1 [LSTM] h2"]
    n4["x1 x2"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



| 状态 | 名称 | 主要作用 |
|--------|--------|--------|
| $C_t$ | Cell State，细胞状态 | 保存和传递长期记忆 |
| $h_t$ | Hidden State，隐藏状态 | 表达当前时刻的输出特征 |

可以将 $C_t$ 理解为内部记忆，将 $h_t$ 理解为根据内部记忆生成的当前工作状态。

#### 6.2 LSTM 的完整内部结构

这是理解 LSTM 最重要的一张图。

```text
                 LSTM Cell

上一时刻长期记忆 C(t-1)
         │
         ↓
        (×) ─────────────→ (+) ───────→ Ct
         ↑                  ↑            │
         │                  │            ↓
      遗忘门               (×)          Tanh
        ft              ╱     ╲          │
                      输入门  候选记忆    ↓
                        it      C̃t      (×) ──→ ht
                         ↑       ↑       ↑
                         │       │     输出门 ot
                         │       │       │
         ┌───────────────┴───────┴───────┘
         │
     [ht-1, xt]
         ↑
上一隐藏状态 + 当前输入
```

虽然结构看起来比较复杂，但核心只有三个问题：



```mermaid
flowchart TD
    n1["过去的记忆还需要保留多少？"]
    n2["遗忘门"]
    n3["当前的信息需要写入多少？"]
    n4["输入门"]
    n5["当前需要从记忆中输出什么？"]
    n6["输出门"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



#### 6.3 什么是门控机制（Gate）？

门控机制本质上就是利用一个 0～1 之间的数值，控制信息通过的比例。

这也是为什么 LSTM 大量使用 Sigmoid 函数。

$$
\sigma(x)=\frac1{1+e^{-x}}
$$

假设某段信息的数值为 10：

| 门控数值 | 通过的信息 |
|--------|--------|
| 0 | 0 |
| 0.2 | 2 |
| 0.5 | 5 |
| 0.8 | 8 |
| 1 | 10 |

```text
信息 10 ───→ [ 门控 0.8 ] ───→ 信息 8
```

在实际 LSTM 中，门控通常是一个向量，每个元素控制对应维度的信息。

例如：

```python
memory = [10, 20, 30]
gate   = [0.9, 0.1, 0.5]

# 逐元素相乘
result = [9, 2, 15]
```

因此 LSTM 可以对不同类型的信息进行不同程度的保留或过滤。

**门控的本质就是一种可学习的信息流控制机制。**

#### 6.4 遗忘门（Forget Gate）

遗忘门负责决定上一时刻的长期记忆应该保留多少。

$$
\boxed{
f_t=\sigma(W_f[h_{t-1},x_t]+b_f)
}
$$

其中 $[h_{t-1},x_t]$ 表示将上一隐藏状态与当前输入进行拼接。



```mermaid
flowchart TD
    n1["上一时刻隐藏状态 ht-1 ┐"]
    n2["├ Linear Sigmoid ft"]
    n3["当前输入 xt ┘"]
    n4["上一时刻记忆 Ct-1 (×)"]
    n5["保留下来的记忆"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



例如：



旧记忆：

[0.8, 0.5, -0.9]

遗忘门：

[1.0, 0.0, 0.5]

相乘之后：

[0.8, 0.0, -0.45]



第一个信息完全保留，第二个信息被遗忘，第三个信息保留一半。

遗忘门的参数是通过训练自动学习的。

#### 6.5 输入门（Input Gate）

输入门负责决定当前新信息应该写入多少。

首先计算候选记忆：

$$
\tilde C_t=\tanh(W_c[h_{t-1},x_t]+b_c)
$$

它代表当前可能需要写入长期记忆的新内容。

然后计算输入门：

$$
i_t=\sigma(W_i[h_{t-1},x_t]+b_i)
$$

最后进行逐元素相乘：

$$
i_t\odot\tilde C_t
$$

|  |
|---|
|  |


例如：



候选记忆：[0.6, -0.4, 0.9]

输入门：  [0.8,  0.1, 0.0]

写入内容：[0.48, -0.04, 0.0]



这两个计算分别决定：

| 组件 | 负责什么 |
|--------|--------|
| 候选记忆 | 有什么新内容可以写入 |
| 输入门 | 每部分新内容应该写入多少 |

#### 6.6 更新长期记忆

现在已经获得两部分信息：



保留的旧记忆：

ft × Ct-1

需要写入的新记忆：

it × C̃t



将两者相加，就得到新的长期记忆。

$$
\boxed{
C_t=f_t\odot C_{t-1}+i_t\odot\tilde C_t
}
$$

这是整个 LSTM 最重要的公式。



```mermaid
flowchart TD
    n1["旧记忆 Ct-1"]
    n2["遗忘门 ft"]
    n3["保留旧信息 ┐"]
    n4["├ 相加 新记忆 Ct"]
    n5["写入新信息 ┘"]
    n6["输入门 it"]
    n7["候选记忆 C̃t"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



假设某个维度的旧记忆为 0.8：



旧记忆：    0.8 遗忘门：    0.9 候选记忆：  0.6 输入门：    0.5

新记忆：

0.9 × 0.8 + 0.5 × 0.6 = 0.72 + 0.30 = 1.02



这种结构使 LSTM 可以选择性地更新记忆，而不需要每次重新构造全部历史信息。

#### 6.7 输出门（Output Gate）

长期记忆已经更新，但当前时刻并不一定需要输出所有记忆内容。

因此引入输出门。

$$
o_t=\sigma(W_o[h_{t-1},x_t]+b_o)
$$

最终隐藏状态为：

$$
\boxed{
h_t=o_t\odot\tanh(C_t)
}
$$



```mermaid
flowchart TD
    n1["长期记忆 Ct"]
    n2["Tanh"]
    n3["(×) ◀ 输出门 ot"]
    n4["当前隐藏状态 ht"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



输出门决定当前时刻需要从内部记忆中提取哪些信息，形成当前的隐藏状态。

#### 6.8 将三个门串联起来

| 结构 | 核心功能 | 记忆方式 |
|--------|--------|--------|
| Forget Gate | 控制旧记忆的保留 | 忘什么 |
| Input Gate | 控制新记忆的写入 | 记什么 |
| Candidate Memory | 生成可能写入的新内容 | 新内容是什么 |
| Cell State | 保存长期记忆 | 记住了什么 |
| Output Gate | 控制当前隐藏状态的生成 | 读什么 |

例如，一个模型正在阅读以下内容：



小明今年25岁，出生在南京。 他今天早上吃了一碗面。 中午去了图书馆。 晚上有人问他出生在哪里？



LSTM 可以学习类似下面的信息管理方式：



**读取第一句**：记住年龄、出生地

**读取第二句**：写入当前事件，保留出生地

**读取第三句**：更新活动信息，保留出生地

**读取第四句**：通过当前隐藏状态提取出生地相关信息



这种选择性的信息管理能力，是 LSTM 相比普通 RNN 的主要改进。

### 七、LSTM 为什么能够缓解梯度消失？

这是理解 LSTM 设计原理的关键。

#### 7.1 普通 RNN 的信息传递

普通 RNN 的隐藏状态需要反复经过线性变换和 Tanh。



```mermaid
flowchart TD
    n1["h1 Linear + Tanh h2"]
    n2["Linear + Tanh h3"]
    n3["Linear + Tanh h4"]
    n4["..."]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



每次传递都可能改变原有的信息，也可能缩小反向传播的梯度。

#### 7.2 LSTM 的长期记忆通道

LSTM 增加了一条相对直接的记忆传递路径。



```mermaid
flowchart TD
    n1["记忆传递主干"]
    n2["C0 (×) (+) C1 (×) (+) C2"]
    n3["遗忘 写入 遗忘 写入"]
    n1 --> n2
    n2 --> n3
```



长期记忆不需要在每一步都经过完整的非线性变换，而是主要通过乘法和加法进行更新。

回顾公式：

$$
C_t=f_t\odot C_{t-1}+i_t\odot\tilde C_t
$$

仅观察这条直接记忆传递路径，局部梯度为：

$$
\frac{\partial C_t}{\partial C_{t-1}}=f_t
$$

当遗忘门接近 1 时，记忆和梯度都可以较好地保留下来。



```mermaid
flowchart TD
    n1["普通 RNN："]
    n2["1 0.5 0.25 0.125 0.0625"]
    n3["LSTM 的直接记忆路径（假设 ft=0.99）："]
    n4["1 0.99 0.9801 0.9703 0.9606"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
```



| 连续传播次数 | 每步乘0.5 | 每步乘0.99 |
|--------|--------|--------|
| 5 | 0.03125 | 0.951 |
| 10 | 0.000977 | 0.904 |
| 50 | 约8.88×10⁻¹⁶ | 0.605 |
| 100 | 约7.89×10⁻³¹ | 0.366 |

因此，LSTM 能够通过学习合适的遗忘门，让重要信息在较长的时间范围内传播。

这个思想与之前学习的残差连接具有一定的相似性：



ResNet：

x + F(x) 提供直接的跨层信息传播路径

LSTM：

ft × Ct-1 + 新记忆 提供受门控控制的跨时间记忆传播路径



一个主要改善网络深度方向的信息传播，另一个主要改善时间方向的信息传播。

### 八、GRU：门控循环单元

GRU（Gated Recurrent Unit）同样是为了解决普通 RNN 的长期依赖问题而设计的。

但是 LSTM 有三个门、两个状态，内部计算相对复杂。

GRU 希望使用更加简单的结构实现类似的记忆管理能力。

#### 8.1 GRU 如何简化 LSTM？



LSTM：

遗忘门 输入门 输出门 长期记忆 Ct 隐藏状态 ht

GRU：

更新门 重置门 隐藏状态 ht



GRU 不再单独维护 Cell State，而是将记忆与隐藏状态统一起来。

#### 8.2 更新门（Update Gate）

更新门负责控制：

- 需要保留多少旧状态。
- 需要采用多少新状态。

$$
z_t=\sigma(W_zx_t+U_zh_{t-1}+b_z)
$$

按照 PyTorch GRU 的门控约定，状态更新公式为：

$$
\boxed{
h_t=z_t\odot h_{t-1}+(1-z_t)\odot\tilde h_t
}
$$

其中 $\tilde h_t$ 为候选隐藏状态。



```mermaid
flowchart TD
    n1["旧隐藏状态 ht-1 × zt ┐"]
    n2["├ 相加 ht"]
    n3["候选新状态 h̃t × (1-zt) ┘"]
    n1 --> n2
    n2 --> n3
```



例如：



旧状态：0.8 新状态：0.2

更新门：0.9

**最终状态**：0.9 × 0.8 + 0.1 × 0.2 = 0.74



更新门越接近 1，就越倾向于保留旧状态。

更新门越接近 0，就越倾向于采用新状态。

它将 LSTM 中遗忘旧信息与写入新信息的部分功能合并在一起。

#### 8.3 重置门（Reset Gate）

重置门负责决定生成候选新状态时，应该参考多少历史信息。

$$
r_t=\sigma(W_rx_t+U_rh_{t-1}+b_r)
$$

采用一种经典 GRU 表达形式，候选状态为：

$$
\tilde h_t=
\tanh(W_hx_t+U_h(r_t\odot h_{t-1})+b_h)
$$



```mermaid
flowchart TD
    n1["上一隐藏状态"]
    n2["重置门 rt"]
    n3["筛选历史信息 ┐"]
    n4["├ Linear + Tanh"]
    n5["当前输入 xt ┘"]
    n6["候选新状态"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



重置门接近 0 时，生成候选状态的过程就可以较少依赖过去的信息。

例如，网络从正常运行突然切换至故障状态，模型可能需要更多地关注当前异常，而不是继续沿用之前的正常运行模式。

#### 8.4 GRU 的完整思想

|  |
|---|
|  |
|  |


GRU 的优势就是通过更少的门控结构，完成历史信息的筛选与更新。

### 九、RNN、LSTM、GRU 的区别

这是整个模块最重要的对比。

| 对比 | RNN | LSTM | GRU |
|--------|--------|--------|--------|
| 隐藏状态 | 有 | 有 | 有 |
| 独立长期记忆 | 无 | 有 | 无 |
| 门控机制 | 无 | 三个门 | 两个门 |
| 长期依赖能力 | 较弱 | 较强 | 较强 |
| 参数数量 | 少 | 多 | 居中 |
| 单步计算成本 | 低 | 较高 | 居中 |
| 结构复杂度 | 简单 | 较复杂 | 相对简单 |

#### 9.1 参数量对比

设输入维度为 $D$，隐藏状态维度为 $H$。

忽略偏置：

$$
Params_{RNN}=DH+H^2
$$

$$
Params_{LSTM}=4(DH+H^2)
$$

$$
Params_{GRU}=3(DH+H^2)
$$

为什么 LSTM 是四倍，而不是三倍？

因为除了三个门，还需要额外计算候选记忆。



RNN：

隐藏状态变换 × 1

LSTM：

遗忘门   × 1 输入门   × 1 输出门   × 1 候选记忆 × 1

GRU：

更新门   × 1 重置门   × 1 候选状态 × 1



假设输入维度为 32，隐藏维度为 64：

单层、单向网络的权重数量，不含偏置。

因此 GRU 通常比相同隐藏维度的 LSTM 更轻量。

在时间序列预测任务中，可以优先使用 GRU 或 LSTM 建立基线，再根据实际预测精度、推理时延和计算成本进行选择。

### 十、序列模型的几种输入输出方式

RNN、LSTM 和 GRU 并不只能预测下一个时间点，它们可以根据任务设计不同的输入输出结构。

#### 10.1 Many-to-One：多对一

输入整个序列，输出一个结果。



```mermaid
flowchart TD
    n1["x1 x2 x3 x4"]
    n2["[RNN] ─ [RNN] ─ [RNN] ─ [RNN]"]
    n3["预测值"]
    n1 --> n2
    n2 --> n3
```



典型应用：文本情感分类、链路状态分类、下一时刻 RTT 预测。

例如：



```mermaid
flowchart TD
    n1["过去100个时间点的RTT"]
    n2["LSTM"]
    n3["预测下一个时间点的RTT"]
    n1 --> n2
    n2 --> n3
```



#### 10.2 Many-to-Many：多对多

每个输入时间点都产生一个输出。



```mermaid
flowchart TD
    n1["x1 x2 x3 x4"]
    n2["[RNN] [RNN] [RNN] [RNN]"]
    n3["y1 y2 y3 y4"]
    n1 --> n2
    n2 --> n3
```



典型应用：序列标注、逐时间点异常检测、词性标注。

例如：



输入： 我     喜欢    南京

输出： 代词   动词    名词



#### 10.3 One-to-Many：一对多

输入一个信息，连续生成多个输出。



```mermaid
flowchart TD
    n1["输入特征"]
    n2["[RNN] [RNN] [RNN]"]
    n3["y1 y2 y3"]
    n1 --> n2
    n2 --> n3
```



典型应用：早期图像描述生成模型。

#### 10.4 Seq2Seq：序列到序列

输入与输出都是序列，而且长度可以不同。

这是早期机器翻译系统的重要架构。



```mermaid
flowchart TD
    n1["输入序列："]
    n2["我 爱 中国"]
    n3["[RNN] [RNN] [RNN]"]
    n4["上下文向量"]
    n5["I love China"]
    n6["Encoder Decoder"]
    n7["编码器 解码器"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



Encoder 将输入序列编码为内部表示，Decoder 根据这个表示逐步生成输出序列。

下一模块学习 Transformer 时，Encoder 和 Decoder 仍然是非常重要的两个概念。

### 十一、单向 RNN 与双向 RNN

#### 11.1 单向 RNN

普通 RNN 从前往后读取序列。

```text
x1 ─────→ x2 ─────→ x3 ─────→ x4
```

当前时刻只能直接利用当前和之前的信息。

这适合实时预测任务。

#### 11.2 双向 RNN（Bidirectional RNN）

双向 RNN 同时从两个方向处理序列。



```mermaid
flowchart TD
    n1["正向："]
    n2["h1 h2 h3 h4"]
    n3["x1 x2 x3 x4"]
    n4["h1' ◀ h2' ◀ h3' ◀ h4'"]
    n5["反向："]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



最终将两个方向的隐藏状态拼接起来。

$$
h_t=[\overrightarrow h_t;\overleftarrow h_t]
$$

例如在文本理解中：



我昨天去银行办理存款业务。



理解“银行”这个词时，后面的“存款业务”同样能够提供有用的语义信息。

因此双向模型适合能够提前获得完整输入的任务。

```python
lstm = nn.LSTM(
    input_size=32,
    hidden_size=64,
    batch_first=True,
    bidirectional=True
)
```

输入和输出形状：



```mermaid
flowchart TD
    n1["输入：(32, 100, 32)"]
    n2["双向 LSTM"]
    n3["正向状态：(32, 100, 64)"]
    n4["反向状态：(32, 100, 64)"]
    n5["拼接"]
    n6["输出：(32, 100, 128)"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
```



如果任务是实时预测未来 RTT，可以使用双向模型处理已经完整获得的历史窗口，但不能将预测时尚未发生的未来数据作为输入。

### 十二、使用 PyTorch 实现 RNN、LSTM 与 GRU

三种模型在 PyTorch 中的接口非常相似。

#### 12.1 RNN

```python
import torch
import torch.nn as nn

X = torch.randn(32, 100, 3)

rnn = nn.RNN(
    input_size=3,
    hidden_size=64,
    batch_first=True
)

output, h_n = rnn(X)
```

#### 12.2 LSTM

```python
lstm = nn.LSTM(
    input_size=3,
    hidden_size=64,
    batch_first=True
)

output, (h_n, c_n) = lstm(X)
```

LSTM 额外返回最终长期记忆状态 `c_n`。

#### 12.3 GRU

```python
gru = nn.GRU(
    input_size=3,
    hidden_size=64,
    batch_first=True
)

output, h_n = gru(X)
```

##### 返回结果对比

| 模型 | 返回结果 |
|--------|--------|
| RNN | `output, h_n` |
| LSTM | `output, (h_n, c_n)` |
| GRU | `output, h_n` |

对于上述单层、单向网络：



output：(32, 100, 64)

h_n：   (1, 32, 64)

c_n：   (1, 32, 64)  仅LSTM存在



其中隐藏状态的第一个维度表示网络层数与方向数的乘积。

### 十三、完整案例：使用 LSTM 进行时间序列预测

结合你熟悉的 RTT 预测任务，我们搭建一个使用历史数据预测未来数值的简单模型。

#### 13.1 如何构造训练数据？

假设我们收集了一段 RTT 序列：

```python
data = [100, 105, 110, 108, 115, 120, 125]
```

使用过去三个时间点预测下一个时间点。



```mermaid
flowchart TD
    n1["第1个样本："]
    n2["[100, 105, 110] 108"]
    n3["第2个样本："]
    n4["[105, 110, 108] 115"]
    n5["第3个样本："]
    n6["[110, 108, 115] 120"]
    n7["第4个样本："]
    n8["[108, 115, 120] 125"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



这种构造方式称为滑动窗口（Sliding Window）。

```python
def create_dataset(data, window):
    X, y = [], []

    for i in range(len(data) - window):
        X.append(data[i:i + window])
        y.append(data[i + window])

    return X, y
```

这里的 `window` 就是每条输入序列的长度。

#### 13.2 定义 LSTM 预测网络

假设每个时间点包含 RTT、丢包率、抖动三个特征，使用过去 20 个时间点预测下一个 RTT。



```mermaid
flowchart TD
    n1["输入"]
    n2["(Batch, 20, 3)"]
    n3["LSTM(3, 64)"]
    n4["(Batch, 20, 64)"]
    n5["取最后一个时间步"]
    n6["(Batch, 64)"]
    n7["Linear(64, 1)"]
    n8["预测下一个RTT"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
```



代码：

```python
import torch
import torch.nn as nn

class RTTPredictor(nn.Module):

    def __init__(self):
        super().__init__()

        self.lstm = nn.LSTM(
            input_size=3,
            hidden_size=64,
            num_layers=2,
            batch_first=True
        )

        self.fc = nn.Linear(64, 1)

    def forward(self, x):

        output, (h_n, c_n) = self.lstm(x)

        last_hidden = output[:, -1, :]

        return self.fc(last_hidden)
```

验证模型维度：

```python
model = RTTPredictor()

X = torch.randn(32, 20, 3)

pred = model(X)

print(pred.shape)
# torch.Size([32, 1])
```

#### 13.3 如何训练？

训练方式仍然与之前的 MLP、CNN 一致。

```python
loss_fn = nn.MSELoss()

optimizer = torch.optim.Adam(
    model.parameters(),
    lr=0.001
)

for epoch in range(100):

    model.train()

    for X, y in loader:

        optimizer.zero_grad()

        pred = model(X)

        loss = loss_fn(pred, y.reshape(-1, 1))

        loss.backward()

        torch.nn.utils.clip_grad_norm_(
            model.parameters(), 1.0
        )

        optimizer.step()
```

这里的 `loader` 需要提供已经构造好的历史窗口与对应 RTT 标签。

#### 13.4 时间序列预测中的重要概念

| 概念 | 含义 |
|--------|--------|
| Lookback Window | 使用多少历史时间点 |
| Forecast Horizon | 预测未来多远 |
| Sampling Interval | 相邻数据点的时间间隔 |
| One-step Forecast | 预测下一个时间点 |
| Multi-step Forecast | 预测未来多个时间点 |

多步预测主要有两种方式。



```mermaid
flowchart TD
    n1["方式一：递归预测"]
    n2["历史数据 预测 t+1"]
    n3["将 t+1 的预测结果加入输入"]
    n4["预测 t+2"]
    n5["预测 t+3"]
    n6["方式二：直接多步预测"]
    n7["历史数据"]
    n8["LSTM"]
    n9["Linear(64, 3)"]
    n10["[t+1, t+2, t+3]"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```



递归预测可以灵活扩展预测长度，但预测错误可能逐步累积。

直接多步预测一次产生多个未来数值，可以避免将前一步的预测误差直接作为下一步输入。

对于时间序列实验，还需要按照时间划分训练集、验证集和测试集，并确保特征只使用预测时已经获得的信息。

### 十四、为什么有了 LSTM，还需要 Transformer？

LSTM 和 GRU 改善了普通 RNN 的长期依赖问题，但它们仍然保留了 RNN 的循环结构。

这个结构存在三个重要局限。

#### 14.1 问题一：串行计算

RNN 必须先计算前一个隐藏状态，才能计算下一个隐藏状态。



```mermaid
flowchart TD
    n1["h1 h2 h3 h4 h5"]
    n2["必须等待前一步完成"]
    n1 --> n2
```



即使使用 GPU，时间步之间仍然存在计算依赖。

如果序列长度为 1000，就需要经过较长的串行计算路径。

我们希望能够让多个位置同时进行计算，从而更充分地利用 GPU 并行能力。

#### 14.2 问题二：历史信息压缩瓶颈

假设一个 RNN 的 Hidden Size 为 256。

无论输入序列是 10 个 Token，还是 1000 个 Token，传递给下一时刻的隐藏状态始终只有 256 维。



```mermaid
flowchart TD
    n1["10个Token 256维隐藏状态"]
    n2["100个Token 256维隐藏状态"]
    n3["1000个Token 256维隐藏状态"]
    n1 --> n2
    n2 --> n3
```



对于基础 Seq2Seq 模型，Encoder 甚至需要将整个输入序列压缩到固定大小的上下文向量，再交给 Decoder。

当输入很长时，固定维度的表示可能难以保留所有需要的信息。

#### 14.3 问题三：远距离信息传递路径过长

假设第 100 个 Token 需要利用第 1 个 Token 的信息。

RNN 中的信息传播路径：



```mermaid
flowchart TD
    n1["第1个Token"]
    n2["第2个Token"]
    n3["第3个Token"]
    n4["..."]
    n5["第100个Token"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
```



那么，能不能让第 100 个 Token 直接寻找与自己相关的历史信息？



```mermaid
flowchart TD
    n1["Token 1 ┐"]
    n2["Token 2 ┐"]
    n3["Token 3 ┐"]
    n4["..."]
    n5["Token 99 ┐"]
    n6["Token 100"]
    n7["直接访问相关位置的信息"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



这个想法就是 Attention（注意力机制）的重要出发点。

#### 14.4 从循环记忆到注意力机制



RNN：

将历史信息不断压缩到隐藏状态中 当前时刻读取上一时刻的状态

LSTM：

增加长期记忆和门控机制 选择性保留重要的历史信息

Attention：

保留多个位置的特征表示 当前元素根据相关程度直接提取其他位置的信息

Transformer：

以注意力机制作为序列信息交互的核心 不再依赖传统RNN的循环计算结构



注意力机制最初也可以与 RNN、LSTM 结合使用，后来 Transformer 进一步用注意力取代循环结构。

这是一条非常重要的技术发展路线。

### 十五、本模块重点面试问题

**1. RNN 相比普通神经网络有什么区别？**

RNN 引入了循环连接和隐藏状态，使当前时刻的输出不仅依赖当前输入，还依赖历史状态。同时，RNN 在不同时间步共享参数，因此能够处理不同长度的序列。

**2. RNN 为什么容易出现梯度消失？**

RNN 通过 BPTT 沿时间维度传播梯度。梯度需要连续乘上循环权重及激活函数的导数，当这些变换持续缩小梯度时，早期时间步就难以得到有效的训练信号。

**3. LSTM 的三个门分别有什么作用？**

遗忘门控制历史记忆的保留程度，输入门控制新信息的写入程度，输出门控制当前隐藏状态如何利用长期记忆。

**4. LSTM 为什么能够缓解梯度消失？**

LSTM 引入了独立的 Cell State，并采用加法更新与门控机制构造直接记忆传递路径。当遗忘门接近 1 时，长期记忆及其梯度能够较稳定地跨时间传播。

**5. LSTM 与 GRU 有什么区别？**

LSTM 具有遗忘门、输入门和输出门，并独立维护长期记忆与隐藏状态。GRU 使用更新门和重置门，将记忆状态统一到隐藏状态中，因此结构更简单、参数更少。

**6. 为什么 Transformer 相比 RNN 更适合长序列建模？**

RNN 存在时间步之间的串行依赖，远距离信息需要经过多个中间状态传播。Transformer 通过自注意力机制直接建立不同位置之间的关系，并允许训练时并行计算多个位置的表示，从而改善长距离依赖建模与计算效率。

### 十六、本模块知识体系总结

```text
序列建模 Sequence Modeling
│
├── RNN
│   ├── Hidden State 隐藏状态
│   ├── 时间维度权重共享
│   ├── BPTT
│   └── 长期依赖问题
│
├── LSTM
│   ├── Cell State 长期记忆
│   ├── Forget Gate 遗忘门
│   ├── Input Gate 输入门
│   ├── Output Gate 输出门
│   └── 选择性记忆更新
│
├── GRU
│   ├── Update Gate 更新门
│   ├── Reset Gate 重置门
│   └── 简化记忆结构
│
├── 序列建模方式
│   ├── Many-to-One
│   ├── Many-to-Many
│   ├── Seq2Seq
│   └── 双向循环网络
│
└── 循环结构的局限
    ├── 串行计算
    ├── 历史信息压缩
    └── 长距离传播路径
            ↓
         Attention
```

最重要的三个公式：

**RNN：历史状态与当前输入相结合。**

$$
h_t=\tanh(W_xx_t+W_hh_{t-1}+b)
$$

**LSTM：保留旧记忆，写入新记忆。**

$$
C_t=f_t\odot C_{t-1}+i_t\odot\tilde C_t
$$

**GRU：通过更新门融合新旧状态。**

$$
h_t=z_t\odot h_{t-1}+(1-z_t)\odot\tilde h_t
$$

| 模型 | 一句话理解 |
|--------|--------|
| MLP | 通过多层非线性变换学习特征 |
| CNN | 通过共享卷积核提取局部空间特征 |
| RNN | 通过隐藏状态传递历史信息 |
| LSTM | 通过门控机制管理长期记忆 |
| GRU | 通过更简单的门控结构更新记忆 |
| Transformer | 通过注意力直接建立不同位置之间的关系 |



第一模块  神经网络基础              ██████████ 完成 第二模块  神经网络训练原理          ██████████ 完成 第三模块  深层网络训练技术          ██████████ 完成 第四模块  CNN 卷积神经网络          ██████████ 完成 第五模块  RNN / LSTM / GRU         ██████████ 完成 第六模块  Attention / Transformer  ░░░░░░░░░░ 第七模块  预训练与迁移学习          ░░░░░░░░░░



#### 下一模块：Attention 与 Transformer

这是整个深度学习课程中，对于 AI Agent 和大语言模型方向最重要的模块。

我们将按照以下顺序学习：

```text
Seq2Seq 的信息瓶颈
        ↓
Attention 注意力机制
        ↓
Query、Key、Value 为什么这样设计？
        ↓
Scaled Dot-Product Attention
        ↓
Self-Attention 自注意力
        ↓
Multi-Head Attention 多头注意力
        ↓
位置编码
        ↓
Mask 掩码机制
        ↓
Transformer Block
（Attention + FFN + Norm + Residual）
        ↓
Encoder 与 Decoder
        ↓
Encoder-only、Decoder-only、Encoder-Decoder
        ↓
理解 BERT、GPT、T5 的架构基础
```

下一模块会着重使用矩阵图、点图和框线图，把 QKV 如何计算、注意力权重如何产生、Token 之间如何交换信息，以及整个 Transformer 的数据流动过程讲明白。

2026/12/13 22:41:20 · gpt-6-2-thinking

> **已搜索 1 个网站**
>
>
>
> 思考了 6s

## 6. Attention 与 Transformer（衔接篇）

我看了一下你已经学习过的[hot100.xyz](https://hot100.xyz/library/transformer-rag-engineering/index.html?utm_source=chatgpt.com)，其中已经系统覆盖了 QKV、多头注意力、Mask、位置编码、FFN、残差连接、Encoder-Decoder，以及向现代大语言模型的发展。[[从 Transformer 到 RAG 与 Agent 工程](https://hot100.xyz/library/transformer-rag-engineering/index.html?utm_source=chatgpt.com)]

因此，本模块不再重复详细计算，而是重点将前五个模块的深度学习知识与 Transformer 串联起来，建立完整的架构演进逻辑。

### 一、从 RNN 到 Transformer 的演进

前面学习的各种神经网络，本质上都在解决如何提取特征、如何传递信息的问题。

```text
MLP
 │ 全连接：所有输入进行加权组合
 │
 ↓
CNN
 │ 局部连接：提取空间特征
 │ 权重共享：减少参数数量
 │
 ↓
RNN
 │ 循环连接：传递历史信息
 │ 隐藏状态：建立序列关系
 │
 ↓
LSTM / GRU
 │ 门控机制：选择性保留历史信息
 │ 改善长期依赖与梯度消失
 │
 ↓
Attention
 │ 直接访问其他位置的信息
 │ 根据相关程度分配权重
 │
 ↓
Transformer
   使用注意力替代传统循环结构
   实现序列内部的信息交互
```

这几种架构并不是简单的替代关系，而是针对不同类型的数据结构设计了不同的信息交互方式。

| 网络 | 信息交互方式 |
|--------|--------|
| MLP | 全连接 |
| CNN | 局部窗口 |
| RNN | 相邻时间步传递 |
| LSTM | 受门控控制的历史状态传递 |
| Transformer | 基于内容相关性的注意力交互 |

### 二、Attention 本质上改变了什么？

RNN 的信息交互是沿时间顺序进行的。

```text
RNN：

● ───→ ● ───→ ● ───→ ● ───→ ●

第5个位置需要通过中间状态获得第1个位置的信息。
```

Self-Attention 则允许不同位置直接建立联系。

```text
Self-Attention：

● ──────────────────────────┐
● ────────────────────┐     │
● ───────────────┐    │     │
● ─────────┐     │    │     │
           ↓     ↓    ↓     ↓
          [ 根据相关性加权汇总 ]
                    ↓
                    ●

当前位置直接提取其他位置的信息。
```

这种改变带来了三个重要优势：

- 缩短远距离信息之间的传播路径。
- 训练时能够并行计算多个位置的表示。
- 根据当前输入动态确定信息交互权重。

其中最重要的是第三点。

CNN 学习的是一组训练完成后相对固定的卷积核，而 Attention 会根据不同输入动态计算注意力权重。

### 三、QKV 与之前学习的神经网络有什么关系？

Q、K、V 实际上都是通过全连接层对输入特征进行变换得到的。

$$
Q=XW_Q
$$

$$
K=XW_K
$$

$$
V=XW_V
$$

|  |  |
|---|---|
|  |  |


完整公式：

$$
Attention(Q,K,V)=
Softmax\left(\frac{QK^T}{\sqrt{d_k}}\right)V
$$

这里几乎所有基础操作都已经学过。

| 操作 | 对应之前的知识 |
|--------|--------|
| 生成 Q、K、V | 全连接层、矩阵乘法 |
| $QK^T$ | 向量点积、相似性计算 |
| 除以 $\sqrt{d_k}$ | 控制数值尺度，避免 Softmax 过度饱和 |
| Softmax | 将分数转换为权重分布 |
| 权重乘以 V | 加权求和 |
| 学习投影矩阵 | 反向传播与梯度下降 |

**Attention 并不是一种全新的学习机制，而是将我们已经学过的数学运算和神经网络组件进行重新组合。**

### 四、Transformer 如何复用前面学过的技术？

Transformer Block 中，除了 Attention，其他核心组件基本都已经学过。

下面以常见的 Pre-Norm Transformer Block 为例：



```mermaid
flowchart TD
    n1["输入 X"]
    n2["├ ┐"]
    n3["LayerNorm"]
    n4["Multi-Head Attention"]
    n5["(+) ◀ ┘"]
    n6["FFN 前馈神经网络"]
    n7["输出 X'"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
```



| Transformer 组件 | 对应的基础知识 | 主要作用 |
|--------|--------|--------|
| Embedding | 可训练权重矩阵 | 将离散 Token 转换为向量 |
| Attention | 矩阵乘法、Softmax | 实现 Token 之间的信息交互 |
| FFN | MLP 多层感知机 | 对每个 Token 的特征进行非线性变换 |
| LayerNorm | 第三模块归一化 | 稳定中间特征尺度 |
| Residual | 第三模块残差连接 | 改善信息与梯度传播 |
| Dropout | 第三模块正则化 | 改善泛化能力 |
| GELU、SiLU | 第一模块激活函数 | 增强非线性表达能力 |
| AdamW | 第二模块优化器 | 更新模型参数 |
| Warmup | 第三模块学习率调度 | 改善训练稳定性 |

#### Attention 与 FFN 的分工

这是理解 Transformer 架构非常重要的一点。



```mermaid
flowchart TD
    n1["Attention：Token 之间的信息交互"]
    n2["Token1 ┐"]
    n3["Token2 ┼ 更新Token4的表示"]
    n4["Token3 ┘"]
    n5["FFN：Token 内部的特征变换"]
    n6["Token1 MLP 新Token1"]
    n7["Token2 MLP 新Token2"]
    n8["Token3 MLP 新Token3"]
    n9["Token4 MLP 新Token4"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
```



Attention 负责不同 Token 之间交换信息，FFN 负责对每个 Token 的特征进行进一步加工。

多个 Transformer Block 不断重复这一过程，就能够逐渐形成复杂的上下文表示。

### 五、不同神经网络架构的核心区别

假设输入序列包含五个元素。

```text
MLP：全局固定权重连接

● ● ● ● ●
 ╲╲│╱╱
   ●

CNN：局部共享权重连接

● ● ● ● ●
└───┘
  ↓
  ●

RNN：历史状态传递

● → ● → ● → ● → ●

Transformer：动态注意力连接

● ──────────────┐
● ────────┐     │
● ────┐   │     │
● ─┐  │   │     │
   ↓  ↓   ↓     ↓
        ●
```

| 对比 | MLP | CNN | RNN/LSTM | Transformer |
|--------|--------|--------|--------|--------|
| 局部特征提取 | 一般 | 强 | 可以 | 可以 |
| 序列建模 | 固定窗口 | 局部序列 | 循环状态 | 注意力 |
| 长距离依赖 | 可以直接连接 | 依赖感受野 | 较困难 | 直接建立联系 |
| 训练并行能力 | 强 | 强 | 时间维度受限 | 强 |
| 信息交互权重 | 固定 | 固定 | 状态相关 | 输入相关 |
| 典型应用 | 表格数据 | 图像、信号 | 时间序列 | 文本、多模态 |

Transformer 的主要代价是标准全局自注意力需要计算所有 Token 之间的相关性。

如果序列长度为 $N$，注意力矩阵就是：

$$
QK^T\in\mathbb{R}^{N\times N}
$$

| Token 数量 | 单个注意力头的分数数量 |
|--------|--------|
| 100 | 10,000 |
| 1,000 | 1,000,000 |
| 10,000 | 100,000,000 |

因此标准全局注意力关于序列长度的计算复杂度是平方级的。这也是后来出现 FlashAttention、滑动窗口注意力、稀疏注意力等优化技术的原因。

### 六、从 Transformer 到大语言模型

Transformer 本身是一种神经网络架构，通过不同的架构组织方式和训练目标，可以构建不同类型的模型。

|  |  |
|---|---|
|  |  |
|  |  |


结合你已经学习过的 RAG 与 Agent 工程，可以进一步建立如下认识：



```mermaid
flowchart TD
    n1["Transformer 基础架构"]
    n2["├ Embedding Model"]
    n3["学习文本的语义向量表示"]
    n4["├ Reranker Model"]
    n5["判断 Query 与 Document 的相关性"]
    n6["└ Large Language Model"]
    n7["根据上下文生成后续 Token"]
    n8["├ RAG：引入外部知识"]
    n9["├ Agent：引入工具与任务执行"]
    n10["└ Fine-tuning：调整模型参数"]
    n1 --> n2
    n2 --> n3
    n3 --> n4
    n4 --> n5
    n5 --> n6
    n6 --> n7
    n7 --> n8
    n8 --> n9
    n9 --> n10
```



这些模型或系统虽然承担不同任务，但很多都建立在相似的深度学习基础之上。

真正决定一个模型具有什么能力的，不仅是神经网络架构，还包括**训练数据、训练目标和训练方式**。

这就自然引出了最后一个模块。

### 七、深度学习整体知识体系

```mermaid
flowchart TD
    n1["深度学习"]
    n2["第一模块：模型表达能力"]
    n1 --> n2
    n3["神经元"]
    n2 --> n3
    n4["激活函数"]
    n2 --> n4
    n5["MLP"]
    n2 --> n5
    n6["第二模块：模型学习机制"]
    n1 --> n6
    n7["前向传播"]
    n6 --> n7
    n8["损失函数"]
    n6 --> n8
    n9["反向传播"]
    n6 --> n9
    n10["优化器"]
    n6 --> n10
    n11["第三模块：深层网络训练"]
    n1 --> n11
    n12["参数初始化"]
    n11 --> n12
    n13["归一化"]
    n11 --> n13
    n14["残差连接"]
    n11 --> n14
    n15["正则化"]
    n11 --> n15
    n16["第四模块：空间特征建模"]
    n1 --> n16
    n17["CNN"]
    n16 --> n17
    n18["第五模块：序列特征建模"]
    n1 --> n18
    n19["RNN"]
    n18 --> n19
    n20["LSTM"]
    n18 --> n20
    n21["GRU"]
    n18 --> n21
    n22["第六模块：全局信息交互"]
    n1 --> n22
    n23["Attention"]
    n22 --> n23
    n24["Transformer"]
    n22 --> n24
    n25["第七模块：模型训练与复用范式"]
    n1 --> n25
    n26["预训练"]
    n25 --> n26
    n27["迁移学习"]
    n25 --> n27
    n28["自监督学习"]
    n25 --> n28
    n29["微调"]
    n25 --> n29
    n30["LoRA"]
    n25 --> n30
    n31["知识蒸馏"]
    n25 --> n31
```



第一模块  神经网络基础             ██████████ 完成 第二模块  神经网络训练原理         ██████████ 完成 第三模块  深层网络训练技术         ██████████ 完成 第四模块  CNN                     ██████████ 完成 第五模块  RNN / LSTM / GRU         ██████████ 完成 第六模块  Attention / Transformer ██████████ 完成（此前已学） 第七模块  预训练与迁移学习         ░░░░░░░░░░



**下一模块：预训练、迁移学习与模型微调。**

我们将重点搞清楚以下知识之间的关系：

| 知识点 | 需要解决的问题 |
|--------|--------|
| Pre-training | 为什么需要先进行大规模预训练？ |
| Self-supervised Learning | 没有人工标签如何训练模型？ |
| Transfer Learning | 为什么一个任务学到的知识能够用于另一个任务？ |
| Fine-tuning | 如何让已有模型适应新的任务？ |
| Feature Extraction | 为什么可以冻结网络，只训练分类头？ |
| PEFT / LoRA | 为什么只训练少量参数也可以调整模型能力？ |
| Knowledge Distillation | 如何将大模型的能力迁移到小模型？ |
| Quantization | 如何降低模型的存储与推理开销？ |

这一模块将从传统视觉模型的迁移学习开始，逐步过渡到大语言模型的预训练与微调，从而完成深度学习基础课程，并为后续专门学习大模型建立基础。

### 接续学习：完整 Transformer 课程

> 本章是“衔接篇”，只打通 Attention/Transformer 与前序神经网络的关系。完整的 Transformer 架构、位置编码、多头注意力、训练推理与 RAG/Agent 工程实践，请继续学习《从 Transformer 到 RAG 与 Agent 工程》：[进入课程 →](/library/transformer-rag-engineering/index.html)

