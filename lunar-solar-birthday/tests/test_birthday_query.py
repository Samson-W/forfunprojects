from datetime import date

import pytest

TODAY = date(2026, 12, 25)


def test_normal_150_years(birthday_module):
    result = birthday_module.query_birthday(1990, 8, 15, today=TODAY)
    assert result["success"] is True
    assert result["status"] == "FOUND"
    assert result["matchCount"] == 5
    assert result["search"] == {
        "startYear": 1991,
        "endYear": 2140,
        "requestedYears": 150,
        "calculatedYears": 150,
        "skippedYearsCount": 0,
    }
    assert [m["year"] for m in result["matches"]] == [2009, 2028, 2066, 2085, 2104]
    assert [m["yearOffset"] for m in result["matches"]] == [19, 38, 76, 95, 114]
    assert result["matches"][0] == {
        "year": 2009,
        "yearOffset": 19,
        "solarDate": "2009-10-03",
        "solarMonth": 10,
        "solarDay": 3,
        "lunarDate": "八月十五",
        "isLeapMonth": False,
    }
    assert result["skippedYears"] == []
    assert "岁" not in result["shareText"]
    assert "岁" not in result["funText"]
    assert "2009 年（出生后第 19 年）" in result["shareText"]
    assert "2009 年" not in result["funText"]
    assert "出生后第 19 年" not in result["funText"]
    assert (
        "你的下一次双份生日在公历 2028 年 10 月 3 日"
        "（农历 2028 年，出生后第 38 年）"
    ) in result["funText"]
    assert "从下一个农历生日起算，还要再等 1 年零 18 天。" in result["funText"]
    assert "你的下一个农历生日在" not in result["funText"]
    assert "从今天（2026 年 12 月 25 日）到下一次重合还有 648 天" in result["funText"]
    assert "其中到下一个农历生日 264 天，生日之后 384 天" in result["funText"]
    assert "本次共搜索 150 年，找到 5 次重合。" in result["funText"]


@pytest.mark.parametrize(
    ("years", "match_count", "last_year", "last_offset"),
    [
        (150, 5, 2104, 114),
        (500, 18, 2457, 467),
        (1000, 32, 2981, 991),
    ],
)
def test_search_150_500_1000_years(birthday_module, years, match_count, last_year, last_offset):
    result = birthday_module.query_birthday(1990, 8, 15, years=years, today=TODAY)
    assert result["status"] == "FOUND"
    assert result["search"]["requestedYears"] == years
    assert result["search"]["calculatedYears"] == years
    assert result["search"]["skippedYearsCount"] == 0
    assert result["matchCount"] == match_count
    assert result["matches"][0]["year"] == 2009
    assert result["matches"][-1]["year"] == last_year
    assert result["matches"][-1]["yearOffset"] == last_offset
    assert "从下一个农历生日起算，还要再等 1 年零 18 天。" in result["funText"]
    assert f"本次共搜索 {years} 年，找到 {match_count} 次重合。" in result["funText"]


def test_strict_leap_month(birthday_module):
    result = birthday_module.query_birthday(
        2017, 6, 1, leap=True, years=150, today=TODAY
    )
    assert result["status"] == "PARTIAL_FOUND"
    assert result["matchCount"] == 3
    assert [m["year"] for m in result["matches"]] == [2036, 2093, 2161]
    assert all(m["lunarDate"] == "闰六月初一" for m in result["matches"])
    assert result["search"]["calculatedYears"] == 9
    assert result["search"]["skippedYearsCount"] == 141
    assert {s["code"] for s in result["skippedYears"]} == {"NO_LEAP_MONTH"}
    assert result["skippedYears"][0] == {
        "year": 2018,
        "code": "NO_LEAP_MONTH",
        "reason": "2018 年没有闰六月",
    }
    assert "28 年" not in result["funText"]
    assert "141 年无法计算" in result["funText"]
    assert (
        "你的下一次双份生日在公历 2036 年 7 月 23 日"
        "（农历 2036 年，出生后第 19 年）"
    ) in result["funText"]
    assert "这一天恰好也是你的农历生日" in result["funText"]
    assert "不用再等" in result["funText"]


