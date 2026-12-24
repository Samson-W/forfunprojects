import pytest

from calendar_engine import (
    CalendarEngineError,
    SUPPORTED_MAX_YEAR,
    SUPPORTED_MIN_YEAR,
    get_leap_month,
    lunar_month_days,
    lunar_to_solar,
)


def test_supported_range_constants():
    assert (SUPPORTED_MIN_YEAR, SUPPORTED_MAX_YEAR) == (1, 9999)


def test_normal_lunar_to_solar():
    assert lunar_to_solar(1990, 8, 15) == (1990, 10, 3)
    assert lunar_to_solar(2020, 4, 30) == (2020, 5, 22)
    assert lunar_to_solar(1, 1, 1) == (1, 2, 12)


def test_leap_lunar_to_solar():
    assert lunar_to_solar(2017, 6, 1, leap=True) == (2017, 7, 23)
    assert lunar_to_solar(2033, 11, 1, leap=True) == (2033, 12, 22)


def test_leap_month_query():
    assert get_leap_month(2017) == 6
    assert get_leap_month(2023) == 2
    assert get_leap_month(1988) == 0
    assert get_leap_month(9998) == 6
    assert get_leap_month(9999) == 0


def test_month_days_normal_and_leap():
    assert lunar_month_days(2023, 6) == 29
    assert lunar_month_days(2023, 7) == 30
    assert lunar_month_days(2023, 2, leap=True) == 29
    assert lunar_month_days(2017, 6, leap=True) == 30


def test_missing_leap_month_returns_none():
    assert lunar_month_days(1988, 11, leap=True) is None
    assert lunar_month_days(2018, 6, leap=True) is None


def test_invalid_leap_month_conversion_raises():
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(2018, 6, 1, leap=True)
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(1988, 11, 15, leap=True)


def test_invalid_day_raises():
    assert lunar_month_days(2024, 9) == 29
    assert lunar_month_days(2025, 6, leap=True) == 29
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(2024, 9, 30)
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(2025, 6, 30, leap=True)


def test_invalid_inputs_raise_engine_error():
    for args in [(0, 1, 1), (10000, 1, 1)]:
        with pytest.raises(CalendarEngineError):
            lunar_to_solar(*args)
        with pytest.raises(CalendarEngineError):
            lunar_month_days(args[0], args[1])
        with pytest.raises(CalendarEngineError):
            get_leap_month(args[0])
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(2020, 0, 1)
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(2020, 13, 1)
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(2020, 1, 0)
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(2020, 1, 31)


def test_solar_upper_boundary():
    assert lunar_to_solar(9999, 12, 2) == (9999, 12, 31)
    with pytest.raises(CalendarEngineError):
        lunar_to_solar(9999, 12, 29)
