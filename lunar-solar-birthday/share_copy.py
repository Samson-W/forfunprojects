#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""趣味分享文案生成模块。

趣味文案面向当前日期之后的下一场重合：先看下一个农历生日是什么时候，
再从下一个农历生日起算还要等几年。年份差统一称为“出生后第 N 年”，
不使用精确周岁表述。趣味文案不替代真实计算结果。
"""
from __future__ import annotations

from datetime import date

WAITING_TIER_LABELS = {
    "quick": "很快就能重合",
    "patience": "耐心等待",
    "longevity": "长寿挑战",
    "legend": "传奇长寿",
    "epic": "史诗级挑战",
    "time_travel": "穿越时空",
}
_WAITING_TIER_BOUNDARIES = (
    ("quick", 5),
    ("patience", 30),
    ("longevity", 100),
    ("legend", 500),
    ("epic", 1000),
    ("time_travel", None),
)


def get_waiting_tier(offset: int) -> str:
    """按整年等待年数返回档位代码。"""
    if offset < 1:
        raise ValueError("等待年数必须大于或等于 1。")
    for tier, max_years in _WAITING_TIER_BOUNDARIES:
        if max_years is None or offset <= max_years:
            return tier
    return "time_travel"


def _parse_solar_date(date_text: str) -> date:
    try:
        return date.fromisoformat(date_text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"公历日期格式应为 YYYY-MM-DD，收到：{date_text!r}") from exc


def _solar_date_cn(value: date) -> str:
    return f"{value.year} 年 {value.month} 月 {value.day} 日"


def _add_years(start_date: date, years: int) -> date:
    target_year = start_date.year + years
    if target_year > date.max.year:
        return date.max
    try:
        return start_date.replace(year=target_year)
    except ValueError:
        return start_date.replace(year=target_year, day=28)


def _waiting_tier_for_dates(start_date: date, end_date: date) -> str:
    for tier, max_years in _WAITING_TIER_BOUNDARIES:
        if max_years is None or end_date <= _add_years(start_date, max_years):
            return tier
    return "time_travel"


def _waiting_duration_text(start_date: date, end_date: date) -> str:
    years = end_date.year - start_date.year
    anniversary = _add_years(start_date, years)
    if anniversary > end_date:
        years -= 1
        anniversary = _add_years(start_date, years)
    days = (end_date - anniversary).days
    if years == 0:
        return f"{days} 天"
    if days == 0:
        return f"{years} 年"
    return f"{years} 年零 {days} 天"


def _upcoming_match_celebration(
    *,
    next_birthday_date: date,
    next_match_date: date,
    next_match_year: int,
    next_match_offset: int,
) -> str:
    match_ctx = (
        f"你的下一次双份生日在公历 {_solar_date_cn(next_match_date)}"
        f"（农历 {next_match_year} 年，出生后第 {next_match_offset} 年）"
    )
    if next_match_date == next_birthday_date:
        return (
            f"{match_ctx}。这一天恰好也是你的农历生日，"
            "不用再等，双份生日快乐！"
        )

    duration = _waiting_duration_text(next_birthday_date, next_match_date)
    wait = f"从下一个农历生日起算，还要再等 {duration}。"
    tier = _waiting_tier_for_dates(next_birthday_date, next_match_date)
    if tier == "quick":
        return f"{match_ctx}。{wait}这运气简直是历法界的锦鲤！"
    if tier == "patience":
        return f"{match_ctx}。{wait}耐心值拉满，好日子值得等！"
    if tier == "longevity":
        return f"{match_ctx}。{wait}坚持就是胜利，先定个健康小目标！"
    if tier == "legend":
        return (
            f"{match_ctx}。{wait}"
            "建议从现在开始好好锻炼身体，争取亲自等到那一天。"
        )
    if tier == "epic":
        return f"{match_ctx}。{wait}这是给后代布置的长线任务，史诗级挑战！"
    return f"{match_ctx}。{wait}历法都替你写好了科幻剧本，穿越时空！"


def generate_fun_text(
    *,
    status: str,
    search_years: int,
    next_match_offset: int | None = None,
    next_match_year: int | None = None,
    next_match_solar_date: str | None = None,
    next_birthday_offset: int | None = None,
    next_birthday_year: int | None = None,
    next_birthday_solar_date: str | None = None,
    today_solar_date: str | None = None,
    match_count: int = 0,
    calculated_years: int | None = None,
    skipped_years_count: int = 0,
) -> str:
    """根据真实搜索结果生成面向下一次重合的趣味文案。

    status 为 FOUND / NOT_FOUND / PARTIAL_FOUND / INCOMPLETE。
    有未来重合时，next_* 为今天之后最近的生日和重合信息，等待时间按这两个
    公历日期的实际间隔计算；没有未来重合时 next_match_offset 为 None。
    """
    if search_years < 1:
        raise ValueError("搜索年限必须大于或等于 1。")
    if status not in {"FOUND", "NOT_FOUND", "PARTIAL_FOUND", "INCOMPLETE"}:
        raise ValueError(f"未知状态：{status}")

    birthday_fields = (
        next_birthday_offset,
        next_birthday_year,
        next_birthday_solar_date,
    )
    has_next_birthday = all(value is not None for value in birthday_fields)
    partial_birthday = any(value is not None for value in birthday_fields) and not has_next_birthday
    if partial_birthday:
        raise ValueError("下一个农历生日信息必须同时提供偏移、农历年份和公历日期。")

    has_match = status in {"FOUND", "PARTIAL_FOUND"}
    if has_match:
        if (
            next_match_offset is None
            or next_match_year is None
            or next_match_solar_date is None
        ):
            raise ValueError("有重合结果时必须提供下一次重合的偏移、农历年份和公历日期。")
        if not has_next_birthday:
            raise ValueError("有重合结果时必须提供下一个农历生日信息。")
        if next_birthday_offset < 1 or next_match_offset < 1:
            raise ValueError("出生后年份偏移必须大于或等于 1。")
        if match_count < 1:
            raise ValueError("有重合结果时 match_count 必须大于或等于 1。")

        next_birthday_date = _parse_solar_date(next_birthday_solar_date)
        next_match_date = _parse_solar_date(next_match_solar_date)
        if next_match_date < next_birthday_date:
            raise ValueError("下一次重合日期不能早于下一个农历生日。")

        text = _upcoming_match_celebration(
            next_birthday_date=next_birthday_date,
            next_match_date=next_match_date,
            next_match_year=next_match_year,
            next_match_offset=next_match_offset,
        )
        if today_solar_date is not None and next_match_date > next_birthday_date:
            today_date = _parse_solar_date(today_solar_date)
            if today_date > next_birthday_date:
                raise ValueError("今天不能晚于下一个农历生日。")
            days_to_birthday = (next_birthday_date - today_date).days
            days_after_birthday = (next_match_date - next_birthday_date).days
            total_days = (next_match_date - today_date).days
            text += (
                f"从今天（{_solar_date_cn(today_date)}）到下一次重合还有 "
                f"{total_days} 天，其中到下一个农历生日 {days_to_birthday} 天，"
                f"生日之后 {days_after_birthday} 天。"
            )
        text += f"本次共搜索 {search_years} 年，找到 {match_count} 次重合。"
        if status == "PARTIAL_FOUND":
            if calculated_years is None:
                raise ValueError("PARTIAL_FOUND 必须提供 calculated_years。")
            if skipped_years_count < 1:
                raise ValueError("PARTIAL_FOUND 必须至少包含 1 个无法计算的年份。")
            text += (
                f"其中 {calculated_years} 年成功计算，另有 {skipped_years_count} 年"
                "无法计算；已找到的重合年份不受影响。"
            )
        return text

    if next_match_offset is not None:
        raise ValueError("没有未来重合时 next_match_offset 应为 None。")

    if status == "NOT_FOUND":
        if skipped_years_count != 0:
            raise ValueError("NOT_FOUND 不应包含跳过年份。")
        return (
            f"本次搜索的 {search_years} 年里暂时没有等到下一次重合。"
            "可以继续延长查询年限，我再帮你看看后面的生日！"
        )

    if calculated_years is None:
        raise ValueError("INCOMPLETE 必须提供 calculated_years。")
    if skipped_years_count < 1:
        raise ValueError("INCOMPLETE 必须至少包含 1 个无法计算的年份。")
    return (
        f"本次搜索的 {search_years} 年里，有 {skipped_years_count} 年无法计算，"
        f"成功计算的 {calculated_years} 年里暂时没找到下一次重合。"
        "先别急着下结论，可以延长查询年限再试试！"
    )


__all__ = [
    "WAITING_TIER_LABELS",
    "get_waiting_tier",
    "generate_fun_text",
]
