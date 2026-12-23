# xhs_dl

从小红书分享链接下载视频、字幕和封面，以及图文笔记图片的命令行工具。支持单条和批量，只依赖 `requests`。

直接解析分享页里的 `__INITIAL_STATE__`，不逆向签名接口；不需要登录 cookie，也不需要配置服务器。

## 环境要求

- Python 3.6+
- `requests`

```bash
pip install -r requirements.txt
```

自检依赖是否可用：

```bash
python3 -c "import requests; print(requests.__version__)"
```

## 快速开始

在项目根目录执行。分享文案或纯链接都可以：

```bash
# 分享文案
python3 xhs_dl.py "能吃上自媒体这碗饭的底层方法就在这了 https://xhslink.cn/o/xxxx"

# 只给链接
python3 xhs_dl.py --url https://xhslink.cn/o/xxxx

# 指定输出目录
python3 xhs_dl.py --url https://xhslink.cn/o/xxxx --outdir ./downloads
```

默认输出到**用户下载目录**：Linux 优先读取 XDG 配置（如 `~/下载`），Windows/macOS 为 `~/Downloads`。可用 `--outdir` 覆盖。

需要给脚本或大模型解析结果时，加 `--json`（日志仍在 stderr，stdout 只输出 JSON）：

```bash
python3 xhs_dl.py --json --url https://xhslink.cn/o/xxxx
```

## 输出文件

文件名格式为 `{标题}_{note_id}`，图文图片在末尾追加 `_01`、`_02`… 序号。笔记没有标题时，依次回退到正文首段（去掉话题标签，截 40 字）和作者昵称：

```
<用户下载目录>/
├── 能吃上自媒体这碗饭的底层方法就在这了_6af0682d000000001603c4cc.mp4
├── 能吃上自媒体这碗饭的底层方法就在这了_6af0682d000000001603c4cc.srt
├── 能吃上自媒体这碗饭的底层方法就在这了_6af0682d000000001603c4cc.jpg
└── 能吃上自媒体这碗饭的底层方法就在这了_6af0682d000000001603c4cc.md
```

- `.mp4`：h264 视频
- `.srt`：中文字幕（笔记没有字幕时不生成）
- `.jpg`：封面
- `.md`：笔记元数据（作者、发布时间、互动数据、标签等，见下文）

图文笔记（`note_type: "normal"`）按顺序下载到同一文件名前缀下，首图兼作封面：

```
<用户下载目录>/
├── 逼自己啃完这60页你的AI Agent就是顶级了_6aeb01f1000000001a028c73_01.jpg
├── 逼自己啃完这60页你的AI Agent就是顶级了_6aeb01f1000000001a028c73_02.jpg
├── ...（_03 ~ _10）
└── 逼自己啃完这60页你的AI Agent就是顶级了_6aeb01f1000000001a028c73.md
```

- `_{序号}.jpg`：按页面顺序的图片，扩展名按实际文件头确定（`.jpg` / `.png` / `.webp` / `.gif`）
- `.md`：图文笔记元数据，`cover_file` 指向首图，`video_*` 为 `null`

## 元数据 Markdown

每次下载成功或文件已存在跳过时，会额外写入同名 `.md` 文件，内容来自分享页已解析出的数据，不额外发请求。`--dry-run` 不写；加 `--no-meta` 可关闭。视频笔记写视频字段，图文笔记写图片字段，另一类字段为 `null`。

文件为 YAML frontmatter + Markdown 正文，frontmatter 可直接用 `pandas`/`PyYAML` 读取。字段：

| 字段 | 说明 |
|---|---|
| `note_id` / `note_url` / `share_url` | 笔记 ID、落地页地址、原始分享链接 |
| `note_type` / `title` / `desc` | 笔记类型（`video` / `normal`）、标题、完整正文 |
| `author_id` / `author_name` / `author_avatar` / `author_official_verify_type` | 作者信息 |
| `publish_time` / `publish_time_ms` | 发布时间（ISO +08:00 与原始毫秒值） |
| `last_update_time` / `last_update_time_ms` | 最后更新时间 |
| `ip_location` | IP 属地（页面未提供时为 `null`） |
| `tags` / `mentioned_users` | 话题标签、@ 用户 |
| `liked_count` / `collected_count` / `comment_count` / `share_count` | 点赞、收藏、评论、分享数，已转为整数（如 `1.2万` → `12000`） |
| `duration_seconds` | 视频时长（秒） |
| `video_codec` / `video_width` / `video_height` / `video_size_bytes` | 下载视频的编码、分辨率、大小 |
| `subtitle_language` | 字幕语言（无字幕时为 `null`） |
| `downloaded_at` | 本次写入时间 |
| `video_file` / `subtitle_file` / `cover_file` | 同目录产物文件名；图文笔记的 `cover_file` 为首图 |
| `image_count` | 图片张数（视频笔记为 `null`） |
| `image_files` | 按顺序排列的图片文件名数组（视频笔记为 `null`） |
| `image_widths` / `image_heights` | 页面给出的每张图片宽高数组（视频笔记为 `null`） |
| `image_total_bytes` | 图片文件总大小（字节） |

