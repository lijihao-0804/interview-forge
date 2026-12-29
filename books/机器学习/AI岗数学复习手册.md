# AI 岗数学复习手册：线代、微积分、概率与信息论

> **适合人群**：大学学过线代、微积分和概率论，准备算法/AI 岗笔试与面试时已经忘得差不多，想在 1～2 天内把核心公式和直觉重新串起来的同学。
>
> **使用方法**：每一节按「核心定义 → 几何/ML 直觉 → 公式与短代码验证 → 面试易错点」组织。不要求从头证明定理，重点是看懂公式在模型里干什么用、会手算小例子、能用一两句话答出面试追问。带 `★` 的小节是笔试与一面高频，时间紧张时优先刷 `★` 和第 9、10 章。

### 章节权重与复习路线

| 章节 | 面试频率 | 核心考点 | 典型面试追问 |
|---|:---:|---|---|
| 第 1 章 向量与矩阵 | ★★★ | 内积、范数、余弦相似度、矩阵形状、秩与可逆 | 为什么检索用余弦相似度？$A^TA$ 有什么性质？ |
| 第 2 章 线性变换、特征值与 SVD | ★★★ | 特征分解、半正定、SVD 低秩近似、PCA 原理 | PCA 和 SVD 什么关系？为什么 PCA 前要标准化？ |
| 第 3 章 矩阵微积分与优化 | ★★★ | 梯度、Hessian、链式法则、反向传播、SGD/Momentum/Adam | 反向传播本质是什么？学习率太大/太小会怎样？ |
| 第 4 章 概率基础 | ★★★ | 条件概率、全概率、贝叶斯公式、独立与互斥 | 互斥和独立有什么区别？贝叶斯里的先验/似然/后验？ |
| 第 5 章 随机变量、期望与方差 | ★★★ | 期望线性性、方差/协方差、全期望与全方差 | 不相关一定独立吗？方差什么时候能直接相加？ |
| 第 6 章 常见分布 | ★★☆ | 六大分布期望方差、大数定律、中心极限定理 | 二项分布什么时候能用泊松近似？CLT 说了什么？ |
| 第 7 章 参数估计与统计推断 | ★★★ | 无偏方差、MLE、MAP 与正则化、偏差-方差、p 值、ROC-AUC | 样本方差为什么除以 $n-1$？L1/L2 对应什么先验？ |
| 第 8 章 信息论与损失函数 | ★★★ | 熵、交叉熵、KL 散度、Softmax 梯度、互信息 | 为什么分类用交叉熵不用 MSE？KL 为什么不对称？ |
| 第 9 章 高频题型速查与实战 | ★★★ | 数据泄露排查、训练闭环、阈值与成本决策（工单 417） | AUC 很高为什么上线阈值还是错了？ |
| 第 10 章 考前 30 分钟速记 | ★★★ | 全书公式一页速览、条件概率分母自检 | 考前快速过一遍核心公式与易错清单 |

---

## 第 1 章 线性代数：向量与矩阵

线性代数在机器学习里主要做两件事：**表示数据与参数**（向量、矩阵、张量），以及**批量做线性组合**（矩阵乘法）。笔试题最常考维度对齐、余弦相似度、秩与可逆条件。

### 1.1 基本对象：标量、向量、矩阵与张量

- **标量（Scalar）**：单个实数，记为 $a \in \mathbb{R}$。
- **向量（Vector）**：一列有序的数，默认是**列向量**，记为 $\mathbf{x} \in \mathbb{R}^n$；写成行向量时记为 $\mathbf{x}^T$：

$$
\mathbf{x} = \begin{bmatrix} x_1 \\ x_2 \\ \vdots \\ x_n \end{bmatrix} \in \mathbb{R}^n
$$

- **矩阵（Matrix）**：$m$ 行 $n$ 列的二维数表，记为 $A \in \mathbb{R}^{m \times n}$，$A_{ij}$ 表示第 $i$ 行第 $j$ 列的元素。在 ML 中，数据矩阵 $X \in \mathbb{R}^{n \times d}$ 通常每行是一个样本、每列是一个特征。
- **张量（Tensor）**：更高维的数组。深度学习中常见形状如图像 `[batch, channel, height, width]`、文本 `[batch, seq_len, hidden_dim]`。

> 工程细节：向量和矩阵本身不带列名。线上推理时如果把两个特征列顺序搞反，矩阵乘法照样能算，但预测结果全错，因此模型产物必须同时保存特征顺序和预处理参数。

### 1.2 ★ 向量运算：内积、外积、范数与投影

**内积（点积，Dot Product）**：

$$
\mathbf{x}^T \mathbf{y} = \sum_{i=1}^{n} x_i y_i = \lVert \mathbf{x} \rVert_2 \lVert \mathbf{y} \rVert_2 \cos\theta
$$

- **ML 直觉**：线性模型打分 $s = \mathbf{w}^T \mathbf{x} + b$、Attention 里 Query 和 Key 的相似度 $q^T k$，本质都是内积。批量样本 $X \in \mathbb{R}^{n \times d}$ 乘权重矩阵 $W \in \mathbb{R}^{d \times h}$，就是一次性对 $n$ 个样本算 $h$ 组内积。

<!--lab:math-product-->

**外积（Outer Product）**：

$$
\mathbf{x}\mathbf{y}^T = \begin{bmatrix}
x_1 y_1 & \cdots & x_1 y_n \\
\vdots & \ddots & \vdots \\
x_m y_1 & \cdots & x_m y_n
\end{bmatrix} \in \mathbb{R}^{m \times n}
$$

外积得到的是一个**秩至多为 1** 的矩阵（每一列都是 $\mathbf{x}$ 的倍数），在 SVD 展开和 LoRA 低秩更新中很常见。

**范数（Norm）**：衡量向量的“长度”。

$$
\lVert \mathbf{x} \rVert_1 = \sum_{i=1}^{n} |x_i|, \qquad
\lVert \mathbf{x} \rVert_2 = \sqrt{\sum_{i=1}^{n} x_i^2}, \qquad
\lVert \mathbf{x} \rVert_\infty = \max_i |x_i|
$$

- $L_1$ 范数是曼哈顿距离，在正则化里容易把权重压成 0（稀疏）；
- $L_2$ 范数是欧几里得距离，可微且平滑，惩罚大权重更狠。

**余弦相似度与正交投影**：

$$
\cos(\mathbf{x}, \mathbf{y}) = \frac{\mathbf{x}^T \mathbf{y}}{\lVert \mathbf{x} \rVert_2 \lVert \mathbf{y} \rVert_2} \in [-1, 1]
$$

将向量 $\mathbf{x}$ 投影到非零方向 $\mathbf{v}$ 上的投影向量为：

$$
\operatorname{proj}_{\mathbf{v}}(\mathbf{x}) = \frac{\mathbf{x}^T \mathbf{v}}{\mathbf{v}^T \mathbf{v}} \mathbf{v}
$$

- **几何直觉**：余弦相似度把向量长度归一掉了，**只看方向，不看模长**，所以在文本 Embedding 检索、推荐召回中非常常用（避免长文档因为词频高而天然占优）。投影残差 $\mathbf{x} - \operatorname{proj}_{\mathbf{v}}(\mathbf{x})$ 一定与 $\mathbf{v}$ 正交（内积为 0），这是最小二乘和 PCA 的几何底座。

<!--lab:math-projection-->

```python
import numpy as np

x = np.array([3.0, 4.0])
v = np.array([1.0, 1.0])
cos_sim = (x @ v) / (np.linalg.norm(x) * np.linalg.norm(v))
proj = ((x @ v) / (v @ v)) * v
residual = x - proj
assert np.isclose(residual @ v, 0.0)  # 残差与投影方向正交
print(f"cos={cos_sim:.4f}, proj={proj}")
```

### 1.3 ★ 矩阵乘法、形状与常用性质

