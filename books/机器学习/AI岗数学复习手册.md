# AI 岗数学复习手册：线代、微积分、概率与信息论

> **适合人群**：大学学过线代、微积分和概率论，准备算法/AI 岗笔试与面试时已经忘得差不多，想在 1～2 天内把核心公式、关键推导、手算例题和工程直觉重新串起来的同学。
>
> **使用方法**：每一节按「核心定义 → 推导与直觉 → 手算例题与短代码验证 → 面试追问与易错点」组织。既给出能直接看懂的几何/概率解释，也保留面试白板常考的关键推导步骤。带 `★` 的小节是笔试与一面高频，时间紧张时优先刷 `★` 和第 9、10 章。

### 章节权重与复习路线

| 章节 | 面试频率 | 核心考点 | 典型面试追问 |
|---|:---:|---|---|
| 第 1 章 向量与矩阵 | ★★★ | 内积、L1/L2 范数、余弦相似度、正交投影、秩与可逆 | 为什么 L1 更容易稀疏？怎么证明 $\operatorname{rank}(A^TA)=\operatorname{rank}(A)$？ |
| 第 2 章 线性变换、特征值与 SVD | ★★★ | 特征分解、半正定、SVD 低秩近似、PCA 原理与标准化 | 手算 2×2 特征值/SVD；为什么 PCA 前通常要标准化？ |
| 第 3 章 矩阵微积分与优化 | ★★★ | 矩阵求导、反向传播、步长上限、Momentum、Adam 与 AdamW | Adam 为什么要做 $1-\beta^t$ 偏差修正？AdamW 和 L2 正则差在哪？ |
| 第 4 章 概率基础 | ★★★ | 排列组合、条件概率、贝叶斯公式、独立与互斥、朴素贝叶斯 | 两两独立一定相互独立吗？互斥和独立有什么区别？ |
| 第 5 章 随机变量、期望与方差 | ★★★ | 期望线性性与指示变量、协方差、全期望/全方差、Jensen 不等式 | 不相关一定独立吗？方差什么时候能直接相加？ |
| 第 6 章 常见分布 | ★★☆ | 六大分布推导与近似、指数无记忆性、逆变换采样、CLT 与 A/B 样本量 | 怎么证明泊松是二项的极限？A/B 测试样本量怎么估算？ |
| 第 7 章 参数估计与统计推断 | ★★★ | 无偏方差 $n-1$、MLE=MSE/CE、MAP 与正则化、偏差-方差、Wilson 区间、PR vs ROC | 样本方差为什么除以 $n-1$？极度不平衡时为什么看 PR-AUC？ |
| 第 8 章 信息论与损失函数 | ★★★ | 熵、交叉熵、KL 散度、Softmax+CE 梯度推导、互信息与 InfoNCE | 推导 Softmax+CE 梯度；为什么分类不用 MSE？ |
| 第 9 章 高频题型速查与实战 | ★★★ | 数据泄露排查、手写训练闭环、校准与压力测试、阈值成本决策（工单 417） | AUC 很高为什么上线阈值还是错了？ |
| 第 10 章 考前 30 分钟速记 | ★★★ | 全书公式一页速览（分布、优化器、指标、独立性、条件分母自检） | 考前快速过一遍核心公式与易错清单 |

---

## 第 1 章 线性代数：向量与矩阵

线性代数在机器学习里主要做两件事：**表示数据与参数**（向量、矩阵、张量），以及**批量做线性组合**（矩阵乘法）。笔面试高频考点集中在维度对齐、范数几何、正交投影、秩与可逆条件，以及 $A^TA$ 的性质证明。

### 1.1 基本对象：标量、向量、矩阵与张量

- **标量（Scalar）**：单个实数，记为 $a \in \mathbb{R}$。
- **向量（Vector）**：一列有序的数，数学上默认是**列向量**，记为 $\mathbf{x} \in \mathbb{R}^n$；写成行向量时记为 $\mathbf{x}^T$：

$$
\mathbf{x} = \begin{bmatrix} x_1 \\ x_2 \\ \vdots \\ x_n \end{bmatrix} \in \mathbb{R}^n, \qquad \mathbf{x}^T = [x_1, x_2, \dots, x_n]
$$

- **矩阵（Matrix）**：$m$ 行 $n$ 列的二维数表，记为 $A \in \mathbb{R}^{m \times n}$，$A_{ij}$ 表示第 $i$ 行第 $j$ 列的元素。在机器学习中，数据矩阵 $X \in \mathbb{R}^{n \times d}$ 通常**每行是一个样本、每列是一个特征**。
- **张量（Tensor）**：三维及以上的数组。深度学习中常见形状如图像 `[batch, channel, height, width]`、Transformer 注意力中的 `[batch, num_heads, seq_len, head_dim]`。

> **工程细节与广播避坑**：
> 1. 矩阵本身不带列名。线上推理时如果把两列特征顺序搞反，矩阵乘法照样不报错，但预测结果全错，因此模型产物必须连同特征顺序、均值方差等预处理参数一起保存。
> 2. NumPy 中一维数组 `(n,)` 的 `.T` 仍然是 `(n,)`。若误把预测向量 `(n, 1)` 去减标签 `(n,)`，广播机制会静默扩成 `(n, n)` 矩阵，导致 MSE 算错还不报错。做多头注意力 `Q @ K.swapaxes(-1, -2)` 时，切忌对三维以上张量直接写 `.T`（它会把所有轴完全反转）。

### 1.2 ★ 向量运算：内积、外积、范数与投影

**内积（点积，Dot Product）**：

$$
\mathbf{x}^T \mathbf{y} = \sum_{i=1}^{n} x_i y_i = \lVert \mathbf{x} \rVert_2 \lVert \mathbf{y} \rVert_2 \cos\theta
$$

为什么坐标乘积之和会等于模长乘夹角余弦？对向量 $\mathbf{x}, \mathbf{y}$ 和差向量 $\mathbf{x}-\mathbf{y}$ 组成的三角形，按余弦定理有：

$$
\lVert \mathbf{x} - \mathbf{y} \rVert_2^2 = \lVert \mathbf{x} \rVert_2^2 + \lVert \mathbf{y} \rVert_2^2 - 2\lVert \mathbf{x} \rVert_2 \lVert \mathbf{y} \rVert_2 \cos\theta
$$

而把左边按坐标展开：$\lVert \mathbf{x} - \mathbf{y} \rVert_2^2 = (\mathbf{x}-\mathbf{y})^T(\mathbf{x}-\mathbf{y}) = \lVert \mathbf{x} \rVert_2^2 + \lVert \mathbf{y} \rVert_2^2 - 2\mathbf{x}^T\mathbf{y}$。消去两边公共项即得 $\mathbf{x}^T\mathbf{y} = \lVert \mathbf{x} \rVert_2 \lVert \mathbf{y} \rVert_2 \cos\theta$。

- **ML 直觉**：线性模型打分 $s = \mathbf{w}^T \mathbf{x} + b$、Attention 里 Query 和 Key 的打分 $q^T k$，本质都是内积。批量样本 $X \in \mathbb{R}^{n \times d}$ 乘权重矩阵 $W \in \mathbb{R}^{d \times h}$，就是一次性对 $n$ 个样本算 $h$ 组内积。

<!--lab:math-product-->

**外积（Outer Product）**：

$$
\mathbf{x}\mathbf{y}^T = \begin{bmatrix}
x_1 y_1 & \cdots & x_1 y_n \\
\vdots & \ddots & \vdots \\
x_m y_1 & \cdots & x_m y_n
\end{bmatrix} \in \mathbb{R}^{m \times n}
$$

外积的每一列都是 $\mathbf{x}$ 的标量倍、每一行都是 $\mathbf{y}^T$ 的标量倍，因此非零外积的**秩恒为 1**。第 2 章的 SVD 展开 $A = \sum_i \sigma_i \mathbf{u}_i \mathbf{v}_i^T$ 和大模型微调中的 LoRA 低秩更新 $\Delta W = BA$，本质都是若干秩 1 矩阵的叠加。

**范数（Norm）**：衡量向量的“大小”，最常用的三种 $L_p$ 范数为：

$$
\lVert \mathbf{x} \rVert_1 = \sum_{i=1}^{n} |x_i|, \qquad
\lVert \mathbf{x} \rVert_2 = \sqrt{\sum_{i=1}^{n} x_i^2}, \qquad
\lVert \mathbf{x} \rVert_\infty = \max_i |x_i|
$$

#### 面试高频：为什么 $L_1$ 正则容易产生稀疏解，而 $L_2$ 不会？

带正则的优化 $\min_{\mathbf{w}} L_{\text{data}}(\mathbf{w}) + \lambda \lVert \mathbf{w} \rVert_p^p$，等价于在约束区域 $\lVert \mathbf{w} \rVert_p \le C$ 内找数据损失最小的点。以二维参数 $(w_1, w_2)$ 为例：
- **几何直觉（等高线相切）**：数据损失 $L_{\text{data}}(\mathbf{w})$ 的等高线是以无约束最优点为中心的一圈圈椭圆，向外扩张直到**首次碰到**约束区域边界：
  - **$L_1$ 约束 $|w_1| + |w_2| \le C$ 是一个菱形**，四个尖角恰好落在坐标轴上（$w_1=0$ 或 $w_2=0$）。向外扩张的椭圆极大概率先撞到某个尖角，此时对应的权重就直接变成精确的 0；
  - **$L_2$ 约束 $w_1^2 + w_2^2 \le C^2$ 是一个圆形**，边界处处光滑无尖角。椭圆与圆的切点几乎不可能恰好落在坐标轴上，因此 $L_2$ 会把权重整体缩小（防止过拟合），但很少把权重压成精确的 0。
- **梯度直觉**：对非零权重 $w_j$，$L_1$ 的梯度大小恒为 $\pm \lambda$，哪怕 $w_j$ 已经小到 $0.001$，推向 0 的力道丝毫不减，直接把它推到 0；而 $L_2$ 的梯度是 $2\lambda w_j$，当 $w_j$ 变小时，推向 0 的力道也随之衰减，最终只会停在很小的非零值。

**余弦相似度与正交投影**：

$$
\cos(\mathbf{x}, \mathbf{y}) = \frac{\mathbf{x}^T \mathbf{y}}{\lVert \mathbf{x} \rVert_2 \lVert \mathbf{y} \rVert_2} \in [-1, 1]
$$

将向量 $\mathbf{x}$ 正交投影到非零方向 $\mathbf{v}$ 上，等价于找标量 $t$ 使得距离平方 $\lVert \mathbf{x} - t\mathbf{v} \rVert_2^2 = \lVert \mathbf{x} \rVert_2^2 - 2t(\mathbf{x}^T\mathbf{v}) + t^2(\mathbf{v}^T\mathbf{v})$ 最小。对 $t$ 配方或求导令为 0，立刻得到最优系数 $t^* = \frac{\mathbf{x}^T\mathbf{v}}{\mathbf{v}^T\mathbf{v}}$，即投影向量为：

$$
\operatorname{proj}_{\mathbf{v}}(\mathbf{x}) = \frac{\mathbf{x}^T \mathbf{v}}{\mathbf{v}^T \mathbf{v}} \mathbf{v}
$$

- **几何直觉**：
  1. 余弦相似度把向量长度归一掉了，**只看方向，不看模长**，因此在文本 Embedding 检索和推荐召回里非常常用（避免长文档因词频大而模长占优）。注意如果向量单位化了（$\lVert \mathbf{x} \rVert_2 = \lVert \mathbf{y} \rVert_2 = 1$），则欧氏距离平方 $\lVert \mathbf{x}-\mathbf{y}\rVert_2^2 = 2 - 2\cos(\mathbf{x},\mathbf{y})$，此时点积、余弦相似度、欧氏距离三者的排序完全一致。
  2. 投影残差 $\mathbf{r} = \mathbf{x} - \operatorname{proj}_{\mathbf{v}}(\mathbf{x})$ 一定与 $\mathbf{v}$ 正交：$\mathbf{r}^T\mathbf{v} = \mathbf{x}^T\mathbf{v} - \frac{\mathbf{x}^T\mathbf{v}}{\mathbf{v}^T\mathbf{v}}(\mathbf{v}^T\mathbf{v}) = 0$。同时由 $\lVert \mathbf{r} \rVert_2^2 \ge 0$ 顺手推出**柯西-施瓦茨不等式**：$|\mathbf{x}^T\mathbf{v}| \le \lVert \mathbf{x}\rVert_2 \lVert \mathbf{v}\rVert_2$。
  3. **最小二乘的几何本质**：多元线性回归 $\min_{\mathbf{w}} \lVert \mathbf{y} - X\mathbf{w} \rVert_2^2$ 就是把目标向量 $\mathbf{y}$ 正交投影到矩阵 $X$ 的列空间上，要求残差 $\mathbf{y} - X\mathbf{w}$ 垂直于 $X$ 的每一列，即 $X^T(\mathbf{y} - X\mathbf{w}) = \mathbf{0} \implies X^TX\mathbf{w} = X^T\mathbf{y}$（正规方程）。

<!--lab:math-projection-->

**手算例题**：把 $\mathbf{x} = [3, 4]^T$ 投影到 $\mathbf{v} = [2, 1]^T$ 上，求投影向量、残差和余弦相似度。
- $\mathbf{x}^T\mathbf{v} = 3\times 2 + 4\times 1 = 10$，$\mathbf{v}^T\mathbf{v} = 2^2 + 1^2 = 5$；
- 投影系数 $t^* = 10/5 = 2$，投影向量 $\operatorname{proj}_{\mathbf{v}}(\mathbf{x}) = 2\mathbf{v} = [4, 2]^T$；
- 残差 $\mathbf{r} = [3,4]^T - [4,2]^T = [-1, 2]^T$，检验正交性：$\mathbf{r}^T\mathbf{v} = (-1)\times 2 + 2\times 1 = 0$；
- 余弦相似度：$\cos\theta = \frac{10}{\sqrt{25}\sqrt{5}} = \frac{2}{\sqrt{5}} \approx 0.8944$。

```python
import numpy as np

x = np.array([3.0, 4.0])
v = np.array([2.0, 1.0])
cos_sim = (x @ v) / (np.linalg.norm(x) * np.linalg.norm(v))
proj = ((x @ v) / (v @ v)) * v
residual = x - proj
assert np.isclose(residual @ v, 0.0)  # 残差与投影方向正交
print(f"cos={cos_sim:.4f}, proj={proj}, residual={residual}")
```

**拓展手算：线性回归的正交投影矩阵 $P = X(X^TX)^{-1}X^T$**
设 4 条二维样本 $X = \begin{bmatrix}0&1\\1&0\\3&4\\4&3\end{bmatrix}$、标签 $\mathbf{y} = [0,1,0,1]^T$（不加偏置）：
1. 计算 $X^TX = \begin{bmatrix}26&24\\24&26\end{bmatrix}$，$X^T\mathbf{y} = \begin{bmatrix}5\\3\end{bmatrix}$；
2. 解正规方程 $(X^TX)\mathbf{w} = X^T\mathbf{y}$：两式相加得 $50(w_1+w_2)=8 \implies w_1+w_2=0.16$；相减得 $2(w_1-w_2)=2 \implies w_1-w_2=1$；故 $\mathbf{w}^* = [0.58, -0.42]^T$；
3. 拟合值 $\hat{\mathbf{y}} = X\mathbf{w}^* = P\mathbf{y} = [-0.42, 0.58, 0.06, 1.06]^T$，残差 $\mathbf{r} = \mathbf{y} - \hat{\mathbf{y}} = [0.42, 0.42, -0.06, -0.06]^T$。容易验证 $X^T\mathbf{r} = \mathbf{0}$。
4. 投影矩阵 $P = X(X^TX)^{-1}X^T$ 有三个面试常考性质：**对称**（$P^T = P$）、**幂等**（$P^2 = P$，投影两次结果不变）、**迹等于列秩**（$\operatorname{tr}(P) = \operatorname{tr}((X^TX)^{-1}X^TX) = \operatorname{tr}(I_d) = d$）。

```python
import numpy as np

# 多头注意力张量乘法与广播排错示例
Q = np.random.randn(2, 4, 8, 16)  # [batch, heads, q_len, head_dim]
K = np.random.randn(2, 4, 12, 16) # [batch, heads, k_len, head_dim]
scores = Q @ K.swapaxes(-1, -2)   # 正确：只转置最后两轴 -> (2, 4, 8, 12)
assert scores.shape == (2, 4, 8, 12)
```

### 1.3 ★ 矩阵乘法、形状与常用性质

矩阵乘法定义：若 $A \in \mathbb{R}^{m \times n}$、$B \in \mathbb{R}^{n \times p}$，则乘积 $C = AB \in \mathbb{R}^{m \times p}$：

$$
C_{ij} = \sum_{k=1}^{n} A_{ik} B_{kj}
$$

**可乘条件**：左边矩阵的**列数**必须等于右边矩阵的**行数**（中间维度 $n$ 对齐并被求和消掉）。

```mermaid
flowchart LR
  A["A (m × n)"] --> M["矩阵乘法 A @ B"]
  B["B (n × p)"] --> M
  M --> C["结果 C (m × p)"]
```

理解 $A\mathbf{x}$ 有两个等价视角，做题时随时切换：
1. **按行看**：结果的第 $i$ 个数是 $A$ 的第 $i$ 行与 $\mathbf{x}$ 的内积（适合看单样本打分）；
2. **按列看**：$A\mathbf{x} = \sum_{j=1}^{n} x_j \mathbf{a}_{:,j}$，是 $A$ 各列的线性组合。所有可能的输出构成 $A$ 的**列空间（Column Space）** $\mathcal{C}(A)$。方程 $A\mathbf{x} = \mathbf{b}$ 有解，当且仅当 $\mathbf{b}$ 落在 $A$ 的列空间里。

**必背矩阵性质**（逆和行列式仅对**方阵**有定义）：

$$
(AB)^T = B^T A^T, \qquad (AB)^{-1} = B^{-1} A^{-1}
$$

$$
\operatorname{tr}(AB) = \operatorname{tr}(BA), \qquad \det(AB) = \det(A)\det(B)
$$

- **为什么转置和求逆要倒序？** 从右往左读 $AB\mathbf{x}$，先做变换 $B$ 再做变换 $A$；要撤回这一连串操作，必须先撤 $A$（左乘 $A^{-1}$）再撤 $B$（左乘 $B^{-1}$），所以 $(AB)^{-1} = B^{-1}A^{-1}$。转置同理：$(AB)^T_{ij} = (AB)_{ji} = \sum_k A_{jk}B_{ki} = \sum_k (B^T)_{ik}(A^T)_{kj} = (B^TA^T)_{ij}$。
- **迹（Trace）**：方阵主对角线元素之和 $\operatorname{tr}(A) = \sum_i A_{ii}$。满足**循环不变性** $\operatorname{tr}(ABC) = \operatorname{tr}(CAB) = \operatorname{tr}(BCA)$（注意不能任意交换相邻两个矩阵，比如一般 $\operatorname{tr}(ABC) \neq \operatorname{tr}(ACB)$），且等于所有特征值之和。
- **不满足交换律**：一般 $AB \neq BA$（甚至维度都不一定合法）。

### 1.4 ★ 秩、逆、行列式与线性方程组

- **秩（Rank）** $\operatorname{rank}(A)$：矩阵中线性无关的列（或行）的最大数量，等于列空间的维度。**行秩永远等于列秩**，且满足：

$$
\operatorname{rank}(AB) \le \min(\operatorname{rank}(A), \operatorname{rank}(B))
$$

- **零空间（Null Space）与秩-零化度定理**：所有满足 $A\mathbf{x} = \mathbf{0}$ 的向量构成 $A$ 的零空间 $\mathcal{N}(A)$。若 $A \in \mathbb{R}^{m \times n}$，则：

$$
\operatorname{rank}(A) + \dim\mathcal{N}(A) = n
$$

  直觉上，$n$ 个变量里，主元占了 $\operatorname{rank}(A)$ 个约束，剩下的自由变量个数就是零空间维度。

#### 面试高频证明：$\operatorname{rank}(A^T A) = \operatorname{rank}(A)$

对任意实矩阵 $A \in \mathbb{R}^{m \times n}$，证明 $\operatorname{rank}(A^T A) = \operatorname{rank}(A)$ 只需 4 行，核心是证明 $A^TA$ 与 $A$ 有完全相同的零空间 $\mathcal{N}(A^TA) = \mathcal{N}(A)$：
1. 若 $\mathbf{x} \in \mathcal{N}(A)$，即 $A\mathbf{x} = \mathbf{0}$，两边左乘 $A^T$ 得 $A^TA\mathbf{x} = \mathbf{0}$，故 $\mathbf{x} \in \mathcal{N}(A^TA)$；
2. 反之，若 $\mathbf{x} \in \mathcal{N}(A^TA)$，即 $A^TA\mathbf{x} = \mathbf{0}$，两边左乘 $\mathbf{x}^T$ 得：
   $$\mathbf{x}^T A^T A \mathbf{x} = (A\mathbf{x})^T (A\mathbf{x}) = \lVert A\mathbf{x} \rVert_2^2 = 0$$
3. 实向量范数的平方为 0 当且仅当该向量为零向量，因此 $A\mathbf{x} = \mathbf{0}$，即 $\mathbf{x} \in \mathcal{N}(A)$；
4. 于是 $\mathcal{N}(A^TA) = \mathcal{N}(A)$。因为 $A^TA \in \mathbb{R}^{n \times n}$ 与 $A \in \mathbb{R}^{m \times n}$ 列数同为 $n$，由秩-零化度定理立刻得：
   $$\operatorname{rank}(A^TA) = n - \dim\mathcal{N}(A^TA) = n - \dim\mathcal{N}(A) = \operatorname{rank}(A)$$

把 $A$ 换成 $A^T$，同理可得 $\operatorname{rank}(AA^T) = \operatorname{rank}(A^T) = \operatorname{rank}(A)$。

- **满秩与可逆**：对 $n \times n$ 方阵 $A$，以下条件**完全等价**：
  1. $A$ 可逆（存在 $A^{-1}$ 使 $AA^{-1} = A^{-1}A = I$）；
  2. $\operatorname{rank}(A) = n$（满秩，列向量线性无关）；
  3. $\det(A) \neq 0$；
  4. $A$ 没有 0 特征值；
  5. $\mathcal{N}(A) = \{\mathbf{0}\}$；
  6. 对任意 $\mathbf{b}$，线性方程组 $A\mathbf{x} = \mathbf{b}$ 有**唯一解** $\mathbf{x} = A^{-1}\mathbf{b}$。
