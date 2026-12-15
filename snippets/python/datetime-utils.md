# 时间处理模板

> 遵守项目已有时区与时间库约定；通过注入时钟接口获取当前时间，避免业务逻辑直接调用裸系统时钟以保持可测性与时区一致。

## 依赖注入示例（Python 标准库）

```python
from datetime import datetime, timezone
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


# 使用注入的时钟获取与格式化时间
def format_iso(clock: Clock) -> str:
    return clock.now().isoformat()
```
