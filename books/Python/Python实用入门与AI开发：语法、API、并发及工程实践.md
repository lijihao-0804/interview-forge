# Python 实用入门与 AI 开发：语法、API、并发及工程实践

本篇由两版内容合并而成：以《制定 Python 学习计划》中的基础语法、核心进阶、工程开发与并发/异步精讲为主体，并保留原书的 AI API、FastAPI、RAG 与刷题常用 API 章节。为保持“基础知识学习”的阅读节奏，前文的长 Agent 综合实践代码（简易工具执行器、Mini Agent Runtime、异步 Agent 执行器、最小 AI 后端服务）未纳入本书。

## 准备工作：安装 Python 与开发环境

很多初学者卡在“第一行代码”之前：不知道装哪个版本、用哪个编辑器、报错怎么处理。先把环境准备好，后面的学习才会顺畅。

### 0.1 安装 Python

1. 到 [python.org/downloads](https://www.python.org/downloads/) 下载最新稳定版（建议 3.11 或更高）；
2. Windows 安装时**务必勾选 “Add python.exe to PATH”**，否则命令行找不到 `python`；
3. 安装完成后，打开终端（Windows 用 PowerShell），输入：

```powershell
python --version
```

能输出版本号（如 `Python 3.12.4`）就说明安装成功。如果提示“不是内部或外部命令”，通常是 PATH 没有配置好，重新安装并勾选 PATH，或搜索“python 添加 PATH”按步骤配置。

### 0.2 选择编辑器

| 工具 | 适合 | 说明 |
|---|---|---|
| VS Code | 大多数入门者 | 安装官方 Python 扩展后支持补全、调试 |
| PyCharm | 写较大项目 | 功能全，社区版免费 |
| Jupyter Notebook | 实验和教学 | 单元格逐个运行，适合边学边试 |
| IDLE | 临时验证 | Python 自带，最简单 |

正式项目代码建议保存在 `.py` 文件中用 VS Code 或 PyCharm 编写；Jupyter 适合探索，但不要只依赖它。

### 0.3 运行第一个程序

新建文件 `hello.py`，写入：

```python
print("你好，Python")  # 你好，Python
```

在终端运行：

```powershell
python hello.py
```

终端会输出 `你好，Python`。如果输出乱码，通常是终端编码问题，Windows 可以在 PowerShell 中先执行：

```powershell
$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
```

也可以右键终端标题栏 → 属性，把代码页改为 UTF-8。Python 3 源码默认就是 UTF-8，一般不需要在文件里加编码声明。

### 0.4 安装第三方库

Python 自带标准库，但 AI 开发常用 `httpx`、`fastapi`、`pydantic` 等第三方库，用 pip 安装：

```powershell
python -m pip install httpx fastapi uvicorn pydantic pytest
python -m pip install numpy pandas        # 数据处理常用
```

- 推荐用 `python -m pip` 而不是直接 `pip`，避免装到了错误的 Python；
- 每个项目建议使用独立虚拟环境（见 11.3），避免依赖互相冲突；
- 安装失败先看报错：网络问题可换镜像源，权限问题可加 `--user`。

### 0.5 遇到报错怎么办

1. 认真读最后一行报错：它告诉你**发生了什么**和**发生在哪一行**；
2. 从报错里找到你自己写的文件名和行号；
3. 把报错信息完整复制到搜索引擎或 AI 工具中，附带最小可复现代码；
4. 不要盲目重装、乱改，先理解根因（第 1.9 节有详细方法）。

> **本笔记所有代码，只要没有特殊说明，都假设你已经安装好依赖，并且在正确的目录下运行。**

---


## 变量与基本数据类型

### 1.1 Python 的变量机制

Python 是动态类型、强类型语言。

```python
a = 10
a = "hello"
a = [1, 2, 3]
```

同一个变量可以先后指向不同类型的对象，但不同类型之间不会随意进行隐式转换。

```python
a = 10
b = "20"

print(a + b)       # TypeError
print(a + int(b))  # 30
print(str(a) + b)  # "1020"
```

Python 的变量更像是一个指向对象的名字，而不是一个固定类型的存储空间。

```text
a = 10

变量名              对象
┌─────┐          ┌───────┐
│  a  │ ───────→ │  10   │
└─────┘          └───────┘

b = a

┌─────┐
│  a  │ ─────┐
└─────┘      │   ┌───────┐
             ├─→ │  10   │
┌─────┐      │   └───────┘
│  b  │ ─────┘
└─────┘
```

对象与引用机制将在第二阶段详细讲解。

### 1.2 基本数据类型

| 类型 | 示例 | 是否可变 |
|--------|--------|--------|
| int | `10` | 否 |
| float | `3.14` | 否 |
| bool | `True` | 否 |
| str | `"hello"` | 否 |
| NoneType | `None` | 否 |
| list | `[1, 2, 3]` | 是 |
| tuple | `(1, 2, 3)` | 否 |
| dict | `{"name": "agent"}` | 是 |
| set | `{1, 2, 3}` | 是 |

判断类型：

```python
a = 10

print(type(a))              # <class 'int'>
print(isinstance(a, int))   # True
```

实际开发中通常优先使用 `isinstance()`，因为它支持继承关系判断。

### 1.3 常用运算符

```python
a = 7
b = 3

print(a + b)   # 10
print(a - b)   # 4
print(a * b)   # 21
print(a / b)   # 2.3333333333333335
print(a // b)  # 2，向下取整
print(a % b)   # 1，取余
print(a ** b)  # 343，幂运算
```

注意，Python 的整除与 Java 在负数情况下不同。

```python
print(-7 // 3)  # -3
print(-7 % 3)   # 2
```

Java 中 `-7 / 3` 的结果是 `-2`，因为 Java 整数除法向零截断，而 Python 的 `//` 向负无穷取整。

### 1.4 布尔值与真假判断

以下对象在布尔判断中为 False：

```python
False
None
0
0.0
""
[]
{}
()
set()
```

因此：

```python
messages = []

if not messages:
    print("没有历史消息")
```

不需要写成：

```python
if len(messages) == 0:
    print("没有历史消息")
```

但要注意区分空值和不存在。

```python
result = 0

if not result:
    print("结果为假值")

if result is None:
    print("结果不存在")
```

在 Agent 工具调用中，`0` 可能是一个合法的计算结果，而 `None` 可能代表没有结果，不能混为一谈。

### 1.5 and、or 与短路运算

Python 的 `and` 和 `or` 不一定返回布尔值，而是返回参与运算的对象。

```python
print(0 or 10)          # 10
print("hello" or "hi")  # hello
print(0 and 10)         # 0
print(5 and 10)         # 10
```

常用于提供默认值：

```python
model = None

model = model or "default-model"

print(model)
```

但如果 `0`、空字符串也是合法输入，应该显式判断 `None`。

```python
temperature = 0

temperature = (
    temperature if temperature is not None else 0.7
)
```

---

## 字符串

### 2.1 索引与切片

Python 切片采用左闭右开区间。

```python
s = "Python"
```

```text
字符：       P    y    t    h    o    n
正向索引：   0    1    2    3    4    5
负向索引：  -6   -5   -4   -3   -2   -1
```

切片格式：

```python
s[start:stop:step]
```

常见操作：

```python
s[0]       # 'P'
s[-1]      # 'n'

s[0:3]     # 'Pyt'
s[:3]      # 'Pyt'
s[3:]      # 'hon'

s[::2]     # 'Pto'
s[::-1]    # 'nohtyP'

s[-3:]     # 'hon'
s[:-1]     # 'Pytho'
```

索引越界会报错，但切片越界通常不会。

```python
s[100]      # IndexError
s[:100]     # 'Python'
```

切片同样适用于列表、元组等序列类型。

### 2.2 常用字符串方法

| 方法 | 作用 |
|--------|--------|
| `strip()` | 去除首尾空白字符 |
| `split()` | 分割字符串 |
| `join()` | 拼接字符串 |
| `replace()` | 替换字符串 |
| `startswith()` | 判断开头 |
| `endswith()` | 判断结尾 |
| `find()` | 查找位置，失败返回 -1 |
| `index()` | 查找位置，失败抛出异常 |
| `lower()` | 转小写 |
| `upper()` | 转大写 |
| `count()` | 统计出现次数 |
| `isdigit()` | 判断是否由数字字符组成 |

例如，处理模型返回的文本：

```python
response = "  TOOL: search  "

response = response.strip()

if response.startswith("TOOL:"):
    tool_name = response.split(":", 1)[1].strip()

print(tool_name)  # search
```

### 2.3 split 与 join

这两个方法在日常开发中非常常见。

```python
s = "Python,Agent,RAG"

words = s.split(",")

print(words)
# ['Python', 'Agent', 'RAG']
```

反向操作：

```python
words = ["Python", "Agent", "RAG"]

s = ", ".join(words)

print(s)
# Python, Agent, RAG
```

在 Agent 上下文拼接中：

```python
documents = [
    "Python 是一种编程语言。",
    "LangGraph 用于工作流编排。",
    "RAG 用于检索增强生成。"
]

context = "\n\n".join(documents)
```

注意 `join()` 要求元素是字符串。

```python
nums = [1, 2, 3]

result = ",".join(map(str, nums))

print(result)  # 1,2,3
```

### 2.4 f-string

相比 Java 中的字符串拼接，Python 的 f-string 更方便。

```python
name = "search"
elapsed = 1.23456
tokens = 1250

print(f"工具名称：{name}")
print(f"耗时：{elapsed:.2f}s")
print(f"Token 数量：{tokens:,}")
```

输出：

```text
工具名称：search
耗时：1.23s
Token 数量：1,250
```

还可以直接在其中执行表达式。

```python
a = 10
b = 20

print(f"{a} + {b} = {a + b}")
```

### 2.5 字符串不可变

```python
s = "hello"

s[0] = "H"  # TypeError
```

正确做法：

```python
s = "H" + s[1:]

print(s)  # Hello
```

字符串方法通常返回新对象。

```python
s = "hello"

s.upper()

print(s)  # hello
```

必须接收返回值：

```python
s = s.upper()
```

---

## 流程控制

### 3.1 if 与三元表达式

常规写法：

```python
score = 85

if score >= 90:
    level = "优秀"
elif score >= 60:
    level = "及格"
else:
    level = "不及格"
```

简单条件可以使用三元表达式。

```python
status = "success" if score >= 60 else "failed"
```

Java 与 Python 对比：

```java
String status = score >= 60 ? "success" : "failed";
```

```python
status = "success" if score >= 60 else "failed"
```

Python 还支持链式比较。

```python
if 0 <= score <= 100:
    print("合法分数")
```

等价于：

```python
if score >= 0 and score <= 100:
    print("合法分数")
```

### 3.2 for 循环与 range

Python 的 for 循环本质上是遍历可迭代对象，而不是传统的计数循环。

```python
nums = [10, 20, 30]

for num in nums:
    print(num)
```

需要索引时：

```python
for i in range(len(nums)):
    print(i, nums[i])
```

更推荐：

```python
for i, num in enumerate(nums):
    print(i, num)
```

`range()` 的使用：

```python
range(start, stop, step)
```

```python
list(range(5))          # [0, 1, 2, 3, 4]
list(range(2, 5))       # [2, 3, 4]
list(range(0, 10, 2))   # [0, 2, 4, 6, 8]

list(range(5, 0, -1))   # [5, 4, 3, 2, 1]
list(range(5, -1, -1))  # [5, 4, 3, 2, 1, 0]
```

注意起点、终点和步长的方向。

```python
list(range(7, 2))      # []
list(range(7, 2, -1))  # [7, 6, 5, 4, 3]
list(range(3, 8, -1))  # []
```

在算法题中，从最后一个元素遍历到第一个元素：

```python
for i in range(len(nums) - 1, -1, -1):
    print(nums[i])
```

### 3.3 while 循环

常见的 Agent 执行循环可以抽象为：

```python
step = 0
max_steps = 10

while step < max_steps:

    print(f"执行第 {step + 1} 步")

    step += 1
```

更加接近 Agent 工作流程的伪代码：

```python
while step < max_steps:

    action = model_decide()

    if action == "finish":
        break

    result = execute_tool(action)

    messages.append(result)

    step += 1
```

```text
        ┌──────────┐
        │ 模型决策  │◀─────────────┐
        └────┬─────┘              │
             ↓                    │
       是否需要工具？              │
        /         \               │
      是           否              │
      ↓            ↓              │
   执行工具      返回答案          │
      ↓                           │
   记录结果 ───────────────────────┘
```

实际的 Agent Runtime 虽然更加复杂，但基础控制逻辑依然离不开循环与条件判断。

### 3.4 break、continue、pass

```python
for i in range(5):

    if i == 2:
        continue

    if i == 4:
        break

    print(i)
```

输出：

```text
0
1
3
```

三者区别：

| 关键字 | 作用 |
|--------|--------|
| break | 结束当前循环 |
| continue | 跳过当前迭代 |
| pass | 什么也不做，占位 |
| return | 结束整个函数 |

`pass` 不是跳过当前迭代。

```python
for i in range(3):

    if i == 1:
        pass

    print(i)
```

输出仍然是 `0、1、2`。

### 3.5 for-else

Python 中一个容易被忽略的语法：

```python
nums = [1, 3, 5, 7]

for num in nums:

    if num == 4:
        print("找到了")
        break

else:
    print("没有找到")
```

`else` 在循环正常结束、没有执行 `break` 时运行。

在工具查找中可以这样使用：

```python
for tool in tools:

    if tool["name"] == target:
        selected_tool = tool
        break

else:
    print("工具不存在")
```

不过实际项目中，如果经常按照名字查找工具，通常更适合使用字典。

---

## 核心数据结构

这一章是 Python 基础中最重要的部分，尤其是 list 和 dict。

### 4.1 List 列表

Python 的 list 可以类比 Java 中的 ArrayList。

```python
nums = [10, 20, 30]
```

常用操作：

```python
nums.append(40)        # 末尾添加
nums.extend([50, 60])  # 批量添加
nums.insert(0, 5)      # 指定位置插入

nums.remove(20)        # 删除指定值
nums.pop()             # 删除并返回最后一个元素
nums.pop(0)            # 删除并返回指定位置元素

del nums[0]            # 删除指定位置
nums.clear()           # 清空
```

#### append 与 extend 的区别

```python
a = [1, 2]
a.append([3, 4])

print(a)
# [1, 2, [3, 4]]
```

```python
a = [1, 2]
a.extend([3, 4])

print(a)
# [1, 2, 3, 4]
```

结构上的区别：

```text
append:

[ 1 | 2 | [3, 4] ]
            └──── 一个新元素

extend:

[ 1 | 2 | 3 | 4 ]
          └────── 两个新元素
```

在 Agent 消息管理中尤其需要注意。

```python
messages.append(new_message)
messages.extend(new_messages)
```

#### 列表排序

```python
nums = [3, 1, 5, 2]

nums.sort()

print(nums)  # [1, 2, 3, 5]
```

```python
nums.sort(reverse=True)
```

`sort()` 和 `sorted()` 的区别：

```python
nums = [3, 1, 2]

result = sorted(nums)

print(nums)    # [3, 1, 2]
print(result)  # [1, 2, 3]
```

```python
nums = [3, 1, 2]

result = nums.sort()

print(nums)    # [1, 2, 3]
print(result)  # None
```

| 方法 | 修改原列表 | 返回新列表 |
|--------|--------|--------|
| `list.sort()` | 是 | 否 |
| `sorted()` | 否 | 是 |
| `list.reverse()` | 是 | 否 |
| `list[::-1]` | 否 | 是 |

#### 自定义排序

在 RAG 检索结果处理中，通常需要根据相似度排序。

```python
documents = [
    {"text": "Python", "score": 0.85},
    {"text": "Agent", "score": 0.96},
    {"text": "Java", "score": 0.72}
]

documents.sort(
    key=lambda doc: doc["score"],
    reverse=True
)
```

排序结果：

```python
[
    {"text": "Agent", "score": 0.96},
    {"text": "Python", "score": 0.85},
    {"text": "Java", "score": 0.72}
]
```

多个条件排序：

```python
tasks = [
    {"priority": 1, "time": 30},
    {"priority": 2, "time": 10},
    {"priority": 1, "time": 20}
]

tasks.sort(
    key=lambda task: (
        task["priority"],
        task["time"]
    )
)
```

先按照优先级升序排序，再按照时间升序排序。

### 4.2 Tuple 元组

元组类似于不可修改的列表。

```python
point = (10, 20)

x, y = point
```

单元素元组必须有逗号。

```python
a = (1)    # int
b = (1,)   # tuple
```

元组常见用途：

```python
# 返回多个值
def get_result():
    return "success", 100

status, tokens = get_result()
```

```python
# 作为字典的键
cache = {}

cache[("model-a", "hello")] = "response"
```

注意：元组中的元素也必须满足可哈希条件，才能作为字典的键。

元组不可变是指其元素引用不能被重新赋值，并不代表内部的可变对象不能修改。

```python
t = ([1, 2], 3)

t[0].append(4)

print(t)  # ([1, 2, 4], 3)
```

### 4.3 Dict 字典

Python 字典可以类比 Java 的 HashMap，是 Agent 开发中使用频率最高的数据结构之一。

```python
message = {
    "role": "user",
    "content": "介绍一下 Python"
}
```

基本操作：

```python
message["role"]                 # 读取
message["content"] = "你好"     # 修改
message["id"] = 1001            # 新增

del message["id"]               # 删除

"role" in message               # 判断键是否存在
```

#### get 与直接访问

```python
config = {
    "model": "default-model"
}
```

```python
config["temperature"]          # KeyError
config.get("temperature")      # None
config.get("temperature", 0.7) # 0.7
```

`get()` 不会将默认值写入字典。

```python
config.get("temperature", 0.7)

print(config)
# {'model': 'default-model'}
```

如果需要不存在时插入，可以使用 `setdefault()`。

```python
config.setdefault("temperature", 0.7)
```

#### 字典遍历

```python
for key in config:
    print(key)
```

```python
for value in config.values():
    print(value)
```

```python
for key, value in config.items():
    print(key, value)
```

`items()` 在实际开发中非常常见。

#### 字典合并

```python
default_config = {
    "model": "default-model",
    "temperature": 0.7,
    "max_tokens": 1024
}

user_config = {
    "temperature": 0.2
}
```

写法一：

```python
config = {
    **default_config,
    **user_config
}
```

写法二：

```python
config = default_config | user_config
```

结果：

```python
{
    "model": "default-model",
    "temperature": 0.2,
    "max_tokens": 1024
}
```

后面的字典覆盖前面相同的键。

这是实现 Agent 配置覆盖的常见模式：

```text
系统默认配置
      +
Agent 自定义配置
      +
本次请求配置
      ↓
最终运行时配置
```

不过这样的合并是浅层合并，不会自动递归合并嵌套字典。

#### 字典统计

算法题中的词频统计：

```python
nums = [1, 2, 1, 3, 2, 1]

counts = {}

for num in nums:
    counts[num] = counts.get(num, 0) + 1

print(counts)
# {1: 3, 2: 2, 3: 1}
```

后面学习标准库时，还可以使用 `Counter` 简化。

```python
from collections import Counter

counts = Counter(nums)
```

### 4.4 Set 集合

集合用于去重和快速判断元素是否存在。

```python
nums = [1, 2, 2, 3, 3]

unique = set(nums)

print(unique)  # {1, 2, 3}
```

常用操作：

```python
s = {1, 2, 3}

s.add(4)
s.remove(2)
s.discard(10)
```

`remove()` 删除不存在的元素会报错，`discard()` 不会。

集合运算：

```python
a = {1, 2, 3}
b = {3, 4, 5}

a & b  # 交集：{3}
a | b  # 并集：{1, 2, 3, 4, 5}
a - b  # 差集：{1, 2}
a ^ b  # 对称差集：{1, 2, 4, 5}
```

Agent 工具权限检查：

```python
allowed_tools = {
    "search",
    "calculator",
    "read_file"
}

requested_tools = {
    "search",
    "delete_file"
}

authorized = allowed_tools & requested_tools
unauthorized = requested_tools - allowed_tools

print(authorized)    # {'search'}
print(unauthorized)  # {'delete_file'}
```

注意空集合的创建方式：

```python
a = {}     # 空字典
b = set()  # 空集合
```

### 4.5 数据结构的时间复杂度

这是 Python 面试中非常常见的知识。

| 操作 | 平均或摊销时间复杂度 |
|--------|--------|
| list 索引访问 | O(1) |
| list 尾部 append | 摊销 O(1) |
| list 尾部 pop | O(1) |
| list 头部插入、删除 | O(n) |
| list 元素查找 | O(n) |
| list 排序 | O(n log n) |
| dict 查找键 | 平均 O(1) |
| dict 插入、删除 | 平均 O(1) |
| set 元素查找 | 平均 O(1) |
| set 插入、删除 | 平均 O(1) |
| tuple 索引访问 | O(1) |

例如：

```python
tools = ["search", "calculator", "read_file"]

if "search" in tools:
    print("存在")
```

列表需要逐个查找。

```text
search → calculator → read_file

平均需要检查多个元素
```

而使用 set 或 dict：

```python
tools = {"search", "calculator", "read_file"}

if "search" in tools:
    print("存在")
```

可以通过哈希机制实现平均 O(1) 查询。

注意，字典和集合在最坏情况下并非始终为 O(1)。

---

## 函数

函数是整个 Python 工程开发的基础。尤其是函数参数、返回值和解包，在 Agent 工具调用中非常重要。

### 5.1 函数定义与返回值

```python
def add(a, b):
    return a + b

result = add(10, 20)
```

带类型注解：

```python
def add(a: int, b: int) -> int:
    return a + b
```

类型注解本身通常不会自动进行运行时类型检查。

```python
add("hello", "world")

# 仍然可能正常执行，返回 helloworld
```

真正的数据校验可以通过显式判断或者 Pydantic 等工具完成。

### 5.2 位置参数与关键字参数

```python
def call_model(model, prompt, temperature=0.7):
    print(model, prompt, temperature)
```

位置参数：

```python
call_model("model-a", "hello", 0.2)
```

关键字参数：

```python
call_model(
    model="model-a",
    prompt="hello",
    temperature=0.2
)
```

混合使用：

```python
call_model(
    "model-a",
    "hello",
    temperature=0.2
)
```

在实际项目中，对于参数较多的函数，关键字参数更容易阅读和维护。

### 5.3 默认参数

```python
def greet(name="user"):
    return f"Hello, {name}"
```

这里有一个非常经典的 Python 面试题。

错误写法：

```python
def add_message(message, history=[]):

    history.append(message)

    return history

print(add_message("hello"))
print(add_message("world"))
```

输出：

```text
['hello']
['hello', 'world']
```

原因是默认参数在函数定义时求值，而不是每次调用时重新创建。

```text
第一次调用 ──────┐
                 ↓
            ┌──────────┐
            │  默认列表 │
            └──────────┘
                 ↑
第二次调用 ──────┘
```

正确写法：

```python
def add_message(message, history=None):

    if history is None:
        history = []

    history.append(message)

    return history
```

这样每次没有提供 `history` 时，都会创建新的列表。

这对于 Agent 会话隔离非常重要，否则不同会话可能意外共享历史消息。

### 5.4 \*args 与 \*\*kwargs

#### \*args：接收任意数量的位置参数

```python
def add(*args):

    print(args)

    return sum(args)

add(1, 2, 3, 4)
```

输出：

```text
(1, 2, 3, 4)
10
```

`args` 本质上是一个 tuple。

#### \*\*kwargs：接收任意数量的关键字参数

```python
def call_model(**kwargs):

    print(kwargs)

call_model(
    model="model-a",
    temperature=0.7,
    max_tokens=1024
)
```

输出：

```python
{
    "model": "model-a",
    "temperature": 0.7,
    "max_tokens": 1024
}
```

`kwargs` 本质上是一个 dict。

#### 两者结合

```python
def func(*args, **kwargs):

    print(args)
    print(kwargs)

func(1, 2, 3, name="agent", version=1)
```

输出：

```text
(1, 2, 3)

{'name': 'agent', 'version': 1}
```

结构示意：

```text
func(1, 2, 3, name="agent", version=1)
     └─────┘  └────────────────────┘
        ↓               ↓
      *args          **kwargs
        ↓               ↓
       tuple            dict
```

### 5.5 参数解包

前面是参数收集，现在是反过来，将容器中的元素展开成函数参数。

```python
def add(a, b):
    return a + b

nums = [10, 20]

add(*nums)
```

等价于：

```python
add(10, 20)
```

字典解包：

```python
def add(a, b):
    return a + b

params = {
    "a": 10,
    "b": 20
}

result = add(**params)
```

等价于：

```python
result = add(a=10, b=20)
```

这个知识点在 Agent Tool Calling 中非常关键。

假设模型返回：

```python
tool_call = {
    "name": "calculator",
    "arguments": {
        "a": 10,
        "b": 20
    }
}
```

工具执行器可以这样编写：

```python
def calculator(a, b):
    return a + b

arguments = tool_call["arguments"]

result = calculator(**arguments)
```

整个过程：

```text
┌────────────────────┐
│ LLM 返回 Tool Call  │
└─────────┬──────────┘
          ↓
{
    "name": "calculator",
    "arguments": {
        "a": 10,
        "b": 20
    }
}
          ↓
提取 arguments 字典
          ↓
calculator(**arguments)
          ↓
calculator(a=10, b=20)
          ↓
         30
```

真实工程中，还需要在调用前进行参数 Schema 校验和权限检查。

### 5.6 仅位置参数与仅关键字参数

阅读 Python 框架源码时，经常会遇到 `/` 和 `*`。

```python
def func(a, /, b, *, c):
    print(a, b, c)
```

其中：

```text
def func(a, /, b, *, c):
         │     │     │
         │     │     └── 只能使用关键字参数
         │     └──────── 位置或关键字均可
         └────────────── 只能使用位置参数
```

合法调用：

```python
func(1, 2, c=3)
func(1, b=2, c=3)
```

错误调用：

```python
func(a=1, b=2, c=3)
func(1, 2, 3)
```

在 API 设计中，可以使用仅关键字参数增强可读性。

```python
def execute_tool(
    tool_name,
    *,
    timeout=30,
    retries=3
):
    pass
```

调用时必须明确参数含义：

```python
execute_tool(
    "search",
    timeout=10,
    retries=2
)
```

### 5.7 变量作用域

Python 遵循 LEGB 作用域查找规则。

```text
L - Local       当前函数局部作用域
        ↓
E - Enclosing   外层函数作用域
        ↓
G - Global      模块全局作用域
        ↓
B - Built-in    Python 内置作用域
```

示例：

```python
x = 100

def outer():

    x = 20

    def inner():

        x = 10

        print(x)

    inner()

outer()  # 10
```

如果当前作用域找不到变量，才会继续向外查找。

修改全局变量：

```python
count = 0

def increment():

    global count

    count += 1
```

修改外层函数变量：

```python
def outer():

    count = 0

    def increment():

        nonlocal count

        count += 1

        return count

    return increment
```

`nonlocal` 后面学习闭包时会详细使用。

实际工程中，尽量避免依赖大量可变全局变量，特别是在多用户、多线程和异步 Agent 服务中。

---

## Pythonic 编程

Pythonic 指的是符合 Python 语言习惯、简洁且易读的编程方式，并不是单纯追求代码行数少。

### 6.1 列表推导式

传统写法：

```python
result = []

for i in range(10):

    if i % 2 == 0:
        result.append(i * i)
```

列表推导式：

```python
result = [
    i * i
    for i in range(10)
    if i % 2 == 0
]
```

基本结构：

```text
[ 表达式   for 元素 in 可迭代对象   if 条件 ]
    │              │                  │
    │              │                  └── 过滤
    │              └──────────────────── 遍历
    └─────────────────────────────────── 结果转换
```

AI Agent 中筛选历史用户消息：

```python
messages = [
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好"},
    {"role": "user", "content": "什么是 Agent"}
]

user_messages = [
    msg["content"]
    for msg in messages
    if msg["role"] == "user"
]
```

结果：

```python
["你好", "什么是 Agent"]
```

#### 条件过滤与三元表达式

注意这两种写法的区别：

```python
[i for i in nums if i > 0]
```

表示过滤元素。

```python
[i if i > 0 else 0 for i in nums]
```

表示转换元素。

```python
nums = [-1, 2, -3, 4]
```

对应结果：

```python
[2, 4]        # 过滤
[0, 2, 0, 4]  # 转换
```

### 6.2 字典与集合推导式

字典推导式：

```python
squares = {
    i: i * i
    for i in range(5)
}
```

结果：

```python
{0: 0, 1: 1, 2: 4, 3: 9, 4: 16}
```

Agent 工具列表转换为工具索引：

```python
tools = [
    {"name": "search", "timeout": 10},
    {"name": "calculator", "timeout": 1}
]

tool_map = {
    tool["name"]: tool
    for tool in tools
}
```

之后直接查找：

```python
tool_map["search"]
```

不必每次遍历整个工具列表。

集合推导式：

```python
roles = {
    message["role"]
    for message in messages
}
```

### 6.3 enumerate

同时获得索引和元素。

```python
tools = ["search", "calculator", "read_file"]

for index, tool in enumerate(tools, start=1):

    print(index, tool)
```

输出：

```text
1 search
2 calculator
3 read_file
```

本质上每次遍历可以得到一个包含索引和元素的元组。

```python
list(enumerate(tools))
```

结果：

```python
[
    (0, "search"),
    (1, "calculator"),
    (2, "read_file")
]
```

### 6.4 zip

将多个可迭代对象对应位置的元素组合起来。

```python
names = ["search", "calculator", "read_file"]
scores = [0.9, 0.8, 0.7]

for name, score in zip(names, scores):
    print(name, score)
```

示意：

```text
names:   search    calculator    read_file
            │           │            │
scores:    0.9         0.8          0.7
            │           │            │
            ↓           ↓            ↓
         (search,   (calculator,  (read_file,
           0.9)        0.8)          0.7)
```

配合字典使用：

```python
result = dict(zip(names, scores))
```

```python
{
    "search": 0.9,
    "calculator": 0.8,
    "read_file": 0.7
}
```

默认情况下，`zip()` 在最短的可迭代对象耗尽时停止。

```python
list(zip([1, 2, 3], ["a", "b"]))
```

结果：

```python
[(1, "a"), (2, "b")]
```

如果要求长度必须相同：

```python
zip(names, scores, strict=True)
```

长度不一致时，在迭代过程中抛出 ValueError。

### 6.5 lambda 匿名函数

普通函数：

```python
def square(x):
    return x * x
```

lambda 写法：

```python
square = lambda x: x * x
```

基本语法：

```python
lambda 参数: 表达式
```

常见用途是为其他函数提供简单的处理逻辑。

```python
nums = [-10, 2, -3, 5]

result = sorted(nums, key=lambda x: abs(x))

print(result)
# [2, -3, 5, -10]
```

获取得分最高的检索文档：

```python
best_doc = max(
    documents,
    key=lambda doc: doc["score"]
)
```

不建议将复杂业务逻辑全部写进 lambda，复杂逻辑应使用普通函数。

### 6.6 map 与 filter

`map()` 对每个元素进行转换。

```python
nums = ["1", "2", "3"]

result = list(map(int, nums))

print(result)  # [1, 2, 3]
```

`filter()` 根据条件筛选元素。

```python
nums = [1, 2, 3, 4, 5]

result = list(
    filter(lambda x: x % 2 == 0, nums)
)

print(result)  # [2, 4]
```

通常列表推导式更容易阅读。

```python
result = [x for x in nums if x % 2 == 0]
```

需要注意，Python 3 中的 `map()` 和 `filter()` 返回迭代器，而不是列表。

### 6.7 any 与 all

`any()`：至少有一个元素为真。

`all()`：所有元素都为真。

```python
scores = [0.9, 0.8, 0.3]

any(score > 0.85 for score in scores)
# True

all(score > 0.5 for score in scores)
# False
```

在 Agent 工具结果判断中：

```python
results = [
    {"success": True},
    {"success": False},
    {"success": True}
]

all_success = all(
    r["success"] for r in results
)

any_failed = any(
    not r["success"] for r in results
)
```

特别注意空列表：

```python
any([])  # False
all([])  # True
```

如果业务上要求至少执行了一个工具，且全部执行成功：

```python
success = bool(results) and all(
    r["success"] for r in results
)
```

### 6.8 解包赋值

基础解包：

```python
a, b = 10, 20
```

交换变量：

```python
a, b = b, a
```

扩展解包：

```python
nums = [1, 2, 3, 4, 5]

first, *middle, last = nums

print(first)   # 1
print(middle)  # [2, 3, 4]
print(last)    # 5
```

合并列表：

```python
a = [1, 2]
b = [3, 4]

c = [*a, *b]
```

合并字典：

```python
a = {"x": 1}
b = {"y": 2}

c = {**a, **b}
```

### 6.9 常用内置函数汇总

| 函数 | 用途 |
|--------|--------|
| `len()` | 获取长度 |
| `sum()` | 求和 |
| `max()` | 最大值 |
| `min()` | 最小值 |
| `abs()` | 绝对值 |
| `round()` | 舍入 |
| `sorted()` | 排序 |
| `reversed()` | 反向迭代 |
| `enumerate()` | 带索引遍历 |
| `zip()` | 配对遍历 |
| `map()` | 元素转换 |
| `filter()` | 元素过滤 |
| `any()` | 任意元素为真 |
| `all()` | 所有元素为真 |
| `type()` | 获取类型 |
| `isinstance()` | 判断类型 |
| `callable()` | 判断对象能否被调用 |
| `id()` | 获取对象身份标识 |

不要使用这些内置函数名称作为变量名。

```python
sum = 0
list = [1, 2, 3]
dict = {}
```

例如：

```python
sum = 0

sum([1, 2, 3])
```

此时会报错：

```text
TypeError: 'int' object is not callable
```

应该使用：

```python
total = 0
nums = [1, 2, 3]
mapping = {}
```

---

## Java 与 Python 常用写法对照

你有 Java 基础，因此可以通过对比快速建立 Python 的编程习惯。

| 操作 | Java | Python |
|--------|--------|--------|
| 空值 | `null` | `None` |
| 布尔值 | `true / false` | `True / False` |
| 逻辑运算 | `&& / \\|\\| / !` | `and / or / not` |
| 获取长度 | `arr.length` | `len(arr)` |
| 列表添加 | `list.add(x)` | `list.append(x)` |
| 字典写入 | `map.put(k,v)` | `mapping[k] = v` |
| 字典读取 | `map.get(k)` | `mapping.get(k)` |
| 判断键存在 | `map.containsKey(k)` | `k in mapping` |
| 默认值读取 | `map.getOrDefault(k,0)` | `mapping.get(k,0)` |
| 字符串比较 | `s.equals(t)` | `s == t` |
| 字符串截取 | `s.substring(i,j)` | `s[i:j]` |
| 整数除法 | `a / b` | `a // b` |
| 幂运算 | `Math.pow(a,b)` | `a ** b` |
| 交换变量 | 临时变量 | `a,b = b,a` |
| 自增 | `i++` | `i += 1` |
| 三元表达式 | `c ? a : b` | `a if c else b` |
| 异常处理 | `try-catch` | `try-except` |

---

## Python 对象与引用机制

本章主要解决以下问题：Python 变量在内存中是如何存在的？为什么修改一个列表会影响另一个列表？为什么函数可以修改传入的列表，却不能直接修改传入的整数？深拷贝和浅拷贝究竟有什么区别？

这些问题不仅是面试考点，还直接关系到 Agent 的状态管理、上下文管理和多用户会话隔离。

---

### 7.1 Python 中一切皆对象

在 Python 中，整数、字符串、列表、字典、函数、类本身都是对象。

每个对象具有三个基本属性：

| 属性 | 含义 | 获取方式 |
|--------|--------|--------|
| Identity | 对象的身份标识 | `id()` |
| Type | 对象的类型 | `type()` |
| Value | 对象的值 | 访问对象 |

例如：

```python
a = 100

print(id(a))
print(type(a))
print(a)
```

输出示例：

```text
140735728312456
<class 'int'>
100
```

这里的 `id()` 返回对象在其生命周期内唯一且不变的身份标识。在 CPython 中，它通常对应对象的内存地址，但其他 Python 实现不一定如此。

#### 变量究竟是什么？

Python 的变量本质上是绑定到对象的名字。

```python
a = 100
b = a
```

内存关系可以抽象为：

```text
变量命名空间                  对象

┌───────┐
│   a   │ ──────────┐
└───────┘           │
                    ▼
               ┌───────────┐
               │ type: int │
               │ value:100 │
               └───────────┘
                    ▲
┌───────┐           │
│   b   │ ──────────┘
└───────┘
```

这里并没有因为 `b = a` 而创建一个新的整数对象，两个变量引用的是同一个对象。

接着执行：

```python
a = 200

print(a)  # 200
print(b)  # 100
```

内存关系变为：

```text
┌───────┐       ┌───────────┐
│   a   │ ────→ │    200    │
└───────┘       └───────────┘

┌───────┐       ┌───────────┐
│   b   │ ────→ │    100    │
└───────┘       └───────────┘
```

**赋值操作改变的是变量与对象之间的绑定关系，并不一定会修改对象本身。**

这是理解 Python 引用机制最重要的一句话。

---

### 7.2 可变对象与不可变对象

Python 对象可以根据其自身的值或结构能否原地修改，分为两类。

| 不可变对象（Immutable） | 可变对象（Mutable） |
|--------|--------|
| int | list |
| float | dict |
| bool | set |
| str | bytearray |
| tuple | 大多数自定义类实例 |
| bytes |  |
| frozenset |  |

#### 1\. 不可变对象

```python
a = 10
b = a

a += 1

print(a)  # 11
print(b)  # 10
```

整数对象 `10` 不会被直接修改为 `11`。

```text
修改前：

a ──┐
    ├──→ [10]
b ──┘

修改后：

a ─────→ [11]

b ─────→ [10]
```

对于字符串也是如此。

```python
s1 = "hello"
s2 = s1

s1 += " world"

print(s1)  # hello world
print(s2)  # hello
```

`s1` 重新绑定到了结果字符串对象。

#### 2\. 可变对象

现在换成列表。

```python
a = [1, 2, 3]
b = a

a.append(4)

print(a)  # [1, 2, 3, 4]
print(b)  # [1, 2, 3, 4]
```

内存变化：

```text
修改前：

a ──┐
    ├──→ [1, 2, 3]
b ──┘

修改后：

a ──┐
    ├──→ [1, 2, 3, 4]
b ──┘
```

这里的 `append()` 是直接修改原来的列表对象。

因此，所有引用该列表的变量都能观察到变化。

#### 3\. 原地修改与重新赋值

比较下面两个操作：

```python
a = [1, 2, 3]
b = a

a.append(4)
```

以及：

```python
a = [1, 2, 3]
b = a

a = a + [4]
```

结果完全不同。

第一种：

```python
print(a)  # [1, 2, 3, 4]
print(b)  # [1, 2, 3, 4]
```

第二种：

```python
print(a)  # [1, 2, 3, 4]
print(b)  # [1, 2, 3]
```

原因是：

```text
append()：

a ──┐
    ├──→ [1, 2, 3, 4]
b ──┘

a = a + [4]：

a ─────→ [1, 2, 3, 4]

b ─────→ [1, 2, 3]
```

常见列表操作对比：

| 操作 | 是否修改原列表 |
|--------|--------|
| `a.append(x)` | 是 |
| `a.extend(b)` | 是 |
| `a.sort()` | 是 |
| `a.reverse()` | 是 |
| `a[0] = x` | 是 |
| `a += b` | 是 |
| `a = a + b` | 否 |
| `a = sorted(a)` | 否 |
| `a = a[::-1]` | 否 |
| `a = a.copy()` | 否 |

#### 4\. 为什么 `+=` 有时候会修改原对象？

这是一个经典面试题。

对于整数：

```python
a = 1
b = a

a += 1

print(b)  # 1
```

对于列表：

```python
a = [1, 2]
b = a

a += [3]

print(b)  # [1, 2, 3]
```

因为 `+=` 会优先尝试调用对象的原地加法方法 `__iadd__()`，如果不支持，再回退到普通加法机制并重新绑定变量。

列表支持原地加法，整数不能原地修改。

```text
             a += b
                │
                ▼
       尝试原地加法 __iadd__
           /           \
        支持            不支持
         │                 │
      原地操作         普通加法机制
         │                 │
         └───────┬─────────┘
                 ▼
          将结果绑定到 a
```

魔术方法将在第 9 章详细讲解。

---

### 7.3 `is` 与 `==` 的区别

这是 Python 面试中的高频问题。

```python
a = [1, 2, 3]
b = [1, 2, 3]
c = a
```

```python
print(a == b)  # True
print(a is b)  # False

print(a == c)  # True
print(a is c)  # True
```

内存结构：

```text
a ──┐
    ├──→ 对象 A：[1, 2, 3]
c ──┘

b ─────→ 对象 B：[1, 2, 3]
```

| 运算符 | 判断内容 |
|--------|--------|
| `==` | 两个对象是否相等 |
| `is` | 两个变量是否引用同一个对象 |
| `!=` | 两个对象是否不相等 |
| `is not` | 是否不是同一个对象 |

#### 1\. 对比 Java

Java 中：

```java
String a = new String("hello");
String b = new String("hello");

a == b;       // false
a.equals(b); // true
```

Python 中：

```python
a = [1, 2]
b = [1, 2]

a is b   # False
a == b   # True
```

对于 Java 引用类型，可以大致这样理解：

```text
Java                  Python

a == b       ≈        a is b

a.equals(b)  ≈        a == b
```

#### 2\. 小整数缓存

观察下面的代码：

```python
a = 100
b = 100

print(a is b)
```

在 CPython 中通常输出：

```text
True
```

这是因为 CPython 通常会缓存 `-5` 到 `256` 范围内的整数对象。

```text
小整数缓存池：

┌────┬────┬─────┬─────┬─────┐
│ -5 │ -4 │ ... │ 100 │ 256 │
└────┴────┴─────┴──▲──┴─────┘
                   │
             a ────┤
             b ────┘
```

但是：

```python
a = int("1000")
b = int("1000")

print(a == b)  # True
print(a is b)  # CPython 中通常为 False
```

某些情况下，大整数常量也可能由于编译器优化而共享对象。

因此，不能依赖整数缓存或字符串驻留机制进行值比较。

```python
# 错误习惯
if count is 100:
    pass

# 正确习惯
if count == 100:
    pass
```

#### 3\. 为什么判断 None 要用 is？

```python
if result is None:
    print("没有结果")
```

因为 `None` 是单例对象，判断是否为 `None` 应直接判断对象身份。

实际开发中：

```python
result = 0

print(result is None)  # False
print(not result)      # True
```

对于 Agent 工具返回值，`0`、`False`、空列表都可能是合法的结果，不能简单地认为这些值表示执行失败。

---

### 7.4 Python 函数参数到底是值传递还是引用传递？

这是非常重要的面试知识。

Python 的参数传递通常称为：

**对象共享传递（Call by Sharing），也称对象引用传递。**

函数形参是一个新的局部变量，它最初与调用方提供的对象建立绑定关系。

#### 1\. 传入整数

```python
def change(x):
    x = 20

a = 10

change(a)

print(a)  # 10
```

调用前：

```text
调用方：

a ─────→ [10]
```

调用时：

```text
调用方：

a ─────┐
        ├──→ [10]
函数：   │
x ─────┘
```

执行 `x = 20`：

```text
调用方：

a ─────→ [10]

函数：

x ─────→ [20]
```

函数只是改变了局部变量 `x` 的绑定关系，没有改变外部变量 `a`。

#### 2\. 传入列表

```python
def change(nums):
    nums.append(4)

a = [1, 2, 3]

change(a)

print(a)  # [1, 2, 3, 4]
```

调用时：

```text
调用方：

a ─────────┐
            ├──→ [1, 2, 3]
函数：       │
nums ──────┘
```

调用 `append()` 后：

```text
a ─────────┐
            ├──→ [1, 2, 3, 4]
nums ──────┘
```

因为函数内部修改的是共享对象。

#### 3\. 在函数中重新赋值列表

```python
def change(nums):
    nums = [4, 5, 6]

a = [1, 2, 3]

change(a)

print(a)  # [1, 2, 3]
```

此时：

```text
a ───────→ [1, 2, 3]

nums ────→ [4, 5, 6]
```

即使传入的是可变对象，如果函数内部只是重新绑定形参，也不会改变外部变量的绑定关系。

#### 4\. 两种容易混淆的写法

```python
def change(nums):
    nums = nums + [4]
```

不会修改外部列表。

而：

```python
def change(nums):
    nums += [4]
```

会原地修改传入的普通列表。

还有一种：

```python
def change(nums):
    nums[:] = [4, 5, 6]
```

这也会修改原列表，因为切片赋值修改的是对象内部内容。

```python
a = [1, 2, 3]

change(a)

print(a)  # [4, 5, 6]
```

对于 LeetCode 中要求原地修改数组的题目，这个知识特别重要。

例如下一排列、移动零、旋转数组等。

```python
# 错误：仅改变局部变量
def solve(nums):
    nums = sorted(nums)
```

```python
# 正确：修改原列表
def solve(nums):
    nums.sort()
```

或者：

```python
def solve(nums):
    nums[:] = sorted(nums)
```

---

### 7.5 Python 容器的内部引用关系

理解浅拷贝之前，首先要理解列表和字典内部存储的是什么。

```python
a = [10, "hello", [1, 2]]
```

可以将列表抽象为一个存储对象引用的容器。

```text
          列表对象 a
     ┌──────┬──────┬──────┐
     │ ref0 │ ref1 │ ref2 │
     └──┬───┴──┬───┴──┬───┘
        │      │      │
        ▼      ▼      ▼
       [10] ["hello"] ┌───────┐
                     │ [1,2] │
                     └───────┘
```

列表中嵌套的列表也是独立的对象。

例如：

```python
inner = [1, 2]

a = [inner]
b = [inner]
```

此时 `a` 和 `b` 是两个不同的外层列表，但共享内部列表。

```text
a ──→ [ ref ] ──┐
                │
                ▼
              [1, 2]
                ▲
                │
b ──→ [ ref ] ──┘
```

执行：

```python
a[0].append(3)

print(a)  # [[1, 2, 3]]
print(b)  # [[1, 2, 3]]
```

因为修改的是被共同引用的内部对象。

---

### 7.6 赋值、浅拷贝与深拷贝

这是本章最核心的内容之一。

#### 1\. 普通赋值

```python
a = [[1, 2], [3, 4]]
b = a
```

```text
a ──┐
    │     外层列表
    ├──→ [ ref0 | ref1 ]
    │        │      │
b ──┘        ▼      ▼
           [1,2]  [3,4]
```

外层列表和内层列表全部共享。

```python
a.append([5, 6])
a[0].append(100)

print(b)
```

输出：

```python
[[1, 2, 100], [3, 4], [5, 6]]
```

普通赋值不是拷贝。

#### 2\. 浅拷贝（Shallow Copy）

浅拷贝会创建新的外层容器，但外层容器中保存的内部对象引用保持不变。

```python
a = [[1, 2], [3, 4]]
b = a.copy()
```

内存结构：

```text
a ──→ [ ref0 | ref1 ]
          │       │
          │       └─────────┐
          ▼                 ▼
        [1,2]             [3,4]
          ▲                 ▲
          │       ┌─────────┘
          │       │
b ──→ [ ref0 | ref1 ]
```

此时：

```python
print(a is b)        # False
print(a[0] is b[0])  # True
```

修改外层列表：

```python
a.append([5, 6])

print(a)  # [[1, 2], [3, 4], [5, 6]]
print(b)  # [[1, 2], [3, 4]]
```

两个外层列表相互独立。

但是修改内部列表：

```python
a[0].append(100)

print(a)  # [[1, 2, 100], [3, 4], [5, 6]]
print(b)  # [[1, 2, 100], [3, 4]]
```

因为内部列表仍然共享。

常见浅拷贝方法：

```python
import copy

b = a.copy()
b = a[:]
b = list(a)
b = [*a]
b = copy.copy(a)
```

对于字典：

```python
b = a.copy()
b = dict(a)
b = {**a}
b = copy.copy(a)
```

#### 3\. 深拷贝（Deep Copy）

深拷贝通常递归复制对象及其内部的可变对象，构造相互独立的数据结构。

```python
import copy

a = [[1, 2], [3, 4]]

b = copy.deepcopy(a)
```

```text
a ──→ [ ref0 | ref1 ]
          │       │
          ▼       ▼
        [1,2]   [3,4]

b ──→ [ ref0 | ref1 ]
          │       │
          ▼       ▼
        [1,2]   [3,4]
```

上下两组列表不再共享。

```python
a[0].append(100)

print(a)  # [[1, 2, 100], [3, 4]]
print(b)  # [[1, 2], [3, 4]]
```

```python
print(a is b)        # False
print(a[0] is b[0])  # False
```

#### 4\. 三种方式对比

| 操作 | 外层对象是否共享 | 内部可变对象是否共享 |
|--------|--------|--------|
| `b = a` | 是 | 是 |
| `b = a.copy()` | 否 | 是 |
| `b = copy.deepcopy(a)` | 否 | 通常否 |

需要注意，深拷贝并不意味着所有对象都必须重新创建。对于整数、字符串、函数等对象，深拷贝可能直接复用原对象。

#### 5\. 深拷贝如何处理循环引用？

例如：

```python
a = []

a.append(a)
```

这里列表包含了自身。

```text
      ┌──────────────┐
      │              │
      ▼              │
a ──→ [    ref    ] ─┘
```

如果递归复制时不记录已经复制的对象，就会无限递归。

Python 的 `deepcopy()` 内部使用一个 `memo` 字典记录已复制的对象，避免重复复制和循环递归。

```python
import copy

b = copy.deepcopy(a)

print(b is a)     # False
print(b[0] is b)  # True
```

深拷贝不仅可以处理循环引用，还能够保留原数据结构中的共享引用关系。

```python
inner = [1, 2]

a = [inner, inner]

b = copy.deepcopy(a)

print(b[0] is b[1])  # True
print(b[0] is inner) # False
```

---

### 7.7 经典易错题：Python 二维数组初始化

你在刷 LeetCode 动态规划时，一定要掌握这个知识。

#### 1\. 错误写法

```python
dp = [[0] * 3] * 3
```

打印出来看起来没有问题：

```python
[
    [0, 0, 0],
    [0, 0, 0],
    [0, 0, 0]
]
```

但是：

```python
dp[0][0] = 1

print(dp)
```

输出：

```python
[
    [1, 0, 0],
    [1, 0, 0],
    [1, 0, 0]
]
```

原因是外层的乘法重复了三个相同的内部列表引用。

```text
dp
 │
 ▼
┌──────┬──────┬──────┐
│ row0 │ row1 │ row2 │
└──┬───┴──┬───┴──┬───┘
   │      │      │
   └──────┼──────┘
          ▼
      [0, 0, 0]
```

#### 2\. 正确写法

```python
dp = [[0] * 3 for _ in range(3)]
```

每次循环都会创建一个新的内部列表。

```text
dp
 │
 ▼
┌──────┬──────┬──────┐
│ row0 │ row1 │ row2 │
└──┬───┴──┬───┴──┬───┘
   │      │      │
   ▼      ▼      ▼
[0,0,0] [0,0,0] [0,0,0]
```

```python
dp[0][0] = 1

print(dp)
```

输出：

```python
[
    [1, 0, 0],
    [0, 0, 0],
    [0, 0, 0]
]
```

#### 3\. 为什么一维数组可以直接乘？

```python
dp = [0] * 10
```

虽然这里也重复了对象引用，但整数是不可变对象。

执行：

```python
dp[0] = 1
```

只是替换第一个位置保存的引用，不会修改整数对象 `0`，因此其他位置不受影响。

其他常见错误：

```python
# 错误：三个字典共享
states = [{}] * 3

# 正确
states = [{} for _ in range(3)]
```

---

### 7.8 可变默认参数的底层原因

第一阶段已经接触过默认参数问题，现在结合引用机制深入理解。

```python
def add_message(message, history=[]):
    history.append(message)
    return history

print(add_message("hello"))
print(add_message("world"))
print(add_message("agent"))
```

输出：

```text
['hello']
['hello', 'world']
['hello', 'world', 'agent']
```

原因是函数也是对象，函数定义时创建的默认参数会被保存在函数对象中。

```python
print(add_message.__defaults__)
```

上述三次调用后输出：

```python
(['hello', 'world', 'agent'],)
```

可以抽象为：

```text
函数对象 add_message
┌──────────────────────┐
│ 函数代码              │
│ 参数信息              │
│ __defaults__ ────────┼──→ ( ref, )
└──────────────────────┘        │
                                ▼
                       ["hello", "world", "agent"]
```

每次没有提供 `history` 时，函数都会使用这个默认列表。

正确写法：

```python
def add_message(message, history=None):

    if history is None:
        history = []

    history.append(message)

    return history
```

此时每次省略参数，都将在函数内部创建独立的列表。

对于 Agent 服务，这个问题可能导致不同用户之间的会话数据串联。

---

### 7.9 字典的键为什么必须可哈希？

Python 字典和集合基于哈希机制实现。

#### 1\. 什么是哈希？

哈希函数将对象映射为一个整数。

```python
print(hash("agent"))
print(hash(100))
print(hash((1, 2)))
```

字典查询过程可以简化理解为：

```text
dict["agent"]
      │
      ▼
hash("agent")
      │
      ▼
计算候选存储位置
      │
      ▼
检查键是否匹配
      │
      ▼
返回对应 value
```

哈希值不一定在不同 Python 进程中保持相同，也不意味着不同对象一定有不同的哈希值。

#### 2\. 为什么列表不能作为字典的键？

```python
data = {}

data[[1, 2]] = "hello"
```

报错：

```text
TypeError: unhashable type: 'list'
```

假设允许列表作为键：

```text
初始 key = [1, 2]

hash(key) → 存储位置 A

修改 key = [1, 2, 3]

hash(key) → 存储位置 B
```

此时查找过程可能无法定位原来的数据。

因此，可哈希对象必须满足：其哈希值在生命周期内保持稳定，而且相等的对象必须具有相同的哈希值。

#### 3\. 常见类型的可哈希性

| 类型 | 是否可哈希 |
|--------|--------|
| int | 是 |
| float | 是 |
| str | 是 |
| bool | 是 |
| None | 是 |
| bytes | 是 |
| list | 否 |
| dict | 否 |
| set | 否 |
| tuple | 取决于所有元素是否可哈希 |
| frozenset | 是 |

特别注意：不可变不一定意味着可哈希，可变也不一定意味着不可哈希。

```python
a = (1, 2)

hash(a)  # 正常
```

但是：

```python
b = (1, [2, 3])

hash(b)  # TypeError
```

尽管元组自身不可变，但内部存在不可哈希的列表。

某些自定义类的实例虽然可变，却仍然可以基于对象身份实现哈希。

#### 4\. Agent 缓存的实际应用

假设要实现模型请求缓存：

```python
cache = {}

model = "model-a"
prompt = "什么是 RAG"
temperature = 0.7

key = (model, prompt, temperature)

cache[key] = "模型回答"
```

查询：

```python
result = cache.get(
    ("model-a", "什么是 RAG", 0.7)
)
```

这里使用元组作为复合键，将影响结果的多个参数组合起来。

真实的 LLM 缓存还需要考虑系统提示词、消息历史、工具配置、模型版本等因素。

---

### 7.10 Python 内存管理与垃圾回收

这部分涉及 Python 底层机制，是常见面试八股。

下面主要以最常见的 Python 实现 CPython 为例。

#### 1\. 引用计数（Reference Counting）

CPython 使用引用计数作为主要的对象生命周期管理机制。

```python
a = [1, 2, 3]
b = a
c = a
```

简化来看：

```text
a ─────┐
       │
b ─────┼──→ [1, 2, 3]
       │    引用计数：3
c ─────┘
```

删除变量：

```python
del b
```

```text
a ─────┐
       ├──→ [1, 2, 3]
c ─────┘    引用计数：2
```

继续：

```python
del a
del c
```

```text
            [1, 2, 3]
            引用计数：0
                 │
                 ▼
              对象回收
```

在通常的 CPython 引用计数机制下，对象引用计数归零后即可被释放。

注意：对象被释放不代表对应内存一定立即归还给操作系统，Python 的内存分配器可能保留这些内存用于后续分配。

#### 2\. 查看引用计数

```python
import sys

a = [1, 2, 3]

print(sys.getrefcount(a))
```

常见输出：

```text
2
```

明明只有一个变量，为什么是 2？

因为调用 `getrefcount(a)` 本身通常会临时增加一个引用。

```python
b = a

print(sys.getrefcount(a))
```

常见输出：

```text
3
```

实际计数还可能受到解释器实现和运行环境的影响。

#### 3

2026/12/2 16:01:47

好像没有输出完整，继续

2026/12/2 16:01:49 · gpt-6-2-thinking

接着上一部分 **7.10 Python 内存管理与垃圾回收** 继续讲，前面的内容不再重复。

### 7.10 Python 内存管理与垃圾回收（续）

#### 3\. 循环引用问题

引用计数虽然能够回收大多数不再使用的对象，但单独使用引用计数无法解决循环引用问题。

例如：

```python
a = []
b = []

a.append(b)
b.append(a)
```

此时两个列表相互引用：

```text
a ───→ ┌──────────┐
       │  列表 A   │
       │          │
       │   ref ───┼─────┐
       └──────────┘     │
             ▲          │
             │          ▼
       ┌─────┼────────────┐
       │     ref          │
       │     列表 B        │
       └──────────────────┘
              ▲
              │
              b
```

接下来执行：

```python
del a
del b
```

虽然外部变量已经删除，但是两个对象内部仍然相互引用。

```text
       ┌──────────┐
       │  列表 A   │
       │ 引用数：1 │
       └────┬─────┘
            │
            ▼
       ┌──────────┐
       │  列表 B   │
       │ 引用数：1 │
       └────┬─────┘
            │
            └──────→ 列表 A
```

这两个对象已经无法通过正常的程序引用访问，但引用计数仍然没有归零。

如果只依靠引用计数，就无法回收这两个对象。

因此，CPython 还引入了专门处理循环引用的垃圾回收机制。

#### 4\. 循环垃圾回收

CPython 的循环垃圾回收器会检查受跟踪的容器对象，分析它们之间的引用关系，识别没有外部可达引用的对象集合。

可以简化理解为：

```text
仍然可以访问的对象

变量 a ──→ 对象 A ──→ 对象 B
                         │
                         ▼
                       对象 C

这些对象需要保留。

无法访问的循环引用对象

         ┌────────┐
         │ 对象 D │
         └───┬────┘
             ↓
         ┌────────┐
         │ 对象 E │
         └───┬────┘
             │
             └────→ 对象 D

没有外部引用，可以回收。
```

CPython 的循环垃圾回收还采用分代思想，其基本假设是：

- 大多数新创建的对象生命周期比较短。
- 已经存活较长时间的对象，往往还会继续存活。
- 对不同年龄的对象采用不同的检查策略，可以降低垃圾回收开销。

具体分代数量和回收策略会随 CPython 版本变化，面试时理解基本思想即可，不需要死记某一版本的实现参数。

#### 5\. gc 模块

Python 提供了 `gc` 模块管理循环垃圾回收。

```python
import gc

# 手动触发垃圾回收
gc.collect()

# 判断垃圾回收是否开启
print(gc.isenabled())

# 查看回收阈值
print(gc.get_threshold())
```

还可以关闭和开启自动循环垃圾回收：

```python
gc.disable()

gc.enable()
```

注意，`gc.disable()` 关闭的是自动循环垃圾回收机制，并不会关闭 CPython 的引用计数机制。

正常开发中，不需要频繁手动调用 `gc.collect()`，也不建议随意关闭垃圾回收。

#### 6\. del 究竟删除了什么？

很多人认为 `del` 会直接销毁对象，实际上不是。

```python
a = [1, 2, 3]
b = a

del a

print(b)
```

输出：

```text
[1, 2, 3]
```

因为 `del a` 删除的是变量 `a` 的绑定关系。

```text
执行前：

a ──┐
    ├──→ [1, 2, 3]
b ──┘

执行后：

b ─────→ [1, 2, 3]
```

只要还有其他引用指向对象，该对象就不会因为这次 `del` 而被销毁。

另外：

```python
del nums[0]
del config["model"]
```

这两种操作删除的是容器中的元素或键值项，会直接修改容器对象。

#### 7\. Python 有垃圾回收，为什么还会内存泄漏？

垃圾回收只能回收不再需要保留引用的对象。如果程序一直持有某些已经没有业务价值的对象，垃圾回收器并不知道它们不再有用。

例如：

```python
history = []

def handle_request(request):
    result = process(request)

    history.append(result)

    return result
```

假设这是一个长期运行的后端服务，每个请求都将结果保存到全局列表中。

```text
第 1 次请求：history 长度为 1

第 100 次请求：history 长度为 100

第 10000 次请求：history 长度为 10000

第 1000000 次请求：history 长度为 1000000
```

这些对象一直被 `history` 引用，因此不会被垃圾回收。

Agent 服务中尤其容易出现这种问题：

| 场景 | 内存增长原因 |
|--------|--------|
| 会话历史 | 无限追加消息 |
| RAG 检索缓存 | 缓存没有容量限制 |
| Agent 执行记录 | 一直保留完整运行轨迹 |
| 全局 Session 字典 | 用户离开后未清理 |
| 异步任务 | 已完成任务仍被持有 |
| 模型响应 | 保存所有原始响应对象 |
| 回调注册 | 注册后没有解除引用 |

一种简单解决方案是限制容器大小。

```python
from collections import deque

history = deque(maxlen=1000)

for i in range(10000):
    history.append(i)

print(len(history))  # 1000
```

当超过最大长度时，`deque` 会自动移除另一端的元素。

真实 Agent 项目中，还需要配合缓存过期策略、数据库持久化、会话生命周期管理等机制。

#### 8\. 与 Java 内存管理的区别

| 对比项 | CPython | Java JVM |
|--------|--------|--------|
| 主要回收机制 | 引用计数与循环垃圾回收 | 基于可达性分析的垃圾回收 |
| 普通无引用对象 | 通常较快释放 | 等待垃圾回收 |
| 循环引用 | 需要循环垃圾回收器处理 | 可达性分析可以处理 |
| 手动触发回收 | `gc.collect()` | `System.gc()` |
| 是否需要手动释放普通对象 | 否 | 否 |
| 是否可能内存泄漏 | 是 | 是 |

两者虽然都有自动内存管理机制，但文件句柄、数据库连接、网络连接等外部资源仍然应该及时释放。

这也是 Python 中 `with` 上下文管理器非常重要的原因，第三阶段会详细讲解。

---

### 7.11 Python 列表的底层实现

这一节补充几个常见数据结构面试问题。

#### 1\. Python 的 list 是数组还是链表？

CPython 中的 list 底层采用动态数组，而不是链表。

不过，这个动态数组存储的是对象引用。

```python
nums = [10, 20, 30]
```

可以抽象为：

```text
List 对象
┌───────────────────┐
│ 当前元素数量：3    │
│ 已分配容量         │
│ 元素数组指针 ──────┼──┐
└───────────────────┘  │
                       ▼
              ┌─────┬─────┬─────┐
              │ ref │ ref │ ref │
              └──┬──┴──┬──┴──┬──┘
                 ↓     ↓     ↓
                10    20    30
```

因此，一个列表可以保存不同类型的对象。

```python
data = [
    10,
    "hello",
    True,
    [1, 2],
    {"name": "agent"}
]
```

这与 Java 中的 `ArrayList<Object>` 有一定相似性。

#### 2\. 为什么 list 的索引访问是 O(1)？

因为底层存储对象引用的数组是连续的，可以通过索引直接计算对应位置。

```python
nums[2]
```

简化理解：

```text
数组起始地址 + 索引 × 引用槽位大小
```

不需要从第一个元素开始逐个寻找。

#### 3\. 为什么 append 的摊销时间复杂度是 O(1)？

动态数组一般不会每添加一个元素就重新申请内存，而是预先分配一定的额外容量。

```text
当前长度：3
当前容量：4

┌────┬────┬────┬────┐
│ 10 │ 20 │ 30 │    │
└────┴────┴────┴────┘

append(40)

┌────┬────┬────┬────┐
│ 10 │ 20 │ 30 │ 40 │
└────┴────┴────┴────┘
```

当容量不足时，可能需要扩容，并搬移已有的对象引用。

```text
append(50)

原容量不足，扩容后：

┌────┬────┬────┬────┬────┬────┬────┬────┐
│ 10 │ 20 │ 30 │ 40 │ 50 │    │    │    │
└────┴────┴────┴────┴────┴────┴────┴────┘
```

这里的容量只是示意，CPython 实际扩容并不一定翻倍。

虽然单次扩容可能需要 O(n) 时间，但是经过多次追加操作后，平均到每次操作的成本为 O(1)。

这就是**摊销时间复杂度**。

#### 4\. 为什么不建议使用 list 实现队列？

```python
queue = [1, 2, 3, 4, 5]

queue.pop(0)
```

删除头部元素后，后续元素需要移动。

```text
删除前：

[ 1 | 2 | 3 | 4 | 5 ]

删除 1：

[   | 2 | 3 | 4 | 5 ]

整体左移：

[ 2 | 3 | 4 | 5 ]
```

因此 `pop(0)` 的时间复杂度是 O(n)。

如果需要频繁从两端添加或删除元素，应当使用 `deque`。

```python
from collections import deque

queue = deque()

queue.append(1)
queue.append(2)
queue.append(3)

print(queue.popleft())  # 1
print(queue.popleft())  # 2
```

| 数据结构 | 头部插入 | 头部删除 | 尾部插入 | 尾部删除 | 随机索引 |
|--------|--------|--------|--------|--------|--------|
| list | O(n) | O(n) | 摊销 O(1) | O(1) | O(1) |
| deque | O(1) | O(1) | O(1) | O(1) | 中间位置 O(n) |

刷算法题时，栈通常使用 list，队列通常使用 deque。

---

### 7.12 函数也是对象

第一阶段已经简单介绍过函数对象，这里结合对象引用机制深入理解，为后面的闭包、装饰器学习做准备。

#### 1\. 函数名也是变量

```python
def add(a, b):
    return a + b

func = add

print(func(10, 20))  # 30
print(func is add)   # True
```

内存关系：

```text
add ────┐
        │     ┌──────────────────┐
        ├───→ │ 函数对象          │
        │     │ return a + b     │
func ───┘     └──────────────────┘
```

`func = add` 并没有复制函数，只是增加了一个指向函数对象的引用。

如果删除原来的函数名称：

```python
del add

print(func(1, 2))  # 3
```

仍然可以通过 `func` 调用原来的函数。

#### 2\. 函数对象与函数执行结果

```python
def add(a, b):
    return a + b

a = add
b = add(1, 2)
```

两者完全不同。

```text
a ───→ 函数对象 add

b ───→ 整数对象 3
```

```python
print(type(a))  # <class 'function'>
print(type(b))  # <class 'int'>
```

判断一个对象能否被调用：

```python
print(callable(a))  # True
print(callable(b))  # False
```

#### 3\. 函数存储在字典中

这是 Agent 工具注册机制最基本的原理。

```python
def add(a, b):
    return a + b

def multiply(a, b):
    return a * b

tools = {
    "add": add,
    "multiply": multiply
}
```

```text
tools 字典

┌────────────┬────────────────────┐
│ add        │ ref ──→ add 函数   │
├────────────┼────────────────────┤
│ multiply   │ ref ──→ multiply   │
└────────────┴────────────────────┘
```

执行：

```python
tool_name = "multiply"

func = tools[tool_name]

result = func(3, 5)

print(result)  # 15
```

也可以直接写成：

```python
result = tools["multiply"](3, 5)
```

结合参数解包：

```python
arguments = {
    "a": 3,
    "b": 5
}

result = tools["multiply"](**arguments)
```

这就是大模型选择工具、Python 程序执行工具的基本机制。

后面学习装饰器时，我们还可以实现：

```python
@register_tool
def add(a, b):
    return a + b
```

自动把函数注册进工具字典。

---

### 7.13 Agent 实际应用：运行时状态隔离

结合 AgentHub 这类 Agent Runtime 项目，下面通过一个实际开发场景，把本章知识串起来。

#### 1\. 错误示例：多个 Agent 共享默认配置

假设系统存在一个默认配置：

```python
DEFAULT_CONFIG = {
    "model": "default-model",
    "temperature": 0.7,
    "tools": ["search", "calculator"],
    "memory": {
        "enabled": True,
        "max_messages": 20
    }
}
```

创建 Agent：

```python
agent_a = DEFAULT_CONFIG
agent_b = DEFAULT_CONFIG
```

现在修改 Agent A：

```python
agent_a["temperature"] = 0.2

agent_a["tools"].append("read_file")
```

观察 Agent B：

```python
print(agent_b)
```

结果：

```python
{
    "model": "default-model",
    "temperature": 0.2,
    "tools": [
        "search",
        "calculator",
        "read_file"
    ],
    "memory": {
        "enabled": True,
        "max_messages": 20
    }
}
```

Agent B 也被修改了。

甚至系统默认配置也发生了变化。

```text
DEFAULT_CONFIG ──┐
                 │
agent_a ─────────┼──→ 同一个配置对象
                 │
agent_b ─────────┘
```

这就是共享可变状态导致的数据污染。

#### 2\. 使用浅拷贝能否解决？

```python
agent_a = DEFAULT_CONFIG.copy()
agent_b = DEFAULT_CONFIG.copy()
```

修改顶层字段：

```python
agent_a["temperature"] = 0.2

print(agent_b["temperature"])  # 0.7
```

没有问题。

但修改嵌套对象：

```python
agent_a["tools"].append("read_file")

print(agent_b["tools"])
```

输出：

```python
["search", "calculator", "read_file"]
```

仍然发生污染。

```text
agent_a ──→ 配置 A
               │
               ├──→ temperature: 0.2
               │
               └─────────┐
                         ▼
                   共享 tools 列表
                         ▲
               ┌─────────┘
               │
agent_b ──→ 配置 B
               │
               └──→ temperature: 0.7
```

浅拷贝只能隔离外层字典，不能自动隔离内部可变对象。

#### 3\. 使用深拷贝隔离配置

```python
from copy import deepcopy

agent_a = deepcopy(DEFAULT_CONFIG)
agent_b = deepcopy(DEFAULT_CONFIG)

agent_a["tools"].append("read_file")
agent_a["memory"]["max_messages"] = 50
```

结果：

```python
print(agent_b["tools"])
# ['search', 'calculator']

print(agent_b["memory"]["max_messages"])
# 20
```

两个 Agent 的配置数据已经相互独立。

#### 4\. 深拷贝是不是最好的解决方案？

不一定。

在真实工程中，如果配置对象非常大，每次执行任务都进行完整深拷贝，可能产生不必要的性能开销。

另外，数据库连接、线程锁、文件句柄、网络客户端等对象不一定适合深拷贝。

更好的方案通常是区分不同类型的数据。

```text
Agent Runtime
│
├── 静态配置
│   ├── 模型名称
│   ├── 系统提示词
│   └── 工具定义
│
│   尽量设计为不可变配置，可以安全共享
│
├── 运行时状态
│   ├── messages
│   ├── tool_results
│   ├── current_step
│   └── token_usage
│
│   每次 Run 独立创建
│
└── 基础设施
    ├── HTTP Client
    ├── 数据库连接池
    └── 模型客户端

    按资源生命周期与并发安全要求管理
```

一种简单的实现方式：

```python
def create_run_state(run_id):

    return {
        "run_id": run_id,
        "messages": [],
        "tool_results": [],
        "current_step": 0,
        "token_usage": {
            "input": 0,
            "output": 0
        }
    }
```

每次运行独立创建：

```python
run_a = create_run_state("run-001")
run_b = create_run_state("run-002")

run_a["messages"].append("你好")

print(run_b["messages"])  # []
```

这就是为什么 Agent 项目通常需要明确区分 Agent 配置、AgentVersion 和 RunState。

配置与版本负责描述运行规则，RunState 负责保存某一次具体执行过程中的状态。

---

### 7.14 不可变更新与 Agent 状态管理

阅读 LangGraph 或其他状态管理框架代码时，你经常会看到函数返回新的状态数据，而不是直接修改传入的对象。

#### 1\. 原地修改状态

```python
def update_state(state, message):

    state["messages"].append(message)
    state["step"] += 1

    return state
```

测试：

```python
state = {
    "messages": ["hello"],
    "step": 0
}

new_state = update_state(state, "world")
```

```python
print(state)
print(new_state)
print(state is new_state)
```

输出：

```text
{'messages': ['hello', 'world'], 'step': 1}
{'messages': ['hello', 'world'], 'step': 1}
True
```

旧状态已经被修改。

#### 2\. 创建新状态

```python
def update_state(state, message):

    return {
        **state,
        "messages": [
            *state["messages"],
            message
        ],
        "step": state["step"] + 1
    }
```

测试：

```python
state = {
    "messages": ["hello"],
    "step": 0
}

new_state = update_state(state, "world")

print(state)
print(new_state)
```

输出：

```text
{'messages': ['hello'], 'step': 0}
{'messages': ['hello', 'world'], 'step': 1}
```

状态变化关系：

```text
State 0
┌────────────────────┐
│ messages: [hello]  │
│ step: 0            │
└─────────┬──────────┘
          │
          │ update_state()
          ▼
State 1
┌───────────────────────────┐
│ messages: [hello, world]  │
│ step: 1                   │
└─────────┬─────────────────┘
          │
          │ update_state()
          ▼
State 2
┌────────────────────────────────┐
│ messages: [hello, world, ...]  │
│ step: 2                        │
└────────────────────────────────┘
```

旧状态没有被原地修改，有利于状态追踪、快照保存和测试。

不过，这种写法只复制了外层字典和 messages 列表。如果 messages 内部是可变字典，它们仍然可能共享引用。

#### 3\. LangGraph 中的状态更新

LangGraph 节点通常可以返回部分状态更新，由框架根据状态定义和 reducer 负责合并。

例如：

```python
def tool_node(state):

    result = execute_tool(state["tool_call"])

    return {
        "tool_result": result
    }
```

节点不必每次返回完整的状态对象。

概念上：

```text
当前 State
     │
     ▼
执行 Node
     │
     ▼
返回部分更新
     │
     ▼
Reducer / 状态合并
     │
     ▼
更新后的 State
```

这种机制有利于明确节点的输入、输出和状态更新责任。

但是，不可变更新本身并不自动保证线程安全、事务原子性或并发一致性。这些问题需要结合后面学习的锁、异步机制和数据库事务解决。

---

### 7.15 本章经典代码判断题

建议先自己分析输出，再看答案。这类题目在 Python 面试中非常常见。

#### 第 1 题：重新绑定

```python
a = [1, 2, 3]
b = a

a = [4, 5, 6]

print(a)
print(b)
```

答案：

```text
[4, 5, 6]
[1, 2, 3]
```

原因：重新绑定 `a`，没有修改原列表。

#### 第 2 题：原地加法

```python
a = [1, 2]
b = a

a += [3]

print(a)
print(b)
print(a is b)
```

答案：

```text
[1, 2, 3]
[1, 2, 3]
True
```

#### 第 3 题：浅拷贝

```python
a = [1, 2, [3, 4]]

b = a.copy()

a[0] = 100
a[2].append(5)

print(a)
print(b)
```

答案：

```text
[100, 2, [3, 4, 5]]
[1, 2, [3, 4, 5]]
```

外层元素重新绑定互不影响，但内部列表共享。

#### 第 4 题：函数参数传递

```python
def change(a, b):

    a += 1

    b += [4]

x = 10
y = [1, 2, 3]

change(x, y)

print(x)
print(y)
```

答案：

```text
10
[1, 2, 3, 4]
```

#### 第 5 题：不可变容器中的可变对象

```python
a = (1, 2, [3, 4])

a[2].append(5)

print(a)
```

答案：

```text
(1, 2, [3, 4, 5])
```

元组不可变，指的是其内部保存的元素引用不能重新赋值，不代表内部对象一定不可变。

#### 第 6 题：一个更有意思的元组问题

```python
a = ([1, 2], 3)

a[0] += [4]
```

这段代码会怎样？

答案：抛出 `TypeError`，但是内部列表已经发生了修改。

可以通过下面的代码验证：

```python
a = ([1, 2], 3)

try:
    a[0] += [4]
except TypeError:
    print("发生异常")

print(a)
```

输出：

```text
发生异常
([1, 2, 4], 3)
```

为什么？

```text
a[0] += [4]
      │
      ▼
调用列表的 __iadd__()
      │
      ▼
内部列表修改为 [1, 2, 4]
      │
      ▼
尝试将结果赋值回 a[0]
      │
      ▼
元组不允许元素赋值
      │
      ▼
抛出 TypeError
```

这是一个很好的例子：**操作发生异常，并不意味着之前已经执行的副作用会自动撤销。**

这也与工程中的原子操作、事务回滚、Agent 工具执行失败后的状态对账有一定联系。

#### 第 7 题：默认参数共享

```python
def func(x, nums=[]):

    nums.append(x)

    return nums

a = func(1)
b = func(2)
c = func(3)

print(a)
print(b)
print(c)
```

答案：

```text
[1, 2, 3]
[1, 2, 3]
[1, 2, 3]
```

注意，不是分别输出 `[1]`、`[1, 2]`、`[1, 2, 3]`。

因为最后统一打印时，三个变量都引用同一个列表。

```text
a ──┐
    │
b ──┼──→ [1, 2, 3]
    │
c ──┘
```

#### 第 8 题：字典浅拷贝与合并

```python
a = {
    "model": "model-a",
    "tools": ["search"]
}

b = {
    **a,
    "model": "model-b"
}

b["tools"].append("calculator")

print(a)
print(b)
```

答案：

```python
{
    "model": "model-a",
    "tools": ["search", "calculator"]
}

{
    "model": "model-b",
    "tools": ["search", "calculator"]
}
```

字典解包不会自动进行深拷贝。

#### 第 9 题：深拷贝保留共享关系

```python
from copy import deepcopy

a = [1, 2]

b = [a, a]

c = deepcopy(b)

c[0].append(3)

print(a)
print(b)
print(c)
print(c[0] is c[1])
```

答案：

```text
[1, 2]
[[1, 2], [1, 2]]
[[1, 2, 3], [1, 2, 3]]
True
```

深拷贝隔离了原对象，但保留了复制后数据结构内部原有的共享关系。

#### 第 10 题：引用与循环变量

```python
a = [[1], [2], [3]]

for item in a:
    item.append(100)

print(a)
```

答案：

```text
[[1, 100], [2, 100], [3, 100]]
```

如果改成：

```python
a = [[1], [2], [3]]

for item in a:
    item = [100]

print(a)
```

答案：

```text
[[1], [2], [3]]
```

因为第二种写法只是重新绑定循环变量，并没有修改列表内部保存的引用。

---

### 7.16 本章面试八股汇总

#### Q1：Python 中变量和对象是什么关系？

Python 中变量是绑定到对象的名称。赋值操作建立或改变变量与对象之间的绑定关系，不会自动复制对象。多个变量可以引用同一个对象。

#### Q2：Python 是值传递还是引用传递？

Python 采用对象共享传递。函数形参获得实参对象的引用，但拥有独立的局部变量绑定。修改共享的可变对象会影响调用方，而重新绑定形参不会改变调用方变量的绑定。

#### Q3：浅拷贝和深拷贝有什么区别？

浅拷贝创建新的外层对象，但内部元素仍然引用原来的对象。深拷贝通常递归复制内部对象，并通过 memo 机制处理循环引用和重复引用。

#### Q4：Python 的内存管理机制是什么？

以 CPython 为例，主要包括引用计数、循环垃圾回收以及内存分配器管理。引用计数负责大部分对象生命周期管理，循环垃圾回收器负责处理无法通过引用计数单独解决的循环引用问题。

#### Q5：为什么有垃圾回收还会发生内存泄漏？

因为垃圾回收器不能判断一个仍然被引用的对象是否还有业务价值。如果全局容器、缓存、会话记录或回调长期持有无用对象，就可能导致内存持续增长。

#### Q6：为什么 Python 列表的 append 是摊销 O(1)？

因为 Python 列表采用动态数组实现，通过预分配额外容量减少扩容次数。虽然某次扩容可能需要 O(n)，但连续多次追加操作的平均成本为 O(1)。

#### Q7：为什么 list 不能作为字典的键？

因为 list 不可哈希。字典的键必须具有生命周期内稳定的哈希值，并且相等对象的哈希值必须相同。

#### Q8：为什么 tuple 不一定可以作为字典的键？

因为 tuple 的哈希计算依赖内部元素。如果其中包含 list、dict 等不可哈希对象，则整个 tuple 也不可哈希。

#### Q9：Python 中的 del 会立即释放内存吗？

不一定。`del` 可以删除名称绑定或容器元素。当对象不再被引用且满足回收条件时，才可能被释放。此外，对象释放也不代表内存立即归还操作系统。

#### Q10：如何解决多用户 Agent 会话之间的状态污染？

避免共享可变的运行时状态，禁止使用可变默认参数，为每次 Run 独立创建状态对象。对于嵌套配置，采用适当的复制策略或不可变配置设计，同时明确共享资源的生命周期和并发安全要求。

#### Q11：为什么不能全部使用深拷贝？

深拷贝会产生额外时间和内存开销，某些资源对象也无法直接深拷贝。应当根据业务需求，选择性地复制可变数据、共享不可变数据，并对基础设施资源实施独立管理。

#### Q12：Python 函数为什么可以存储在字典中？

因为 Python 中函数是一等对象，可以被赋值、存储在容器中、作为参数传递和作为返回值返回。这也是工具注册、回调机制、闭包和装饰器的语言基础。

---

### 7.17 独立编码练习

### 练习一：Agent 配置构造器

难度：★★

给定默认配置：

```python
DEFAULT_CONFIG = {
    "model": "model-a",
    "temperature": 0.7,
    "tools": ["search"],
    "memory": {
        "enabled": True,
        "max_messages": 20
    }
}
```

实现：

```python
def create_config(overrides):
    pass
```

要求返回一个独立配置，支持覆盖默认参数，修改新配置内部的列表或字典时，不影响默认配置。嵌套字典采用递归合并，列表采用整体替换。

测试：

```python
config = create_config({
    "temperature": 0.2,
    "memory": {
        "max_messages": 50
    }
})

config["tools"].append("calculator")

print(config)
print(DEFAULT_CONFIG)
```

预期新配置：

```python
{
    "model": "model-a",
    "temperature": 0.2,
    "tools": ["search", "calculator"],
    "memory": {
        "enabled": True,
        "max_messages": 50
    }
}
```

默认配置保持不变。

这道题考察深拷贝、字典合并、递归以及对象引用。

### 练习二：实现独立会话管理

难度：★★★

实现以下三个函数：

```python
sessions = {}

def create_session(session_id):
    pass

def add_message(session_id, role, content):
    pass

def get_messages(session_id):
    pass
```

要求每个 Session 拥有独立的历史消息；不同 Session 之间不能互相污染；重复创建已有 Session 不覆盖历史；`get_messages()` 返回的数据也不能被外部修改后污染内部 Session。

测试：

```python
create_session("A")
create_session("B")

add_message("A", "user", "你好")
add_message("B", "user", "介绍 Python")

messages = get_messages("A")

messages[0]["content"] = "修改内容"
messages.append({
    "role": "user",
    "content": "外部添加"
})

print(get_messages("A"))
print(get_messages("B"))
```

预期结果：

```python
[{"role": "user", "content": "你好"}]

[{"role": "user", "content": "介绍 Python"}]
```

注意：这里仅仅使用列表浅拷贝是不够的。

### 练习三：实现简易 Checkpoint

难度：★★★

编写一个状态快照管理器：

```python
checkpoints = {}

def save_checkpoint(run_id, step, state):
    pass

def load_checkpoint(run_id, step):
    pass
```

测试：

```python
state = {
    "messages": ["hello"],
    "step": 0
}

save_checkpoint("run-001", 0, state)

state["messages"].append("world")
state["step"] = 1

save_checkpoint("run-001", 1, state)

state["messages"].append("Python")
state["step"] = 2

save_checkpoint("run-001", 2, state)
```

预期：

```python
load_checkpoint("run-001", 0)

# {'messages': ['hello'], 'step': 0}
```

```python
load_checkpoint("run-001", 1)

# {'messages': ['hello', 'world'], 'step': 1}
```

```python
load_checkpoint("run-001", 2)

# {'messages': ['hello', 'world', 'Python'], 'step': 2}
```

还需要保证，从 Checkpoint 加载出的状态被修改时，不会污染已经保存的快照。

这就是一个最基础的内存版 Checkpoint 机制。后面可以进一步扩展为 JSON 持久化、数据库持久化和 Agent 任务恢复。

---

### 7.18 本章知识结构总结

```text
Python 对象与引用机制
│
├── 1. 对象基本属性
│   ├── Identity：id()
│   ├── Type：type()
│   └── Value：对象值
│
├── 2. 变量与引用
│   ├── 名称绑定
│   ├── 重新赋值
│   ├── 原地修改
│   └── is 与 ==
│
├── 3. 对象可变性
│   ├── 不可变对象
│   ├── 可变对象
│   └── += 与原地操作
│
├── 4. 函数参数传递
│   ├── 对象共享传递
│   ├── 修改共享对象
│   └── 重新绑定局部变量
│
├── 5. 对象复制
│   ├── 普通赋值
│   ├── 浅拷贝
│   ├── 深拷贝
│   └── memo 与循环引用
│
├── 6. 内存管理
│   ├── 引用计数
│   ├── 循环垃圾回收
│   ├── 分代思想
│   └── 内存泄漏
│
├── 7. 数据结构底层
│   ├── list 动态数组
│   ├── 动态扩容
│   ├── 摊销复杂度
│   └── 哈希机制
│
└── 8. Agent 工程应用
    ├── 工具函数注册
    ├── 配置隔离
    ├── 会话隔离
    ├── RunState 管理
    └── Checkpoint 快照
```

### 本章最需要记住的十句话

| 序号 | 核心知识 |
|--------|--------|
| 1 | Python 变量是绑定到对象的名称。 |
| 2 | 普通赋值不会复制对象。 |
| 3 | 重新绑定变量与修改对象是两种不同的操作。 |
| 4 | `is` 判断身份，`==` 判断相等性。 |
| 5 | 函数参数采用对象共享传递。 |
| 6 | 浅拷贝只复制外层容器，深拷贝通常递归复制内部可变对象。 |
| 7 | 可变默认参数可能在多次函数调用之间共享。 |
| 8 | CPython 使用引用计数和循环垃圾回收管理对象。 |
| 9 | 自动垃圾回收无法清理仍然被程序持有的无用对象。 |
| 10 | Agent 配置和运行时可变状态应当明确区分。 |

---

## 面向对象基础

你已经有 Java 基础，类、对象、封装这些通用概念不需要重新学习，主要掌握 Python 与 Java 的不同之处。

### 8.1 类与对象

```python
class Agent:

    def __init__(self, name, model):
        self.name = name
        self.model = model

    def run(self, prompt):
        return f"{self.name} 正在处理：{prompt}"

agent = Agent("助手", "model-a")

print(agent.name)
print(agent.run("什么是 RAG"))
```

对应的 Java 写法：

```java
public class Agent {

    private String name;
    private String model;

    public Agent(String name, String model) {
        this.name = name;
        this.model = model;
    }

    public String run(String prompt) {
        return name + " 正在处理：" + prompt;
    }
}
```

主要区别：

- Python 使用 `__init__` 初始化对象。
- Python 使用 `self` 表示当前实例，类似 Java 的 `this`。
- Python 不需要提前声明实例属性。
- Python 不需要使用 `new` 创建对象。
- Python 的实例方法需要显式声明 `self` 参数。

### 8.2 self 的本质

```python
class Agent:

    def run(self, prompt):
        print(prompt)

agent = Agent()

agent.run("hello")
```

上面的调用基本等价于：

```python
Agent.run(agent, "hello")
```

Python 自动将当前实例传递给实例方法的第一个参数。

```text
agent.run("hello")
           │
           ▼
Agent.run(agent, "hello")
            │       │
            ▼       ▼
           self   prompt
```

因此，`self` 并不是 Python 的关键字，而是约定俗成的参数名称。

理论上可以写成：

```python
class Agent:

    def run(obj, prompt):
        print(prompt)
```

但实际开发统一使用 `self`。

### 8.3 `__new__` 与 `__init__`

严格来说，`__init__` 并不负责创建对象，而是负责初始化已经创建的对象。

```text
Agent("assistant")
        │
        ▼
    __new__()
    创建对象
        │
        ▼
    __init__()
    初始化属性
        │
        ▼
    返回实例
```

```python
class Agent:

    def __new__(cls, name):
        print("创建对象")
        return super().__new__(cls)

    def __init__(self, name):
        print("初始化对象")
        self.name = name

agent = Agent("assistant")
```

输出：

```text
创建对象
初始化对象
```

日常开发中，绝大多数情况下只需要编写 `__init__`，不需要重写 `__new__`。

### 8.4 实例属性与类属性

```python
class Agent:

    version = "1.0"

    def __init__(self, name):
        self.name = name
        self.messages = []

a = Agent("Agent A")
b = Agent("Agent B")
```

其中：

```text
             Agent 类
        ┌─────────────────┐
        │ version = "1.0" │  类属性
        └────────┬────────┘
                 │
        ┌────────┴────────┐
        ▼                 ▼
    Agent A           Agent B
┌─────────────┐   ┌─────────────┐
│ name = A    │   │ name = B    │
│ messages=[] │   │ messages=[] │
└─────────────┘   └─────────────┘
    实例属性           实例属性
```

类属性定义在类中，实例属性通常通过 `self` 定义。

```python
print(a.version)  # 1.0
print(b.version)  # 1.0

Agent.version = "2.0"

print(a.version)  # 2.0
print(b.version)  # 2.0
```

如果通过实例赋值：

```python
a.version = "3.0"

print(a.version)      # 3.0
print(b.version)      # 2.0
print(Agent.version)  # 2.0
```

这里给 `a` 创建了一个同名实例属性，遮蔽了类属性。

#### 经典错误：共享类属性

```python
class Agent:

    messages = []

    def __init__(self, name):
        self.name = name

a = Agent("A")
b = Agent("B")

a.messages.append("hello")

print(b.messages)  # ['hello']
```

因为 `messages` 是类属性，两个实例访问的是同一个列表。

正确写法：

```python
class Agent:

    def __init__(self, name):
        self.name = name
        self.messages = []
```

Agent 会话、运行状态、历史消息等可变数据，通常应该作为独立的实例属性。

### 8.5 实例方法、类方法、静态方法

Python 有三种常见的类中方法。

```python
class Agent:

    version = "1.0"

    def __init__(self, name):
        self.name = name

    # 实例方法
    def run(self, prompt):
        return f"{self.name}: {prompt}"

    # 类方法
    @classmethod
    def get_version(cls):
        return cls.version

    # 静态方法
    @staticmethod
    def validate_prompt(prompt):
        return isinstance(prompt, str) and bool(prompt)
```

调用：

```python
agent = Agent("assistant")

agent.run("hello")

Agent.get_version()

Agent.validate_prompt("hello")
```

| 方法类型 | 第一个参数 | 自动获得实例 | 自动获得类 |
|--------|--------|--------|--------|
| 实例方法 | self | 是 | 可间接获取 |
| 类方法 | cls | 否 | 是 |
| 静态方法 | 无特殊参数 | 否 | 否 |

#### 类方法的常见应用：工厂方法

```python
class Agent:

    def __init__(self, name, model):
        self.name = name
        self.model = model

    @classmethod
    def from_config(cls, config):
        return cls(
            name=config["name"],
            model=config["model"]
        )
```

使用：

```python
config = {
    "name": "assistant",
    "model": "model-a"
}

agent = Agent.from_config(config)
```

`from_config()` 提供了另一种创建对象的方式。

#### 静态方法的常见应用：辅助工具

```python
class TokenUtils:

    @staticmethod
    def calculate_cost(tokens, price):
        return tokens * price / 1_000_000

cost = TokenUtils.calculate_cost(10000, 3)
```

如果一个函数不依赖对象状态，也不依赖类状态，可以使用静态方法，或者直接定义成普通模块函数。

### 8.6 封装与访问权限

Java 具有 `public`、`private`、`protected` 等访问修饰符。

Python 主要依赖命名约定。

```python
class Agent:

    def __init__(self):

        self.name = "assistant"

        self._internal_state = {}

        self.__api_key = "secret"
```

| 属性形式 | 含义 |
|--------|--------|
| `name` | 公共属性 |
| `_name` | 约定为内部使用 |
| `__name` | 触发名称改写 |
| `__name__` | 通常用于 Python 特殊协议 |

单下划线只是约定，外部仍然可以访问。

双下划线会触发 Name Mangling（名称改写）。

```python
agent = Agent()

print(agent.__api_key)
# AttributeError

print(agent._Agent__api_key)
# secret
```

因此，Python 的双下划线并不是真正意义上的安全访问控制，也不能用来保护敏感信息。

### 8.7 `@property` 属性管理

假设希望对模型温度参数进行校验。

```python
class Agent:

    def __init__(self, temperature):
        self.temperature = temperature

    @property
    def temperature(self):
        return self._temperature

    @temperature.setter
    def temperature(self, value):

        if not 0 <= value <= 2:
            raise ValueError("temperature 不合法")

        self._temperature = value
```

调用：

```python
agent = Agent(0.7)

print(agent.temperature)

agent.temperature = 0.5

agent.temperature = 10
# ValueError
```

虽然外部看起来是在读写普通属性，但实际上调用了方法。

```text
agent.temperature
        │
        ▼
@property 修饰的方法
        │
        ▼
返回 self._temperature
```

```text
agent.temperature = 0.5
        │
        ▼
@temperature.setter
        │
        ▼
校验参数并更新属性
```

类似 Java 中的 getter 和 setter，但是使用体验更接近普通属性。

### 8.8 `__dict__` 与 `__slots__`

普通 Python 实例通常通过字典保存实例属性。

```python
class Agent:

    def __init__(self, name):
        self.name = name
        self.step = 0

agent = Agent("assistant")

print(agent.__dict__)
```

输出：

```python
{
    "name": "assistant",
    "step": 0
}
```

Python 还可以动态添加属性：

```python
agent.model = "model-a"

print(agent.__dict__)
```

如果希望限制实例属性，可以使用 `__slots__`：

```python
class Agent:

    __slots__ = ("name", "step")

    def __init__(self, name):
        self.name = name
        self.step = 0
```

```python
agent = Agent("assistant")

agent.model = "model-a"
# AttributeError
```

`__slots__` 在合适的类结构下可以减少实例属性的存储开销，适合需要创建大量对象的场景。普通业务开发暂时了解即可。

---

## 面向对象进阶

### 9.1 继承

Python 使用括号表示继承关系。

```python
class BaseAgent:

    def __init__(self, name):
        self.name = name

    def run(self, prompt):
        print("执行任务")

class SearchAgent(BaseAgent):

    def search(self, query):
        return f"搜索结果：{query}"
```

```python
agent = SearchAgent("搜索助手")

agent.run("hello")

agent.search("Python")
```

结构：

```text
         BaseAgent
        ┌──────────┐
        │ name     │
        │ run()    │
        └────┬─────┘
             │ 继承
             ▼
        SearchAgent
        ┌──────────┐
        │ search() │
        └──────────┘
```

子类可以访问父类提供的属性和方法，也可以重写方法。

### 9.2 方法重写与 super

```python
class BaseAgent:

    def __init__(self, name):
        self.name = name

    def run(self, prompt):
        return "基础 Agent"

class SearchAgent(BaseAgent):

    def __init__(self, name, engine):

        super().__init__(name)

        self.engine = engine

    def run(self, prompt):
        return f"使用 {self.engine} 搜索 {prompt}"
```

调用：

```python
agent = SearchAgent("搜索助手", "Bing")

print(agent.run("Python"))
```

输出：

```text
使用 Bing 搜索 Python
```

`super()` 会按照方法解析顺序查找后续类的方法。在简单单继承中，可以理解为调用父类方法。

### 9.3 多态与鸭子类型

多态的概念与 Java 基本一致。

```python
class SearchTool:

    def execute(self, query):
        return f"搜索：{query}"

class KnowledgeTool:

    def execute(self, query):
        return f"知识库检索：{query}"

def run_tool(tool, query):
    return tool.execute(query)
```

调用：

```python
run_tool(SearchTool(), "Python")

run_tool(KnowledgeTool(), "Python")
```

注意，这两个类没有继承共同的父类，也没有显式实现接口，但仍然可以作为 `run_tool()` 的参数。

这就是 Python 的鸭子类型（Duck Typing）。

**Python 更关注对象是否具有需要的行为，而不是对象必须属于什么类型。**

```text
                run_tool()
                    │
              tool.execute()
                    │
         ┌──────────┴──────────┐
         ▼                     ▼
    SearchTool           KnowledgeTool
     execute()              execute()
```

只要对象提供符合要求的 `execute()` 方法，函数就可以调用它。

这也是 Python 框架灵活性较高的原因之一。

### 9.4 抽象类 ABC

虽然鸭子类型非常灵活，但在大型工程中，我们往往希望显式定义统一的接口规范。

Python 提供 `abc` 模块实现抽象类。

```python
from abc import ABC, abstractmethod

class BaseTool(ABC):

    @abstractmethod
    def execute(self, query):
        pass
```

具体实现：

```python
class SearchTool(BaseTool):

    def execute(self, query):
        return f"搜索结果：{query}"

class KnowledgeTool(BaseTool):

    def execute(self, query):
        return f"知识库结果：{query}"
```

如果子类没有实现抽象方法：

```python
class InvalidTool(BaseTool):
    pass

tool = InvalidTool()
# TypeError
```

抽象类可以约束子类必须实现某些方法，否则不能实例化。

Agent 工程中典型的抽象接口：

```text
BaseModelProvider
├── OpenAIProvider
├── DeepSeekProvider
└── LocalModelProvider

BaseTool
├── SearchTool
├── CalculatorTool
└── MCPTool

BaseMemory
├── InMemoryStorage
├── RedisMemory
└── PostgreSQLMemory
```

例如模型适配器统一提供 `invoke()` 方法，上层 Agent 就不需要关注具体模型供应商。

### 9.5 多继承与 MRO

Python 支持多继承，而 Java 不允许一个类同时继承多个类。

```python
class A:

    def run(self):
        print("A")

class B:

    def run(self):
        print("B")

class C(A, B):
    pass

C().run()  # A
```

如果多个父类中存在同名方法，Python 根据 MRO（Method Resolution Order，方法解析顺序）进行查找。

```python
print(C.__mro__)
```

简化结果：

```text
C → A → B → object
```

常见的菱形继承：

```text
          A
         / \
        B   C
         \ /
          D
```

Python 使用 C3 线性化算法确定 MRO，保证合理的继承顺序。

现阶段不需要手算 C3 算法，只需要知道：

```python
ClassName.mro()
```

可以查看方法查找顺序，并且 `super()` 并不是简单地指向某个固定父类，而是沿 MRO 查找。

### 9.6 继承与组合

这是工程设计中非常重要的概念。

继承表达的是 **is-a（是什么）** 关系。

```python
class SearchAgent(BaseAgent):
    pass
```

搜索 Agent 是一种 Agent。

组合表达的是 **has-a（拥有什么）** 关系。

```python
class Agent:

    def __init__(self, model, memory, tools):

        self.model = model

        self.memory = memory

        self.tools = tools
```

Agent 拥有模型、记忆和工具，而不是继承它们。

```text
Agent
│
├── ModelProvider
│   └── DeepSeekProvider
│
├── Memory
│   └── RedisMemory
│
└── ToolRegistry
    ├── SearchTool
    └── CalculatorTool
```

实际 Agent 工程通常优先使用组合来构建可替换的模块。

```python
agent_a = Agent(
    model=openai_provider,
    memory=redis_memory,
    tools=tool_registry
)

agent_b = Agent(
    model=deepseek_provider,
    memory=local_memory,
    tools=tool_registry
)
```

通过更换组件，就可以构造不同的 Agent。

这也涉及一个常见工程概念：**依赖注入（Dependency Injection）。**

Agent 不在内部写死具体依赖，而是由外部传入所需要的模型、存储和工具对象，从而降低模块之间的耦合。

### 9.7 魔术方法

魔术方法是以双下划线开头和结尾的方法，Python 在特定操作中自动调用它们。

例如：

```python
len(obj)
```

对于支持长度协议的对象，Python 会调用相应的 `__len__()`。

常见魔术方法：

| 魔术方法 | 对应操作 |
|--------|--------|
| `__init__` | 初始化实例 |
| `__new__` | 创建实例 |
| `__str__` | `str(obj)`、通常用于 print |
| `__repr__` | `repr(obj)`、调试表示 |
| `__len__` | `len(obj)` |
| `__getitem__` | `obj[key]` |
| `__setitem__` | `obj[key] = value` |
| `__contains__` | `x in obj` |
| `__call__` | `obj()` |
| `__eq__` | `obj == other` |
| `__add__` | `obj + other` |
| `__iadd__` | `obj += other` |
| `__iter__` | `iter(obj)` |
| `__next__` | `next(obj)` |
| `__enter__` | 进入 with 上下文 |
| `__exit__` | 退出 with 上下文 |

#### 示例一：`__str__` 与 `__repr__`

```python
class Agent:

    def __init__(self, name):
        self.name = name

    def __str__(self):
        return f"Agent：{self.name}"

    def __repr__(self):
        return f"Agent(name={self.name!r})"
```

```python
agent = Agent("assistant")

print(str(agent))
# Agent：assistant

print(repr(agent))
# Agent(name='assistant')
```

`__str__` 通常面向用户，`__repr__` 通常面向开发者和调试。

#### 示例二：`__call__`

让普通对象可以像函数一样被调用。

```python
class Calculator:

    def __call__(self, a, b):
        return a + b

calculator = Calculator()

print(calculator(10, 20))
```

输出：

```text
30
```

可以近似理解为：

```python
calculator.__call__(10, 20)
```

Agent 工具完全可以设计成可调用对象。

```python
class SearchTool:

    def __init__(self, engine):
        self.engine = engine

    def __call__(self, query):
        return f"{self.engine}: {query}"

search = SearchTool("Bing")

search("Python")
```

与普通函数相比，可调用对象还可以保存内部配置和运行状态。

#### 示例三：自定义工具注册表

```python
class ToolRegistry:

    def __init__(self):
        self.tools = {}

    def register(self, name, tool):
        self.tools[name] = tool

    def __len__(self):
        return len(self.tools)

    def __getitem__(self, name):
        return self.tools[name]

    def __contains__(self, name):
        return name in self.tools
```

使用：

```python
registry = ToolRegistry()

registry.register("add", lambda a, b: a + b)

print(len(registry))        # 1

print("add" in registry)    # True

print(registry["add"](1, 2))  # 3
```

通过魔术方法，可以让自定义类具备类似 Python 原生数据结构的使用体验。

### 9.8 上下文管理器

你经常会看到：

```python
with open("data.txt", "r") as f:
    content = f.read()
```

`with` 用于管理资源的获取和释放，即使代码块发生异常，也会进入相应的退出处理流程。

自定义上下文管理器：

```python
class Resource:

    def __enter__(self):
        print("获取资源")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        print("释放资源")
```

使用：

```python
with Resource() as resource:
    print("使用资源")
```

输出：

```text
获取资源
使用资源
释放资源
```

执行流程：

```text
with Resource() as resource:
              │
              ▼
         __enter__()
              │
              ▼
         执行代码块
              │
       正常结束或异常
              │
              ▼
          __exit__()
```

如果 `__enter__()` 成功完成，即使代码块抛出异常，`__exit__()` 也会被调用。其返回值还可以决定是否抑制异常。

Agent 后端常用于 HTTP 客户端、数据库连接、文件读写、数据库事务等资源管理。

---

## 迭代器与生成器

这一章非常重要，因为 Python 的数据遍历、RAG 文档处理和大模型流式输出，都与迭代器和生成器密切相关。

### 10.1 可迭代对象 Iterable

能够被 `for` 循环遍历的对象，可以称为可迭代对象。

```python
for x in [1, 2, 3]:
    print(x)

for x in "hello":
    print(x)

for x in {"a": 1, "b": 2}:
    print(x)
```

常见可迭代对象包括：

```text
list
tuple
dict
set
str
range
文件对象
生成器
```

可以使用 `iter()` 获取迭代器：

```python
nums = [10, 20, 30]

it = iter(nums)
```

### 10.2 迭代器 Iterator

迭代器是一种能够逐个提供元素，并记录当前迭代状态的对象。

```python
nums = [10, 20, 30]

it = iter(nums)

print(next(it))  # 10
print(next(it))  # 20
print(next(it))  # 30
print(next(it))  # StopIteration
```

内部逻辑：

```text
列表：[10, 20, 30]

第一次 next()
       ↑
      10

第二次 next()
           ↑
          20

第三次 next()
               ↑
              30

第四次 next()
               ↓
         StopIteration
```

#### for 循环的本质

```python
for x in nums:
    print(x)
```

可以近似理解为：

```python
it = iter(nums)

while True:

    try:
        x = next(it)

    except StopIteration:
        break

    print(x)
```

也就是说：

```text
可迭代对象
     │
     │ iter()
     ▼
  迭代器
     │
     │ next()
     ▼
逐个获取元素
     │
     ▼
StopIteration
```

### 10.3 Iterable 与 Iterator 的区别

| 特点 | Iterable | Iterator |
|--------|--------|--------|
| 可以使用 for 遍历 | 是 | 是 |
| 可以使用 iter() | 是 | 是 |
| 可以直接使用 next() | 不一定 | 是 |
| 保存当前迭代位置 | 不一定 | 是 |
| 是否一定可以重新遍历 | 否 | 通常不可重置 |

例如：

```python
nums = [1, 2, 3]

next(nums)
# TypeError
```

列表是可迭代对象，但不是迭代器。

```python
it = iter(nums)

next(it)  # 1
```

迭代器本身也是可迭代对象。

```python
print(iter(it) is it)  # True
```

因此关系为：

```text
Iterable 可迭代对象
│
├── list、dict、str 等
│
└── Iterator 迭代器
    │
    ├── list_iterator
    ├── map、filter、zip
    │
    └── Generator 生成器
```

所有迭代器都是可迭代对象，但不是所有可迭代对象都是迭代器。

### 10.4 自定义迭代器

如果要自己实现一个迭代器，需要实现 `__iter__` 和 `__next__`。

```python
class Counter:

    def __init__(self, limit):
        self.current = 0
        self.limit = limit

    def __iter__(self):
        return self

    def __next__(self):

        if self.current >= self.limit:
            raise StopIteration

        result = self.current

        self.current += 1

        return result
```

使用：

```python
for num in Counter(3):
    print(num)
```

输出：

```text
0
1
2
```

不过，大多数情况下不需要手动编写完整的迭代器类，因为 Python 提供了更加简单的生成器。

### 10.5 生成器 Generator

使用 `yield` 可以定义生成器函数。

```python
def counter():

    yield 1

    yield 2

    yield 3
```

调用：

```python
g = counter()

print(next(g))  # 1
print(next(g))  # 2
print(next(g))  # 3
```

生成器是一种特殊的迭代器，它能够在产生一个值之后暂停执行，并在下一次调用时继续执行。

```python
def generate():

    print("开始")

    yield 1

    print("继续")

    yield 2

    print("结束")
```

```python
g = generate()
```

此时函数体还没有开始执行。

```python
next(g)
```

输出：

```text
开始
```

返回 `1`。

再次执行：

```python
next(g)
```

输出：

```text
继续
```

返回 `2`。

第三次执行：

```python
next(g)
```

输出 `结束`，随后抛出 `StopIteration`。

执行过程：

```text
调用 generate()
       │
       ▼
创建生成器对象
       │
       │ next()
       ▼
print("开始")
yield 1 ───────→ 返回 1，暂停
       │
       │ next()
       ▼
print("继续")
yield 2 ───────→ 返回 2，暂停
       │
       │ next()
       ▼
print("结束")
       │
       ▼
StopIteration
```

### 10.6 yield 与 return 的区别

```python
def normal():
    return 1
```

```python
def generator():
    yield 1
    yield 2
```

| 对比 | return | yield |
|--------|--------|--------|
| 返回结果 | 是 | 是 |
| 是否结束当前函数执行 | 是 | 暂停执行 |
| 是否保留局部状态 | 通常不保留执行现场 | 是 |
| 能否继续产生结果 | 否 | 是 |
| 调用函数得到 | 返回值 | 生成器对象（函数包含 yield 时） |

生成器也可以使用 `return`，表示生成过程结束。

### 10.7 惰性求值

普通列表：

```python
nums = [x * x for x in range(1_000_000)]
```

一次性创建全部结果。

生成器表达式：

```python
nums = (x * x for x in range(1_000_000))
```

在需要时才逐个计算结果。

```text
列表：

生成全部结果
     │
     ▼
[0, 1, 4, 9, 16, ...]
     │
     ▼
逐个使用

生成器：

请求第一个 → 计算 0
请求第二个 → 计算 1
请求第三个 → 计算 4
请求第四个 → 计算 9
```

生成器通常可以减少中间结果的内存占用，但如果最终将所有结果重新转成列表，仍然需要为完整结果分配内存。

另外，生成器通常只能消费一次。

```python
g = (x for x in range(3))

print(list(g))  # [0, 1, 2]

print(list(g))  # []
```

### 10.8 yield from

`yield from` 可以将另一个可迭代对象中的元素依次产生出来。

```python
def generate():

    yield from [1, 2, 3]

    yield from [4, 5, 6]
```

```python
print(list(generate()))
```

输出：

```python
[1, 2, 3, 4, 5, 6]
```

简单场景下相当于：

```python
def generate():

    for x in [1, 2, 3]:
        yield x

    for x in [4, 5, 6]:
        yield x
```

在多个数据流组合、递归遍历中比较有用。

### 10.9 Agent 应用：大模型流式输出

普通输出需要等待整个结果生成完毕：

```python
def generate_response():

    return "你好，我是你的 AI 助手"
```

生成器可以逐步返回内容：

```python
def stream_response():

    tokens = [
        "你好",
        "，",
        "我是",
        "你的",
        "AI助手"
    ]

    for token in tokens:

        yield token
```

```python
for token in stream_response():

    print(token, end="", flush=True)
```

真实的流式接口通常类似：

```python
def stream_agent(prompt):

    for chunk in model.stream(prompt):

        yield chunk
```

```text
LLM API
   │
   │ 持续返回 Chunk
   ▼
Python Generator
   │
   │ yield chunk
   ▼
FastAPI StreamingResponse
   │
   │ HTTP Streaming / SSE
   ▼
前端逐步显示
```

生成器本身不是异步编程，也不自动创造网络流式传输能力，但可以作为流式处理的重要基础。

第四阶段我们还会学习 `async for` 和异步生成器。

---

## 闭包与装饰器

这一章是理解 Python 框架源码的关键。

例如 LangChain 的 `@tool`、FastAPI 的 `@app.get()`、类方法的 `@classmethod`，都涉及装饰器。

### 11.1 函数是一等对象

Python 的函数可以像其他对象一样被操作。

```python
def add(a, b):
    return a + b

func = add

print(func(1, 2))  # 3
```

可以作为参数：

```python
def execute(func, a, b):
    return func(a, b)

execute(add, 1, 2)
```

可以存储在字典中：

```python
tools = {
    "add": add
}
```

还可以作为返回值：

```python
def get_function():

    def hello():
        print("hello")

    return hello

func = get_function()

func()
```

函数能够作为参数或者返回值的函数，通常称为高阶函数。

### 11.2 闭包 Closure

闭包可以简单理解为：**一个函数记住了它定义时所引用的外层函数变量，即使外层函数已经执行结束。**

```python
def outer(x):

    def inner(y):

        return x + y

    return inner
```

调用：

```python
add10 = outer(10)

print(add10(5))   # 15

print(add10(20))  # 30
```

执行过程：

```text
outer(10)
    │
    ├── x = 10
    │
    └── 创建 inner 函数
              │
              │ 引用外层变量 x
              ▼
         返回 inner
              │
              ▼
       add10 函数对象
       ┌─────────────┐
       │ 函数逻辑     │
       │ 保留 x 的引用│
       └─────────────┘
```

虽然 `outer()` 已经执行结束，但内部函数仍然能够访问 `x`。

再次创建一个闭包：

```python
add10 = outer(10)
add20 = outer(20)

print(add10(5))  # 15
print(add20(5))  # 25
```

它们拥有不同的闭包环境。

### 11.3 nonlocal

如果想修改外层函数中的变量绑定，需要使用 `nonlocal`。

```python
def create_counter():

    count = 0

    def increment():

        nonlocal count

        count += 1

        return count

    return increment
```

```python
counter = create_counter()

print(counter())  # 1
print(counter())  # 2
print(counter())  # 3
```

对比：

| 关键字 | 作用 |
|--------|--------|
| `global` | 修改模块全局变量绑定 |
| `nonlocal` | 修改外层函数变量绑定 |
| 无关键字 | 函数中的普通赋值通常创建或修改局部变量 |

闭包可以实现具有内部状态的函数。

```python
def create_token_counter():

    total = 0

    def add_tokens(tokens):

        nonlocal total

        total += tokens

        return total

    return add_tokens
```

```python
counter = create_token_counter()

counter(100)  # 100
counter(200)  # 300
counter(300)  # 600
```

### 11.4 闭包的延迟绑定问题

观察下面的代码：

```python
funcs = []

for i in range(3):

    funcs.append(lambda: i)

print([f() for f in funcs])
```

结果不是 `[0, 1, 2]`，而是：

```python
[2, 2, 2]
```

因为函数调用时才查找 `i` 的值，而不是在定义 lambda 时立即保存当时的值。

解决方法：

```python
funcs = []

for i in range(3):

    funcs.append(lambda i=i: i)

print([f() for f in funcs])
```

输出：

```python
[0, 1, 2]
```

这里利用了默认参数在函数定义时求值的特性。

这个问题在循环创建回调函数、动态注册工具时比较容易出现。

### 11.5 装饰器 Decorator

装饰器用于包装或者替换函数，在不直接修改原函数代码的情况下扩展其行为。

假设原始函数为：

```python
def search(query):

    return f"搜索结果：{query}"
```

现在希望每次调用函数时打印日志。

可以定义一个包装函数：

```python
def log(func):

    def wrapper(query):

        print("开始执行")

        result = func(query)

        print("执行结束")

        return result

    return wrapper
```

然后：

```python
search = log(search)

search("Python")
```

输出：

```text
开始执行
执行结束
```

装饰器语法：

```python
@log
def search(query):

    return f"搜索结果：{query}"
```

**`@log` 本质上就是下面这种赋值操作的语法糖：**

```python
search = log(search)
```

过程如下：

```text
原始 search 函数
        │
        ▼
    log(search)
        │
        ▼
创建 wrapper 函数
        │
        ▼
search 重新绑定到 wrapper
        │
        ▼
调用 search("Python")
        │
        ├── 前置逻辑：打印日志
        ├── 执行原始 search
        └── 后置逻辑：打印日志
```

装饰器最重要的知识基础是函数对象、高阶函数和闭包。

### 11.6 通用装饰器

刚才的装饰器只能包装具有一个参数的函数。

为了支持任意参数，可以使用 `*args` 和 `**kwargs`。

```python
def log(func):

    def wrapper(*args, **kwargs):

        print(f"调用函数：{func.__name__}")

        result = func(*args, **kwargs)

        return result

    return wrapper
```

使用：

```python
@log
def add(a, b):
    return a + b

@log
def search(query, limit=5):
    return query, limit
```

两个函数都可以使用同一个装饰器。

### 11.7 functools.wraps

装饰器会产生一个问题：被包装后的函数实际上已经变成了 `wrapper`。

```python
print(add.__name__)
```

可能输出：

```text
wrapper
```

原函数的一些元数据信息无法直接保留。

因此通常使用 `functools.wraps`：

```python
from functools import wraps

def log(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        print(f"调用：{func.__name__}")

        return func(*args, **kwargs)

    return wrapper
```

此时：

```python
print(add.__name__)  # add
```

`wraps` 可以保留原函数的名称、文档字符串、类型注解等元数据，并设置 `__wrapped__`。

这对于 FastAPI、Agent 工具注册和函数签名检查非常重要。

### 11.8 带参数的装饰器

有时装饰器本身也需要参数。

例如：

```python
@repeat(3)
def hello():
    print("hello")
```

实现：

```python
from functools import wraps

def repeat(times):

    def decorator(func):

        @wraps(func)
        def wrapper(*args, **kwargs):

            result = None

            for _ in range(times):

                result = func(*args, **kwargs)

            return result

        return wrapper

    return decorator
```

调用：

```python
@repeat(3)
def hello():
    print("hello")

hello()
```

输出：

```text
hello
hello
hello
```

它包含三层函数：

```text
repeat(times)
│
│ 接收装饰器配置
│
└── decorator(func)
    │
    │ 接收原始函数
    │
    └── wrapper(*args, **kwargs)
        │
        │ 接收真正的调用参数
        │
        └── 执行原始函数
```

等价于：

```python
hello = repeat(3)(hello)
```

理解这个过程之后，下面这些框架写法就容易理解了：

```python
@app.get("/agents")

@retry(stop=3)

@tool("search")
```

### 11.9 多个装饰器的执行顺序

```python
@decorator_a
@decorator_b
def func():
    pass
```

等价于：

```python
func = decorator_a(decorator_b(func))
```

假设两个装饰器都包含前置和后置逻辑，执行顺序为：

```text
decorator_a 前置
    │
    ▼
decorator_b 前置
    │
    ▼
原始函数
    │
    ▼
decorator_b 后置
    │
    ▼
decorator_a 后置
```

可以理解为一层一层包装。

### 11.10 Agent 应用：手写 \@tool 装饰器

下面实现一个非常简单的工具注册机制。

```python
TOOLS = {}

def tool(func):

    TOOLS[func.__name__] = func

    return func
```

使用：

```python
@tool
def add(a: int, b: int) -> int:

    """计算两个整数之和"""

    return a + b

@tool
def search(query: str) -> str:

    """搜索相关信息"""

    return f"搜索结果：{query}"
```

此时：

```python
print(TOOLS.keys())
```

输出：

```text
dict_keys(['add', 'search'])
```

执行工具：

```python
def execute_tool(name, arguments):

    func = TOOLS[name]

    return func(**arguments)
```

```python
execute_tool("add", {"a": 10, "b": 20})
```

返回：

```text
30
```

整个过程：

```text
@tool
def add(...):
        │
        ▼
函数定义完成
        │
        ▼
调用 tool(add)
        │
        ▼
将 add 注册进 TOOLS
        │
        ▼
LLM 选择工具 add
        │
        ▼
TOOLS["add"](**arguments)
        │
        ▼
执行并返回结果
```

真实的 LangChain `@tool` 还涉及函数签名解析、参数 Schema、工具描述、输入校验等功能。

另外可以利用 Python 的 `inspect` 模块读取函数签名。

```python
import inspect

print(inspect.signature(add))
print(add.__doc__)
print(add.__annotations__)
```

输出：

```text
(a: int, b: int) -> int

计算两个整数之和

{'a': <class 'int'>,
 'b': <class 'int'>,
 'return': <class 'int'>}
```

这就引出了下一章：类型注解与数据建模。

---

## 类型注解与数据建模

Python 虽然是动态类型语言，但现代 Python 工程大量使用类型注解。

尤其是 FastAPI、Pydantic、LangGraph 等框架，都依赖类型信息来提高代码可维护性，或者进一步实现数据校验和 Schema 生成。

### 12.1 基础类型注解 Type Hint

变量：

```python
name: str = "assistant"

step: int = 0

temperature: float = 0.7

finished: bool = False
```

函数：

```python
def add(a: int, b: int) -> int:

    return a + b
```

容器：

```python
names: list[str] = ["A", "B"]

scores: dict[str, float] = {
    "A": 0.9,
    "B": 0.8
}

point: tuple[int, int] = (10, 20)

tools: set[str] = {"search", "calculator"}
```

注意：Python 的类型注解本身通常不强制运行时类型检查。

```python
def add(a: int, b: int) -> int:

    return a + b

print(add("hello", "world"))
```

仍然可以输出：

```text
helloworld
```

类型注解主要用于 IDE 提示、静态类型检查、代码阅读，以及为框架提供类型信息。

### 12.2 Union 与 Optional

#### Union：允许多种类型

传统写法：

```python
from typing import Union

def process(value: Union[int, str]):

    print(value)
```

Python 3.10 及以上可以使用：

```python
def process(value: int | str):

    print(value)
```

#### Optional：允许 None

```python
from typing import Optional

def get_model(name: Optional[str]):

    print(name)
```

等价于：

```python
def get_model(name: str | None):

    print(name)
```

注意，Optional 并不表示这个参数可以省略。

```python
def get_model(name: str | None):
    pass
```

调用时仍然必须传入参数。

如果希望允许省略：

```python
def get_model(name: str | None = None):
    pass
```

### 12.3 Any 与 object

```python
from typing import Any

def process(value: Any):

    return value
```

`Any` 表示静态类型检查器基本不限制该值的类型及其操作。

而 `object` 表示任意 Python 对象，但类型检查器通常只允许使用所有对象共有的操作。

```python
def process(value: object):

    if isinstance(value, str):

        return value.upper()
```

| 类型 | 含义 |
|--------|--------|
| `Any` | 放宽静态类型检查 |
| `object` | 任意对象，但仍进行类型约束 |
| `str \\| int` | 明确限制为若干类型 |
| `str \\| None` | 字符串或空值 |

真实项目中不要为了方便而到处使用 `Any`，否则会降低类型注解的价值。

### 12.4 Literal

Literal 用来限制一个值可以取哪些具体值。

```python
from typing import Literal

def send_message(
    role: Literal["system", "user", "assistant"],
    content: str
):

    print(role, content)
```

使用：

```python
send_message("user", "hello")
```

下面的调用会被合适的静态类型检查工具发现：

```python
send_message("admin", "hello")
```

`Literal` 本身不负责运行时校验。

Agent 状态定义中经常使用：

```python
Status = Literal[
    "pending",
    "running",
    "success",
    "failed"
]
```

```python
def update_status(status: Status):
    pass
```

### 12.5 TypedDict

普通字典的问题是，它的字段结构不够明确。

```python
state = {
    "messages": [],
    "step": 0,
    "finished": False
}
```

如果其他开发者需要使用这个状态，不一定知道有哪些字段。

可以通过 `TypedDict` 定义字典结构：

```python
from typing import TypedDict

class AgentState(TypedDict):

    messages: list[str]

    step: int

    finished: bool
```

使用：

```python
state: AgentState = {
    "messages": ["hello"],
    "step": 0,
    "finished": False
}
```

```python
def update_state(state: AgentState) -> AgentState:

    return {
        **state,
        "step": state["step"] + 1
    }
```

结构：

```text
AgentState
┌───────────────────────┐
│ messages : list[str]  │
│ step     : int        │
│ finished : bool       │
└───────────────────────┘
          │
          ▼
运行时仍然是普通 dict
```

LangGraph 中非常常见：

```python
from typing import TypedDict

class State(TypedDict):

    messages: list

    current_step: int

    tool_result: str
```

TypedDict 主要提供静态类型约束，不会自动验证运行时字典内容。

#### 可选字段

```python
from typing import TypedDict, NotRequired

class AgentState(TypedDict):

    step: int

    error: NotRequired[str]
```

这样 `error` 字段可以不存在。

注意：

```python
error: str | None
```

表示字段值允许为 None。

```python
error: NotRequired[str]
```

表示字段本身允许不存在。

两者并不相同。

### 12.6 Callable

Callable 用于表示可调用对象的类型。

```python
from typing import Callable

def execute(
    func: Callable[[int, int], int],
    a: int,
    b: int
) -> int:

    return func(a, b)
```

其中：

```python
Callable[[int, int], int]
```

表示接收两个整数参数、返回整数的可调用对象。

```text
Callable[[int, int], int]
          └──────┘   │
               │     └── 返回值类型
               └──────── 参数类型
```

如果不限制具体参数签名：

```python
from typing import Any, Callable

Tool = Callable[..., Any]
```

工具注册表可以写成：

```python
tools: dict[str, Tool] = {}
```

### 12.7 泛型 Generic

你已经有 Java 基础，泛型概念应该比较熟悉。

Java：

```java
List<String>
List<Integer>
```

Python：

```python
list[str]

list[int]
```

如果想定义自己的泛型类：

```python
from typing import TypeVar, Generic

T = TypeVar("T")

class Result(Generic[T]):

    def __init__(self, data: T):
        self.data = data

    def get_data(self) -> T:
        return self.data
```

使用：

```python
result_a = Result[str]("hello")

result_b = Result
```

静态类型检查器能够推导：

```python
result_a.get_data()  # str

result_b.get_data()  # int
```

泛型还可以用于函数：

```python
from typing import TypeVar

T = TypeVar("T")

def first(items: list[T]) -> T:

    return items[0]
```

```python
first([1, 2, 3])          # int

first(["a", "b", "c"])    # str
```

`T` 表示输入与输出之间存在类型关联，而不只是任意类型。

Python 3.12 及以上也支持更简洁的泛型语法：

```python
def first[T](items: list[T]) -> T:

    return items[0]
```

Agent 工程中可以使用泛型统一 API 响应、工具执行结果、分页结果等数据结构。

### 12.8 Protocol 协议

Protocol 是 Python 实现结构化类型约束的重要工具，与前面讲的鸭子类型密切相关。

```python
from typing import Protocol

class ModelProvider(Protocol):

    def invoke(self, prompt: str) -> str:
        ...
```

实现：

```python
class DeepSeekProvider:

    def invoke(self, prompt: str) -> str:

        return f"DeepSeek: {prompt}"

class OpenAIProvider:

    def invoke(self, prompt: str) -> str:

        return f"OpenAI: {prompt}"
```

虽然两个类都没有显式继承 `ModelProvider`，但是它们都具有符合要求的 `invoke()` 方法。

因此：

```python
def run_agent(
    model: ModelProvider,
    prompt: str
) -> str:

    return model.invoke(prompt)
```

```python
run_agent(DeepSeekProvider(), "hello")

run_agent(OpenAIProvider(), "hello")
```

两者都符合结构化类型要求。

#### Protocol 与 ABC 的区别

| 对比 | ABC | Protocol |
|--------|--------|--------|
| 类型设计 | 主要基于名义继承 | 基于对象结构 |
| 通常是否需要显式继承 | 是 | 否 |
| 主要用途 | 抽象基类、统一实现约束 | 静态接口约束 |
| 缺少必要方法 | 抽象子类无法正常实例化 | 静态类型检查可发现 |
| 是否适合第三方对象适配 | 可以，但通常需要适配 | 非常灵活 |

可以这样记忆：

```text
ABC：
你是否继承了这个接口规范？

Protocol：
你是否具备这个接口要求的行为？
```

对于 Agent 中的模型供应商、工具接口、存储组件等模块，两种方式都很常见。

### 12.9 dataclass 数据类

如果一个类主要用于存储数据，普通写法可能比较繁琐。

```python
class Message:

    def __init__(self, role, content):

        self.role = role

        self.content = content
```

使用 `dataclass`：

```python
from dataclasses import dataclass

@dataclass
class Message:

    role: str

    content: str
```

调用：

```python
msg = Message(
    role="user",
    content="hello"
)

print(msg)
```

输出：

```text
Message(role='user', content='hello')
```

`dataclass` 默认会根据字段定义生成常见方法，例如：

```text
__init__()
__repr__()
__eq__()
```

因此特别适合定义数据对象。

#### 默认值

```python
@dataclass
class AgentConfig:

    name: str

    model: str = "model-a"

    temperature: float = 0.7

    max_steps: int = 10
```

#### 可变默认值

下面的写法不正确：

```python
@dataclass
class AgentState:

    messages: list[str] = []
```

应该使用 `default_factory`：

```python
from dataclasses import dataclass, field

@dataclass
class AgentState:

    messages: list[str] = field(
        default_factory=list
    )

    step: int = 0
```

这样每次创建实例都会创建独立列表。

```python
a = AgentState()
b = AgentState()

a.messages.append("hello")

print(b.messages)  # []
```

#### 不可变数据类

```python
@dataclass(frozen=True)
class AgentConfig:

    model: str

    temperature: float
```

```python
config = AgentConfig("model-a", 0.7)

config.temperature = 0.5
# FrozenInstanceError
```

这适合用于 AgentVersion 等需要避免意外修改的配置对象。

不过，`frozen=True` 并不会递归冻结内部对象。

```python
@dataclass(frozen=True)
class Config:

    tools: list[str]
```

内部列表仍然可以执行 `append()`。

如果希望工具列表也不可变，可以使用元组：

```python
@dataclass(frozen=True)
class Config:

    tools: tuple[str, ...]
```

#### 转换为字典

```python
from dataclasses import asdict

msg = Message("user", "hello")

print(asdict(msg))
```

输出：

```python
{
    "role": "user",
    "content": "hello"
}
```

### 12.10 Pydantic 简介

dataclass 解决的是数据类定义繁琐的问题，而 Pydantic 主要用于数据建模与运行时校验。

```python
from pydantic import BaseModel, Field

class AgentConfig(BaseModel):

    model: str

    temperature: float = Field(
        default=0.7,
        ge=0,
        le=2
    )

    max_steps: int = Field(
        default=10,
        gt=0
    )
```

合法配置：

```python
config = AgentConfig(
    model="model-a",
    temperature=0.5
)
```

非法配置：

```python
config = AgentConfig(
    model="model-a",
    temperature=10
)
```

会产生 `ValidationError`。

Pydantic v2 还支持：

```python
config.model_dump()
```

转换成字典。

```python
config.model_dump_json()
```

转换成 JSON 字符串。

```python
AgentConfig.model_json_schema()
```

生成 JSON Schema。

Pydantic 可以作为外部输入与内部程序之间的校验层：

```text
LLM 输出 / HTTP 请求 / JSON
              │
              ▼
       Pydantic Model
              │
        参数类型与约束校验
              │
      ┌───────┴───────┐
      ▼               ▼
    合法             非法
      │               │
      ▼               ▼
 执行业务逻辑   ValidationError
```

完整的 Pydantic 使用方法会在第五阶段讲解。

### 12.11 dict、TypedDict、dataclass、Pydantic 对比

这四种数据结构在 Agent 项目中都非常常见。

| 特性 | dict | TypedDict | dataclass | Pydantic |
|--------|--------|--------|--------|--------|
| 字段结构定义 | 无固定要求 | 有 | 有 | 有 |
| 静态类型提示 | 可以 | 支持 | 支持 | 支持 |
| 自动运行时校验 | 否 | 否 | 默认否 | 是 |
| 自动生成初始化方法 | 不涉及 | 不涉及 | 是 | 是 |
| JSON Schema | 无内置支持 | 无内置支持 | 无内置支持 | 支持 |
| 第三方依赖 | 否 | 否 | 否 | 是 |
| 运行时形式 | 字典 | 字典 | 类实例 | 模型实例 |

推荐使用场景：

| 场景 | 推荐方式 |
|--------|--------|
| 简单临时数据 | dict |
| LangGraph 状态 | TypedDict |
| 内部业务数据对象 | dataclass |
| HTTP API 请求与响应 | Pydantic |
| LLM 结构化输出 | Pydantic |
| Agent 不可变版本配置 | frozen dataclass 等 |
| 模型与工具接口约束 | Protocol 或 ABC |

---

## 异常处理

### 13.1 try、except、else、finally

Python 的异常处理类似于 Java 的 try-catch。

```python
try:
    result = 10 / 0

except ZeroDivisionError as e:
    print(f"发生异常：{e}")

else:
    print("没有发生异常")

finally:
    print("执行清理操作")
```

执行逻辑：

```text
          try
           │
     是否发生异常？
      /         \
    是           否
    ↓            ↓
 except         else
      \         /
       ↓       ↓
        finally
```

| 关键字 | 作用 |
|--------|--------|
| try | 执行可能发生异常的代码 |
| except | 捕获并处理匹配的异常 |
| else | try 正常执行完成后运行 |
| finally | 无论正常结束还是异常，通常都会执行 |
| raise | 主动抛出异常 |

### 13.2 常见异常类型

| 异常 | 产生原因 |
|--------|--------|
| `TypeError` | 类型或操作不匹配 |
| `ValueError` | 类型正确，但值不合法 |
| `IndexError` | 序列索引越界 |
| `KeyError` | 字典键不存在 |
| `AttributeError` | 对象属性不存在 |
| `NameError` | 变量名称未定义 |
| `FileNotFoundError` | 文件不存在 |
| `TimeoutError` | 操作超时 |
| `ImportError` | 导入失败 |
| `RuntimeError` | 其他运行时错误 |

可以同时捕获多种异常：

```python
try:
    num = int(value)

except (ValueError, TypeError) as e:
    print(e)
```

也可以分别处理：

```python
try:
    result = data["score"] / count

except KeyError:
    print("字段不存在")

except ZeroDivisionError:
    print("除数不能为零")

except Exception as e:
    print(f"其他异常：{e}")
```

通常先捕获具体异常，再捕获通用异常。

### 13.3 主动抛出异常

使用 `raise`：

```python
def set_temperature(value):

    if not 0 <= value <= 2:
        raise ValueError("temperature 必须在 0~2 之间")

    return value
```

在异常处理过程中，单独使用 `raise` 可以重新抛出当前异常。

```python
try:
    execute_tool()

except Exception as e:
    print(f"执行失败：{e}")
    raise
```

### 13.4 自定义异常

大型项目通常会定义自己的业务异常。

```python
class ToolNotFoundError(Exception):
    pass

class ToolPermissionError(Exception):
    pass

class ToolExecutionError(Exception):
    pass
```

使用：

```python
def execute_tool(name):

    if name not in tools:
        raise ToolNotFoundError(
            f"工具 {name} 不存在"
        )

    return tools[name]()
```

Agent Runtime 可以按照异常类型采取不同处理策略。

```text
工具执行异常
│
├── ToolNotFoundError
│   └── 通知模型重新选择工具
│
├── ToolPermissionError
│   └── 拒绝执行或请求审批
│
├── TimeoutError
│   └── 判断是否允许重试
│
└── ToolExecutionError
    └── 记录失败并执行恢复策略
```

### 13.5 异常传播

如果当前函数没有捕获异常，异常会沿调用栈向上传播。

```python
def c():
    raise ValueError("参数错误")

def b():
    c()

def a():
    b()

try:
    a()
except ValueError as e:
    print(e)
```

```text
调用方向：

a() → b() → c()

异常传播方向：

a() ← b() ← c()
 ↓
except 捕获
```

工程中不需要每个函数都写 `try-except`，通常在能够合理处理异常的层级统一捕获。

---

## 文件与数据处理

### 14.1 文件读写

常见写法：

```python
with open("data.txt", "r", encoding="utf-8") as f:
    content = f.read()
```

写入文件：

```python
with open("data.txt", "w", encoding="utf-8") as f:
    f.write("Hello Python")
```

| 模式 | 含义 |
|--------|--------|
| `r` | 读取 |
| `w` | 覆盖写入，不存在则创建 |
| `a` | 追加写入 |
| `x` | 创建新文件，已存在则报错 |
| `rb` | 二进制读取 |
| `wb` | 二进制写入 |

常见读取方式：

```python
f.read()       # 读取全部内容

f.readline()   # 读取一行

f.readlines()  # 返回所有行组成的列表
```

对于大文件，推荐逐行读取：

```python
with open("data.txt", encoding="utf-8") as f:

    for line in f:
        print(line.strip())
```

`with` 可以在退出代码块时自动关闭文件。

### 14.2 pathlib 路径处理

现代 Python 项目推荐使用 `pathlib` 处理文件路径。

```python
from pathlib import Path

path = Path("data") / "config.json"

print(path.name)      # config.json
print(path.stem)      # config
print(path.suffix)    # .json
print(path.parent)    # data
print(path.exists())  # 是否存在
```

常用操作：

```python
# 创建目录
Path("logs").mkdir(
    parents=True,
    exist_ok=True
)

# 读取文本
content = path.read_text(encoding="utf-8")

# 写入文本
path.write_text("hello", encoding="utf-8")

# 查找文件
files = list(Path("docs").glob("*.md"))

# 递归查找
files = list(Path("docs").rglob("*.md"))
```

例如 RAG 文档加载：

```python
def load_documents(directory):

    documents = []

    for path in Path(directory).rglob("*.md"):

        documents.append({
            "source": str(path),
            "content": path.read_text(
                encoding="utf-8"
            )
        })

    return documents
```

### 14.3 JSON 数据处理

JSON 是 AI Agent 开发中最重要的数据交换格式之一。

```python
import json

data = {
    "name": "search",
    "arguments": {
        "query": "Python"
    }
}
```

序列化：

```python
text = json.dumps(data, ensure_ascii=False)
```

反序列化：

```python
obj = json.loads(text)
```

```text
Python dict
     │
     │ json.dumps()
     ▼
JSON 字符串
     │
     │ json.loads()
     ▼
Python dict
```

如果直接操作文件：

```python
# 写入 JSON 文件
with open("config.json", "w", encoding="utf-8") as f:
    json.dump(
        data,
        f,
        ensure_ascii=False,
        indent=4
    )
```

```python
# 读取 JSON 文件
with open("config.json", encoding="utf-8") as f:
    data = json.load(f)
```

| 方法 | 作用 |
|--------|--------|
| `json.dumps()` | Python 对象转 JSON 字符串 |
| `json.loads()` | JSON 字符串转 Python 对象 |
| `json.dump()` | Python 对象写入文件 |
| `json.load()` | 从文件读取 JSON 对象 |

可以通过末尾的 `s` 理解为 string。

### 14.4 CSV 数据处理

CSV 常用于保存实验结果、评测数据和统计信息。

```python
import csv

with open("results.csv", encoding="utf-8") as f:

    reader = csv.DictReader(f)

    for row in reader:
        print(row["model"], row["accuracy"])
```

写入：

```python
with open(
    "results.csv",
    "w",
    newline="",
    encoding="utf-8"
) as f:

    writer = csv.writer(f)

    writer.writerow(["model", "accuracy"])

    writer.writerow(["model-a", 0.95])
```

### 14.5 YAML 配置文件

YAML 常用于 Agent 配置、模型配置和部署配置。

```yaml
agent:
  name: assistant
  model: model-a
  max_steps: 10

tools:
  - search
  - calculator

memory:
  enabled: true
```

Python 使用第三方库 PyYAML：

```bash
pip install pyyaml
```

```python
import yaml

with open("config.yaml", encoding="utf-8") as f:

    config = yaml.safe_load(f)

print(config["agent"]["model"])
```

一般使用 `safe_load()` 读取普通配置文件，避免不必要的对象构造风险。

---

## 模块与包

### 15.1 模块 Module

一个 Python 文件通常就是一个模块。

```text
project/
├── main.py
└── calculator.py
```

`calculator.py`：

```python
def add(a, b):
    return a + b
```

`main.py`：

```python
import calculator

print(calculator.add(1, 2))
```

也可以：

```python
from calculator import add

print(add(1, 2))
```

或者使用别名：

```python
import calculator as calc
```

不推荐：

```python
from calculator import *
```

因为容易造成命名冲突，也不利于阅读代码。

### 15.2 包 Package

包用于组织多个相关模块。

```text
project/
├── main.py
└── tools/
    ├── __init__.py
    ├── calculator.py
    └── search.py
```

导入：

```python
from tools.calculator import add

from tools.search import search
```

`__init__.py` 可以用于初始化包，也可以集中导出对外接口。

```python
# tools/__init__.py

from .calculator import add
from .search import search
```

外部就可以直接写：

```python
from tools import add, search
```

现代 Python 还支持不包含 `__init__.py` 的命名空间包，普通业务项目先掌握常规包即可。

### 15.3 绝对导入与相对导入

假设项目结构如下：

```text
agenthub/
├── __init__.py
├── runtime.py
└── tools/
    ├── __init__.py
    ├── registry.py
    └── calculator.py
```

绝对导入：

```python
from agenthub.tools.calculator import add
```

相对导入：

```python
# registry.py

from .calculator import add
```

```python
# tools/registry.py

from ..runtime import AgentRuntime
```

| 符号 | 含义 |
|--------|--------|
| `.` | 当前包 |
| `..` | 上一级包 |
| `...` | 上两级包 |

实际工程中一般优先使用清晰的绝对导入。

### 15.4 `if __name__ == "__main__"`

这是 Python 中非常常见的写法。

```python
def main():
    print("程序开始执行")

if __name__ == "__main__":
    main()
```

直接运行：

```bash
python main.py
```

此时：

```python
__name__ == "__main__"
```

如果被其他模块导入：

```python
import main
```

此时 `__name__` 通常是模块名称，因此不会自动执行 `main()`。

```text
直接运行模块
    └── 执行入口代码

被其他模块导入
    └── 加载模块定义，不执行入口代码
```

对于包内模块，通常可以使用：

```bash
python -m agenthub.runtime
```

这种方式能够保留正确的包上下文，避免部分相对导入错误。

### 15.5 循环导入

```text
a.py ──import──→ b.py
 ↑                │
 └────import──────┘
```

当两个模块相互依赖时，可能出现模块尚未初始化完成就被访问的问题。

常见解决思路是将公共类型、接口、配置提取到独立模块。

```text
重构前：

runtime.py ←→ tools.py

重构后：

runtime.py ──→ interfaces.py
tools.py   ──→ interfaces.py
```

本质上，循环导入往往反映了模块之间的依赖关系设计不合理。

---

## Python 常用标准库

标准库是 Python 自带的功能模块，通常不需要通过 pip 安装。

### 16.1 常用标准库总览

| 标准库 | 主要用途 |
|--------|--------|
| `os` | 操作系统与环境变量 |
| `sys` | Python 运行环境 |
| `pathlib` | 文件路径 |
| `json` | JSON 数据处理 |
| `re` | 正则表达式 |
| `time` | 时间与耗时统计 |
| `datetime` | 日期时间处理 |
| `collections` | 扩展数据结构 |
| `itertools` | 迭代处理 |
| `functools` | 函数工具 |
| `uuid` | 唯一标识符 |
| `subprocess` | 执行外部程序 |
| `hashlib` | 哈希摘要 |
| `logging` | 日志记录 |
| `inspect` | 函数与对象信息检查 |
| `enum` | 枚举类型 |

不需要把每一个标准库的 API 全部背下来，重点知道什么时候应该使用哪个库。

### 16.2 os 与 sys

读取环境变量：

```python
import os

api_key = os.getenv("OPENAI_API_KEY")

model = os.getenv("MODEL_NAME", "model-a")
```

获取当前工作目录：

```python
os.getcwd()
```

`sys` 主要用于 Python 运行环境：

```python
import sys

print(sys.version)      # Python 版本

print(sys.executable)   # 解释器路径

print(sys.argv)         # 命令行参数

print(sys.path)         # 模块搜索路径
```

例如：

```bash
python main.py hello
```

```python
print(sys.argv)

# ['main.py', 'hello']
```

### 16.3 collections

对于算法题和 Agent 工程都非常实用。

#### Counter：频率统计

```python
from collections import Counter

words = ["a", "b", "a", "c", "a"]

counts = Counter(words)

print(counts)
# Counter({'a': 3, 'b': 1, 'c': 1})

print(counts.most_common(2))
# [('a', 3), ('b', 1)]
```

#### defaultdict：带默认值的字典

```python
from collections import defaultdict

groups = defaultdict(list)

groups["search"].append("request-1")
groups["search"].append("request-2")

print(groups)
```

不需要提前判断键是否存在。

#### deque：双端队列

```python
from collections import deque

queue = deque()

queue.append(1)
queue.append(2)

queue.appendleft(0)

queue.popleft()

queue.pop()
```

还可以限制最大容量：

```python
history = deque(maxlen=10)
```

适合实现简单的滑动窗口和有限长度历史记录。

### 16.4 re 正则表达式

用于字符串匹配、提取和替换。

```python
import re

text = "Run ID: 12345"

result = re.search(r"\d+", text)

print(result.group())  # 12345
```

常用方法：

```python
re.search(pattern, text)     # 查找首次匹配

re.match(pattern, text)      # 从开头匹配

re.fullmatch(pattern, text)  # 匹配整个字符串

re.findall(pattern, text)    # 查找所有匹配

re.sub(pattern, new, text)   # 替换

re.split(pattern, text)      # 分割
```

常用规则：

| 表达式 | 含义 |
|--------|--------|
| `\d` | 数字字符 |
| `\w` | 单词字符 |
| `\s` | 空白字符 |
| `.` | 通常匹配任意非换行字符 |
| `*` | 重复零次或多次 |
| `+` | 重复一次或多次 |
| `?` | 重复零次或一次 |
| `^` | 字符串开头（默认） |
| `$` | 字符串结尾附近 |
| `[]` | 字符集合 |
| `()` | 分组 |

正则表达式常用于文档清洗和文本提取，但解析结构化 JSON 时应优先使用 JSON 解析器。

### 16.5 time 与 datetime

```python
import time

print(time.time())  # Unix 时间戳

time.sleep(1)       # 暂停一秒
```

统计程序耗时：

```python
start = time.perf_counter()

execute_tool()

elapsed = time.perf_counter() - start

print(f"耗时：{elapsed:.3f}s")
```

统计耗时优先使用 `perf_counter()`，因为它是适合测量时间间隔的单调时钟。

日期时间处理：

```python
from datetime import datetime, timedelta, timezone

now = datetime.now(timezone.utc)

tomorrow = now + timedelta(days=1)

print(now.isoformat())
```

后端项目通常优先保存带时区信息的 UTC 时间。

### 16.6 functools

常见功能包括装饰器辅助、缓存和偏函数。

```python
from functools import lru_cache

@lru_cache(maxsize=128)
def fib(n):

    if n < 2:
        return n

    return fib(n - 1) + fib(n - 2)
```

`lru_cache` 会缓存函数调用结果，减少重复计算，要求参与缓存键的参数可哈希。

另一个常见工具是 `partial`：

```python
from functools import partial

def add(a, b):
    return a + b

add10 = partial(add, 10)

print(add10(5))  # 15
```

它相当于提前固定函数的一部分参数。

### 16.7 itertools

提供一些常见的迭代操作。

```python
from itertools import chain, combinations, permutations

list(chain([1, 2], [3, 4]))
# [1, 2, 3, 4]

list(combinations([1, 2, 3], 2))
# [(1, 2), (1, 3), (2, 3)]

list(permutations([1, 2, 3], 2))
# [(1, 2), (1, 3), (2, 1),
#  (2, 3), (3, 1), (3, 2)]
```

大多数 itertools 工具返回迭代器，可以按需处理数据。

### 16.8 uuid 与 hashlib

生成唯一标识符：

```python
import uuid

run_id = str(uuid.uuid4())

print(run_id)
```

常用于：

```text
agent_id
session_id
run_id
request_id
tool_call_id
```

计算哈希摘要：

```python
import hashlib

text = "hello"

digest = hashlib.sha256(
    text.encode("utf-8")
).hexdigest()
```

可以用于文档去重、内容指纹、缓存键构造和数据完整性检查。

### 16.9 subprocess

用于在 Python 中启动外部程序。

```python
import subprocess

result = subprocess.run(
    ["python", "--version"],
    capture_output=True,
    text=True,
    timeout=5
)

print(result.stdout)
print(result.stderr)
print(result.returncode)
```

你之前开发的在线 OJ 项目就涉及类似的程序执行机制。

```text
Python 后端
     │
     ▼
subprocess
     │
     ▼
启动外部进程
     │
     ├── stdin：标准输入
     ├── stdout：标准输出
     ├── stderr：标准错误
     └── returncode：退出状态
```

需要注意，`subprocess` 本身不是安全沙箱。执行不可信代码还需要 Bubblewrap、容器或其他隔离机制。

### 16.10 enum 枚举

适合定义有限状态。

```python
from enum import Enum

class RunStatus(str, Enum):

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
```

使用：

```python
status = RunStatus.RUNNING

if status == RunStatus.RUNNING:
    print("任务正在执行")
```

在 Agent Runtime 的执行状态机、审批状态机、任务生命周期管理中十分常见。

---

## 项目与依赖管理

### 17.1 pip

pip 是 Python 常用的包安装工具。

```bash
pip install requests

pip uninstall requests

pip list

pip show requests

pip freeze
```

安装指定版本：

```bash
pip install requests==2.32.3
```

批量安装：

```bash
pip install -r requirements.txt
```

如果电脑存在多个 Python 环境，更推荐：

```bash
python -m pip install requests
```

这样可以明确使用当前 Python 解释器对应的 pip。

### 17.2 虚拟环境 venv

为什么需要虚拟环境？

```text
项目 A
└── Pydantic 1.x

项目 B
└── Pydantic 2.x

如果都安装到同一个环境：
可能产生依赖冲突
```

创建独立环境：

```bash
python -m venv .venv
```

Windows PowerShell 激活：

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux 激活：

```bash
source .venv/bin/activate
```

退出环境：

```bash
deactivate
```

虚拟环境主要隔离 Python 包和解释器环境，不等同于 Docker 那样的系统级隔离。

### 17.3 uv 项目管理

uv 是现代 Python 工程中常用的包和项目管理工具，可以统一处理虚拟环境、依赖解析、Python 版本和项目运行。

常用命令：

```bash
# 初始化项目
uv init

# 添加依赖
uv add fastapi

uv add langgraph

# 添加开发依赖
uv add --dev pytest

# 删除依赖
uv remove fastapi

# 同步项目环境
uv sync

# 运行程序
uv run python main.py

# 执行测试
uv run pytest
```

项目通常包含：

```text
project/
├── .venv/
├── pyproject.toml
├── uv.lock
└── main.py
```

| 文件 | 作用 |
|--------|--------|
| `.venv/` | 项目虚拟环境 |
| `pyproject.toml` | 项目信息、依赖和工具配置 |
| `uv.lock` | 锁定解析后的依赖版本 |
| `main.py` | 程序入口 |

对于新开发的 AI Agent 项目，可以优先学习 uv。

### 17.4 pyproject.toml

现代 Python 项目的核心配置文件之一。

```toml
[project]
name = "mini-agent"
version = "0.1.0"
requires-python = ">=3.11"

dependencies = [
    "fastapi",
    "httpx",
    "pydantic"
]

[dependency-groups]
dev = [
    "pytest",
    "ruff"
]
```

还可以集中配置测试和代码检查工具：

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.ruff]
line-length = 88
```

可以将其类比为 Java Maven 项目中的 `pom.xml`，但两者的功能和生态并不完全相同。

### 17.5 环境变量与 .env

敏感信息不应该直接写进代码。

错误写法：

```python
api_key = "sk-xxxxxxxx"
```

推荐使用环境变量。

`.env` 文件：

```dotenv
OPENAI_API_KEY=your_api_key
MODEL_NAME=model-a
DATABASE_URL=postgresql://localhost/agent
```

Python 读取：

```python
from dotenv import load_dotenv
import os

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
```

其中 `python-dotenv` 是第三方依赖。

`.gitignore`：

```gitignore
.env
.venv/
__pycache__/
.pytest_cache/
*.pyc
```

通常将不包含真实密钥的 `.env.example` 上传到 GitHub，供其他开发者参考。

### 17.6 标准 Python 项目结构

一个 Agent 后端项目可以采用如下结构：

```text
agenthub/
│
├── pyproject.toml
├── uv.lock
├── README.md
├── .env.example
├── .gitignore
│
├── src/
│   └── agenthub/
│       ├── __init__.py
│       ├── main.py
│       ├── config.py
│       ├── schemas.py
│       ├── exceptions.py
│       │
│       ├── api/
│       │   └── routes.py
│       │
│       ├── runtime/
│       │   ├── agent.py
│       │   └── state.py
│       │
│       ├── tools/
│       │   ├── registry.py
│       │   └── executor.py
│       │
│       └── storage/
│           └── database.py
│
└── tests/
    ├── test_agent.py
    └── test_tools.py
