"""Inline, offline-capable experiments for the Transformer reader."""
from __future__ import annotations

import hashlib
import re
from html import escape
from pathlib import Path

BOOK = "transformer-rag-engineering"
ASSETS = Path(__file__).resolve().parents[2] / "assets" / "transformer-labs"
MARKER = re.compile(r"<!--lab:([a-z0-9-]+)-->")

# The order and chapter of each experiment come from the manuscript.
LABS = {
    "decoder": ("decoder", "从一句话到下一个词", "把小猫换成小狗，逐步跟踪同一层网络里的数字。"),
    "vectors": ("basics", "词向量的距离与方向", "换一对坐标轴，看看二维投影保留了多少相似性。"),
    "activation": ("neurons", "ReLU 与 Sigmoid", "移动输入点，对比输出值与曲线斜率。"),
    "memory": ("neurons", "RNN 能记住多少？", "改变递归系数，跟踪四个输入对最后一个状态的贡献。"),
    "path": ("basics", "RNN 与注意力的传递路径", "选择信息的起点和终点，再试试反向传递。"),
    "context": ("attention", "同一个“苹果”，关注谁？", "切换语境，比较哪些词获得了更大的权重。"),
    "projection": ("attention", "从输入矩阵算出 Q、K、V", "点选结果中的任意一格，看看哪一行和哪一列相乘。"),
    "attention": ("attention", "手算 Self-Attention", "选一个 Query，沿着高亮行从点积算到输出向量。"),
    "scale": ("scale", "Softmax 何时饱和？", "放大同一组分数，观察最大概率和它的导数。"),
    "heads": ("heads", "多头如何分工与拼接？", "比较不同头的注意力分配，跟踪拼接前后的维度。"),
    "mask": ("heads", "因果掩码与答案泄漏", "选择预测位置，检查它能不能提前看到正确答案。"),
    "quadratic": ("scale", "上下文长度与显存", "把序列长度翻倍，比较注意力矩阵的面积和存储量。"),
    "translate": ("translate", "拆开 Encoder 和 Decoder", "点选网络层，再逐词翻译，观察哪些计算可以复用。"),
    "order": ("position", "交换词序会发生什么？", "交换“我”和“你”，再加入位置信息，比较同一个词的输出。"),
    "position": ("position", "正弦位置编码", "改变位置，比较不同维度的波形与编码值。"),
    "ffn": ("blocks", "FFN 如何加工特征？", "拖动 A 和 B，追踪四个中间特征如何经过 ReLU 回到二维。"),
    "residual": ("blocks", "残差旁路与梯度", "开关旁路，调节导数和层数，观察梯度如何衰减或放大。"),
    "norm": ("training", "LayerNorm 与 BatchNorm", "点一个数，切换归一化方向，看看哪些值参与了统计。"),
    "cross": ("translate", "交叉注意力如何取信息？", "切换翻译位置，观察 Decoder 如何给中文词分配权重。"),
    "loss": ("training", "下一词预测与交叉熵", "选一个预测位置，改变正确标签的概率，观察整句平均损失。"),
    "descent": ("optimize", "梯度下降与学习率", "逐步更新参数，比较小步收敛、越过最低点和发散。"),
    "grpo": ("geometry", "GRPO 组内相对优势", "点选回答切换对错，再试试全部答对。"),
    "cache": ("inference", "KV Cache 复用了什么？", "逐词推进，比较开启和关闭缓存时每一步要计算的位置。"),
    "sampling": ("inference", "温度与 Top-K、Top-P", "改变温度和截断规则，看看哪些词仍有机会被选中。"),
    "rope": ("geometry", "RoPE 旋转与相对位置", "同时平移两个位置，再改变它们的间距，比较夹角和点积。"),
    "lora": ("transfer", "LoRA 的秩与参数量", "改变秩 r，观察两个小矩阵的形状、可训练参数占比和缩放系数。"),
    "pool": ("pool", "从词向量到句向量", "切换池化方式，看看填充位置怎样影响句向量。"),
    "bm25": ("retrieval", "BM25 词频饱和曲线", "先增加词频，再拉长文档，比较两条曲线和最终得分。"),
    "rrf": ("fusion", "RRF 如何合并两份排名？", "改变两路检索的权重，观察每篇文档的分数来自哪里。"),
    "contrast": ("retrieval", "困难负例与 InfoNCE", "把困难负例的相似度调到正例附近，再改变温度。"),
    "batch": ("optimize", "批内负例与相似度矩阵", "拖动进度，观察正确文档何时成为每一行的首选。"),
    "rerank": ("search", "召回截断与精排", "把候选数从 3 改到 4，追踪真正回答问题的文档。"),
    "encoder": ("transfer", "双塔与交叉编码器", "切换编码方式，点选一个词组，比较跨文本连接。"),
    "bce": ("fusion", "精排模型的二分类训练", "切换真实标签，看看每一步更新会把预测概率推向哪边。"),
    "index": ("search", "IVF 分区与召回率", "移动查询点，增加探测的分区数，比较候选量和精确 Top-5 命中数。"),
    "workflow": ("agents", "DAG 调度与失败重试", "逐步推进任务，让一次搜索超时，看看哪些任务必须等待。"),
    "tools": ("agents", "Function Calling 与 MCP", "跟踪一次工具调用，试试参数错误或权限不足时会停在哪一步。"),
}