- **行列式的几何意义**：$|\det(A)|$ 是线性变换 $A$ 对空间体积（二维是面积）的缩放倍数；$\det(A) = 0$ 说明空间被压扁到了更低维度，不同输入被映到了同一个输出，信息丢失，因此无法还原（不可逆）。

<!--lab:math-rank-->

### 1.5 面试怎么答 & 易错点

- **$A^T A$ 和 $A A^T$ 的性质总结**：对任意实矩阵 $A$，它们都是**实对称半正定矩阵**（因为 $\mathbf{x}^T (A^T A)\mathbf{x} = \lVert A\mathbf{x} \rVert_2^2 \ge 0$），特征值全部非负，且 $\operatorname{rank}(A^T A) = \operatorname{rank}(A A^T) = \operatorname{rank}(A)$，两者的非零特征值完全相同。
- **线性回归为什么有时解不唯一？** 正规方程 $(X^T X)\mathbf{w} = X^T \mathbf{y}$ 需要 $X^T X$ 可逆，由上一节证明可知这等价于 $X$ 满列秩（$\operatorname{rank}(X) = d$）。当特征之间存在多重共线性（某列是其他列的线性组合）或特征数 $d >$ 样本数 $n$ 时，$X$ 不满列秩，$X^T X$ 不可逆，存在无穷多组使训练 MSE 相同的解。工程上通过加 $L_2$ 正则项使 $(X^T X + \lambda I)$ 严格正定可逆（Ridge），或直接用 SVD 伪逆取最小 $L_2$ 范数解。
- **常见失分点**：转置和求逆拆括号忘记**调换顺序**；对非方阵谈行列式或逆矩阵；误以为 $\operatorname{rank}(A+B) = \operatorname{rank}(A) + \operatorname{rank}(B)$（实际是 $\le$）。

**章末自测**
1. 已知 $A \in \mathbb{R}^{5 \times 3}$ 列满秩，$B \in \mathbb{R}^{3 \times 5}$ 行满秩，问 $AB \in \mathbb{R}^{5 \times 5}$ 是否可逆？
   - **答**：不可逆。$\operatorname{rank}(AB) \le \min(\operatorname{rank}(A), \operatorname{rank}(B)) = 3 < 5$，方阵不满秩故行列式为 0、不可逆。
2. 为什么在线性回归里加入常数偏置项 $b$（即给 $X$ 拼一列全 1）后，最小二乘残差之和一定为 0？
   - **答**：正规方程要求残差 $\mathbf{r}$ 正交于设计矩阵的每一列；拼入全 1 列 $\mathbf{1}$ 后，正交条件直接给出 $\mathbf{1}^T \mathbf{r} = \sum_{i=1}^n r_i = 0$。若不加偏置，残差和一般不为 0。

---

## 第 2 章 线性变换、特征值与 SVD

这一章是线代面试的重头戏。核心思路只有一条：**矩阵就是对空间做拉伸、旋转或投影的变换**；特征分解和 SVD 都是在帮我们找到这台变换器“最省事的正交坐标系”。

### 2.1 ★ 线性变换与基向量

矩阵乘法 $T(\mathbf{x}) = A\mathbf{x}$ 就是线性变换：满足 $T(\alpha\mathbf{x} + \beta\mathbf{y}) = \alpha T(\mathbf{x}) + \beta T(\mathbf{y})$，几何上直线变完还是直线，且**原点保持不动**（带非零偏置 $A\mathbf{x}+\mathbf{b}$ 的神经网络层严格来说是仿射变换）。旋转、缩放、投影、剪切都可以写成矩阵。

怎么一眼看出 $A$ 干了什么？看它的列向量：
- 标准基 $\mathbf{e}_1 = [1, 0]^T$ 变换后落到 $A\mathbf{e}_1$（即 $A$ 的第 1 列）；
- 标准基 $\mathbf{e}_2 = [0, 1]^T$ 变换后落到 $A\mathbf{e}_2$（即 $A$ 的第 2 列）。

因此，**矩阵的每一列，就是对应标准基向量变换后的新位置**。

<!--lab:math-basis-->

### 2.2 ★ 主方向、特征值与特征向量

**从 PCA 动机引出特征值**：给定中心化后的数据矩阵 $Z \in \mathbb{R}^{n \times d}$（每列均值为 0），找一个单位方向 $\mathbf{u}$（$\lVert \mathbf{u} \rVert_2 = 1$），让所有样本投影到 $\mathbf{u}$ 后的方差最大：

$$
\max_{\lVert \mathbf{u} \rVert_2 = 1} \frac{1}{n-1} \lVert Z\mathbf{u} \rVert_2^2 = \max_{\lVert \mathbf{u} \rVert_2 = 1} \mathbf{u}^T C \mathbf{u}, \qquad C = \frac{1}{n-1} Z^T Z
$$

<!--lab:math-pca-->

构造拉格朗日函数 $\mathcal{L}(\mathbf{u}, \lambda) = \mathbf{u}^T C \mathbf{u} - \lambda(\mathbf{u}^T \mathbf{u} - 1)$，对 $\mathbf{u}$ 求导并令为 0，立刻得到：

$$
2C\mathbf{u} - 2\lambda\mathbf{u} = \mathbf{0} \implies C\mathbf{u} = \lambda \mathbf{u}
$$

此时目标值 $\mathbf{u}^T C \mathbf{u} = \lambda \mathbf{u}^T \mathbf{u} = \lambda$。也就是说，最大投影方差就是协方差矩阵 $C$ 的**最大特征值**，对应方向就是它的**特征向量**。

**特征值与特征向量定义**：对方阵 $A \in \mathbb{R}^{n \times n}$，若存在非零向量 $\mathbf{v}$ 和标量 $\lambda$ 满足：

$$
A\mathbf{v} = \lambda \mathbf{v} \iff (A - \lambda I)\mathbf{v} = \mathbf{0}
$$

则 $\lambda$ 称为特征值，$\mathbf{v}$ 称为对应的特征向量。方程有非零解当且仅当 $\det(A - \lambda I) = 0$（特征方程）。
- **几何直觉**：绝大多数向量经过 $A$ 变换后方向都会偏转，但**特征向量方向不变**，只被拉伸或压缩 $\lambda$ 倍（$\lambda < 0$ 表示反向，$\lambda = 0$ 表示被压到原点）。注意平面旋转 90° 的矩阵没有实特征向量（任何非零向量都被转偏了）。
- **两个必背恒等式**：所有特征值之和等于迹 $\sum_i \lambda_i = \operatorname{tr}(A)$；所有特征值之积等于行列式 $\prod_i \lambda_i = \det(A)$。

<!--lab:math-eigen-->

#### 2×2 手算例题：求特征值、特征向量与正交对角化

求实对称矩阵 $G = \begin{bmatrix} 10 & 8 \\ 8 & 10 \end{bmatrix}$ 的特征值与单位正交特征向量：
1. **列特征方程**：
   $$\det(G - \lambda I) = \det\begin{bmatrix} 10-\lambda & 8 \\ 8 & 10-\lambda \end{bmatrix} = (10-\lambda)^2 - 64 = 0$$
   解得 $10 - \lambda = \pm 8$，即 $\lambda_1 = 18,\ \lambda_2 = 2$。
   快速核对：$\lambda_1 + \lambda_2 = 20 = \operatorname{tr}(G)$，$\lambda_1 \lambda_2 = 36 = 100 - 64 = \det(G)$。
2. **求 $\lambda_1 = 18$ 对应的特征向量**：解 $(G - 18I)\mathbf{v} = \mathbf{0}$，第一行方程 $-8v_1 + 8v_2 = 0 \implies v_1 = v_2$，单位化得 $\mathbf{v}_1 = \frac{1}{\sqrt{2}}\begin{bmatrix}1 \\ 1\end{bmatrix}$。
3. **求 $\lambda_2 = 2$ 对应的特征向量**：解 $(G - 2I)\mathbf{v} = \mathbf{0}$，第一行方程 $8v_1 + 8v_2 = 0 \implies v_1 = -v_2$，单位化得 $\mathbf{v}_2 = \frac{1}{\sqrt{2}}\begin{bmatrix}1 \\ -1\end{bmatrix}$。
4. **检验正交对角化**：$\mathbf{v}_1^T\mathbf{v}_2 = 0$，令 $V = [\mathbf{v}_1, \mathbf{v}_2]$、$\Lambda = \operatorname{diag}(18, 2)$，则 $G = V\Lambda V^T$。

**实对称矩阵的谱定理（Spectral Theorem）**：若 $A = A^T$，则：
1. 所有特征值都是**实数**；
2. 不同特征值对应的特征向量彼此**正交**（简证：若 $A\mathbf{u}=\lambda_1\mathbf{u},\ A\mathbf{v}=\lambda_2\mathbf{v}$，则 $\lambda_1\mathbf{u}^T\mathbf{v} = (A\mathbf{u})^T\mathbf{v} = \mathbf{u}^T A^T\mathbf{v} = \mathbf{u}^T A\mathbf{v} = \lambda_2\mathbf{u}^T\mathbf{v}$，因为 $\lambda_1 \neq \lambda_2$，必有 $\mathbf{u}^T\mathbf{v} = 0$）；
3. 一定可以正交对角化：$A = U \Lambda U^T$（$U^T U = I$）。

### 2.3 ★ 半正定矩阵（PSD）

实对称矩阵 $A = A^T$ 称为**半正定（Positive Semi-Definite, PSD）**，记作 $A \succeq 0$，若对任意向量 $\mathbf{x} \in \mathbb{R}^n$：

$$
\mathbf{x}^T A \mathbf{x} \ge 0
$$

若对所有非零 $\mathbf{x}$ 严格 $> 0$，则称为**正定（PD）**，记作 $A \succ 0$。

**等价判别**：对称矩阵半正定 $\iff$ 所有特征值 $\lambda_i \ge 0$（正定 $\iff$ 所有 $\lambda_i > 0$）。
原因一目了然：由谱定理 $A = U\Lambda U^T$，令 $\mathbf{y} = U^T\mathbf{x}$，则 $\mathbf{x}^T A \mathbf{x} = \mathbf{y}^T \Lambda \mathbf{y} = \sum_{i=1}^n \lambda_i y_i^2$。只要所有 $\lambda_i \ge 0$，这个加权平方和就一定 $\ge 0$；反之若有一个 $\lambda_k < 0$，取 $\mathbf{x} = \mathbf{u}_k$ 就能算出 $\mathbf{x}^T A \mathbf{x} = \lambda_k < 0$。

- **ML 中常见半正定矩阵**：协方差矩阵 $\frac{1}{n-1}Z^TZ$、Gram 矩阵 $A^TA$、核矩阵（Kernel Matrix）、凸函数的 Hessian 矩阵。
- **反例警觉**：对称矩阵不一定半正定。例如 $\begin{bmatrix}1 & 2 \\ 2 & 1\end{bmatrix}$ 的特征值是 $3$ 和 $-1$，沿 $[1, -1]^T$ 方向二次型为 $-2 < 0$，不能直接当核矩阵使用。

### 2.4 ★ SVD 奇异值分解与低秩近似

特征分解只适用于**方阵**，而机器学习里的数据矩阵 $A \in \mathbb{R}^{m \times n}$ 往往是长方形矩阵。**奇异值分解（SVD）对任意实矩阵都成立**：

$$
A = U \Sigma V^T = \sum_{i=1}^{r} \sigma_i \mathbf{u}_i \mathbf{v}_i^T
$$

- $U \in \mathbb{R}^{m \times m}$：左奇异向量组成的正交矩阵（$AA^T$ 的单位正交特征向量）；
- $\Sigma \in \mathbb{R}^{m \times n}$：非负奇异值对角矩阵，$\sigma_1 \ge \sigma_2 \ge \dots \ge \sigma_r > 0$（$r = \operatorname{rank}(A)$）；
- $V \in \mathbb{R}^{n \times n}$：右奇异向量组成的正交矩阵（$A^TA$ 的单位正交特征向量）。

**三步几何直觉**：任意矩阵变换 $A\mathbf{x} = U\Sigma(V^T\mathbf{x})$ 都可以拆成三步——先在输入空间做旋转/反射（$V^T$），再沿新坐标轴按 $\sigma_i$ 拉伸并升降维（$\Sigma$），最后在输出空间做旋转/反射（$U$）。

#### 手算例题：求 4×2 中心化矩阵的 SVD 与秩 1 近似

设 4 个二维样本中心化后为 $Z = \begin{bmatrix} -2 & -1 \\ -1 & -2 \\ 1 & 2 \\ 2 & 1 \end{bmatrix}$，求精简 SVD $Z = U\Sigma V^T$：
1. **算 $Z^TZ$ 并做特征分解**：直接计算得 $Z^TZ = \begin{bmatrix} 10 & 8 \\ 8 & 10 \end{bmatrix}$，这正是 2.2 节手算过的 $G$！其特征值为 $\lambda_1 = 18, \lambda_2 = 2$，右奇异向量为 $\mathbf{v}_1 = \frac{1}{\sqrt{2}}[1,1]^T,\ \mathbf{v}_2 = \frac{1}{\sqrt{2}}[1,-1]^T$。
2. **求奇异值**：$\sigma_i = \sqrt{\lambda_i}$，故 $\sigma_1 = \sqrt{18} = 3\sqrt{2},\ \sigma_2 = \sqrt{2}$。
3. **由 $\mathbf{u}_i = \frac{Z\mathbf{v}_i}{\sigma_i}$ 求左奇异向量**：
   - $Z\mathbf{v}_1 = \frac{1}{\sqrt{2}}[-3, -3, 3, 3]^T$，除以 $\sigma_1 = 3\sqrt{2}$ 得 $\mathbf{u}_1 = \frac{1}{2}[-1, -1, 1, 1]^T$；
   - $Z\mathbf{v}_2 = \frac{1}{\sqrt{2}}[-1, 1, -1, 1]^T$，除以 $\sigma_2 = \sqrt{2}$ 得 $\mathbf{u}_2 = \frac{1}{2}[-1, 1, -1, 1]^T$。
4. **秩 1 低秩近似与误差验证**：只保留第一项 $Z_1 = \sigma_1 \mathbf{u}_1 \mathbf{v}_1^T = 3\sqrt{2} \cdot \frac{1}{2}\begin{bmatrix}-1\\-1\\1\\1\end{bmatrix} \cdot \frac{1}{\sqrt{2}}[1, 1] = \begin{bmatrix}-1.5 & -1.5\\-1.5 & -1.5\\1.5 & 1.5\\1.5 & 1.5\end{bmatrix}$。
   逐格求残差 $Z - Z_1$，每个格子都是 $\pm 0.5$，共 8 格，重构误差平方和（Frobenius 范数平方）为 $8 \times 0.25 = 2$，恰好等于被丢弃的奇异值平方 $\sigma_2^2 = (\sqrt{2})^2 = 2$！

**低秩近似（Eckart-Young 定理）**：只保留前 $k$ 个最大奇异值 $A_k = \sum_{i=1}^{k} \sigma_i \mathbf{u}_i \mathbf{v}_i^T = U_k \Sigma_k V_k^T$，是在所有秩不超过 $k$ 的矩阵中，在 Frobenius 范数（误差平方和 $\sum_{i>k} \sigma_i^2$）和谱范数（最坏方向误差 $\sigma_{k+1}$）下**重构误差最小**的最佳近似。这是图像压缩、推荐系统矩阵分解、大模型权重低秩压缩的共同数学基础。

<!--lab:math-svd-->

### 2.5 ★ PCA 与 SVD 的关系、标准化、伪逆与病态方程

**PCA 的标准步骤**：
1. 样本中心化：$Z = X - \boldsymbol{\mu}$（每列减均值；量纲不同时先做标准化）；
2. 计算协方差矩阵 $C = \frac{1}{n-1} Z^T Z$；
3. 求 $C$ 的前 $k$ 个最大特征值对应的特征向量 $V_k$；
4. 降维投影：$Z_{\text{new}} = Z V_k$。

**为什么工程上用 SVD 做 PCA？**
对中心化矩阵 $Z$ 做 SVD：$Z = U \Sigma V^T$，则：

$$
C = \frac{1}{n-1} Z^T Z = \frac{1}{n-1} V \Sigma^T \Sigma V^T
$$

可见：$C$ 的特征向量就是 $Z$ 的**右奇异向量 $V$**，$C$ 的特征值就是 $\lambda_i = \frac{\sigma_i^2}{n-1}$。直接对 $Z$ 做 SVD 既避免了显式构造 $d \times d$ 协方差矩阵（高维时省内存），又避免了对 $Z$ 平方导致条件数平方（$\kappa(Z^TZ) = \kappa(Z)^2$）、数值精度丢失。

```mermaid
flowchart LR
  X["原始矩阵 X"] --> Z["中心化/标准化 Z"]
  Z --> SVD["SVD: Z = U Σ Vᵀ"]
  SVD --> V["取前 k 列右奇异向量 V_k"]
  V --> P["降维结果 Z_new = Z V_k"]
```

#### 面试高频：为什么 PCA 前通常要做标准化（Standardization）？

因为 PCA 的目标是**最大化投影方差**，而方差对特征的**量纲/单位极度敏感**！
- **数值例子**：假设有两个特征——特征 1 是“年薪（元）”，取值在 $100{,}000 \sim 500{,}000$，方差量级 $\sim 10^{10}$；特征 2 是“工作年限（年）”，取值在 $1 \sim 10$，方差量级 $\sim 10$。
  - **不做标准化**：协方差矩阵的 $(1,1)$ 项比 $(2,2)$ 项大 9 个数量级，PCA 算出来的第一主成分几乎就是 `[1, 0]`，解释方差占比 99.9999%，完全忽略了“工作年限”。如果把年薪单位改成“万元”，主成分方向又会彻底变掉。
  - **先做标准化（减均值除以标准差）**：两列方差都统一为 1，此时 PCA 实际是对**相关系数矩阵**做特征分解，主成分反映的是特征之间的真实协同变化。
- **反面提醒（加分项）**：如果所有特征本身就在**同一量纲下**（比如图像灰度像素、同坐标系下的三维点云），且方差小的维度本来就是微弱噪声，强行标准化反而会把噪声维度拉到和主信号一样大。因此是否标准化要看特征量纲是否一致，并在验证集上确认。

**Moore-Penrose 伪逆与病态问题**：
当 $A$ 不是方阵或奇异值极小时，最小二乘解 $\min_{\mathbf{w}} \lVert A\mathbf{w} - \mathbf{y} \rVert_2^2$ 可用 SVD 伪逆写出：

$$
\mathbf{w}^* = A^+ \mathbf{y} = V \Sigma^+ U^T \mathbf{y} = \sum_{\sigma_i > 0} \frac{\mathbf{u}_i^T \mathbf{y}}{\sigma_i} \mathbf{v}_i
$$

注意分母里的 $\sigma_i$：定义矩阵的**条件数** $\kappa(A) = \sigma_{\max}/\sigma_{\min}$。如果某个奇异值非常小（例如两列几乎共线，$\sigma_{\min} = 10^{-4}$），哪怕标签 $\mathbf{y}$ 里只有 $0.001$ 的观测噪声，在这个方向上也会被放大 $1/\sigma_{\min} = 10^4$ 倍，导致权重剧烈震荡。截断小奇异值（Truncated SVD）或加 $L_2$ 正则（把放大因子 $1/\sigma_i$ 变成 $\frac{\sigma_i}{\sigma_i^2 + \lambda}$，当 $\sigma_i \ll \sqrt{\lambda}$ 时趋近 0）就是为了压住这种噪声放大。

<!--lab:math-inverse-->

```python
import numpy as np

X = np.array([[0., 1.], [1., 0.], [3., 4.], [4., 3.]])
Z = X - X.mean(axis=0)
U, s, Vt = np.linalg.svd(Z, full_matrices=False)
eigvals_from_svd = (s ** 2) / (len(X) - 1)
eigvals_from_cov = np.linalg.eigvalsh((Z.T @ Z) / (len(X) - 1))[::-1]
assert np.allclose(eigvals_from_svd, eigvals_from_cov)
print("奇异值:", np.round(s, 4), "协方差特征值:", np.round(eigvals_from_svd, 4))

# 对比量纲差异巨大时，标准化前后的 PCA 第一主成分
rng = np.random.default_rng(0)
years = rng.uniform(1, 10, 500)
salary_yuan = 50_000 * years + rng.normal(0, 20_000, 500)
raw = np.column_stack([salary_yuan, years])
pc1_raw = np.linalg.svd(raw - raw.mean(0), full_matrices=False)[2][0]
std = (raw - raw.mean(0)) / raw.std(0)
pc1_std = np.linalg.svd(std, full_matrices=False)[2][0]
print("未标准化 PC1:", np.round(pc1_raw, 5), "标准化后 PC1:", np.round(pc1_std, 4))
```

**数值对照：病态矩阵的条件数放大效应与 $L_2$ 正则阻尼**
假设设计矩阵 $A$ 的最大奇异值 $\sigma_1 = 3$、最小奇异值 $\sigma_2 = 10^{-3}$（条件数 $\kappa(A) = 3000$，正规方程条件数 $\kappa(A^TA) = 9\times 10^6$）：
- 无正则伪逆对噪声的放大系数：在 $\sigma_2$ 方向为 $1/\sigma_2 = \mathbf{1000}$，极小的标签噪声会被放大一千倍；
- 加入 $L_2$ 正则 $\lambda = 0.01$ 后，放大系数变为 $\frac{\sigma_i}{\sigma_i^2 + \lambda}$：
  - 主信号方向（$\sigma_1 = 3$）：$\frac{3}{9 + 0.01} \approx 0.3330$（与原始 $1/3 \approx 0.3333$ 几乎无损）；
  - 病态噪声方向（$\sigma_2 = 10^{-3}$）：$\frac{10^{-3}}{10^{-6} + 0.01} \approx \mathbf{0.10}$（从 1000 被瞬间压低了一万倍！）。

### 2.6 面试怎么答 & 易错点