```

各层职责：

| 模块 | 职责 |
|--------|--------|
| api | 接收外部请求 |
| runtime | Agent 核心执行逻辑 |
| tools | 工具注册与执行 |
| storage | 数据存储 |
| schemas | 数据结构定义 |
| config | 配置管理 |
| exceptions | 业务异常 |
| tests | 自动化测试 |

这类 `src` 布局通常需要正确配置包构建或安装，使 Python 能够找到项目包。

---

## 测试、日志与调试

### 18.1 logging 日志

实际项目通常不会大量使用 `print()`，而是使用日志系统。

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

logger = logging.getLogger(__name__)

logger.debug("调试信息")

logger.info("Agent 开始执行")

logger.warning("工具响应较慢")

logger.error("工具执行失败")

logger.critical("系统严重故障")
```

日志等级：

| 等级 | 用途 |
|--------|--------|
| DEBUG | 开发调试信息 |
| INFO | 正常业务运行信息 |
| WARNING | 潜在问题 |
| ERROR | 操作执行失败 |
| CRITICAL | 严重系统故障 |

捕获异常时：

```python
try:
    execute_tool()

except Exception:
    logger.exception("工具执行失败")
```

`logger.exception()` 会自动记录当前异常的堆栈信息。

Agent 项目中的日志通常还需要包含：