视频示例：

```markdown
---
note_id: "6b28e8cd000000000901d5e2"
note_url: "https://www.xiaohongshu.com/discovery/item/6b28e8cd000000000901d5e2"
share_url: "https://xhslink.com/o/4EXODN72mwX"
note_type: "video"
title: "34岁程序员，失业一个多月..."
desc: "34岁程序员，失业一个多月..."
author_id: "6acfa5680000000005005403"
author_name: "漂泊的人在北京"
publish_time: "2026-12-21T16:52:29+08:00"
publish_time_ms: 1797843149000
ip_location: null
tags: ["北漂", "程序员", "失业再就业"]
liked_count: 115
collected_count: 24
comment_count: 74
share_count: 15
duration_seconds: 65
video_codec: "h264"
video_width: 720
video_height: 1280
video_size_bytes: 12815934
subtitle_language: "zh-CN"
downloaded_at: "2026-12-24T02:00:22+08:00"
video_file: "34岁程序员..._6b28e8cd000000000901d5e2.mp4"
subtitle_file: "34岁程序员..._6b28e8cd000000000901d5e2.srt"
cover_file: "34岁程序员..._6b28e8cd000000000901d5e2.jpg"
---

# 34岁程序员，失业一个多月...

## 正文
（完整正文）

## 标签
- 北漂
- 程序员
- 失业再就业

## 文件
- 视频：`...mp4`（12.2 MB）
- 字幕：`...srt`（zh-CN）
- 封面：`...jpg`
```

图文示例（节选，视频字段为 `null`，完整字段同上）：

```yaml
note_id: "6aeb01f1000000001a028c73"
share_url: "https://xhslink.com/o/7903LVSFwTz"
note_type: "normal"
title: "逼自己啃完这60页你的AI Agent就是顶级了"
liked_count: 2405
collected_count: 3260
duration_seconds: null
video_codec: null
video_file: null
subtitle_file: null
cover_file: "逼自己啃完这60页你的AI Agent就是顶级了_6aeb01f1000000001a028c73_01.jpg"
image_count: 10
image_files: ["逼自己啃完这60页你的AI Agent就是顶级了_6aeb01f1000000001a028c73_01.jpg", "..._02.jpg", "..._10.jpg"]
image_widths: [1200, 1244, 1244, 1244, 1244, 1244, 1244, 1244, 1244, 1244]
image_heights: [1600, 1660, 1660, 1660, 1660, 1660, 1660, 1660, 1660, 1660]
image_total_bytes: 1800749
```

`image_widths` / `image_heights` 是页面接口给出的原图尺寸；实际下载的图片可能被压缩到 1080 宽。

不保存当前登录账号状态（`liked`、`collected`、`followed` 等），也不保存 cookie 和签名 token。

## 参数

| 参数 | 默认值 | 说明 |
|---|---|---|
| `text` | - | 位置参数，分享文案或链接，省略时从 stdin 读取 |
| `--url` | - | 只传链接，优先级高于 `text` |
| `--outdir` | 用户下载目录 | 输出目录，不存在会自动创建；Linux 读取 XDG，Windows/macOS 用 `~/Downloads` |
| `--proxy` | - | HTTP 代理，如 `http://127.0.0.1:7890` |
| `--cookie` | - | 手动指定 cookie，如 `a1=xxx; webId=yyy` |
| `--timeout` | `25` | 单次请求超时秒数 |
| `--dry-run` | 关闭 | 只解析并打印视频流地址或图片地址，不下载 |
| `--no-srt` | 关闭 | 不下载字幕 |
| `--no-cover` | 关闭 | 不下载封面 |
| `--file` | - | 批量输入文件，每行一条；`-` 表示 stdin |
| `--retries` | `2` | 单条失败重试次数 |
| `--delay` | `3` | 批量条目间隔秒数，实际为 0.7~1.3 倍随机抖动 |
| `--force` | 关闭 | 忽略已存在文件，强制重新下载 |
| `--manifest` | - | 仅批量模式生效，把每条结果写入 CSV |
| `--json` | 关闭 | 把结果以 JSON 输出到 stdout，便于脚本或大模型解析 |
| `--no-meta` | 关闭 | 不写入同名 Markdown 元数据文件 |

## 批量模式

先复制示例文件，再填入自己的链接：

```bash
cp links.example.txt links.txt
```

