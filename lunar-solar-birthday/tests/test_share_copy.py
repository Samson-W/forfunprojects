import pytest

from share_copy import WAITING_TIER_LABELS, generate_fun_text, get_waiting_tier


@pytest.mark.parametrize(
    ("remaining", "tier"),
    [
        (1, "quick"),
        (5, "quick"),
        (6, "patience"),
        (30, "patience"),
        (31, "longevity"),
        (100, "longevity"),
        (101, "legend"),
        (500, "legend"),
        (501, "epic"),
        (1000, "epic"),
        (1001, "time_travel"),
        (5000, "time_travel"),
    ],
)
def test_waiting_tier_boundaries(remaining, tier):
    assert get_waiting_tier(remaining) == tier


def test_waiting_tier_invalid_offset():
    with pytest.raises(ValueError):
        get_waiting_tier(0)
    with pytest.raises(ValueError):
        get_waiting_tier(-5)


def test_tier_labels_cover_all_tiers():
    assert set(WAITING_TIER_LABELS) == {
        "quick", "patience", "longevity", "legend", "epic", "time_travel"
    }


def found_kwargs(remaining_years: int) -> dict:
    return {
        "status": "FOUND",
        "search_years": 1500,
        "next_birthday_offset": 10,
        "next_birthday_year": 2000,
        "next_birthday_solar_date": "2000-01-01",
        "next_match_offset": 10 + remaining_years,
        "next_match_year": 2000 + remaining_years,
        "next_match_solar_date": f"{2000 + remaining_years}-01-01",
        "match_count": 2,
        "calculated_years": 1500,
        "skipped_years_count": 0,
    }


@pytest.mark.parametrize(
    ("remaining", "needle"),
    [
        (3, "锦鲤"),
        (19, "耐心值拉满"),
        (50, "坚持就是胜利"),
        (200, "锻炼身体"),
        (700, "史诗级挑战"),
        (1200, "穿越时空"),
    ],
)
def test_found_copy_tiers_use_next_birthday_remaining_years(remaining, needle):
    kwargs = found_kwargs(remaining)
    text = generate_fun_text(**kwargs)
    assert needle in text
    match_year = 2000 + remaining
    assert (
        f"你的下一次双份生日在公历 {match_year} 年 1 月 1 日"
        f"（农历 {match_year} 年，出生后第 {10 + remaining} 年）"
    ) in text
    assert f"从下一个农历生日起算，还要再等 {remaining} 年。" in text
    assert "你的下一个农历生日在" not in text
    assert "本次共搜索 1500 年，找到 2 次重合。" in text
    assert "岁" not in text


def test_waiting_duration_uses_actual_solar_date_interval():
    text = generate_fun_text(
        status="FOUND",
        search_years=150,
        next_birthday_offset=42,
        next_birthday_year=2027,
        next_birthday_solar_date="2027-06-14",
        next_match_offset=57,
        next_match_year=2042,
        next_match_solar_date="2042-06-27",
        today_solar_date="2026-12-25",
        match_count=5,
        calculated_years=150,
        skipped_years_count=0,
    )
    assert (
        "你的下一次双份生日在公历 2042 年 6 月 27 日"
        "（农历 2042 年，出生后第 57 年）"
    ) in text
    assert "从下一个农历生日起算，还要再等 15 年零 13 天。" in text
    assert "还要再等 15 年，" not in text
    assert "耐心值拉满" in text
    assert "你的下一个农历生日在" not in text
    assert "从今天（2026 年 12 月 25 日）到下一次重合还有 5663 天" in text
    assert "其中到下一个农历生日 171 天，生日之后 5492 天" in text


def test_short_waiting_duration_is_displayed_in_days():
    text = generate_fun_text(
        status="FOUND",
        search_years=150,
        next_birthday_offset=10,
        next_birthday_year=2028,
        next_birthday_solar_date="2028-07-01",
        next_match_offset=11,
        next_match_year=2029,
        next_match_solar_date="2029-06-20",
        match_count=1,
        calculated_years=150,
        skipped_years_count=0,
    )
    assert "从下一个农历生日起算，还要再等 354 天。" in text
    assert "锦鲤" in text


def test_waiting_tier_uses_actual_duration_not_offset_only():
    text = generate_fun_text(
        status="FOUND",
        search_years=150,
        next_birthday_offset=10,
        next_birthday_year=2000,
        next_birthday_solar_date="2000-01-01",
        next_match_offset=15,
        next_match_year=2005,
        next_match_solar_date="2005-01-02",
        match_count=1,
        calculated_years=150,
        skipped_years_count=0,
    )
    assert "从下一个农历生日起算，还要再等 5 年零 1 天。" in text
    assert "耐心值拉满" in text
    assert "锦鲤" not in text


def test_next_birthday_itself_is_match_needs_no_waiting():
    text = generate_fun_text(**found_kwargs(0))
    assert "你的下一次双份生日在公历 2000 年 1 月 1 日" in text
    assert "这一天恰好也是你的农历生日" in text
    assert "不用再等" in text
    assert "还要再等" not in text
    assert "本次共搜索 1500 年，找到 2 次重合。" in text