```text
timestamp
session_id
run_id
tool_name
duration
status
error_type
```

方便对同一次 Agent 执行进行完整追踪。

### 18.2 assert 断言

```python
def add(a, b):
    return a + b

assert add(1, 2) == 3

assert add(2, 3) == 5
```

如果条件不成立：

```python
assert add(1, 2) == 4
```

会抛出 `AssertionError`。

注意，Python 在优化模式下可能移除 assert，因此不能依赖它进行权限校验或关键业务输入检查。

### 18.3 pytest 单元测试

安装：

```bash
uv add --dev pytest
```

假设业务代码：

```python
# calculator.py

def add(a, b):
    return a + b
```

测试代码：

```python
# test_calculator.py

from calculator import add

def test_add():

    assert add(1, 2) == 3

def test_negative():

    assert add(-1, -2) == -3
```

运行：

```bash
pytest -v
```

pytest 会自动发现符合命名规则的测试文件和函数。

### 18.4 参数化测试

如果一个函数需要测试多组数据，不需要重复编写测试函数。

```python
import pytest

@pytest.mark.parametrize(
    "a,b,expected",
    [
        (1, 2, 3),
        (0, 0, 0),
        (-1, 2, 1),
        (-1, -2, -3)
    ]
)
def test_add(a, b, expected):

    assert add(a, b) == expected
```

