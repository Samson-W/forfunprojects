# 阴阳历生日重合查询（lunar-solar-birthday.py）

输入自己的农历生日，查询从出生年起往后一定年限内，哪些年份的农历生日和公历生日恰好落在同一天，并显示对应的周岁和可直接转发的分享文案。程序同时提供适合脚本/API 调用的 `--json` 输出。

## 安装依赖

需要 Python 库 `lunar-python`：

```bash
pip install --user --break-system-packages lunar-python
```

或：

```bash
python3 -m pip install -r requirements.txt
```

## 使用方法

```bash
python3 lunar-solar-birthday.py <农历出生年> <农历出生月> <农历出生日> [选项]
```

### 参数

| 参数 | 说明 |
| --- | --- |
| `year` | 农历出生年（1-9999） |
| `month` | 农历出生月（1-12） |
| `day` | 农历出生日（1-30） |
| `-n N`, `--years N` | 从出生年往后查多少年，即查到多少岁，默认 `150` |
| `--leap` | 出生月是闰月（严格匹配：只查未来也有该闰月的年份） |
| `--leap-fallback` | 出生月是闰月；某年没有该闰月时改按普通月过生日（自动包含 `--leap`） |
| `--json` | 输出 JSON，便于后端或脚本调用 |
| `--list-skipped` | 在文本输出中逐条列出被跳过的年份及中文原因；不加时只显示汇总 |

搜索结束年份不能超过 9999；`year + years` 超限、月份/日期非法、`years < 1` 时会输出中文错误并以退出码 `2` 结束。

### 示例

```bash
# 1990 年农历八月十五，默认查到 150 岁
python3 lunar-solar-birthday.py 1990 8 15

# 只查出生后 20 年
python3 lunar-solar-birthday.py 1990 8 15 -n 20

# 2017 年闰六月初一；没有闰六月的年份按六月初一算
python3 lunar-solar-birthday.py 2017 6 1 --leap-fallback

# 2023 年闰二月，严格只查也有闰二月的年份
python3 lunar-solar-birthday.py 2023 2 1 --leap -n 50

# JSON 输出
python3 lunar-solar-birthday.py 1990 8 15 -n 19 --json

# 列出严格闰月搜索中被跳过的年份及原因
python3 lunar-solar-birthday.py 2017 6 1 --leap -n 30 --list-skipped
```

### 闰月参数怎么组合

- 只写 `--leap`：出生月是闰月，严格只查以后也有同一个闰月的年份。
- 只写 `--leap-fallback`：出生月是闰月，有闰月时按闰月算，没有该闰月时按普通月算；不需要再额外写 `--leap`。
- 两个一起写：效果和只写 `--leap-fallback` 相同。
- 不是闰月出生：两个都不要加。

## 输出示例

```text
你的农历生日：1990 年 八月十五
出生那天对应的公历：1990 年 10 月 3 日

从 1990 年出生算起，查到 2140 年（150 岁），农历生日和公历生日会在这些年份撞个满怀：
  · 2009 年（19 岁）：农历 八月十五 → 公历 10 月 3 日
  · 2028 年（38 岁）：农历 八月十五 → 公历 10 月 3 日
  · 2066 年（76 岁）：农历 八月十五 → 公历 10 月 3 日
  · 2085 年（95 岁）：农历 八月十五 → 公历 10 月 3 日
  · 2104 年（114 岁）：农历 八月十五 → 公历 10 月 3 日

一共 5 次。每逢这些年份，就是你的双份生日。

分享文案：
从出生算到 150 岁，我的农历生日和公历生日在 2009 年（19 岁）、2028 年（38 岁）、2066 年（76 岁）、2085 年（95 岁）、2104 年（114 岁）撞在了同一天！你的生日有没有这种巧合？把你的农历生日发我，我帮你查～
```

## JSON 输出

```bash
python3 lunar-solar-birthday.py 1990 8 15 -n 19 --json
```