矩阵乘法定义：若 $A \in \mathbb{R}^{m \times n}$、$B \in \mathbb{R}^{n \times p}$，则乘积 $C = AB \in \mathbb{R}^{m \times p}$：

$$
C_{ij} = \sum_{k=1}^{n} A_{ik} B_{kj}
$$

**可乘条件**：左边矩阵的**列数**必须等于右边矩阵的**行数**（中间维度对齐并被求和消掉）。

```mermaid
flowchart LR
  A["A (m × n)"] --> M["矩阵乘法 A @ B"]
  B["B (n × p)"] --> M
  M --> C["结果 C (m × p)"]
```

理解 $A\mathbf{x}$ 有两个等价视角：
1. **按行看**：结果的第 $i$ 个数是 $A$ 的第 $i$ 行与 $\mathbf{x}$ 的内积；
2. **按列看**：$A\mathbf{x} = \sum_{j=1}^{n} x_j \mathbf{a}_{:,j}$，是 $A$ 各列的线性组合。所有可能的输出构成 $A$ 的**列空间**。

**必背矩阵性质**（逆和行列式仅对**方阵**有定义）：

$$
(AB)^T = B^T A^T, \qquad (AB)^{-1} = B^{-1} A^{-1}
$$

$$
\operatorname{tr}(AB) = \operatorname{tr}(BA), \qquad \det(AB) = \det(A)\det(B)
$$

- **迹（Trace）**：方阵主对角线元素之和 $\operatorname{tr}(A) = \sum_i A_{ii}$，满足循环不变性 $\operatorname{tr}(ABC) = \operatorname{tr}(CAB)$，且等于所有特征值之和。
- **不满足交换律**：一般 $AB \neq BA$（甚至维度都不一定合法）。

### 1.4 ★ 秩、逆、行列式与线性方程组

- **秩（Rank）** $\operatorname{rank}(A)$：矩阵中线性无关的列（或行）的最大数量，等于列空间的维度。行秩永远等于列秩，且满足：

$$
\operatorname{rank}(AB) \le \min(\operatorname{rank}(A), \operatorname{rank}(B))
$$

- **满秩与可逆**：对 $n \times n$ 方阵 $A$，以下条件**完全等价**：
  1. $A$ 可逆（存在 $A^{-1}$ 使 $AA^{-1} = A^{-1}A = I$）；
  2. $\operatorname{rank}(A) = n$（满秩，列向量线性无关）；
  3. $\det(A) \neq 0$；
  4. $A$ 没有 0 特征值；
  5. 对任意 $\mathbf{b}$，线性方程组 $A\mathbf{x} = \mathbf{b}$ 有**唯一解** $\mathbf{x} = A^{-1}\mathbf{b}$。
- **行列式的几何意义**：$|\det(A)|$ 是线性变换 $A$ 对空间体积（二维是面积）的缩放倍数；$\det(A) = 0$ 说明空间被压扁到了更低维度，信息丢失，因此无法还原（不可逆）。

<!--lab:math-rank-->

### 1.5 面试怎么答 & 易错点

- **$A^T A$ 和 $A A^T$ 的性质**：对任意实矩阵 $A$，它们都是**对称半正定矩阵**（因为 $\mathbf{x}^T (A^T A)\mathbf{x} = \lVert A\mathbf{x} \rVert_2^2 \ge 0$），且 $\operatorname{rank}(A^T A) = \operatorname{rank}(A A^T) = \operatorname{rank}(A)$。
- **线性回归为什么有时解不唯一？** 正规方程 $(X^T X)\mathbf{w} = X^T \mathbf{y}$ 需要 $X^T X$ 可逆；当特征之间存在共线性（某列是其他列的线性组合）或特征数 $d >$ 样本数 $n$ 时，$X^T X$ 不满秩、不可逆。工程上通过加 $L_2$ 正则项 $(X^T X + \lambda I)$ 或用 SVD 伪逆解决。
- **常见失分点**：转置和求逆拆括号忘记**调换顺序**（$(AB)^T = B^T A^T$）；对非方阵谈行列式或逆矩阵。

---

## 第 2 章 线性变换、特征值与 SVD

这一章是线代面试的重头戏。核心思路只有一条：**矩阵就是对空间做拉伸、旋转或投影的变换**；特征分解和 SVD 都是在帮我们找到这台变换器“最省事的坐标系”。

### 2.1 ★ 线性变换与基向量

矩阵乘法 $T(\mathbf{x}) = A\mathbf{x}$ 就是线性变换：直线变完还是直线，原点保持不动。旋转、缩放、投影、剪切都可以写成矩阵。

怎么一眼看出 $A$ 干了什么？看它的列向量：
- 标准基 $\mathbf{e}_1 = [1, 0]^T$ 变换后落到 $A\mathbf{e}_1$（即 $A$ 的第 1 列）；
- 标准基 $\mathbf{e}_2 = [0, 1]^T$ 变换后落到 $A\mathbf{e}_2$（即 $A$ 的第 2 列）。

因此，**矩阵的每一列，就是对应标准基向量变换后的新位置**。

<!--lab:math-basis-->

### 2.2 ★ 主方向、特征值与特征向量

**PCA 的直观问题**：给定中心化后的数据矩阵 $Z \in \mathbb{R}^{n \times d}$，找一个单位方向 $\mathbf{u}$（$\lVert \mathbf{u} \rVert_2 = 1$），让所有样本投影到 $\mathbf{u}$ 后的方差（能量）最大：

$$
\max_{\lVert \mathbf{u} \rVert_2 = 1} \frac{1}{n-1} \lVert Z\mathbf{u} \rVert_2^2 = \max_{\lVert \mathbf{u} \rVert_2 = 1} \mathbf{u}^T C \mathbf{u}, \qquad C = \frac{1}{n-1} Z^T Z
$$

<!--lab:math-pca-->

用拉格朗日乘子法对 $\mathbf{u}^T C \mathbf{u} - \lambda(\mathbf{u}^T \mathbf{u} - 1)$ 求导并令为 0，立刻得到 $C\mathbf{u} = \lambda \mathbf{u}$——这就是**特征值与特征向量**的定义。

**特征值与特征向量**：对方阵 $A \in \mathbb{R}^{n \times n}$，若存在非零向量 $\mathbf{z}$ 和标量 $\lambda$ 满足：

$$
A\mathbf{z} = \lambda \mathbf{z}
$$

则 $\lambda$ 称为特征值，$\mathbf{z}$ 称为对应的特征向量。
- **几何直觉**：绝大多数向量经过 $A$ 变换后方向都会偏转，但**特征向量方向不变**，只被拉伸或压缩 $\lambda$ 倍（$\lambda < 0$ 表示反向）。
- **两个必背恒等式**：所有特征值之和等于迹 $\sum_i \lambda_i = \operatorname{tr}(A)$；所有特征值之积等于行列式 $\prod_i \lambda_i = \det(A)$。

<!--lab:math-eigen-->

**实对称矩阵的谱定理（Spectral Theorem）**：若 $A = A^T$，则：
1. 所有特征值都是**实数**；
2. 不同特征值对应的特征向量彼此**正交**；
3. 一定可以正交对角化：

$$
A = U \Lambda U^T, \qquad U^T U = I
$$

其中 $U$ 的列是单位正交特征向量，$\Lambda = \operatorname{diag}(\lambda_1, \dots, \lambda_n)$。

### 2.3 ★ 半正定矩阵（PSD）

对称矩阵 $A = A^T$ 称为**半正定（Positive Semi-Definite, PSD）**，若对任意向量 $\mathbf{x} \in \mathbb{R}^n$：

$$
\mathbf{x}^T A \mathbf{x} \ge 0
$$

若对所有非零 $\mathbf{x}$ 严格 $> 0$，则称为**正定（PD）**。

**等价判别**：对称矩阵半正定 $\iff$ 所有特征值 $\lambda_i \ge 0$（正定 $\iff$ 所有 $\lambda_i > 0$）。
- **ML 中常见半正定矩阵**：协方差矩阵 $\frac{1}{n-1}Z^TZ$、Gram 矩阵 $A^TA$、核矩阵（Kernel Matrix）、凸函数的 Hessian 矩阵。