输入文件每行一条，纯链接或整段分享文案都可以，空行和 `#` 开头的行会被忽略：

```text
# links.txt
https://xhslink.cn/o/aaaa
能吃上自媒体这碗饭的底层方法就在这了 https://xhslink.cn/o/bbbb
```

```bash
python3 xhs_dl.py --file links.txt --manifest result.csv
```

也支持管道：

```bash
cat links.txt | python3 xhs_dl.py --file -
```

批量处理特性：

- 同一 URL 只处理一次；不同 URL 指向同一 `note_id` 也只下载一次
- 单条失败不影响后续，失败条目在结束时单独汇总
- 重试时重新解析链接（视频地址是短时效签名，必须现取现下）
- 已存在且大小与服务器一致（误差 1% 内）的视频文件自动跳过；图文笔记在 `_01` 到末张图片都存在时跳过
- 连续 3 条失败自动中止，避免持续请求触发风控

## 结果清单（--manifest）

`--manifest` 只用于批量模式（搭配 `--file`），作用是把每条链接的处理结果写成一份 CSV，方便事后核对哪些成功、哪些失败、失败原因是什么。单条模式传入不会生效。

生成的 CSV 使用 UTF-8-BOM 编码，Excel 可直接打开，字段为：

```text
time,input,note_id,title,status,file,bytes,error
```

`status` 取值：

| 值 | 含义 |
|---|---|
| `ok` | 下载成功；`--dry-run` 下也记为 ok，`error` 为 `dry-run` |
| `skip` | 跳过（文件已存在、重复链接、重复 note_id） |
| `fail` | 解析或下载失败 |
| `not_video` | 既不是视频也没有可用图片的笔记 |
| `invalid` | 该行没有识别到链接 |

失败条目可以挑出来存成 `retry.txt` 再跑一次（CSV 字段可能含逗号，用 csv 模块解析更稳妥）：

```bash
python3 - <<'PY'
import csv

with open("result.csv", encoding="utf-8-sig") as f, open("retry.txt", "w", encoding="utf-8") as out:
    for row in csv.DictReader(f):
        if row["status"] == "fail":
            out.write(row["input"] + "\n")
PY

python3 xhs_dl.py --file retry.txt
```

## JSON 输出（--json）

加上 `--json` 后，日志仍写到 stderr，stdout 只输出 JSON，便于脚本或大模型直接解析。退出码含义不变。

单条：

```bash
python3 xhs_dl.py --json --url https://xhslink.cn/o/xxxx
```

```json
{
  "time": "2026-01-01 12:00:00",
  "input": "https://xhslink.cn/o/xxxx",
  "note_id": "6af0682d000000001603c4cc",
  "title": "示例标题",
  "status": "ok",
  "file": "/home/user/Downloads/示例标题_6af0682d000000001603c4cc.mp4",
  "bytes": 45835688,
  "error": "",
  "media_type": "video",
  "outdir": "/home/user/Downloads"
}
```

图文笔记会返回 `"media_type": "image"`，并附带 `image_count` 和 `image_files`（按顺序的图片绝对路径，`file` 为首图）：

```json
{
  "note_id": "6aeb01f1000000001a028c73",
  "title": "逼自己啃完这60页你的AI Agent就是顶级了",
  "status": "ok",
  "file": "/home/user/Downloads/..._01.jpg",
  "bytes": 1800749,
  "error": "",
  "media_type": "image",
  "image_count": 10,
  "image_files": ["/home/user/Downloads/..._01.jpg", "..."],
  "outdir": "/home/user/Downloads"
}
```

批量：

```bash
python3 xhs_dl.py --json --file links.txt
```

```json
{
  "total": 1,
  "counts": {"ok": 1},
  "aborted": false,
  "outdir": "/home/user/Downloads",
  "results": [
    {
      "time": "2026-01-01 12:00:00",
      "input": "https://xhslink.cn/o/xxxx",
      "note_id": "6af0682d000000001603c4cc",
      "title": "示例标题",
      "status": "ok",
      "file": "/home/user/Downloads/示例标题_6af0682d000000001603c4cc.mp4",
      "bytes": 45835688,
      "error": "",
      "media_type": "video"
    }
  ]
}
```

`--dry-run --json` 不落盘：视频返回 `media_type: "video"` 及 `video_url`、`backup_urls`、`srt_url`、`cover_url`；图文返回 `media_type: "image"` 及 `image_count`、`image_urls`。

配合 `jq` 提取失败链接：

```bash
python3 xhs_dl.py --json --file links.txt 2>/dev/null \
  | jq -r '.results[] | select(.status=="fail") | .input'
```

## 作为 Skill 使用

仓库根目录的 `SKILL.md` 让本工具可以被支持 Agent Skills 的客户端直接安装调用：