- **最大方差为什么等价于最小重构误差？** 对任意中心化样本 $\mathbf{z}_i$，它到主子空间的投影 $\hat{\mathbf{z}}_i$ 与残差 $\mathbf{z}_i - \hat{\mathbf{z}}_i$ 垂直，由勾股定理 $\sum_i \lVert \mathbf{z}_i \rVert_2^2 = \sum_i \lVert \hat{\mathbf{z}}_i \rVert_2^2 + \sum_i \lVert \mathbf{z}_i - \hat{\mathbf{z}}_i \rVert_2^2$。左边总能量固定，因此让投影方差（第一项）最大，严格等价于让重构平方误差（第二项）最小。
- **PCA 是无监督的**：它只找输入特征方差最大的方向，**不看标签 $y$**。例如上面 2.4 节的 4 个样本，第一主成分 `[1, 1]` 解释了 90% 的方差，但如果真实标签恰好由差值 $x_1 - x_2$ 决定，降维到 1 维反而会把全部有效判别信号扔掉。
- **防数据泄露**：均值、标准差和主成分方向 $V_k$ 只能在**训练集**上 `fit`，验证集和测试集只能用训练集的参数做 `transform`。
- **高频坑**：PCA 找的是**方差最大**的方向，别说成“方差最小”；`np.linalg.eigh` 返回的特征值是**升序**排列的，手写 PCA 时别忘了倒序。

**章末自测**
1. 实矩阵 $A \in \mathbb{R}^{1000 \times 20}$ 的 SVD 中，$AA^T$ 和 $A^TA$ 的特征值有什么关系？
   - **答**：两者所有**非零特征值完全相同**（均为 $\sigma_1^2, \dots, \sigma_r^2$），只是 $AA^T$（1000×1000）多出 $1000-r$ 个 0 特征值，$A^TA$（20×20）多出 $20-r$ 个 0 特征值。
2. 给定实对称正定矩阵 $A$，证明 $A^{-1}$ 也是对称正定矩阵。
   - **答**：由谱定理 $A = U\Lambda U^T$ 且所有 $\lambda_i > 0$，则 $A^{-1} = U\Lambda^{-1}U^T$ 显然对称，且所有特征值 $1/\lambda_i > 0$，故 $A^{-1}$ 正定。

---

## 第 3 章 矩阵微积分与优化基础

模型训练的本质就是“定义损失函数 $L(\theta)$ → 求梯度 $\nabla_\theta L$ → 沿负梯度更新参数”。矩阵求导不用死记几十条公式，抓住**形状对齐、链式法则、一阶微分法**和几个核心优化器推导，就能稳稳应付笔面试。

### 3.1 ★ 导数、梯度与 Hessian

**导数的几何直觉**：单变量函数在 $x$ 处的导数 $f'(x) = \lim_{h \to 0} \frac{f(x+h)-f(x)}{h}$，是割线斜率在步长 $h \to 0$ 时的极限（切线斜率），代表输入微调时输出的变化率。

<!--lab:math-tangent-->

**梯度（Gradient）**：标量函数 $f(\mathbf{x})$ 对向量 $\mathbf{x} \in \mathbb{R}^n$ 的一阶偏导向量，**与 $\mathbf{x}$ 形状完全相同**：

$$
\nabla_{\mathbf{x}} f = \begin{bmatrix}
\frac{\partial f}{\partial x_1} \\
\vdots \\
\frac{\partial f}{\partial x_n}
\end{bmatrix} \in \mathbb{R}^n
$$

为什么负梯度是下降最快的方向？由一阶泰勒展开 $f(\mathbf{x} + \boldsymbol{\delta}) \approx f(\mathbf{x}) + (\nabla f)^T \boldsymbol{\delta}$，当步长 $\lVert \boldsymbol{\delta} \rVert_2$ 固定时，由柯西-施瓦茨不等式 $(\nabla f)^T \boldsymbol{\delta} \ge -\lVert \nabla f \rVert_2 \lVert \boldsymbol{\delta} \rVert_2$，当且仅当 $\boldsymbol{\delta}$ 与 $-\nabla f$ 同向时取最小值。

**Hessian 矩阵**：标量函数的二阶偏导矩阵 $H_{ij} = \frac{\partial^2 f}{\partial x_i \partial x_j}$（二阶连续可微时为对称矩阵），描述局部曲率：
- 若在凸定义域内 Hessian 处处**半正定**（$H \succeq 0$），则 $f$ 是**凸函数**；
- **凸函数性质**：任意局部最小值都是全局最小值（如线性回归 MSE、逻辑回归交叉熵）。深度神经网络的损失通常是非凸的，高维空间中梯度为 0 的驻点绝大多数都是**鞍点**（Hessian 既有正特征值又有负特征值，某些方向上坡、某些方向下坡）。

### 3.2 ★ 链式法则与反向传播

复合函数 $L = f(g(x))$ 的求导法则：

$$
\frac{dL}{dx} = \frac{dL}{dg} \cdot \frac{dg}{dx}
$$

多变量情形下，“**路径串联相乘，路径汇合相加**”：若变量 $x$ 通过多条路径影响最终标量损失 $L$，则把每条路径的局部导数乘积加起来。

**反向传播（Backpropagation）** 没有任何神秘之处：前向传播时按计算图把中间激活值缓存下来，反向传播时从输出损失 $L$ 开始，沿计算图反方向把“上游传回的梯度”乘以“本节点的局部雅可比转置”，逐层传给每个参数。

```mermaid
flowchart LR
  X["输入 x, 权重 W"] --> Z["线性层 z = Wx + b"]
  Z --> A["激活 a = σ(z)"]
  A --> L["损失 L(a, y)"]
  L -. "∂L/∂a" .-> A
  A -. "∂L/∂z = ∂L/∂a · σ'(z)" .-> Z
  Z -. "∂L/∂W = (∂L/∂z) xᵀ" .-> X
```

<!--lab:math-chain-->

对一个全连接层 $Z = XW + \mathbf{b}$（$X \in \mathbb{R}^{n \times d}, W \in \mathbb{R}^{d \times h}, \mathbf{b} \in \mathbb{R}^h, Z \in \mathbb{R}^{n \times h}$），假设上游已经传回损失对输出的梯度 $G = \frac{\partial L}{\partial Z} \in \mathbb{R}^{n \times h}$。按分量写出 $Z_{ij} = \sum_k X_{ik}W_{kj} + b_j$，直接套链式法则：
- $\frac{\partial L}{\partial W_{kj}} = \sum_{i=1}^n \frac{\partial L}{\partial Z_{ij}} \frac{\partial Z_{ij}}{\partial W_{kj}} = \sum_{i=1}^n X_{ik} G_{ij} = (X^T G)_{kj}$；
- $\frac{\partial L}{\partial X_{ik}} = \sum_{j=1}^h \frac{\partial L}{\partial Z_{ij}} \frac{\partial Z_{ij}}{\partial X_{ik}} = \sum_{j=1}^h G_{ij} W_{kj} = (G W^T)_{ik}$；
- $\frac{\partial L}{\partial b_j} = \sum_{i=1}^n G_{ij}$（前向广播复制了哪根轴，反向就沿哪根轴**求和**）。

写成矩阵形式，恰好完全满足**形状对齐**：

$$
\frac{\partial L}{\partial W} = X^T G \in \mathbb{R}^{d \times h}, \qquad
\frac{\partial L}{\partial X} = G W^T \in \mathbb{R}^{n \times d}, \qquad
\frac{\partial L}{\partial \mathbf{b}} = \sum_{i=1}^{n} G_{i,:} \in \mathbb{R}^h
$$

<!--lab:math-backward-->

#### 手算例题：两层神经网络（Linear → tanh → Linear → BCE）一次完整反传

设单样本输入 $x = 1$、真实标签 $y = 1$，两层标量网络：
1. 隐藏层：$r = ax + d$，$h = \tanh(r)$（导数 $\tanh'(r) = 1 - h^2$）；
2. 输出层：$z = ch + b$，$\hat{y} = \sigma(z) = \frac{1}{1+e^{-z}}$，损失 $L = -\ln \hat{y}$。

取当前参数 $a = \frac{\ln 3}{2} \approx 0.5493,\ d = 0,\ c = 2\ln 3 \approx 2.1972,\ b = 0$：
- **前向传播**：$r = \frac{\ln 3}{2} \implies e^{2r} = 3 \implies h = \frac{e^{2r}-1}{e^{2r}+1} = \frac{1}{2}$；$z = (2\ln 3)\cdot\frac{1}{2} = \ln 3 \implies \hat{y} = \frac{3}{4} = 0.75$；
- **反向传播（从输出逐层往回乘）**：
  1. 输出 logits 梯度：$\frac{\partial L}{\partial z} = \hat{y} - y = 0.75 - 1 = -0.25$；
  2. 第二层参数梯度：$\frac{\partial L}{\partial c} = \frac{\partial L}{\partial z}\cdot h = -0.25 \times 0.5 = -0.125$；$\frac{\partial L}{\partial b} = -0.25$；
  3. 传回隐藏层激活前：$\frac{\partial L}{\partial r} = \frac{\partial L}{\partial z} \cdot c \cdot (1 - h^2) = (-0.25) \times (2\ln 3) \times (1 - 0.25) = -\frac{3}{8}\ln 3 \approx -0.4120$；
  4. 第一层参数梯度：$\frac{\partial L}{\partial a} = \frac{\partial L}{\partial r}\cdot x \approx -0.4120$；$\frac{\partial L}{\partial d} \approx -0.4120$。

> **工程细节**：算 $\frac{\partial L}{\partial r}$ 时必须用前向传播时的**旧参数 $c$**，不能先更新第二层再反传第一层；且当 $|r|$ 很大时 $1 - h^2 \approx 0$，会导致深层网络梯度消失（这也是 ReLU 取代 tanh/sigmoid 成为隐藏层默认激活的原因）。

### 3.3 ★ 必背矩阵求导公式、手算推导与梯度检验

以下 5 条公式（分母布局：结果与分母同形状）覆盖 95% 的笔试推导：

$$
\frac{\partial (\mathbf{a}^T \mathbf{x})}{\partial \mathbf{x}} = \mathbf{a}, \qquad
\frac{\partial (\mathbf{x}^T A \mathbf{x})}{\partial \mathbf{x}} = (A + A^T)\mathbf{x}
$$

$$
\frac{\partial \lVert \mathbf{x} \rVert_2^2}{\partial \mathbf{x}} = 2\mathbf{x}, \qquad
\frac{\partial \operatorname{tr}(AB)}{\partial A} = B^T, \qquad
\frac{\partial \log \det(A)}{\partial A} = (A^{-1})^T
$$

#### 手算推导：$\frac{\partial (\mathbf{x}^T A \mathbf{x})}{\partial \mathbf{x}} = (A + A^T)\mathbf{x}$

笔试遇到二次型求导，千万别直接套 $2A\mathbf{x}$（只有 $A$ 对称时才成立）。掌握下面两种推导方法，以后遇到任何新矩阵表达式都能自己推出来：

- **方法一（一阶微分法，最快最通用）**：给 $\mathbf{x}$ 加微小扰动 $\boldsymbol{\delta}$，展开 $f(\mathbf{x}+\boldsymbol{\delta}) - f(\mathbf{x})$ 并只保留一阶项：
  $$
  \begin{aligned}
  (\mathbf{x}+\boldsymbol{\delta})^T A (\mathbf{x}+\boldsymbol{\delta}) - \mathbf{x}^T A \mathbf{x}
  &= \boldsymbol{\delta}^T A \mathbf{x} + \mathbf{x}^T A \boldsymbol{\delta} + \boldsymbol{\delta}^T A \boldsymbol{\delta}
  \end{aligned}
  $$
  因为 $\mathbf{x}^T A \boldsymbol{\delta}$ 是个标量，标量的转置等于自身：$\mathbf{x}^T A \boldsymbol{\delta} = (\mathbf{x}^T A \boldsymbol{\delta})^T = \boldsymbol{\delta}^T A^T \mathbf{x}$。代入合并一阶项得：
  $$
  df = \boldsymbol{\delta}^T (A + A^T)\mathbf{x} = \big((A + A^T)\mathbf{x}\big)^T \boldsymbol{\delta}
  $$
  对照梯度定义 $df = (\nabla_{\mathbf{x}} f)^T \boldsymbol{\delta}$，直接读出 $\frac{\partial (\mathbf{x}^T A \mathbf{x})}{\partial \mathbf{x}} = (A + A^T)\mathbf{x}$！
- **方法二（分量求和验算）**：$f(\mathbf{x}) = \sum_{i,j} A_{ij} x_i x_j$。对第 $k$ 个分量 $x_k$ 求偏导时，$x_k$ 既出现在 $i=k$（第一位置）也出现在 $j=k$（第二位置）：
  $$
  \frac{\partial f}{\partial x_k} = \sum_j A_{kj} x_j + \sum_i A_{ik} x_i = (A\mathbf{x})_k + (A^T\mathbf{x})_k = \big((A+A^T)\mathbf{x}\big)_k
  $$
- **数值验算**：取非对称矩阵 $A = \begin{bmatrix}1 & 2 \\ 0 & 3\end{bmatrix}$，则 $f(\mathbf{x}) = x_1^2 + 2x_1x_2 + 3x_2^2$。直接求偏导得 $\nabla f = \begin{bmatrix}2x_1 + 2x_2 \\ 2x_1 + 6x_2\end{bmatrix}$；而 $(A+A^T)\mathbf{x} = \begin{bmatrix}2 & 2 \\ 2 & 6\end{bmatrix}\begin{bmatrix}x_1 \\ x_2\end{bmatrix} = \begin{bmatrix}2x_1 + 2x_2 \\ 2x_1 + 6x_2\end{bmatrix}$，完全吻合！若错写成 $2A\mathbf{x}$，会得到 $\begin{bmatrix}2x_1+4x_2 \\ 6x_2\end{bmatrix}$，立刻出错。

**应用到线性回归正规方程**：对 $L(\mathbf{w}) = \lVert X\mathbf{w} - \mathbf{y} \rVert_2^2 = \mathbf{w}^T X^T X \mathbf{w} - 2\mathbf{y}^T X \mathbf{w} + \mathbf{y}^T\mathbf{y}$，因为 $X^T X$ 对称，直接套用上面公式得 $\nabla_{\mathbf{w}} L = 2X^T X\mathbf{w} - 2X^T\mathbf{y} = \mathbf{0} \implies \mathbf{w} = (X^TX)^{-1}X^T\mathbf{y}$。

**有限差分梯度检验（Gradient Checking）**：手写反向传播或自定义算子时，用中心差分验证解析梯度。由泰勒展开 $L(\theta \pm \epsilon\mathbf{e}_i) = L(\theta) \pm \epsilon g_i + \frac{\epsilon^2}{2} H_{ii} \pm O(\epsilon^3)$，两式相减消掉了二次项，截断误差降到 $O(\epsilon^2)$：

$$
\frac{\partial L}{\partial \theta_i} \approx \frac{L(\theta + \epsilon \mathbf{e}_i) - L(\theta - \epsilon \mathbf{e}_i)}{2\epsilon}
$$

通常用双精度浮点、取 $\epsilon = 10^{-5}$，相对误差 $< 10^{-6}$ 说明反传实现大概率无误。注意必须逐坐标或在多个非对称随机方向检验（只检单一方向可能漏掉正交方向上的错误）。

<!--lab:math-gradient-->

```python
import numpy as np

X = np.array([[1., 2.], [3., 4.]])
y = np.array([1., 2.])
w = np.array([0.5, -0.3])

loss = lambda v: 0.5 * np.mean((X @ v - y) ** 2)
grad_analytic = X.T @ (X @ w - y) / len(y)

eps = 1e-5
grad_num = np.array([
    (loss(w + eps * e) - loss(w - eps * e)) / (2 * eps)
    for e in np.eye(len(w))
])
assert np.allclose(grad_analytic, grad_num, atol=1e-7)
print("解析梯度:", grad_analytic, "数值梯度:", np.round(grad_num, 6))
```

### 3.4 ★ 梯度下降与学习率上限 $\eta < 2 / L_{\max}$

最基本的迭代更新公式：

$$
\theta_{t+1} = \theta_t - \eta \nabla_\theta L(\theta_t)
$$

#### 为什么学习率太大就会震荡发散？（$\eta < 2/L_{\max}$ 的直觉与推导）

以最简单的二次目标 $L(\theta) = \frac{1}{2}(\theta - \theta^*)^T H (\theta - \theta^*)$ 为例（$H \succ 0$，梯度 $\nabla L(\theta) = H(\theta - \theta^*)$），把误差 $\mathbf{e}_t = \theta_t - \theta^*$ 写进更新公式：

$$
\mathbf{e}_{t+1} = \mathbf{e}_t - \eta H \mathbf{e}_t = (I - \eta H)\mathbf{e}_t
$$

把 $H = U\Lambda U^T$ 正交对角化，投影到每根特征轴 $i$ 上，误差坐标完全解耦，每步只是乘以一个标量倍率 $(1 - \eta \lambda_i)$：

$$
\tilde{e}_{t+1, i} = (1 - \eta \lambda_i) \tilde{e}_{t, i}
$$

要让任意初值都能收敛到 0，必须对所有特征值都满足 $|1 - \eta \lambda_i| < 1$，即：

$$
0 < \eta < \frac{2}{\lambda_{\max}} = \frac{2}{L_{\max}}
$$

以一个曲率 $\lambda_{\max} = 4.5, \lambda_{\min} = 0.5$（条件数 $\kappa = 9$）的二次碗为例，步长上限是 $2/4.5 \approx 0.4444$：

| 学习率 $\eta$ | 陡方向倍率 $1 - 4.5\eta$ | 缓方向倍率 $1 - 0.5\eta$ | 实际表现 |
|---:|---:|---:|---|
| 0.10 | $+0.55$ | $+0.95$ | 两边都稳步缩小，但缓方向极慢 |
| 0.40 | $-0.80$ | $+0.80$ | 陡方向来回跨过谷底震荡，但振幅收敛 |
| 0.45 | $-1.025$ | $+0.775$ | 陡方向超过上限，误差每次反向放大、最终爆炸 |

- **峡谷病态直觉**：步长上限被**最陡方向 $\lambda_{\max}$** 卡死，但收敛速度却被**最缓方向 $\lambda_{\min}$** 拖慢。条件数 $\kappa = \lambda_{\max}/\lambda_{\min}$ 越大，普通梯度下降就越容易在峡谷两侧剧烈震荡、沿谷底寸步难行。
- **三种常见形态**：Batch GD（全量，稳但慢）、SGD（单样本，快但方差大）、Mini-batch SGD（工程标配，兼顾 GPU 并行与泛化噪声）。

<!--lab:math-descent-->

### 3.5 ★ Momentum、Adam 完整公式与 AdamW 对比

为了解决狭长峡谷震荡问题，现代深度学习几乎都用带一阶动量或自适应步长的优化器。

**1. 动量法（Momentum）**：对历史梯度做指数加权平均，抵消峡谷两侧正负交替的震荡、累加谷底方向一致的梯度。工程上有两种等价参数化（只需同步缩放学习率）：
- PyTorch 常见写法：$v_t = \beta v_{t-1} + g_t,\quad \theta_{t+1} = \theta_t - \eta v_t$；
- 滑动平均写法：$m_t = \beta m_{t-1} + (1-\beta) g_t,\quad \theta_{t+1} = \theta_t - \eta' m_t$（两者差一个 $(1-\beta)$ 因子）。

**2. Adam（Adaptive Moment Estimation）完整递推公式**：
令当前梯度 $g_t = \nabla_\theta L(\theta_t)$，初始 $m_0 = \mathbf{0},\ v_0 = \mathbf{0}$（默认超参 $\beta_1 = 0.9,\ \beta_2 = 0.999,\ \epsilon = 10^{-8}$）：

$$
m_t = \beta_1 m_{t-1} + (1 - \beta_1) g_t \qquad \text{（一阶矩：梯度均值/动量）}
$$

$$
v_t = \beta_2 v_{t-1} + (1 - \beta_2) g_t \odot g_t \qquad \text{（二阶矩：梯度逐元素平方均值）}
$$

$$
\hat{m}_t = \frac{m_t}{1 - \beta_1^t}, \qquad \hat{v}_t = \frac{v_t}{1 - \beta_2^t} \qquad \text{（偏差修正）}
$$

$$
\theta_{t+1} = \theta_t - \eta \frac{\hat{m}_t}{\sqrt{\hat{v}_t} + \epsilon}
$$

#### 面试高频：Adam 为什么要做 $1 - \beta^t$ 的偏差修正？

把 $m_t$ 的递推式从 $m_0 = 0$ 一路展开：

$$
m_t = (1 - \beta_1)\sum_{i=1}^{t} \beta_1^{t-i} g_i
$$

假设梯度分布平稳（$E[g_i] = g$），两边取期望并用等比数列求和公式：

$$
E[m_t] = g \cdot (1 - \beta_1) \sum_{k=0}^{t-1} \beta_1^k = g \cdot (1 - \beta_1) \cdot \frac{1 - \beta_1^t}{1 - \beta_1} = g(1 - \beta_1^t)
$$

同理 $E[v_t] = E[g^2](1 - \beta_2^t)$。因为初值设成了 0，在训练初期（$t$ 很小，尤其 $\beta_2 = 0.999$ 时），$m_t$ 和 $v_t$ 会严重偏向 0！
- **手算对比**：假设第 1 步（$t=1$）某个参数的梯度 $g_1 = -1$，$\beta_1=0.9,\ \beta_2=0.999$：
  - $m_1 = 0.1 \times (-1) = -0.1$，$v_1 = 0.001 \times (-1)^2 = 0.001$；
  - **如果不做偏差修正**：直接算 $\frac{m_1}{\sqrt{v_1}} = \frac{-0.1}{\sqrt{0.001}} \approx -3.162$，有效步长被凭空放大了 3 倍多，初期极易震荡；
  - **做了偏差修正**：$\hat{m}_1 = \frac{-0.1}{1-0.9} = -1$，$\hat{v}_1 = \frac{0.001}{1-0.999} = 1$，更新量 $\frac{\hat{m}_1}{\sqrt{\hat{v}_1}} = -1$，尺度完全正常。随着 $t$ 增大，$\beta^t \to 0$，修正因子自然趋近 1。