### 2.4 ★ SVD 奇异值分解与低秩近似

特征分解只适用于**方阵**，而机器学习里的数据矩阵 $A \in \mathbb{R}^{m \times n}$ 往往不是方阵。**奇异值分解（SVD）对任意实矩阵都成立**：

$$
A = U \Sigma V^T
$$

- $U \in \mathbb{R}^{m \times m}$：左奇异向量组成的正交矩阵（$AA^T$ 的特征向量）；
- $\Sigma \in \mathbb{R}^{m \times n}$：非负奇异值对角矩阵，$\sigma_1 \ge \sigma_2 \ge \dots \ge \sigma_r > 0$（$r = \operatorname{rank}(A)$）；
- $V \in \mathbb{R}^{n \times n}$：右奇异向量组成的正交矩阵（$A^TA$ 的特征向量）。

**几何直觉**：任意矩阵变换都可以拆成三步——先在输入空间做旋转（$V^T$），再沿坐标轴缩放并升降维（$\Sigma$），最后在输出空间做旋转（$U$）。

**低秩近似（Eckart-Young 定理）**：只保留前 $k$ 个最大奇异值：

$$
A \approx A_k = \sum_{i=1}^{k} \sigma_i \mathbf{u}_i \mathbf{v}_i^T = U_k \Sigma_k V_k^T
$$

$A_k$ 是所有秩不超过 $k$ 的矩阵中，在 Frobenius 范数和谱范数下**重构误差最小**的近似（误差平方和等于丢弃奇异值的平方和 $\sum_{i>k} \sigma_i^2$）。这是图像压缩、推荐系统矩阵分解、大模型权重低秩压缩的共同数学基础。

<!--lab:math-svd-->

### 2.5 ★ PCA 与 SVD 的关系、伪逆与病态方程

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

可见：$C$ 的特征向量就是 $Z$ 的**右奇异向量 $V$**，$C$ 的特征值就是 $\lambda_i = \frac{\sigma_i^2}{n-1}$。直接对 $Z$ 做 SVD 既避免了显式构造 $d \times d$ 协方差矩阵（高维时省内存），又避免了对 $Z$ 平方导致条件数平方、数值精度下降。

```mermaid
flowchart LR
  X["原始矩阵 X"] --> Z["中心化/标准化 Z"]
  Z --> SVD["SVD: Z = U Σ Vᵀ"]
  SVD --> V["取前 k 列右奇异向量 V_k"]
  V --> P["降维结果 Z_new = Z V_k"]
```

**Moore-Penrose 伪逆与病态问题**：
当 $A$ 不是方阵或奇异值极小时，最小二乘解 $\min_{\mathbf{w}} \lVert A\mathbf{w} - \mathbf{y} \rVert_2^2$ 可用 SVD 伪逆写出：

$$
\mathbf{w}^* = A^+ \mathbf{y} = V \Sigma^+ U^T \mathbf{y} = \sum_{\sigma_i > 0} \frac{\mathbf{u}_i^T \mathbf{y}}{\sigma_i} \mathbf{v}_i
$$