测试异常：

```python
def test_invalid_temperature():

    with pytest.raises(ValueError):

        set_temperature(100)
```

### 18.5 Fixture

Fixture 用于准备测试所需要的环境和数据。

```python
import pytest

@pytest.fixture
def agent_state():

    return {
        "messages": [],
        "step": 0
    }
```

测试函数：

```python
def test_state(agent_state):

    assert agent_state["step"] == 0

    agent_state["messages"].append("hello")

    assert len(agent_state["messages"]) == 1
```

pytest 会根据测试函数的参数名称自动提供对应的 Fixture。

```text
Fixture
   │
   ├── 创建测试数据
   ├── 创建数据库连接
   ├── 初始化 Agent
   └── 准备工具注册表
           │
           ▼
       测试函数
```

Fixture 还可以使用 `yield` 实现测试结束后的资源清理。

### 18.6 Mock 模拟对象

这是 Agent 工程测试中特别重要的知识。

如果每次测试 Agent 都调用真实大模型：

```text
问题：
├── 消耗 API 费用
├── 响应时间较长
├── 模型输出不稳定
└── 测试依赖外部网络
```

因此可以使用 Mock 模拟模型输出。

```python
from unittest.mock import Mock

model = Mock()

model.invoke.return_value = {
    "type": "tool_call",
    "name": "calculator"
}
```

