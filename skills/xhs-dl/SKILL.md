---
name: xhs-dl
description: 从小红书分享链接或分享文案下载视频、字幕和封面，或图文笔记的图片和元数据，支持单条与批量，默认保存到用户下载目录，可用 --json 返回结构化结果。用户要求下载小红书视频、保存笔记视频、下载图文笔记图片、批量下载小红书链接、提取小红书视频或图文文件时使用；不适用于 1080p 视频下载、Live Photo 实况视频、登录态或付费内容，也不负责文案改写和发布。
---

# xhs-dl：小红书笔记下载

用仓库内的 `xhs_dl.py` 完成下载。先确认用户给的是真实的小红书分享链接，不要编造或猜测链接。

## 执行位置

所有命令都在**本 SKILL.md 所在目录**执行。如果当前工作目录不同，先切换到该目录，或使用脚本的完整路径；不要假设用户下载目录就是脚本目录。

## 前置检查

```bash
python3 -c "import requests; print(requests.__version__)"
```

缺依赖时安装：

```bash
pip install -r requirements.txt
```

## 标准流程

1. 从用户消息中提取链接（`xhslink.cn`、`xhslink.com`、`xiaohongshu.com`）。只有链接、没有文案也可以。
2. 先解析不下载：

   ```bash
   python3 xhs_dl.py --dry-run --json --url "<链接>"
   ```

   关注返回的 `status`、`media_type`、`title`：视频带 `video_url`、`srt_url`、`cover_url`，图文带 `image_count`、`image_urls`。
3. 确认是视频或图文笔记后正式下载（两者用同一命令）：

   ```bash
   python3 xhs_dl.py --json --url "<链接>"
   ```

4. 把 JSON 中的 `status`、`media_type`、`title`、`file`、`bytes` 或 `error` 回报给用户；图文再带上 `image_count`。`file` 是实际保存路径（图文为首图）。下载成功或跳过时还会在同目录生成同名 `.md` 元数据文件（作者、发布时间、互动数、标签、图片清单等），用户要做数据分析时可直接读取它。

批量时，把链接写入临时文件（每行一条，`#` 开头为注释），再执行：

```bash
python3 xhs_dl.py --json --file "<临时文件>" --manifest result.csv
```

批量输出包含 `total`、`counts`、`aborted`、`outdir` 和 `results[]`。可用 `counts` 汇总成功/失败数量。

## 输出与结果约定

- 默认保存目录：Linux 读取 XDG 下载目录（常见为 `~/下载`），Windows/macOS 为 `~/Downloads`。可用 `--outdir` 覆盖。
- 文件名：`{标题}_{note_id}`，扩展名为 `.mp4`、`.srt`、`.jpg`、`.md`；图文图片按顺序追加序号，如 `{标题}_{note_id}_01.jpg`、`_02.jpg`，首图兼作封面。
- `.md` 是 YAML frontmatter + Markdown 正文的元数据：`note_id`、`note_url`、`share_url`、`title`、`desc`、作者信息、`publish_time`、`ip_location`、`tags`、`liked_count`、`collected_count`、`comment_count`、`share_count`、`duration_seconds`、视频分辨率/大小/文件名；图文有 `image_count`、`image_files`、`image_widths`、`image_heights`、`image_total_bytes`，`note_type` 为 `normal`，`cover_file` 为首图，视频字段为 `null`。计数已转为整数，时间为 `+08:00` ISO 格式。`--dry-run` 不生成，`--no-meta` 可关闭。
- 日志走 stderr，`--json` 的 stdout 是纯 JSON，只解析 stdout。
- 单条 JSON 含 `outdir`；批量 JSON 含 `total`、`counts`、`aborted`、`outdir`、`results[]`。`media_type` 为 `video` 或 `image`；图文 JSON 额外含 `image_count`、`image_files`。
- `status` 取值：`ok` 成功、`skip` 已存在/重复、`fail` 失败、`not_video` 既非视频也无可用图片、`invalid` 未识别到链接。
- 退出码：`0` 全部成功或跳过，`1` 部分失败，`2` 无法处理，`130` 用户中断。

## 常用参数

- `--url`：只传链接，优先级高于位置参数
- `--file`：批量输入，`-` 表示 stdin
- `--outdir`：指定输出目录
- `--no-srt` / `--no-cover`：跳过字幕或封面
- `--no-meta`：不生成同名 `.md` 元数据
- `--json`：stdout 输出结构化 JSON
- `--delay 10`：降低批量频率，缓解风控
- `--proxy`：需要代理时指定，如 `http://127.0.0.1:7890`
- `--force`：忽略已存在文件强制重下

## 错误处理

| 现象 | 处理 |
|---|---|
| `未识别到链接` | 让用户重新粘贴完整分享文案或链接，不要自行拼接 |
| `分享链接可能已过期` | 请用户重新复制一条新的分享链接 |
| `被风控拦截` | 加 `--delay 10` 后重试；仍失败可让用户自行配置 `--proxy` |
| `没有找到可用的视频流地址` | 视频笔记缺少可播放流或页面改版，先用 `--dry-run --json` 核查 |
| `not_video` | 笔记既不是视频也没有可用图片（如纯文字），直接告知用户 |
| `文件不完整` / 下载中断 | 原命令重跑，`.part` 会续传 |

## 边界与安全

- 支持公开的视频笔记和图文笔记；既非视频也无可用图片时返回 `not_video`，不要尝试绕过。
- 图文只下 `imageList` 静态图（优先 `H5_DTL`），Live Photo 不下载实况视频或背景音乐。
- 视频分享页最高 720p；不承诺 1080p，不逆向签名接口。
- 视频直链约 3 天有效，必须每次重新解析，不要缓存地址。
- 不要要求用户把 cookie 发到对话中；需要登录态时让用户自行在本地处理。
- 仅下载用户有权保存的内容，遵守小红书服务条款。
