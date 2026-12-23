#!/usr/bin/env python3
import argparse
from lunar_python import Lunar, LunarYear

LUNAR_MONTHS = ["正", "二", "三", "四", "五", "六", "七", "八", "九", "十", "冬", "腊"]
LUNAR_DAYS = [
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
]


def lunar_to_solar(year, month, day, leap=False):
    m = -month if leap else month
    solar = Lunar.fromYmd(year, m, day).getSolar()
    return solar.getYear(), solar.getMonth(), solar.getDay()


def lunar_date_cn(month, day, leap=False):
    return f"{'闰' if leap else ''}{LUNAR_MONTHS[month - 1]}月{LUNAR_DAYS[day - 1]}"


def lunar_month_days(year, month, leap=False):
    target = -month if leap else month
    for item in LunarYear.fromYear(year).getMonths():
        if item.getMonth() == target:
            return item.getDayCount()
    return None


def main():
    parser = argparse.ArgumentParser(
        description="查一查：你的农历生日和公历生日，会在哪些年份撞在同一天？"
    )
    parser.add_argument("year", type=int, help="农历出生年")
    parser.add_argument("month", type=int, help="农历出生月")
    parser.add_argument("day", type=int, help="农历出生日")
    parser.add_argument(
        "-n", "--years", type=int, default=150,
        help="从出生年往后查多少年，即查到多少岁（默认 150）"
    )
    parser.add_argument("--leap", action="store_true", help="出生月是闰月")
    parser.add_argument(
        "--leap-fallback",
        action="store_true",
        help="出生月是闰月；某年没有这个闰月时改按普通月过生日（自动包含 --leap）",
    )
    args = parser.parse_args()

    if args.years < 1:
        parser.error("-n/--years 必须是正整数")
    if not (1 <= args.month <= 12 and 1 <= args.day <= 30):
        parser.error("农历月份需在 1-12，日期需在 1-30")
    if args.leap_fallback:
        args.leap = True

    birth_leap = args.leap
    fallback_note = None
    try:
        base_y, base_m, base_d = lunar_to_solar(
            args.year, args.month, args.day, birth_leap
        )
    except Exception:
        if birth_leap:
            days = lunar_month_days(args.year, args.month, True)
            if days is None and args.leap_fallback:
                birth_leap = False
                try:
                    base_y, base_m, base_d = lunar_to_solar(
                        args.year, args.month, args.day, False
                    )
                except Exception:
                    normal_days = lunar_month_days(args.year, args.month, False)
                    print(
                        f"{args.year} 年农历{LUNAR_MONTHS[args.month - 1]}月没有 "
                        f"{args.day} 日（该月只有 {normal_days} 天）。"
                    )
                    raise SystemExit(1)
                fallback_note = (
                    f"提示：{args.year} 年没有闰{LUNAR_MONTHS[args.month - 1]}月，"
                    f"已按普通月 {lunar_date_cn(args.month, args.day, False)} 计算。"
                )
            elif days is None:
                other_leap = LunarYear.fromYear(args.year).getLeapMonth()
                if other_leap:
                    extra = f"这一年闰的是{LUNAR_MONTHS[other_leap - 1]}月"
                else:
                    extra = "这一年没有闰月"
                print(
                    f"{args.year} 年没有闰{LUNAR_MONTHS[args.month - 1]}月（{extra}）。"
                )
                print(
                    "如果生日是普通月，请去掉 --leap；"
                    "如果想按普通月计算，请用 --leap-fallback。"
                )
                raise SystemExit(1)
            else:
                print(
                    f"{args.year} 年农历闰{LUNAR_MONTHS[args.month - 1]}月没有 "
                    f"{args.day} 日（该月只有 {days} 天）。"
                )
                raise SystemExit(1)
        else:
            days = lunar_month_days(args.year, args.month, False)
            print(
                f"{args.year} 年农历{LUNAR_MONTHS[args.month - 1]}月没有 "
                f"{args.day} 日（该月只有 {days} 天）。"
            )
            raise SystemExit(1)

    lunar_cn = lunar_date_cn(args.month, args.day, birth_leap)
    if fallback_note:
        print(fallback_note)
    print(f"你的农历生日：{args.year} 年 {lunar_cn}")
    print(f"出生那天对应的公历：{base_y} 年 {base_m} 月 {base_d} 日")
    print()

    matches = []
    for offset in range(1, args.years + 1):
        year = args.year + offset
        used_leap = birth_leap
        if birth_leap:
            if lunar_month_days(year, args.month, True) is not None:
                used_leap = True
            elif args.leap_fallback:
                used_leap = False
            else:
                continue
        try:
            solar_year, solar_month, solar_day = lunar_to_solar(
                year, args.month, args.day, used_leap
            )
        except Exception:
            continue

        if solar_month == base_m and solar_day == base_d:
            matches.append(
                (year, offset, solar_year, solar_month, solar_day, used_leap)
            )

    if matches:
        print(
            f"从 {args.year} 年出生算起，查到 {args.year + args.years} 年（{args.years} 岁），"
            "农历生日和公历生日会在这些年份撞个满怀："
        )
        for year, age, solar_year, solar_month, solar_day, used_leap in matches:
            matched_cn = lunar_date_cn(args.month, args.day, used_leap)
            print(
                f"  · {year} 年（{age} 岁）：农历 {matched_cn} → 公历 {solar_month} 月 {solar_day} 日"
            )
        print()
        print(f"一共 {len(matches)} 次。每逢这些年份，就是你的双份生日。")
        print()
        years_text = "、".join(f"{item[0]} 年（{item[1]} 岁）" for item in matches)
        print("分享文案：")
        print(
            f"从出生算到 {args.years} 岁，我的农历生日和公历生日在 {years_text}撞在了同一天！"
            "你的生日有没有这种巧合？把你的农历生日发我，我帮你查～"
        )
    else:
        print(
            f"从 {args.year} 年出生算到 {args.year + args.years} 年（{args.years} 岁），"
            "农历生日和公历生日一次都没撞上。"
        )
        print("虽然有点可惜，但每一年的生日都是独一无二的。")
        print()
        print("分享文案：")
        print(
            f"从出生算到 {args.years} 岁，我的农历生日和公历生日一次都没撞上，"
            "你的呢？把你的农历生日发我，我帮你查～"
        )


if __name__ == "__main__":
    main()