注意分母里的 $\sigma_i$：如果某个奇异值非常小（矩阵**条件数** $\kappa(A) = \sigma_{\max}/\sigma_{\min}$ 很大），观测噪声 $\mathbf{y}$ 在该方向上会被放大 $1/\sigma_i$ 倍，导致权重剧烈震荡。截断小奇异值（Truncated SVD）或加 $L_2$ 正则（把 $1/\sigma_i$ 变成 $\frac{\sigma_i}{\sigma_i^2 + \lambda}$）就是为了压住这种噪声放大。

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
```

### 2.6 面试怎么答 & 易错点

- **PCA 是无监督的**：它只找输入特征方差最大的方向，**不看标签 $y$**。如果真正区分标签的信号恰巧落在方差很小的方向上，PCA 降维反而会把有效特征扔掉。
- **防数据泄露**：均值、标准差和主成分方向 $V_k$ 只能在**训练集**上 `fit`，验证集和测试集只能用训练集的参数做 `transform`。
- **高频坑**：PCA 找的是**方差最大**的方向（等价于**重构误差最小**），别说成“方差最小”；协方差矩阵特征值一定 $\ge 0$。

---

## 第 3 章 矩阵微积分与优化基础

模型训练的本质就是“定义损失函数 $L(\theta)$ → 求梯度 $\nabla_\theta L$ → 沿负梯度更新参数”。矩阵求导不用死记几十条公式，抓住**形状对齐、链式法则、5 条常用公式**就够应付绝大多数笔面试。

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

梯度指向函数值**上升最快**的方向，因此最小化损失时要往**负梯度方向** $-\nabla_{\mathbf{x}} f$ 走。

**Hessian 矩阵**：标量函数的二阶偏导矩阵 $H_{ij} = \frac{\partial^2 f}{\partial x_i \partial x_j}$（对称矩阵），描述曲率：
- 若在定义域内 Hessian 处处**半正定**（$H \succeq 0$），则 $f$ 是**凸函数**；
- 凸函数有个极好的性质：**任意局部最小值就是全局最小值**（如线性回归 MSE、逻辑回归交叉熵）。深度神经网络的损失通常是非凸的，存在大量鞍点（梯度为 0 但 Hessian 既有正特征值又有负特征值）。

### 3.2 ★ 链式法则与反向传播

复合函数 $L = f(g(x))$ 的求导法则：

$$
\frac{dL}{dx} = \frac{dL}{dg} \cdot \frac{dg}{dx}
$$

**反向传播（Backpropagation）** 没有任何神秘之处：前向传播时按计算图把中间结果缓存下来，反向传播时从输出损失 $L$ 开始，沿计算图反方向把“上游传回的梯度”乘以“本节点的局部导数”，逐层传给每个参数。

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

对一个全连接层 $Z = XW + \mathbf{b}$（$X \in \mathbb{R}^{n \times d}, W \in \mathbb{R}^{d \times h}, Z \in \mathbb{R}^{n \times h}$），假设上游已经传回损失对输出的梯度 $G = \frac{\partial L}{\partial Z} \in \mathbb{R}^{n \times h}$，只需用**形状对齐**就能一秒写出三个梯度：

$$
\frac{\partial L}{\partial W} = X^T G \in \mathbb{R}^{d \times h}, \qquad
\frac{\partial L}{\partial X} = G W^T \in \mathbb{R}^{n \times d}, \qquad
\frac{\partial L}{\partial \mathbf{b}} = \sum_{i=1}^{n} G_{i,:} \in \mathbb{R}^h
$$

<!--lab:math-backward-->

### 3.3 ★ 必背矩阵求导公式与梯度检验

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

> 特例：当 $A$ 是对称矩阵时，$\frac{\partial (\mathbf{x}^T A \mathbf{x})}{\partial \mathbf{x}} = 2A\mathbf{x}$。把它用到线性回归损失 $L(\mathbf{w}) = \lVert X\mathbf{w} - \mathbf{y} \rVert_2^2$ 上，求导令为 0，立刻得到正规方程 $2X^T(X\mathbf{w} - \mathbf{y}) = 0 \Rightarrow \mathbf{w} = (X^T X)^{-1} X^T \mathbf{y}$。

**有限差分梯度检验（Gradient Checking）**：手写反向传播或自定义算子时，用中心差分验证解析梯度是否正确：

$$
\frac{\partial L}{\partial \theta_i} \approx \frac{L(\theta + \epsilon \mathbf{e}_i) - L(\theta - \epsilon \mathbf{e}_i)}{2\epsilon}
$$

通常取 $\epsilon = 10^{-5}$，相对误差 $< 10^{-6}$ 说明反传实现大概率无误。注意必须逐坐标检验（只检单一方向可能漏掉正交方向上的错误）。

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

### 3.4 ★ 梯度下降与学习率

最基本的迭代更新公式：

$$
\theta_{t+1} = \theta_t - \eta \nabla_\theta L(\theta_t)
$$

- **学习率 $\eta$ 的影响**：
  - $\eta$ **太小**：收敛极慢，甚至卡在平坦区域；
  - $\eta$ **太大**：跨过极小值点反复震荡，甚至损失爆炸发散（对 $L$-光滑函数，稳定步长上限约为 $\eta < \frac{2}{L_{\max}}$，其中 $L_{\max}$ 是 Hessian 的最大特征值）。
- **三种常见形态**：Batch GD（全量，稳但慢）、SGD（单样本，快但噪声大）、Mini-batch SGD（工程标配，兼顾 GPU 并行与泛化噪声）。

<!--lab:math-descent-->

### 3.5 ★ Momentum 与 Adam

当损失地形是“狭长峡谷”（不同方向曲率差距很大、条件数大）时，普通 SGD 会在峡谷两侧剧烈来回震荡，沿谷底前进很慢。

**动量法（Momentum）**：对历史梯度做指数加权平均，抵消来回震荡、累加一致方向：

$$
\mathbf{v}_t = \beta \mathbf{v}_{t-1} + \nabla_\theta L(\theta_t), \qquad \theta_{t+1} = \theta_t - \eta \mathbf{v}_t
$$

**Adam（Adaptive Moment Estimation）**：同时维护梯度的一阶矩（动量 $m_t$）和二阶矩（梯度平方的滑动平均 $v_t$），并做偏差修正：

$$
\hat{m}_t = \frac{m_t}{1 - \beta_1^t}, \qquad \hat{v}_t = \frac{v_t}{1 - \beta_2^t}, \qquad \theta_{t+1} = \theta_t - \eta \frac{\hat{m}_t}{\sqrt{\hat{v}_t} + \epsilon}
$$

- **直觉**：每个参数都有自己的自适应有效步长——梯度常年很大的方向步长自动变小，梯度稀疏/很小的方向步长相对放大。大模型训练普遍用 **AdamW**（把权重衰减与梯度更新解耦，避免 $L_2$ 正则被二阶矩缩放变形）。

<!--lab:math-momentum-->

### 3.6 面试怎么答 & 易错点

- **为什么 Batch Size 变大后通常要调大学习率？** 大 Batch 的梯度方差更小、更接近真实梯度，允许走更大一步（线性缩放或平方根缩放，配合 Warmup 防止初期震荡）。
- **梯度为 0 一定是极小值吗？** 不一定，可能是极大值或**鞍点**（高维神经网络中绝大多数驻点都是鞍点）。
- **手算链式法则漏掉批量平均**：如果损失用了 `mean` 而不是 `sum`，别忘了梯度要除以 batch size $n$。

---

## 第 4 章 概率基础

概率题最容易丢分的原因不是不会算，而是**没分清条件方向（把 $P(A\mid B)$ 和 $P(B\mid A)$ 写反）**，以及**把互斥当独立**。做题先写清事件和分母。

### 4.1 ★ 样本空间、事件与概率公理

- **样本空间 $S$**：所有可能结果的集合；**事件 $E$**：$S$ 的子集。
- **三条公理**：
  1. 非负性：$0 \le P(E) \le 1$；
  2. 规范性：$P(S) = 1$；
  3. 可加性：若 $E_1, \dots, E_n$ 两两**互斥**（$E_i \cap E_j = \emptyset$），则 $P\left(\bigcup_{i=1}^n E_i\right) = \sum_{i=1}^n P(E_i)$。
- 一般容斥公式：$P(A \cup B) = P(A) + P(B) - P(A \cap B)$。

### 4.2 排列、组合与抽样

- **排列（有序）**：从 $n$ 个不同元素中取 $r$ 个排成一列：

$$
P(n, r) = \frac{n!}{(n-r)!}
$$

- **组合（无序）**：从 $n$ 个不同元素中选 $r$ 个组成集合：

$$
C(n, r) = \binom{n}{r} = \frac{n!}{r!(n-r)!}
$$

抽样题先确认两件事：**有没有顺序**，以及**放不放回**（放回时每次抽样独立且分母不变；不放回时分母每次减 1）。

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

**经典直觉（罕见病检测陷阱）**：某种病患病率 $P(D)=0.1\%$，检测灵敏度 $P(+\mid D)=99\%$，误报率 $P(+\mid \neg D)=1\%$。一个人测出阳性，真患病的概率是多少？

$$
P(D \mid +) = \frac{0.99 \times 0.001}{0.99 \times 0.001 + 0.01 \times 0.999} \approx 9.0\%
$$

并不是 99%！因为健康基数太大（先验极低），哪怕 1% 的误报率也会产生大量假阳性，淹没真阳性。风控、欺诈检测、罕见点击率预估中完全同理。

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

- **必考辨析**：只要 $P(A) > 0$ 且 $P(B) > 0$，**互斥和独立水火不容**！互斥说明 $A$ 发生时 $B$ 绝对不会发生（$P(B \mid A) = 0 \neq P(B)$），它们不仅不独立，反而是极度相关的。
- **两两独立 $\neq$ 相互独立**：三个事件 $A, B, C$ 满足两两独立，还必须额外验证 $P(A \cap B \cap C) = P(A)P(B)P(C)$ 才算相互独立。

<!--lab:math-independent-->

### 4.5 面试怎么答 & 易错点

- **朴素贝叶斯“朴素”在哪里？** 假设给定类别 $Y$ 时，各特征 $X_1, \dots, X_d$ **条件独立**：$P(X_1,\dots,X_d \mid Y) = \prod_j P(X_j \mid Y)$，从而把指数级联合概率估计简化为各特征单独统计。
- **生成模型 vs 判别模型**：生成模型学联合分布 $P(X, Y) = P(X\mid Y)P(Y)$（如朴素贝叶斯、GMM、扩散模型），判别模型直接学条件分布 $P(Y \mid X)$（如逻辑回归、SVM、大多数分类神经网络）。

---

## 第 5 章 随机变量、期望与方差

这一章是笔试计算题的主力。核心套路：**期望看线性性（永远能拆），方差看协方差（独立才能直接加）**。

### 5.1 ★ 随机变量、PMF / PDF 与 CDF

随机变量 $X$ 把样本空间里的每个结果映射成一个实数。

- **离散型**：用概率质量函数（PMF）$p(x) = P(X = x)$ 描述，满足 $\sum_x p(x) = 1$。
- **连续型**：用概率密度函数（PDF）$f(x) \ge 0$ 描述，满足 $\int_{-\infty}^{+\infty} f(x)\,dx = 1$。注意：**连续随机变量在单点的概率永远为 0**（$P(X=x)=0$），且密度值 $f(x)$ 可以大于 1，只有区间积分 $\int_a^b f(x)\,dx$ 才是概率。
- **累积分布函数（CDF）**：$F(x) = P(X \le x)$，单调不减，连续型满足 $f(x) = \frac{dF(x)}{dx}$。

### 5.2 ★ 期望与线性性

$$
\text{离散：} E[X] = \sum_i x_i p(x_i), \qquad
\text{连续：} E[X] = \int_{-\infty}^{+\infty} x f(x)\,dx
$$

**期望的线性性（永远成立，不要求独立！）**：

$$
E[aX + bY + c] = aE[X] + bE[Y] + c
$$

这是做概率计算题最强的捷径：把复杂随机变量拆成一堆指示变量（0/1 变量）之和，直接对每一项求期望再相加，完全不用管它们之间是否相关。

<!--lab:math-moment-->

### 5.3 ★ 方差、协方差与相关系数

**方差（Variance）**：衡量随机变量围绕均值的波动幅度：

$$
\operatorname{Var}(X) = E\big[(X - E[X])^2\big] = E[X^2] - (E[X])^2
$$

标准差 $\sigma_X = \sqrt{\operatorname{Var}(X)}$，与 $X$ 同量纲。缩放性质：$\operatorname{Var}(aX + b) = a^2 \operatorname{Var}(X)$（加常数不改波动，乘常数方差乘平方）。

**协方差（Covariance）与皮尔逊相关系数**：

$$
\operatorname{Cov}(X, Y) = E\big[(X - E[X])(Y - E[Y])\big] = E[XY] - E[X]E[Y]
$$

$$
\rho_{XY} = \frac{\operatorname{Cov}(X, Y)}{\sigma_X \sigma_Y} \in [-1, 1]
$$

**线性组合的方差**：

$$
\operatorname{Var}(aX + bY) = a^2 \operatorname{Var}(X) + b^2 \operatorname{Var}(Y) + 2ab\operatorname{Cov}(X, Y)
$$

- 当 $X, Y$ 正相关（$\operatorname{Cov} > 0$）时，做**和**会放大波动，做**差**反而会抵消共同波动（这也是 A/B 测试中 CUPED 方差缩减和配对检验的核心思想）；
- 当 $X, Y$ 独立（或不相关）时，$\operatorname{Cov}(X, Y) = 0$，此时 $\operatorname{Var}(X \pm Y) = \operatorname{Var}(X) + \operatorname{Var}(Y)$（注意：**减号出来也是加号**！）。

<!--lab:math-covariance-->

### 5.4 ★ 独立、不相关、全期望与全方差

**独立 vs 不相关**：
- **独立 $\implies$ 不相关**（$\operatorname{Cov}(X,Y)=0$）；
- **不相关 $\not\implies$ 独立**：协方差只度量**线性**相关性。经典反例：设 $X \sim U(-1, 1)$，$Y = X^2$，则 $E[XY] = E[X^3] = 0 = E[X]E[Y]$，两者不相关，但 $Y$ 完全由 $X$ 决定，强烈依赖。
- **重要特例**：对**联合正态分布**，不相关等价于独立。

**全期望公式（Law of Total Expectation）**：先按组 $Y$ 求组内均值，再对组求加权平均：

$$
E[X] = E\big[E[X \mid Y]\big]
$$

**全方差公式（Law of Total Variance）**：总方差 = 组内平均方差 + 组间均值的方差：

$$
\operatorname{Var}(X) = \underbrace{E\big[\operatorname{Var}(X \mid Y)\big]}_{\text{组内无法解释的波动}} + \underbrace{\operatorname{Var}\big(E[X \mid Y]\big)}_{\text{分组解释掉的波动}}
$$

- **ML 直觉**：决策树分裂、回归里的 $R^2$（解释方差比例），本质上都是找一个分组/特征 $Y$，让第二项 $\operatorname{Var}(E[X \mid Y])$ 尽量大、残余组内方差尽量小。

<!--lab:math-split-->

```python
import numpy as np