#### 面试高频：AdamW 和 Adam + L2 正则有什么区别？

在普通 SGD 中，给损失加上 L2 正则 $\frac{\lambda}{2}\lVert \theta \rVert_2^2$ 等价于直接做权重衰减（$\theta_{t+1} = (1-\eta\lambda)\theta_t - \eta g_t$）；但在 Adam 里两者**不等价**！直接看公式对比：

- **Adam + L2 正则**：先把正则项梯度 $\lambda \theta_t$ 混进总梯度：
  $$
  g_t^{\text{reg}} = g_t + \lambda \theta_t
  $$
  再送进 $m_t$ 和 $v_t$，最终更新式中的权重衰减项变成了 $\frac{\eta \lambda \theta_t}{\sqrt{\hat{v}_t} + \epsilon}$。结果是：**历史梯度越大的参数（$\hat{v}_t$ 大），受到的权重衰减反而越弱；历史梯度小的参数，权重衰减反而越强**，正则化效果被自适应分母扭曲了。
- **AdamW（Decoupled Weight Decay）**：把权重衰减从梯度里彻底拆出来，$m_t, v_t$ 只用纯粹的任务梯度 $g_t$ 计算，更新时单独做按比例衰减：
  $$
  \theta_{t+1} = (1 - \eta \lambda)\theta_t - \eta \frac{\hat{m}_t}{\sqrt{\hat{v}_t} + \epsilon}
  $$
  每个参数都受到一致比例 $\eta\lambda$ 的权重衰减，不再受 $\hat{v}_t$ 干扰，泛化效果和超参可调性明显优于 Adam+L2，因此成为 Transformer 和大模型训练的标配。

<!--lab:math-momentum-->

```python
import numpy as np

# 验证 Adam 偏差修正以及 Adam+L2 与 AdamW 的更新差异
g = np.array([-1.0, -0.01])   # 参数 1 梯度大，参数 2 梯度小
theta = np.array([1.0, 1.0])
beta1, beta2, lr, lam, eps = 0.9, 0.999, 0.1, 0.1, 1e-8

# Step 1: 纯 Adam (无正则) 对比有无偏差修正
m1, v1 = (1 - beta1) * g, (1 - beta2) * (g ** 2)
raw_step = m1 / (np.sqrt(v1) + eps)
corr_step = (m1 / (1 - beta1)) / (np.sqrt(v1 / (1 - beta2)) + eps)
print("t=1 未修正步幅:", np.round(raw_step, 3), "偏差修正后:", np.round(corr_step, 3))

# 对比 Adam+L2 vs AdamW 的权重衰减比例差异
g_l2 = g + lam * theta
step_l2 = g_l2 / (np.sqrt(g_l2 ** 2) + eps)       # 修正后近似符号步长，大梯度参数几乎感受不到衰减
theta_adam_l2 = theta - lr * step_l2
theta_adamw = (1 - lr * lam) * theta - lr * corr_step
print("Adam+L2 更新后:", np.round(theta_adam_l2, 4), "AdamW 更新后:", np.round(theta_adamw, 4))
```

### 3.6 面试怎么答 & 易错点

- **为什么 Batch Size 变大后通常要调大学习率？** 大 Batch 的随机梯度方差更小（方差按 $1/B$ 缩小）、更接近真实全量梯度，允许走更大一步（常用线性缩放或平方根缩放，配合初期 Warmup 防止大步长在初始陡峭区域发散）。
- **梯度为 0 一定是极小值吗？** 不一定，可能是极大值或**鞍点**（高维神经网络中几乎都是鞍点，可以通过扰动或查 Hessian 特征值符号判断）。
- **手算链式法则漏掉批量平均**：如果损失用了 `mean` 而不是 `sum`，别忘了数据梯度要除以 batch size $n$；而正则项 $\frac{\lambda}{2}\lVert \mathbf{w}\rVert_2^2$ 不随样本数缩放，改变归约方式时要同步检查 $\lambda$ 的尺度。

**章末自测**
1. 为什么 SGD 的动量项能加速收敛，同时又不会像普通梯度下降那样在狭长峡谷里剧烈震荡？
   - **答**：在峡谷两侧（高曲率方向），相邻两步梯度正负交替，指数加权平均后正负相互抵消；在谷底前进方向（低曲率方向），梯度符号一致，历史梯度不断累加，相当于有效步长放大了约 $\frac{1}{1-\beta}$ 倍。
2. 已知函数 $f(\mathbf{w}) = \frac{1}{2}\mathbf{w}^T A \mathbf{w} + \mathbf{b}^T\mathbf{w}$（$A$ 对称正定），一步到达全局最优的牛顿法更新公式是什么？
   - **答**：梯度 $g(\mathbf{w}) = A\mathbf{w} + \mathbf{b}$，Hessian $H = A$。令 $g(\mathbf{w} + \boldsymbol{\delta}) = g(\mathbf{w}) + H\boldsymbol{\delta} = \mathbf{0}$，得牛顿步 $\boldsymbol{\delta} = -H^{-1}g(\mathbf{w}) = -A^{-1}(A\mathbf{w}+\mathbf{b})$，对二次函数一步即可到达 $\mathbf{w}^* = -A^{-1}\mathbf{b}$。

---

## 第 4 章 概率基础

概率题丢分大多不是因为积分算不出来，而是**没分清条件方向（把 $P(A\mid B)$ 和 $P(B\mid A)$ 写反）**、**没看清抽样分母**，或者**把互斥当独立**。做题前先写清样本空间和分母。

### 4.1 ★ 样本空间、事件与概率公理

- **样本空间 $S$**：所有可能结果的集合；**事件 $E$**：$S$ 的子集。
- **三条公理**：
  1. 非负性：$0 \le P(E) \le 1$；
  2. 规范性：$P(S) = 1$；
  3. 可加性：若 $E_1, \dots, E_n$ 两两**互斥**（$E_i \cap E_j = \emptyset$），则 $P\left(\bigcup_{i=1}^n E_i\right) = \sum_{i=1}^n P(E_i)$。
- **一般容斥公式**：$P(A \cup B) = P(A) + P(B) - P(A \cap B)$；补集 $P(\neg A) = 1 - P(A)$。

> **口径提醒**：同一张日志表，按“每次曝光等概率抽”还是按“先等概率抽用户，再抽该用户的一条曝光”，算出来的点击率往往不同（重度用户和轻度用户行为不同）。写概率之前先确认随机抽样的单位是什么。

### 4.2 ★ 排列、组合与抽样

- **排列（有序）**：从 $n$ 个不同元素中不放回取 $r$ 个排成一列：

$$
P(n, r) = \frac{n!}{(n-r)!}
$$

- **组合（无序）**：从 $n$ 个不同元素中不放回选 $r$ 个组成集合：

$$
C(n, r) = \binom{n}{r} = \frac{n!}{r!(n-r)!}
$$

抽样题先确认两件事：**有没有顺序**，以及**放不放回**（放回时每次抽样独立且分母不变；不放回时分母每次减 1）。

#### 手算例题：不放回抽样（有序 vs 无序核对）

检索系统召回了 10 篇候选文档，其中 3 篇相关、7 篇不相关。随机不放回抽 3 篇给标注员复查，求**恰好抽到 2 篇相关文档**的概率：
- **按无序组合算（最简洁）**：总抽法 $\binom{10}{3} = \frac{10\times 9\times 8}{3\times 2\times 1} = 120$；从 3 篇相关里选 2 篇有 $\binom{3}{2} = 3$ 种，从 7 篇不相关里选 1 篇有 $\binom{7}{1} = 7$ 种，故：
  $$
  P = \frac{\binom{3}{2}\binom{7}{1}}{\binom{10}{3}} = \frac{3 \times 7}{120} = \frac{21}{120} = \frac{7}{40} = 0.175
  $$
- **按有序排列验算**：指定顺序“相关、相关、不相关”的概率为 $\frac{3}{10} \times \frac{2}{9} \times \frac{7}{8} = \frac{42}{720} = \frac{7}{120}$；因为那 1 篇不相关文档可以出现在第 1、2、3 三个位置之一（共 3 种互斥顺序），乘以 3 得 $\frac{21}{120} = \frac{7}{40}$，完全一致。
- **对比放回抽样**：若改成每次有放回地抽 3 篇，则退化为二项分布 $B(3, 0.3)$，概率为 $\binom{3}{2}(0.3)^2(0.7)^1 = 0.189$（与不放回不同！）。

<!--lab:math-pairs-->

### 4.3 ★ 条件概率、全概率与贝叶斯公式

**条件概率**：在已知事件 $B$ 发生的条件下，事件 $A$ 发生的概率（本质是把样本空间缩小到 $B$，重新归一化）：

$$
P(A \mid B) = \frac{P(A \cap B)}{P(B)}, \qquad P(B) > 0
$$

**乘法公式**：

$$
P(A \cap B) = P(A \mid B) P(B) = P(B \mid A) P(A)
$$

**全概率公式**：若 $A_1, \dots, A_n$ 构成样本空间的一个划分（两两互斥且并集为 $S$），则：

$$
P(B) = \sum_{i=1}^{n} P(B \mid A_i) P(A_i)
$$

**贝叶斯公式（Bayes' Theorem）**：

$$
P(A_k \mid B) = \frac{P(B \mid A_k) P(A_k)}{\sum_{i=1}^{n} P(B \mid A_i) P(A_i)}
$$

- $P(A_k)$：**先验概率（Prior）**，看到证据前对结果的判断；
- $P(B \mid A_k)$：**似然（Likelihood）**，如果真是 $A_k$，观察到证据 $B$ 的可能性；
- $P(A_k \mid B)$：**后验概率（Posterior）**，看到证据 $B$ 后更新的判断。

```mermaid
flowchart TD
  S["总体样本"] --> H1["真阳性 A (先验 P(A))"]
  S --> H0["真阴性 ¬A (1 - P(A))"]
  H1 --> TP["检出 B: P(B|A)·P(A)"]
  H0 --> FP["误报 B: P(B|¬A)·P(¬A)"]
  TP --> Post["后验 P(A|B) = TP / (TP + FP)"]
  FP --> Post
```

**经典手算（罕见病 / 欺诈检测陷阱）**：某种病患病率 $P(D)=0.1\%$，检测灵敏度 $P(+\mid D)=99\%$，误报率 $P(+\mid \neg D)=1\%$。一个人测出阳性，真患病的概率是多少？

$$
P(D \mid +) = \frac{0.99 \times 0.001}{0.99 \times 0.001 + 0.01 \times 0.999} = \frac{0.00099}{0.00099 + 0.00999} \approx 9.02\%
$$

并不是 99%！因为健康基数太大（先验极低），哪怕 1% 的误报率也会产生大量假阳性，淹没真阳性。

#### 工程手算：负采样训练后的线上先验赔率修正

把贝叶斯公式对正负两类分别写出再相除，证据分母 $P(x)$ 约掉，得到极其好用的**赔率形式**：

$$
\underbrace{\frac{P(Y=1 \mid x)}{P(Y=0 \mid x)}}_{\text{后验赔率}} = \underbrace{\frac{P(x \mid Y=1)}{P(x \mid Y=0)}}_{\text{似然比}} \times \underbrace{\frac{P(Y=1)}{P(Y=0)}}_{\text{先验赔率}}
$$

**例题**：训练点击率模型时，为了缓解类别不平衡，把训练集下采样成正负 1:1（训练先验 $0.5$，先验赔率 $1$）。模型对某请求输出校准概率 $0.75$（训练后验赔率 $0.75/0.25 = 3$）。已知线上真实点击率是 $10\%$（线上先验赔率 $0.1/0.9 = 1/9$），假设类内特征分布不变，该请求在线上的真实点击概率是多少？
- 先从训练分布反推似然比：$\text{LR} = 3 / 1 = 3$；
- 乘以线上先验赔率得线上后验赔率：$3 \times \frac{1}{9} = \frac{1}{3}$；
- 转回概率：$p_{\text{online}} = \frac{1/3}{1 + 1/3} = \mathbf{0.25}$（25%，而不是直接拿训练输出 75% 去上线！）。

<!--lab:math-bayes-->

### 4.4 ★ 独立与互斥

**独立（Independent）**：知道 $B$ 发生与否，完全不改变 $A$ 的概率：

$$
P(A \cap B) = P(A)P(B) \iff P(A \mid B) = P(A)
$$

**互斥（Mutually Exclusive）**：两个事件不能同时发生：

$$
P(A \cap B) = 0
$$

- **必考辨析**：只要 $P(A) > 0$ 且 $P(B) > 0$，**互斥和独立水火不容**！互斥说明 $A$ 发生时 $B$ 绝对不会发生（$P(B \mid A) = 0 \neq P(B)$），它们不仅不独立，反而是极度负相关的。

#### 面试高频反例：两两独立 $\neq$ 相互独立（两枚硬币反例）

三个事件 $A, B, C$ 满足**相互独立**，除了两两独立之外，还必须满足 $P(A \cap B \cap C) = P(A)P(B)P(C)$。

**手算反例**：抛两枚独立且公平的硬币，样本空间 $\{HH, HT, TH, TT\}$ 各占 $1/4$。定义三个事件：
- $A = \{HH, HT\}$（第 1 枚正面），$P(A) = 1/2$；
- $B = \{HH, TH\}$（第 2 枚正面），$P(B) = 1/2$；
- $C = \{HH, TT\}$（两枚结果相同），$P(C) = 1/2$。

逐对检验交集：
- $A \cap B = \{HH\} \implies P(A \cap B) = \frac{1}{4} = P(A)P(B)$；
- $A \cap C = \{HH\} \implies P(A \cap C) = \frac{1}{4} = P(A)P(C)$；
- $B \cap C = \{HH\} \implies P(B \cap C) = \frac{1}{4} = P(B)P(C)$。

三对全部两两独立！但看三者同时发生：$A \cap B \cap C = \{HH\}$，所以：

$$
P(A \cap B \cap C) = \frac{1}{4} \neq \frac{1}{8} = P(A)P(B)P(C)
$$

一旦知道了 $A$ 和 $B$，就 100% 确定 $C$ 必然发生，因此三者**不相互独立**。在特征工程中同理：两个特征各自单独看与标签无关，组合起来（异或/交互特征）却可能完全决定标签。

<!--lab:math-independent-->

### 4.5 ★ 朴素贝叶斯手算例题 & 面试易错点

**朴素贝叶斯“朴素”在哪里？** 假设给定类别 $Y$ 时，各特征 $X_1, \dots, X_d$ **条件独立**：

$$
P(X_1, \dots, X_d \mid Y) = \prod_{j=1}^{d} P(X_j \mid Y)
$$

从而避免估计指数级的联合概率表，只需单独统计每个特征在各类下的边缘条件概率。

#### 手算例题：朴素贝叶斯垃圾邮件分类

已知历史邮件统计如下：
- 先验概率：$P(\text{垃圾}) = 0.4$，$P(\text{正常}) = 0.6$；
- 垃圾邮件中词频：$P(\text{“中奖”} \mid \text{垃圾}) = 0.5$，$P(\text{“免费”} \mid \text{垃圾}) = 0.4$；
- 正常邮件中词频：$P(\text{“中奖”} \mid \text{正常}) = 0.05$，$P(\text{“免费”} \mid \text{正常}) = 0.1$。

现在收到一封同时包含“中奖”和“免费”的邮件，计算它是垃圾邮件的后验概率：
1. **算两类未归一化后验（先验 × 条件独立似然）**：
   - 垃圾：$P(\text{垃圾}) P(\text{中奖}\mid\text{垃圾}) P(\text{免费}\mid\text{垃圾}) = 0.4 \times 0.5 \times 0.4 = 0.08$；
   - 正常：$P(\text{正常}) P(\text{中奖}\mid\text{正常}) P(\text{免费}\mid\text{正常}) = 0.6 \times 0.05 \times 0.1 = 0.003$。
2. **归一化得后验概率**：
   $$
   P(\text{垃圾} \mid \text{中奖}, \text{免费}) = \frac{0.08}{0.08 + 0.003} = \frac{80}{83} \approx 96.39\%
   $$

**两个高频追问**：
- **遇到训练集没出现过的词怎么办？** 直接乘 0 会让整个后验归零，必须用**拉普拉斯平滑（Laplace Smoothing）**：分子加 1、分母加词表大小 $V$，本质上是给多项分布加了对称 Dirichlet 先验。
- **如果加入一个完全重复的特征会怎样？** 比如把“免费”复制成两列，朴素贝叶斯会把它当两条独立证据乘两遍，把后验概率推得过度极端。
- **生成模型 vs 判别模型**：生成模型学联合分布 $P(X, Y) = P(X\mid Y)P(Y)$（如朴素贝叶斯、GMM、扩散模型），判别模型直接学条件分布 $P(Y \mid X)$（如逻辑回归、SVM、大多数分类神经网络）。

**章末自测（条件概率分母经典陷阱）**
4 张卡片中有 2 张点击（B、D）、2 张未点击（A、C），不放回随机抽 2 张：
1. 已知“**至少有 1 张点击**”，求两张都点击的概率；
2. 已知“**第 1 张是点击**”，求两张都点击的概率。
- **答**：两问分子相同（都是同时抽到 B、D），但条件决定的分母完全不同！
  - 第 1 问：6 种无序组合中，只有 `{A, C}` 全未点，剩下 5 种满足“至少 1 张点击”，其中只有 `{B, D}` 满足两张都点，概率为 **$1/5$**；
  - 第 2 问：第 1 张已经抽走一张点击卡，剩下 3 张里只有 1 张点击卡，概率为 **$1/3$**。

---

## 第 5 章 随机变量、期望与方差

这一章是笔试计算题的主力。核心套路只有两句：**期望看线性性（永远能拆，不需要独立），方差看协方差（独立或不相关才能直接加）**。

### 5.1 ★ 随机变量、PMF / PDF 与 CDF

随机变量 $X$ 把样本空间里的每个结果映射成一个实数。

- **离散型**：用概率质量函数（PMF）$p(x) = P(X = x)$ 描述，满足 $\sum_x p(x) = 1$。
- **连续型**：用概率密度函数（PDF）$f(x) \ge 0$ 描述，满足 $\int_{-\infty}^{+\infty} f(x)\,dx = 1$。
  - **两个常考误区**：连续随机变量在**单点的概率永远为 0**（$P(X=x)=0$）；且**密度值 $f(x)$ 可以大于 1**（比如 $U(0, 0.2)$ 的密度恒为 5），只有区间积分 $\int_a^b f(x)\,dx$ 才是概率。
- **累积分布函数（CDF）**：$F(x) = P(X \le x)$，单调不减，左极限 0、右极限 1；连续型满足 $f(x) = F'(x)$，且 $P(a < X \le b) = F(b) - F(a)$。

### 5.2 ★ 期望、线性性与指示随机变量

$$
\text{离散：} E[X] = \sum_i x_i p(x_i), \qquad
\text{连续：} E[X] = \int_{-\infty}^{+\infty} x f(x)\,dx
$$

**期望的线性性（永远成立，完全不要求独立！）**：

$$
E[aX + bY + c] = aE[X] + bE[Y] + c
$$

#### 手算例题：指示随机变量（Indicator Random Variable）破题法

笔试遇到“求一堆复杂随机事件发生的**期望个数**”，直接算分布往往极其繁琐；正确做法是拆成一堆 0/1 **指示变量** $I_i$ 之和，利用 $E[I_i] = P(\text{事件 }i\text{ 发生})$ 和期望线性性一秒出答案：

- **例 1（经典帽子匹配 / 洗牌不动点）**：把 $n$ 份不同的简历完全随机打乱后发给 $n$ 位面试官（每人一份），求恰好拿到自己原本那份简历的期望人数。
  - 令 $I_i = 1$ 表示第 $i$ 位面试官拿到自己的简历，否则为 0，则总人数 $X = \sum_{i=1}^n I_i$；
  - 对任意一位面试官 $i$，他拿到自己简历的概率都是 $P(I_i = 1) = \frac{1}{n}$，故 $E[I_i] = \frac{1}{n}$；
  - 虽然 $I_1, \dots, I_n$ 之间**并不独立**（前 $n-1$ 个人都拿对了，第 $n$ 个人必拿对），但期望线性性不要求独立：
    $$
    E[X] = \sum_{i=1}^{n} E[I_i] = n \cdot \frac{1}{n} = 1
    $$
  - 无论 $n = 10$ 还是 $n = 10{,}000$，期望人数永远是 **1**！

- **例 2（随机森林 Bootstrap 的 36.8% 袋外样本由来）**：从 $n$ 条样本中有放回独立抽取 $n$ 次构成一个训练集，平均有多少条样本一次都没被抽到？
  - 令 $I_i = 1$ 表示第 $i$ 条样本在 $n$ 次抽样中全都没被抽中。单次不被抽中的概率是 $1 - \frac{1}{n}$，连续 $n$ 次都没被抽中的概率是 $(1 - \frac{1}{n})^n$；
  - 由期望线性性，平均漏掉的样本数 $E[\sum_{i=1}^n I_i] = n(1 - \frac{1}{n})^n$，漏掉比例为 $(1 - \frac{1}{n})^n \xrightarrow{n\to\infty} e^{-1} \approx 36.8\%$！这就是随机森林 OOB（Out-of-Bag）样本占比约 1/3 的数学来源。

<!--lab:math-moment-->

### 5.3 ★ 方差、协方差与相关系数

**方差（Variance）**：衡量随机变量围绕均值的波动幅度：

$$
\operatorname{Var}(X) = E\big[(X - E[X])^2\big] = E[X^2] - (E[X])^2
$$

标准差 $\sigma_X = \sqrt{\operatorname{Var}(X)}$，与 $X$ 同量纲。缩放性质：$\operatorname{Var}(aX + b) = a^2 \operatorname{Var}(X)$（整体平移不改波动，乘常数方差乘平方）。

**协方差（Covariance）与皮尔逊相关系数**：

$$
\operatorname{Cov}(X, Y) = E\big[(X - E[X])(Y - E[Y])\big] = E[XY] - E[X]E[Y]
$$

$$
\rho_{XY} = \frac{\operatorname{Cov}(X, Y)}{\sigma_X \sigma_Y} \in [-1, 1]
$$