调用：

```python
result = model.invoke("计算1+2")

assert result["name"] == "calculator"

model.invoke.assert_called_once_with("计算1+2")
```

还可以模拟异常：

```python
model.invoke.side_effect = TimeoutError(
    "模型调用超时"
)
```

这样就能测试 Agent 的异常处理和故障恢复逻辑。

Agent 项目通常需要区分三个测试层次：

```text
单元测试 Unit Test
├── 参数校验
├── 工具选择
└── 状态转换

集成测试 Integration Test
├── 数据库交互
├── API 调用
└── 模块之间的协作

端到端测试 E2E Test
├── 真实模型
├── 真实工具
└── 完整业务执行流程
```

### 18.7 Debug 调试

最简单的断点调试方式：

```python
def execute_tool(name, arguments):

    breakpoint()

    tool = tools[name]

    return tool(**arguments)
```

执行到 `breakpoint()` 时，默认会进入 Python 调试器。

常见调试命令：

| 命令 | 作用 |
|--------|--------|
| `n` | 执行下一行 |
| `s` | 进入函数 |
| `c` | 继续执行 |
| `p variable` | 打印变量 |
| `l` | 查看附近源码 |
| `q` | 退出调试 |

日常开发中也可以直接使用 VS Code 或 PyCharm 的图形化断点调试。

### 18.8 代码规范与 Ruff

Ruff 用于代码检查和格式化。

```bash
uv add --dev ruff
```

检查代码：

```bash
uv run ruff check .
```

自动修复部分问题：

```bash
uv run ruff check . --fix
```

格式化代码：

```bash
uv run ruff format .
```

常见 Python 工程工具：

| 工具 | 作用 |
|--------|--------|
| Ruff | 代码检查与格式化 |
| mypy | 静态类型检查 |
| Pyright | 静态类型检查 |
| pytest | 自动化测试 |
| uv | 依赖与环境管理 |
| logging | 运行时日志 |
| pdb | 断点调试 |

---

## 并发编程基础

### 19.1 进程、线程、协程

这是首先需要区分的三个概念。

**进程（Process）**：操作系统进行资源分配和隔离的基本单位，通常拥有独立的虚拟地址空间。

**线程（Thread）**：操作系统进行执行调度的基本单位。同一个进程中的多个线程可以共享内存和其他资源。

**协程（Coroutine）**：由程序和运行时协作调度的执行单元，可以暂停执行、保留执行现场，并在之后恢复。

```text
操作系统
│
├── 进程 A
│   │
│   ├── 共享内存空间
│   │
│   ├── 线程 1
│   │   ├── 协程 A
│   │   ├── 协程 B
│   │   └── 协程 C
│   │
│   └── 线程 2
│
└── 进程 B
    │
    ├── 独立内存空间
    └── 线程 1
```

| 对比 | 进程 | 线程 | 协程 |
|--------|--------|--------|--------|
| 调度者 | 操作系统 | 操作系统 | 程序运行时 |
| 内存空间 | 通常独立 | 同进程内共享 | 通常共享 |
| 创建开销 | 大 | 中等 | 小 |
| 切换开销 | 较大 | 中等 | 较小 |
| 数据共享 | 相对复杂 | 容易 | 容易 |
| 多核并行能力 | 支持 | 取决于运行环境 | 单线程内不支持 |
| 典型用途 | CPU 计算 | 阻塞 IO | 高并发异步 IO |

在 Python Agent 服务中，经常采用以下架构：

```text
多个 Worker 进程
       │
       ├── 每个进程运行一个事件循环
       │
       ├── 每个事件循环调度大量协程
       │
       └── 必要时通过线程池执行阻塞任务
```

不是三者选择其一，而是根据任务类型组合使用。

### 19.2 串行、并发与并行

#### 串行（Serial）

一个任务完成之后，再执行下一个任务。

```text
时间 ───────────────────────→

任务 A  ████████
任务 B          ████████
任务 C                  ████████
```

#### 并发（Concurrency）

多个任务在同一时间段内交替推进，但不一定在同一时刻真正执行。

```text
时间 ───────────────────────→

任务 A  ███      ███      ██
任务 B     ███      ███
任务 C        ███      ███
```

#### 并行（Parallelism）

多个任务在同一时刻真正执行，例如使用不同的 CPU 核心。

```text
时间 ───────────────────────→

CPU 1：任务 A ████████
CPU 2：任务 B ████████
CPU 3：任务 C ████████
```

核心区别：

**并发强调多个任务同时推进，并行强调多个任务同时执行。**

异步编程通常解决的是并发问题，而不是 CPU 并行计算问题。

### 19.3 同步、异步、阻塞与非阻塞

这几个概念容易混淆。

同步与异步主要关注操作结果如何获得；阻塞与非阻塞主要关注等待期间执行单元是否被卡住。

| 概念 | 含义 |
|--------|--------|
| 同步 | 调用方按照同步调用流程获得操作结果 |
| 异步 | 操作可以通过事件、Future、协程等机制在之后提供结果 |
| 阻塞 | 等待期间当前执行线程无法继续执行其他代码 |
| 非阻塞 | 不需要让当前线程一直停在等待操作上 |

例如，调用大模型 API：

```python
response = model.invoke(prompt)

print(response)
```

如果这是同步阻塞接口，当前线程会等待请求完成。

异步版本：

```python
response = await model.ainvoke(prompt)

print(response)
```

当前协程仍然需要等待模型结果才能执行 `print()`，但在底层支持异步 IO 的情况下，事件循环可以去执行其他协程。

```text
同步阻塞：

发送请求 ───── 等待模型响应 ───── 处理结果
                  │
               线程等待

异步等待：

协程 A：发送请求 ── 暂停等待 ────── 恢复执行
                       │               ↑
                       ▼               │
协程 B：           执行其他任务 ───────┘
```

因此，`await` 暂停的是当前协程，而不是必然阻塞整个线程。

### 19.4 CPU 密集型与 IO 密集型

#### CPU 密集型任务

主要时间消耗在计算上。

例如数学计算、纯 Python 大规模数据处理、复杂算法、图像处理等。

```python
def calculate():
    total = 0

    for i in range(10_000_000):
        total += i * i

    return total
```

CPU 一直在工作。

#### IO 密集型任务

主要时间消耗在等待外部资源。

```text
LLM API 请求
数据库查询
网络搜索
MCP 工具调用
文件读写
Redis 访问
向量数据库检索
```

例如：

```text
一次模型请求耗时 5 秒：

发送请求：       0.01s
等待远程模型：   4.98s
处理返回结果：   0.01s
```

本地 CPU 在大部分时间内并没有执行多少计算。

这正是 AI Agent 特别适合异步编程的原因。

| 任务类型 | 优先选择 |
|--------|--------|
| 纯 Python CPU 密集型任务 | 多进程 |
| 支持异步的网络 IO | asyncio |
| 不支持异步的阻塞 IO | 线程池 |
| NumPy、PyTorch 等计算 | 根据底层库的并行能力选择 |
| 多个独立 LLM 请求 | asyncio |
| 多个独立 Agent 工具调用 | asyncio |

### 19.5 GIL 全局解释器锁

GIL（Global Interpreter Lock）是 Python 面试中的经典问题。

在传统启用 GIL 的 CPython 中，同一个解释器内，通常同一时刻只有一个线程可以执行 Python 字节码。

假设存在三个线程：

```text
          CPython 进程
┌─────────────────────────────┐
│                             │
│  线程 A ──┐                 │
│           │                 │
│  线程 B ──┼──→ GIL ──→ 执行 │
│           │                 │
│  线程 C ──┘                 │
│                             │
└─────────────────────────────┘
```

线程需要获得 GIL 才能执行相关 Python 代码。

#### GIL 为什么会影响多线程？

对于纯 Python CPU 密集型任务，即使创建多个线程，也不能依靠它们在传统 GIL 环境下实现 Python 字节码的真正多核并行。

但是在网络等待、部分文件 IO，以及某些 C/C++ 扩展执行期间，GIL 可以被释放。

```text
线程 A：Python 计算 → 网络等待 ──────→ 继续计算
                         │
                       释放 GIL
                         ↓
线程 B：              执行 Python 代码
```

所以多线程对 IO 密集型任务仍然有价值。

#### GIL 是否意味着 Python 是线程安全的？

**不是。**

GIL 不等于业务锁，也不保证多个操作组合起来是原子的。

例如：

```python
balance = balance - amount
```

逻辑上包含读取、计算和写回等步骤。不能仅凭 GIL 就假设复杂的共享状态更新是安全的。

另外，现代 CPython 已经提供可选的无 GIL（Free-threaded）构建，因此面试时最好明确说明：上述 GIL 特性主要针对传统启用 GIL 的 CPython。

---

## 多线程与多进程

### 20.1 threading 多线程

Python 标准库提供 `threading` 模块。

```python
import threading
import time

def task(name):

    print(f"{name} 开始")

    time.sleep(2)

    print(f"{name} 结束")

t1 = threading.Thread(
    target=task,
    args=("任务A",)
)

t2 = threading.Thread(
    target=task,
    args=("任务B",)
)

t1.start()
t2.start()

t1.join()
t2.join()

print("全部完成")
```

总耗时约为 2 秒，而不是 4 秒。

几个重要方法：

| 方法 | 含义 |
|--------|--------|
| `Thread()` | 创建线程对象 |
| `start()` | 启动新线程 |
| `join()` | 等待线程执行结束 |
| `is_alive()` | 判断线程是否仍在运行 |
| `current_thread()` | 获取当前线程 |

特别注意：

```python
t1.start()
t2.start()

t1.join()
t2.join()
```

两个线程可以并发执行。

而：

```python
t1.start()
t1.join()

t2.start()
t2.join()
```

就变成了依次等待，基本失去了并发意义。

### 20.2 线程池 ThreadPoolExecutor

真实工程中，通常不会为每个任务手动创建一个线程，而是使用线程池。

线程池通过复用线程，降低反复创建和销毁线程的开销，并控制线程数量。

```text
任务队列

[T1] [T2] [T3] [T4] [T5] [T6]
              │
              ▼
       ┌─────────────┐
       │   线程池     │
       ├─────────────┤
       │ Worker 1    │
       │ Worker 2    │
       │ Worker 3    │
       └─────────────┘
              │
              ▼
          执行结果
```

示例：

```python
from concurrent.futures import ThreadPoolExecutor
import time

def search(query):

    time.sleep(2)

    return f"搜索结果：{query}"

with ThreadPoolExecutor(max_workers=3) as pool:

    f1 = pool.submit(search, "Python")

    f2 = pool.submit(search, "Agent")

    f3 = pool.submit(search, "RAG")

    print(f1.result())
    print(f2.result())
    print(f3.result())
```

`submit()` 提交任务后返回一个 `Future` 对象。

`Future` 可以理解为一个代表未来执行结果的对象。

```python
future = pool.submit(search, "Python")

future.done()    # 是否完成

future.result()  # 获取结果，未完成时会等待

future.cancel()  # 尝试取消尚未开始的任务
```

批量执行也可以使用 `map()`：

```python
with ThreadPoolExecutor(max_workers=3) as pool:

    results = list(
        pool.map(
            search,
            ["Python", "Agent", "RAG"]
        )
    )
```

如果希望按照任务实际完成顺序获取结果：

```python
from concurrent.futures import as_completed

with ThreadPoolExecutor(max_workers=3) as pool:

    futures = [
        pool.submit(search, query)
        for query in ["Python", "Agent", "RAG"]
    ]

    for future in as_completed(futures):
        print(future.result())
```

| 方法 | 作用 |
|--------|--------|
| submit | 提交单个任务 |
| map | 批量提交，按照输入顺序获取结果 |
| result | 获取任务结果，可能阻塞 |
| as\_completed | 按照任务完成顺序获取结果 |

### 20.3 multiprocessing 多进程

多进程适合纯 Python CPU 密集型任务。

每个进程具有自己的解释器和内存空间，因此可以利用多个 CPU 核心进行计算。

```python
from multiprocessing import Process

def calculate(n):

    result = sum(i * i for i in range(n))

    print(result)

if __name__ == "__main__":

    p1 = Process(
        target=calculate,
        args=(10_000_000,)
    )

    p2 = Process(
        target=calculate,
        args=(10_000_000,)
    )

    p1.start()
    p2.start()

    p1.join()
    p2.join()
```

尤其在 Windows 中，多进程入口应放在：

```python
if __name__ == "__main__":
```

否则可能出现子进程重复执行入口代码的问题。

工程中更常用进程池：

```python
from concurrent.futures import ProcessPoolExecutor

def calculate(n):
    return sum(i * i for i in range(n))

if __name__ == "__main__":

    with ProcessPoolExecutor(max_workers=4) as pool:

        results = list(
            pool.map(
                calculate,
                [1000000, 2000000, 3000000]
            )
        )

    print(results)
```

线程池与进程池的调用方式非常相似。

| 特性 | 线程池 | 进程池 |
|--------|--------|--------|
| 内存 | 共享 | 通常独立 |
| 数据传递成本 | 低 | 较高 |
| 创建成本 | 较低 | 较高 |
| 纯 Python CPU 并行 | 传统 GIL 下受限 | 支持 |
| 适合场景 | 阻塞 IO | 大规模 CPU 计算 |

对于 Agent 岗位，多进程掌握基本使用方法即可，不需要深入进程间通信的全部机制。

### 20.4 竞态条件 Race Condition

多个执行单元同时访问共享状态，如果执行结果取决于它们的执行顺序，就可能产生竞态条件。

假设两个线程同时更新 Token 使用量：

```python
total_tokens = 100
```

线程 A 增加 20，线程 B 增加 30。

理想结果应该是 150。

但可能发生：

```text
时间       线程 A                 线程 B
──────────────────────────────────────────
T1         读取 total=100
T2                                读取 total=100
T3         计算 100+20=120
T4                                计算 100+30=130
T5         写入 total=120
T6                                写入 total=130
──────────────────────────────────────────

最终结果：130

正确结果：150
```

这就是典型的丢失更新问题（Lost Update）。

在 Agent 工程中，以下场景都可能出现类似问题：

- 多个工具同时更新 Token 消耗。
- 多个任务同时修改 RunState。
- 多个 Worker 同时领取同一个任务。
- 多个请求同时更新会话记录。
- 多次审批请求同时修改任务状态。

### 20.5 Lock 互斥锁

锁用于保证某个临界区在同一时间只能被一个持有对应锁的线程访问。

```python
import threading

total_tokens = 0

lock = threading.Lock()

def add_tokens(tokens):

    global total_tokens

    with lock:

        total_tokens += tokens
```

执行过程：

```text
线程 A
  │
  ├── 获得锁
  ├── 读取数据
  ├── 修改数据
  └── 释放锁
          │
          ▼
线程 B
  │
  ├── 获得锁
  ├── 读取数据
  ├── 修改数据
  └── 释放锁
```

以下两种写法基本等价：

```python
lock.acquire()

try:

    total_tokens += tokens

finally:

    lock.release()
```

推荐：

```python
with lock:
    total_tokens += tokens
```

因为发生异常时也能够释放锁。

#### 什么是原子操作？

原子操作（Atomic Operation）是指从相关并发执行单元的观察角度来看，一个操作不可被分割地完成，不会暴露中间状态。

例如：

```text
非原子操作：

读取余额
   ↓
计算余额
   ↓
写入余额
```

使用同一把锁保护整个操作，可以使该临界区相对于其他遵守同一锁协议的线程表现为不可交错的操作。

但锁并不自动提供数据库事务的回滚能力。

需要区分：

| 概念 | 主要解决的问题 |
|--------|--------|
| 原子性 | 操作不可分割地完成 |
| 互斥锁 | 防止多个执行单元同时进入临界区 |
| 事务 | 管理一组操作的一致性、隔离性等 |
| 幂等性 | 重复执行不会产生额外预期副作用 |
| 线程安全 | 多线程环境下仍能正确运行 |

### 20.6 死锁 Deadlock

假设有两把锁：

```text
线程 A 已经获得 Lock1
线程 B 已经获得 Lock2

线程 A 等待 Lock2
线程 B 等待 Lock1
```

```text
线程 A ──持有──→ Lock1
  │                ↑
 等待              等待
  ↓                │
Lock2 ←──持有── 线程 B
```

两个线程都无法继续执行。

常见避免方式是统一获取锁的顺序、缩小锁的作用范围、避免不必要的嵌套加锁，以及不在持锁期间执行长时间的网络请求。

例如，不推荐：

```python
with lock:

    result = call_llm()  # 可能需要几十秒

    state["result"] = result
```

如果业务逻辑允许，应将耗时操作放在锁外：

```python
result = call_llm()

with lock:

    state["result"] = result
```

当然，如果网络请求依赖可能被其他线程修改的状态，还需要进一步考虑版本检查等一致性机制。

### 20.7 Queue 线程安全队列

Python 的 `queue.Queue` 用于多个线程之间安全地传递任务。

```python
from queue import Queue

tasks = Queue()

tasks.put("任务A")
tasks.put("任务B")

task = tasks.get()

print(task)  # 任务A
```

生产者与消费者模式：

```text
生产者 Producer

  请求 A
  请求 B
  请求 C
     │
     ▼
┌───────────────┐
│   Task Queue  │
│  [A] [B] [C]  │
└───────┬───────┘
        │
   ┌────┼────┐
   ▼    ▼    ▼
 Worker Worker Worker

消费者 Consumer
```

常用方法：

```python
queue.put(task)   # 添加任务

queue.get()       # 取出任务，必要时等待

queue.task_done() # 标记当前任务处理完毕

queue.join()      # 等待已提交任务处理完成
```

后续异步编程中还有类似的 `asyncio.Queue`。

---

## 协程与 asyncio

这是第四阶段最核心的部分，也是需要真正掌握的一章。

### 21.1 async 与 await

定义普通函数：

```python
def hello():
    return "hello"
```

定义协程函数：

```python
async def hello():
    return "hello"
```

调用：

```python
result = hello()

print(result)
```

得到的不是 `"hello"`，而是一个协程对象。

```text
<coroutine object hello at ...>
```

因为调用协程函数只是创建协程对象，并不会直接执行整个函数体。

需要通过事件循环驱动：

```python
import asyncio

async def hello():
    return "hello"

async def main():

    result = await hello()

    print(result)

asyncio.run(main())
```

输出：

```text
hello
```

执行关系：

```text
asyncio.run(main())
        │
        ▼
运行事件循环
        │
        ▼
执行 main 协程
        │
        ▼
await hello()
        │
        ▼
执行 hello 协程
        │
        ▼
返回 hello
        │
        ▼
main 继续执行
```

简单记忆：

| 语法 | 作用 |
|--------|--------|
| `async def` | 定义协程函数 |
| `await` | 等待一个可等待对象的结果 |
| `asyncio.run()` | 在同步入口中运行异步程序 |
| `asyncio.create_task()` | 将协程包装为 Task 并安排执行 |

在已经运行事件循环的环境中，例如 FastAPI 的异步接口，通常直接使用 `await`，而不是再次调用 `asyncio.run()`。

### 21.2 事件循环 Event Loop

事件循环是 asyncio 的核心调度机制。

假设有三个协程：

```python
async def task_a():
    await asyncio.sleep(3)

async def task_b():
    await asyncio.sleep(2)

async def task_c():
    await asyncio.sleep(1)
```

当三个任务并发执行时：

```text
                  Event Loop
                       │
                       ▼
                 执行任务 A
                       │
                 await 等待
                       │
                       ▼
                 执行任务 B
                       │
                 await 等待
                       │
                       ▼
                 执行任务 C
                       │
                 await 等待
                       │
                       ▼
              等待任务变为就绪
                       │
                       ▼
                 恢复任务 C
                       │
                 恢复任务 B
                       │
                 恢复任务 A
```

事件循环不断检查哪些任务可以继续执行，并在任务主动让出执行权时调度其他任务。

需要注意，协程遇到 `await` 不一定发生切换。如果等待的对象已经完成，就可能立即继续执行。

#### 为什么协程适合高并发？

线程需要操作系统调度，并且每个线程有自己的执行栈等资源。

协程通常由事件循环在一个线程中进行调度，避免大量线程带来的资源开销。

```text
传统线程方案：

1000 个网络请求
      ↓
大量线程或有限线程池
      ↓
等待与线程调度

异步方案：

1000 个网络请求
      ↓
1000 个协程任务
      ↓
一个事件循环调度
```

不过，协程数量也不是无限的，仍然需要考虑内存、连接池、API 限流等约束。

### 21.3 同步阻塞函数与异步函数

这是实际开发中最容易犯错的地方。

错误写法：

```python
import asyncio
import time

async def task():

    time.sleep(3)
```

虽然使用了 `async def`，但是 `time.sleep()` 会阻塞当前线程。

假设事件循环只有一个线程：

```text
协程 A：time.sleep(3)
              │
              ▼
       整个线程被阻塞
              │
协程 B：无法执行
协程 C：无法执行
```

正确写法：

```python
async def task():

    await asyncio.sleep(3)
```

