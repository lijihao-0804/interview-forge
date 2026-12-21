<!-- {"category":"智能体工程","difficulty":"中等","track":"both","priority":"P0","method":"动态注册与异步超时","time":"O(r × (k + T))","space":"O(m + r + k)","invariant":"一次调用固定工具版本，每次尝试独立计时并记录结果。"} -->
### 题目与约束

实现单事件循环内的调度器。注册工具名、整数参数名集合和支持取消的异步函数，同名注册覆盖。调用传入名称、参数字典、正超时秒数与非负重试次数。未知工具抛 KeyError，参数错误抛 ValueError，均不执行。仅超时和临时错误可重试，最终返回工具值或抛出末次异常。

例如 double(x=3) 首次临时失败，重试一次返回 6，记录应为第 1 次 Retry、第 2 次 ok。

### 思路推导

先取出函数并检查参数，避免把配置问题带入循环。每轮创建新协程，wait_for 到期会取消任务并等待清理。用 finally 写入工具名、轮次与状态，普通异常直接向上传递。

### Python 实现

```python
import asyncio

class Retry(Exception):
    pass

class Scheduler:
    def __init__(self):
        self.tools = {}
        self.log = []

    def register(self, name, keys, fn):
        self.tools[name] = (frozenset(keys), fn)

    async def call(self, name, args, timeout, retries=0):
        keys, fn = self.tools[name]
        args = dict(args)
        if (timeout <= 0 or retries < 0 or args.keys() != keys
                or any(type(v) is not int for v in args.values())):
            raise ValueError("invalid request")
        for i in range(1, retries + 2):
            status = "cancelled"
            try:
                value = await asyncio.wait_for(fn(**args), timeout)
                status = "ok"
                return value
            except Exception as exc:
                status = type(exc).__name__
                if i > retries or not isinstance(exc, (Retry, asyncio.TimeoutError)):
                    raise
            finally:
                self.log.append((name, i, status))

async def demo():
    s = Scheduler()
    async def double(x):
        if not s.log:
            raise Retry()
        return x * 2

    s.register("double", ["x"], double)
    assert await s.call("double", {"x": 3}, 1, 1) == 6
    assert s.log == [("double", 1, "Retry"), ("double", 2, "ok")]
    stopped = asyncio.Event()
    async def slow():
        try:
            await asyncio.sleep(10)
        finally:
            stopped.set()

    s.register("double", [], slow)
    try:
        await s.call("double", {}, 0.02)
    except asyncio.TimeoutError:
        assert stopped.is_set()
    else:
        raise AssertionError("expected timeout")

asyncio.run(demo())
```

### 复杂度

O(r × (k + T)) 时间，O(m + r + k) 空间。r 为最多尝试次数，k 为参数数，T 为单次工具耗时上界（含取消清理），m 为注册表总大小。空间计本次新增日志，忽略工具内部开销。

### 易错点与扩展

同步阻塞代码会卡住事件循环。超时也可能发生在外部写入之后，有副作用的工具应复用同一幂等键。