（几何上，$\rho_{XY}$ 就是两个中心化随机向量的余弦相似度，因此天然落在 $[-1, 1]$ 且对正数倍缩放不变。）

**线性组合的方差**：

$$
\operatorname{Var}(aX + bY) = a^2 \operatorname{Var}(X) + b^2 \operatorname{Var}(Y) + 2ab\operatorname{Cov}(X, Y)
$$

- 当 $X, Y$ 正相关（$\operatorname{Cov} > 0$）时，做**和**会放大波动，做**差**反而会抵消共同波动（这也是 A/B 测试中配对检验和 CUPED 方差缩减的核心思想）；
- 当 $X, Y$ 独立（或不相关）时，$\operatorname{Cov}(X, Y) = 0$，此时 $\operatorname{Var}(X \pm Y) = \operatorname{Var}(X) + \operatorname{Var}(Y)$（注意：**减号出来也是加号**！）。

<!--lab:math-covariance-->

### 5.4 ★ 独立、不相关、全期望与全方差

**独立 vs 不相关**：
- **独立 $\implies$ 不相关**（联合分布可分解 $\implies E[XY] = E[X]E[Y] \implies \operatorname{Cov}(X,Y)=0$）；
- **不相关 $\not\implies$ 独立**：协方差只度量**线性**相关性。经典反例：设 $X \sim U(-1, 1)$，$Y = X^2$，对称性给出 $E[X] = 0,\ E[XY] = E[X^3] = 0$，故 $\operatorname{Cov}(X, Y) = 0$（不相关），但 $Y$ 完全由 $X$ 决定，强烈依赖。
- **重要特例**：对**联合正态分布**，不相关等价于独立（注意：仅各自边缘正态不够，必须联合正态）。

**全期望公式（Law of Total Expectation）**：先按组 $Y$ 求组内均值，再对组按概率加权平均：

$$
E[X] = E\big[E[X \mid Y]\big]
$$

**全方差公式（Law of Total Variance）**：总方差 = 组内平均方差 + 组间均值的方差：

$$
\operatorname{Var}(X) = \underbrace{E\big[\operatorname{Var}(X \mid Y)\big]}_{\text{组内无法解释的波动}} + \underbrace{\operatorname{Var}\big(E[X \mid Y]\big)}_{\text{分组解释掉的波动}}
$$

#### 手算例题：全期望与全方差数值计算

某内容 App 有两个流量渠道（$Y$）：渠道 A 占 60% 流量，用户单次停留时长均值 10 分钟、方差 16；渠道 B 占 40% 流量，停留时长均值 20 分钟、方差 25。求全站用户的平均停留时长和总方差：
1. **全期望**：
   $$
   E[X] = 0.6 \times 10 + 0.4 \times 20 = 6 + 8 = 14\text{（分钟）}
   $$
2. **组内平均方差** $E[\operatorname{Var}(X \mid Y)]$：
   $$
   E[\operatorname{Var}(X \mid Y)] = 0.6 \times 16 + 0.4 \times 25 = 9.6 + 10 = 19.6
   $$
3. **组间均值的方差** $\operatorname{Var}(E[X \mid Y])$：随机变量 $E[X\mid Y]$ 以 0.6 概率取 10、以 0.4 概率取 20，其均值为 14，故：
   $$
   \operatorname{Var}(E[X \mid Y]) = 0.6 \times (10 - 14)^2 + 0.4 \times (20 - 14)^2 = 9.6 + 14.4 = 24.0
   $$
4. **总方差**：
   $$
   \operatorname{Var}(X) = 19.6 + 24.0 = 43.6
   $$

> **一眼排错**：绝不能直接把两个渠道的方差做加权平均（19.6），那样漏掉了两个渠道均值相差 10 分钟带来的巨大组间波动（24.0）！在决策树回归和方差解释率 $R^2$ 中，分裂特征 $Y$ 的本质就是尽量让第二项 $\operatorname{Var}(E[X\mid Y])$ 最大、让残余组内方差 $E[\operatorname{Var}(X\mid Y)]$ 最小。

<!--lab:math-split-->

```python
import numpy as np

# 反例验证：Y = X^2 与 X 强相关但协方差为 0
rng = np.random.default_rng(42)
x = rng.uniform(-1, 1, size=200_000)
y = x ** 2
print("Cov(X, X^2) ≈", round(np.cov(x, y)[0, 1], 4))  # 接近 0
```

### 5.5 ★ Jensen 不等式与常见陷阱

**Jensen 不等式**：若 $g(x)$ 是**凸函数**（$g''(x) \ge 0$，如 $x^2,\ e^x,\ 1/x\ (x>0)$），则：

$$
E[g(X)] \ge g(E[X])
$$

若 $g(x)$ 是**凹函数**（$g''(x) \le 0$，如 $\log x,\ \sqrt{x}$），不等号反向：$E[g(X)] \le g(E[X])$。

- **切线直觉证明（3 行记住方向）**：凸函数的图像永远在任意一点切线的**上方**。在均值 $\mu = E[X]$ 处作切线 $L(x) = g(\mu) + g'(\mu)(x - \mu)$，则对所有 $x$ 都有：
  $$
  g(x) \ge g(\mu) + g'(\mu)(x - \mu)
  $$
  把随机变量 $X$ 代入并两边取期望，因为 $E[X - \mu] = 0$，切线斜率项直接消失，立刻得到 $E[g(X)] \ge g(\mu) = g(E[X])$！
- **数值反例（别把期望直接塞进非线性函数）**：设 $X$ 等概率取 $1$ 和 $3$，均值 $E[X] = 2$：
  - 凸函数 $g(x) = 1/x$：$E[1/X] = \frac{1 + 1/3}{2} = \frac{2}{3} \approx 0.667 > 0.5 = \frac{1}{E[X]}$（工程里“先算各批吞吐率再平均”不等于“总任务除以总耗时”）；
  - 凹函数 $g(x) = \log_2 x$：$E[\log_2 X] = \frac{0 + \log_2 3}{2} \approx 0.792 < 1 = \log_2 E[X]$（变分推断推导 ELBO、信息论证明 KL 散度非负，靠的都是凹函数的 Jensen 不等式）。

**本章 3 个高频陷阱**：
1. **$E[XY] = E[X]E[Y]$** 仅在不相关/独立时成立，不能无条件拆开；
2. **$\operatorname{Var}(X - Y) = \operatorname{Var}(X) + \operatorname{Var}(Y)$**（独立时是相加不是相减）；
3. **一般 $E[g(X)] \neq g(E[X])$**（只有线性函数 $g(x)=ax+b$ 才永远相等）。

#### 工程延伸：逆倾向加权（IPW / 重要性采样）为什么会方差爆炸？

在推荐纠偏和强化学习离线评估（Off-Policy Evaluation）中，若样本以概率 $\pi \in (0, 1]$ 被曝光（指示变量 $I \sim \operatorname{Bernoulli}(\pi)$），观测到固定收益 $y$ 时用 $C = \frac{I \cdot y}{\pi}$ 作为无偏估计：
- **无偏性**：$E[C] = \frac{E[I]\cdot y}{\pi} = \frac{\pi y}{\pi} = y$；
- **方差推导**：$E[C^2] = \frac{E[I^2]y^2}{\pi^2} = \frac{\pi y^2}{\pi^2} = \frac{y^2}{\pi}$，故：
  $$
  \operatorname{Var}(C) = \frac{y^2}{\pi} - y^2 = y^2\left(\frac{1}{\pi} - 1\right)
  $$
当曝光概率 $\pi = 0.01$ 时，单条样本的方差高达 $99 y^2$！这就是为什么离线策略评估里一旦出现极小的倾向分 $\pi$，必须做权重截断（Clipping，如 PPO 中的 clip）或用自归一化重要性采样（SNIPS），用少量偏差换取方差大幅下降。

**章末自测**
1. 独立有放回抽 2 条点击记录取均值 $\bar{Y} = \frac{Y_1 + Y_2}{2}$；如果为了省事，只抽 1 条并把它复制一遍算均值，期望和方差分别怎么变？
   - **答**：期望不变（都是 $p$）；独立抽两条的方差是 $\frac{\operatorname{Var}(Y_1)+\operatorname{Var}(Y_2)}{4} = \frac{\sigma^2}{2}$；复制一遍时 $\operatorname{Cov}(Y_1, Y_1) = \sigma^2$，方差是 $\frac{\sigma^2 + \sigma^2 + 2\sigma^2}{4} = \sigma^2$（翻倍，复制样本不带来任何新信息）。
2. 已知 $E[X] = 3,\ \operatorname{Var}(X) = 4$，求 $E[X^2]$ 和 $\operatorname{Var}(2X - 5)$。
   - **答**：$E[X^2] = \operatorname{Var}(X) + (E[X])^2 = 4 + 9 = 13$；$\operatorname{Var}(2X - 5) = 2^2 \operatorname{Var}(X) = 16$。

---

## 第 6 章 常见分布

面试一般不考手默复杂密度函数，核心是**根据业务场景认出分布、会推并背熟期望方差、掌握分布之间的近似与极限关系、能用中心极限定理手算 A/B 测试样本量与置信区间**。

### 6.1 ★ 常见分布速查表

| 分布 | 记号 | 期望 $E[X]$ | 方差 $\operatorname{Var}(X)$ | 典型场景 |
|---|---|---|---|---|
| 伯努利 | $X \sim \operatorname{Bernoulli}(p)$ | $p$ | $p(1-p)$ | 单次点击/转化（0 或 1） |
| 二项 | $X \sim B(n, p)$ | $np$ | $np(1-p)$ | 固定 $n$ 次独立曝光中的总点击数 |
| 几何 | $X \sim \operatorname{Geom}(p)$ | $\frac{1}{p}$ | $\frac{1-p}{p^2}$ | 独立重复试验直到首次成功的次数 |
| 泊松 | $X \sim \operatorname{Poisson}(\lambda)$ | $\lambda$ | $\lambda$ | 单位时间内到达的请求数、报错数 |
| 均匀 | $X \sim U(a, b)$ | $\frac{a+b}{2}$ | $\frac{(b-a)^2}{12}$ | 随机数生成、区间等可能采样 |
| 指数 | $X \sim \operatorname{Exp}(\lambda)$ | $\frac{1}{\lambda}$ | $\frac{1}{\lambda^2}$ | 两次请求之间的等待时间（无记忆性） |
| 正态 | $X \sim N(\mu, \sigma^2)$ | $\mu$ | $\sigma^2$ | 测量噪声、大样本均值的近似分布 |

### 6.2 ★ 离散分布：伯努利、二项与泊松（含期望方差与极限推导）

**1. 伯努利分布 $\operatorname{Bernoulli}(p)$**：单次试验 $X \in \{0, 1\}$，$P(X=1)=p,\ P(X=0)=1-p$。
- **期望与方差推导**：$E[X] = 1\cdot p + 0\cdot(1-p) = p$；因为 $X^2 = X$，所以 $E[X^2] = E[X] = p$，立刻得 $\operatorname{Var}(X) = E[X^2] - (E[X])^2 = p - p^2 = p(1-p)$。

**2. 二项分布 $B(n, p)$**：做 $n$ 次独立同分布伯努利试验，总成功次数 $X = \sum_{i=1}^n X_i$ 的概率质量函数为：

$$
P(X = k) = \binom{n}{k} p^k (1-p)^{n-k}, \qquad k = 0, 1, \dots, n
$$

- **期望与方差推导**：直接利用 $X = \sum_{i=1}^n X_i$ 的独立性，$E[X] = \sum_{i=1}^n E[X_i] = np$，$\operatorname{Var}(X) = \sum_{i=1}^n \operatorname{Var}(X_i) = np(1-p)$。
- **区分停止规则**：固定试验次数 $n$ 看成功次数是二项分布；一直试到**首次成功**所需的次数则是**几何分布** $P(T=k) = (1-p)^{k-1}p\ (k=1,2,\dots)$，其期望 $E[T] = \sum_{k=0}^\infty P(T > k) = \sum_{k=0}^\infty (1-p)^k = \frac{1}{p}$。

<!--lab:math-binomial-->

**3. 泊松分布 $\operatorname{Poisson}(\lambda)$ 与二项极限推导**：

$$
P(X = k) = \frac{\lambda^k e^{-\lambda}}{k!}, \qquad k = 0, 1, 2, \dots
$$

- **为什么二项分布 $n$ 大 $p$ 小能用泊松近似？（极限推导）**
  设 $n \to \infty$、$p \to 0$，且保持 $np = \lambda$ 为常数（即 $p = \lambda / n$）。把二项概率展开：
  $$
  \begin{aligned}
  \binom{n}{k} p^k (1-p)^{n-k}
  &= \frac{n(n-1)\cdots(n-k+1)}{k!} \left(\frac{\lambda}{n}\right)^k \left(1 - \frac{\lambda}{n}\right)^{n-k} \\
  &= \underbrace{\frac{n}{n}\cdot\frac{n-1}{n}\cdots\frac{n-k+1}{n}}_{\to\ 1} \cdot \frac{\lambda^k}{k!} \cdot \underbrace{\left(1 - \frac{\lambda}{n}\right)^n}_{\to\ e^{-\lambda}} \cdot \underbrace{\left(1 - \frac{\lambda}{n}\right)^{-k}}_{\to\ 1} \\
  &\xrightarrow{n\to\infty} \frac{\lambda^k e^{-\lambda}}{k!}
  \end{aligned}
  $$
- **泊松分布期望与方差推导（移位求和法）**：
  $$
  E[X] = \sum_{k=1}^{\infty} k \frac{\lambda^k e^{-\lambda}}{k!} = \lambda \sum_{k=1}^{\infty} \frac{\lambda^{k-1} e^{-\lambda}}{(k-1)!} = \lambda \cdot 1 = \lambda
  $$
  同理算二阶下降矩：
  $$
  E[X(X-1)] = \sum_{k=2}^{\infty} k(k-1)\frac{\lambda^k e^{-\lambda}}{k!} = \lambda^2 \sum_{k=2}^{\infty} \frac{\lambda^{k-2} e^{-\lambda}}{(k-2)!} = \lambda^2
  $$
  因此 $E[X^2] = E[X(X-1)] + E[X] = \lambda^2 + \lambda$，立得 $\operatorname{Var}(X) = E[X^2] - (E[X])^2 = \lambda$。
- **工程诊断**：泊松分布的显著特征是**均值等于方差**。如果线上接口每秒请求数的方差远大于均值（过离散），说明流量存在突发聚集或不同时段速率混杂，不能直接套纯泊松假设。

<!--lab:math-poisson-->

### 6.3 ★ 连续分布：均匀、指数与正态（含无记忆性与逆变换证明）

**1. 均匀分布 $U(a, b)$**：密度 $f(x) = \frac{1}{b-a}\ (a \le x \le b)$。
- **期望与方差推导**：先看标准均匀 $U \sim U(0, 1)$，$E[U] = \int_0^1 u\,du = \frac{1}{2}$，$E[U^2] = \int_0^1 u^2\,du = \frac{1}{3}$，故 $\operatorname{Var}(U) = \frac{1}{3} - \frac{1}{4} = \frac{1}{12}$。再由线性变换 $X = a + (b-a)U$ 立刻得 $E[X] = \frac{a+b}{2}$、$\operatorname{Var}(X) = \frac{(b-a)^2}{12}$。

**2. 指数分布 $\operatorname{Exp}(\lambda)$**：若事件按速率 $\lambda$ 泊松到达，则相邻两次事件的等待时间 $X$ 满足 $P(X > t) = P(\text{时间 }t\text{ 内零到达}) = e^{-\lambda t}$。由此得 CDF $F(t) = 1 - e^{-\lambda t}\ (t \ge 0)$，求导得 PDF $f(t) = \lambda e^{-\lambda t}$。
- **无记忆性证明**：对任意 $s, t \ge 0$：
  $$
  P(X > s + t \mid X > s) = \frac{P(X > s + t \cap X > s)}{P(X > s)} = \frac{P(X > s + t)}{P(X > s)} = \frac{e^{-\lambda(s+t)}}{e^{-\lambda s}} = e^{-\lambda t} = P(X > t)
  $$
  直觉上：已经等了 $s$ 分钟，接下来还要再等超过 $t$ 分钟的概率，和刚来时一模一样。
- **期望与方差推导（分部积分）**：
  $$
  E[X] = \int_0^\infty x\lambda e^{-\lambda x}\,dx = \Big[-x e^{-\lambda x}\Big]_0^\infty + \int_0^\infty e^{-\lambda x}\,dx = \frac{1}{\lambda}
  $$
  同样分部积分得 $E[X^2] = \int_0^\infty x^2 \lambda e^{-\lambda x}\,dx = \frac{2}{\lambda} E[X] = \frac{2}{\lambda^2}$，故 $\operatorname{Var}(X) = \frac{2}{\lambda^2} - \frac{1}{\lambda^2} = \frac{1}{\lambda^2}$。

#### 面试高频证明：逆变换采样（Inverse Transform Sampling）

计算机底层通常只能生成均匀随机数 $U \sim U(0, 1)$，怎样生成任意目标分布（CDF 为严格递增连续函数 $F$）的样本？令 $X = F^{-1}(U)$ 即可！证明只需一行：

$$
P(X \le x) = P\big(F^{-1}(U) \le x\big) = P\big(U \le F(x)\big) = F(x)
$$

（第二步利用 $F$ 严格单调递增，两边同时作用 $F$ 不等号方向不变；第三步因为 $F(x) \in [0,1]$ 且 $U \sim U(0,1)$，均匀分布落在 $[0, u]$ 的概率就是 $u$。）
- **手算应用到指数分布**：令 $U = F(X) = 1 - e^{-\lambda X}$，反解得 $X = -\frac{1}{\lambda}\ln(1 - U)$（由于 $1-U$ 与 $U$ 同分布，代码里也常写成 $-\frac{1}{\lambda}\ln U$，注意防 $U=0$）。

<!--lab:math-wait-->

**3. 正态（高斯）分布 $N(\mu, \sigma^2)$**：

$$
f(x) = \frac{1}{\sqrt{2\pi}\sigma} \exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)
$$

- **68-95-99.7 法则**：约 68.3% 落在 $\mu \pm \sigma$，95.4% 落在 $\mu \pm 2\sigma$（严格 95% 对应 $\pm 1.96\sigma$），99.7% 落在 $\mu \pm 3\sigma$。
- **线性封闭性**：多个独立正态随机变量的线性组合仍是正态分布；标准化 $Z = \frac{X-\mu}{\sigma} \sim N(0, 1)$。
- 增大 $\sigma$ 时，密度曲线变矮变宽，总面积恒为 1（概率质量从中心摊到了两端尾部）。
- **面试经典加分推导：为什么正态归一化常数是 $\frac{1}{\sqrt{2\pi}}$？**
  记 $I = \int_{-\infty}^{+\infty} e^{-x^2/2}\,dx$，把 $I^2$ 写成二维二重积分并换极坐标（$x^2+y^2=r^2,\ dx\,dy = r\,dr\,d\theta$）：
  $$
  I^2 = \int_{-\infty}^{+\infty}\int_{-\infty}^{+\infty} e^{-(x^2+y^2)/2}\,dx\,dy = \int_0^{2\pi} d\theta \int_0^\infty r e^{-r^2/2}\,dr = 2\pi \Big[-e^{-r^2/2}\Big]_0^\infty = 2\pi
  $$
  开根号立得 $I = \sqrt{2\pi}$，故密度前必须乘 $\frac{1}{\sqrt{2\pi}}$！

#### 拓展手算：连续随机变量的非线性变换（雅可比法则）

设 $X \sim U(0, 4)$（密度 $f_X(x) = 1/4$），求 $Y = (X - 2)^2$ 的概率密度 $f_Y(y)$。千万别直接把 $x = 2 + \sqrt{y}$ 代进原密度！正确做法是用 **CDF 求导法**：
1. 确定值域：$Y \in [0, 4]$；
2. 写 CDF：$F_Y(y) = P((X-2)^2 \le y) = P(2 - \sqrt{y} \le X \le 2 + \sqrt{y})$。区间长度为 $2\sqrt{y}$，在 $U(0,4)$ 下的概率为：
   $$
   F_Y(y) = \frac{2\sqrt{y}}{4} = \frac{\sqrt{y}}{2}
   $$
3. 对 $y$ 求导得密度：$f_Y(y) = F_Y'(y) = \frac{1}{4\sqrt{y}}\ (0 < y \le 4)$。它既包含了两个反解来源（$2\pm\sqrt{y}$），又自动乘上了微元宽度缩放因子（雅可比 $\left|\frac{dx}{dy}\right| = \frac{1}{2\sqrt{y}}$）。

<!--lab:math-normal-->

### 6.4 ★ 大数定律、中心极限定理与 A/B 测试样本量手算

设 $X_1, \dots, X_n$ 独立同分布（i.i.d.），均值为 $\mu$、有限方差为 $\sigma^2$，样本均值 $\bar{X} = \frac{1}{n}\sum_{i=1}^n X_i$。容易算出 $E[\bar{X}] = \mu$，$\operatorname{Var}(\bar{X}) = \frac{\sigma^2}{n}$。

- **大数定律（LLN）**：管**收敛位置**。当 $n \to \infty$ 时，样本均值依概率收敛到真实均值 $\bar{X} \xrightarrow{P} \mu$。
  - 3 行简证（切比雪夫不等式）：对任意 $\epsilon > 0$，$P(|\bar{X} - \mu| \ge \epsilon) \le \frac{\operatorname{Var}(\bar{X})}{\epsilon^2} = \frac{\sigma^2}{n\epsilon^2} \xrightarrow{n\to\infty} 0$。这就是蒙特卡洛采样能用样本平均估期望的数学根基。
- **中心极限定理（CLT）**：管**波动形状**。不管原始分布 $X_i$ 长什么样（0/1 伯努利、偏态、均匀都行），只要方差有限，当 $n$ 足够大时，标准化后的样本均值近似服从标准正态分布：

$$
\frac{\bar{X} - \mu}{\sigma / \sqrt{n}} \xrightarrow{d} N(0, 1) \quad \Longleftrightarrow \quad \bar{X} \approx N\left(\mu, \frac{\sigma^2}{n}\right)
$$