# 反例验证：Y = X^2 与 X 强相关但协方差为 0
rng = np.random.default_rng(42)
x = rng.uniform(-1, 1, size=200_000)
y = x ** 2
print("Cov(X, X^2) ≈", round(np.cov(x, y)[0, 1], 4))  # 接近 0
```

### 5.5 常见陷阱

1. **$E[XY] = E[X]E[Y]$** 仅在不相关/独立时成立，不能无条件拆开；
2. **$\operatorname{Var}(X - Y) = \operatorname{Var}(X) + \operatorname{Var}(Y)$**（独立时是相加不是相减）；
3. **Jensen 不等式陷阱**：对非线性函数 $g$，一般 $E[g(X)] \neq g(E[X])$。例如 $X > 0$ 时 $1/X$ 是凸函数，故 $E[1/X] \ge 1/E[X]$，笔试常用来设坑。

---

## 第 6 章 常见分布

面试一般不考手默复杂密度函数，核心是**根据业务场景认出分布、背熟期望和方差、理解分布之间的近似关系**，以及讲清大数定律与中心极限定理的区别。

### 6.1 ★ 六大高频分布速查表

| 分布 | 记号 | 期望 $E[X]$ | 方差 $\operatorname{Var}(X)$ | 典型场景 |
|---|---|---|---|---|
| 伯努利 | $X \sim \operatorname{Bernoulli}(p)$ | $p$ | $p(1-p)$ | 单次点击/转化（0 或 1） |
| 二项 | $X \sim B(n, p)$ | $np$ | $np(1-p)$ | 固定 $n$ 次独立曝光中的总点击数 |
| 泊松 | $X \sim \operatorname{Poisson}(\lambda)$ | $\lambda$ | $\lambda$ | 单位时间内到达的请求数、报错数 |
| 均匀 | $X \sim U(a, b)$ | $\frac{a+b}{2}$ | $\frac{(b-a)^2}{12}$ | 随机数生成、区间等可能采样 |
| 指数 | $X \sim \operatorname{Exp}(\lambda)$ | $\frac{1}{\lambda}$ | $\frac{1}{\lambda^2}$ | 两次请求之间的等待时间（无记忆性） |
| 正态 | $X \sim N(\mu, \sigma^2)$ | $\mu$ | $\sigma^2$ | 测量噪声、大样本均值的近似分布 |

### 6.2 ★ 离散分布：伯努利、二项与泊松

- **伯努利分布**：单次试验成功概率 $p$，失败 $1-p$。
- **二项分布 $B(n, p)$**：做 $n$ 次独立伯努利试验，总成功次数的概率为：

$$
P(X = k) = \binom{n}{k} p^k (1-p)^{n-k}, \qquad k = 0, 1, \dots, n
$$

注意区分**停止规则**：固定试验次数 $n$ 看成功次数是二项分布；一直试到**首次成功**所需的次数则是**几何分布** $P(X=k) = (1-p)^{k-1}p$，期望为 $1/p$。

<!--lab:math-binomial-->

- **泊松分布 $\operatorname{Poisson}(\lambda)$**：当试验次数 $n \to \infty$、单次成功率 $p \to 0$ 且 $np = \lambda$ 保持不变时，二项分布收敛到泊松分布：

$$
P(X = k) = \frac{\lambda^k e^{-\lambda}}{k!}, \qquad k = 0, 1, 2, \dots
$$

泊松分布的显著特征是**均值等于方差**（都是 $\lambda$）。如果线上接口每秒请求数的方差远大于均值（过离散），说明流量有突发聚集，不符合纯泊松假设。

<!--lab:math-poisson-->

### 6.3 ★ 连续分布：均匀、指数与正态

- **指数分布 $\operatorname{Exp}(\lambda)$**：如果事件按速率 $\lambda$ 泊松到达，那么相邻两次事件的等待时间服从指数分布，密度 $f(t) = \lambda e^{-\lambda t}\ (t \ge 0)$，CDF 为 $F(t) = 1 - e^{-\lambda t}$。
  - **逆变换采样**：给定 $U \sim U(0, 1)$，令 $T = -\frac{1}{\lambda}\ln(1 - U)$，就得到了服从 $\operatorname{Exp}(\lambda)$ 的样本（几乎所有随机数生成器生成非均匀分布的基本思路）。
  - **无记忆性**：$P(X > s + t \mid X > s) = P(X > t)$——已经等了 $s$ 分钟，接下来再等超过 $t$ 分钟的概率和刚来时一样。

<!--lab:math-wait-->

- **正态（高斯）分布 $N(\mu, \sigma^2)$**：

$$
f(x) = \frac{1}{\sqrt{2\pi}\sigma} \exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)
$$

  - **68-95-99.7 法则**：约 68.3% 落在 $\mu \pm \sigma$，95.4% 落在 $\mu \pm 2\sigma$，99.7% 落在 $\mu \pm 3\sigma$。
  - **线性封闭性**：多个独立正态随机变量的线性组合仍是正态分布；标准正态 $Z = \frac{X-\mu}{\sigma} \sim N(0, 1)$。
  - 增大标准差 $\sigma$ 时，密度曲线变矮变宽，总面积恒为 1（质量从中心摊到了两端尾部）。

<!--lab:math-normal-->

### 6.4 ★ 大数定律与中心极限定理

设 $X_1, \dots, X_n$ 独立同分布（i.i.d.），均值为 $\mu$、有限方差为 $\sigma^2$，样本均值 $\bar{X} = \frac{1}{n}\sum_{i=1}^n X_i$：

- **大数定律（LLN）**：管**收敛位置**。当 $n \to \infty$ 时，样本均值依概率收敛到真实均值：$\bar{X} \xrightarrow{P} \mu$。这就是蒙特卡洛仿真和经验均值能用来估计期望的依据。
- **中心极限定理（CLT）**：管**波动形状**。不管原始分布 $X_i$ 长什么样（偏态、离散、均匀都行），只要方差有限，当 $n$ 足够大时，标准化后的样本均值近似服从标准正态分布：

$$
\frac{\bar{X} - \mu}{\sigma / \sqrt{n}} \xrightarrow{d} N(0, 1) \quad \Longleftrightarrow \quad \bar{X} \approx N\left(\mu, \frac{\sigma^2}{n}\right)
$$

> **核心推论**：样本均值的标准误（Standard Error）是 $\sigma / \sqrt{n}$。想把 A/B 测试的误差缩小一半，样本量需要扩大到 **4 倍**。

<!--lab:math-sampling-->

### 6.5 分布之间的关系与面试易错点

- **伯努利 → 二项 → 泊松 / 正态**：$n$ 个独立伯努利之和是二项；$n$ 大 $p$ 小用泊松近似；$np$ 和 $n(1-p)$ 都较大时可用正态近似。
- **泊松与指数**：单位时间发生次数服从 $\operatorname{Poisson}(\lambda)$ $\iff$ 事件间隔时间服从 $\operatorname{Exp}(\lambda)$。
- **容易混淆的点**：把大数定律和中心极限定理混为一谈——记住“**大数定律说均值会越来越准，中心极限定理说误差的分布像正态钟形**”。

---

## 第 7 章 参数估计与统计推断

拿到一批数据后，怎么估计模型参数（MLE / MAP）、怎么衡量估计好不好（偏差-方差）、怎么判断 A/B 实验是不是真有效（p 值、置信区间）、怎么评判分类模型（PR / ROC-AUC）——全都在这一章。

### 7.1 ★ 样本均值与无偏样本方差

给定独立同分布样本 $X_1, \dots, X_n$：

$$
\bar{X} = \frac{1}{n} \sum_{i=1}^{n} X_i, \qquad s^2 = \frac{1}{n-1} \sum_{i=1}^{n} (X_i - \bar{X})^2
$$

**面试高频：样本方差为什么要除以 $n-1$（Bessel 校正）？**
- 直观解释：计算离差时我们不知道真实均值 $\mu$，只能用样本均值 $\bar{X}$ 代替。因为 $\bar{X}$ 是从这 $n$ 个点里算出来的，样本点离 $\bar{X}$ 的平方和必然**小于**它们离真实 $\mu$ 的平方和（少了一个自由度）。
- 精确推导：$E\left[\sum_{i=1}^n (X_i - \bar{X})^2\right] = (n-1)\sigma^2$，因此只有除以 $n-1$ 才是总体方差 $\sigma^2$ 的**无偏估计**（除以 $n$ 会系统性低估方差）。

### 7.2 ★ 最大似然估计（MLE）

**核心思想**：把已观测到的样本 $x_1, \dots, x_n$ 固定住，反过来挑一个参数 $\theta$，使得“在这组参数下恰好观测到这批数据”的概率（似然）最大。

似然函数与对数似然（连乘变连加，方便求导且防浮点下溢）：

$$
L(\theta) = \prod_{i=1}^{n} p(x_i \mid \theta), \qquad
\ell(\theta) = \sum_{i=1}^{n} \log p(x_i \mid \theta), \qquad
\hat{\theta}_{\text{MLE}} = \arg\max_\theta \ell(\theta)
$$

- **两个经典结论**：
  - 伯努利分布：$n$ 次试验成功 $k$ 次，对 $\ell(p) = k\log p + (n-k)\log(1-p)$ 求导令为 0，得 $\hat{p}_{\text{MLE}} = \frac{k}{n}$（样本正例比例）；
  - 正态分布：均值的 MLE 是样本均值 $\bar{x}$，方差的 MLE 是 $\frac{1}{n}\sum (x_i - \bar{x})^2$（注意：正态方差的 MLE 是有偏的）。
- **与损失函数的联系**：
  - 高斯噪声假设下的 MLE $\iff$ 最小化**均方误差（MSE）**；
  - 伯努利/多项分布假设下的 MLE $\iff$ 最小化**交叉熵损失**。

<!--lab:math-likelihood-->

### 7.3 ★ 最大后验估计（MAP）与 L1 / L2 正则化

当样本量很小时（比如抛 3 次硬币全正面），纯 MLE 会给出极端估计 $\hat{p}=1$，容易过拟合。**最大后验估计（MAP）** 引入参数的先验分布 $p(\theta)$：

$$
\hat{\theta}_{\text{MAP}} = \arg\max_\theta \big[\underbrace{\log p(\mathcal{D} \mid \theta)}_{\text{数据似然}} + \underbrace{\log p(\theta)}_{\text{先验正则项}}\big]
$$

**面试必背对应关系**：
- 参数先验为**零均值高斯分布** $p(\theta) \propto \exp(-\frac{\theta^2}{2\tau^2})$ $\implies$ 负对数先验正比于 $\lVert \theta \rVert_2^2$，即 **$L_2$ 正则化（Ridge / Weight Decay）**；
- 参数先验为**拉普拉斯分布** $p(\theta) \propto \exp(-\frac{|\theta|}{b})$ $\implies$ 负对数先验正比于 $\lVert \theta \rVert_1$，即 **$L_1$ 正则化（Lasso）**，容易产生稀疏解；
- 先验为**均匀分布**（无偏好） $\implies$ MAP 退化为 **MLE**。

### 7.4 ★ 偏差-方差权衡（Bias-Variance Tradeoff）

对估计量 $\hat{\theta}$，定义偏差 $\operatorname{Bias}(\hat{\theta}) = E[\hat{\theta}] - \theta$，其均方误差可以严格分解为：

$$
\operatorname{MSE}(\hat{\theta}) = E\big[(\hat{\theta} - \theta)^2\big] = \operatorname{Bias}(\hat{\theta})^2 + \operatorname{Var}(\hat{\theta})
$$

- **模型太简单**（如用直线拟合曲线）：**高偏差、低方差** $\rightarrow$ **欠拟合**；
- **模型太复杂**（如高次多项式或未剪枝深树）：**低偏差、高方差** $\rightarrow$ **过拟合**；
- **关键洞见**：无偏估计不一定最好！小样本下适当加一点正则化/收缩（比如拉普拉斯平滑 $\frac{k+1}{n+2}$），虽然引入了少量偏差，但能大幅压低方差，反而让总 MSE 更小。

<!--lab:math-shrink-->

### 7.5 ★ 假设检验、p 值与置信区间

- **原假设 $H_0$**（默认“没变化/新策略无效”）与**备择假设 $H_1$**（想验证的效应）。
- **$p$ 值的准确定义**：**在原假设 $H_0$ 成立的前提下**，观测到当前样本结果**或更极端结果**的概率。
  - $p < \alpha$（如 $0.05$）时拒绝 $H_0$，称结果“统计显著”；
  - **绝对不能说**“$p$ 值是 $H_0$ 为真的概率”（那是后验 $P(H_0 \mid \text{data})$，而 $p$ 值是 $P(\text{data or more extreme} \mid H_0)$）。
- **两类错误**：
  - **第一类错误（$\alpha$，假阳性）**：$H_0$ 明明是真的，却错误拒绝了（把没用的策略上线了）；
  - **第二类错误（$\beta$，假阴性）**：$H_0$ 是假的，却没拒绝（漏掉了好策略）。统计功效（Power）$= 1 - \beta$。

<!--lab:math-tail-->

- **95% 置信区间（Confidence Interval）**：正确理解是**方法属性**——如果反复独立抽样并按同一公式构造区间，长期来看约 95% 的区间会覆盖真实参数 $\theta$；不能说“真实参数有 95% 概率落在这个已算出的固定区间里”。小样本或极端比例（如 0 次点击）下，正态近似区间会失效，工程上常用 **Wilson 区间**。

<!--lab:math-wilson-->

### 7.6 ★ 分类评价指标：混淆矩阵、PR 与 ROC-AUC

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
F_1 = \frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}
$$

- **ROC 曲线与 AUC**：横轴 FPR、纵轴 TPR，随分类阈值从高到低滑动描出。
- **AUC 的概率解释（面试必会）**：随机抽一个正样本和一个负样本，模型给正样本打分高于负样本的概率（平局算 0.5）。
- **重要特性**：
  1. AUC 只看**相对排序**，对模型打分的任何严格单调递增变换（如平方、乘正数）完全不变；
  2. 对正负样本比例不平衡比准确率稳健，但在极度不平衡（如千分之一欺诈）时，**PR-AUC** 比 ROC-AUC 更敏感（因为大量 TN 会把 FPR 压得很低）。

<!--lab:math-roc-->

```python
import numpy as np