def catalog(chapters):
    entries = [(i, key) for i, ch in enumerate(chapters, 1) for key in MARKER.findall(ch["body"])]
    keys = [key for _, key in entries]
    if len(keys) != len(set(keys)) or set(keys) != LABS.keys():
        raise ValueError(f"Check duplicate or missing lab markers: {keys}, difference: {set(keys) ^ LABS.keys()}")
    return entries


def assets(bundles):
    tags = []
    for bundle in dict.fromkeys(["reader", *bundles]):
        for ext in ("css", "js"):
            name = f"{bundle}.{ext}"
            version = hashlib.sha256((ASSETS / name).read_bytes()).hexdigest()[:10]
            url = f"../../assets/transformer-labs/{name}?v={version}"
            tags.append(f'<link rel="stylesheet" href="{url}">' if ext == "css"
                        else f'<script defer src="{url}"></script>')
    return "".join(tags)


def chapter(content):
    keys = MARKER.findall(content)
    if not keys:
        return content, ""

    def embed(match):
        key = match[1]
        _, title, hint = LABS[key]
        return (
            f'<section class="tl-lab" data-lab="{key}" id="lab-{key}" aria-labelledby="lab-{key}-title">'
            f'<div class="tl-header"><strong id="lab-{key}-title">{escape(title)}</strong>'
            f'<button class="tl-reset" type="button" hidden aria-label="重置{escape(title)}">重置</button></div>'
            f'<div class="tl-hint">{escape(hint)}</div>'
            '<div class="tl-body"><noscript>启用 JavaScript 后可以运行演示。</noscript></div>'
            '</section>'
        )

    jumps = "".join(f'<a href="#lab-{k}">{escape(LABS[k][1])}</a>' for k in keys)
    nav = f'<nav class="tl-jumps" aria-label="本章交互演示"><strong>动手试试</strong>{jumps}</nav>'
    return nav + MARKER.sub(embed, content), assets(LABS[k][0] for k in keys)


def directory(entries):
    filters, panes = [], []
    for label, start, end in (("入门与注意力", 1, 3), ("网络结构", 4, 4),
                              ("训练与推理", 5, 7), ("检索与 Agent", 8, 14)):
        filters.append(f'<button type="button" aria-controls="tl-group-{start}" '
                       f'aria-pressed="{"true" if start == 1 else "false"}">{label}</button>')
        links = "".join(
            f'<a href="chapter-{ch:02d}.html#lab-{key}"><span>第 {ch} 章</span>{escape(LABS[key][1])}</a>'
            for ch, key in entries if start <= ch <= end
        )
        panes.append(f'<div id="tl-group-{start}" class="tl-links">{links}</div>')
    return (
        '<section class="tl-directory" aria-label="交互演示">'
        '<div class="tl-intro"><div><h2>下一个词会是什么？</h2>'
        '<div>切换主语，看同一个微型 Transformer 怎样续写。</div>'
        '<a href="chapter-01.html#lab-decoder">逐步拆解模型</a></div>'
        '<div class="tl-preview"></div></div>'
        f'<div class="tl-filter"><strong>{len(entries)} 个交互演示</strong>{"".join(filters)}</div>'
        f'{"".join(panes)}</section>'
    )
