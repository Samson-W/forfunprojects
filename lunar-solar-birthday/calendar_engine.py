#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tyme4py 历法引擎适配层。

业务代码只调用本模块暴露的三个函数，不直接依赖 tyme4py 对象：
- lunar_to_solar(year, month, day, leap=False)
- lunar_month_days(year, month, leap=False)
- get_leap_month(year)
"""
from __future__ import annotations

try:
    from tyme4py.lunar import LunarDay, LunarMonth, LunarYear
except ImportError as exc:
    raise ImportError(
        "缺少依赖 tyme4py，请执行：python -m pip install -r requirements.txt"
    ) from exc

SUPPORTED_MIN_YEAR = 1
SUPPORTED_MAX_YEAR = 9999


class CalendarEngineError(ValueError):
    """历法引擎无法完成年份、月份或日期计算时抛出的异常。"""


def _validate_year(year: int) -> None:
    if not SUPPORTED_MIN_YEAR <= year <= SUPPORTED_MAX_YEAR:
        raise CalendarEngineError(
            f"历法引擎仅支持 {SUPPORTED_MIN_YEAR} 至 {SUPPORTED_MAX_YEAR} 年，收到：{year}"
        )


def _validate_month(month: int) -> None:
    if not 1 <= month <= 12:
        raise CalendarEngineError(f"农历月份必须在 1 至 12 之间，收到：{month}")


def _signed_month(month: int, leap: bool) -> int:
    return -month if leap else month


def lunar_to_solar(
    year: int, month: int, day: int, leap: bool = False
) -> tuple[int, int, int]:
    """把农历日期转换为公历 (年, 月, 日)。

    leap=True 表示 month 是闰月，对应 tyme4py 的负数月份。
    日期不存在、闰月不存在或转换结果超出公历 1～9999 年时抛出 CalendarEngineError。
    """
    _validate_year(year)
    _validate_month(month)
    if not 1 <= day <= 30:
        raise CalendarEngineError(f"农历日期必须在 1 至 30 之间，收到：{day}")
    signed_month = _signed_month(month, leap)
    try:
        solar_day = LunarDay.from_ymd(year, signed_month, day).get_solar_day()
        return solar_day.get_year(), solar_day.get_month(), solar_day.get_day()
    except Exception as exc:
        raise CalendarEngineError(
            f"无法将农历 {year} 年 {signed_month} 月 {day} 日转换为公历：{exc}"
        ) from exc


def get_leap_month(year: int) -> int:
    """返回该农历年的闰月月份；没有闰月时返回 0。"""
    _validate_year(year)
    try:
        return LunarYear.from_year(year).get_leap_month()
    except Exception as exc:
        raise CalendarEngineError(
            f"无法读取农历 {year} 年的闰月信息：{exc}"
        ) from exc


def lunar_month_days(year: int, month: int, leap: bool = False) -> int | None:
    """返回指定农历月的天数；请求的闰月在该年不存在时返回 None。"""
    _validate_year(year)
    _validate_month(month)
    if leap and get_leap_month(year) != month:
        return None
    signed_month = _signed_month(month, leap)
    try:
        return LunarMonth.from_ym(year, signed_month).get_day_count()
    except Exception as exc:
        raise CalendarEngineError(
            f"无法读取农历 {year} 年 {signed_month} 月的天数：{exc}"
        ) from exc


__all__ = [
    "CalendarEngineError",
    "SUPPORTED_MIN_YEAR",
    "SUPPORTED_MAX_YEAR",
    "lunar_to_solar",
    "lunar_month_days",
    "get_leap_month",
]