```json
{
  "success": true,
  "status": "FOUND",
  "lunarBirthday": {
    "year": 1990,
    "month": 8,
    "day": 15,
    "isLeapMonth": false,
    "requestedIsLeapMonth": false,
    "display": "1990年八月十五",
    "fallbackUsed": false,
    "fallbackMessage": null
  },
  "birthSolarDate": "1990-10-03",
  "search": {
    "startYear": 1991,
    "endYear": 2009,
    "requestedYears": 19,
    "calculatedYears": 19,
    "skippedYearsCount": 0
  },
  "matches": [
    {
      "year": 2009,
      "yearOffset": 19,
      "solarDate": "2009-10-03",
      "solarMonth": 10,
      "solarDay": 3,
      "lunarDate": "八月十五",
      "isLeapMonth": false
    }
  ],
  "matchCount": 1,
  "skippedYears": [],
  "shareText": "从出生算到 19 岁，我的农历生日和公历生日在 2009 年（19 岁）撞在了同一天！你的生日有没有这种巧合？把你的农历生日发我，我帮你查～"
}
```

### status 含义

| status | 含义 |
| --- | --- |
| `FOUND` | 全部年份都能计算，且找到至少一次重合 |
| `NOT_FOUND` | 全部年份都能计算，且一次都没重合 |
| `PARTIAL_FOUND` | 找到了重合，但有部分年份无法计算被跳过 |
| `INCOMPLETE` | 没有找到重合，但有部分年份无法计算，不能断言完全没有 |

存在跳过年份时：
- `search.calculatedYears` 是成功计算并参加比对的年份数；
- `search.skippedYearsCount` 是被跳过的年份数；
- `status` 为 `INCOMPLETE` 时，文本分享文案会改成“在我能算出来的年份里暂时没撞上”的谨慎说法。

### 主要字段

- `lunarBirthday.isLeapMonth`：实际生效的闰月状态（出生年缺该闰月并触发回退时为 `false`）。
- `lunarBirthday.requestedIsLeapMonth`：请求是否按闰月处理（`--leap` 或 `--leap-fallback` 时为 `true`）。
- `lunarBirthday.fallbackUsed` / `fallbackMessage`：出生年本身没有该闰月、已按普通月计算时为 `true` 和中文提示。
- `birthSolarDate`：出生那天对应的公历日期（ISO 格式 `YYYY-MM-DD`）。
- `matches[].yearOffset`：从出生算起的第几年，也就是周岁。
- `matches[].lunarDate`：该年实际匹配的农历月日（回退模式下可能是普通月）。
- `skippedYears[]`：`year`、`code`、中文 `reason`。

`skippedYears[].code` 取值：

| code | 含义 | reason 示例 |
| --- | --- | --- |
| `NO_LEAP_MONTH` | 该年没有要匹配的闰月（严格 `--leap` 模式） | `2018 年没有闰六月` |
| `DAY_OUT_OF_RANGE` | 该年对应农历月是小月，没有输入的日期 | `2021 年农历四月没有 30 日（该月只有 29 天）` |
| `CONVERSION_FAILED` | 历法库无法完成该年的转换 | `... 年农历...转换失败` |

### 跳过年份怎么显示

- 默认文本输出只显示一行按原因归类的汇总，不逐条刷屏：
  `注意：共查询 30 年，成功计算 2 年，跳过 28 年（该年没有闰六月：28 年）。`
- 加 `--list-skipped` 会额外列出每个跳过年份的中文原因。
- 不看文本时可用 `--json` 读取完整 `skippedYears` 数组。
- 输入参数错误时退出码为 `2`，错误信息输出到 stderr；`--json` 模式也不会输出半截 JSON。

## 闰月示例：2017 年闰六月初一

出生农历：2017 年闰六月初一，对应公历 2017 年 7 月 23 日。

### 严格闰月

```bash
python3 lunar-solar-birthday.py 2017 6 1 --leap -n 150
```

