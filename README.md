# A 股选股助手

当前阶段状态、数据位置及续接顺序见[第一阶段交接](第一阶段交接.md)。

## 五日命中判定器

本地验证使用 Python 3.12.11。仅依赖 Python 标准库，安装 Python 后可在项目目录直接运行。

```powershell
python -B -m unittest discover -v
```

模型组与随机组调用同一个 `five_day.evaluate(days)`。调用方按交易所日历传入预测日之后严格升序的五个 `Day`，停牌日用 `suspended=True` 保留在原位置。

- 日线和成交价传原始价，使用十进制字符串、整数或 Fraction。未知字段填 `None`。
- `factor` 是原始价乘以该值即可换算到窗口统一基准的乘数。默认 1 表示原价已可比。需要换算但因子未知时显式填写 `None`。
- `trades` 按成交先后提供。已确认覆盖全天才设 `complete=True`。部分成交仅能证明已观察到的回落，日线另外提供上界或有确定时序的失败证据。
- `Result.checks` 按条件返回状态、起止日期、比率、阈值和理由。若理由为日线高低价上界，数值表示上界。证据不足时比率为 `None`。

```python
from five_day import evaluate

# days 是调用方准备的五个 Day
result = evaluate(days)
print(result.status)
for rule, check in result.checks.items():
    value = '未知' if check.value is None else f'{float(check.value):.4%}'
    print(rule, check.status, check.start, check.end, value,
          f'{float(check.limit):.0%}', check.reason)
```

日线推断依照当前需求中拟议的免费数据核验步骤。按日期及成交序号整理数据、确认序列完整性和解析复权因子由数据接入层承担。