- **Codex / OpenCode / 通用 Agents**：`~/.agents/skills/xhs-dl`
- **WorkBuddy**：`~/.workbuddy/skills/xhs-dl`（仅 Windows/macOS 桌面端可执行本地命令；网页版无法调用）

安装时可使用 `dbs-install-skill`（把本仓库路径作为源），或手动把仓库目录链接/复制到上述目录。安装后模型会根据 `SKILL.md` 决定何时调用、如何传参以及如何解析 `--json` 结果。

## 完整实战示例

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 准备链接文件
cp links.example.txt links.txt
# 编辑 links.txt，每行一条分享文案或链接

# 3. 批量下载并生成结果清单（默认保存到用户下载目录）
python3 xhs_dl.py --file links.txt --manifest result.csv

# 4. 查看产物所在目录
python3 -c "import xhs_dl; print(xhs_dl.default_download_dir())"
```

`result.csv` 示例：

```text
time,input,note_id,title,status,file,bytes,error
2026-01-01 12:00:00,https://xhslink.cn/o/aaaa,6af0682d000000001603c4cc,示例标题,ok,<下载目录>/示例标题_6af0682d000000001603c4cc.mp4,45835688,
```

## 退出码

| 退出码 | 含义 |
|---|---|
| `0` | 全部成功或跳过 |
| `1` | 部分失败，或有无效行 |
| `2` | 输入为空，或全部无法处理（失败/无效） |
| `130` | 用户中断（Ctrl+C） |

## 工作原理

1. 从分享文案里正则提取链接（`xhslink.cn`、`xhslink.com`、`xiaohongshu.com`）
2. 跟随 301/302 跳转，从落地页 URL 取 `note_id` 和 `xsec_token`
3. 用移动端 UA 请求笔记页 HTML
4. 括号配对截取 `window.__INITIAL_STATE__`，把裸 `undefined` / `NaN` 替换为 `null` 后解析
5. 依次尝试 `noteData.data.noteData` → `note.noteDetailMap` → `noteData.data.noteDataMap` 定位笔记
6. 从 `video.media.stream` 取 h264 流；失败则解析二次编码的 `video.mediaV2` 字符串取 `master_url`
7. 主地址失败时自动切换 `sns-bak-v1` 备份地址，支持 `.part` 断点续传
8. 下载后校验文件头是否包含 `ftyp`
9. 非视频笔记从 `imageList` 取图片地址（优先 `H5_DTL`，失败回退其他地址），按顺序保存为 `_01.jpg` 等并校验文件头确定扩展名

## 限制

- **视频只有 720p**（720×1280）。分享页不下发 1080p 流，需要 1080p 得逆向签名接口，不在本工具范围内
- 视频直链带签名，有效期约 3 天，因此不能缓存地址，必须每次重新解析
- 图文笔记支持 `imageList` 中的静态图（默认 `H5_DTL`，页面列表常见 1080 宽）；Live Photo 只下静态图，不下载实况视频或背景音乐
- 既不是视频也没有可用图片的笔记（如纯文字）会标记为 `not_video` 并跳过
- 页面结构由小红书控制，改版后可能需要更新解析路径
- 频繁请求会触发风控。出现 `被风控拦截` 时，先降低频率（加大 `--delay`），再考虑 `--cookie` 或 `--proxy`

## 故障排查

| 现象 | 原因 | 修复命令 / 处理 |
|---|---|---|
| `没有识别到链接` | 粘贴内容不含小红书链接 | 确认分享文案包含 `xhslink.cn` / `xiaohongshu.com` 链接 |
| `分享链接可能已过期` | 短链失效 | 重新在小红书复制一条新的分享链接 |
| `被风控拦截` | 请求过快，或需要身份信息 | `python3 xhs_dl.py --file links.txt --delay 10`；仍失败可加 `--cookie "a1=xxx; webId=yyy"` 或 `--proxy http://127.0.0.1:7890` |
| `没有找到可用的视频流地址` | 视频笔记缺少可播放流，或页面结构已变更 | 先用 `--dry-run --json` 查看返回字段；仍报错可能需更新解析逻辑 |
| 图文笔记返回 `not_video` | `imageList` 为空，或页面结构变化 | 用 `--dry-run --json` 查看是否解析出 `image_urls` |
| 下载中断 | 网络波动或进程退出 | 重跑同一条命令，已有 `.part` 文件会续传 |
| 批量全部失败 | 网络、代理或风控 | 先用 `--dry-run` 检查解析，再加 `--delay` / `--proxy` |

## 说明

请仅下载你有权保存的内容，并遵守小红书的服务条款。工具不绕过登录或付费内容，分享页能拿到的只有公开的 720p 视频流和图文笔记图片。
