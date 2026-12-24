#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Birthday Lab：农历生日与公历生日重合查询。

安装：python -m pip install -r requirements.txt
示例：python3 lunar-solar-birthday.py 1990 8 15
闰月：python3 lunar-solar-birthday.py 2017 6 1 --leap-fallback
JSON：python3 lunar-solar-birthday.py 1990 8 15 --json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from typing import Any

try:
    from calendar_engine import (
        CalendarEngineError,
        SUPPORTED_MAX_YEAR,
        SUPPORTED_MIN_YEAR,
        get_leap_month,
        lunar_month_days,
        lunar_to_solar,
    )
    from share_copy import generate_fun_text
except ImportError as exc:
    print(str(exc), file=sys.stderr)
    raise SystemExit(1)

DEFAULT_SEARCH_YEARS = 150
MIN_YEAR, MAX_YEAR = SUPPORTED_MIN_YEAR, SUPPORTED_MAX_YEAR
LUNAR_MONTHS = ["正", "二", "三", "四", "五", "六", "七", "八", "九", "十", "冬", "腊"]
LUNAR_DAYS = [
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
]


class BirthdayQueryError(ValueError):
    """输入日期或查询范围错误。"""


def lunar_date_cn(month: int, day: int, leap: bool = False) -> str:
    return f"{'闰' if leap else ''}{LUNAR_MONTHS[month - 1]}月{LUNAR_DAYS[day - 1]}"


def lunar_month_label(month: int, leap: bool = False) -> str:
    return f"{'闰' if leap else ''}{LUNAR_MONTHS[month - 1]}月"


def validate_request(year: int, month: int, day: int, years: int) -> None:
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise BirthdayQueryError(f"农历年份必须在 {MIN_YEAR} 至 {MAX_YEAR} 之间。")
    if not 1 <= month <= 12:
        raise BirthdayQueryError("农历月份必须在 1 至 12 之间。")
    if not 1 <= day <= 30:
        raise BirthdayQueryError("农历日期必须在 1 至 30 之间。")
    if years < 1:
        raise BirthdayQueryError("搜索年限必须是大于或等于 1 的整数。")
    if year + years > MAX_YEAR:
        raise BirthdayQueryError(
            f"搜索结束年份 {year + years} 超出历法库支持范围上限 {MAX_YEAR}；"
            f"从 {year} 年开始最多可搜索 {MAX_YEAR - year} 年。"
        )


def resolve_birth_date(
    year: int, month: int, day: int, leap: bool, leap_fallback: bool
) -> tuple[tuple[int, int, int], bool, str | None]:
    requested_leap = leap or leap_fallback
    birth_leap = requested_leap
    fallback_message = None

    if birth_leap:
        leap_days = lunar_month_days(year, month, True)
        if leap_days is None:
            if leap_fallback:
                birth_leap = False
                fallback_message = (
                    f"提示：{year} 年没有闰{LUNAR_MONTHS[month - 1]}月，"
                    f"已按普通月 {lunar_date_cn(month, day, False)} 计算。"
                )
            else:
                other_leap = get_leap_month(year)
                if other_leap:
                    extra = f"这一年闰的是{LUNAR_MONTHS[other_leap - 1]}月"
                else:
                    extra = "这一年没有闰月"
                raise BirthdayQueryError(
                    f"{year} 年没有闰{LUNAR_MONTHS[month - 1]}月（{extra}）。\n"
                    "如果生日是普通月，请去掉 --leap；"
                    "如果想按普通月计算，请用 --leap-fallback。"
                )
        elif day > leap_days:
            raise BirthdayQueryError(
                f"{year} 年农历闰{LUNAR_MONTHS[month - 1]}月没有 {day} 日"
                f"（该月只有 {leap_days} 天）。"
            )

    days = lunar_month_days(year, month, birth_leap)
    if days is None:
        raise BirthdayQueryError(f"{year} 年没有农历{lunar_month_label(month, birth_leap)}。")
    if day > days:
        raise BirthdayQueryError(
            f"{year} 年农历{lunar_month_label(month, birth_leap)}没有 {day} 日"
            f"（该月只有 {days} 天）。"
        )

    try:
        base = lunar_to_solar(year, month, day, birth_leap)
    except CalendarEngineError as exc:
        raise BirthdayQueryError(
            f"{year} 年出生农历日期无法转换为公历（可能超出历法支持范围）。"
        ) from exc
    return base, birth_leap, fallback_message