```text
协程 A：await sleep(3)
              │
          暂停协程 A
              │
              ▼
协程 B：继续执行
协程 C：继续执行
```

**给函数加上 async，并不会自动使内部代码变成非阻塞代码。**

同样的问题：

```python
async def search():

    response = requests.get(url)

    return response.text
```

`requests.get()` 是同步阻塞调用。

异步 HTTP 客户端可以写成：

```python
import httpx

async def search():

    async with httpx.AsyncClient() as client:

        response = await client.get(url)

        return response.text
```

真实项目中通常还会复用 HTTP 客户端和连接池。

### 21.4 await 不等于并发

观察下面的代码：

```python
import asyncio
import time

async def task(name):

    await asyncio.sleep(2)

    return name

async def main():

    start = time.perf_counter()

    a = await task("A")

    b = await task("B")

    c = await task("C")

    print(time.perf_counter() - start)

asyncio.run(main())
```

总耗时约为 6 秒。

虽然使用了异步函数，但当前 main 协程每次都等待上一个任务完成后才开始下一个。

```text
任务 A  ██████
任务 B        ██████
任务 C              ██████

总耗时：6 秒
```

如果希望三个任务并发执行：

```python
async def main():

    results = await asyncio.gather(
        task("A"),
        task("B"),
        task("C")
    )

    print(results)
```

```text
任务 A  ██████
任务 B  ██████
任务 C  ██████

总耗时：约 2 秒
```

这是必须掌握的区别：

```python
# 顺序执行

a = await task_a()
b = await task_b()
```

```python
# 并发执行

a, b = await asyncio.gather(
    task_a(),
    task_b()
)
```

当然，如果任务 B 依赖任务 A 的结果，就必须保持相应的执行顺序。

### 21.5 Coroutine、Task 与 Future

这三个概念在框架源码中非常常见。

#### Coroutine：协程对象

描述可以被暂停和恢复执行的计算过程。

```python
async def work():
    return 100

coro = work()
```

此时只是创建了协程对象。

#### Task：被调度执行的协程

```python
task = asyncio.create_task(work())
```

Task 将协程包装起来，并安排事件循环执行它。

```python
async def main():

    task = asyncio.create_task(work())

    print("执行其他逻辑")

    result = await task

    print(result)
```

在通常的调度方式下，任务会在事件循环获得机会时开始执行。

#### Future：未来的结果

Future 表示一个尚未完成、未来可以提供结果或异常的操作。

```python
async def main():

    loop = asyncio.get_running_loop()

    future = loop.create_future()

    future.set_result(100)

    print(await future)
```

实际开发很少手动创建 Future，通常由底层库和事件循环使用。

三者关系：

```text
Coroutine
    │
    │ asyncio.create_task()
    ▼
   Task
    │
    ├── 调度协程
    ├── 保存执行状态
    ├── 保存返回结果或异常
    └── 提供取消机制
```

| 对象 | 主要作用 |
|--------|--------|
| Coroutine | 描述异步执行逻辑 |
| Task | 调度协程并管理其执行状态 |
| Future | 表示尚未完成的异步结果 |

Task 是 Future 的一种特殊形式。

### 21.6 asyncio.gather

`gather()` 用于并发执行多个可等待对象，并收集结果。

```python
async def search(query):

    await asyncio.sleep(1)

    return f"结果：{query}"

async def main():

    results = await asyncio.gather(

        search("Python"),

        search("Agent"),

        search("RAG")

    )

    print(results)
```

输出：

```python
[
    "结果：Python",
    "结果：Agent",
    "结果：RAG"
]
```

需要注意，返回结果按照传入顺序排列，而不是完成顺序。

#### gather 如何处理异常？

默认情况下，如果某个任务抛出异常，`gather()` 会将异常传播给等待它的调用方，但不会因此自动取消其他任务。

如果希望保留每个任务的结果和异常：

```python
results = await asyncio.gather(
    task_a(),
    task_b(),
    task_c(),
    return_exceptions=True
)
```

可能返回：

```python
[
    "任务A成功",
    TimeoutError("任务B超时"),
    "任务C成功"
]
```

可以逐个检查：

```python
for result in results:

    if isinstance(result, BaseException):

        print("执行失败", result)

    else:

        print("执行成功", result)
```

这在并行工具调用中很实用。

```text
Agent 同时发起三个工具调用
              │
       asyncio.gather()
              │
   ┌──────────┼──────────┐
   ▼          ▼          ▼
 网络搜索    知识库      数据库
   成功       超时        成功
   │          │          │
   └──────────┼──────────┘
              ▼
     保留两个成功结果
     单独处理失败任务
```

### 21.7 asyncio.as\_completed

如果不希望等待所有任务结束，而是希望谁先完成就先处理谁，可以使用 `as_completed()`。

```python
async def task(name, delay):

    await asyncio.sleep(delay)

    return name

async def main():

    tasks = [
        task("A", 3),
        task("B", 1),
        task("C", 2)
    ]

    for future in asyncio.as_completed(tasks):

        result = await future

        print(result)

asyncio.run(main())
```

输出：

```text
B
C
A
```

区别：

```text
gather：

A：█████████
B：███
C：██████
           │
           ▼
     返回 [A, B, C]

as_completed：

A：█████████ → 返回 A
B：███       → 返回 B
C：██████    → 返回 C

返回顺序：B → C → A
```

Agent 多工具并发执行时，如果需要将完成事件立即推送给前端，这种方式非常有用。

### 21.8 TaskGroup 与结构化并发

Python 3.11 引入了 `asyncio.TaskGroup`。

```python
async def main():

    async with asyncio.TaskGroup() as group:

        t1 = group.create_task(task_a())

        t2 = group.create_task(task_b())

        t3 = group.create_task(task_c())

    print(t1.result())
    print(t2.result())
    print(t3.result())
```

退出 `async with` 时，会等待任务组内所有任务完成。

如果其中某个任务发生普通异常，TaskGroup 会取消其他尚未完成的任务，等待清理，并传播相应异常。

```text
TaskGroup
│
├── Task A：执行成功
├── Task B：发生异常
└── Task C：收到取消请求
```

这称为结构化并发（Structured Concurrency）。

核心思想是：**子任务的生命周期应该由明确的父级作用域管理，而不是随意创建后无人负责。**

| 方法 | 特点 | 适用场景 |
|--------|--------|--------|
| `await` | 顺序等待 | 有依赖关系的步骤 |
| `create_task()` | 独立调度任务 | 需要灵活控制生命周期 |
| `gather()` | 并发收集全部结果 | 独立工具调用 |
| `as_completed()` | 谁先完成先处理谁 | 实时结果推送 |
| `TaskGroup` | 统一管理子任务生命周期 | 整体成功或失败的任务组 |

---

## 异步工程实践

前一章解决了协程如何执行，本章解决如何构建可靠的异步 Agent 服务。

### 22.1 Semaphore 并发限制

假设系统有 1000 个模型请求：

```python
await asyncio.gather(
    *[call_llm(i) for i in range(1000)]
)
```

如果不做限制，可能瞬间产生大量请求，导致 API 限流、连接池耗尽和服务资源紧张。

可以使用信号量 Semaphore：

```python
import asyncio

semaphore = asyncio.Semaphore(5)

async def call_model(prompt):

    async with semaphore:

        result = await llm_request(prompt)

        return result
```

这样最多只有 5 个任务同时进入受保护区域。

```text
待执行任务：

[A] [B] [C] [D] [E] [F] [G] [H]
              │
              ▼
       Semaphore(3)
        ┌─────────┐
        │ 许可 1  │ → A
        │ 许可 2  │ → B
        │ 许可 3  │ → C
        └─────────┘

D、E、F、G、H 等待

A 完成并释放许可
        │
        ▼
D 获得许可，开始执行
```

#### Semaphore 与 Lock 的区别

| 对象 | 同时允许进入的任务数 |
|--------|--------|
| Lock | 1 |
| Semaphore(5) | 最多 5 |
| Semaphore(10) | 最多 10 |

需要进一步区分两个概念：

- **并发限制**：同时允许多少请求正在执行。
- **速率限制**：每秒或每分钟允许发起多少请求。

例如 Semaphore(5) 并不意味着每秒只能发送 5 个请求。

模型供应商的 RPM、TPM 限制还需要额外的速率控制机制。

### 22.2 异步超时控制

Agent 不能无限等待一个工具返回结果。

```python
async def tool():

    await asyncio.sleep(10)

    return "success"
```

设置超时：

```python
async def main():

    try:

        result = await asyncio.wait_for(
            tool(),
            timeout=3
        )

    except TimeoutError:

        print("工具调用超时")
```

Python 3.11 及以上也可以使用：

```python
async def main():

    try:

        async with asyncio.timeout(3):

            result = await tool()

    except TimeoutError:

        print("工具调用超时")
```

真实 Agent 中通常会设计多级超时。

```text
Agent Run 总超时：120s
│
├── 模型调用超时：30s
│
├── 网络搜索超时：10s
│
├── 知识库检索超时：5s
│
└── 数据库访问超时：3s
```

这里的时间仅作为设计示例。

需要注意，asyncio 的超时通常通过取消机制实现，等待任务清理可能使实际返回时间超过指定期限。它也无法强行中断阻塞事件循环的普通同步代码。

### 22.3 任务取消 Cancellation

假设用户在 Agent 执行过程中点击了停止按钮。

首先可以对对应 Task 发出取消请求：

```python
import asyncio

async def run_agent():

    try:

        while True:

            print("Agent 执行中")

            await asyncio.sleep(1)

    finally:

        print("清理运行资源")

async def main():

    task = asyncio.create_task(run_agent())

    await asyncio.sleep(3)

    task.cancel()

    try:

        await task

    except asyncio.CancelledError:

        print("Agent 已取消")

asyncio.run(main())
```

执行过程：

```text
用户点击停止
      │
      ▼
Task.cancel()
      │
      ▼
向协程发出取消请求
      │
      ▼
CancelledError
      │
      ▼
finally 清理资源
      │
      ▼
任务进入取消终态
```

取消通常是协作式的，不是强制瞬间终止所有代码。

如果协程捕获了 `CancelledError`，通常应该在完成必要清理后继续抛出异常。

```python
except asyncio.CancelledError:

    await cleanup()

    raise
```

否则可能破坏上层的超时控制和 TaskGroup 的生命周期管理。

#### Agent 工程中的关键问题

取消本地任务不等于取消已经发出的外部操作。

```text
Agent 发出数据库写入请求
           │
           ▼
数据库完成写入
           │
           ▼
本地 Agent 被取消
           │
           ▼
外部写入不会自动撤销
```

因此，对于有副作用的工具，任务取消、状态对账、幂等性、补偿操作是不同层面的问题。

这与你的 AgentHub 项目中审批执行、动作状态以及恢复机制的设计直接相关。

### 22.4 异步锁 asyncio.Lock

很多人认为 asyncio 通常运行在单线程中，因此不需要锁。

这是错误的。

因为多个协程可能在 `await` 位置交替执行，仍然可能产生竞态条件。

```python
import asyncio

counter = 0

async def increment():

    global counter

    value = counter

    await asyncio.sleep(0)

    counter = value + 1

async def main():

    await asyncio.gather(
        *[increment() for _ in range(100)]
    )

    print(counter)

asyncio.run(main())
```

这个例子通常会输出 `1`，而不是 `100`。

原因是所有任务读取初始值之后主动让出执行权，随后都基于同一个初始值更新。

解决方法：

```python
counter = 0

lock = asyncio.Lock()

async def increment():

    global counter

    async with lock:

        value = counter

        await asyncio.sleep(0)

        counter = value + 1
```

结果为：

```text
100
```

对比：

| 锁 | 使用环境 | 使用方式 |
|--------|--------|--------|
| `threading.Lock` | 多线程 | `with lock` |
| `asyncio.Lock` | 同一事件循环的协程 | `async with lock` |
| `multiprocessing.Lock` | 需要协调的多进程 | `with lock` |
| 数据库锁、分布式锁 | 多服务、多进程共享资源 | 取决于具体实现 |

不要在协程中随意使用阻塞式线程锁并跨 `await` 持有，否则可能阻塞整个事件循环甚至造成死锁。

同时，`asyncio.Lock` 无法保护其他进程或其他线程中的共享业务状态。

### 22.5 asyncio.Queue 异步任务队列

异步队列适合生产者-消费者模型。

```python
import asyncio

async def worker(queue):

    while True:

        task = await queue.get()

        try:

            print(f"正在处理：{task}")

            await asyncio.sleep(1)

        finally:

            queue.task_done()

async def main():

    queue = asyncio.Queue(maxsize=10)

    workers = [
        asyncio.create_task(worker(queue))
        for _ in range(3)
    ]

    for i in range(10):

        await queue.put(f"任务{i}")

    await queue.join()

    for task in workers:

        task.cancel()

    await asyncio.gather(
        *workers,
        return_exceptions=True
    )

asyncio.run(main())
```

运行架构：

```text
              Producer
                  │
        await queue.put()
                  │
                  ▼
       ┌───────────────────┐
       │    asyncio.Queue  │
       │ [T1][T2][T3][T4]   │
       └─────────┬─────────┘
                 │
         await queue.get()
                 │
      ┌──────────┼──────────┐
      ▼          ▼          ▼
   Worker 1   Worker 2   Worker 3
      │          │          │
      └──────────┼──────────┘
                 ▼
           task_done()
```

`maxsize` 可以限制积压任务数量。

当队列满时：

```python
await queue.put(task)
```

生产者会等待队列出现可用空间。这是一种反压（Backpressure）机制，避免生产速度长期超过消费速度。

Agent 服务中的典型应用是后台任务调度、RAG 文档处理、批量评测、工具任务分发以及事件流缓冲。

不过，`asyncio.Queue` 是进程内存中的队列，不具备持久化能力。如果需要跨进程调度或服务重启后的任务恢复，需要引入数据库、消息队列等基础设施。

### 22.6 同步代码如何接入异步系统？

很多第三方库没有异步接口，例如部分文件处理库、旧版 SDK 和阻塞式 HTTP 客户端。

如果直接使用：

```python
async def run():

    result = blocking_function()
```

就可能阻塞事件循环。

可以使用 `asyncio.to_thread()`：

```python
import asyncio
import time

def blocking_function():

    time.sleep(3)

    return "success"

async def main():

    result = await asyncio.to_thread(
        blocking_function
    )

    print(result)
```

结构：

```text
Event Loop 主线程
       │
       │ asyncio.to_thread()
       ▼
    线程池
       │
执行同步阻塞函数
       │
       ▼
返回执行结果
       │
       ▼
原协程恢复执行
```

传递参数：

```python
result = await asyncio.to_thread(
    search,
    "Python",
    limit=5
)
```

这是 Agent 工具适配层非常实用的功能。

```python
import inspect
import asyncio

async def execute_tool(func, **kwargs):

    if inspect.iscoroutinefunction(func):

        return await func(**kwargs)

    return await asyncio.to_thread(
        func,
        **kwargs
    )
```

这样便能初步统一同步工具和异步工具的执行方式。

这个示例主要处理普通同步函数和协程函数，实际工具注册还可以通过显式声明执行类型来处理更复杂的可调用对象。

特别注意，取消等待 `to_thread()` 的协程，通常无法强制终止已经开始运行的同步线程函数。因此，不可信代码执行仍然需要独立的进程与沙箱控制。

### 22.7 异步生成器 async generator

第二阶段学习过普通生成器：

```python
def generate():

    yield 1

    yield 2
```

使用：

```python
for value in generate():

    print(value)
```

异步生成器同时使用 `async def` 和 `yield`：

```python
import asyncio

async def generate():

    for i in range(3):

        await asyncio.sleep(1)

        yield i
```

使用 `async for`：

```python
async def main():

    async for value in generate():

        print(value)

asyncio.run(main())
```

输出：

```text
第 1 秒：0
第 2 秒：1
第 3 秒：2
```

| 类型 | 定义方式 | 消费方式 |
|--------|--------|--------|
| 普通函数 | def + return | 直接调用 |
| 生成器函数 | def + yield | for |
| 协程函数 | async def + return | await |
| 异步生成器函数 | async def + yield | async for |

这是 AI Agent 流式输出的基础。

例如：

```python
async def stream_agent(prompt):

    async for chunk in model.astream(prompt):

        yield chunk
```

```text
远程 LLM
    │
    │ 持续返回数据块
    ▼
模型异步客户端
    │
    │ async for
    ▼
Agent 异步生成器
    │
    │ yield
    ▼
FastAPI StreamingResponse
    │
    ▼
SSE / HTTP 流式传输
    │
    ▼
前端逐步显示内容
```

Agent 还可以流式返回不同类型的事件：

```python
async def run_agent(prompt):

    yield {
        "event": "started"
    }

    result = await search_tool(prompt)

    yield {
        "event": "tool_result",
        "data": result
    }

    async for chunk in model.astream(result):

        yield {
            "event": "token",
            "data": chunk
        }

    yield {
        "event": "finished"
    }
```

这比单纯流式返回模型文本更加符合真实 Agent Runtime 的需求。

### 22.8 异步上下文管理器

普通上下文管理器：

```python
with open("data.txt") as f:

    content = f.read()
```

异步上下文管理器：

```python
async with resource:

    await resource.execute()
```

对应的魔术方法：

```python
class AsyncResource:

    async def __aenter__(self):

        print("获取资源")

        return self

    async def __aexit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        print("释放资源")
```

使用：

```python
async def main():

    async with AsyncResource():

        print("使用资源")
```

实际开发中：

```python
async with httpx.AsyncClient() as client:

    response = await client.get(url)
```

或者：

```python
async with database.transaction():

    await database.execute(...)
```

异步上下文管理器的核心价值在于，获取和释放资源本身也可以是异步操作。

| 普通协议 | 异步协议 |
|--------|--------|
| `__iter__` | `__aiter__` |
| `__next__` | `__anext__` |
| `__enter__` | `__aenter__` |
| `__exit__` | `__aexit__` |
| for | async for |
| with | async with |

### 22.9 异常重试与指数退避

网络请求和模型 API 不一定每次都成功，可能因为超时或临时网络故障而失败。

最简单的异步重试：

```python
import asyncio

async def retry(func, max_attempts=3):

    for attempt in range(max_attempts):

        try:

            return await func()

        except (TimeoutError, ConnectionError):

            if attempt == max_attempts - 1:

                raise

            await asyncio.sleep(
                2 ** attempt
            )
```

等待时间逐渐增加：

```text
第一次执行失败
      │
   等待 1s
      │
第二次执行失败
      │
   等待 2s
      │
第三次执行失败
      │
   抛出异常
```

这就是指数退避（Exponential Backoff）。

真实系统中通常还会加入随机抖动（Jitter），避免大量失败请求在同一时间重新发起。

并不是所有异常都适合重试。

| 异常或错误 | 是否适合重试 |
|--------|--------|
| 临时网络错误 | 通常可以 |
| 服务端临时不可用 | 通常可以 |
| HTTP 429 限流 | 等待后视情况重试 |
| 参数校验失败 | 通常不可以 |
| 权限不足 | 通常不可以 |
| API Key 错误 | 通常不可以 |
| 写入操作结果未知 | 应先确认状态或依靠幂等机制 |

尤其是 Agent 中的写操作：

```text
工具：创建订单

第一次调用
    │
服务器成功创建订单
    │
响应在网络中丢失
    │
Agent 认为超时
    │
自动重试
    │
再次创建订单
```

这就是为什么真实 Agent Runtime 不能简单地给所有工具添加 `@retry`。

---

## HTTP 与 API 基础

### 16.1 请求组成

HTTP 是客户端与服务端之间传输数据的协议：**客户端发请求，服务端回响应**。调用模型 API 的本质，就是向一个 HTTP 地址发送请求并解析响应。先记住这个模型，再去记方法、状态码这些细节。

HTTP 请求包括：方法、URL、Headers、Query、Body。常见方法：

- GET：读取；
- POST：创建/执行；
- PUT：整体替换；
- PATCH：部分更新；
- DELETE：删除。

常见状态码：

| 状态码 | 含义 | 客户端处理 |
|---|---|---|
| 200/201 | 成功 | 解析结果 |
| 400 | 请求参数错误 | 修正请求，不盲目重试 |
| 401/403 | 认证/授权失败 | 检查凭据和权限 |
| 404 | 资源不存在 | 检查 ID/路径 |
| 409 | 状态冲突 | 根据业务处理幂等/版本 |
| 429 | 限流 | 读取重试提示，退避 |
| 500/502/503/504 | 服务/网关临时错误 | 有限重试或降级 |

### 16.2 使用 httpx

```python
import httpx

response = httpx.get(
    "https://httpbin.org/get",
    params={"q": "python"},
    timeout=10.0,
)
response.raise_for_status()
data = response.json()

print(response.status_code)  # 200
print(data["args"])  # {'q': 'python'}
```

联网时典型输出：

```text
200
{'q': 'python'}
```

生产中使用 `httpx.Client`/`AsyncClient` 复用连接，不要每次请求重新建立连接。

### 16.3 Timeout 不是一个数字那么简单

连接、读取、写入和连接池等待可以分别超时。没有超时的外部调用可能永久占用 Worker。

```python
import httpx

timeout = httpx.Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)

with httpx.Client(timeout=timeout) as client:
    # response = client.get("https://example.com")
    print(type(client).__name__)  # Client
```

输出：

```text
Client
```

### 16.4 认证和幂等

API Key 常通过 `Authorization: Bearer ...` 发送。不要放 Query、源码、日志或前端浏览器。

创建付款、任务等操作可能因网络超时被客户端重试。服务端应支持 Idempotency Key，避免同一逻辑执行两次。

---

## 17. 调用大模型 API

不同厂商 SDK 不同，但核心数据流相似：

```text
输入消息/内容 → HTTP/SDK → 模型服务
→ 文本/结构化输出/工具调用/流式事件
```

### 17.1 使用通用 HTTP 调用兼容接口

```python
import os
import httpx

API_URL = os.environ.get("MODEL_API_URL", "https://example.com/v1/responses")
API_KEY = os.environ.get("MODEL_API_KEY")

if not API_KEY:
    raise RuntimeError("请设置 MODEL_API_KEY")

payload = {
    "model": "your-model",
    "input": "用一句话解释 Python 生成器。",
}

with httpx.Client(timeout=60.0) as client:
    response = client.post(
        API_URL,
        headers={"Authorization": f"Bearer {API_KEY}"},
        json=payload,
    )
    response.raise_for_status()
    print(response.json())  # 返回 JSON 响应，结构由服务决定
```

输出结构取决于服务。`example.com` 是占位地址，运行前必须替换接口和模型名。

另一种常见格式是 `messages`：把对话历史按角色分组发送，适合多轮对话：

```python
payload = {
    "model": "your-model",
    "messages": [
        {"role": "system", "content": "你是一个乐于助人的助手。"},
        {"role": "user", "content": "用一句话解释生成器。"},
    ],
}
```

`system` 消息设定行为，`user` 是用户输入，`assistant` 是模型历史回复。不同厂商字段名略有差异，以官方文档为准。角色和 Token 的概念详见第 31 章。

### 17.2 不要假定输出永远是字符串

现代模型可能返回：文本块、图片、音频、引用、工具调用和拒答。应按 Schema/事件类型解析，而不是直接访问猜测字段。

```python
response = {
    "items": [
        {"type": "text", "text": "答案"},
        {"type": "tool_call", "name": "search", "arguments": {"q": "Python"}},
    ]
}

for item in response["items"]:
    match item:
        case {"type": "text", "text": text}:
            print("TEXT:", text)  # TEXT: 答案
        case {"type": "tool_call", "name": name, "arguments": arguments}:
            print("TOOL:", name, arguments)  # TOOL: search {'q': 'Python'}
```

输出：

```text
TEXT: 答案
TOOL: search {'q': 'Python'}
```

### 17.3 结构化输出

让模型输出 JSON Schema 能减少格式漂移，但必须继续做业务校验。

```python
from dataclasses import dataclass
import json

@dataclass
class Classification:
    label: str
    confidence: float

raw = '{"label":"positive","confidence":0.91}'
data = json.loads(raw)
result = Classification(**data)

if not 0 <= result.confidence <= 1:
    raise ValueError("confidence 越界")

print(result)  # Classification(label='positive', confidence=0.91)
```

输出：

```text
Classification(label='positive', confidence=0.91)
```

真实项目优先使用 Pydantic 等运行时校验，而不是直接 `**data`。

### 17.4 请求 ID、模型版本与评估

记录请求 ID、模型、版本、延迟、Token、费用和错误类型，但不要记录未经脱敏的 Prompt、Secret 或个人信息。模型行为会变化，重要应用应固定模型版本并建立回归评测。

### 17.5 本章练习

1. 用 httpx 调用一个真实的模型 API（或本地 mock 服务），分别用 `input` 和 `messages` 两种格式请求，观察响应差异；
2. 把“提取响应文本”封装成函数，返回 `(text, error)` 元组；
3. 手动构造一个 `items` 列表（包含 `text` 和 `tool_call` 两种类型），用 `match/case` 解析并打印；
4. 调用一次真实 API，打印 `usage` 字段（Token 数）并估算费用。

---

## 18. 数据校验：Pydantic

Pydantic 根据类型标注校验、转换和序列化外部数据。它常用于 FastAPI、配置和模型结构化输出。

```python
from typing import Literal
from pydantic import BaseModel, Field, ValidationError

class GenerationRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=10_000)
    temperature: float = Field(default=0.0, ge=0, le=2)
    mode: Literal["fast", "quality"] = "fast"

request = GenerationRequest.model_validate({
    "prompt": "你好",
    "temperature": "0.7",  # 可按规则转换为 float
})

print(request)  # prompt='你好' temperature=0.7 mode='fast'
print(request.model_dump())  # {'prompt': '你好', 'temperature': 0.7, 'mode': 'fast'}

try:
    GenerationRequest(prompt="", temperature=5)
except ValidationError as exc:
    print("字段错误数：", exc.error_count())  # 字段错误数： 2
```

输出：

```text
prompt='你好' temperature=0.7 mode='fast'
{'prompt': '你好', 'temperature': 0.7, 'mode': 'fast'}
字段错误数： 2
```

### 18.1 严格模式

自动转换很方便，也可能掩盖上游类型错误。关键字段可启用严格验证。

### 18.2 Pydantic 与 dataclass

- dataclass：内部可信数据对象，标准库、开销较小；
- Pydantic：外部 JSON、环境变量、API 请求，需要运行时校验和 Schema。

---

## 19. 使用 FastAPI 编写 AI 服务

安装并启动：

```powershell
python -m pip install fastapi "uvicorn[standard]"
uvicorn app:app --reload
```

`app.py`：

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Demo AI API")

class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=5_000)

class GenerateResponse(BaseModel):
    text: str
    input_length: int

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

@app.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest) -> GenerateResponse:
    if "forbidden" in request.prompt.lower():
        raise HTTPException(status_code=400, detail="不允许的输入")

    # 实际项目在此 await 异步模型客户端
    return GenerateResponse(
        text=f"Echo: {request.prompt}",
        input_length=len(request.prompt),
    )
```

调用：

```powershell
curl -X POST http://127.0.0.1:8000/generate `
  -H "Content-Type: application/json" `
  -d '{"prompt":"hello"}'
```

输出：

```json
{"text":"Echo: hello","input_length":5}
```

### 19.1 `def` 还是 `async def`

- 异步 HTTP/数据库/模型 SDK：使用 `async def` 并 `await`；
- 阻塞库：普通 `def` 可由 FastAPI 线程池运行，或显式 `asyncio.to_thread()`；
- CPU 密集推理：不要在事件循环中直接运行，使用进程、独立模型 Worker 或推理服务。

把同步阻塞 SDK 写进 `async def` 会卡住事件循环，降低所有并发请求性能。

### 19.2 生命周期与共享客户端

HTTP Client、数据库连接池和模型应在应用启动时创建、关闭时释放，而不是每请求创建。多 Worker 部署时，每个进程都有独立内存，不能假设 Python 全局变量跨进程共享。

### 19.3 API 必需的工程控制

- 认证与授权；
- 输入大小限制；
- Timeout、限流和并发上限；
- 请求 ID 与结构化日志；
- 健康检查和就绪检查；
- 错误映射与脱敏；
- 指标和 Trace；
- 优雅关闭。

---

## 流式响应与生成器

流式模型常使用 Server-Sent Events（SSE）或 WebSocket。客户端不能假设每个网络分块恰好是一条完整 JSON 事件，需要按协议分帧。

### 25.1 同步生成器模拟流式 Token

```python
from collections.abc import Iterator
from time import sleep

def stream_text() -> Iterator[str]:
    for token in ["Hello", ", ", "world", "!"]:
        sleep(0.02)
        yield token

for token in stream_text():
    print(token, end="", flush=True)  # 依次输出：Hello, world!（不换行）
print()  # 换行
```

输出逐步出现：

```text
Hello, world!
```

### 25.2 异步生成器

```python
import asyncio
from collections.abc import AsyncIterator

async def stream_tokens() -> AsyncIterator[str]:
    for token in ["A", "I", "!"]:
        await asyncio.sleep(0.02)
        yield token

async def main() -> None:
    output = []
    async for token in stream_tokens():
        output.append(token)  # output 依次变为 ['A']、['A', 'I']、['A', 'I', '!']
    print("".join(output))  # AI!

asyncio.run(main())
```

输出：

```text
AI!
```

### 25.3 流式错误处理

HTTP 200 只表示流成功建立，流中途仍可能出现错误或不完整结束。需要处理：

- 事件类型和结束事件；
- 增量文本与工具调用参数；
- 心跳与空行；
- 客户端断开和取消；
- 部分结果是否可保存；
- 中途错误和重试是否会重复输出。

---

## 26. AI 数据处理常用工具

### 26.1 NumPy 数组与广播

```python
import numpy as np

vectors = np.array([[1.0, 2.0], [3.0, 4.0]])
mean = vectors.mean(axis=0)
centered = vectors - mean

print(mean)  # [2. 3.]
print(centered)  # [[-1. -1.] / [ 1.  1.]]
```

输出：

```text
[2. 3.]
[[-1. -1.]
 [ 1.  1.]]
```

`axis=0` 按行汇总得到每列统计。广播会自动扩展兼容维度，但 Shape 错误可能悄悄产生非预期结果。

### 26.2 余弦相似度

```python
import numpy as np

def cosine(a: np.ndarray, b: np.ndarray) -> float:
    denominator = np.linalg.norm(a) * np.linalg.norm(b)
    if denominator == 0:
        raise ValueError("零向量没有余弦方向")
    return float(np.dot(a, b) / denominator)

print(round(cosine(np.array([1, 0]), np.array([1, 1])), 3))  # 0.707
```

输出：

```text
0.707
```

### 26.3 Pandas 的适用边界

Pandas 适合内存内表格分析和清洗。大于单机内存、需要并行 ETL 时可使用 Polars、DuckDB、Spark、Ray Data 等，但先确认真正瓶颈。

```python
import pandas as pd

df = pd.DataFrame({
    "model": ["a", "a", "b"],
    "latency_ms": [100, 120, 80],
})

print(df.groupby("model")["latency_ms"].mean())  # a 110.0 / b 80.0（dtype: float64）
```

输出：

```text
model
a    110.0
b     80.0
Name: latency_ms, dtype: float64
```

### 26.4 Token 与批处理预算

不要只按字符数量估计模型输入。不同语言和 Tokenizer 的 Token 比例不同。模型 SDK/Tokenizer 应负责精确计数，并为系统提示、工具结果和输出留预算。

---

## 27. 配置、日志与 Secret

### 27.1 环境变量

```python
import os

api_key = os.environ.get("MODEL_API_KEY")
timeout = float(os.environ.get("MODEL_TIMEOUT", "30"))

print(timeout)  # 30.0
print(api_key is None)  # True
```

未设置 Key 时输出可能为：

```text
30.0
True
```

环境变量都是字符串，需要校验和转换。`.env` 适合本地开发且必须加入 `.gitignore`；生产使用 Secret Manager/Kubernetes Secret 等受控方案。

### 27.2 logging

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("ai_service")

logger.info("request_completed", extra={"request_id": "r-1"})
```

典型输出包含时间：

```text
2026-01-01 12:00:00,000 INFO ai_service request_completed
```

生产优先结构化 JSON 日志。不得记录 API Key、Authorization Header、完整个人数据和未经批准的 Prompt。

### 27.3 配置优先级

常见优先级：默认值 < 配置文件 < 环境变量 < CLI 参数。启动时打印脱敏后的最终配置，避免“不知道当前用了哪个参数”。

---

## 28. 测试、Mock 与质量工具

### 28.1 pytest

业务函数：

```python
def normalize_score(value: float) -> float:
    if not 0 <= value <= 100:
        raise ValueError("score 必须在 0～100")
    return value / 100
```

测试：

```python
import pytest

def test_normalize_score() -> None:
    assert normalize_score(75) == 0.75

def test_normalize_score_rejects_invalid() -> None:
    with pytest.raises(ValueError, match="0～100"):
        normalize_score(101)
```

运行：

```powershell
pytest -q
```

输出示例：

```text
2 passed
```

### 28.2 Mock 外部 API

测试不应真实消耗模型费用，也不应依赖网络稳定性。把 Client 通过参数注入，测试中提供 Fake：

```python
from typing import Protocol

class TextClient(Protocol):
    def generate(self, prompt: str) -> str: ...

class FakeClient:
    def generate(self, prompt: str) -> str:
        return "fixed-response"

def answer(prompt: str, client: TextClient) -> str:
    return client.generate(prompt)

print(answer("hello", FakeClient()))  # fixed-response
```

输出：

```text
fixed-response
```

### 28.3 AI 应用测试层次

- 普通单元测试：校验解析、权限、预算、重试；
- Schema 测试：模型输出能否解析；
- Tool 测试：参数、幂等和错误码；
- 轨迹测试：是否选择正确工具；
- 模型评测集：质量、事实性、安全；
- 集成测试：真实模型少量运行；
- 负载测试：并发、超时和资源。

### 28.4 质量工具

- Ruff：Lint 和格式化；
- mypy/Pyright：静态类型检查；
- pytest：测试；
- coverage：覆盖率；
- pre-commit：提交前自动检查。

工具不能证明业务正确，但可以消除大量低级错误。

---

## 29. AI 项目结构

```text
ai-service/
├─ pyproject.toml
├─ README.md
├─ .env.example
├─ src/
│  └─ ai_service/
│     ├─ __init__.py
│     ├─ main.py          # FastAPI 入口
│     ├─ config.py        # 配置与 Secret 引用
│     ├─ schemas.py       # Pydantic 请求/响应
│     ├─ clients.py       # 模型、向量库、外部 API
│     ├─ services.py      # 业务编排
│     ├─ tools.py         # Agent 工具
│     └─ observability.py # 日志、指标、Trace
└─ tests/
   ├─ test_services.py
   └─ test_api.py
```

### 29.1 分层原则

- API 层负责 HTTP，不承担复杂业务；
- Service 层组织业务规则；
- Client 层封装外部依赖；
- Schema 定义边界数据；
- Domain 对象表达内部状态；
- 配置、日志和指标是横切能力；
- 测试通过依赖注入替换外部模型。

### 29.2 不要过早抽象

一个文件能清楚表达的小项目不必立即拆十层。随着职责稳定再拆分。抽象应减少重复和耦合，而不是增加文件数量。

---

## 30. 完整小项目：并发模型客户端

目标：并发处理多个 Prompt，同时限制并发、设置超时、重试临时错误，并保持输出顺序。示例使用模拟调用，可直接运行且不消耗 API。

```python
import asyncio
import random
from dataclasses import dataclass