def roc_auc_pair(y_true, scores):
    pos = scores[y_true == 1]
    neg = scores[y_true == 0]
    diff = pos[:, None] - neg[None, :]
    return (np.sum(diff > 0) + 0.5 * np.sum(diff == 0)) / (len(pos) * len(neg))

y = np.array([0, 1, 0, 1])
s = np.array([0.1, 0.4, 0.35, 0.8])
print("AUC =", roc_auc_pair(y, s), "平方后 AUC =", roc_auc_pair(y, s ** 2))
```

### 7.7 面试怎么答 & 易错点

- **A/B 测试为什么不能每天偷看 $p$ 值、一显著就停？** 多次重复检验会大幅推高第一类错误率（假阳性膨胀），必须提前定好样本量或使用序贯检验（Sequential Testing）。
- **AUC 高就一定能直接用 0.5 做阈值吗？** 不能！AUC 只保证排序好，不保证输出分数是**校准过的真实概率**，而且业务上误报和漏报的成本通常不对称（见第 9 章工单 417）。

---

## 第 8 章 信息论与损失函数

深度学习分类模型几乎清一色用 **Softmax + 交叉熵**，大模型对齐（RLHF/DPO）和蒸馏天天在用 **KL 散度**。这一章只要吃透**熵、交叉熵、KL 散度的关系**和 **Softmax 梯度推导**就彻底通了。

### 8.1 ★ 信息量、熵与交叉熵

- **自信息（Information）**：概率越小的事件发生时越令人意外，信息量越大：$I(x) = -\log p(x)$（底为 2 时单位是 bit，底为 $e$ 时是 nat，深度学习代码里默认自然对数 $\ln$）。
- **信息熵（Entropy）**：自信息的期望，衡量随机变量 $X$ 的平均不确定性：

$$
H(p) = -\sum_x p(x) \log p(x)
$$

  - 确定性分布（某类概率为 1）：熵最小，为 0；
  - 均匀分布（所有类等可能）：熵最大，为 $\log K$。

- **交叉熵（Cross-Entropy）**：真实分布是 $p$，但我们用模型预测分布 $q$ 去编码/预测时付出的平均代价：

$$
H(p, q) = -\sum_x p(x) \log q(x)
$$

分类任务中真实标签是 one-hot 向量（仅正确类 $y$ 为 1，其余为 0），交叉熵直接化简为正确类别的**负对数似然**：

$$
L = -\log q(y)
$$

<!--lab:math-entropy-->

### 8.2 ★ KL 散度：不对称性与三者关系

**KL 散度（相对熵，Kullback-Leibler Divergence）**：衡量用预测分布 $q$ 近似真实分布 $p$ 时**额外多付出的信息代价**：

$$
D_{\text{KL}}(p \Vert q) = \sum_x p(x) \log \frac{p(x)}{q(x)}
$$

**核心恒等式**（必须刻在脑子里）：

$$
H(p, q) = H(p) + D_{\text{KL}}(p \Vert q)
$$

```mermaid
flowchart LR
  P["真实分布 p 的固有不确定性 H(p)"] --> CE["交叉熵 H(p, q)"]
  KL["模型额外代价 D_KL(p || q) ≥ 0"] --> CE