def test_partial_found_copy_mentions_partial_search():
    kwargs = {
        "status": "PARTIAL_FOUND",
        "search_years": 30,
        "next_birthday_offset": 10,
        "next_birthday_year": 2036,
        "next_birthday_solar_date": "2036-08-01",
        "next_match_offset": 29,
        "next_match_year": 2055,
        "next_match_solar_date": "2055-08-01",
        "match_count": 1,
        "calculated_years": 2,
        "skipped_years_count": 28,
    }
    text = generate_fun_text(**kwargs)
    assert "从下一个农历生日起算，还要再等 19 年" in text
    assert "公历 2055 年 8 月 1 日" in text
    assert "搜索 30 年" in text
    assert "2 年成功计算" in text
    assert "28 年无法计算" in text
    assert "已找到的重合年份不受影响" in text
    assert "岁" not in text


def test_not_found_copy_mentions_actual_search_years():
    text = generate_fun_text(
        status="NOT_FOUND",
        search_years=150,
        match_count=0,
        calculated_years=150,
        skipped_years_count=0,
    )
    assert "本次搜索的 150 年里暂时没有等到下一次重合" in text
    assert "延长查询年限" in text
    assert "未来" not in text
    assert "历法界的独行侠" not in text
    assert "岁" not in text


def test_not_found_copy_ignores_next_birthday_details():
    text = generate_fun_text(
        status="NOT_FOUND",
        search_years=150,
        next_birthday_offset=37,
        next_birthday_year=2027,
        next_birthday_solar_date="2027-09-15",
        match_count=0,
        calculated_years=150,
        skipped_years_count=0,
    )
    assert "下一个农历生日" not in text
    assert "本次搜索的 150 年里暂时没有等到下一次重合" in text
    assert "2009" not in text
    assert "延长查询年限" in text


def test_incomplete_copy_does_not_claim_complete_absence():
    text = generate_fun_text(
        status="INCOMPLETE",
        search_years=5,
        match_count=0,
        calculated_years=1,
        skipped_years_count=4,
    )
    assert "本次搜索的 5 年里，有 4 年无法计算" in text
    assert "成功计算的 1 年里暂时没找到下一次重合" in text
    assert "延长查询年限" in text
    assert "先别急着下结论" in text
    assert "一次都没撞上" not in text
    assert "岁" not in text


def test_incomplete_copy_ignores_next_birthday_details():
    text = generate_fun_text(
        status="INCOMPLETE",
        search_years=30,
        next_birthday_offset=20,
        next_birthday_year=2047,
        next_birthday_solar_date="2047-07-23",
        match_count=0,
        calculated_years=2,
        skipped_years_count=28,
    )
    assert "下一个农历生日" not in text
    assert "本次搜索的 30 年里，有 28 年无法计算" in text
    assert "成功计算的 2 年里暂时没找到下一次重合" in text
    assert "先别急着下结论" in text


def test_generate_fun_text_validation():
    with pytest.raises(ValueError):
        generate_fun_text(status="UNKNOWN", search_years=150)
    with pytest.raises(ValueError):
        generate_fun_text(status="FOUND", search_years=150)

    kwargs = found_kwargs(19)
    with pytest.raises(ValueError):
        generate_fun_text(**{**kwargs, "match_count": 0})
    with pytest.raises(ValueError):
        generate_fun_text(**{**kwargs, "next_birthday_offset": None})
    with pytest.raises(ValueError):
        generate_fun_text(**{**kwargs, "next_match_solar_date": "1999-01-01"})
    with pytest.raises(ValueError):
        generate_fun_text(**{**found_kwargs(19), "today_solar_date": "2021-01-01"})
    with pytest.raises(ValueError):
        generate_fun_text(**{**kwargs, "next_match_solar_date": "bad-date"})
    with pytest.raises(ValueError):
        generate_fun_text(
            **{**kwargs, "next_birthday_solar_date": None}
        )
    with pytest.raises(ValueError):
        generate_fun_text(
            status="PARTIAL_FOUND",
            search_years=30,
            next_birthday_offset=10,
            next_birthday_year=2036,
            next_birthday_solar_date="2036-08-01",
            next_match_offset=29,
            next_match_year=2055,
            next_match_solar_date="2055-08-01",
            match_count=1,
            calculated_years=30,
            skipped_years_count=0,
        )
    with pytest.raises(ValueError):
        generate_fun_text(
            status="NOT_FOUND",
            search_years=150,
            skipped_years_count=1,
            calculated_years=149,
        )
    with pytest.raises(ValueError):
        generate_fun_text(
            status="NOT_FOUND",
            search_years=150,
            next_match_offset=3,
            next_match_year=1993,
            next_match_solar_date="1993-01-01",
        )
    with pytest.raises(ValueError):
        generate_fun_text(
            status="INCOMPLETE",
            search_years=5,
            skipped_years_count=0,
            calculated_years=5,
        )
    with pytest.raises(ValueError):
        generate_fun_text(
            status="INCOMPLETE",
            search_years=0,
            skipped_years_count=1,
            calculated_years=0,
        )