def test_birth_year_missing_leap_strict_raises(birthday_module):
    with pytest.raises(birthday_module.BirthdayQueryError) as exc_info:
        birthday_module.query_birthday(1988, 11, 15, leap=True, years=120)
    message = str(exc_info.value)
    assert "1988 年没有闰冬月" in message
    assert "这一年没有闰月" in message
    assert "--leap-fallback" in message


def test_birth_year_missing_leap_fallback(birthday_module):
    result = birthday_module.query_birthday(1988, 11, 15, leap_fallback=True, years=20)
    assert result["status"] == "NOT_FOUND"
    assert result["matchCount"] == 0
    assert result["skippedYears"] == []
    assert result["lunarBirthday"] == {
        "year": 1988,
        "month": 11,
        "day": 15,
        "isLeapMonth": False,
        "requestedIsLeapMonth": True,
        "display": "1988年冬月十五",
        "fallbackUsed": True,
        "fallbackMessage": "提示：1988 年没有闰冬月，已按普通月 冬月十五 计算。",
    }


def test_leap_fallback_mode(birthday_module):
    result = birthday_module.query_birthday(2017, 6, 1, leap_fallback=True, years=30)
    assert result["status"] == "FOUND"
    assert result["matchCount"] == 2
    assert [(m["year"], m["lunarDate"]) for m in result["matches"]] == [
        (2036, "闰六月初一"),
        (2047, "六月初一"),
    ]
    assert result["skippedYears"] == []
    assert result["search"]["calculatedYears"] == 30

    both_flags = birthday_module.query_birthday(
        2017, 6, 1, leap=True, leap_fallback=True, years=30
    )
    assert both_flags["matches"] == result["matches"]
    assert both_flags["status"] == result["status"]


def test_leap_month_exists_but_day_missing_is_skipped_not_fallback(birthday_module):
    result = birthday_module.query_birthday(2017, 6, 30, leap=True, years=30)
    assert result["status"] == "PARTIAL_FOUND"
    assert result["matchCount"] == 1
    assert result["matches"][0]["year"] == 2036
    assert result["matches"][0]["lunarDate"] == "闰六月三十"
    skip_2025 = [s for s in result["skippedYears"] if s["year"] == 2025]
    assert skip_2025 == [{
        "year": 2025,
        "code": "DAY_OUT_OF_RANGE",
        "reason": "2025 年农历闰六月没有 30 日（该月只有 29 天）",
    }]

    fallback_result = birthday_module.query_birthday(
        2017, 6, 30, leap_fallback=True, years=9
    )
    skip_2025_fb = [s for s in fallback_result["skippedYears"] if s["year"] == 2025]
    assert skip_2025_fb[0]["code"] == "DAY_OUT_OF_RANGE"
    assert "闰六月" in skip_2025_fb[0]["reason"]
    assert all(s["code"] == "DAY_OUT_OF_RANGE" for s in fallback_result["skippedYears"])


def test_normal_small_month_without_day_30(birthday_module):
    incomplete = birthday_module.query_birthday(2020, 4, 30, years=5, today=TODAY)
    assert incomplete["status"] == "INCOMPLETE"
    assert incomplete["matchCount"] == 0
    assert incomplete["search"]["calculatedYears"] == 1
    assert incomplete["search"]["skippedYearsCount"] == 4
    assert [s["year"] for s in incomplete["skippedYears"]] == [2021, 2022, 2024, 2025]
    assert all(s["code"] == "DAY_OUT_OF_RANGE" for s in incomplete["skippedYears"])
    assert incomplete["skippedYears"][0]["reason"] == (
        "2021 年农历四月没有 30 日（该月只有 29 天）"
    )
    assert "暂时没找到下一次重合" in incomplete["funText"]
    assert "延长查询年限" in incomplete["funText"]
    assert "一次都没撞上" not in incomplete["funText"]
    assert "暂时没撞上" in incomplete["shareText"]

    partial = birthday_module.query_birthday(2020, 4, 30, years=30, today=TODAY)
    assert partial["status"] == "PARTIAL_FOUND"
    assert [m["year"] for m in partial["matches"]] == [2039]
    assert partial["search"]["calculatedYears"] == 14
    assert partial["search"]["skippedYearsCount"] == 16
    assert "已找到的重合年份不受影响" in partial["funText"]