> **核心推论**：样本均值的标准误（Standard Error）是 $\sigma / \sqrt{n}$。想把 A/B 测试的估计误差缩小一半，样本量必须扩大到 **4 倍**。

#### 完整手算例题：用 CLT 计算 A/B 测试样本量与置信区间

**场景**：某商品详情页当前基准转化率 $p_0 = 10\%$，产品团队上线新设计，期望检测出 **1% 的绝对提升**（即 $p_1 = 11\%$，相对提升 10%）。要求双侧显著性水平 $\alpha = 0.05$（对应 $z_{\alpha/2} = 1.96$）、统计功效 $1 - \beta = 80\%$（对应 $z_\beta = 0.84$）。实验组和对照组等流量拆分，**每组至少需要多少用户？**

1. **公式来源**：由 CLT，实验组与对照组样本转化率之差 $\Delta = \hat{p}_1 - \hat{p}_0$ 近似服从正态分布，方差为 $\frac{p_0(1-p_0) + p_1(1-p_1)}{n}$。为了在原假设下误拒率 $\le \alpha$ 且在备择假设下检出率 $\ge 1-\beta$，均值差 $|p_1 - p_0|$ 至少要拉开 $(z_{\alpha/2} + z_\beta)$ 倍标准误，即每组样本量公式为：
   $$
   n \approx \frac{(z_{\alpha/2} + z_\beta)^2 \big[p_0(1-p_0) + p_1(1-p_1)\big]}{(p_1 - p_0)^2}
   $$
2. **逐项代入手算**：
   - $(z_{\alpha/2} + z_\beta)^2 = (1.96 + 0.84)^2 = 2.8^2 = 7.84$；
   - $p_0(1-p_0) + p_1(1-p_1) = 0.10 \times 0.90 + 0.11 \times 0.89 = 0.09 + 0.0979 = 0.1879$；
   - $(p_1 - p_0)^2 = (0.01)^2 = 0.0001$；
   - 每组样本量：
     $$
     n \approx \frac{7.84 \times 0.1879}{0.0001} \approx 14{,}731\text{ 人}
     $$
   两组合计约需 **29,462 人**。注意如果把最小可检测效应（MDE）从 1% 缩小到 0.5%，分母缩小 4 倍，所需样本量立刻飙升到每组近 6 万人！
3. **顺手算一次 95% 置信区间**：若实验跑了一半，实验组累计 $n = 10{,}000$ 人、有 1,050 人转化（$\hat{p} = 0.105$），标准误 $\text{SE} = \sqrt{\frac{0.105 \times 0.895}{10000}} \approx 0.00307$，95% 置信区间为：
   $$
   0.105 \pm 1.96 \times 0.00307 = [9.90\%,\ 11.10\%]
   $$
   区间还包含基准值 $10\%$，目前不能宣布统计显著，应按原计划跑满样本量。

<!--lab:math-sampling-->

```python
import numpy as np

z_alpha2, z_beta = 1.96, 0.84
p0, p1 = 0.10, 0.11
n_per_group = ((z_alpha2 + z_beta) ** 2 * (p0 * (1 - p0) + p1 * (1 - p1))) / (p1 - p0) ** 2
p_hat, n_obs = 0.105, 10_000
se = np.sqrt(p_hat * (1 - p_hat) / n_obs)
ci = (p_hat - 1.96 * se, p_hat + 1.96 * se)
print(f"每组样本量 ≈ {n_per_group:.0f}, 95% CI = [{ci[0]:.4f}, {ci[1]:.4f}]")
```

### 6.5 分布之间的关系与面试易错点

- **伯努利 → 二项 → 泊松 / 正态**：$n$ 个独立伯努利之和是二项；$n$ 大 $p$ 小用泊松近似；$np$ 和 $n(1-p)$ 都较大（工程常看 $\ge 10$）时可用正态近似。
- **泊松与指数**：单位时间发生次数服从 $\operatorname{Poisson}(\lambda)$ $\iff$ 相邻事件间隔时间服从 $\operatorname{Exp}(\lambda)$。
- **容易混淆的点**：把大数定律和中心极限定理混为一谈——记住“**大数定律说均值会越来越准，中心极限定理说误差的分布像正态钟形**”。另外注意 CLT 说的是**样本均值**趋近正态，单个原始样本（如 0/1 点击）永远不会变成钟形。

**章末自测**
1. 某服务每分钟平均到达 $\lambda = 2$ 个请求（按泊松过程），求：（a）连续 1 分钟内一个请求都没来的概率；（b）至少来 1 个请求的概率；（c）相邻两个请求间隔超过 30 秒的概率。
   - **答**：（a）$P(N=0) = e^{-2} \approx 0.1353$；（b）$1 - e^{-2} \approx 0.8647$；（c）30 秒即 $t = 0.5$ 分钟，$P(W > 0.5) = e^{-2\times 0.5} = e^{-1} \approx 0.3679$（注意时间单位必须和速率 $\lambda$ 统一！）。
2. 如果把 A/B 测试的最小可检测绝对提升（MDE）从 2% 收窄到 1%，其他条件不变，所需样本量怎么变化？
   - **答**：公式分母是 $(p_1 - p_0)^2$，MDE 减半导致分母缩小为 $1/4$，因此所需样本量必须扩大到原来的 **4 倍**。

---

## 第 7 章 参数估计与统计推断

拿到一批数据后，怎么无偏估计方差、怎么用 MLE/MAP 导出损失函数与正则化、怎么拆解偏差-方差、怎么看懂 p 值与置信区间、怎么在类别极度不平衡时选评价指标——全都在这一章。

### 7.1 ★ 样本均值与无偏样本方差（$n-1$ 完整推导）

给定独立同分布样本 $X_1, \dots, X_n$（总体均值 $\mu$、方差 $\sigma^2$）：

$$
\bar{X} = \frac{1}{n} \sum_{i=1}^{n} X_i, \qquad s^2 = \frac{1}{n-1} \sum_{i=1}^{n} (X_i - \bar{X})^2
$$

#### 面试高频 3 行推导：样本方差为什么要除以 $n - 1$（Bessel 校正）？

- **直观理解**：计算离差平方和时我们不知道真实 $\mu$，只能用样本均值 $\bar{X}$ 代替。因为 $\bar{X}$ 本身是这 $n$ 个点的重心，样本点离 $\bar{X}$ 的平方和必然**小于**它们离真实 $\mu$ 的平方和（自由度被 $\sum(X_i - \bar{X}) = 0$ 吃掉 1 个）。
- **精确 3 行推导**：
  1. **恒等拆分**：把 $X_i - \mu = (X_i - \bar{X}) + (\bar{X} - \mu)$ 平方再求和，交叉项 $2(\bar{X}-\mu)\sum_{i=1}^n (X_i - \bar{X}) = 0$ 刚好消掉，得到：
     $$
     \sum_{i=1}^{n} (X_i - \mu)^2 = \sum_{i=1}^{n} (X_i - \bar{X})^2 + n(\bar{X} - \mu)^2
     $$
  2. **两边取期望**：左边 $= \sum_{i=1}^n E[(X_i-\mu)^2] = n\sigma^2$；右边第二项 $= n\operatorname{Var}(\bar{X}) = n\cdot\frac{\sigma^2}{n} = \sigma^2$；
  3. **移项整理**：
     $$
     E\left[\sum_{i=1}^{n} (X_i - \bar{X})^2\right] = n\sigma^2 - \sigma^2 = (n-1)\sigma^2
     $$
     因此只有除以 $n-1$，才有 $E[s^2] = \sigma^2$（无偏估计）；除以 $n$ 会系统性低估总体方差（当 $n$ 很小时偏差非常明显）。

### 7.2 ★ 最大似然估计（MLE）与 MSE / 交叉熵推导

**核心思想**：把已观测到的样本 $\mathcal{D} = \{x_1, \dots, x_n\}$ 固定住，反过来挑一个参数 $\theta$，使得“在这组参数下恰好观测到这批数据”的联合概率（似然）最大。取对数把连乘变连加，既方便求导又防浮点下溢：

$$
L(\theta) = \prod_{i=1}^{n} p(x_i \mid \theta), \qquad
\ell(\theta) = \sum_{i=1}^{n} \log p(x_i \mid \theta), \qquad
\hat{\theta}_{\text{MLE}} = \arg\max_\theta \ell(\theta)
$$

- **伯努利 MLE**：$n$ 次试验成功 $k$ 次，$\ell(p) = k\log p + (n-k)\log(1-p)$，求导 $\frac{k}{p} - \frac{n-k}{1-p} = 0 \implies \hat{p}_{\text{MLE}} = \frac{k}{n}$。
- **正态分布 MLE**：均值 MLE 为 $\bar{x}$，方差 MLE 为 $\frac{1}{n}\sum(x_i - \bar{x})^2$（注意：方差的 MLE 是**有偏**的）。

#### 面试必推：为什么 MLE 等价于最小化 MSE 或交叉熵？

- **3 步推 MLE $\iff$ MSE（回归任务）**：
  1. **高斯噪声假设**：设 $y_i = f_\theta(\mathbf{x}_i) + \epsilon_i$，且噪声独立同分布 $\epsilon_i \sim N(0, \sigma^2)$，即 $p(y_i \mid \mathbf{x}_i, \theta) = \frac{1}{\sqrt{2\pi}\sigma}\exp\!\left(-\frac{(y_i - f_\theta(\mathbf{x}_i))^2}{2\sigma^2}\right)$；
  2. **写负对数似然（NLL）**：
     $$
     -\ell(\theta) = \frac{n}{2}\ln(2\pi\sigma^2) + \frac{1}{2\sigma^2}\sum_{i=1}^{n} \big(y_i - f_\theta(\mathbf{x}_i)\big)^2
     $$
  3. **去常数项**：$\sigma$ 固定时，第一项和正系数 $\frac{1}{2\sigma^2}$ 与 $\theta$ 无关，最大化对数似然严格等价于最小化均方误差 $\frac{1}{n}\sum_{i=1}^n (y_i - f_\theta(\mathbf{x}_i))^2$！（若噪声改成拉普拉斯分布，同理会推出最小化 MAE / $L_1$ 损失，对离群点更稳健。）

- **3 步推 MLE $\iff$ 交叉熵（分类任务）**：
  1. **伯努利假设（二分类）**：模型输出正类概率 $\hat{y}_i = P(y_i=1 \mid \mathbf{x}_i, \theta)$，单样本似然为 $p(y_i \mid \mathbf{x}_i, \theta) = \hat{y}_i^{y_i}(1-\hat{y}_i)^{1-y_i}$；
  2. **写负对数似然**：
     $$
     -\ell(\theta) = -\sum_{i=1}^{n} \Big[y_i \ln \hat{y}_i + (1 - y_i)\ln(1 - \hat{y}_i)\Big]
     $$
  3. **等价结论**：这正是**二元交叉熵损失（BCE）**！多分类时将单样本换成多项分布 $\prod_{k=1}^K \hat{y}_{i,k}^{y_{i,k}}$，取负对数立刻得到多分类交叉熵 $-\sum_i \sum_k y_{i,k}\ln \hat{y}_{i,k}$。

<!--lab:math-likelihood-->

### 7.3 ★ 最大后验估计（MAP）与 L1 / L2 正则化展开

当样本量很小时（比如抛 3 次硬币全正面），纯 MLE 会给出极端估计 $\hat{p}=1$，容易过拟合。**最大后验估计（MAP）** 引入参数的先验分布 $p(\theta)$，由贝叶斯公式 $p(\theta \mid \mathcal{D}) \propto p(\mathcal{D} \mid \theta) p(\theta)$，取对数并翻号变成最小化问题：

$$
\hat{\theta}_{\text{MAP}} = \arg\min_\theta \Big[\underbrace{-\log p(\mathcal{D} \mid \theta)}_{\text{数据损失（NLL）}} \underbrace{-\log p(\theta)}_{\text{正则化惩罚项}}\Big]
$$

**直接展开推导 L2 / L1 正则化**：
1. **零均值高斯先验 $\implies$ $L_2$ 正则（Ridge / Weight Decay）**：
   假设各参数独立同分布 $\theta_j \sim N(0, \tau^2)$，则 $p(\theta) = \prod_j \frac{1}{\sqrt{2\pi}\tau}\exp\!\left(-\frac{\theta_j^2}{2\tau^2}\right)$。取负对数并去掉常数：
   $$
   -\log p(\theta) = \frac{1}{2\tau^2}\sum_j \theta_j^2 + \text{const} = \frac{1}{2\tau^2}\lVert \theta \rVert_2^2 + \text{const}
   $$
   接上高斯噪声回归的 NLL $\frac{1}{2\sigma^2}\sum_i (y_i - f_\theta(\mathbf{x}_i))^2$，两边同乘 $\sigma^2$ 并记 $\lambda = \frac{\sigma^2}{\tau^2}$，就得到标准的 Ridge 回归目标 $\frac{1}{2}\sum_i (y_i - f_\theta(\mathbf{x}_i))^2 + \frac{\lambda}{2}\lVert \theta \rVert_2^2$！（先验方差 $\tau^2$ 越小，表示我们越相信权重该接近 0，对应的正则系数 $\lambda$ 就越大。）
2. **零均值拉普拉斯先验 $\implies$ $L_1$ 正则（Lasso）**：
   假设 $\theta_j \sim \operatorname{Laplace}(0, b)$，密度 $p(\theta_j) = \frac{1}{2b}\exp\!\left(-\frac{|\theta_j|}{b}\right)$。取负对数去常数：
   $$
   -\log p(\theta) = \frac{1}{b}\sum_j |\theta_j| + \text{const} = \frac{1}{b}\lVert \theta \rVert_1 + \text{const}
   $$
   这就是 $L_1$ 正则化。拉普拉斯分布在 0 点有个尖峰，表达“大量权重应该恰好为 0”的先验信念。
3. **均匀先验 $\implies$ MAP 退化为 MLE**；而在点击率估计中给伯努利 $p$ 加 $\operatorname{Beta}(\alpha, \beta)$ 共轭先验（密度正比于 $p^{\alpha-1}(1-p)^{\beta-1}$），观测到 $n$ 次曝光 $k$ 次点击后，后验仍是 $\operatorname{Beta}(\alpha + k,\ \beta + n - k)$：
   - **后验众数（MAP）**：$\hat{p}_{\text{MAP}} = \frac{k + \alpha - 1}{n + \alpha + \beta - 2}$（$\alpha=\beta=2$ 即经典的拉普拉斯加 1 平滑 $\frac{k+1}{n+2}$）；
   - **后验均值（贝叶斯预测概率）**：$E[p \mid \mathcal{D}] = \frac{k + \alpha}{n + \alpha + \beta}$。
   - **手算对比**：取先验 $\operatorname{Beta}(2, 2)$，某新广告刚曝光 1 次且未点击（$n=1, k=0$）：纯 MLE 给出极端值 **0**；MAP 给出 $\frac{0+1}{1+2} = \mathbf{1/3}$；后验均值给出 $\frac{0+2}{1+4} = \mathbf{2/5}$。可见 MAP 与后验均值并不相同！

### 7.4 ★ 偏差-方差权衡（Bias-Variance Tradeoff）

对估计量 $\hat{\theta}$，定义偏差 $\operatorname{Bias}(\hat{\theta}) = E[\hat{\theta}] - \theta$。将误差 $\hat{\theta} - \theta$ 拆成 $(\hat{\theta} - E[\hat{\theta}]) + (E[\hat{\theta}] - \theta)$，展开平方取期望：

$$
\begin{aligned}
\operatorname{MSE}(\hat{\theta})
&= E\big[(\hat{\theta} - \theta)^2\big] \\
&= E\big[(\hat{\theta} - E[\hat{\theta}])^2\big] + \big(E[\hat{\theta}] - \theta\big)^2 + 2\big(E[\hat{\theta}] - \theta\big)\underbrace{E[\hat{\theta} - E[\hat{\theta}]]}_{=\ 0} \\
&= \operatorname{Var}(\hat{\theta}) + \operatorname{Bias}(\hat{\theta})^2
\end{aligned}
$$

对于监督学习在测试点 $\mathbf{x}$ 上的期望预测误差（含不可约噪声 $\epsilon, \operatorname{Var}(\epsilon)=\sigma_\epsilon^2$）：

$$
E\big[(y - \hat{f}(\mathbf{x}))^2\big] = \operatorname{Bias}\big(\hat{f}(\mathbf{x})\big)^2 + \operatorname{Var}\big(\hat{f}(\mathbf{x})\big) + \sigma_\epsilon^2
$$

- **模型太简单**（如用直线拟合曲线）：**高偏差、低方差** $\rightarrow$ **欠拟合**；
- **模型太复杂**（如高次多项式或未剪枝深树）：**低偏差、高方差** $\rightarrow$ **过拟合**；
- **集成学习视角**：Bagging（随机森林）通过对多棵低偏差高方差的深树取平均来**降方差**；Boosting（GBDT/XGBoost）通过串行拟合残差来主要**降偏差**；
- **关键洞见**：无偏估计不一定总是最优！小样本下加正则或收缩（如 $\frac{k+1}{n+2}$），虽然引入了一点偏差，但大幅压低了方差，总 MSE 反而更小。

<!--lab:math-shrink-->

### 7.5 ★ 假设检验、p 值与 Wilson 置信区间

- **原假设 $H_0$**（默认“没变化/新策略无效”）与**备择假设 $H_1$**（想验证的效应）。
- **$p$ 值的准确定义**：**在原假设 $H_0$ 成立的前提下**，观测到当前样本结果**或更极端结果**的概率。
  - $p < \alpha$（如 $0.05$）时拒绝 $H_0$，称结果“统计显著”；
  - **绝对不能说**“$p$ 值是 $H_0$ 为真的概率”（那是后验 $P(H_0 \mid \text{data})$，而 $p$ 值是 $P(\text{data or more extreme} \mid H_0)$）。
- **两类错误**：
  - **第一类错误（$\alpha$，假阳性）**：$H_0$ 明明是真的，却错误拒绝了（把没用的策略上线了）；
  - **第二类错误（$\beta$，假阴性）**：$H_0$ 是假的，却没拒绝（漏掉了好策略）。统计功效（Power）$= 1 - \beta$。

<!--lab:math-tail-->

- **95% 置信区间（Confidence Interval）**：正确理解是**方法属性**——如果反复独立抽样并按同一公式构造区间，长期来看约 95% 的区间会覆盖真实固定参数 $\theta$；不能说“真实参数有 95% 概率落在这个已算出的固定区间里”。

#### Wilson 置信区间公式（小样本与极端点击率必用）

普通的 Wald 正态近似区间 $\hat{p} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n}}$ 在小样本或极端比例（如 10 次曝光 0 次点击，$\hat{p}=0$）下会彻底失效——直接给出零宽区间 `[0, 0]`！

**Wilson 区间**不把标准误里的未知 $p$ 粗暴替换成 $\hat{p}$，而是直接解二次不等式 $\frac{|\hat{p} - p|}{\sqrt{p(1-p)/n}} \le z$，展开整理得 $(n+z^2)p^2 - (2n\hat{p}+z^2)p + n\hat{p}^2 \le 0$，由求根公式立刻给出中心与半宽：

$$
p \in \frac{n\hat{p} + \frac{z^2}{2}}{n + z^2} \;\pm\; \frac{z\sqrt{n\hat{p}(1-\hat{p}) + \frac{z^2}{4}}}{n + z^2}
$$

- **直观亮点**：当 $n=10,\ k=0$（$\hat{p}=0$）、取 $z=1.96$ 时，普通区间给 `[0, 0]`，而 Wilson 区间给出 $[0,\ \frac{z^2}{n+z^2}] \approx [0,\ 0.278]$，既永不越界 $[0,1]$，又真实反映了“10 次全未点依然可能存在最高约 28% 的真实点击率”。这也是 Reddit 评论排序和推荐冷启动置信下界（LCB）的经典公式。

<!--lab:math-wilson-->

### 7.6 ★ 分类评价指标：混淆矩阵、PR-AUC 与 ROC-AUC

|  | 预测正（1） | 预测负（0） |
|---|---|---|
| **实际正（1）** | TP（真正例） | FN（假负例 / 漏报） |
| **实际负（0）** | FP（假正例 / 误报） | TN（真负例） |

$$
\text{Precision} = \frac{TP}{TP + FP}, \qquad
\text{Recall (TPR)} = \frac{TP}{TP + FN}, \qquad
\text{FPR} = \frac{FP}{FP + TN}
$$

$$
F_1 = \frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}} = \frac{2TP}{2TP + FP + FN}
$$

- **ROC 曲线与 AUC**：横轴 FPR、纵轴 TPR，随分类阈值从高到低滑动描出。
- **AUC 的概率解释（面试必会）**：随机抽一个正样本和一个负样本，模型给正样本打分高于负样本的概率（平局算 0.5）。因此 AUC 只看**相对排序**，对模型打分的任何严格单调递增变换（如平方、乘正数）完全不变。

#### 数值例题：极度不平衡场景下，为什么 PR-AUC 比 ROC-AUC 更靠谱？

假设风控系统面对 10,000 笔交易，其中只有 **100 笔欺诈**（1% 正例）、**9,900 笔正常**（99% 负例）。某模型在当前阈值下得到如下混淆矩阵：

|  | 预测欺诈（1） | 预测正常（0） | 合计 |
|---|---:|---:|---:|
| **实际欺诈（1）** | TP = 90 | FN = 10 | 100 |
| **实际正常（0）** | FP = 900 | TN = 9,000 | 9,900 |

对比两个视角：
- **ROC 视角**：$\text{TPR} = \frac{90}{100} = 90\%$，$\text{FPR} = \frac{900}{9900} \approx 9.1\%$。在 ROC 图上，$(0.091, 0.90)$ 紧贴左上角，对应的 ROC-AUC 轻松超过 0.90，看起来极其亮眼；
- **PR 视角**：$\text{Recall} = 90\%$，但 $\text{Precision} = \frac{90}{90 + 900} \approx 9.1\%$！也就是说，风控审核员每拦截 11 笔交易，其中有 **10 笔都是误伤正常用户**。

**根本原因**：FPR 的分母是 $FP + TN$，当负样本极其庞大时，海量 $TN$ 会把分母撑得极大，稀释掉几百上千个 $FP$；而 Precision 的分母是 $TP + FP$，**完全不看 $TN$**，任何误报都会立刻暴露。因此在欺诈检测、罕见病筛查、广告点击率等极度不平衡任务中，必须把 **PR-AUC**（和实际阈值下的 Precision/Recall）作为核心指标。