```

**三个必考性质**：
1. **非负性（Gibbs 不等式）**：$D_{\text{KL}}(p \Vert q) \ge 0$，当且仅当 $p = q$ 处处相等时取 0；
2. **为什么最小化交叉熵等价于最小化 KL 散度？** 因为真实数据的熵 $H(p)$ 是常数，与模型参数无关，所以 $\arg\min_\theta H(p, q_\theta) = \arg\min_\theta D_{\text{KL}}(p \Vert q_\theta)$；
3. **不对称性（因此不是严格意义上的距离）**：一般 $D_{\text{KL}}(p \Vert q) \neq D_{\text{KL}}(q \Vert p)$：
   - **Forward KL** $D_{\text{KL}}(p \Vert q)$：只要 $p(x) > 0$ 的地方，就绝不允许 $q(x) \to 0$（否则代价爆炸），逼着 $q$ 去覆盖 $p$ 的所有峰（**mean-seeking / 覆盖模式**）；
   - **Reverse KL** $D_{\text{KL}}(q \Vert p)$：在 $p(x) = 0$ 的地方逼着 $q(x) = 0$，容易只抓住 $p$ 的某一个主峰（**mode-seeking / 寻峰模式**，常见于变分推断和 RLHF）。

### 8.3 ★ Softmax + 交叉熵与简洁梯度

**Softmax**：把任意实数打分（logits）$\mathbf{z} = (z_1, \dots, z_K)$ 映射为合法概率分布：

$$
\hat{y}_i = \operatorname{softmax}(z_i) = \frac{e^{z_i}}{\sum_{j=1}^K e^{z_j}}
$$

- **平移不变性与数值稳定**：给所有 $z_i$ 同减 $c = \max_j z_j$，Softmax 结果完全不变，但可以彻底防止 $e^{z_i}$ 浮点溢出（`NaN`）。
- **温度系数 $T$**：$\operatorname{softmax}(z_i / T)$。$T \to 0$ 分布变尖锐（趋近 argmax）；$T \to \infty$ 分布变平缓（趋近均匀分布），知识蒸馏和 LLM 采样都靠它控随机性。

**面试必推：Softmax + 交叉熵对 logits 的梯度**
对多分类交叉熵 $L = -\sum_{k=1}^K y_k \log \hat{y}_k$（其中 $\sum_k y_k = 1$），求导化简后结果惊人地简洁：

$$
\frac{\partial L}{\partial z_i} = \hat{y}_i - y_i
$$

这就是**预测概率减真实标签**！
- **为什么分类任务用交叉熵而不用 MSE？**
  1. 概率解释：交叉熵对应伯努利/多项分布的最大似然；
  2. 梯度性质：若用 Sigmoid/Softmax + MSE，梯度里会多出一个 $\hat{y}(1-\hat{y})$ 项。当模型预测错得很离谱（比如 $y=1$ 但 $\hat{y}=0.001$）时，MSE 的梯度接近 0（**梯度饱和**），学不动；而交叉熵的梯度就是 $\hat{y} - y = -0.999$，错得越离谱，纠错力度越大！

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

当训练数据线性可分时，逻辑回归 / Softmax 交叉熵有个经典现象：**即使训练集已经 100% 分对，权重 $\mathbf{w}$ 依然会不断变大趋向无穷**！因为只要把 $\mathbf{w}$ 放大，正确类的概率就更接近 1、交叉熵就更接近 0。

这会导致模型极度自信（轻微噪声就能让测试集损失爆炸）。加上 $L_2$ 权重衰减 $\frac{\lambda}{2} \lVert \mathbf{w} \rVert_2^2$ 后，总损失梯度为数据梯度加上 $\lambda \mathbf{w}$，权重会在有限大小处停下来达到平衡。

<!--lab:math-penalty-->

### 8.5 互信息与特征选择

**互信息（Mutual Information）**：衡量知道特征 $X$ 之后，标签 $Y$ 的不确定性（熵）减少了多少：

$$
I(X; Y) = H(Y) - H(Y \mid X) = D_{\text{KL}}\big(P(X,Y) \Vert P(X)P(Y)\big)
$$

- 对称且非负：$I(X; Y) = I(Y; X) \ge 0$，当且仅当 $X$ 与 $Y$ **完全独立**时为 0；
- 在决策树（ID3/C4.5）里，互信息就是**信息增益（Information Gain）**，用来挑出分裂后最能降低标签不确定性的特征；在对比学习（InfoNCE）里，最大化互信息下界用来学出好表征。

<!--lab:math-information-->

### 8.6 面试怎么答 & 易错点

- **交叉熵和负对数似然是什么关系？** 在监督分类（真实分布为经验分布/one-hot）下，两者完全等价。
- **JS 散度是什么？** $D_{\text{JS}}(p \Vert q) = \frac{1}{2} D_{\text{KL}}(p \Vert m) + \frac{1}{2} D_{\text{KL}}(q \Vert m)$（其中 $m = \frac{p+q}{2}$），把 KL 改造成了对称且有界 $[0, \log 2]$ 的度量（早期 GAN 损失的理论对应）。

---

## 第 9 章 AI 岗高频题型速查

这一章把面试中最常串起来考的综合问题（数据泄露、手写训练闭环、评估与校准、阈值成本决策）做成速查清单。

### 9.1 线代与特征工程高频排查：数据泄露

**高频考法**：给一份离线指标非常漂亮（比如验证集 AUC 0.99）的实验报告，问哪里可能出了问题。

先查以下 4 条线代/统计红线：
1. **预处理泄露**：标准化（均值/方差）、PCA 主成分、缺失值填充必须在**训练集**单独 `fit`，验证/测试集只能 `transform`。把测试集混进去算主轴，相当于提前偷看了测试分布。
2. **维度与秩**：检查是否引入了共线性特征或标签衍生列（目标泄露）。
3. **时间与分组穿越**：风控/推荐数据不能随机切分，必须按时间切分，且同一用户/同一笔订单的重试记录必须归入同一侧。
4. **验证集过拟合**：反复在同一个测试集上调参选阈值，测试集就退化成了训练集。

<!--lab:math-leakage-->

### 9.2 优化、概率与手写训练闭环

面试常让手写一个不依赖 PyTorch 的极简逻辑回归（或线性回归）训练循环，本质是把前 8 章串成 5 行核心代码：

```python
import numpy as np