def test_not_found_status(birthday_module):
    result = birthday_module.query_birthday(1990, 8, 15, years=1, today=TODAY)
    assert result["status"] == "NOT_FOUND"
    assert result["matchCount"] == 0
    assert result["search"]["calculatedYears"] == 1
    assert result["skippedYears"] == []
    assert "本次搜索的 1 年里暂时没有等到下一次重合" in result["funText"]
    assert "延长查询年限" in result["funText"]
    assert "一次都没撞上" in result["shareText"]


def test_fun_text_ignores_past_matches_and_asks_to_extend(birthday_module):
    result = birthday_module.query_birthday(1990, 8, 15, years=25, today=TODAY)
    assert result["status"] == "FOUND"
    assert result["matchCount"] == 1
    assert result["matches"][0]["year"] == 2009
    assert "2009 年" not in result["funText"]
    assert "出生后第 19 年" not in result["funText"]
    assert "本次搜索的 25 年里暂时没有等到下一次重合" in result["funText"]
    assert "延长查询年限" in result["funText"]
    assert "2009 年（出生后第 19 年）" in result["shareText"]


def test_invalid_birth_date(birthday_module):
    with pytest.raises(birthday_module.BirthdayQueryError) as exc_info:
        birthday_module.query_birthday(2024, 9, 30)
    assert "2024 年农历九月没有 30 日（该月只有 29 天）" in str(exc_info.value)


def test_default_search_extends_until_first_match(birthday_module):
    result = birthday_module.query_birthday(1906, 4, 30, leap=True, today=TODAY)
    assert result["status"] == "PARTIAL_FOUND"
    assert result["matchCount"] == 1
    assert result["search"] == {
        "startYear": 1907,
        "endYear": 2335,
        "requestedYears": 429,
        "calculatedYears": 11,
        "skippedYearsCount": 418,
    }
    assert result["matches"][0] == {
        "year": 2335,
        "yearOffset": 429,
        "solarDate": "2335-06-21",
        "solarMonth": 6,
        "solarDay": 21,
        "lunarDate": "闰四月三十",
        "isLeapMonth": True,
    }
    assert (
        "你的下一次双份生日在公历 2335 年 6 月 21 日"
        "（农历 2335 年，出生后第 429 年）"
    ) in result["funText"]
    assert "从下一个农历生日起算，还要再等 277 年零 1 天。" in result["funText"]
    assert "你的下一个农历生日在" not in result["funText"]
    assert "建议从现在开始好好锻炼身体" in result["funText"]
    assert "从今天（2026 年 12 月 25 日）到下一次重合还有 112672 天" in result["funText"]
    assert "其中到下一个农历生日 11500 天，生日之后 101172 天" in result["funText"]
    assert "本次共搜索 429 年，找到 1 次重合。" in result["funText"]
    assert "11 年成功计算" in result["funText"]
    assert "418 年无法计算" in result["funText"]
    assert "岁" not in result["funText"]


def test_fun_text_waiting_time_matches_actual_solar_dates(birthday_module):
    result = birthday_module.query_birthday(
        1985, 5, 10, leap=True, leap_fallback=True, today=TODAY
    )
    assert result["status"] == "FOUND"
    assert result["matchCount"] == 5
    assert result["matches"][2]["year"] == 2042
    assert (
        "你的下一次双份生日在公历 2042 年 6 月 27 日"
        "（农历 2042 年，出生后第 57 年）"
    ) in result["funText"]
    assert "从下一个农历生日起算，还要再等 15 年零 13 天。" in result["funText"]
    assert "还要再等 15 年，" not in result["funText"]
    assert "从今天（2026 年 12 月 25 日）到下一次重合还有 5663 天" in result["funText"]
    assert "其中到下一个农历生日 171 天，生日之后 5492 天" in result["funText"]