def build_share_text(years: int, matches: list[dict[str, Any]], status: str) -> str:
    if matches:
        years_text = "、".join(
            f"{item['year']} 年（出生后第 {item['yearOffset']} 年）" for item in matches
        )
        return (
            f"从出生起往后查了 {years} 年，我的农历生日和公历生日在 {years_text}撞在了同一天！"
            "你的生日有没有这种巧合？把你的农历生日发我，我帮你查～"
        )
    if status == "INCOMPLETE":
        return (
            f"从出生起往后查了 {years} 年，在我能算出来的年份里，"
            "农历生日和公历生日暂时没撞上，"
            "你的呢？把你的农历生日发我，我帮你查～"
        )
    return (
        f"从出生起往后查了 {years} 年，我的农历生日和公历生日一次都没撞上，"
        "你的呢？把你的农历生日发我，我帮你查～"
    )


def query_birthday(
    year: int,
    month: int,
    day: int,
    leap: bool = False,
    years: int | None = None,
    leap_fallback: bool = False,
    auto_extend: bool | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """核心业务函数：返回字典，不打印内容，便于 Flask/FastAPI 调用。

    years 省略且 auto_extend 未显式设为 False 时，先搜索默认 150 年；
    若这 150 年没有今天之后的重合，会继续逐年后查直到首次未来重合或到达 9999 年上限。
    today 省略时使用本地当前日期；趣味文案只参考今天之后的下一场重合。
    """
    if years is None:
        years = DEFAULT_SEARCH_YEARS
        if auto_extend is None:
            auto_extend = True
    elif auto_extend is None:
        auto_extend = False
    if today is None:
        today = date.today()
    validate_request(year, month, day, years)
    requested_leap = leap or leap_fallback
    base, birth_leap, fallback_message = resolve_birth_date(
        year, month, day, requested_leap, leap_fallback
    )
    base_y, base_m, base_d = base

    matches: list[dict[str, Any]] = []
    skipped_years: list[dict[str, str | int]] = []
    calculated_years = 0
    searched_years = 0
    next_birthday: dict[str, Any] | None = None
    next_match: dict[str, Any] | None = None
    max_offset = MAX_YEAR - year if auto_extend else years

    for offset in range(1, max_offset + 1):
        if auto_extend and next_match is not None and offset > years:
            break
        searched_years = offset
        target_year = year + offset
        used_leap = birth_leap

        try:
            if birth_leap:
                if get_leap_month(target_year) == month:
                    used_leap = True
                elif leap_fallback:
                    used_leap = False
                else:
                    skipped_years.append({
                        "year": target_year,
                        "code": "NO_LEAP_MONTH",
                        "reason": f"{target_year} 年没有闰{LUNAR_MONTHS[month - 1]}月",
                    })
                    continue

            days = lunar_month_days(target_year, month, used_leap)
        except CalendarEngineError:
            skipped_years.append({
                "year": target_year,
                "code": "CONVERSION_FAILED",
                "reason": f"{target_year} 年农历{lunar_month_label(month, used_leap)}日期转换失败",
            })
            continue

        if days is None:
            if used_leap:
                skipped_years.append({
                    "year": target_year,
                    "code": "NO_LEAP_MONTH",
                    "reason": f"{target_year} 年没有闰{LUNAR_MONTHS[month - 1]}月",
                })
            else:
                skipped_years.append({
                    "year": target_year,
                    "code": "CONVERSION_FAILED",
                    "reason": f"{target_year} 年农历{lunar_month_label(month, False)}日期转换失败",
                })
            continue

        if day > days:
            skipped_years.append({
                "year": target_year,
                "code": "DAY_OUT_OF_RANGE",
                "reason": (
                    f"{target_year} 年农历{lunar_month_label(month, used_leap)}没有 {day} 日"
                    f"（该月只有 {days} 天）"
                ),
            })
            continue

        try:
            solar_y, solar_m, solar_d = lunar_to_solar(target_year, month, day, used_leap)
        except CalendarEngineError:
            skipped_years.append({
                "year": target_year,
                "code": "CONVERSION_FAILED",
                "reason": f"{target_year} 年农历{lunar_month_label(month, used_leap)}日期转换失败",
            })
            continue

        calculated_years += 1
        solar_date_text = f"{solar_y:04d}-{solar_m:02d}-{solar_d:02d}"
        solar_date_value = date(solar_y, solar_m, solar_d)
        if next_birthday is None and solar_date_value >= today:
            next_birthday = {
                "year": target_year,
                "yearOffset": offset,
                "solarDate": solar_date_text,
            }
        if (solar_m, solar_d) == (base_m, base_d):
            match = {
                "year": target_year,
                "yearOffset": offset,
                "solarDate": solar_date_text,
                "solarMonth": solar_m,
                "solarDay": solar_d,
                "lunarDate": lunar_date_cn(month, day, used_leap),
                "isLeapMonth": used_leap,
            }
            matches.append(match)
            if next_match is None and solar_date_value >= today:
                next_match = match

    years = searched_years
    if skipped_years:
        status = "PARTIAL_FOUND" if matches else "INCOMPLETE"
    else:
        status = "FOUND" if matches else "NOT_FOUND"

    result: dict[str, Any] = {
        "success": True,
        "status": status,
        "lunarBirthday": {
            "year": year,
            "month": month,
            "day": day,
            "isLeapMonth": birth_leap,
            "requestedIsLeapMonth": requested_leap,
            "display": f"{year}年{lunar_date_cn(month, day, birth_leap)}",
            "fallbackUsed": fallback_message is not None,
            "fallbackMessage": fallback_message,
        },
        "birthSolarDate": f"{base_y:04d}-{base_m:02d}-{base_d:02d}",
        "search": {
            "startYear": year + 1,
            "endYear": year + years,
            "requestedYears": years,
            "calculatedYears": calculated_years,
            "skippedYearsCount": len(skipped_years),
        },
        "matches": matches,
        "matchCount": len(matches),
        "skippedYears": skipped_years,
        "shareText": "",
        "funText": "",
    }
    result["shareText"] = build_share_text(years, matches, status)
    fun_status = status
    if next_match is None and status in {"FOUND", "PARTIAL_FOUND"}:
        fun_status = "INCOMPLETE" if skipped_years else "NOT_FOUND"
    result["funText"] = generate_fun_text(
        status=fun_status,
        search_years=years,
        next_match_offset=next_match["yearOffset"] if next_match else None,
        next_match_year=next_match["year"] if next_match else None,
        next_match_solar_date=next_match["solarDate"] if next_match else None,
        next_birthday_offset=next_birthday["yearOffset"] if next_birthday else None,
        next_birthday_year=next_birthday["year"] if next_birthday else None,
        next_birthday_solar_date=next_birthday["solarDate"] if next_birthday else None,
        today_solar_date=today.isoformat(),
        match_count=len(matches),
        calculated_years=calculated_years,
        skipped_years_count=len(skipped_years),
    )
    return result


def skipped_summary_label(code: str, month: int, day: int) -> str:
    if code == "NO_LEAP_MONTH":
        return f"该年没有闰{LUNAR_MONTHS[month - 1]}月"
    if code == "DAY_OUT_OF_RANGE":
        return f"该农历月没有 {day} 日"
    return "历法转换失败"


def print_human_result(result: dict[str, Any], list_skipped: bool = False) -> None:
    lunar = result["lunarBirthday"]
    search = result["search"]
    year = lunar["year"]
    month = lunar["month"]
    day = lunar["day"]
    years = search["requestedYears"]
    base_y, base_m, base_d = (int(part) for part in result["birthSolarDate"].split("-"))
    lunar_cn = lunar_date_cn(month, day, lunar["isLeapMonth"])

    if lunar["fallbackMessage"]:
        print(lunar["fallbackMessage"])
    print(f"你的农历生日：{year} 年 {lunar_cn}")
    print(f"出生那天对应的公历：{base_y} 年 {base_m} 月 {base_d} 日")
    print()

    if result["matches"]:
        print(
            f"从 {year} 年出生算起，查到 {search['endYear']} 年（出生后第 {years} 年），"
            "农历生日和公历生日会在这些年份撞个满怀："
        )
        for item in result["matches"]:
            print(
                f"  · {item['year']} 年（出生后第 {item['yearOffset']} 年）："
                f"农历 {item['lunarDate']} → 公历 {item['solarMonth']} 月 {item['solarDay']} 日"
            )
        print()
        print(f"一共 {result['matchCount']} 次。每逢这些年份，就是你的双份生日。")
    else:
        if result["status"] == "INCOMPLETE":
            print(
                f"从 {year} 年出生算到 {search['endYear']} 年（出生后第 {years} 年），"
                f"在成功计算的 {search['calculatedYears']} 年里，农历生日和公历生日一次都没撞上。"
            )
        else:
            print(
                f"从 {year} 年出生算到 {search['endYear']} 年（出生后第 {years} 年），"
                "农历生日和公历生日一次都没撞上。"
            )
        print("虽然有点可惜，但每一年的生日都是独一无二的。")

    if result["skippedYears"]:
        counts = Counter(item["code"] for item in result["skippedYears"])
        parts = "、".join(
            f"{skipped_summary_label(code, month, day)}：{count} 年"
            for code, count in counts.items()
        )
        print()
        print(
            f"注意：共查询 {years} 年，成功计算 {search['calculatedYears']} 年，"
            f"跳过 {search['skippedYearsCount']} 年（{parts}）。"
        )
        if result["status"] == "INCOMPLETE":
            print("由于有年份无法计算，暂时不能断言完全没有重合。")
        if list_skipped:
            print("跳过年份：")
            for item in result["skippedYears"]:
                print(f"  · {item['reason']}")

    print()
    print("分享文案：")
    print(result["shareText"])
    print()
    print("趣味文案：")
    print(result["funText"])


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="查一查：你的农历生日和公历生日，会在哪些年份撞在同一天？"
    )
    parser.add_argument("year", type=int, help="农历出生年")
    parser.add_argument("month", type=int, help="农历出生月")
    parser.add_argument("day", type=int, help="农历出生日")
    parser.add_argument(
        "-n", "--years", type=int, default=None,
        help=(
            f"从出生年往后固定查多少年（默认 {DEFAULT_SEARCH_YEARS}；"
            f"未指定时若前 {DEFAULT_SEARCH_YEARS} 年没有今天之后的未来重合，"
            f"会继续查到首次未来重合，最多到 {MAX_YEAR} 年）"
        ),
    )
    parser.add_argument("--leap", action="store_true", help="出生月是闰月")
    parser.add_argument(
        "--leap-fallback",
        action="store_true",
        help="出生月是闰月；某年没有这个闰月时改按普通月过生日（自动包含 --leap）",
    )
    parser.add_argument("--json", action="store_true", help="输出 JSON，便于后端/API 调用")
    parser.add_argument("--list-skipped", action="store_true", help="逐条列出被跳过的年份及原因")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = query_birthday(
            args.year,
            args.month,
            args.day,
            leap=args.leap,
            years=args.years,
            leap_fallback=args.leap_fallback,
        )
    except BirthdayQueryError as exc:
        print(f"输入错误：{exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"程序运行失败：{exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_human_result(result, list_skipped=args.list_skipped)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