# 极简一维/多维 L2 正则逻辑回归训练闭环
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
- 为什么梯度是 `X.T @ (p - y) / n`？（第 3 章形状对齐 + 第 8 章交叉熵梯度）；
- 为什么加 `lam * w`？（第 7 章高斯先验 MAP + 第 8 章防止线性可分权重发散）；
- 为什么截距项 `b` 通常不加正则？（只惩罚斜率复杂度，不惩罚整体平移）。

<!--lab:math-fit-->

### 9.3 信息论与模型压力测试

**高频追问**：两个二分类模型在测试集上的准确率一模一样（比如都是 90%），该选哪一个？
- 准确率只看“压过 0.5 没”，完全不管预测的置信度；
- 用**交叉熵（Log-Loss）** 或 **Brier Score** 检验：如果模型 A 每次错都极其自信（给错类打 0.999），它的 Log-Loss 会直接爆炸；而校准良好的模型 B 在不确定时会输出接近 0.5 的概率，线上更安全。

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

考前最后半小时，按下面四块把必背公式过一遍，重点确认符号、转置顺序和条件分母。

### 10.1 线代与矩阵求导速记

$$
(AB)^T = B^T A^T, \qquad (AB)^{-1} = B^{-1} A^{-1}, \qquad \operatorname{tr}(AB) = \operatorname{tr}(BA), \qquad \det(AB) = \det(A)\det(B)
$$

$$
A\mathbf{z} = \lambda \mathbf{z}, \qquad A_{\text{sym}} = U \Lambda U^T, \qquad A = U \Sigma V^T \approx U_k \Sigma_k V_k^T
$$

$$
\frac{\partial (\mathbf{a}^T \mathbf{x})}{\partial \mathbf{x}} = \mathbf{a}, \qquad
\frac{\partial (\mathbf{x}^T A \mathbf{x})}{\partial \mathbf{x}} = (A + A^T)\mathbf{x}, \qquad
\frac{\partial \lVert \mathbf{x} \rVert_2^2}{\partial \mathbf{x}} = 2\mathbf{x}, \qquad
\frac{\partial \operatorname{tr}(AB)}{\partial A} = B^T
$$

- 全连接层 $Z = XW + \mathbf{b}$，上游梯度 $G = \frac{\partial L}{\partial Z}$ $\implies$ $\frac{\partial L}{\partial W} = X^T G$，$\frac{\partial L}{\partial X} = G W^T$。

### 10.2 概率、统计与条件分母自检

$$
P(A \mid B) = \frac{P(A \cap B)}{P(B)} = \frac{P(B \mid A)P(A)}{\sum_i P(B \mid A_i)P(A_i)}
$$

$$
E[aX + bY] = aE[X] + bE[Y], \qquad
\operatorname{Var}(X) = E[X^2] - (E[X])^2, \qquad
\operatorname{Cov}(X, Y) = E[XY] - E[X]E[Y]
$$

$$
\bar{X} = \frac{1}{n}\sum_{i=1}^n X_i, \qquad
s^2 = \frac{1}{n-1}\sum_{i=1}^n (X_i - \bar{X})^2, \qquad
\operatorname{MSE}(\hat{\theta}) = \operatorname{Bias}(\hat{\theta})^2 + \operatorname{Var}(\hat{\theta})
$$

考前自检最容易算错的条件概率：先圈出**已知条件（分母）**，再确认分子和分母是否在同一个样本权重下统计。

<!--lab:math-condition-->

### 10.3 信息论与损失函数速记

$$
H(p) = -\sum_x p(x)\log p(x), \qquad
H(p, q) = -\sum_x p(x)\log q(x), \qquad
D_{\text{KL}}(p \Vert q) = \sum_x p(x)\log\frac{p(x)}{q(x)}
$$

$$
H(p, q) = H(p) + D_{\text{KL}}(p \Vert q), \qquad
\frac{\partial L_{\text{CE}}}{\partial z_i} = \operatorname{softmax}(z_i) - y_i
$$

- **MLE + 高斯先验 $\iff$ $L_2$ 正则**；**MLE + 拉普拉斯先验 $\iff$ $L_1$ 正则**；
- **高斯噪声 MLE $\iff$ MSE**；**伯努利/多项分布 MLE $\iff$ 交叉熵**。

### 10.4 一句话总览与延伸参考

线代抓**「形状、秩、特征值/SVD、矩阵求导」**；概率统计抓**「条件概率/贝叶斯、期望方差、六大分布、MLE/MAP、交叉熵与 KL」**。所有算法模型的数学底座都能挂在这两条主线上。

- Stanford CS229 VIP Cheatsheet 中文版：[线性代数与微积分](https://stanford.edu/~shervine/l/zh/teaching/cs-229/refresher-algebra-calculus)、[概率与统计](https://stanford.edu/~shervine/l/zh/teaching/cs-229/refresher-probabilities-statistics)
- [Mathematics for Machine Learning](https://mml-book.github.io/)
- [The Matrix Cookbook](https://www.math.uwaterloo.ca/~hwolkowi/matrixcookbook.pdf)
- [The Matrix Calculus You Need For Deep Learning](https://explained.ai/matrix-calculus/)
