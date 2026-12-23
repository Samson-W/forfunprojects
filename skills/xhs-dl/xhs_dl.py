#!/usr/bin/env python3
"""从小红书分享链接下载视频、字幕和封面（仅依赖 requests）。

用法:
    python3 xhs_dl.py "分享文案 https://xhslink.cn/o/xxxx"
    python3 xhs_dl.py --url https://xhslink.cn/o/xxxx --outdir ./dl
    python3 xhs_dl.py --url xxx --dry-run
    python3 xhs_dl.py --file links.txt --manifest result.csv
"""

import argparse
import csv
import glob
import json
import os
import random
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import requests

UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)

URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#@!$&()*+,;=%\[\]]+")
NOTE_ID_RE = re.compile(r"/(?:discovery/item|explore|item)/([0-9a-fA-F]{24})")
STATE_KEY = "__INITIAL_STATE__"


class XhsError(Exception):
    pass


class RiskControlError(XhsError):
    pass


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def extract_url(text):
    text = (text or "").strip()
    if not text:
        return None
    matches = URL_RE.findall(text)
    if not matches:
        return None
    for m in matches:
        if "xhslink" in m or "xiaohongshu.com" in m:
            return m.rstrip(".,;:!?)]'\"")
    return matches[0].rstrip(".,;:!?)]'\"")


def make_session(proxy=None, cookie=None):
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
    )
    if proxy:
        s.proxies = {"http": proxy, "https": proxy}
    if cookie:
        for part in cookie.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                s.cookies.set(k.strip(), v.strip())
    return s