class TemporaryModelError(RuntimeError):
    pass

@dataclass(frozen=True)
class Result:
    prompt: str
    text: str | None
    error: str | None = None

class DemoModelClient:
    async def generate(self, prompt: str) -> str:
        await asyncio.sleep(0.03)
        if prompt == "retry" and random.random() < 0.5:
            raise TemporaryModelError("临时限流")
        return prompt.upper()

async def generate_with_retry(
    client: DemoModelClient,
    prompt: str,
    semaphore: asyncio.Semaphore,
    max_attempts: int = 3,
) -> Result:
    async with semaphore:
        for attempt in range(max_attempts):
            try:
                async with asyncio.timeout(1.0):
                    text = await client.generate(prompt)
                return Result(prompt=prompt, text=text)
            except TemporaryModelError as exc:
                if attempt == max_attempts - 1:
                    return Result(prompt=prompt, text=None, error=str(exc))
                await asyncio.sleep(0.02 * 2**attempt)
            except TimeoutError:
                return Result(prompt=prompt, text=None, error="timeout")

    return Result(prompt=prompt, text=None, error="unexpected")

async def main() -> None:
    random.seed(1)
    client = DemoModelClient()
    semaphore = asyncio.Semaphore(2)
    prompts = ["hello", "python", "retry", "agent"]

    results = await asyncio.gather(*(
        generate_with_retry(client, prompt, semaphore)
        for prompt in prompts
    ))

    for result in results:
        print(result)  # 共 4 行，如 Result(prompt='hello', text='HELLO', error=None)

asyncio.run(main())
```

典型输出：

```text
Result(prompt='hello', text='HELLO', error=None)
Result(prompt='python', text='PYTHON', error=None)
Result(prompt='retry', text='RETRY', error=None)
Result(prompt='agent', text='AGENT', error=None)
```

这个小项目体现了 AI API 客户端最常用的组合：

- dataclass 表达结果；
- 自定义异常区分可重试错误；
- Async Client 处理 I/O；
- Semaphore 控制并发；
- Timeout 限制等待；
- 指数退避；
- `gather` 保持与输入相同的结果顺序；
- 单个请求失败不会让所有请求丢失。

真实项目还要加入认证、连接池、请求 ID、Token/费用预算、429 `Retry-After`、日志脱敏、取消传播和指标。

---

## 31. 理解大模型 API 的核心概念

调用模型 API 之前，先理解几个高频概念。它们出现在几乎所有模型的文档、账单和报错里。

### 31.1 Token：模型计数的最小单位

模型不直接按“字符”理解文本，而是按 Token 计数。Token 可以近似理解为“词的碎片”：

- 英文大约 1 个词 ≈ 1~2 个 Token（例如 `"Hello"` 约 1~2 个 Token）；
- 中文通常 1 个字 ≈ 1~2 个 Token，所以同样的内容，中文往往比英文更“贵”；
- Token 数决定费用和上下文窗口占用，不要用 `len(text)` 代替 Token 计数。

```python
# 粗略估算，仅用于预算；精确计数要用厂商的 Tokenizer 或 SDK
def rough_tokens(text: str) -> int:
    return max(1, len(text) // 2)  # 中文场景的粗估
```

厂商 SDK 或 Tokenizer 会给出精确数字，例如响应中的 `usage` 字段：

```json
{"prompt_tokens": 12, "completion_tokens": 34, "total_tokens": 46}
```

### 31.2 上下文窗口（Context Window）

上下文窗口是模型一次能“看到”的 Token 总量（输入 + 输出）。例如 128K 窗口表示输入和输出合计不能超过约 128K Token，超出会报错或截断。

实际开发时，要为以下内容预留预算：

- 系统提示（system prompt）和工具定义；
- 对话历史（多轮消息会累积）；
- 检索到的文档片段（RAG，见第 32 章）；
- 模型输出本身。

所以长对话通常要**截断或压缩历史**，而不是无限追加。

### 31.3 messages：角色与对话结构

大多数聊天模型接收一个消息列表，每条消息有角色：

| 角色 | 作用 | 示例 |
|---|---|---|
| system | 设定行为、风格和约束 | `"你是 Python 老师，回答要简洁"` |
| user | 用户输入 | `"解释什么是生成器"` |
| assistant | 模型历史回复 | 多轮对话时回填 |
| tool | 工具执行结果 | 函数调用后返回给模型（见第 33 章） |

```python
messages = [
    {"role": "system", "content": "你是 Python 老师，回答要简洁。"},
    {"role": "user", "content": "解释什么是生成器。"},
    {"role": "assistant", "content": "生成器是按需产生值的函数，用 yield 暂停。"},
    {"role": "user", "content": "给一个例子。"},
]
```

调用模型时把整个列表发给服务端；保持角色顺序（system → user → assistant 交替），否则有些模型会报错或表现异常。

### 31.4 temperature 与 top_p：控制随机性

- `temperature` 越高，输出越多样、越“发散”；越低越确定、越可复现。取值范围通常 0~2，默认约 1；
- `top_p` 是另一种采样参数（核采样），与 temperature 二选一调整即可，不必同时微调；
- 需要稳定结果（解析、分类、代码）时用低温度（0~0.3）；需要创意写作时用较高温度。

### 31.5 输出长度、流式与费用

- `max_tokens`（或 `max_completion_tokens`）限制输出长度，防止模型无限生成；
- 流式（`stream: true`）让内容逐段到达，首字延迟更低，适合打字机效果（见第 25 章）；
- 费用 = 输入 Token × 输入单价 + 输出 Token × 输出单价，两者单价通常不同，输出更贵；
- 账单异常先查 `usage` 字段，再查是否有循环调用或历史消息无限累积。

### 31.6 函数调用（Function Calling / Tools）

除了返回文本，模型还能“提出要调用某个工具”，由你的程序执行后再把结果交给模型继续推理。这是 Agent 的基础，第 33 章会完整实现。

### 31.7 结构化输出与思考能力

- 结构化输出：用 JSON Schema 约束输出格式，适合需要程序解析的结果（见 17.3）；
- 推理模型：部分模型支持“思考过程”，会在回复前内部推理，通常更慢、更贵，但复杂任务更可靠。

> 记住一个原则：**模型输出永远是“可能出错”的数据**。把它当作外部输入来校验，而不是当作可信代码或事实。

### 31.8 本章练习

1. 用任意模型 API 打印一次调用的 `usage` 字段，核对 Token 数与你的估算；
2. 构造一段多轮 `messages`（system → user → assistant → user），观察不同模型对角色顺序的要求；
3. 把 `temperature` 分别设为 0 和 1.5，各生成 5 次，比较输出差异；
4. 说出 3 种“上下文窗口超限”的缓解方法（提示：截断、压缩、RAG）。

---

## 32. RAG 入门：用 Python 搭建文档问答

RAG（Retrieval-Augmented Generation，检索增强生成）解决“模型不知道你的私有资料”的问题：先从文档里检索相关内容，再连同问题一起交给模型回答。

### 32.1 整体流程

```mermaid
flowchart TD
    subgraph Offline["离线建库"]
        direction TB
        D1["文档"] --> D2["分块 (chunking)"]
        D2 --> D3["嵌入 (embedding)"]
        D3 --> D4["存入向量库"]
    end
    subgraph Online["在线问答"]
        direction TB
        Q1["用户问题"] --> Q2["嵌入"]
        Q2 --> Q3["检索最相似的块"]
        Q3 --> Q4["拼进 prompt"]
        Q4 --> Q5["模型生成答案"]
    end
```

可以先用“纯 Python + NumPy”实现一个最小版本，理解原理后再换专业向量库（如 FAISS、Chroma、Milvus）。

### 32.2 分块（Chunking）

模型一次能处理的内容有限，文档要先切成小块。常用策略：

- 按固定长度切分，相邻块重叠一部分（overlap），避免一句话被切断；
- 按段落、标题或语义切分，块内容更完整；
- 块大小要平衡：太大检索不精准，太小上下文不足，常见几百到一两千 Token。

```python
def chunk_text(text: str, size: int = 200, overlap: int = 20) -> list[str]:
    """按字符切分，带重叠。真实项目应优先按句子/段落边界切。"""
    chunks = []
    start = 0
    while start < len(text):
        chunks.append(text[start:start + size])  # 每轮追加一个块
        start += size - overlap  # 下一块起点，保留 overlap 个字符重叠
    return chunks

print(chunk_text("这是一段很长的文档。" * 20, size=30, overlap=5)[:2])  # ['这是一段很长的文档。这是一段很长的文档。这是一段很长的文档。', '长的文档。这是一段很长的文档。这是一段很长的文档。这是一段很']
```

### 32.3 嵌入（Embedding）

嵌入把文本变成固定长度的向量，语义相近的文本向量距离更近。使用嵌入 API 或本地模型：

```python
# 伪代码：用真实 API 时替换为厂商 SDK
# vectors = embed(["Python 是动态语言", "Python 适合 AI"])
# 每个文本得到一个向量，例如 1024 维的 float 列表
```

得到向量后，用余弦相似度衡量语义接近程度（实现见 26.2）。

### 32.4 最小向量检索

```python
import numpy as np

def search(query_vec: np.ndarray, chunk_vecs: np.ndarray, top_k: int = 2) -> list[int]:
    """返回与 query 最相似的前 top_k 个块的索引。"""
    scores = chunk_vecs @ query_vec / (
        np.linalg.norm(chunk_vecs, axis=1) * np.linalg.norm(query_vec) + 1e-9
    )
    return scores.argsort()[::-1][:top_k].tolist()
```

向量都归一化到单位长度时，点积等价于余弦相似度。真实项目会使用向量库做近似最近邻检索，数据量大时性能差距巨大。

### 32.5 组装 Prompt 并生成

```python
def build_rag_prompt(question: str, context: str) -> str:
    return f"""请根据下面提供的资料回答用户问题。
如果资料中没有相关信息，请直接说明不知道，不要编造。

【资料】
{context}

【问题】
{question}"""
```

把检索到的块按相关性拼接进 `context`，再调用模型。注意：

- 限制检索结果数量，避免上下文超预算（见 31.2）；
- 回答必须“基于资料”，提示词里要写清楚，否则模型会自由发挥（幻觉）；
- 检索质量比提示词更能决定 RAG 效果：先优化分块和检索，再调提示词。

### 32.6 RAG 的常见改进方向

- 元数据过滤：只检索某日期、某类别下的文档；
- 混合检索：关键词（BM25）+ 向量检索结合；
- 重排（Rerank）：先召回一批，再用重排模型精排；
- 引用来源：把命中的文档 ID 一起返回，便于用户核对；
- 评测：准备一批“问题→标准答案”对，持续衡量检索命中率和回答质量。

### 32.7 本章练习

1. 把一篇长文切成带重叠的块，验证没有明显内容丢失；
2. 用 embedding API 为 5 个句子生成向量，用余弦相似度找出与查询句最相似的两个；
3. 把“最小向量检索”接入一个模型 API，实现“资料库问答”的最小闭环；
4. 想一个 RAG 会答错的例子（例如资料里没有答案），观察模型如何应对。

---

## 33. Agent 入门：工具调用与循环

Agent（智能体）= 大模型 + 工具 + 循环：模型决定“下一步调用哪个工具”，程序执行工具，把结果交回模型，直到模型认为任务完成。

### 33.1 工具调用（Function Calling）流程

```text
1. 声明工具：给模型一份工具清单（名称、描述、参数 Schema）
2. 模型返回工具调用：{"name": "search", "arguments": {"q": "..."}}
3. 程序执行工具，得到结果
4. 把结果以 tool 角色消息交回模型
5. 模型给出最终回答，或继续调用下一个工具
```

关键点：**工具真正由你的程序执行**，模型只负责“决定调用谁、传什么参数”。所以工具代码必须由你控制并校验参数。

### 33.2 最小 Agent 循环

```python
import json
from typing import Any

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市的天气",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    }
]

def get_weather(city: str) -> dict[str, Any]:
    # 真实项目在这里调用天气 API
    return {"city": city, "weather": "晴", "temperature": 25}

def run_agent(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """模拟：模型返回工具调用；真实项目把 messages + TOOLS 发给模型。"""
    last = messages[-1]["content"]
    if "天气" in last:
        return [{
            "role": "assistant",
            "tool_calls": [{
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "arguments": json.dumps({"city": "北京"}, ensure_ascii=False),
                },
            }],
        }]
    return [{"role": "assistant", "content": "我已经帮你查好了。"}]

def execute_tool_call(tool_call: dict[str, Any]) -> dict[str, Any]:
    """执行工具调用，返回以 tool 角色表示的结果消息。"""
    name = tool_call["function"]["name"]
    arguments = json.loads(tool_call["function"]["arguments"])
    result = get_weather(**arguments) if name == "get_weather" else {"error": "未知工具"}
    return {"role": "tool", "tool_call_id": tool_call.get("id", "t-1"), "content": json.dumps(result, ensure_ascii=False)}

def agent_loop(question: str, max_steps: int = 5) -> str:
    messages: list[dict[str, Any]] = [{"role": "user", "content": question}]
    for _ in range(max_steps):
        model_reply = run_agent(messages)[0]
        if "tool_calls" in model_reply:
            messages.append(model_reply)  # messages 增加一条 assistant 消息
            for tool_call in model_reply["tool_calls"]:
                messages.append(execute_tool_call(tool_call))  # messages 增加一条 tool 消息
            continue  # 把工具结果交回模型，继续循环
        return model_reply["content"]
    return "达到最大步数，提前结束"

print(agent_loop("北京天气怎么样？"))  # 我已经帮你查好了。
```

输出：

```text
我已经帮你查好了。
```

这个最小实现里 `run_agent` 是模拟的：真实项目中它调用模型 API，把 `messages + TOOLS` 发给模型，解析返回的 `tool_calls`。循环逻辑（执行工具 → 回填结果 → 再次请求模型）就是 Agent 的骨架。

### 33.3 Agent 的工程要点

- **最大步数限制**：防止模型无限循环调用工具；
- **参数校验**：工具收到的参数来自模型，可能格式错误，要校验后再执行；
- **超时与预算**：每一步调用都要超时，整个 Agent 也要有总预算（Token/时间/费用）；
- **工具权限**：只暴露必要的工具，危险操作（删除文件、转账）要二次确认；
- **错误反馈**：工具执行失败时，把错误信息作为 tool 结果交回模型，让它尝试修正；
- **日志**：记录每一步的模型回复、工具调用和结果，便于排查“为什么它这么干”。

### 33.4 从工具调用到 Agent 框架

掌握上面的循环后，LangChain、LangGraph 或自研框架对你来说就是“循环 + 更多控制”的组合：

- 状态管理：多步之间的变量保存与恢复；
- 规划：拆解任务、多分支执行；
- 记忆：短期对话历史 + 长期知识库（RAG，见第 32 章）；
- 人机协作：关键步骤请求人工确认；
- 评测与护栏：验证每一步输出，防止越界。

### 33.5 本章练习

1. 给上面的最小 Agent 增加第二个工具 `add(a, b)`，让模型能做算术；
2. 在 `execute_tool_call` 中捕获异常，把错误信息作为 tool 结果交回模型；
3. 测试“模型反复调用工具”时，最大步数限制能否及时停止循环；
4. 把 `run_agent` 换成真实模型 API（参考第 17 章），跑通真实工具调用。

---

## 34. 语法速查表

```python
# 条件表达式
label = "yes" if score >= 0.5 else "no"

# 解包
first, *middle, last = [1, 2, 3, 4]

# 字典解包
config = {**defaults, **overrides}

# Walrus：计算并赋值
if (length := len(text)) > 100:
    print(length)  # 如 text 长度大于 100 时打印其长度

# 排序
items = sorted(records, key=lambda item: item["score"], reverse=True)

# 安全获取带默认值
timeout = config.get("timeout", 30)

# 同时迭代
for name, score in zip(names, scores, strict=True):
    ...

# 带下标
for index, item in enumerate(items, start=1):
    ...

# 任意/全部
has_error = any(item.error for item in results)
all_ok = all(item.error is None for item in results)

# 上下文管理
with path.open(encoding="utf-8") as file:
    text = file.read()

# 异步上下文和异步迭代必须位于 async def 中
async def consume_stream(stream):
    async with httpx.AsyncClient() as client:
        async for event in stream:
            ...
```

这段是速查片段，变量依赖上下文，不作为独立程序执行。

---

## 35. 学习路线与关联笔记

### 第一阶段：语法速查（第 0~12 章）

先按顺序读完第 0~12 章，重点掌握字符串、容器、函数、异常、文件、类、dataclass 和类型标注。练习：把一份 JSONL 文件分批读取、校验和输出统计。

### 第二阶段：API 工程（第 13~30 章）

学习 HTTP、httpx、Pydantic、FastAPI、配置、日志和 pytest。完成一个同步模型 API Client，再为它编写 Fake 测试。

### 第三阶段：并发（第 20~25 章）

分别使用线程池和 asyncio 并发执行 20 个模拟 I/O 请求；加入 Semaphore、Timeout 和 Retry，比较耗时及异常行为。

### 第四阶段：理解 AI 核心概念（第 31~33 章）

读懂 Token、上下文窗口、messages 结构（第 31 章），动手实现一个最小 RAG 问答（第 32 章），再实现一个工具调用循环（第 33 章）。这三章是学习 Agent、LangChain 等框架前最值得亲手写的代码。

### 第五阶段：AI 工程整合

把模型客户端、结构化输出、流式响应、工具调用和评测放入一个 FastAPI 服务。加入请求 ID、限流和测试。概念记不清时查第 36 章术语表，遇到报错查第 37 章。

### 本地关联笔记

- [Agent 开发学习笔记](../%E5%8D%95%E8%A1%8C%E6%9C%AC/Agent%20%E5%BC%80%E5%8F%91%E5%AD%A6%E4%B9%A0%E7%AC%94%E8%AE%B0%EF%BC%9A%E4%BB%8E%E5%8E%9F%E7%90%86%E3%80%81%E6%8A%80%E6%9C%AF%E6%A0%88%E5%88%B0%E5%B7%A5%E7%A8%8B%E8%90%BD%E5%9C%B0.md)
- [LangChain 入门学习笔记](../langchain/LangChain%E5%85%A5%E9%97%A8%E5%AD%A6%E4%B9%A0%E7%AC%94%E8%AE%B0.md)
- [机器学习快速入门](../%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0/%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0%E5%BF%AB%E9%80%9F%E5%85%A5%E9%97%A8%EF%BC%9A%E4%BB%8E%E5%9F%BA%E6%9C%AC%E6%A6%82%E5%BF%B5%E5%88%B0%E5%AE%8C%E6%95%B4%E5%AE%9E%E8%B7%B5.md)
- [深度学习快速入门](../%E6%9C%BA%E5%99%A8%E5%AD%A6%E4%B9%A0/%E6%B7%B1%E5%BA%A6%E5%AD%A6%E4%B9%A0%E5%BF%AB%E9%80%9F%E5%85%A5%E9%97%A8%EF%BC%9A%E4%BB%8E%E7%A5%9E%E7%BB%8F%E7%BD%91%E7%BB%9C%E5%88%B0%20Transformer.md)
- [AI Infra 完整学习笔记](../%E5%8D%95%E8%A1%8C%E6%9C%AC/AI%20Infra%E5%AE%8C%E6%95%B4%E5%AD%A6%E4%B9%A0%E7%AC%94%E8%AE%B0%EF%BC%9A%E4%BB%8EGPU%E3%80%81%E5%88%86%E5%B8%83%E5%BC%8F%E8%AE%AD%E7%BB%83%E5%88%B0%E5%A4%A7%E6%A8%A1%E5%9E%8B%E6%8E%A8%E7%90%86%E4%B8%8EMLOps.md)
- [Function Calling 与 MCP](../0816MCP/Function%20Calling%20%E4%B8%8E%20MCP%20%E5%8D%8F%E8%AE%AE%EF%BC%9A%E8%AE%BE%E8%AE%A1%E5%8E%9F%E7%90%86%E4%B8%8E%E5%B7%A5%E7%A8%8B%E5%AE%9E%E8%B7%B5.md)

### 官方资料

- [Python Tutorial](https://docs.python.org/3/tutorial/)
- [Python Standard Library](https://docs.python.org/3/library/)
- [typing](https://docs.python.org/3/library/typing.html)
- [concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html)
- [asyncio](https://docs.python.org/3/library/asyncio.html)
- [FastAPI](https://fastapi.tiangolo.com/)
- [Pydantic](https://docs.pydantic.dev/latest/)
- [HTTPX](https://www.python-httpx.org/)
- [pytest](https://docs.pytest.org/)

---

## 36. AI 术语表

| 术语 | 中文/解释 |
|---|---|
| LLM | 大语言模型（Large Language Model），基于海量文本训练、能生成文本的模型 |
| Token | 模型计数和计费的最小文本单位，见 31.1 |
| Prompt | 提示词，发给模型的输入文本或消息列表 |
| System Prompt | 系统提示，设定模型角色和行为 |
| Context Window | 上下文窗口，模型一次能处理的最大 Token 数，见 31.2 |
| Temperature / Top-p | 控制输出随机性的采样参数，见 31.4 |
| Hallucination | 幻觉，模型生成看似合理但错误或虚构的内容 |
| Embedding | 嵌入，把文本变成语义向量，见 32.3 |
| Vector Database | 向量数据库，按向量相似度检索，RAG 的核心组件 |
| RAG | 检索增强生成，先检索资料再生成回答，见第 32 章 |
| Agent | 智能体，模型 + 工具 + 循环完成任务的程序，见第 33 章 |
| Function Calling / Tools | 函数调用，模型请求执行外部工具 |
| MCP | Model Context Protocol，模型与工具/数据源之间的一种标准化协议 |
| Fine-tuning | 微调，用特定数据进一步训练模型 |
| LoRA / QLoRA | 低秩微调方法，用较少资源微调大模型 |
| Quantization | 量化，压缩模型精度以降低显存占用 |
| KV Cache | 推理时缓存历史注意力键值，加速长对话 |
| Streaming / SSE | 流式输出，内容逐段返回 |
| Eval | 评测，用数据集衡量模型或 Agent 的效果 |
| Guardrails | 护栏，对输入输出的安全与合规检查 |
| Prompt Injection | 提示注入，通过输入内容操纵模型执行非预期行为 |
| Rerank | 重排，对召回结果按相关性精排 |
| Latency / Throughput | 延迟（单个请求耗时）/ 吞吐（单位时间请求数） |

---

## 37. 常见问题与故障排查

### 37.1 `ModuleNotFoundError: No module named 'xxx'`

```text
ModuleNotFoundError: No module named 'httpx'
```

原因：没有安装，或装到了另一个 Python/虚拟环境。

```powershell
python -m pip install httpx
python -c "import httpx; print(httpx.__version__)"
```

如果已安装仍报错，检查当前终端是否激活了正确的虚拟环境（见 11.3），并确认 `python` 与 `pip` 属于同一个解释器。

### 37.2 中文乱码

- 代码里 `print("中文")` 出现乱码：Windows 终端编码问题，参考 0.3；
- 读写文件乱码：`open` 时显式指定 `encoding="utf-8"`；
- JSON 中文被转成 `\uXXXX`：`json.dumps(data, ensure_ascii=False)`。

### 37.3 网络相关：超时、SSL、代理

- 请求一直卡住：检查是否设置了 `timeout`（见 16.3）；
- SSL 证书错误：通常是公司代理或系统时间问题，不要用 `verify=False` 一关了之；
- 访问外网不稳定：确认代理或镜像配置，不要在代码里硬编码代理；
- 429：限流，读取 `Retry-After` 并按退避重试（见 24.3）。

### 37.4 类型相关报错

```text
TypeError: can only concatenate str (not "int") to str
TypeError: 'int' object is not callable
TypeError: missing 1 required positional argument
```

- 前两个：类型不匹配或变量遮蔽了函数名，检查赋值；
- 第三个：调用函数时少传了参数，对照函数签名检查；
- 处理外部数据（HTTP、文件）时，先 `print(type(x))` 确认实际类型。

### 37.5 异步相关报错

```text
RuntimeWarning: coroutine 'fetch' was never awaited
```

原因：调用了 `async def` 函数但没用 `await` 或 `create_task`。修正：

```python
result = await fetch(1)                 # 直接等待
task = asyncio.create_task(fetch(1))    # 或创建任务
```

- `asyncio.run()` 只能调用一次且必须作为程序入口；
- 在 `async def` 里用 `time.sleep()` 会阻塞事件循环，改用 `asyncio.sleep()` 或 `asyncio.to_thread()`（见 23.4）。

### 37.6 文件路径问题

- Windows 路径字符串：优先用 `Path`（见 12.1），避免手写 `\`；
- “找不到文件”却确认文件存在：检查当前工作目录，用 `Path(__file__).parent` 定位脚本所在目录；
- 文件名与标准库同名（如 `json.py`）导致导入错误：改名。

### 37.7 调试建议

1. 从 Traceback 最后一行开始读，先修“第一个真正出错的位置”；
2. 用 `print()` 或日志打印关键变量的类型和值（`f"{x!r}"` 能看出隐藏字符）；
3. 把报错信息和最小复现代码一起搜索或问 AI；
4. 修好一类问题后，加一条对应测试，避免回归（见第 28 章）。

---

## 38. 力扣刷题常用 API（基础篇）：容器、字符串与栈队列

这一章更像一本“刷题手册”，不是语法大全。目标很具体：看到一道题，能立刻想到该用什么容器、哪个内置方法、哪个标准库，以及对应的代码模板。

读法建议：先看每节开头的结论和“对应力扣题”，再亲手敲一遍代码。不要只背 API，最后一定要落到“这段代码在题目里怎么用”。

### 38.1 力扣的代码形态与本地调试

力扣给的是函数签名，参数由平台传入，不需要写 `input()`。本地调试时，直接调用函数、打印返回值即可：

```python
def two_sum(nums: list[int], target: int) -> list[int]:
    seen = {}
    for i, num in enumerate(nums):
        if target - num in seen:
            return [seen[target - num], i]
        seen[num] = i  # 记录“值 -> 下标”
    return []

print(two_sum([2, 7, 11, 15], 9))  # [0, 1]
print(two_sum([3, 3], 6))          # [0, 1]
```

本地排错时，优先打印类型、长度和关键变量：

```python
nums = [3, 1, 2]

print(type(nums))    # <class 'list'>
print(len(nums))     # 3
print(max(nums))     # 3
print(sorted(nums))  # [1, 2, 3]
print(nums)          # [3, 1, 2]，sorted 不修改原列表
```

如果题目是 ACM 模式（华为 OD、牛客等），才需要自己读输入。力扣核心代码模式不要写 `input()`。

### 38.2 list：数组题的绝对主力

读取、切片和长度：

```python
nums = [3, 1, 4, 1, 5]

print(nums[0])     # 3
print(nums[-1])    # 5
print(nums[1:3])   # [1, 4]
print(nums[::-1])  # [5, 1, 4, 1, 3]
print(len(nums))   # 5
```

增删改：

```python
nums = [1, 2, 3]

nums.append(4)     # nums 变为 [1, 2, 3, 4]
nums.pop()         # 返回 4，nums 变为 [1, 2, 3]
nums.pop(0)        # 返回 1，nums 变为 [2, 3]
nums.insert(0, 9)  # nums 变为 [9, 2, 3]
nums[1] = 7        # nums 变为 [9, 7, 3]
print(nums)        # [9, 7, 3]
```

排序是数组题的第一高频操作。`sort()` 原地修改，`sorted()` 返回新列表：

```python
nums = [3, 1, 2]

print(sorted(nums))             # [1, 2, 3]
print(nums)                     # [3, 1, 2]，原列表不变

nums.sort()                     # nums 变为 [1, 2, 3]
nums.sort(reverse=True)         # nums 变为 [3, 2, 1]
print(nums)                     # [3, 2, 1]
```

按规则排序用 `key`。`key` 是“把每个元素映射成比较依据的函数”：

```python
words = ["bb", "a", "ccc"]

print(sorted(words, key=len))                # ['a', 'bb', 'ccc']
print(sorted(words, key=len, reverse=True))  # ['ccc', 'bb', 'a']

users = [
    {"name": "Ada", "score": 91},
    {"name": "Bob", "score": 85},
]
print(sorted(users, key=lambda u: u["score"]))  # [{'name': 'Bob', 'score': 85}, {'name': 'Ada', 'score': 91}]
```

二维列表必须按行创建，避免所有行共享同一个内层列表：

```python
grid = [[0] * 3 for _ in range(2)]  # 两行三列，行之间互相独立
grid[0][0] = 1                      # grid 变为 [[1, 0, 0], [0, 0, 0]]
print(grid)                         # [[1, 0, 0], [0, 0, 0]]

bad = [[0] * 3] * 2                 # 错误：两行引用同一个内层列表
bad[0][0] = 1                       # bad 变为 [[1, 0, 0], [1, 0, 0]]
print(bad)                          # [[1, 0, 0], [1, 0, 0]]
```

矩阵转置是一个很实用的小技巧：

```python
matrix = [
    [1, 2, 3],
    [4, 5, 6],
]
print(list(zip(*matrix)))  # [(1, 4), (2, 5), (3, 6)]
```

聚合函数：

```python
nums = [3, 1, 4, 1, 5]

print(sum(nums))                 # 14
print(min(nums), max(nums))      # 1 5
print(nums.count(1))             # 2
print(1 in nums)                 # True
print(any(x > 4 for x in nums))  # True
print(all(x > 0 for x in nums))  # True
```

`enumerate()` 同时拿下标和值，`zip()` 并行遍历多个序列：

```python
names = ["a", "b"]
scores = [90, 80]

for i, name in enumerate(names):
    print(i, name)  # 0 a / 1 b

for name, score in zip(names, scores):
    print(name, score)  # a 90 / b 80
```

推导式用来快速构造、筛选和拍平：

```python
nums = [1, 2, 3, 4]

print([x * x for x in nums])            # [1, 4, 9, 16]
print([x for x in nums if x % 2 == 0])  # [2, 4]
print([0] * 3)                          # [0, 0, 0]

matrix = [[1, 2], [3, 4]]
print([x for row in matrix for x in row])  # [1, 2, 3, 4]
```

对应力扣：26. 删除有序数组中的重复项、27. 移除元素、88. 合并两个有序数组、56. 合并区间、189. 轮转数组。

### 38.3 str：字符串题的必会操作

字符串不可变，索引和切片是基础：

```python
s = "leetcode"

print(s[0])     # l
print(s[-1])    # e
print(s[1:4])   # eet
print(s[::-1])  # edocteel
print(len(s))   # 8
```

拆分、连接和清理空白：

```python
s = "a,b,c"
parts = s.split(",")        # ['a', 'b', 'c']
print(parts)                # ['a', 'b', 'c']
print("-".join(parts))      # a-b-c
print("  hello  ".strip())  # hello
print("a b  c".split())     # ['a', 'b', 'c']
```

字符判断：

```python
print("123".isdigit())     # True
print("abc".isalpha())     # True
print("abc123".isalnum())  # True
print("ABC".isupper())     # True
print("abc".islower())     # True
print(" ".isspace())       # True
```

`ord()` 和 `chr()` 是字符与 ASCII 码互转，统计字母频次时非常常用：

```python
print(ord("a"))              # 97
print(chr(97))               # a
print(ord("z") - ord("a"))   # 25

counts = [0] * 26
index = ord("c") - ord("a")  # index 为 2
counts[index] += 1           # counts[2] 变为 1
print(counts[2])             # 1
```

查找、计数和替换：

```python
s = "ababa"

print(s.find("ba"))          # 1
print(s.count("ba"))         # 2
print(s.startswith("ab"))    # True
print(s.endswith("ba"))      # True
print(s.replace("a", "x"))   # xbxbx
```

更多高频字符串工具：

```python
print("AbC".lower())             # abc
print("AbC".upper())             # ABC
print("abc".zfill(5))            # 00abc
print("42".rjust(4, "0"))        # 0042
print("a,b,c".partition(","))    # ('a', ',', 'b,c')
print("line1\nline2".splitlines())  # ['line1', 'line2']
```

回文判断的标准写法：

```python
def is_palindrome(s: str) -> bool:
    cleaned = "".join(ch.lower() for ch in s if ch.isalnum())
    return cleaned == cleaned[::-1]

print(is_palindrome("A man, a plan, a canal: Panama"))  # True
print(is_palindrome("race a car"))                      # False
```

字母异位词可以用排序或计数判断：

```python
from collections import Counter

def is_anagram(a: str, b: str) -> bool:
    return Counter(a) == Counter(b)

print(is_anagram("anagram", "nagaram"))  # True
print(is_anagram("rat", "car"))          # False
```

对应力扣：125. 验证回文串、242. 有效的字母异位词、344. 反转字符串、151. 反转字符串中的单词、14. 最长公共前缀。

### 38.4 dict 与 set：计数、分组、去重和索引

字典的 `get()` 和 `setdefault()` 是刷题最常用的两个方法：

```python
counts = {}

counts["a"] = counts.get("a", 0) + 1  # counts 变为 {'a': 1}
counts["a"] = counts.get("a", 0) + 1  # counts 变为 {'a': 2}
counts.setdefault("b", []).append(1)  # counts 变为 {'a': 2, 'b': [1]}
print(counts)                         # {'a': 2, 'b': [1]}
print(counts.get("c", 0))             # 0
```

`Counter` 负责计数，`defaultdict(list)` 负责分组：

```python
from collections import Counter, defaultdict

nums = [1, 1, 2, 3, 3, 3]
freq = Counter(nums)        # Counter({3: 3, 1: 2, 2: 1})
print(freq[3])              # 3
print(freq.most_common(2))  # [(3, 3), (1, 2)]

groups = defaultdict(list)
for word in ["eat", "tea", "tan"]:
    groups["".join(sorted(word))].append(word)  # 按排序后的字符串分组
print(dict(groups))  # {'aet': ['eat', 'tea'], 'ant': ['tan']}
```

如果只是做计数，`defaultdict(int)` 更省初始化代码：第一次访问某个 key 时，它会自动把值初始化为 `0`，不需要写 `get(c, 0)`。滑动窗口题里常见：

```python
from collections import defaultdict

t = "aab"
need = defaultdict(int)
window = defaultdict(int)
for c in t:
    need[c] += 1

print(dict(need))  # {'a': 2, 'b': 1}
```

`Counter` 适合一次性统计整个集合；`defaultdict(int)` 适合边遍历边累加，尤其是滑动窗口里 `need[c] += 1`、`window[c] -= 1` 这种写法。

字典的遍历、合并和推导式：

```python
d = {"a": 1, "b": 2}

print(list(d.keys()))    # ['a', 'b']
print(list(d.values()))  # [1, 2]
print(list(d.items()))   # [('a', 1), ('b', 2)]

for k, v in d.items():
    print(k, v)  # a 1 / b 2

print({v: k for k, v in d.items()})  # {1: 'a', 2: 'b'}
print({"a": 1} | {"b": 2})           # {'a': 1, 'b': 2}
```

集合用于去重、成员判断和集合运算：

```python
s = {1, 2, 3}

s.add(4)           # s 变为 {1, 2, 3, 4}
s.discard(2)       # s 变为 {1, 3, 4}
print(3 in s)      # True
print(s | {4, 5})  # {1, 3, 4, 5}，并集
print(s & {3, 4})  # {3, 4}，交集
print(s - {4})     # {1, 3}，差集
print(s ^ {4, 5})  # {1, 3, 5}，对称差
```

去重同时保留原顺序，用 `dict.fromkeys()`：

```python
nums = [1, 2, 1, 3, 2]