```text
你的农历生日：2017 年 闰六月初一
出生那天对应的公历：2017 年 7 月 23 日

从 2017 年出生算起，查到 2167 年（150 岁），农历生日和公历生日会在这些年份撞个满怀：
  · 2036 年（19 岁）：农历 闰六月初一 → 公历 7 月 23 日
  · 2093 年（76 岁）：农历 闰六月初一 → 公历 7 月 23 日
  · 2161 年（144 岁）：农历 闰六月初一 → 公历 7 月 23 日

一共 3 次。每逢这些年份，就是你的双份生日。

注意：共查询 150 年，成功计算 9 年，跳过 141 年（该年没有闰六月：141 年）。

分享文案：
从出生算到 150 岁，我的农历生日和公历生日在 2036 年（19 岁）、2093 年（76 岁）、2161 年（144 岁）撞在了同一天！你的生日有没有这种巧合？把你的农历生日发我，我帮你查～
```

对应 JSON 中 `status` 为 `PARTIAL_FOUND`，`skippedYears` 有 141 条 `NO_LEAP_MONTH`。

### 闰月回退

```bash
python3 lunar-solar-birthday.py 2017 6 1 --leap-fallback -n 150
```

```text
你的农历生日：2017 年 闰六月初一
出生那天对应的公历：2017 年 7 月 23 日

从 2017 年出生算起，查到 2167 年（150 岁），农历生日和公历生日会在这些年份撞个满怀：
  · 2036 年（19 岁）：农历 闰六月初一 → 公历 7 月 23 日
  · 2047 年（30 岁）：农历 六月初一 → 公历 7 月 23 日
  · 2093 年（76 岁）：农历 闰六月初一 → 公历 7 月 23 日
  · 2123 年（106 岁）：农历 六月初一 → 公历 7 月 23 日
  · 2142 年（125 岁）：农历 六月初一 → 公历 7 月 23 日
  · 2161 年（144 岁）：农历 闰六月初一 → 公历 7 月 23 日

一共 6 次。每逢这些年份，就是你的双份生日。

分享文案：
从出生算到 150 岁，我的农历生日和公历生日在 2036 年（19 岁）、2047 年（30 岁）、2093 年（76 岁）、2123 年（106 岁）、2142 年（125 岁）、2161 年（144 岁）撞在了同一天！你的生日有没有这种巧合？把你的农历生日发我，我帮你查～
```

对比可见：回退模式比严格模式多出 2047、2123、2142 三年（这些年份没有闰六月，程序按普通六月初一计算），且不会跳过无闰月的年份。

### 出生年本身没有该闰月

例如 `1988 年没有闰冬月`：

```bash
python3 lunar-solar-birthday.py 1988 11 15 --leap-fallback -n 20
```

会先提示：

```text
提示：1988 年没有闰冬月，已按普通月 冬月十五 计算。
```

之后按普通冬月查询；JSON 中 `lunarBirthday.fallbackUsed` 为 `true`、`isLeapMonth` 为 `false`、`requestedIsLeapMonth` 为 `true`。

## 闰月规则

- `--leap`：只显示未来也有该闰月的年份，按闰月生日算；没有则跳过并记入 `skippedYears`。
- `--leap-fallback`：某年有这个闰月时按闰月算；没有时改按同一个月序的普通月算。
- 如果**出生那年本身就没有该闰月**，`--leap-fallback` 会自动按普通月作为出生生日（并给出提示），之后按普通月查询；`--leap` 严格模式则输出中文提示并以退出码 `2` 结束。
- 两种年份都会出现在结果里（例如同时出现“闰六月初一”和“六月初一”）。
- 同一年如果本来就有该闰月，只按闰月算一次，不会再多查普通月。

## 注意事项

- 年龄按周岁显示（目标农历年 − 出生农历年）。
- `-n 150` 指从出生年起往后 150 年（即查到 150 岁），与当前日期无关。
- 未来某年该农历日期不存在（如小月没有三十、没有指定闰月）时会自动跳过，并在文本输出汇总数量、在 JSON 里给出中文原因。
- 如果输入的出生农历日期本身不存在，会给出中文提示并以退出码 `2` 结束。
- `lunar-solar-birthday.sh` 保留未改，使用的是系统 `lunar` 命令行，约支持到 2050 年；`lunar-solar-birthday.py` 使用 `lunar-python`，可以按 `-n` 查询更远年份。
