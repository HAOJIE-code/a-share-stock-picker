"""Evaluate one stock over five supplied exchange sessions."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import combinations

Price = str | int | Fraction


@dataclass(frozen=True)
class Day:
    date: date
    open: Price | None = None
    close: Price | None = None
    high: Price | None = None
    low: Price | None = None
    factor: Price | None = 1
    suspended: bool = False
    trades: tuple[Price, ...] = ()
    complete: bool = False


@dataclass(frozen=True)
class Check:
    status: str
    value: Fraction | None
    limit: Fraction
    start: date
    end: date
    reason: str


@dataclass(frozen=True)
class Result:
    status: str
    checks: dict[str, Check]


def _price(value):
    if value is None:
        return None
    if isinstance(value, float):
        raise ValueError('价格和因子请用十进制字符串、整数或 Fraction')
    amount = Fraction(value)
    if amount <= 0:
        raise ValueError('价格和因子必须为正数')
    return amount


def _drop(high, low):
    return max(Fraction(0), (high - low) / high)


def _worst(observations, limit):
    known = [check for check in observations if check.value is not None]
    worst = max(known, key=lambda check: check.value, default=None)
    if worst is not None and worst.value > limit:
        return worst
    gaps = [check for check in observations if check.status == '待核验']
    return gaps[0] if gaps else worst


def _pair(first, second, limit):
    start, base, base_gap = first
    end, price, price_gap = second
    if base is None or price is None:
        return Check('待核验', None, limit, start, end, '、'.join(
            dict.fromkeys(gap for gap in (base_gap, price_gap) if gap)))
    value = _drop(base, price)
    return Check('失败' if value > limit else '通过', value, limit,
                 start, end, '可比价格序列')


def _point(day, field):
    if day.suspended:
        return day.date, None, '停牌'
    value, factor = _price(getattr(day, field)), _price(day.factor)
    if value is None:
        return day.date, None, '缺少日线价格'
    if factor is None:
        return day.date, None, '缺少复权因子'
    return day.date, value * factor, ''


def _intraday(day):
    limit = Fraction('0.06')
    if day.suspended:
        return Check('待核验', None, limit, day.date, day.date, '停牌')
    opening, close, high, low = map(_price, (day.open, day.close, day.high, day.low))
    trades = tuple(_price(price) for price in day.trades)
    if any(price is None for price in trades):
        raise ValueError('成交记录必须有价格')
    if day.complete and not trades:
        raise ValueError('完整成交序列不能为空')

    def evidence(value, reason):
        return Check('失败' if value > limit else '通过', value, limit,
                     day.date, day.date, reason)

    ordered = [price for price in (opening, *trades, close) if price is not None]
    bounds = [_drop(base, price) for base, price in combinations(
        [p for p in (opening, close) if p is not None], 2)]
    if opening is not None and low is not None:
        bounds.append(_drop(opening, low))
    if high is not None and close is not None:
        bounds.append(_drop(high, close))
    peak = max_drop = Fraction(0)
    for price in ordered:
        peak = max(peak, price)
        max_drop = max(max_drop, _drop(peak, price))
    if max(bounds, default=0) > limit or max_drop > limit:
        return evidence(max(max_drop, *bounds) if bounds else max_drop,
                        '已知先后顺序的日线价格或成交价')
    if day.complete:
        return evidence(max_drop, '完整有序成交')
    if high is not None and low is not None and _drop(high, low) <= limit:
        return evidence(_drop(high, low), '全天最高最低价给出的上界')
    return Check('待核验', None, limit, day.date, day.date,
                 '日线缺少最高或最低价且成交序列不完整'
                 if high is None or low is None else '高低点顺序不明且成交序列不完整')


def evaluate(days):
    """Use ascending exchange dates, including any suspended sessions."""
    days = tuple(days)
    if len(days) != 5 or any(a.date >= b.date for a, b in zip(days, days[1:])):
        raise ValueError('需要五个严格升序的交易所交易日')
    points = [_point(days[0], 'open'), *(_point(day, 'close') for day in days)]
    checks = {}
    start, base, base_gap = points[0]
    for index, limit in ((3, Fraction('0.15')), (5, Fraction('0.20'))):
        end, price, gap = points[index]
        value = (price - base) / base if price is not None and base is not None else None
        status = '待核验' if value is None else '通过' if value > limit else '失败'
        checks[f'return_{index}'] = Check(status, value, limit, start, end,
                                            base_gap or gap or '首日开盘至目标日收盘')

    checks['daily_loss'] = _worst(
        [_pair(a, b, Fraction('0.04')) for a, b in zip(points, points[1:])],
        Fraction('0.04'))
    checks['drawdown'] = _worst(
        [_pair(a, b, Fraction('0.08')) for a, b in combinations(points, 2)],
        Fraction('0.08'))
    checks['intraday'] = _worst([_intraday(day) for day in days], Fraction('0.06'))
    statuses = {check.status for check in checks.values()}
    status = '未命中' if '失败' in statuses else '待核验' if '待核验' in statuses else '命中'
    return Result(status, checks)