<!--lab:math-roc-->

```python
import numpy as np

def roc_auc_pair(y_true, scores):
    pos = scores[y_true == 1]
    neg = scores[y_true == 0]
    diff = pos[:, None] - neg[None, :]
    return (np.sum(diff > 0) + 0.5 * np.sum(diff == 0)) / (len(pos) * len(neg))

def wilson_ci(k, n, z=1.96):
    p = k / n
    denom = n + z ** 2
    center = (n * p + z ** 2 / 2) / denom
    half = z * np.sqrt(n * p * (1 - p) + z ** 2 / 4) / denom
    return center - half, center + half

y = np.array([0, 1, 0, 1])
s = np.array([0.1, 0.4, 0.35, 0.8])
print("AUC =", roc_auc_pair(y, s), "平方后 AUC =", roc_auc_pair(y, s ** 2))
print("k=0, n=10 的 Wilson 95% CI:", np.round(wilson_ci(0, 10), 4))
```

### 7.7 面试怎么答 & 易错点

- **A/B 测试为什么不能每天偷看 $p$ 值、一显著就停（Peeking）？** 多次重复检验会把拒绝事件变成多次机会的并集，导致实际第一类错误率（假阳性）从名义 5% 膨胀到 10%～30%。必须提前定好样本量，或使用序贯检验（Sequential Testing / Alpha Spending）。
- **AUC 高就一定能直接用 0.5 做阈值吗？** 不能！AUC 只保证排序好，不保证输出分数是**校准过的真实概率**，而且业务上误报和漏报的成本通常不对称（见第 9 章工单 417）。

**章末自测**
1. 单侧二项检验手算：原假设 $H_0: p = 0.25$，备择 $H_1: p > 0.25$，固定观察 $n=4$ 次出现 $k=2$ 次点击，计算精确单侧 $p$ 值并判断在 $\alpha = 0.05$ 下是否拒绝 $H_0$。
   - **答**：在 $p=0.25$ 下观察到至少 2 次点击的概率为 $P(K \ge 2) = 1 - P(K=0) - P(K=1) = 1 - (3/4)^4 - 4(1/4)(3/4)^3 = 1 - \frac{81}{256} - \frac{108}{256} = \frac{67}{256} \approx 0.2617 > 0.05$，因此**不能拒绝 $H_0$**（样本量太小，哪怕样本点击率翻倍也不足以显著）。
2. 如果随机森林里每棵树都很深，增大树的数量 $T$ 主要降低的是偏差还是方差？为什么？
   - **答**：主要降低**方差**。单棵深树本身偏差很低、方差很高；对 $T$ 棵弱相关树取平均，期望不变（偏差基本不变），但平均后的方差从 $\sigma^2$ 降至 $\rho\sigma^2 + \frac{1-\rho}{T}\sigma^2$（$\rho$ 为树间相关性）。

---

## 第 8 章 信息论与损失函数

深度学习分类模型几乎清一色用 **Softmax + 交叉熵**，大模型对齐（RLHF/DPO）、知识蒸馏和变分推断天天在用 **KL 散度**，对比学习在用 **InfoNCE / 互信息**。这一章吃透**三者恒等式**和 **Softmax 梯度完整推导**就彻底通了。

### 8.1 ★ 信息量、熵与交叉熵

- **自信息（Information）**：概率越小的事件发生时越令人意外，信息量越大；且独立事件同时发生时信息量应相加（$I(pq)=I(p)+I(q)$），唯一满足这两个要求的函数是对数：
  $$
  I(x) = -\log p(x)
  $$
  （底为 2 时单位是 bit，底为 $e$ 时是 nat，深度学习框架默认自然对数 $\ln$。）
- **信息熵（Entropy）**：自信息的期望，衡量随机变量 $X$ 的平均不确定性：
  $$
  H(p) = -\sum_x p(x) \log p(x)
  $$
  - 确定性分布（某类概率为 1）：熵最小，为 0；
  - 均匀分布（$K$ 类等可能）：熵最大，为 $\log K$。
- **交叉熵（Cross-Entropy）**：真实分布是 $p$，但我们用模型预测分布 $q$ 去编码/预测时付出的平均代价：
  $$
  H(p, q) = -\sum_x p(x) \log q(x)
  $$
  分类任务中真实标签是 one-hot 向量（仅正确类 $y$ 为 1，其余为 0），交叉熵直接化简为正确类别的**负对数似然** $L = -\log q(y)$。

**手算小例**：设真实分布 $p = (1/3, 2/3)$，模型预测 $q = (1/2, 1/2)$（自然对数）：
- 真实熵 $H(p) = -\frac{1}{3}\ln\frac{1}{3} - \frac{2}{3}\ln\frac{2}{3} \approx 0.6365\text{ nat}$；
- 交叉熵 $H(p, q) = -\frac{1}{3}\ln\frac{1}{2} - \frac{2}{3}\ln\frac{1}{2} = \ln 2 \approx 0.6931\text{ nat}$；
- 模型比最优编码多付出的代价为 $0.6931 - 0.6365 = 0.0566\text{ nat}$，这正是下面要讲的 KL 散度！

<!--lab:math-entropy-->

### 8.2 ★ KL 散度：恒等式推导与不对称性

**KL 散度（相对熵，Kullback-Leibler Divergence）**：衡量用预测分布 $q$ 近似真实分布 $p$ 时**额外多付出的信息代价**：

$$
D_{\text{KL}}(p \Vert q) = \sum_x p(x) \log \frac{p(x)}{q(x)}
$$

**核心恒等式推导**：直接把对数里的商拆成差即可：

$$
D_{\text{KL}}(p \Vert q) = \sum_x p(x)\log p(x) - \sum_x p(x)\log q(x) = -H(p) + H(p, q)
$$

移项立得必须刻在脑子里的关系：

$$
H(p, q) = H(p) + D_{\text{KL}}(p \Vert q)
$$

```mermaid
flowchart LR
  P["真实分布 p 的固有不确定性 H(p)"] --> CE["交叉熵 H(p, q)"]
  KL["模型额外代价 D_KL(p || q) ≥ 0"] --> CE
```

**三个必考性质**：
1. **非负性（Gibbs 不等式）的 2 行证明**：利用初等不等式 $\ln u \le u - 1$（仅在 $u=1$ 取等），令 $u = \frac{q(x)}{p(x)}$：
   $$
   -D_{\text{KL}}(p \Vert q) = \sum_{p(x)>0} p(x)\ln\frac{q(x)}{p(x)} \le \sum_{p(x)>0} p(x)\left(\frac{q(x)}{p(x)} - 1\right) = \sum_{p(x)>0} q(x) - 1 \le 0
   $$
   故 $D_{\text{KL}}(p \Vert q) \ge 0$，当且仅当 $p = q$ 处处相等时取 0。
2. **为什么最小化交叉熵等价于最小化 KL 散度？** 因为真实数据的熵 $H(p)$ 与模型参数 $\theta$ 无关（常数），故 $\arg\min_\theta H(p, q_\theta) = \arg\min_\theta D_{\text{KL}}(p \Vert q_\theta)$。
3. **不对称性（因此不是严格意义上的距离）**：一般 $D_{\text{KL}}(p \Vert q) \neq D_{\text{KL}}(q \Vert p)$：
   - **Forward KL** $D_{\text{KL}}(p \Vert q)$：只要 $p(x) > 0$，就绝不允许 $q(x) \to 0$（否则代价爆炸），逼着 $q$ 去覆盖 $p$ 的所有峰（**mean-seeking / 覆盖模式**，如监督学习 MLE、常规知识蒸馏）；
   - **Reverse KL** $D_{\text{KL}}(q \Vert p)$：在 $p(x) = 0$ 的地方逼着 $q(x) = 0$，宁可放弃次峰也不敢在低概率区乱猜（**mode-seeking / 寻峰模式**，常见于变分推断 VI 和 RLHF 中的 KL 惩罚）。
   - **数值直观例子**：假设真实双峰分布 $p = (0.49,\ 0.02,\ 0.49)$（左右两峰，中间低谷）。如果模型 $q$ 只能选下面两种近似之一——覆盖两峰的宽分布 $q_{\text{wide}} = (0.34,\ 0.32,\ 0.34)$，或只盯右峰的窄分布 $q_{\text{mode}} = (0.01,\ 0.01,\ 0.98)$：
     - 用 **Forward KL** $D_{\text{KL}}(p \Vert q)$ 评估：$q_{\text{wide}}$ 约 **0.30 nat**，而 $q_{\text{mode}}$ 因为在左峰处 $p=0.49, q=0.01$ 受到重罚，高达 **1.58 nat** $\implies$ Forward KL 强迫选覆盖两峰的 $q_{\text{wide}}$；
     - 用 **Reverse KL** $D_{\text{KL}}(q \Vert p)$ 评估：$q_{\text{wide}}$ 在低谷处 $q=0.32, p=0.02$ 受到重罚，高达 **0.64 nat**，而 $q_{\text{mode}}$ 约 **0.63 nat**（若 $q=(0,0,1)$ 更是低至 $\ln(1/0.49) \approx 0.71$ 但绝不踩低谷）$\implies$ Reverse KL 偏好放弃一峰、紧贴高概率主峰。

### 8.3 ★ Softmax + 交叉熵逐步骤梯度推导与 MSE 对比

**Softmax**：把任意实数打分（logits）$\mathbf{z} = (z_1, \dots, z_K)$ 映射为合法概率分布：

$$
\hat{y}_i = \operatorname{softmax}(z_i) = \frac{e^{z_i}}{\sum_{j=1}^K e^{z_j}}
$$

- **平移不变性与数值稳定**：给所有 $z_i$ 同减 $c = \max_j z_j$，分子分母同除 $e^c$，Softmax 结果完全不变，但最大指数不超过 $e^0 = 1$，彻底防止浮点上溢（`NaN`）。
- **温度系数 $T$**：$\operatorname{softmax}(z_i / T)$。$T \to 0$ 分布变尖锐（趋近 argmax）；$T \to \infty$ 分布变平缓（趋近均匀分布），知识蒸馏和大模型解码采样都靠它控随机性。

#### 面试白板必推：$\frac{\partial L}{\partial z_i} = \hat{y}_i - y_i$（两种推导全掌握）

设真实标签向量 $\mathbf{y} = (y_1, \dots, y_K)$ 满足 $\sum_{k=1}^K y_k = 1$（无论是 one-hot 还是软标签/标签平滑都成立），交叉熵损失 $L = -\sum_{k=1}^K y_k \ln \hat{y}_k$。

- **方法一（先化简对数，3 步直出，白板最推荐）**：
  1. 把 $\ln \hat{y}_k = z_k - \ln\sum_{j=1}^K e^{z_j}$ 代入损失函数：
     $$
     L = -\sum_{k=1}^{K} y_k \left(z_k - \ln\sum_{j=1}^{K} e^{z_j}\right) = -\sum_{k=1}^{K} y_k z_k + \underbrace{\left(\sum_{k=1}^{K} y_k\right)}_{=\ 1} \ln\sum_{j=1}^{K} e^{z_j}
     $$
  2. 对 $z_i$ 直接求偏导：第一项只有 $k=i$ 含 $z_i$，导数为 $-y_i$；第二项用复合函数求导 $(\ln S)' = \frac{S'}{S}$，其中只有第 $i$ 项贡献 $e^{z_i}$：
     $$
     \frac{\partial L}{\partial z_i} = -y_i + \frac{e^{z_i}}{\sum_{j=1}^{K} e^{z_j}} = \hat{y}_i - y_i
     $$

- **方法二（显式链式法则，应对追问“Softmax 的雅可比矩阵是什么”）**：
  1. 先求 Softmax 对 $z_i$ 的偏导，分 $k=i$ 与 $k \neq i$ 两种情况（记 $S = \sum_j e^{z_j}$）：
     - 当 $k = i$：$\frac{\partial \hat{y}_i}{\partial z_i} = \frac{e^{z_i} S - e^{z_i} e^{z_i}}{S^2} = \hat{y}_i(1 - \hat{y}_i)$；
     - 当 $k \neq i$：$\frac{\partial \hat{y}_k}{\partial z_i} = \frac{0 - e^{z_k} e^{z_i}}{S^2} = -\hat{y}_k \hat{y}_i$。
     合写成矩阵即 Softmax 雅可比 $J = \operatorname{diag}(\hat{\mathbf{y}}) - \hat{\mathbf{y}}\hat{\mathbf{y}}^T$。
  2. 代入链式法则 $\frac{\partial L}{\partial z_i} = -\sum_{k=1}^K \frac{y_k}{\hat{y}_k}\frac{\partial \hat{y}_k}{\partial z_i}$：
     $$
     \frac{\partial L}{\partial z_i} = -\frac{y_i}{\hat{y}_i}\hat{y}_i(1-\hat{y}_i) - \sum_{k \neq i} \frac{y_k}{\hat{y}_k}(-\hat{y}_k \hat{y}_i) = -y_i + y_i\hat{y}_i + \sum_{k \neq i} y_k \hat{y}_i = \hat{y}_i \sum_{k=1}^{K} y_k - y_i = \hat{y}_i - y_i
     $$

#### 为什么分类任务用交叉熵而不用 MSE？（含梯度饱和数值对比）

1. **概率与凸性**：交叉熵对应伯努利/多项分布的 MLE，且逻辑回归 + 交叉熵关于权重 $\mathbf{w}$ 是**严格凸函数**；而 Sigmoid + MSE 关于 $\mathbf{w}$ 是**非凸**的，存在糟糕的局部极小值。
2. **梯度饱和数值对比**：看二分类单样本，真实标签 $y = 1$，但模型极其自信地预测错了：$z = -\ln 999 \approx -6.91$，导致 $\hat{y} = \sigma(z) = 0.001$。
   - **用交叉熵**：$\frac{\partial L_{\text{CE}}}{\partial z} = \hat{y} - y = 0.001 - 1 = \mathbf{-0.999}$ —— 错得越离谱，梯度越大，纠错力度拉满；
   - **用半平方误差** $L_{\text{MSE}} = \frac{1}{2}(\hat{y} - y)^2$：链式法则多乘了一个 Sigmoid 导数 $\hat{y}(1-\hat{y})$：
     $$
     \frac{\partial L_{\text{MSE}}}{\partial z} = (\hat{y} - y)\cdot \hat{y}(1 - \hat{y}) = (-0.999) \times 0.001 \times 0.999 \approx \mathbf{-0.000998}
     $$
     梯度凭空缩小了整整 **1,000 倍**！模型在最需要大幅纠错的地方反而几乎学不动（梯度饱和）。

<!--lab:math-softmax-->

```python
import numpy as np

def softmax(z):
    z_shift = z - np.max(z)  # 防溢出
    exp_z = np.exp(z_shift)
    return exp_z / np.sum(exp_z)

z = np.array([2.0, 1.0, 0.1])
y = np.array([1.0, 0.0, 0.0])
p = softmax(z)
loss = -np.sum(y * np.log(p))
grad_z = p - y  # 预测减标签
print("prob:", np.round(p, 4), "loss:", round(loss, 4), "grad_z:", np.round(grad_z, 4))
```

### 8.4 ★ 正则化、过拟合与权重膨胀

当训练数据线性可分时，逻辑回归 / Softmax 交叉熵有个经典现象：**即使训练集已经 100% 分对，权重 $\mathbf{w}$ 依然会不断变大趋向无穷**！因为只要把 $\mathbf{w}$ 整体放大，正确类的概率 $\frac{1}{1+e^{-c}}$ 就更接近 1、交叉熵就更接近 0，且在任何有限 $\mathbf{w}$ 处梯度都不为 0。

这会导致模型极度自信（测试集上只要遇到一条噪声样本，损失就会爆炸）。加上 $L_2$ 权重衰减 $\frac{\lambda}{2} \lVert \mathbf{w} \rVert_2^2$ 后，总损失梯度为数据梯度加上 $\lambda \mathbf{w}$，权重会在有限大小处达到平衡。

<!--lab:math-penalty-->

### 8.5 ★ 条件熵、互信息与 InfoNCE 对比学习手算例题

**条件熵与互信息（Mutual Information）**：衡量知道特征 $X$ 之后，标签 $Y$ 的不确定性（熵）平均减少了多少：

$$
H(Y \mid X) = \sum_x P(X=x) H(Y \mid X=x)
$$

$$
I(X; Y) = H(Y) - H(Y \mid X) = \sum_{x, y} P(x, y) \log \frac{P(x, y)}{P(x)P(y)} = D_{\text{KL}}\big(P(X,Y) \Vert P(X)P(Y)\big)
$$

- 对称且非负：$I(X; Y) = I(Y; X) \ge 0$，当且仅当 $X$ 与 $Y$ **完全独立**时为 0；
- 在决策树（ID3/C4.5）里，互信息就是**信息增益（Information Gain）**，用来挑出分裂后最能降低标签不确定性的特征。

#### 手算例题 1：条件熵与互信息

100 条广告曝光样本，特征 $X \in \{0, 1\}$（是否含促销词）与点击标签 $Y \in \{0, 1\}$ 的计数如下（使用 $\log_2$，单位 bit）：

|  | $Y=0$（未点） | $Y=1$（点击） | 行合计 |
|---|---:|---:|---:|
| $X=0$（无促销词） | 40 | 10 | 50 |
| $X=1$（有促销词） | 10 | 40 | 50 |
| **列合计** | 50 | 50 | 100 |

1. **原始标签熵**：$P(Y=1)=0.5$，故 $H(Y) = -0.5\log_2 0.5 - 0.5\log_2 0.5 = 1.000\text{ bit}$；
2. **各组条件熵**：在 $X=0$ 下点击率 $0.2$，$H(Y\mid X=0) = -0.8\log_2 0.8 - 0.2\log_2 0.2 \approx 0.7219\text{ bit}$；同理在 $X=1$ 下点击率 $0.8$，$H(Y\mid X=1) \approx 0.7219\text{ bit}$；
3. **加权条件熵**：$H(Y \mid X) = 0.5 \times 0.7219 + 0.5 \times 0.7219 = 0.7219\text{ bit}$；
4. **互信息（信息增益）**：$I(X; Y) = H(Y) - H(Y \mid X) = 1.000 - 0.7219 = \mathbf{0.2781\text{ bit}}$。

#### 手算例题 2：对比学习 InfoNCE 损失

在 CLIP、SimCLR、检索双塔模型中，**InfoNCE 损失**把一个正样本对相似度 $s^+$ 和 $K$ 个负样本相似度 $s_1^-, \dots, s_K^-$ 放在一起做带温度 $\tau$ 的 $(K+1)$ 类 Softmax 交叉熵（正样本放第 0 类）：

$$
L_{\text{InfoNCE}} = -\ln \frac{\exp(s^+ / \tau)}{\exp(s^+ / \tau) + \sum_{j=1}^{K} \exp(s_j^- / \tau)}
$$

理论上可以证明 $I(X; Y) \ge \ln(K+1) - L_{\text{InfoNCE}}$，因此最小化 InfoNCE 就是在**最大化正样本对之间的互信息下界**（负样本数 $K$ 越大，下界越紧，这也是对比学习偏好大 Batch Size 或队列的原因）。

- **手算**：设温度 $\tau = 0.5$，正样本余弦相似度 $s^+ = 0.8$，两个负样本相似度 $s_1^- = 0.2,\ s_2^- = -0.1$：
  - 除以温度得 logits：$[1.6,\ 0.4,\ -0.2]$；
  - 取指数：$e^{1.6} \approx 4.953,\ e^{0.4} \approx 1.492,\ e^{-0.2} \approx 0.819$，分母总和 $7.264$；
  - 正样本 Softmax 概率 $p^+ = \frac{4.953}{7.264} \approx 0.6819$，损失 $L_{\text{InfoNCE}} = -\ln(0.6819) \approx \mathbf{0.3829\text{ nat}}$。

<!--lab:math-information-->

### 8.6 面试怎么答 & 易错点

- **交叉熵和负对数似然是什么关系？** 在监督分类（真实分布为经验分布/one-hot）下，两者完全等价。
- **JS 散度是什么？** $D_{\text{JS}}(p \Vert q) = \frac{1}{2} D_{\text{KL}}(p \Vert m) + \frac{1}{2} D_{\text{KL}}(q \Vert m)$（其中 $m = \frac{p+q}{2}$），把 KL 改造成了对称且有界 $[0, \ln 2]$ 的度量（原始 GAN 损失的理论对应）。注意如果两个分布支撑集完全不重叠，JS 散度恒为常数 $\ln 2$、梯度为 0，这正是 Wasserstein GAN（WGAN）提出的原因。

```python
import numpy as np

# 验证：Sigmoid+MSE 梯度饱和 vs Cross-Entropy 梯度，以及 InfoNCE 手算核对
z_bad = -np.log(999.0)  # y=1 但预测概率仅 0.001
p_bad = 1.0 / (1.0 + np.exp(-z_bad))
grad_ce = p_bad - 1.0
grad_mse = (p_bad - 1.0) * p_bad * (1.0 - p_bad)
print(f"CE 梯度={grad_ce:.6f}, MSE 梯度={grad_mse:.6f} (差 {abs(grad_ce/grad_mse):.0f} 倍)")

logits_nce = np.array([0.8, 0.2, -0.1]) / 0.5
probs_nce = np.exp(logits_nce - logits_nce.max())
probs_nce /= probs_nce.sum()
print(f"InfoNCE 正样本概率={probs_nce[0]:.4f}, 损失={-np.log(probs_nce[0]):.4f}")
```

**章末自测**
1. 如果使用标签平滑（Label Smoothing），把 3 分类 one-hot 标签 $(1, 0, 0)$ 改成软标签 $(0.9, 0.05, 0.05)$，Softmax + 交叉熵对 logits 的梯度还是 $\hat{y}_i - y_i$ 吗？
   - **答**：依然完全成立！因为前面的推导只用到了 $\sum_k y_k = 1$，不要求 $y_k \in \{0, 1\}$。梯度变为 $(\hat{y}_1 - 0.9,\ \hat{y}_2 - 0.05,\ \hat{y}_3 - 0.05)$，这相当于阻止模型把正确类概率推到 1、从而防止权重无限膨胀和过度自信。