def test_default_search_does_not_exceed_150_when_last_year_is_skipped(birthday_module):
    result = birthday_module.query_birthday(
        1985, 12, 30, leap=True, leap_fallback=True, today=TODAY
    )
    assert result["status"] == "PARTIAL_FOUND"
    assert [m["year"] for m in result["matches"]] == [2004, 2080, 2099]
    assert result["search"] == {
        "startYear": 1986,
        "endYear": 2135,
        "requestedYears": 150,
        "calculatedYears": 86,
        "skippedYearsCount": 64,
    }
    assert (
        "你的下一次双份生日在公历 2081 年 2 月 8 日"
        "（农历 2080 年，出生后第 95 年）"
    ) in result["funText"]
    assert "从下一个农历生日起算，还要再等 51 年零 6 天。" in result["funText"]
    assert "从今天（2026 年 12 月 25 日）到下一次重合还有 19769 天" in result["funText"]
    assert "其中到下一个农历生日 1135 天，生日之后 18634 天" in result["funText"]


def test_explicit_years_disables_auto_extend(birthday_module):
    fixed = birthday_module.query_birthday(
        1906, 4, 30, leap=True, years=150, today=TODAY
    )
    assert fixed["status"] == "INCOMPLETE"
    assert fixed["matchCount"] == 0
    assert fixed["search"] == {
        "startYear": 1907,
        "endYear": 2056,
        "requestedYears": 150,
        "calculatedYears": 2,
        "skippedYearsCount": 148,
    }
    assert "本次搜索的 150 年里，有 148 年无法计算" in fixed["funText"]
    assert "成功计算的 2 年里暂时没找到下一次重合" in fixed["funText"]
    assert "一次都没撞上" not in fixed["funText"]

    extended = birthday_module.query_birthday(
        1906, 4, 30, leap=True, years=5, auto_extend=True, today=TODAY
    )
    assert extended["matchCount"] == 1
    assert extended["matches"][0]["year"] == 2335
    assert extended["search"]["requestedYears"] == 429


def test_default_auto_extension_stops_at_year_9999(birthday_module):
    result = birthday_module.query_birthday(1922, 5, 1, leap=True, today=TODAY)
    assert result["status"] == "INCOMPLETE"
    assert result["matchCount"] == 0
    assert result["search"] == {
        "startYear": 1923,
        "endYear": 9999,
        "requestedYears": 8077,
        "calculatedYears": 311,
        "skippedYearsCount": 7766,
    }
    assert "下一个农历生日" not in result["funText"]
    assert "成功计算的 311 年里暂时没找到下一次重合" in result["funText"]


def test_target_year_9999_beyond_solar_range_is_skipped(birthday_module):
    result = birthday_module.query_birthday(1990, 12, 29, years=8009)
    assert result["status"] == "PARTIAL_FOUND"
    assert result["search"]["endYear"] == 9999
    assert result["search"]["requestedYears"] == 8009
    assert result["search"]["calculatedYears"] == 8008
    assert result["search"]["skippedYearsCount"] == 1
    assert result["skippedYears"] == [{
        "year": 9999,
        "code": "CONVERSION_FAILED",
        "reason": "9999 年农历腊月日期转换失败",
    }]


def test_search_boundary(birthday_module):
    with pytest.raises(birthday_module.BirthdayQueryError) as exc_info:
        birthday_module.query_birthday(1990, 8, 15, years=8010)
    message = str(exc_info.value)
    assert "10000" in message
    assert "9999" in message
    assert "8009" in message

    with pytest.raises(birthday_module.BirthdayQueryError):
        birthday_module.query_birthday(9999, 12, 1, years=1)
    with pytest.raises(birthday_module.BirthdayQueryError):
        birthday_module.query_birthday(0, 8, 15)
    with pytest.raises(birthday_module.BirthdayQueryError):
        birthday_module.query_birthday(1990, 13, 15)
    with pytest.raises(birthday_module.BirthdayQueryError):
        birthday_module.query_birthday(1990, 8, 31)
    with pytest.raises(birthday_module.BirthdayQueryError):
        birthday_module.query_birthday(1990, 8, 15, years=0)