def resolve_link(session, url, timeout):
    r = session.get(url, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.url, r.text


def extract_state(html):
    idx = html.find(STATE_KEY)
    if idx < 0:
        return None
    start = html.find("{", idx)
    if start < 0:
        return None

    depth = 0
    in_str = False
    esc = False
    end = start
    while end < len(html):
        c = html[end]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    break
        end += 1
    if depth != 0:
        return None

    raw = html[start : end + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    for bad in ("undefined", "NaN", "Infinity", "-Infinity"):
        raw = raw.replace(bad, "null")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        log("state 解析失败: %s" % e)
        return None


def find_note(state, note_id=None):
    try:
        note = state["noteData"]["data"]["noteData"]
        if isinstance(note, dict) and note.get("noteId"):
            return note
    except (KeyError, TypeError):
        pass

    maps = []
    for path in (
        ("noteData", "data", "noteDataMap"),
        ("note", "noteDetailMap"),
        ("noteData", "noteDetailMap"),
        ("noteDetailMap",),
    ):
        cur = state
        for key in path:
            if not isinstance(cur, dict) or key not in cur:
                cur = None
                break
            cur = cur[key]
        if isinstance(cur, dict) and cur:
            maps.append(cur)

    for m in maps:
        if note_id and note_id in m:
            v = m[note_id]
        else:
            v = next(iter(m.values()))
        if isinstance(v, dict):
            n = v.get("note", v)
            if isinstance(n, dict) and n.get("noteId"):
                return n
    return None


def _collect(stream_obj, url_key, out):
    for codec, arr in (stream_obj or {}).items():
        if not isinstance(arr, list):
            continue
        for item in arr:
            if not isinstance(item, dict):
                continue
            url = item.get(url_key) or item.get("masterUrl") or item.get("master_url")
            if not url:
                continue
            out.append(
                {
                    "codec": codec,
                    "url": url,
                    "backup": item.get("backupUrls") or item.get("backup_urls") or [],
                    "width": item.get("width") or 0,
                    "height": item.get("height") or 0,
                    "size": item.get("size") or 0,
                    "quality": item.get("qualityType") or item.get("quality_type") or "",
                    "desc": item.get("streamDesc") or item.get("stream_desc") or "",
                }
            )
    return out


def pick_streams(note):
    video = note.get("video") or {}
    candidates = []

    media = video.get("media") or {}
    if isinstance(media, dict):
        _collect(media.get("stream"), "masterUrl", candidates)

    if not candidates:
        mv = video.get("mediaV2")
        if isinstance(mv, str):
            try:
                mv = json.loads(mv)
            except json.JSONDecodeError:
                mv = None
        if isinstance(mv, dict):
            _collect(mv.get("stream"), "master_url", candidates)

    def rank(s):
        return (s["codec"] == "h264", s["size"], s["width"])

    candidates.sort(key=rank, reverse=True)
    return candidates


def pick_subtitle(note):
    video = note.get("video") or {}
    mv = video.get("mediaV2")
    if isinstance(mv, str):
        try:
            mv = json.loads(mv)
        except json.JSONDecodeError:
            return None
    if not isinstance(mv, dict):
        return None
    subs = (((mv.get("video") or {}).get("subtitles")) or {})
    for lang in ("zh-CN", "source", "zh_CN"):
        arr = subs.get(lang)
        if isinstance(arr, list) and arr:
            url = arr[0].get("url")
            if url:
                return lang, url
    return None


def pick_cover(note):
    cover = note.get("cover") or {}
    if isinstance(cover, dict) and cover.get("url"):
        return cover["url"]
    for img in note.get("imageList") or []:
        if isinstance(img, dict) and img.get("url"):
            return img["url"]
    return None


def safe_name(text, limit=80):
    text = unicodedata.normalize("NFKC", text or "").strip()
    text = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", text)
    text = re.sub(r"\s+", " ", text).strip(" ._")
    return (text[:limit].rstrip(" ._")) or "xhs"


def default_download_dir():
    """返回用户下载目录：优先 XDG 配置，Windows/macOS 退回 ~/Downloads。"""
    env = os.environ.get("XDG_DOWNLOAD_DIR")
    if env:
        return env
    home = os.path.expanduser("~")
    cfg = os.path.join(home, ".config", "user-dirs.dirs")
    try:
        with open(cfg, "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r'\s*XDG_DOWNLOAD_DIR\s*=\s*"([^"]*)"', line)
                if m:
                    return m.group(1).replace("$HOME", home)
    except OSError:
        pass
    return os.path.join(home, "Downloads")


CST = timezone(timedelta(hours=8))


def parse_count(value):
    if value is None:
        return None
    s = str(value).strip().replace(",", "").replace(" ", "")
    if not s:
        return None
    mult = 1
    if s.endswith("万"):
        mult, s = 10000, s[:-1]
    elif s.endswith("亿"):
        mult, s = 100000000, s[:-1]
    elif s[-1:].lower() == "w":
        mult, s = 10000, s[:-1]
    elif s[-1:].lower() == "k":
        mult, s = 1000, s[:-1]
    try:
        return int(round(float(s) * mult))
    except ValueError:
        return None


def fmt_ms(ms):
    try:
        return datetime.fromtimestamp(int(ms) / 1000, CST).isoformat(timespec="seconds")
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def _yaml_value(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_yaml_value(v) for v in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


def _extract_name_list(items):
    out = []
    for item in items or []:
        if isinstance(item, dict):
            val = (
                item.get("nickName")
                or item.get("nickname")
                or item.get("name")
                or item.get("userId")
                or item.get("id")
            )
        else:
            val = item
        if val:
            out.append(str(val))
    return out


def _to_int(value):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def pick_images(note):
    images = []
    for item in note.get("imageList") or []:
        if not isinstance(item, dict):
            continue
        infos = [x for x in (item.get("infoList") or []) if isinstance(x, dict) and x.get("url")]
        primary = None
        for info in infos:
            if info.get("imageScene") in ("H5_DTL", "H5_DEFAULT") and info.get("url"):
                primary = info["url"]
                break
        if not primary:
            primary = infos[0]["url"] if infos else item.get("url")
        if not primary:
            continue
        urls = [primary]
        for u in [x["url"] for x in infos] + [item.get("url")]:
            if u and u not in urls:
                urls.append(u)
        images.append(
            {
                "urls": urls,
                "width": _to_int(item.get("width")),
                "height": _to_int(item.get("height")),
                "live_photo": str(item.get("livePhoto")).lower() == "true",
            }
        )
    return images


def guess_image_ext(data):
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[:4] == b"GIF8":
        return ".gif"
    return ".jpg"


def _common_meta_fields(note, share_url, note_url, note_id, title):
    user = note.get("user") or {}
    interact = note.get("interactInfo") or {}
    tags = []
    for t in note.get("tagList") or []:
        if isinstance(t, dict) and t.get("name"):
            tags.append(str(t["name"]))
    return {
        "note_id": note_id,
        "note_url": note_url,
        "share_url": share_url,
        "note_type": note.get("type"),
        "title": title,
        "desc": note.get("desc") or "",
        "author_id": user.get("userId"),
        "author_name": user.get("nickName"),
        "author_avatar": user.get("avatar"),
        "author_official_verify_type": user.get("redOfficialVerifyType"),
        "publish_time": fmt_ms(note.get("time")),
        "publish_time_ms": note.get("time"),
        "last_update_time": fmt_ms(note.get("lastUpdateTime")),
        "last_update_time_ms": note.get("lastUpdateTime"),
        "ip_location": note.get("ipLocation"),
        "tags": tags,
        "mentioned_users": _extract_name_list(note.get("atUserList")),
        "liked_count": parse_count(interact.get("likedCount")),
        "collected_count": parse_count(interact.get("collectedCount")),
        "comment_count": parse_count(interact.get("commentCount")),
        "share_count": parse_count(interact.get("shareCount")),
    }


def _write_meta_doc(outdir, base, fields, title, desc, tags, file_lines):
    lines = ["---"]
    for key, value in fields.items():
        lines.append("%s: %s" % (key, _yaml_value(value)))
    lines.append("---")
    lines.append("")
    lines.append("# %s" % (title or base).replace("\n", " "))
    lines.append("")
    lines.append("## 正文")
    lines.append("")
    lines.append((desc or "").strip() or "（无）")
    lines.append("")
    lines.append("## 标签")
    lines.append("")
    if tags:
        lines.extend("- %s" % t for t in tags)
    else:
        lines.append("（无）")
    lines.append("")
    lines.append("## 文件")
    lines.append("")
    if file_lines:
        lines.extend(file_lines)
    else:
        lines.append("（无）")
    path = os.path.join(outdir, base + ".md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    log("  元数据: %s" % path)
    return path


def write_note_meta(args, note, share_url, note_url, note_id, title, best, size, subtitle_lang, base):
    if getattr(args, "no_meta", False):
        return None
    outdir = args.outdir
    video_name = base + ".mp4"
    srt_name = base + ".srt"
    cover_name = base + ".jpg"
    if not os.path.exists(os.path.join(outdir, video_name)):
        return None
    has_srt = os.path.exists(os.path.join(outdir, srt_name))
    has_cover = os.path.exists(os.path.join(outdir, cover_name))

    video = note.get("video") or {}
    capa = video.get("capa") or {}
    duration = capa.get("duration")
    try:
        duration = int(float(duration)) if duration not in (None, "") else None
    except (TypeError, ValueError):
        duration = None

    fields = _common_meta_fields(note, share_url, note_url, note_id, title)
    fields.update(
        {
            "duration_seconds": duration,
            "video_codec": best.get("codec"),
            "video_width": best.get("width"),
            "video_height": best.get("height"),
            "video_size_bytes": size,
            "subtitle_language": subtitle_lang if has_srt else None,
            "downloaded_at": datetime.now(CST).isoformat(timespec="seconds"),
            "video_file": video_name,
            "subtitle_file": srt_name if has_srt else None,
            "cover_file": cover_name if has_cover else None,
        }
    )

    file_lines = ["- 视频：`%s`（%.1f MB）" % (video_name, (size or 0) / 1048576)]
    if has_srt:
        file_lines.append("- 字幕：`%s`（%s）" % (srt_name, subtitle_lang or "未知语言"))
    if has_cover:
        file_lines.append("- 封面：`%s`" % cover_name)
    return _write_meta_doc(outdir, base, fields, title, note.get("desc") or "", fields["tags"], file_lines)


def write_image_meta(args, note, share_url, note_url, note_id, title, images, file_names, sizes, total_size, base):
    if getattr(args, "no_meta", False):
        return None
    fields = _common_meta_fields(note, share_url, note_url, note_id, title)
    fields.update(
        {
            "duration_seconds": None,
            "video_codec": None,
            "video_width": None,
            "video_height": None,
            "video_size_bytes": None,
            "subtitle_language": None,
            "downloaded_at": datetime.now(CST).isoformat(timespec="seconds"),
            "video_file": None,
            "subtitle_file": None,
            "cover_file": file_names[0] if file_names else None,
            "image_count": len(file_names),
            "image_files": list(file_names),
            "image_widths": [img.get("width") for img in images],
            "image_heights": [img.get("height") for img in images],
            "image_total_bytes": total_size,
        }
    )
    file_lines = []
    for i, (name, sz) in enumerate(zip(file_names, sizes), 1):
        suffix = "（封面）" if i == 1 else ""
        file_lines.append("- 图片 %02d%s：`%s`（%.1f KB）" % (i, suffix, name, (sz or 0) / 1024))
    return _write_meta_doc(args.outdir, base, fields, title, note.get("desc") or "", fields["tags"], file_lines)


def _progress(done, total, t0):
    speed = done / max(time.time() - t0, 0.001) / 1024 / 1024
    if total:
        pct = done * 100.0 / total
        line = "\r  下载中 %6.1f%%  %7.1f/%7.1f MB  %5.2f MB/s" % (
            pct,
            done / 1048576,
            total / 1048576,
            speed,
        )
    else:
        line = "\r  下载中 %7.1f MB  %5.2f MB/s" % (done / 1048576, speed)
    sys.stderr.write(line)
    sys.stderr.flush()


def download_file(urls, dest, session, timeout, chunk=256 * 1024):
    part = dest + ".part"
    last_err = None
    for url in urls:
        try:
            _download_one(url, part, session, timeout, chunk)
            os.replace(part, dest)
            sys.stderr.write("\n")
            return True
        except Exception as e:
            sys.stderr.write("\n")
            last_err = e
            log("  失败: %s (%s)" % (e, url.split("?")[0]))
            if os.path.exists(part):
                try:
                    os.remove(part)
                except OSError:
                    pass
    raise XhsError("所有下载地址均失败: %s" % last_err)


def _download_one(url, part, session, timeout, chunk):
    pos = os.path.getsize(part) if os.path.exists(part) else 0
    headers = {"Range": "bytes=%d-" % pos} if pos else {}
    r = session.get(url, headers=headers, stream=True, timeout=(15, timeout), allow_redirects=True)

    if pos and r.status_code == 416:
        r.close()
        return

    if pos and r.status_code != 206:
        r.close()
        try:
            os.remove(part)
        except OSError:
            pass
        pos = 0
        r = session.get(url, stream=True, timeout=(15, timeout), allow_redirects=True)

    r.raise_for_status()
    total = int(r.headers.get("Content-Length") or 0) + pos
    t0 = time.time()
    done = pos
    with open(part, "ab" if pos else "wb") as f:
        for piece in r.iter_content(chunk):
            if not piece:
                continue
            f.write(piece)
            done += len(piece)
            _progress(done, total, t0)
    r.close()

    if total and os.path.getsize(part) < total:
        raise IOError("文件不完整 %d/%d" % (os.path.getsize(part), total))


def fetch_bytes(url, session, timeout):
    r = session.get(url, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.content


def check_mp4(path):
    with open(path, "rb") as f:
        head = f.read(16)
    if b"ftyp" not in head:
        log("  警告: 文件头没有 ftyp 标记，可能不是有效的 mp4")


def extract_note_id(url):
    m = NOTE_ID_RE.search(url)
    if m:
        return m.group(1)
    m = re.search(r"[?&]noteId=([0-9a-fA-F]{24})", url)
    return m.group(1) if m else None


def _tag(idx, total):
    return "[%d/%d] " % (idx, total) if total and total > 1 else ""


def _result(raw, status, note_id="", title="", file="", size=0, error=""):
    return {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "input": (raw or "").strip().replace("\n", " ")[:200],
        "note_id": note_id or "",
        "title": title or "",
        "status": status,
        "file": file or "",
        "bytes": size or 0,
        "error": error or "",
    }


def process_image_note(raw, session, args, note, share_url, note_url, note_id, title, images, seen_ids):
    base = "%s_%s" % (safe_name(title), note_id)
    if seen_ids is not None:
        if note_id in seen_ids:
            log("  重复 note_id，跳过")
            return _result(raw, "skip", note_id, title, error="重复 note_id")
        seen_ids.add(note_id)

    log("  类型: 图文，共 %d 张图片" % len(images))

    if args.dry_run:
        log("[dry-run] 只打印地址，不下载")
        if not args.json:
            print("type  : %s (图文)" % note.get("type"))
            print("title : %s" % title)
            print("note  : %s" % note_id)
            print("images: %d" % len(images))
            for i, img in enumerate(images, 1):
                print("image %02d: %s" % (i, img["urls"][0]))
            print("outdir: %s" % os.path.abspath(args.outdir))
        res = _result(raw, "ok", note_id, title, error="dry-run")
        res["dry_run"] = True
        res["media_type"] = "image"
        res["image_count"] = len(images)
        res["image_urls"] = [img["urls"][0] for img in images]
        return res

    def find_existing():
        found = {}
        for p in glob.glob(os.path.join(args.outdir, base + "_[0-9][0-9].*")):
            stem = os.path.splitext(os.path.basename(p))[0]
            try:
                idx = int(stem.rsplit("_", 1)[1])
            except (IndexError, ValueError):
                continue
            if 1 <= idx <= len(images):
                found[idx] = p
        return found

    if not args.force:
        found = find_existing()
        if len(found) == len(images):
            log("  已存在 %d 张图片，跳过" % len(images))
            file_names = [os.path.basename(found[i]) for i in range(1, len(images) + 1)]
            sizes = [os.path.getsize(found[i]) for i in range(1, len(images) + 1)]
            total = sum(sizes)
            write_image_meta(
                args, note, share_url, note_url, note_id, title, images, file_names, sizes, total, base
            )
            res = _result(raw, "skip", note_id, title, found[1], total)
            res["media_type"] = "image"
            res["image_count"] = len(file_names)
            res["image_files"] = [found[i] for i in range(1, len(images) + 1)]
            return res

    os.makedirs(args.outdir, exist_ok=True)
    file_names = []
    sizes = []
    paths = []
    for i, img in enumerate(images, 1):
        data = None
        last = None
        for u in img["urls"]:
            try:
                data = fetch_bytes(u, session, args.timeout)
                if data:
                    break
            except Exception as e:
                last = e
        if not data:
            raise XhsError("图片 %d 下载失败: %s" % (i, last))
        name = "%s_%02d%s" % (base, i, guess_image_ext(data))
        path = os.path.join(args.outdir, name)
        with open(path, "wb") as f:
            f.write(data)
        file_names.append(name)
        sizes.append(len(data))
        paths.append(path)
        log("  图片 %d/%d: %s (%.1f KB)" % (i, len(images), path, len(data) / 1024))
    total = sum(sizes)
    log("  图片完成: %d 张 %.1f KB" % (len(file_names), total / 1024))

    write_image_meta(args, note, share_url, note_url, note_id, title, images, file_names, sizes, total, base)
    res = _result(raw, "ok", note_id, title, paths[0], total)
    res["media_type"] = "image"
    res["image_count"] = len(file_names)
    res["image_files"] = paths
    return res


def process_item(raw, session, args, idx=1, total=1, seen_ids=None):
    tag = _tag(idx, total)
    url = extract_url(raw)
    if not url:
        return _result(raw, "invalid", error="未识别到链接")

    log("%s解析 %s" % (tag, url))
    final_url, html = resolve_link(session, url, args.timeout)
    note_id = extract_note_id(final_url)
    log("  落地页: %s" % final_url.split("?")[0])

    state = extract_state(html)
    if state is None:
        if any(k in html for k in ("验证", "captcha", "滑动", "登录后查看")):
            raise RiskControlError("被风控拦截，页面要求验证/登录")
        log("  空 cookie 未拿到 state，尝试先访问首页获取 cookie")
        try:
            session.get("https://www.xiaohongshu.com/", timeout=args.timeout)
        except requests.RequestException:
            pass
        time.sleep(1.0)
        final_url, html = resolve_link(session, url, args.timeout)
        note_id = extract_note_id(final_url) or note_id
        state = extract_state(html)
    if state is None:
        if any(k in html for k in ("验证", "captcha", "滑动", "登录后查看")):
            raise RiskControlError("被风控拦截，页面要求验证/登录")
        raise XhsError("没能提取到 __INITIAL_STATE__，分享链接可能已过期或页面结构变了")

    note = find_note(state, note_id)
    if not note:
        raise XhsError("state 里没有找到笔记数据")
    note_id = note.get("noteId") or note_id or "unknown"
    title = (note.get("title") or "").strip()
    if not title:
        desc = re.sub(r"#[^#]*?\[话题\]#", " ", note.get("desc") or "")
        desc = re.sub(r"#\S+", " ", desc)
        title = re.sub(r"\s+", " ", desc).strip()[:40]
    if not title:
        nick = (note.get("user") or {}).get("nickName") or ""
        title = "%s的笔记" % nick if nick else "无标题"
    log("  标题: %s" % title)

    streams = pick_streams(note)
    is_video = note.get("type") == "video" or bool(streams)
    if not is_video:
        images = pick_images(note)
        if not images:
            log("  类型: %s，跳过" % note.get("type"))
            return _result(raw, "not_video", note_id, title, error="该笔记不是视频且没有可用图片")
        return process_image_note(
            raw, session, args, note, url, final_url.split("?")[0], note_id, title, images, seen_ids
        )
    if not streams:
        raise XhsError("没有找到可用的视频流地址")

    best = streams[0]
    sub = pick_subtitle(note)
    cover = pick_cover(note)
    log(
        "  视频: %s %dx%d %.1f MB %s"
        % (best["codec"], best["width"], best["height"], best["size"] / 1048576, best["desc"])
    )

    base = "%s_%s" % (safe_name(title), note_id)
    video_path = os.path.join(args.outdir, base + ".mp4")

    if seen_ids is not None:
        if note_id in seen_ids:
            log("  重复 note_id，跳过")
            return _result(raw, "skip", note_id, title, video_path, error="重复 note_id")
        seen_ids.add(note_id)

    if args.dry_run:
        log("[dry-run] 只打印地址，不下载")
        if not args.json:
            print("title : %s" % title)
            print("note  : %s" % note_id)
            print("video : %s" % best["url"])
            for b in best["backup"]:
                print("backup: %s" % b)
            print("srt   : %s" % (sub[1] if sub else "-"))
            print("cover : %s" % (cover or "-"))
            print("outdir: %s" % os.path.abspath(args.outdir))
        res = _result(raw, "ok", note_id, title, error="dry-run")
        res["dry_run"] = True
        res["media_type"] = "video"
        res["video_url"] = best["url"]
        res["backup_urls"] = list(best["backup"])
        res["srt_url"] = sub[1] if sub else ""
        res["cover_url"] = cover or ""
        return res

    if not args.force and os.path.exists(video_path):
        size = os.path.getsize(video_path)
        if not best["size"] or abs(size - best["size"]) <= best["size"] * 0.01:
            log("  已存在，跳过")
            write_note_meta(
                args,
                note,
                url,
                final_url.split("?")[0],
                note_id,
                title,
                best,
                size,
                sub[0] if sub else None,
                base,
            )
            res = _result(raw, "skip", note_id, title, video_path, size)
            res["media_type"] = "video"
            return res

    os.makedirs(args.outdir, exist_ok=True)
    log("  下载 -> %s" % video_path)
    download_file([best["url"]] + list(best["backup"]), video_path, session, args.timeout)
    check_mp4(video_path)
    size = os.path.getsize(video_path)
    log("  视频完成: %.1f MB" % (size / 1048576))

    if sub and not args.no_srt:
        srt_path = os.path.join(args.outdir, base + ".srt")
        try:
            data = fetch_bytes(sub[1], session, args.timeout)
            with open(srt_path, "wb") as f:
                f.write(data)
            log("  字幕: %s (%.1f KB)" % (srt_path, len(data) / 1024))
        except Exception as e:
            log("  字幕下载失败: %s" % e)

    if cover and not args.no_cover:
        cover_path = os.path.join(args.outdir, base + ".jpg")
        try:
            data = fetch_bytes(cover, session, args.timeout)
            with open(cover_path, "wb") as f:
                f.write(data)
            log("  封面: %s (%.1f KB)" % (cover_path, len(data) / 1024))
        except Exception as e:
            log("  封面下载失败: %s" % e)

    write_note_meta(
        args,
        note,
        url,
        final_url.split("?")[0],
        note_id,
        title,
        best,
        size,
        sub[0] if sub else None,
        base,
    )
    res = _result(raw, "ok", note_id, title, video_path, size)
    res["media_type"] = "video"
    return res


def process_with_retries(raw, session, args, idx=1, total=1, seen_ids=None):
    attempts = max(int(args.retries or 0), 0) + 1
    last = None
    for attempt in range(attempts):
        try:
            return process_item(raw, session, args, idx, total, seen_ids)
        except RiskControlError:
            raise
        except (XhsError, requests.RequestException) as e:
            last = e
            if attempt + 1 < attempts:
                wait = 2 if attempt == 0 else 5
                log("  失败(%d/%d): %s，%d 秒后重试" % (attempt + 1, attempts, e, wait))
                time.sleep(wait)
        except Exception as e:
            last = e
            log("  未预期错误: %r" % e)
            if attempt + 1 < attempts:
                time.sleep(2)
    return _result(raw, "fail", error=str(last))


def read_inputs(path):
    if path == "-":
        data = sys.stdin.read()
    else:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = f.read()
    lines = []
    for line in data.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        lines.append(line)
    return lines


def write_manifest(path, results):
    fields = ["time", "input", "note_id", "title", "status", "file", "bytes", "error"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in results:
            w.writerow(r)
    log("清单: %s" % path)


def count_status(results):
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return counts


def summarize(results, aborted=False):
    counts = count_status(results)
    log("")
    log(
        "汇总: %d 条 | 成功 %d | 跳过 %d | 失败 %d | 非视频 %d | 无效 %d%s"
        % (
            len(results),
            counts.get("ok", 0),
            counts.get("skip", 0),
            counts.get("fail", 0),
            counts.get("not_video", 0),
            counts.get("invalid", 0),
            " | 已中止" if aborted else "",
        )
    )
    fails = [r for r in results if r["status"] == "fail"]
    if fails:
        log("失败条目（可存成 retry.txt 重跑）:")
        for r in fails:
            log("  %s  <- %s" % (r["error"], r["input"][:80]))


def batch_exit_code(results):
    if not results:
        return 2
    statuses = [r["status"] for r in results]
    if all(s in ("ok", "skip") for s in statuses):
        return 0
    if any(s in ("ok", "skip") for s in statuses):
        return 1
    return 2


def run_batch(args):
    lines = read_inputs(args.file)
    if not lines:
        raise XhsError("输入里没有有效行")

    os.makedirs(args.outdir, exist_ok=True)
    session = make_session(args.proxy, args.cookie)
    log("批量任务: %d 行，输出到 %s" % (len(lines), os.path.abspath(args.outdir)))

    results = []
    seen_urls = set()
    seen_ids = set()
    consecutive_fails = 0
    aborted = False

    for i, raw in enumerate(lines, 1):
        url = extract_url(raw)
        if not url:
            results.append(_result(raw, "invalid", error="未识别到链接"))
            log("[%d/%d] 无效行，跳过: %s" % (i, len(lines), raw[:60]))
            continue
        if url in seen_urls:
            results.append(_result(raw, "skip", error="重复链接"))
            log("[%d/%d] 重复链接，跳过" % (i, len(lines)))
            continue
        seen_urls.add(url)

        try:
            res = process_with_retries(raw, session, args, i, len(lines), seen_ids)
        except RiskControlError as e:
            res = _result(raw, "fail", error=str(e))
        results.append(res)

        if res["status"] == "fail":
            consecutive_fails += 1
            if consecutive_fails >= 3:
                log("连续 %d 条失败，中止。建议加 --cookie 或 --proxy 后重跑。" % consecutive_fails)
                aborted = True
                break
        else:
            consecutive_fails = 0

        if i < len(lines) and not args.dry_run and args.delay > 0:
            time.sleep(args.delay * random.uniform(0.7, 1.3))

    if args.manifest:
        write_manifest(args.manifest, results)
    summarize(results, aborted)
    if args.json:
        print(
            json.dumps(
                {
                    "total": len(results),
                    "counts": count_status(results),
                    "aborted": aborted,
                    "outdir": os.path.abspath(args.outdir),
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    return batch_exit_code(results)


def run(args):
    if not args.outdir:
        args.outdir = default_download_dir()
    if args.file:
        return run_batch(args)

    raw = args.url or args.text
    if not raw and not sys.stdin.isatty():
        raw = sys.stdin.read()
    if not raw:
        raise XhsError("请提供分享文案或链接")

    session = make_session(args.proxy, args.cookie)
    res = process_with_retries(raw, session, args, 1, 1)
    if args.json:
        res["outdir"] = os.path.abspath(args.outdir)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    if res["status"] in ("ok", "skip"):
        log("全部完成")
        return 0
    log("错误: %s" % res["error"])
    return 1


def main():
    ap = argparse.ArgumentParser(description="下载小红书分享链接的视频、字幕和封面")
    ap.add_argument("text", nargs="?", help="分享文案或链接（省略则从 stdin 读取）")
    ap.add_argument("--url", help="只给链接")
    ap.add_argument("--outdir", help="输出目录（默认用户下载目录）")
    ap.add_argument("--proxy", help="HTTP 代理，如 http://127.0.0.1:7890")
    ap.add_argument("--cookie", help="手动指定 cookie，如 a1=xxx; webId=yyy")
    ap.add_argument("--timeout", type=int, default=25, help="请求超时秒数（默认 25）")
    ap.add_argument("--dry-run", action="store_true", help="只解析并打印地址")
    ap.add_argument("--no-srt", action="store_true", help="不下载字幕")
    ap.add_argument("--no-cover", action="store_true", help="不下载封面")
    ap.add_argument("--file", help="批量输入文件，每行一条；- 表示从 stdin 读取")
    ap.add_argument("--retries", type=int, default=2, help="单条失败重试次数（默认 2）")
    ap.add_argument("--delay", type=float, default=3.0, help="批量条目间隔秒数（默认 3）")
    ap.add_argument("--force", action="store_true", help="忽略已存在文件，强制重新下载")
    ap.add_argument("--manifest", help="把批量结果写入 CSV")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出结果到 stdout")
    ap.add_argument("--no-meta", action="store_true", help="不写入同名 Markdown 元数据文件")
    args = ap.parse_args()

    try:
        return run(args)
    except XhsError as e:
        log("错误: %s" % e)
        if args.json:
            print(json.dumps({"status": "error", "error": str(e)}, ensure_ascii=False, indent=2))
        return 1
    except requests.RequestException as e:
        log("网络错误: %s" % e)
        if args.json:
            print(json.dumps({"status": "error", "error": str(e)}, ensure_ascii=False, indent=2))
        return 1
    except KeyboardInterrupt:
        log("已中断")
        return 130


if __name__ == "__main__":
    sys.exit(main())