2. 为什么交叉熵损失函数对 logits 加上任意常数 $c$（$z_i \leftarrow z_i + c$），损失值和梯度都完全不变？
   - **答**：Softmax 具有平移不变性，$\hat{y}_i$ 不变，因此 $L = -\sum_k y_k \ln \hat{y}_k$ 不变；对应梯度 $\sum_i (\hat{y}_i - y_i) = 1 - 1 = 0$，说明沿全 1 方向 $(1, \dots, 1)$ 导数恒为 0。

---

## 第 9 章 AI 岗高频题型速查

这一章把面试中最常串起来考的综合问题（数据泄露、手写训练闭环、校准与压力测试、阈值成本决策）做成速查清单。

### 9.1 线代与特征工程高频排查：数据泄露

**高频考法**：给一份离线指标非常漂亮（比如验证集 AUC 0.99）的实验报告，问哪里可能出了问题。

先查以下 4 条线代/统计红线：
1. **预处理泄露**：标准化（均值/方差）、PCA 主成分、缺失值填充必须在**训练集**单独 `fit`，验证/测试集只能 `transform`。把全量数据混在一起做 PCA 或标准化，相当于让模型提前偷看了测试分布的主轴与均值。
2. **维度与秩**：检查是否引入了共线性特征，或把未来才会产生的事后字段（目标泄露，如“是否发生退款”用来预测“是否欺诈”）混进了特征矩阵。
3. **时间与分组穿越**：风控/推荐/时序数据不能随机切分，必须按时间切分并留出标签回传窗口；同一用户、同一笔订单的重试记录必须按组（Group）归入同一侧，防止左右互漏。
4. **验证集过拟合**：反复在同一个测试集上调参、选特征和选阈值，测试集就退化成了训练集。

<!--lab:math-leakage-->

### 9.2 优化、概率与手写训练闭环

面试常让手写一个不依赖 PyTorch 的极简逻辑回归（或线性回归）训练循环，本质是把前 8 章串成 5 行核心代码：

```python
import numpy as np

# 极简多维 L2 正则逻辑回归训练闭环
def fit_logreg(X, y, lr=0.1, lam=0.01, steps=200):
    w = np.zeros(X.shape[1])
    b = 0.0
    for _ in range(steps):
        p = 1.0 / (1.0 + np.exp(-(X @ w + b)))
        err = p - y                             # 交叉熵 + Sigmoid 梯度
        w -= lr * (X.T @ err / len(y) + lam * w)
        b -= lr * np.mean(err)
    return w, b
```

看懂这段代码就能答出绝大多数优化追问：
- 为什么梯度是 `X.T @ (p - y) / n`？（第 3 章全连接反传形状对齐 + 第 8 章交叉熵梯度）；
- 为什么加 `lam * w`？（第 7 章高斯先验 MAP + 第 8 章防止线性可分数据权重发散）；
- 为什么截距项 `b` 通常不加正则？（只惩罚斜率复杂度，不惩罚整体平移）；
- **梯度累积（Gradient Accumulation）排错**：如果两个微批次大小不同（比如 3 条和 1 条），合并梯度时必须按样本数加权（或先求和再除总样本数 4），直接对两批均值取平均会导致小批次样本权重被放大；且正则梯度 `lam * w` 应在总数据梯度合并后只加一次。

<!--lab:math-fit-->

### 9.3 信息论与模型压力测试

**高频追问**：两个二分类模型在测试集上的准确率一模一样（比如都是 90%），该选哪一个？
- 准确率只看“压过 0.5 没”，完全不管预测的置信度；
- 用**交叉熵（Log-Loss）** 或 **Brier Score** 检验：假设模型 A 正常预测 logits 为 $\pm \ln 3$（概率 0.75/0.25），模型 B 把所有 logits 放大 10 倍（概率 0.99998/0.00002）。两者排序和准确率完全相同，但如果在两条测试样本中有一条标签因噪声反转：
  - 模型 A 的平均对数损失从 $0.288$ 温和升至 $\ln(1+e^{-\ln 3}) + \frac{\ln 3}{2} \approx \mathbf{0.837}$；
  - 过度自信的模型 B 的平均对数损失直接飙升到 $\approx \mathbf{5.493}$！校准良好的模型在线上容错率高得多。

<!--lab:math-stress-->

### 9.4 笔面试最容易失分的 8 个坑

1. **矩阵乘法维度搞反**，或转置/求逆拆括号忘了换序：$(AB)^T = B^TA^T$；
2. **把“互斥”当“独立”**：互斥是 $P(A\cap B)=0$，正概率互斥事件一定不独立；
3. **方差无条件相加**：$\operatorname{Var}(X\pm Y) = \operatorname{Var}(X)+\operatorname{Var}(Y)$ 必须先确认协方差为 0，且减号出来仍是加号；
4. **条件概率方向写反**：混淆 $P(A\mid B)$ 与 $P(B\mid A)$，忽略先验基率；
5. **无偏样本方差忘写 $n-1$**；
6. **把 PCA 说成“找方差最小方向”**：PCA 找的是**方差最大**（重构误差最小）的方向；
7. **把 KL 散度当成对称距离**：$D_{\text{KL}}(p\Vert q) \neq D_{\text{KL}}(q\Vert p)$；
8. **把 $p$ 值解释成“原假设为真的概率”**。

### 9.5 高频综合变式自测（3 题含详解）

1. **类别加权后，模型输出的概率还能直接当真实点击率用吗？**
   - **场景**：为了重视正样本，训练交叉熵时给每个正样本赋予权重 $w > 1$（负样本权重 1）。设某特征下真实点击率为 $r$，模型输出 $q$，期望损失为 $-wr\ln q - (1-r)\ln(1-q)$。
   - **推导**：对 $q$ 求导令为 0，得 $-\frac{wr}{q} + \frac{1-r}{1-q} = 0 \implies q^* = \frac{wr}{wr + (1-r)}$。
   - **结论**：当 $w=3,\ r=2/3$ 时，模型收敛到的最优输出是 $q^* = 6/7 \approx 0.857$，已经明显高于真实点击率！上线时若要代入代价矩阵，必须先用反校准公式 $r = \frac{q}{w - (w-1)q}$ 还原真实概率，否则相当于把误报/漏报偏好重复算了两遍。

2. **多层神经网络如果把所有权重和偏置全初始化为 0，训练会发生什么？**
   - **答**：前向传播时每一层隐藏激活全为 0；反向传播时，由于上一层权重全为 0，传回输入层的梯度也被乘成 0，且同一层所有神经元收到的梯度完全对称相同（无法打破对称性）。在零点附近，某些方向扰动可使损失下降、另一些方向使损失上升，因此原点是一个**鞍点**，梯度下降会永远卡在起点。工程上必须用随机初始化（如 Xavier / Kaiming 初始化）打破对称性并保持前反向方差稳定。

3. **特征管道发生“两列互换”或“整体平移”，为什么单看均值监控可能漏报？**
   - **答**：如果两列特征的全局均值本来就很接近（甚至相等），互换两列后两列均值监控完全不报警，但模型内积 $\mathbf{w}^T\mathbf{x}$ 已经全错、准确率暴跌；如果两列同时加 100，基于差值 $x_1 - x_2$ 的模型预测不变，但原始分布均值监控会报警。线上监控应同时覆盖**单特征分布（均值/分位数/PSI）、特征间相关性、模型输出分布与延迟回传的真实 Log-Loss**。

---

### 工单 417 · 模型给出风险分，拦截阈值设在哪里 {#case-417}

工单 417 的结算流程调用了订单风险模型，模型返回 `0.18`（估计该订单有风险的概率）。业务上只有两个动作：**直接放行**，或者**送人工复核**（复核不等于直接拒单）。很多人直觉认为“不到 0.5 就放行”，但在代价不对称的真实场景里，0.5 往往远不是最优阈值。

#### 从代价矩阵推出理论最优阈值

把不同决策的后果统一折算成成本（元）：漏放一笔风险订单损失 90 元，人工复核每笔成本 3 元，误送一笔正常订单还会额外带来 7 元用户等待成本（合计 10 元）。先假设人工复核能 100% 识别风险：

| 决策 | 真实正常 $Y=0$ | 真实有风险 $Y=1$ |
|---|---:|---:|
| 直接放行 | 0 | 90 |
| 送去复核 | 10 | 3 |

记条件风险概率 $p = P(Y=1 \mid x)$，比较两个动作的条件期望成本：
- **直接放行**：$(1 - p)\times 0 + p \times 90 = 90p$；
- **送去复核**：$(1 - p)\times 10 + p \times 3 = 10 - 7p$。

当 $10 - 7p < 90p$ 时复核更划算，解得最优阈值：

$$
p^* = \frac{10}{97} \approx 0.1031
$$

把工单 417 的 `p = 0.18` 代入：放行期望成本 16.20 元，复核期望成本 8.74 元，送审的**期望节省**为 7.46 元（注意这是条件期望之差，不是对单个订单的确定性承诺）。

如果放宽假设，人工复核有 20% 概率漏判（仍付 3 元人工费 + 20%×90 元期望损失 = 21 元），复核期望成本变为 $10 + 11p$，新阈值抬高到 $10 / 79 \approx 0.1266$——复核质量变差时，低风险订单就不值得送审了。

#### 在小样本上验证阈值与防过拟合

用 8 笔事后拿到真实标签的样本验证不同阈值的表现（仍按第一张代价表计算总成本）：

```python
rows = [
    ("R411", .02, 0), ("R412", .05, 0),
    ("R413", .08, 1), ("R414", .11, 0),
    ("R415", .12, 0), ("R417", .18, 1),
    ("R418", .35, 0), ("R419", .75, 1),
]

def evaluate(threshold):
    tp = fp = fn = tn = 0
    for _, p, y in rows:
        if p > threshold:
            if y: tp += 1
            else: fp += 1
        else:
            if y: fn += 1
            else: tn += 1
    cost = 10 * fp + 3 * tp + 90 * fn
    return tp, fp, fn, tn, cost

for t in [0.5, 10 / 97, 0.07, 0.0]:
    print(round(t, 4), evaluate(t))
```

| 阈值 | TP | FP | FN | TN | 准确率 | 总成本（元） |
|---|---:|---:|---:|---:|---:|---:|
| 0.50 | 1 | 0 | 2 | 5 | 6/8 | 183 |
| 10/97 (≈0.103) | 2 | 3 | 1 | 2 | 4/8 | 126 |
| 0.07 | 3 | 3 | 0 | 2 | 5/8 | 39 |
| 0.00 | 3 | 5 | 0 | 0 | 3/8 | 59 |

可以看到：把阈值从 0.50 降到理论阈值 0.1031 后，**准确率反而从 75% 降到了 50%，但业务总成本从 183 元降到了 126 元**。不过，不能因为 0.07 在这 8 条样本上成本只有 39 元就直接上线——看着这 8 条标签挑阈值再在同一批样本上汇报收益，属于典型的**阈值过拟合**。规范做法是把时间切开：训练集拟合模型、独立验证集做概率校准和选阈值、更晚的测试集做最终评估，并按用户/订单分组防重试泄露。

<!--lab:math-case-->

#### 概率校准与审核容量约束

1. **排序对不代表校准对**：若另一套模型把所有分数都平方（对 $p \in [0,1]$ 严格单调），**ROC-AUC 完全不变**，但 R417 的分数会从 `0.18` 变成 `0.0324`，直接套用 `0.1031` 就会错把高风险单放行。只有**校准良好的概率**才能直接代入期望成本公式。检验方法：取预测分均值约 0.18 的 1,000 笔独立订单，若实际风险率仅 0.12，标准误约 $\sqrt{\frac{0.12 \times 0.88}{1000}} \approx 0.0103$，差距接近 6 个标准误，说明模型显著高估了概率，需做 Platt Scaling 或等渗回归校准。
2. **人工容量有限时怎么做决策**：如果当前班次只能复核 2 笔，则按每笔订单的预期净收益 `97p - 10` 从大到小取正值的前两笔（即 R419 与 R418，预期节省 62.75 元与 23.95 元）。若每笔审核耗时不同，则转化为带时间预算的 0-1 背包问题。

```python
gains = [(97 * p - 10, key) for key, p, _ in rows if 97 * p > 10]
for gain, key in sorted(gains, reverse=True)[:2]:
    print(key, round(gain, 2))
```

上线前把[阈值选择](https://scikit-learn.org/stable/modules/classification_threshold.html)与[模型评估](https://scikit-learn.org/stable/modules/model_evaluation.html)分开审计；至于模型单次推理耗时、批处理排队会不会突破订单响应预算，进入下一篇系统性能视角。

> **跨书实训 7 / 8**　[上一篇 · 仓库收了两条消息，怎样只出一张拣货单](../Java校招/11-消息队列.md#case-417)　·　[下一篇 · 增加批量大小，能救回审核服务的延迟吗](../单行本/AI Infra完整学习笔记：从GPU、分布式训练到大模型推理与MLOps.md#case-417)

---

## 第 10 章 考前 30 分钟速记

考前最后半小时，按下面四块把全书高频公式和判断边界快速过一遍，重点确认**符号、转置顺序、条件分母与假设前提**。

### 10.1 线代、SVD 与矩阵求导速记

**核心恒等式与分解**：

$$
(AB)^T = B^T A^T, \qquad (AB)^{-1} = B^{-1} A^{-1}, \qquad \operatorname{tr}(AB) = \operatorname{tr}(BA), \qquad \det(AB) = \det(A)\det(B)
$$

$$
\cos(\mathbf{x}, \mathbf{y}) = \frac{\mathbf{x}^T\mathbf{y}}{\lVert\mathbf{x}\rVert_2\lVert\mathbf{y}\rVert_2}, \qquad
\operatorname{proj}_{\mathbf{v}}(\mathbf{x}) = \frac{\mathbf{x}^T\mathbf{v}}{\mathbf{v}^T\mathbf{v}}\mathbf{v}, \qquad
\operatorname{rank}(A^TA) = \operatorname{rank}(AA^T) = \operatorname{rank}(A)
$$

$$
A\mathbf{v} = \lambda \mathbf{v}, \qquad A_{\text{sym}} = U \Lambda U^T, \qquad A = U \Sigma V^T \approx U_k \Sigma_k V_k^T, \qquad \kappa(A) = \frac{\sigma_{\max}}{\sigma_{\min}}
$$

**5 条必背矩阵求导公式与全连接反传**：

$$
\frac{\partial (\mathbf{a}^T \mathbf{x})}{\partial \mathbf{x}} = \mathbf{a}, \qquad
\frac{\partial (\mathbf{x}^T A \mathbf{x})}{\partial \mathbf{x}} = (A + A^T)\mathbf{x}, \qquad
\frac{\partial \lVert \mathbf{x} \rVert_2^2}{\partial \mathbf{x}} = 2\mathbf{x}
$$

$$
\frac{\partial \operatorname{tr}(AB)}{\partial A} = B^T, \qquad
\frac{\partial \log\det(A)}{\partial A} = (A^{-1})^T
$$

- 全连接层 $Z = XW + \mathbf{b}$，上游梯度 $G = \frac{\partial L}{\partial Z}$ $\implies$ $\frac{\partial L}{\partial W} = X^T G$，$\frac{\partial L}{\partial X} = G W^T$，$\frac{\partial L}{\partial \mathbf{b}} = \sum_i G_{i,:}$。

### 10.2 优化器速记（GD、Momentum、Adam 与 AdamW）

- **梯度下降稳定步长上限**：$0 < \eta < \frac{2}{L_{\max}}$（$L_{\max}$ 为 Hessian 最大特征值）。
- **Momentum**：$\mathbf{v}_t = \beta \mathbf{v}_{t-1} + g_t,\quad \theta_{t+1} = \theta_t - \eta \mathbf{v}_t$。
- **Adam（含偏差修正）**：
  $$
  m_t = \beta_1 m_{t-1} + (1-\beta_1)g_t, \qquad v_t = \beta_2 v_{t-1} + (1-\beta_2)g_t^2
  $$
  $$
  \hat{m}_t = \frac{m_t}{1-\beta_1^t}, \qquad \hat{v}_t = \frac{v_t}{1-\beta_2^t}, \qquad \theta_{t+1} = \theta_t - \eta \frac{\hat{m}_t}{\sqrt{\hat{v}_t} + \epsilon}
  $$
- **AdamW（解耦权重衰减）**：$m_t, v_t$ 只用原始梯度 $g_t$，更新式改为 $\theta_{t+1} = (1 - \eta\lambda)\theta_t - \eta \frac{\hat{m}_t}{\sqrt{\hat{v}_t}+\epsilon}$，避免权重衰减被 $\sqrt{\hat{v}_t}$ 扭曲。

### 10.3 概率、独立性与常见分布速记

**条件概率、独立性与期望方差**：

$$
P(A \mid B) = \frac{P(A \cap B)}{P(B)} = \frac{P(B \mid A)P(A)}{\sum_i P(B \mid A_i)P(A_i)}
$$

- **独立**：$P(A\cap B) = P(A)P(B)$；**互斥**：$P(A\cap B) = 0$（正概率事件互斥必不独立）；**两两独立 $\not\implies$ 相互独立**（还需 $P(A\cap B\cap C)=P(A)P(B)P(C)$）。
- **期望与方差**：$E[aX+bY] = aE[X]+bE[Y]$（无条件成立）；$\operatorname{Var}(aX+bY) = a^2\operatorname{Var}(X)+b^2\operatorname{Var}(Y)+2ab\operatorname{Cov}(X,Y)$；独立时 $\operatorname{Var}(X \pm Y) = \operatorname{Var}(X) + \operatorname{Var}(Y)$。
- **全期望与全方差**：$E[X] = E[E[X\mid Y]]$；$\operatorname{Var}(X) = E[\operatorname{Var}(X\mid Y)] + \operatorname{Var}(E[X\mid Y])$。
- **Jensen 不等式**：凸函数 $E[g(X)] \ge g(E[X])$；凹函数（如 $\log$）$E[g(X)] \le g(E[X])$。

考前自检最容易算错的条件概率：先圈出**已知条件（分母）**，再确认分子和分母是否在同一个样本口径下统计。

<!--lab:math-condition-->

**高频分布一页速览**：

| 分布 | 期望 $E[X]$ | 方差 $\operatorname{Var}(X)$ | 核心性质 |
|---|---|---|---|
| $\operatorname{Bernoulli}(p)$ | $p$ | $p(1-p)$ | 单次 0/1 试验 |
| $B(n, p)$ | $np$ | $np(1-p)$ | $n$ 大 $p$ 小 $\to \operatorname{Poisson}(np)$ |
| $\operatorname{Geom}(p)$ | $1/p$ | $(1-p)/p^2$ | 离散无记忆性 |
| $\operatorname{Poisson}(\lambda)$ | $\lambda$ | $\lambda$ | 均值 = 方差 |
| $U(a, b)$ | $(a+b)/2$ | $(b-a)^2/12$ | 逆变换采样起点 $X=F^{-1}(U)$ |
| $\operatorname{Exp}(\lambda)$ | $1/\lambda$ | $1/\lambda^2$ | 连续无记忆性 $P(X>s+t\mid X>s)=P(X>t)$ |
| $N(\mu, \sigma^2)$ | $\mu$ | $\sigma^2$ | 线性封闭、68-95-99.7、CLT 极限 |

- **LLN vs CLT**：LLN 管收敛位置（$\bar{X} \xrightarrow{P} \mu$），CLT 管波动形状（$\frac{\bar{X}-\mu}{\sigma/\sqrt{n}} \xrightarrow{d} N(0,1)$）。
- **双比例 A/B 样本量**：$n \approx \frac{(z_{\alpha/2}+z_\beta)^2[p_0(1-p_0)+p_1(1-p_1)]}{(p_1-p_0)^2}$。

### 10.4 统计推断、分类指标与信息论速记

**统计推断与正则化**：

$$
s^2 = \frac{1}{n-1}\sum_{i=1}^n (X_i - \bar{X})^2, \qquad
\operatorname{MSE}(\hat{\theta}) = \operatorname{Bias}(\hat{\theta})^2 + \operatorname{Var}(\hat{\theta})
$$

$$
\text{Wilson 区间：}\quad \frac{n\hat{p} + z^2/2}{n+z^2} \pm \frac{z\sqrt{n\hat{p}(1-\hat{p}) + z^2/4}}{n+z^2}
$$

- **高斯噪声 MLE $\iff$ MSE**；**伯努利/多项分布 MLE $\iff$ 交叉熵**；
- **MAP + 高斯先验 $\iff$ $L_2$ 正则**；**MAP + 拉普拉斯先验 $\iff$ $L_1$ 正则**。

**分类指标**：

$$
\text{Precision} = \frac{TP}{TP+FP}, \qquad \text{Recall (TPR)} = \frac{TP}{TP+FN}, \qquad \text{FPR} = \frac{FP}{FP+TN}, \qquad F_1 = \frac{2PR}{P+R}
$$

- ROC-AUC = 随机正负对中正样本打分高于负样本的概率（对单调变换不变）；极度不平衡时优先看 **PR-AUC**。

**信息论与损失函数**：

$$
H(p) = -\sum_x p(x)\log p(x), \qquad
H(p, q) = -\sum_x p(x)\log q(x), \qquad
D_{\text{KL}}(p \Vert q) = \sum_x p(x)\log\frac{p(x)}{q(x)}
$$

$$
H(p, q) = H(p) + D_{\text{KL}}(p \Vert q), \qquad
I(X; Y) = H(Y) - H(Y \mid X), \qquad
\frac{\partial L_{\text{CE}}}{\partial z_i} = \hat{y}_i - y_i
$$

**延伸参考**：
- Stanford CS229 VIP Cheatsheet 中文版：[线性代数与微积分](https://stanford.edu/~shervine/l/zh/teaching/cs-229/refresher-algebra-calculus)、[概率与统计](https://stanford.edu/~shervine/l/zh/teaching/cs-229/refresher-probabilities-statistics)
- [Mathematics for Machine Learning](https://mml-book.github.io/)
- [The Matrix Cookbook](https://www.math.uwaterloo.ca/~hwolkowi/matrixcookbook.pdf)
- [The Matrix Calculus You Need For Deep Learning](https://explained.ai/matrix-calculus/)