print(list(dict.fromkeys(nums)))  # [1, 2, 3]
print(list(set(nums)))            # 顺序不保证，常见为 [1, 2, 3]
```

需要把不可变复合值当作键时，用 `tuple` 或 `frozenset`：

```python
visited = set()
visited.add((1, 2))          # 坐标可以放入 set
visited.add(frozenset({1, 2}))  # frozenset 也可以作为键
print((1, 2) in visited)     # True
```

对应力扣：1. 两数之和、49. 字母异位词分组、347. 前 K 个高频元素、128. 最长连续序列、217. 存在重复元素。

### 38.5 栈与队列：LIFO 和 FIFO

栈直接用 list：`append()` 入栈、`pop()` 出栈。括号匹配是最典型的例子：

```python
def is_valid(s: str) -> bool:
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)  # 左括号入栈
        else:
            if not stack or stack.pop() != pairs[ch]:  # 弹出栈顶并检查是否匹配
                return False
    return not stack

print(is_valid("()[]{}"))  # True
print(is_valid("(]"))      # False
```

队列用 `collections.deque`，`popleft()` 是 O(1)：

```python
from collections import deque

queue = deque([1, 2])

queue.append(3)         # queue 变为 deque([1, 2, 3])
print(queue.popleft())  # 1
queue.appendleft(0)     # queue 变为 deque([0, 2, 3])
print(queue)            # deque([0, 2, 3])
```

`deque` 也是滑动窗口最大值的标准工具：单调队列保存下标，队头始终是当前窗口最大值：

```python
from collections import deque

def max_sliding_window(nums: list[int], k: int) -> list[int]:
    q = deque()  # 存下标，对应值从队头到队尾递减
    result = []
    for i, num in enumerate(nums):
        while q and nums[q[-1]] <= num:
            q.pop()  # 比当前值小的都不可能成为最大值
        q.append(i)  # 当前下标入队
        if q[0] <= i - k:
            q.popleft()  # 移出窗口
        if i >= k - 1:
            result.append(nums[q[0]])  # 队头就是当前窗口最大值
    return result

print(max_sliding_window([1, 3, -1, -3, 5, 3, 6, 7], 3))  # [3, 3, 5, 5, 6, 7]
```

对应力扣：20. 有效的括号、155. 最小栈、232. 用栈实现队列、239. 滑动窗口最大值。

---

## 39. 力扣刷题常用 API（扩展篇）：堆、排序、二分与进阶标准库

这一部分集中讲刷题里最常用的堆、排序比较器和二分查找。

### 39.1 heapq：力扣最常用的最小堆

`heapq` 是**最小堆**。它只保证 `heap[0]` 最小，不保证整个列表有序。最常用的操作：

| 操作 | 写法 | 说明 |
|---|---|---|
| 建堆 | `heapq.heapify(nums)` | 原地 O(n) 建堆 |
| 入堆 | `heapq.heappush(heap, x)` | O(log n) |
| 出堆 | `heapq.heappop(heap)` | 弹出最小值 |
| 入后出 | `heapq.heappushpop(heap, x)` | 比先 push 再 pop 更快 |
| 出后入 | `heapq.heapreplace(heap, x)` | 弹出最小值再压入 x |
| Top K | `heapq.nlargest(k, nums)` / `nsmallest` | 返回列表，不修改原数据 |

```python
import heapq

heap = []
heapq.heappush(heap, 3)  # heap 变为 [3]
heapq.heappush(heap, 1)  # heap 变为 [1, 3]
heapq.heappush(heap, 2)  # heap 变为 [1, 3, 2]
print(heapq.heappop(heap))  # 1
print(heap)                 # [2, 3]

nums = [5, 1, 4, 2]
heapq.heapify(nums)              # nums 变为 [1, 2, 4, 5]
print(nums)                      # [1, 2, 4, 5]
print(heapq.nlargest(2, nums))   # [5, 4]
print(heapq.nsmallest(2, nums))  # [1, 2]
```

Python 没有大根堆，存负数即可。以「最后一块石头的重量」为例：

```python
import heapq

stones = [2, 7, 4, 1, 8, 1]
heap = [-x for x in stones]  # 存负数模拟大根堆
heapq.heapify(heap)          # heap 变为 [-8, -7, -4, -1, -2, -1]

while len(heap) > 1:
    a = -heapq.heappop(heap)  # 当前最重的石头
    b = -heapq.heappop(heap)  # 第二重的石头
    if a != b:
        heapq.heappush(heap, -(a - b))  # 差值放回堆

print(-heap[0] if heap else 0)  # 1
```

#### 39.1.1 用最小堆求第 K 大

维护一个大小为 `k` 的最小堆：堆里始终保存当前最大的 k 个元素，堆顶就是第 k 大。

```python
import heapq

def find_kth_largest(nums: list[int], k: int) -> int:
    heap = []
    for num in nums:
        heapq.heappush(heap, num)  # 入最小堆
        if len(heap) > k:
            heapq.heappop(heap)  # 丢掉当前最小的，只保留最大的 k 个
    return heap[0]

print(find_kth_largest([3, 2, 1, 5, 6, 4], 2))  # 5
print(find_kth_largest([3, 2, 3, 1, 2, 4, 5, 5, 6], 4))  # 4
```

这是力扣 215. 数组中的第 K 个最大元素的标准解法之一，时间复杂度 O(n log k)。

#### 39.1.2 堆里放元组：优先级 + 数据

当堆元素是元组时，Python 按元组顺序比较。常见写法是 `(优先级, 数据)`：

```python
import heapq

tasks = [(2, "homework"), (1, "eat"), (1, "brush")]
heapq.heapify(tasks)  # 按第一个元素排序，第一个相同再比第二个

print(heapq.heappop(tasks))  # (1, 'brush')
print(heapq.heappop(tasks))  # (1, 'eat')
print(heapq.heappop(tasks))  # (2, 'homework')
```

如果数据本身不可比较（例如自定义对象），加一个自增下标做“稳定排序”：

```python
import heapq
import itertools

counter = itertools.count()  # 生成 0, 1, 2...
heap = []
heapq.heappush(heap, (5, next(counter), {"name": "任务A"}))  # 5 是优先级
heapq.heappush(heap, (3, next(counter), {"name": "任务B"}))  # 第二个任务入堆
print(heapq.heappop(heap)[2])  # {'name': '任务B'}
```

如果希望堆元素就是自定义对象，也可以实现 `__lt__`，让 heapq 知道谁更小：

```python
import heapq

class Task:
    def __init__(self, priority: int, name: str):
        self.priority = priority
        self.name = name

    def __lt__(self, other: "Task") -> bool:
        return self.priority < other.priority  # 优先级小的算“更小”

heap = []
heapq.heappush(heap, Task(3, "低优先级"))  # 第 1 个任务入堆
heapq.heappush(heap, Task(1, "高优先级"))  # 第 2 个任务入堆
heapq.heappush(heap, Task(2, "中优先级"))  # 第 3 个任务入堆
print(heapq.heappop(heap).name)  # 高优先级
```

`heapq` 只依赖 `<` 比较，所以实现 `__lt__` 就够了；元组方案更简单，自定义类更适合字段多、逻辑复杂的场景。

#### 39.1.3 前 K 个高频元素：Counter + heap

```python
import heapq
from collections import Counter

def top_k_frequent(nums: list[int], k: int) -> list[int]:
    freq = Counter(nums)  # Counter({1: 3, 2: 2, 3: 1})
    return heapq.nlargest(k, freq.keys(), key=freq.get)

print(top_k_frequent([1, 1, 1, 2, 2, 3], 2))  # [1, 2]
```

对应力扣：215. 数组中的第 K 个最大元素、347. 前 K 个高频元素、1046. 最后一块石头的重量、703. 数据流中的第 K 大元素。

#### 39.1.4 合并 K 个有序链表：堆的经典用法

```python
import heapq

class ListNode:
    def __init__(self, val: int = 0, next=None):
        self.val = val
        self.next = next

def merge_k_lists(lists: list[ListNode | None]) -> ListNode | None:
    heap = []
    for i, node in enumerate(lists):
        if node:
            heapq.heappush(heap, (node.val, i, node))  # 值、链表编号、节点

    dummy = ListNode(0)
    tail = dummy
    while heap:
        val, i, node = heapq.heappop(heap)  # 取出当前最小节点
        tail.next = node
        tail = tail.next
        if node.next:
            heapq.heappush(heap, (node.next.val, i, node.next))  # 该链表的下一个节点入堆
    return dummy.next
```

对应力扣：23. 合并 K 个升序链表。

#### 39.1.5 Dijkstra：堆优化最短路

```python
import heapq

def network_delay_time(times: list[list[int]], n: int, k: int) -> int:
    graph = [[] for _ in range(n + 1)]
    for u, v, w in times:
        graph[u].append((v, w))  # 有向边 u -> v，权重 w

    dist = [float("inf")] * (n + 1)  # 到每个点的最短距离
    dist[k] = 0  # 起点距离为 0
    heap = [(0, k)]  # (当前距离, 节点)

    while heap:
        d, node = heapq.heappop(heap)  # 取出当前距离最小的节点
        if d > dist[node]:
            continue  # 过期状态，跳过
        for nxt, weight in graph[node]:
            nd = d + weight
            if nd < dist[nxt]:
                dist[nxt] = nd  # 更新最短距离
                heapq.heappush(heap, (nd, nxt))  # 更短距离入堆

    answer = max(dist[1:])
    return answer if answer < float("inf") else -1

print(network_delay_time([[2, 1, 1], [2, 3, 1], [3, 4, 1]], 4, 2))  # 2
```

对应力扣：743. 网络延迟时间。

### 39.2 排序与自定义比较器：能用 key 就别写 cmp

`key` 是最常用的排序方式。它把每个元素映射成一个“可比较的值”：

```python
words = ["bb", "a", "ccc"]

print(sorted(words, key=len))                # ['a', 'bb', 'ccc']
print(sorted(words, key=lambda s: (len(s), s)))  # ['a', 'bb', 'ccc']
```

多字段排序时，`key` 返回元组，元组从左到右比较：

```python
users = [
    {"name": "Ada", "dept": "A", "score": 91},
    {"name": "Bob", "dept": "A", "score": 85},
    {"name": "Cindy", "dept": "B", "score": 95},
]

result = sorted(users, key=lambda u: (u["dept"], -u["score"]))
print([(u["name"], u["dept"], u["score"]) for u in result])  # [('Ada', 'A', 91), ('Bob', 'A', 85), ('Cindy', 'B', 95)]
```

注意：`reverse=True` 会把整个元组顺序反过来。如果只希望某个字段降序，常见做法是对该字段取负，或者分两次稳定排序。

按元组的固定位置排序，可以用 `operator.itemgetter`，比 lambda 更简洁：

```python
from operator import itemgetter

pairs = [(3, "c"), (1, "a"), (2, "b")]
print(sorted(pairs, key=itemgetter(0)))  # [(1, 'a'), (2, 'b'), (3, 'c')]
```

#### 39.2.1 什么时候用 `cmp_to_key`

Python 3 的 `sort` 没有 `cmp` 参数。如果两个元素的先后关系不能用简单的 `key` 表达，就要用 `functools.cmp_to_key` 把比较函数包装成 key。

比较函数规则：

- 返回负数：`a` 排在 `b` 前面；
- 返回 0：两者相等；
- 返回正数：`a` 排在 `b` 后面。

先看最简单的降序：

```python
from functools import cmp_to_key

def compare(a: int, b: int) -> int:
    return b - a  # b 比 a 大时返回正数，所以 a 往后排

nums = [3, 1, 2]
print(sorted(nums, key=cmp_to_key(compare)))  # [3, 2, 1]
```

#### 39.2.2 经典比较器：把数字拼成最大数

力扣 179. 最大数要求把数字拼成最大的字符串。比较规则不是“谁大谁在前”，而是 `a + b` 与 `b + a` 哪个更大：

```python
from functools import cmp_to_key

def largest_number(nums: list[int]) -> str:
    def compare(a: str, b: str) -> int:
        if a + b > b + a:
            return -1  # a 应排在 b 前面
        if a + b < b + a:
            return 1   # a 应排在 b 后面
        return 0

    strs = [str(x) for x in nums]
    strs.sort(key=cmp_to_key(compare))  # 按拼接后的结果排序
    result = "".join(strs)
    return "0" if result[0] == "0" else result

print(largest_number([10, 2]))    # 210
print(largest_number([3, 30, 34, 5, 9]))  # 9534330
```

这类题如果只按 `key=int` 排序，会得到 `[10, 2] -> 102`，是错的。必须比较拼接后的结果。

#### 39.2.3 区间题：按起点或终点排序

合并区间按起点排序：

```python
def merge_intervals(intervals: list[list[int]]) -> list[list[int]]:
    intervals.sort(key=lambda x: x[0])  # 按起点升序
    merged = []
    for start, end in intervals:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])  # 新区间不重叠，直接加入
        else:
            merged[-1][1] = max(merged[-1][1], end)  # 合并重叠区间
    return merged

print(merge_intervals([[1, 3], [2, 6], [8, 10], [15, 18]]))  # [[1, 6], [8, 10], [15, 18]]
```

用最少数量箭引爆气球、无重叠区间这类题，通常按右端点排序：

```python
def erase_overlap_intervals(intervals: list[list[int]]) -> int:
    if not intervals:
        return 0
    intervals.sort(key=lambda x: x[1])  # 按右端点升序
    count = 0
    end = intervals[0][1]
    for start, stop in intervals[1:]:
        if start < end:
            count += 1  # 与上一个区间重叠，需要移除
        else:
            end = stop
    return count

print(erase_overlap_intervals([[1, 2], [2, 3], [3, 4], [1, 3]]))  # 1
```

对应力扣：56. 合并区间、435. 无重叠区间、452. 用最少数量的箭引爆气球、179. 最大数、973. 最接近原点的 K 个点。

### 39.3 bisect：有序数组的二分查找

`bisect_left` 找第一个 `>= target` 的位置，`bisect_right` 找第一个 `> target` 的位置：

```python
from bisect import bisect_left, bisect_right, insort

nums = [1, 2, 2, 4]

print(bisect_left(nums, 2))   # 1，第一个 >= 2 的下标
print(bisect_right(nums, 2))  # 3，第一个 > 2 的下标
insort(nums, 3)               # nums 变为 [1, 2, 2, 3, 4]
print(nums)                   # [1, 2, 2, 3, 4]
```

手写 `lower_bound()`，便于改成各种“二分答案”：

```python
def lower_bound(nums: list[int], target: int) -> int:
    left, right = 0, len(nums)  # 搜索区间 [left, right)
    while left < right:
        mid = (left + right) // 2
        if nums[mid] < target:
            left = mid + 1      # 答案在 mid 右边
        else:
            right = mid         # 答案可能就是 mid
    return left                 # 第一个 >= target 的下标

print(lower_bound([1, 2, 2, 4], 2))  # 1
print(lower_bound([1, 2, 2, 4], 3))  # 3
```

标准二分查找：

```python
def binary_search(nums: list[int], target: int) -> int:
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = (left + right) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1

print(binary_search([-1, 0, 3, 5, 9, 12], 9))  # 4
print(binary_search([-1, 0, 3, 5, 9, 12], 2))  # -1
```

对应力扣：704. 二分查找、35. 搜索插入位置、34. 在排序数组中查找元素的第一个和最后一个位置。

### 39.4 itertools、functools 与 math

前缀和、组合、排列和笛卡尔积：

```python
from itertools import accumulate, combinations, permutations, product

print(list(accumulate([1, 2, 3])))        # [1, 3, 6]
print(list(combinations([1, 2, 3], 2)))   # [(1, 2), (1, 3), (2, 3)]
print(list(permutations([1, 2, 3], 2)))   # [(1, 2), (1, 3), (2, 1), (2, 3), (3, 1), (3, 2)]
print(list(product([1, 2], ["a", "b"])))  # [(1, 'a'), (1, 'b'), (2, 'a'), (2, 'b')]
```

`@lru_cache` 是最简单的记忆化：

```python
from functools import lru_cache

@lru_cache(maxsize=None)
def fib(n: int) -> int:
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)

print(fib(10))  # 55
```

`reduce` 用来把序列归约成一个值：

```python
from functools import reduce
from operator import mul

print(reduce(lambda a, b: a + b, [1, 2, 3, 4], 0))  # 10
print(reduce(mul, [1, 2, 3, 4], 1))                 # 24
```

`math` 里的常用工具：

```python
import math

print(math.gcd(12, 18))        # 6
print(math.isqrt(17))          # 4
print(math.inf)                # inf
print(float("inf") > 10**9)    # True
print(math.comb(5, 2))         # 10
print(math.perm(5, 2))         # 20
```

### 39.5 位运算常用公式

```python
n = 10

print(n & 1)              # 0，判断奇偶
print(n >> 1)             # 5，右移一位
print(n & (n - 1))        # 8，消掉最低位的 1
print(n & -n)             # 2，取出最低位的 1
print(bin(n))             # '0b1010'
print(bin(n).count("1"))  # 2，二进制中 1 的个数
```

只出现一次的数字（其余数字出现两次），用异或：

```python
nums = [4, 1, 2, 1, 2]

result = 0
for num in nums:
    result ^= num  # 相同的数异或抵消

print(result)  # 4
```

判断一个数是不是 2 的幂：

```python
def is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0

print(is_power_of_two(16))  # True
print(is_power_of_two(18))  # False
```

对应力扣：136. 只出现一次的数字、191. 位 1 的个数、231. 2 的幂、338. 比特位计数。

### 39.6 常用内置函数与标准库补充

除了容器和算法模板，力扣里还有一批“见到就该想到”的内置函数和标准库。它们不难，但不用就会把简单题写得很长。

#### 39.6.1 `max`、`min`、`sum`、`zip`

`max()` / `min()` 支持 `key`，也支持在空序列上给 `default`：

```python
nums = [3, 1, 4]

print(sum(nums))            # 8
print(sum(nums, 10))        # 18，第二个参数是初始值
print(max(nums), min(nums)) # 4 1
print(max(nums, default=0)) # 4
print(max([], default=-1))  # -1，空列表不报错

words = ["bb", "a", "ccc"]
print(max(words, key=len))  # ccc
print(min(words, key=len))  # a
```

`zip()` 把多个序列按位置组合，`zip(*matrix)` 可以转置矩阵：

```python
a = [1, 2, 3]
b = ["a", "b"]

print(list(zip(a, b)))          # [(1, 'a'), (2, 'b')]
print(dict(zip(["a", "b"], [1, 2])))  # {'a': 1, 'b': 2}

matrix = [[1, 2, 3], [4, 5, 6]]
print(list(zip(*matrix)))       # [(1, 4), (2, 5), (3, 6)]
```

`zip(strict=True)` 会在长度不一致时直接报错，适合“必须成对”的场景：

```python
try:
    list(zip([1, 2], ["a"], strict=True))
except ValueError as exc:
    print(type(exc).__name__)  # ValueError
```

#### 39.6.2 `map`、`filter` 与推导式

`map()` 对每个元素做转换，`filter()` 保留满足条件的元素：

```python
nums = [1, 2, 3, 4]

print(list(map(lambda x: x * 2, nums)))          # [2, 4, 6, 8]
print(list(filter(lambda x: x % 2 == 0, nums)))  # [2, 4]
print(list(map(str, nums)))                      # ['1', '2', '3', '4']
```

大多数时候，推导式比 `map/filter` 更直观：

```python
nums = [1, 2, 3, 4]

print([x * 2 for x in nums])            # [2, 4, 6, 8]
print([x for x in nums if x % 2 == 0])  # [2, 4]
```

#### 39.6.3 `re`：字符串题的正则工具

`re` 是标准库，处理复杂分隔、提取数字、替换空白时非常省事。先记住几个函数：

- `re.findall(pattern, text)`：找出所有匹配；
- `re.search(pattern, text)`：找第一个匹配；
- `re.match(pattern, text)`：从开头匹配；
- `re.fullmatch(pattern, text)`：整个字符串完全匹配；
- `re.sub(pattern, repl, text)`：替换；
- `re.split(pattern, text)`：按正则拆分。

```python
import re

s = "a1 b22 c333"

print(re.findall(r"\d+", s))   # ['1', '22', '333']
print(re.findall(r"[a-z]+", s))  # ['a', 'b', 'c']
print(re.search(r"\d+", s).group())  # 1
print(bool(re.fullmatch(r"[A-Za-z]+", "abc")))  # True
print(re.sub(r"\s+", " ", "a   b\tc"))  # a b c
print(re.split(r"[,;]\s*", "a, b;c"))  # ['a', 'b', 'c']
```

分组提取：

```python
import re

text = "2024-06-18"
match = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
print(match.group(0))  # 2024-06-18
print(match.group(1))  # 2024
print(match.group(2))  # 06
print(match.groups())  # ('2024', '06', '18')
```

常见正则片段：

| 片段 | 含义 |
|---|---|
| `\d+` | 一个或多个数字 |
| `[a-zA-Z]+` | 一个或多个英文字母 |
| `\w+` | 字母、数字或下划线 |
| `\s+` | 一个或多个空白 |
| `^...$` | 从开头到结尾整体匹配 |
| `(abc)` | 捕获分组 |
| `a|b` | a 或 b |

写正则时优先用原始字符串 `r"..."`，避免反斜杠被 Python 先转义。

#### 39.6.4 `itertools` 补充：链条、切片、分组、相邻

```python
from itertools import chain, islice, groupby, pairwise, zip_longest

print(list(chain([1, 2], [3, 4])))          # [1, 2, 3, 4]
print(list(islice(range(10), 2, 5)))        # [2, 3, 4]
print(list(pairwise([1, 2, 3])))            # [(1, 2), (2, 3)]
print(list(zip_longest([1, 2], [3], fillvalue=0)))  # [(1, 3), (2, 0)]
```

`groupby()` 适合“连续相同元素”的分组。注意它只合并相邻的相同 key，必要时先排序：

```python
from itertools import groupby

data = [("a", 1), ("a", 2), ("b", 3)]
for key, group in groupby(data, key=lambda x: x[0]):
    print(key, list(group))  # a [('a', 1), ('a', 2)] / b [('b', 3)]
```

合并多个已经有序的序列，用 `heapq.merge()`，不用自己手写归并：

```python
import heapq

print(list(heapq.merge([1, 3, 5], [2, 4, 6])))  # [1, 2, 3, 4, 5, 6]
```

#### 39.6.5 `Counter` 运算、`OrderedDict` 与 `deque.rotate`

`Counter` 可以直接做加减和集合运算：

```python
from collections import Counter

a = Counter("aab")  # Counter({'a': 2, 'b': 1})
b = Counter("abb")  # Counter({'a': 1, 'b': 2})
print(a + b)  # Counter({'a': 3, 'b': 3})
print(a - b)  # Counter({'a': 1})
print(a & b)  # Counter({'a': 1, 'b': 1})
print(a | b)  # Counter({'a': 2, 'b': 2})
```

`OrderedDict` 的 `move_to_end()` 是设计 LRU Cache 时的高频操作：

```python
from collections import OrderedDict

od = OrderedDict([("a", 1), ("b", 2), ("c", 3)])
od.move_to_end("a")          # 把 a 移到末尾
print(list(od))              # ['b', 'c', 'a']
od.move_to_end("c", last=False)  # 把 c 移到开头
print(list(od))              # ['c', 'b', 'a']
```

`deque.rotate()` 用来循环移动，处理环形数组很方便：

```python
from collections import deque

q = deque([1, 2, 3, 4])
q.rotate(1)   # 每个元素右移一位
print(q)      # deque([4, 1, 2, 3])
q.rotate(-2)  # 左移两位
print(q)      # deque([2, 3, 4, 1])
```

#### 39.6.6 `math` 与 `sys` 的常用常量/函数

```python
import math
import sys

print(math.prod([2, 3, 4]))   # 24
print(math.lcm(6, 8))         # 24
print(math.factorial(5))      # 120
print(math.dist((0, 0), (3, 4)))  # 5.0
print(math.inf)               # inf
print(sys.maxsize)            # 9223372036854775807，机器相关
```

递归 DFS 很深时，Python 默认递归深度可能不够：

```python
import sys

sys.setrecursionlimit(1_000_000)  # 提高递归上限，按环境谨慎使用
print(sys.getrecursionlimit())      # 1000000
```

#### 39.6.7 常用常量写法

```python
INF = float("inf")
NEG_INF = -float("inf")
MOD = 10**9 + 7

print(INF > 10**18)     # True
print(NEG_INF < -10**18)  # True
print(MOD)              # 1000000007
```

对应力扣：17. 电话号码的字母组合、22. 括号生成、46. 全排列、77. 组合、78. 子集、93. 复原 IP 地址。

#### 39.6.8 list / dict / set 小方法补漏

列表的 `reverse()`、`extend()`、`index()`、`count()`、`copy()`：

```python
nums = [1, 2, 3, 2]

nums.reverse()          # nums 变为 [2, 3, 2, 1]
nums.extend([4, 5])     # nums 变为 [2, 3, 2, 1, 4, 5]
print(nums.index(2))    # 0，第一个 2 的下标
print(nums.count(2))    # 2
print(nums.copy())      # [2, 3, 2, 1, 4, 5]
```

字典的 `update()`、`pop()` 和 `fromkeys()`：

```python
d = {"a": 1}

d.update({"b": 2, "a": 3})  # d 变为 {'a': 3, 'b': 2}
print(d.pop("b"))           # 2，d 变为 {'a': 3}
print(d)                    # {'a': 3}
print(dict.fromkeys(["x", "y"], 0))  # {'x': 0, 'y': 0}
```

集合的子集、超集和不相交判断：

```python
a = {1, 2, 3}
b = {1, 2}

print(b.issubset(a))        # True
print(a.issuperset(b))      # True
print(a.isdisjoint({4, 5})) # True
```

---

## 40. 力扣刷题常用 API（真题篇）：模板与实战

这一部分把前面学过的 API 串成真题模板，最后收束刷题流程和常见坑。

### 40.1 数组与字符串真题模板

#### 40.1.1 双指针：两数之和 II - 输入有序数组

```python
def two_sum_sorted(nums: list[int], target: int) -> list[int]:
    left, right = 0, len(nums) - 1
    while left < right:
        total = nums[left] + nums[right]
        if total == target:
            return [left, right]
        if total < target:
            left += 1   # 和太小，左指针右移
        else:
            right -= 1  # 和太大，右指针左移
    return []

print(two_sum_sorted([1, 2, 4, 7], 9))  # [1, 3]
```

#### 40.1.2 滑动窗口：无重复字符的最长子串

```python
def longest_unique_substring(s: str) -> int:
    left = 0
    window = set()
    best = 0

    for right, ch in enumerate(s):
        while ch in window:
            window.remove(s[left])  # 左边界右移，缩小窗口
            left += 1               # 左指针右移
        window.add(ch)              # 当前字符加入窗口
        best = max(best, right - left + 1)

    return best

print(longest_unique_substring("abcabcbb"))  # 3
```

#### 40.1.3 前缀和：和为 K 的子数组

```python
nums = [1, 2, 3, 4]

prefix = [0]
for num in nums:
    prefix.append(prefix[-1] + num)  # prefix 变为 [0, 1, 3, 6, 10]

print(prefix)                 # [0, 1, 3, 6, 10]
print(prefix[3] - prefix[1])  # 5，子数组 nums[1:3] 的和
```

#### 40.1.4 单调栈：下一个更大元素 I

```python
def next_greater(nums: list[int]) -> list[int]:
    result = [-1] * len(nums)
    stack = []  # 存下标，栈内对应值单调递减

    for i, num in enumerate(nums):
        while stack and nums[stack[-1]] < num:
            index = stack.pop()   # 弹出下标
            result[index] = num   # 找到右侧第一个更大值
        stack.append(i)           # 当前下标入栈

    return result

print(next_greater([2, 1, 2, 4, 3]))  # [4, 2, 4, -1, -1]
```

#### 40.1.5 动态规划：零钱兑换

```python
def coin_change(coins: list[int], amount: int) -> int:
    dp = [amount + 1] * (amount + 1)  # dp[i]：凑出金额 i 的最少硬币数
    dp[0] = 0  # 金额 0 需要 0 枚硬币

    for i in range(1, amount + 1):
        for coin in coins:
            if coin <= i:
                dp[i] = min(dp[i], dp[i - coin] + 1)  # 更新最少硬币数

    return dp[amount] if dp[amount] != amount + 1 else -1

print(coin_change([1, 2, 5], 11))  # 3
print(coin_change([2], 3))         # -1
```

### 40.2 图、树与链表真题模板

#### 40.2.1 BFS：网格中的最短路径

```python
from collections import deque

def shortest_path(grid: list[list[int]], start: tuple[int, int], end: tuple[int, int]) -> int:
    rows, cols = len(grid), len(grid[0])
    queue = deque([(start[0], start[1], 0)])  # (row, col, distance)
    visited = {start}

    while queue:
        r, c, dist = queue.popleft()  # 出队当前格子
        if (r, c) == end:
            return dist
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and grid[nr][nc] == 0 and (nr, nc) not in visited:
                visited.add((nr, nc))             # 标记已访问
                queue.append((nr, nc, dist + 1))  # 入队，距离加一

    return -1

grid = [
    [0, 0, 0],
    [1, 1, 0],
    [0, 0, 0],
]
print(shortest_path(grid, (0, 0), (2, 2)))  # 4
```

#### 40.2.2 DFS 与回溯：子集

```python
def subsets(nums: list[int]) -> list[list[int]]:
    result = []
    path = []

    def backtrack(start: int) -> None:
        result.append(path.copy())  # 复制当前路径，避免后续修改影响结果
        for i in range(start, len(nums)):
            path.append(nums[i])  # 选择当前元素
            backtrack(i + 1)
            path.pop()            # 回溯，撤销选择

    backtrack(0)
    return result

print(subsets([1, 2, 3]))  # [[], [1], [1, 2], [1, 2, 3], [1, 3], [2], [2, 3], [3]]
```

#### 40.2.3 二叉树：中序遍历

```python
class TreeNode:
    def __init__(self, val: int = 0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right

def inorder(root: TreeNode | None) -> list[int]:
    result = []

    def dfs(node: TreeNode | None) -> None:
        if node is None:
            return
        dfs(node.left)
        result.append(node.val)  # 访问当前节点
        dfs(node.right)

    dfs(root)
    return result
```

#### 40.2.4 链表：反转链表

```python
class ListNode:
    def __init__(self, val: int = 0, next: "ListNode | None" = None):
        self.val = val
        self.next = next

def reverse_list(head: ListNode | None) -> ListNode | None:
    prev = None
    while head:
        nxt = head.next   # 先记住下一个节点
        head.next = prev  # 反转当前节点的指针
        prev = head       # prev 前移
        head = nxt        # head 前移
    return prev
```

#### 40.2.5 并查集：连通分量

```python
class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))  # 每个元素自成一个集合
        self.rank = [0] * n

    def find(self, x: int) -> int:
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])  # 路径压缩
        return self.parent[x]

    def union(self, a: int, b: int) -> bool:
        root_a, root_b = self.find(a), self.find(b)
        if root_a == root_b:
            return False  # 已经在同一集合
        if self.rank[root_a] < self.rank[root_b]:
            root_a, root_b = root_b, root_a
        self.parent[root_b] = root_a  # 合并到 root_a
        if self.rank[root_a] == self.rank[root_b]:
            self.rank[root_a] += 1  # 合并后秩加一
        return True

uf = UnionFind(5)
print(uf.union(0, 1))  # True
print(uf.union(1, 2))  # True
print(uf.union(0, 2))  # False，已经在同一集合
```

### 40.3 高频坑与刷题流程

除法、取模和取整：

```python
print(5 / 2)       # 2.5，真除法返回 float
print(5 // 2)      # 2，向下取整
print(-5 // 2)     # -3，朝负无穷取整
print(-5 % 2)      # 1，Python 取模结果与除数同号
print(int(-2.9))   # -2，向零截断
print(round(2.5))  # 2，银行家舍入
```

`sort()` 原地修改并返回 `None`，`sorted()` 返回新列表：

```python
nums = [3, 1, 2]

result = nums.sort()  # result 为 None，nums 变为 [1, 2, 3]
print(result)         # None
print(sorted(nums))   # [1, 2, 3]
```

不要用可变对象作为默认参数：

```python
def bad(path, result=[]):  # 默认列表只创建一次，会被多次调用共享
    result.append(path)  # 把当前路径加入结果
    return result

print(bad("a"))  # ['a']
print(bad("b"))  # ['a', 'b']
```

字符串不可原地修改：

```python
s = "abc"
# s[0] = "x"  # TypeError: 'str' object does not support item assignment
s = "x" + s[1:]  # s 变为 'xbc'
print(s)         # xbc
```

不要边遍历边删除列表元素，遍历副本或用推导式：

```python
nums = [1, 2, 3, 4]

for num in nums.copy():  # 遍历副本
    if num % 2 == 0:
        nums.remove(num)  # nums 变为 [1, 3]

print(nums)  # [1, 3]
```

`heapq` 的常见坑：

- 默认是最小堆，大根堆要存负数；
- 元组堆如果第一个元素相同，会继续比较后面的元素；后面的对象不可比较时要加自增下标；
- `heapify()` 原地修改列表，不会返回新列表；
- 空堆调用 `heappop()` 会抛 `IndexError`。

最后是一张“看到需求 → 想到工具”的速查表：

| 需求 | 优先使用的 Python 工具 |
|---|---|
| 计数 | `collections.Counter`（一次性统计）/ `collections.defaultdict(int)`（边遍历边累加） |
| 分组 | `collections.defaultdict(list)` |
| 先进先出 | `collections.deque` |
| 后进先出 | `list` 的 `append()` / `pop()` |
| Top K / 第 K 大 | `heapq`（最小堆，维护大小为 k） |
| 最值流 | `heapq` |
| 有序数组查找 | `bisect_left` / `bisect_right` |
| 去重且保序 | `dict.fromkeys()` |
| 记忆化 | `functools.lru_cache` |
| 简单排序 | `sorted(key=...)` |
| 多字段排序 | `key=lambda x: (x.a, -x.b)` |
| 复杂比较器 | `functools.cmp_to_key` |
| 前缀和 | `itertools.accumulate` 或手写 |
| 枚举组合 | `itertools.combinations` / `permutations` |
| 图/网格遍历 | `deque` + `visited` 集合 |
| 最短路 | `heapq` + `dist` 数组 |
| 并查集 | 手写 `parent` + `rank` |

刷题时按这个顺序推进：

1. 先用最直白的暴力写法把题意跑通；
2. 再判断瓶颈是查找、计数、排序、枚举还是重复子问题；
3. 从上面的表里选数据结构和模板替换暴力部分；
4. 用空输入、单元素、重复值、极值四类用例自测；
5. 最后写清时间复杂度和空间复杂度。

---

## 最后的判断

面向 AI 开发，Python 最重要的不是记住所有语法，而是具备四层能力：

```text
语言层：对象、容器、函数、异常、类、类型。
数据层：文件、JSON、数组、批处理、生成器。
服务层：HTTP、API、校验、日志、配置、测试。
并发层：线程、进程、asyncio、超时、重试、限流。
```

掌握这些内容后，LangChain、模型 SDK、RAG、Agent 和推理服务中的大多数 Python 代码都会变成这些基础能力的组合，而不是完全陌生的新语法。
