import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "lunar-solar-birthday.py"


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )


def run_json(*args):
    proc = run_cli("--json", *args)
    assert proc.returncode == 0, (proc.returncode, proc.stdout, proc.stderr)
    assert proc.stderr == ""
    payload = json.loads(proc.stdout)
    return payload


def test_json_compatibility_and_new_fun_text():
    data = run_json(1990, 8, 15, "-n", 19)
    for key in (
        "success",
        "status",
        "lunarBirthday",
        "birthSolarDate",
        "search",
        "matches",
        "matchCount",
        "skippedYears",
        "shareText",
        "funText",
    ):
        assert key in data
    assert data["success"] is True
    assert data["status"] == "FOUND"
    assert data["lunarBirthday"]["display"] == "1990年八月十五"
    assert data["birthSolarDate"] == "1990-10-03"
    assert data["matchCount"] == 1
    assert data["matches"][0]["year"] == 2009
    assert data["matches"][0]["yearOffset"] == 19
    assert data["skippedYears"] == []
    assert "岁" not in data["shareText"]
    assert "岁" not in data["funText"]
    assert "年（出生后第 19 年）" in data["shareText"]
    assert "2009 年" not in data["funText"]
    assert "出生后第 19 年" not in data["funText"]
    assert "本次搜索的 19 年里暂时没有等到下一次重合" in data["funText"]
    assert "延长查询年限" in data["funText"]


def test_default_json_fun_copy_prefers_next_upcoming_match():
    data = run_json(1990, 8, 15)
    assert data["matchCount"] == 5
    assert data["matches"][0]["year"] == 2009
    assert "2009 年" not in data["funText"]
    assert "出生后第 19 年" not in data["funText"]
    assert "你的下一次双份生日在公历" in data["funText"]
    assert "从下一个农历生日起算" in data["funText"]
    assert "你的下一个农历生日在" not in data["funText"]


def test_json_all_statuses():
    assert run_json(1990, 8, 15, "-n", 1)["status"] == "NOT_FOUND"
    assert run_json(2017, 6, 1, "--leap", "-n", 30)["status"] == "PARTIAL_FOUND"
    incomplete = run_json(2020, 4, 30, "-n", 5)
    assert incomplete["status"] == "INCOMPLETE"
    assert incomplete["matchCount"] == 0
    assert incomplete["search"]["skippedYearsCount"] == 4
    assert incomplete["skippedYears"][0]["reason"] == (
        "2021 年农历四月没有 30 日（该月只有 29 天）"
    )


def test_default_auto_extends_and_explicit_n_stays_fixed():
    auto = run_json(1906, 4, 30, "--leap")
    assert auto["status"] == "PARTIAL_FOUND"
    assert auto["matchCount"] == 1
    assert auto["matches"][0]["year"] == 2335
    assert auto["matches"][0]["yearOffset"] == 429
    assert auto["search"]["endYear"] == 2335
    assert auto["search"]["requestedYears"] == 429
    assert "你的下一次双份生日在公历" in auto["funText"]
    assert "农历 2335 年，出生后第 429 年" in auto["funText"]
    assert "从下一个农历生日起算" in auto["funText"]

    fixed = run_json(1906, 4, 30, "--leap", "-n", 150)
    assert fixed["status"] == "INCOMPLETE"
    assert fixed["matchCount"] == 0
    assert fixed["search"]["endYear"] == 2056
    assert fixed["search"]["requestedYears"] == 150
    assert "本次搜索的 150 年里" in fixed["funText"]
    assert "延长查询年限" in fixed["funText"]


def test_human_output_contains_fun_copy_and_skip_summary():
    proc = run_cli(2017, 6, 1, "--leap", "-n", 30)
    assert proc.returncode == 0
    assert proc.stderr == ""
    out = proc.stdout
    assert "（出生后第 30 年）" in out
    assert "（出生后第 19 年）" in out
    assert "岁" not in out
    assert "注意：共查询 30 年，成功计算 2 年，跳过 28 年（该年没有闰六月：28 年）。" in out
    assert "趣味文案：" in out
    assert "你的下一次双份生日在公历" in out
    assert "你的下一个农历生日在" not in out
    assert "跳过年份：" not in out
    assert "2018 年没有闰六月" not in out

    listed = run_cli(2017, 6, 1, "--leap", "-n", 30, "--list-skipped")
    assert listed.returncode == 0
    assert "跳过年份：" in listed.stdout
    assert "  · 2018 年没有闰六月" in listed.stdout


def test_human_output_birth_fallback():
    proc = run_cli(1988, 11, 15, "--leap-fallback", "-n", 20)
    assert proc.returncode == 0
    assert proc.stdout.startswith("提示：1988 年没有闰冬月，已按普通月 冬月十五 计算。")
    assert "趣味文案：" in proc.stdout
    assert "岁" not in proc.stdout


def test_json_errors_use_stderr_and_exit_2():
    cases = [
        (["-n", "0", "1990", "8", "15"], "搜索年限"),
        (["1990", "13", "15"], "月份"),
        (["1990", "8", "31"], "日期"),
        (["0", "8", "15"], "农历年份"),
        (["9999", "8", "15", "-n", "1"], "超出"),
        (["1985", "5", "10", "--leap"], "没有闰五月"),
        (["1990", "8", "15", "-n", "0", "--json"], "输入错误"),
    ]
    for args, needle in cases:
        proc = run_cli(*args)
        assert proc.returncode == 2, (args, proc.returncode, proc.stdout, proc.stderr)
        assert proc.stdout == "", (args, proc.stdout)
        assert "输入错误：" in proc.stderr
        assert needle in proc.stderr
