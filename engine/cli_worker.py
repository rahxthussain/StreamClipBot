"""
cli_worker.py - Headless High-Efficiency Engine Worker for Flutter GUI
Emits clean newline-delimited JSON events to stdout for real-time Flutter updates.
Listens for 'stop' command on stdin.
"""

import os
import sys
import time
import json
import re
import argparse
import threading
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

try:
    sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
    sys.stderr.reconfigure(encoding='utf-8', line_buffering=True)
except Exception:
    pass

# Base paths
ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(ENGINE_DIR)
CREDENTIALS_DIR = os.path.join(PROJECT_DIR, "credentials")
SCRIPTS_DIR = os.path.join(ENGINE_DIR, "scripts")
MODELS_DIR = os.path.join(ENGINE_DIR, "models")
OUTPUTS_DIR = os.path.join(PROJECT_DIR, "outputs")
WORK_DIR = os.path.join(PROJECT_DIR, "work")

os.makedirs(OUTPUTS_DIR, exist_ok=True)
os.makedirs(WORK_DIR, exist_ok=True)

if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import bot_config
import youtube_uploader
import instagram_uploader

stop_requested = False


def emit(data: Dict):
    """Outputs a single JSON event to stdout followed by newline and flush."""
    try:
        sys.stdout.write(json.dumps(data) + "\n")
        sys.stdout.flush()
    except Exception:
        pass


def log(msg: str, level: str = "INFO"):
    emit({"type": "log", "message": msg, "level": level})


def format_seconds(sec: float) -> str:
    sec = max(0.0, float(sec))
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def parse_time_str(time_str: str) -> float:
    time_str = time_str.strip()
    if not time_str:
        return 0.0
    parts = time_str.split(":")
    try:
        if len(parts) == 3:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        elif len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return float(parts[0])
    except Exception:
        return 0.0


def ass_time(sec: float) -> str:
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        sec += 1.0
        cs = 0
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _get_writable_cookies_file() -> Optional[str]:
    """Returns a writable cookies.txt path if the user supplied yt-dlp auth cookies."""
    for candidate in bot_config.candidate_paths("cookies.txt", check_project_root=True):
        if os.path.isfile(candidate) and os.path.getsize(candidate) > 0:
            return candidate

    # Copy read-only Kaggle dataset cookies to writable ENGINE_DIR/WORK_DIR because yt-dlp updates the jar on exit
    if os.path.isdir("/kaggle/input"):
        import glob
        import shutil
        found = glob.glob("/kaggle/input/**/cookies.txt", recursive=True)
        for src in found:
            if os.path.isfile(src) and os.path.getsize(src) > 0:
                for dst in (os.path.join(ENGINE_DIR, "cookies.txt"), os.path.join(WORK_DIR, "cookies.txt")):
                    try:
                        shutil.copy2(src, dst)
                        return dst
                    except Exception:
                        continue
    return None


def ytdlp_cmd(*args):
    venv_ytdlp = os.path.join(os.path.dirname(sys.executable), "yt-dlp.exe")
    exe = venv_ytdlp if os.path.exists(venv_ytdlp) else "yt-dlp"
    cmd = [exe, "--no-warnings", "--js-runtimes", "node", "--user-agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"]
    cookies_file = _get_writable_cookies_file()
    if cookies_file:
        cmd += ["--cookies", cookies_file]
    return cmd + list(args)


def build_ass_file(ass_path: str, title_text: str, sub_text: str, words: List[Tuple[float, float, str]],
                   caption_margin_v: int = 280):
    head = f"""[Script Info]
Title: Dynamic Shorts
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: HeaderTitle,Arial,58,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,1.5,0,1,5.0,2.5,8,40,40,320,1
Style: HeaderSub,Arial,42,&H00E5FF00,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,1.0,0,1,4.0,2.0,8,40,40,395,1
Style: Word,Arial,74,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,2.0,0,1,6.0,3.0,2,40,40,{caption_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:30.00,HeaderTitle,,0,0,0,,{title_text}
Dialogue: 0,0:00:00.00,0:00:30.00,HeaderSub,,0,0,0,,{sub_text}
"""
    ev = []
    groups = []
    buf = []
    for s, e, w in words:
        buf.append((s, e, w))
        if len(buf) >= 3 or (buf and buf[-1][2].endswith((".", "!", "?"))):
            groups.append(buf)
            buf = []
    if buf:
        groups.append(buf)

    steps = []
    for gi, phrase in enumerate(groups):
        phrase_end = phrase[-1][1] + 0.35
        if gi + 1 < len(groups):
            phrase_end = min(phrase_end, groups[gi + 1][0][0])
        for i, (s, e, _) in enumerate(phrase):
            t_off = phrase[i + 1][0] if i + 1 < len(phrase) else phrase_end
            steps.append((s, t_off, phrase, i))

    for t_on, t_off, phrase, i in steps:
        t_on = max(0.0, float(t_on))
        t_off = min(30.0, float(t_off))
        a_txt, b_txt = ass_time(t_on), ass_time(t_off)
        if b_txt <= a_txt:
            continue
        parts = []
        for j, (_, _, txt) in enumerate(phrase):
            if j < i:
                parts.append(r"{\alpha&H00&\c&HFFFFFF&\fscx100\fscy100}" + txt)
            elif j == i:
                parts.append(r"{\alpha&H00&\c&H00FFFF&\fscx118\fscy118\t(0,110,\fscx100\fscy100)}" + txt)
            else:
                parts.append(r"{\alpha&HFF&\fscx100\fscy100}" + txt)
        chars = sum(len(p[2]) for p in phrase) + len(phrase) - 1
        fs = max(58, min(92, int(1000 / (0.75 * max(1, chars)))))
        ev.append(f"Dialogue: 0,{a_txt},{b_txt},Word,,0,0,0,,{{\\fs{fs}}}{' '.join(parts)}")

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(ev) + "\n")


# -------------------------------------------------------------
# COMMAND HANDLERS
# -------------------------------------------------------------

def do_inspect(url: str):
    log(f"Inspecting stream URL: {url}...")
    try:
        cmd = ytdlp_cmd("-J", "--flat-playlist", url)
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if res.returncode != 0:
            emit({"type": "inspect_result", "success": False, "error": res.stderr.strip()[:200]})
            return

        data = json.loads(res.stdout)
        duration = float(data.get("duration") or 0.0)
        meta = {
            "title": data.get("title", "Untitled Stream"),
            "uploader": data.get("uploader") or data.get("channel") or "Unknown Streamer",
            "duration": duration,
            "duration_str": format_seconds(duration),
            "is_live": bool(data.get("is_live")),
            "thumbnail": data.get("thumbnail"),
        }
        emit({"type": "inspect_result", "success": True, "meta": meta})
    except Exception as e:
        emit({"type": "inspect_result", "success": False, "error": str(e)})


def _fallback_clip_metadata(meta: Dict[str, Any], brand_handle: str = "") -> Tuple[str, str, List[str]]:
    """Build neutral, config-driven metadata fallbacks when clip JSON omits fields."""
    cfg = bot_config.load_bot_config()
    handle = bot_config.resolve_brand_handle(brand_handle)
    default_tags = cfg.get("default_hashtags") or list(bot_config.DEFAULT_HASHTAGS)
    yt_hashtag_line = bot_config.format_hashtag_list(default_tags)

    title = meta.get("title", "Viral Short")
    desc = meta.get("description") or f"{title}\n\n🔴 Subscribe for daily stream highlights!\n\n{yt_hashtag_line}"

    cta = bot_config.build_instagram_cta_footer(handle, cfg)
    ig_hashtag_line = bot_config.format_hashtag_list(["reels", *[t.lower() for t in default_tags]], lowercase=True)
    ig_parts = [f"{title} 💀"]
    if cta:
        ig_parts.append(cta)
    ig_parts.append(ig_hashtag_line)
    ig_caption = meta.get("instagram_caption") or "\n\n".join(ig_parts)

    tags = meta.get("tags") or list(default_tags)
    return desc, ig_caption, tags


def do_check_auth() -> bool:
    """Verify live YouTube OAuth token, update channel_cache.json if valid, emit auth_result."""
    try:
        client_secrets = youtube_uploader.find_client_secrets_file(ENGINE_DIR)
        token_path = youtube_uploader.find_token_file()
        if token_path:
            ch = youtube_uploader.get_authenticated_channel_info(client_secrets, token_path)
            if ch:
                bot_config.write_cache_file("channel_cache.json", ch)
                emit({"type": "auth_result", "connected": True, "channel": ch})
                return True
    except Exception as e:
        log(f"Auth check note: {e}")

    emit({"type": "auth_result", "connected": False, "channel": None})
    return False


def do_check_insta() -> bool:
    """Verify Instagram Graph API credentials, update instagram_cache.json if valid, emit insta_auth."""
    prof = instagram_uploader.get_instagram_profile()
    if prof.get("success"):
        bot_config.write_cache_file("instagram_cache.json", prof)
        emit({"type": "insta_auth", "connected": True, "account": prof})
        return True
    emit({"type": "insta_auth", "connected": False, "error": prof.get("error")})
    return False


def do_refresh_tokens():
    """Refresh/validate YouTube and Instagram credentials and update local cache files."""
    yt_connected = False
    try:
        client_secrets = youtube_uploader.find_client_secrets_file(ENGINE_DIR)
        token_path = youtube_uploader.find_token_file()
        if token_path:
            creds = youtube_uploader.get_credentials(
                client_secrets_path=client_secrets,
                interactive=False,
                token_path=token_path,
            )
            if creds and creds.refresh_token:
                try:
                    from google.auth.transport.requests import Request
                    creds.refresh(Request())
                    with open(token_path, "w", encoding="utf-8") as token_out:
                        token_out.write(creds.to_json())
                except Exception as e:
                    log(f"YouTube token refresh note: {e}", "WARN")
            ch = youtube_uploader.get_channel_info(creds) if creds else None
            if ch:
                bot_config.write_cache_file("channel_cache.json", ch)
                emit({"type": "auth_result", "connected": True, "channel": ch})
                yt_connected = True
    except Exception as e:
        log(f"Token refresh note: {e}", "WARN")

    if not yt_connected:
        emit({"type": "auth_result", "connected": False, "channel": None})

    ig_connected = do_check_insta()
    emit({
        "type": "refresh_tokens_result",
        "youtube_connected": yt_connected,
        "instagram_connected": ig_connected,
    })


def do_connect_youtube():
    log("Initiating Google OAuth YouTube authorization...")
    try:
        client_secrets = youtube_uploader.find_client_secrets_file(ENGINE_DIR)
        if not client_secrets:
            msg = "Valid client_secrets.json not found. Import your Google Cloud OAuth Desktop JSON first."
            emit({"type": "connect_result", "success": False, "error": msg})
            return

        token_path = youtube_uploader.get_writable_token_path()
        youtube_uploader.connect_youtube_interactive(
            client_secrets_path=client_secrets,
            token_path=token_path,
            on_auth_url=lambda url: emit({"type": "oauth_url", "url": url}),
        )
        ch = youtube_uploader.get_authenticated_channel_info(client_secrets, token_path)
        if ch:
            bot_config.write_cache_file("channel_cache.json", ch)
            emit({"type": "connect_result", "success": True, "channel": ch})
        else:
            emit({"type": "connect_result", "success": False, "error": "Authorization succeeded, but could not retrieve YouTube channel profile. Verify your Google account has a YouTube channel."})
    except Exception as e:
        emit({"type": "connect_result", "success": False, "error": str(e)})


def do_list_clips():
    clips = []
    if os.path.exists(OUTPUTS_DIR):
        for f in os.listdir(OUTPUTS_DIR):
            if f.endswith(".json"):
                jp = os.path.join(OUTPUTS_DIR, f)
                try:
                    with open(jp, "r", encoding="utf-8") as jf:
                        d = json.load(jf)
                        d["_json_path"] = jp
                        d["_mp4_path"] = os.path.join(OUTPUTS_DIR, d.get("video_file", f.replace(".json", ".mp4")))
                        d["_thumb_path"] = os.path.join(OUTPUTS_DIR, d.get("thumbnail_file", f.replace(".json", "_thumb.jpg")))
                        clips.append(d)
                except Exception:
                    pass
    clips.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    emit({"type": "clips_list", "clips": clips})


def do_upload_clip(clip_id: str, target: str = "both", brand_handle: str = ""):
    """Allows one-click manual retry upload of an already saved clip from the Library."""
    base_id = clip_id.replace(".mp4", "").replace(".json", "")
    json_path = os.path.join(OUTPUTS_DIR, f"{base_id}.json")
    mp4_path = os.path.join(OUTPUTS_DIR, f"{base_id}.mp4")

    if not os.path.exists(json_path) or not os.path.exists(mp4_path):
        emit({"type": "upload_clip_result", "success": False, "error": f"Clip {base_id} not found."})
        return

    with open(json_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    title = meta.get("title", "Viral Short")
    desc, ig_caption, tags = _fallback_clip_metadata(meta, brand_handle=brand_handle)

    # 1. YouTube Upload
    if target in ("yt", "both") and not meta.get("youtube_url"):
        log(f"Manual Upload: Uploading '{title}' to YouTube Shorts...", "UPLOAD")
        try:
            client_secrets = youtube_uploader.find_client_secrets_file(ENGINE_DIR)
            res = youtube_uploader.upload_short_to_youtube(
                video_path=mp4_path,
                title=title,
                description=desc,
                tags=tags,
                privacy_status="unlisted",
                client_secrets_path=client_secrets,
            )
            meta["youtube_url"] = res.get("short_url")
            meta["youtube_status"] = "Published"
            log(f"🎉 YOUTUBE SUCCESS: {res.get('short_url')}", "SUCCESS")
            emit({"type": "youtube_uploaded", "url": res.get("short_url"), "title": title})
        except Exception as e:
            err_str = str(e)
            log(f"YouTube Upload Error: {err_str}", "ERROR")
            if "uploadLimitExceeded" in err_str:
                meta["youtube_status"] = "Daily Upload Limit Reached"
            else:
                meta["youtube_status"] = f"Failed: {err_str[:60]}"

    # 2. Instagram Upload
    if target in ("insta", "both") and not meta.get("instagram_url"):
        log(f"Manual Upload: Uploading '{title}' to Instagram Reels...", "UPLOAD")
        try:
            ig_res = instagram_uploader.upload_reel_to_instagram(
                video_path=mp4_path,
                caption=ig_caption,
            )
            if ig_res.get("success"):
                meta["instagram_url"] = ig_res.get("url")
                meta["instagram_post_id"] = ig_res.get("post_id")
                meta["instagram_status"] = "Published"
                log(f"🎉 INSTAGRAM REEL LIVE: {ig_res.get('url')}", "SUCCESS")
                emit({"type": "instagram_uploaded", "url": ig_res.get("url"), "post_id": ig_res.get("post_id"), "title": title})
            else:
                err_msg = str(ig_res.get("error", ""))
                log(f"Instagram Upload Error: {err_msg}", "ERROR")
                if "5258005" in err_msg or "API access blocked" in err_msg:
                    meta["instagram_status"] = "Meta Dev Mode Limit Reached"
                else:
                    meta["instagram_status"] = f"Failed: {err_msg[:60]}"
        except Exception as e:
            err_str = str(e)
            log(f"Instagram Upload Error: {err_str}", "ERROR")
            meta["instagram_status"] = f"Failed: {err_str[:60]}"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    meta["_json_path"] = json_path
    meta["_mp4_path"] = mp4_path
    emit({"type": "upload_clip_result", "success": True, "clip": meta})


def auto_retry_pending_uploads(upload_yt: bool, upload_insta: bool, privacy_choice: str = "unlisted", brand_handle: str = ""):
    """
    Scans the outputs directory for previously saved clips that have not been
    uploaded yet (e.g. because of temporary rate limits or quota caps)
    and automatically uploads them without requiring manual user intervention.
    """
    if not os.path.exists(OUTPUTS_DIR):
        return

    json_files = []
    for f in os.listdir(OUTPUTS_DIR):
        if f.endswith(".json"):
            json_files.append(os.path.join(OUTPUTS_DIR, f))

    # Sort oldest first so pending clips post in chronological order
    json_files.sort(key=lambda p: os.path.getmtime(p))

    for jp in json_files:
        if stop_requested:
            break
        try:
            with open(jp, "r", encoding="utf-8") as jf:
                meta = json.load(jf)
        except Exception:
            continue

        mp4_name = meta.get("video_file")
        if not mp4_name:
            continue
        mp4_path = os.path.join(OUTPUTS_DIR, mp4_name)
        if not os.path.exists(mp4_path):
            continue

        needs_yt = upload_yt and not meta.get("youtube_url")
        needs_ig = upload_insta and not meta.get("instagram_url")

        if not needs_yt and not needs_ig:
            continue

        title = meta.get("title", "Viral Short")
        desc, ig_caption, tags = _fallback_clip_metadata(meta, brand_handle=brand_handle)
        updated = False

        # Try YouTube
        if needs_yt and not stop_requested:
            try:
                log(f"🔄 Auto-Queue: Retrying pending upload for '{title}' to YouTube...", "UPLOAD")
                client_secrets = youtube_uploader.find_client_secrets_file(ENGINE_DIR)
                res = youtube_uploader.upload_short_to_youtube(
                    video_path=mp4_path,
                    title=title,
                    description=desc,
                    tags=tags,
                    privacy_status=privacy_choice,
                    client_secrets_path=client_secrets,
                )
                meta["youtube_url"] = res.get("short_url")
                meta["youtube_status"] = "Published"
                log(f"🎉 AUTO-QUEUE SUCCESS (YouTube): {res.get('short_url')}", "SUCCESS")
                emit({"type": "youtube_uploaded", "url": res.get("short_url"), "title": title})
                updated = True
            except Exception as e:
                err_str = str(e)
                if "uploadLimitExceeded" in err_str:
                    log("YouTube daily quota still reached. Saved in queue for next cycle.", "WARN")
                else:
                    log(f"YouTube auto-retry note: {err_str[:80]}", "WARN")

        # Try Instagram
        if needs_ig and not stop_requested:
            try:
                log(f"🔄 Auto-Queue: Retrying pending upload for '{title}' to Instagram...", "UPLOAD")
                ig_res = instagram_uploader.upload_reel_to_instagram(
                    video_path=mp4_path,
                    caption=ig_caption,
                )
                if ig_res.get("success"):
                    meta["instagram_url"] = ig_res.get("url")
                    meta["instagram_post_id"] = ig_res.get("post_id")
                    meta["instagram_status"] = "Published"
                    log(f"🎉 AUTO-QUEUE SUCCESS (Instagram): {ig_res.get('url')}", "SUCCESS")
                    emit({"type": "instagram_uploaded", "url": ig_res.get("url"), "post_id": ig_res.get("post_id"), "title": title})
                    updated = True
                else:
                    err_msg = str(ig_res.get("error", ""))
                    if "5258005" in err_msg or "API access blocked" in err_msg:
                        log("Meta API access still holding. Saved in queue for next cycle.", "WARN")
                    else:
                        log(f"Instagram auto-retry note: {err_msg[:80]}", "WARN")
            except Exception as e:
                err_str = str(e)
                log(f"Instagram auto-retry error: {err_str[:80]}", "WARN")

        if updated:
            with open(jp, "w", encoding="utf-8") as jf:
                json.dump(meta, jf, indent=2)
            meta["_json_path"] = jp
            meta["_mp4_path"] = mp4_path
            emit({"type": "clip_ready", "clip": meta})


def do_search_topic(topic: str):
    log(f"Searching top viral streams & videos for topic: '{topic}'...")
    try:
        cmd = ytdlp_cmd(f"ytsearch5:{topic}", "--flat-playlist", "--dump-json")
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if res.returncode != 0:
            emit({"type": "topic_search_results", "success": False, "error": res.stderr.strip()[:200], "videos": []})
            return

        videos = []
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
                dur = float(d.get("duration") or 0.0)
                if dur < 180.0 and not d.get("is_live"):
                    continue

                thumb = None
                thumbs = d.get("thumbnails") or []
                if thumbs:
                    thumb = thumbs[-1].get("url")

                videos.append({
                    "id": d.get("id"),
                    "title": d.get("title", "Untitled"),
                    "url": d.get("url") or d.get("webpage_url") or f"https://www.youtube.com/watch?v={d.get('id')}",
                    "uploader": d.get("uploader") or d.get("channel") or "Unknown Streamer",
                    "duration": dur,
                    "duration_str": d.get("duration_string") or format_seconds(dur),
                    "view_count": int(d.get("view_count") or 0),
                    "is_live": bool(d.get("is_live")),
                    "thumbnail": thumb,
                })
            except Exception:
                pass

        videos.sort(key=lambda x: x.get("view_count", 0), reverse=True)
        emit({"type": "topic_search_results", "success": True, "videos": videos})
    except Exception as e:
        emit({"type": "topic_search_results", "success": False, "error": str(e), "videos": []})


def run_auto_topic(topic: str, window_size: float, template_choice: str,
                   autopilot_on: bool, privacy_choice: str, cooldown_sec: float,
                   upload_yt: bool = True, upload_insta: bool = False,
                   max_cycles: int = 0, engine_choice: str = "native",
                   brand_handle: str = ""):
    log(f"🤖 AI TOPIC DISCOVERY: Searching #1 viral stream for '{topic}'...", "START")
    cmd = ytdlp_cmd(f"ytsearch5:{topic}", "--flat-playlist", "--dump-json")
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    best_video = None
    best_views = -1

    for line in res.stdout.splitlines():
        if line.strip().startswith("{"):
            try:
                d = json.loads(line.strip())
                dur = float(d.get("duration") or 0.0)
                if dur >= 240.0 or d.get("is_live"):
                    views = int(d.get("view_count") or 0)
                    if views > best_views:
                        best_views = views
                        thumb = None
                        thumbs = d.get("thumbnails") or []
                        if thumbs:
                            thumb = thumbs[-1].get("url")
                        best_video = {
                            "id": d.get("id"),
                            "title": d.get("title"),
                            "url": d.get("url") or d.get("webpage_url") or f"https://www.youtube.com/watch?v={d.get('id')}",
                            "uploader": d.get("uploader") or d.get("channel"),
                            "duration": dur,
                            "duration_str": d.get("duration_string") or format_seconds(dur),
                            "view_count": views,
                            "thumbnail": thumb,
                        }
            except Exception:
                pass

    if not best_video:
        log(f"No suitable viral streams found for topic '{topic}'.", "ERROR")
        emit({"type": "error", "message": f"No streams found for topic '{topic}'"})
        return

    log(f"🔥 Auto-Selected #1 Viral Stream: '{best_video['title']}' ({best_video.get('view_count', 0):,} views)!", "VIRAL")
    emit({"type": "topic_selected", "video": best_video})

    run_loop(
        url=best_video["url"],
        window_size=window_size,
        start_sec=0.0,
        template_choice=template_choice,
        autopilot_on=autopilot_on,
        privacy_choice=privacy_choice,
        cooldown_sec=cooldown_sec,
        upload_yt=upload_yt,
        upload_insta=upload_insta,
        max_cycles=max_cycles,
        stream_title=best_video.get("title", ""),
        streamer=best_video.get("uploader", ""),
        engine_choice=engine_choice,
        brand_handle=brand_handle,
    )


def get_stream_info(url: str) -> Dict[str, Any]:
    """Extracts stream/video title and uploader name cleanly via yt-dlp."""
    try:
        cmd = ytdlp_cmd("-J", "--flat-playlist", url)
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if res.returncode == 0 and res.stdout.strip():
            d = json.loads(res.stdout)
            return {
                "title": d.get("title", ""),
                "uploader": d.get("uploader") or d.get("channel") or "",
                "duration": float(d.get("duration") or 0.0),
            }
    except Exception:
        pass
    return {"title": "", "uploader": "", "duration": 0.0}


# -------------------------------------------------------------
# DETECT VIRAL HIGHLIGHT (with dead-air / retention check)
# -------------------------------------------------------------

def detect_viral_moment(audio_file: str, window_start: float, window_size: float, engine_choice: str = "native") -> Optional[Dict]:
    try:
        import numpy as np
        from faster_whisper import WhisperModel

        # 1. Fast audio extraction (16kHz mono float32)
        cmd = ["ffmpeg", "-loglevel", "error", "-i", audio_file, "-vn", "-f", "f32le", "-ac", "1", "-ar", "16000", "-"]
        raw = subprocess.run(cmd, capture_output=True).stdout
        audio_arr = np.frombuffer(raw, dtype=np.float32)
        total_samples = len(audio_arr)
        if total_samples < 16000 * 10:
            return None

        # 2. Vectorized RMS energy in 0.5s hops across entire window (takes < 0.05 seconds!)
        hop = 0.5
        hop_samples = int(16000 * hop)
        num_hops = total_samples // hop_samples
        if num_hops < 20:
            return None

        reshaped = audio_arr[:num_hops * hop_samples].reshape(num_hops, hop_samples)
        rms_arr = np.sqrt(np.mean(reshaped ** 2, axis=1) + 1e-9)

        med = np.median(rms_arr)
        mad = np.median(np.abs(rms_arr - med)) + 1e-6
        z_scores = (rms_arr - med) / mad

        clip_hops = int(30.0 / hop)  # 30s = 60 hops
        if len(z_scores) <= clip_hops:
            best_idx = 0
            peak_score = float(np.max(z_scores)) if len(z_scores) > 0 else 2.5
        else:
            kernel = np.ones(clip_hops, dtype=np.float32)
            rolling_energy = np.convolve(z_scores, kernel, mode="valid")
            best_idx = int(np.argmax(rolling_energy))
            peak_score = float(np.max(z_scores[best_idx : best_idx + clip_hops]))

        rel_start = best_idx * hop
        log(f"⚡ Instant Peak Detected at +{format_seconds(rel_start)} (RMS Score: {peak_score:.2f})")

        # 3. Fast Whisper on ONLY the selected 30s slice (Translates foreign commentary to English)
        start_sample = int(rel_start * 16000)
        end_sample = min(total_samples, int((rel_start + 30.0) * 16000))
        slice_audio = audio_arr[start_sample : end_sample]

        if engine_choice == "clips_kitty":
            try:
                from scripts.clips_kitty_engine import ClipsKittyEngine
                log("🐱 Engine: Clips Kitty (ColinGPT9 Clips Studio Engine) active")
                ck_res = ClipsKittyEngine.process_moment(
                    slice_audio_arr=slice_audio,
                    window_start=window_start,
                    rel_start=rel_start,
                    peak_score=peak_score
                )
                if ck_res:
                    return ck_res
            except Exception as e_ck:
                log(f"Clips Kitty engine fallback notice: {e_ck}", "WARN")

        slice_words = []
        transcript_parts = []
        try:
            local_model = os.path.join(MODELS_DIR, "whisper-base")
            model_path = local_model if os.path.exists(local_model) else "base"
            model = WhisperModel(model_path, device="cpu", compute_type="int8")
            segments, _ = model.transcribe(
                slice_audio,
                task="translate",
                word_timestamps=True,
                beam_size=1,
                temperature=0.0,
                condition_on_previous_text=False,
                vad_filter=True,
                compression_ratio_threshold=2.4,
                repetition_penalty=1.2,
                no_speech_threshold=0.6
            )
            raw_words = []
            for s in segments:
                txt = s.text.strip()
                if txt:
                    transcript_parts.append(txt)
                for w in (s.words or []):
                    w_txt = w.word.strip()
                    if w_txt:
                        raw_words.append((max(0.0, float(w.start)), min(30.0, float(w.end)), w_txt))

            # Deduplicate consecutive hallucination words (e.g. repeated "you you you" or "thank thank")
            cleaned_words = []
            repeat_count = 0
            for w_tuple in raw_words:
                w_txt = w_tuple[2]
                if cleaned_words and cleaned_words[-1][2].lower() == w_txt.lower():
                    repeat_count += 1
                    if repeat_count < 2:
                        cleaned_words.append(w_tuple)
                else:
                    repeat_count = 0
                    cleaned_words.append(w_tuple)

            # Suppress phantom subtitles if spoken words are fewer than 4 (clean gameplay visuals)
            if len(cleaned_words) < 4:
                slice_words = []
            else:
                slice_words = cleaned_words
        except Exception as e_whisper:
            log(f"Whisper slice transcription notice: {e_whisper}", "WARN")

        transcript_text = " ".join(transcript_parts).strip()
        if not transcript_text or len(slice_words) == 0:
            transcript_text = ""

        return {
            "start_sec": window_start + rel_start,
            "score": max(2.0, peak_score),
            "words": slice_words,
            "transcript": transcript_text,
        }
    except Exception as e:
        log(f"Highlight detection error: {e}", "ERROR")
        return None


# -------------------------------------------------------------
# CONTINUOUS LOOP RUNNER
# -------------------------------------------------------------

def run_loop(url: str, window_size: float, start_sec: float, template_choice: str,
             autopilot_on: bool, privacy_choice: str, cooldown_sec: float,
             upload_yt: bool = True, upload_insta: bool = False,
             max_cycles: int = 0,
             stream_title: str = "", streamer: str = "", engine_choice: str = "native",
             brand_handle: str = ""):
    global stop_requested
    active_cycle = 0
    current_scan_pointer = start_sec
    session_clips_count = 0
    resolved_handle = bot_config.resolve_brand_handle(brand_handle)

    if not stream_title or not streamer:
        info = get_stream_info(url)
        if not stream_title:
            stream_title = info.get("title", "")
        if not streamer:
            streamer = info.get("uploader", "")

    targets = []
    if upload_yt:
        targets.append("YouTube Shorts")
    if upload_insta:
        ig_target_label = f"Instagram Reels (@{resolved_handle})" if resolved_handle else "Instagram Reels"
        targets.append(ig_target_label)
    target_str = " + ".join(targets) if targets else "Local Save Only"

    log(f"Engine Loop Started on {url}", "START")
    log(f"Window: {window_size//60:.0f}m | Engine: {engine_choice} | Template: {template_choice} | Autopilot Targets: [{target_str}] | Cooldown: {cooldown_sec//60:.0f}m", "CONFIG")

    # Automatically check and upload any previously pending clips from outputs!
    if autopilot_on and (upload_yt or upload_insta):
        auto_retry_pending_uploads(
            upload_yt=upload_yt,
            upload_insta=upload_insta,
            privacy_choice=privacy_choice,
            brand_handle=resolved_handle,
        )

    while not stop_requested:
        active_cycle += 1
        w_start = current_scan_pointer
        w_end = w_start + window_size
        w_str = f"{format_seconds(w_start)} -> {format_seconds(w_end)}"

        # Retry pending queue at the start of each cycle
        if autopilot_on and (upload_yt or upload_insta) and active_cycle > 1:
            auto_retry_pending_uploads(
                upload_yt=upload_yt,
                upload_insta=upload_insta,
                privacy_choice=privacy_choice,
                brand_handle=resolved_handle,
            )

        emit({
            "type": "cycle_start",
            "cycle": active_cycle,
            "window": w_str,
            "window_start": w_start,
            "total_clips": session_clips_count,
        })
        log(f"[CYCLE #{active_cycle}] Scanning Window: {w_str}", "CYCLE")
        emit({"type": "progress", "cycle": active_cycle, "status": "Downloading audio window...", "pct": 0.15})

        cycle_work = os.path.join(WORK_DIR, f"cycle_{active_cycle}_{int(w_start)}")
        os.makedirs(cycle_work, exist_ok=True)
        audio_target = os.path.join(cycle_work, "audio_scan.webm")

        # 1. Download lightweight audio slice
        start_str = format_seconds(w_start)
        end_str = format_seconds(w_end)
        ytdlp_audio = ytdlp_cmd(
            "-f", "ba/b[height<=360]/b",
            "--download-sections", f"*{start_str}-{end_str}",
            "--force-overwrites", "--no-playlist",
            "-o", audio_target, url
        )
        res_audio = subprocess.run(ytdlp_audio, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if res_audio.returncode != 0:
            log(f"Audio download note: {res_audio.stderr.strip()[:200]}", "WARN")
        if stop_requested:
            break

        audio_files = [os.path.join(cycle_work, f) for f in os.listdir(cycle_work) if f.startswith("audio_scan")]
        if not audio_files or os.path.getsize(audio_files[0]) == 0:
            log(f"Cycle #{active_cycle}: No audio returned. Reached end of stream?", "WARN")
            break

        audio_file = audio_files[0]
        log(f"Audio ready ({os.path.getsize(audio_file)/1024/1024:.2f} MB). Analyzing speech & viral energy peaks...")
        emit({"type": "progress", "cycle": active_cycle, "status": "Transcribing speech & scoring highlights...", "pct": 0.35})

        # 2. Transcribe & pick highlight moment
        highlight = detect_viral_moment(audio_file, w_start, window_size, engine_choice=engine_choice)
        if stop_requested:
            break

        if not highlight:
            log(f"Cycle #{active_cycle}: No peak in this window. Advancing pointer...")
            current_scan_pointer += window_size
            continue

        moment_sec = highlight["start_sec"]
        score = highlight["score"]
        words = highlight["words"]
        transcript_text = highlight["transcript"]

        log(f"🎯 Viral Highlight at {format_seconds(moment_sec)} (Energy: {score:.1f})!", "VIRAL")
        emit({"type": "progress", "cycle": active_cycle, "status": "Downloading 30s 1080p video slice...", "pct": 0.55})

        # 3. Download exact 30s slice
        slice_path = os.path.join(cycle_work, "slice_1080p.mp4")
        slice_start_str = format_seconds(moment_sec)
        slice_end_str = format_seconds(moment_sec + 30.0)
        ytdlp_video = ytdlp_cmd(
            "-f", "bv*[height<=1080]+ba/b[height<=1080]/b",
            "--merge-output-format", "mp4",
            "--download-sections", f"*{slice_start_str}-{slice_end_str}",
            "--force-overwrites", "--no-playlist",
            "-o", slice_path, url
        )
        res_video = subprocess.run(ytdlp_video, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if res_video.returncode != 0:
            log(f"Video slice note: {res_video.stderr.strip()[:200]}", "WARN")
        if stop_requested:
            break

        if not os.path.exists(slice_path) or os.path.getsize(slice_path) == 0:
            log(f"Warning: Failed to fetch video slice at {slice_start_str}. Advancing...", "WARN")
            current_scan_pointer += window_size
            continue

        emit({"type": "progress", "cycle": active_cycle, "status": "Rendering 100% UNSTRETCHED 9:16 short...", "pct": 0.75})

        # 4. Generate Titles, Subtitles & Filter Complex via viral_engine (lazy imports keep account auth lightweight)
        import viral_engine
        from layout_engine import build_filter_complex

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        clip_id = f"clip_{stamp}_{int(moment_sec)}"
        out_mp4 = os.path.join(OUTPUTS_DIR, f"{clip_id}.mp4")
        out_thumb = os.path.join(OUTPUTS_DIR, f"{clip_id}_thumb.jpg")
        out_json = os.path.join(OUTPUTS_DIR, f"{clip_id}.json")

        viral_pack = viral_engine.engineer_viral_package(
            transcript_text=transcript_text,
            moment_sec=moment_sec,
            stream_title=stream_title,
            streamer=streamer,
            brand_handle=resolved_handle,
        )
        h_title = viral_pack["screen_title"]
        h_sub = viral_pack["screen_sub"]
        clean_title = viral_pack["youtube_title"]
        viral_score = viral_pack["viral_score"]
        hook_formula = viral_pack["hook_formula"]
        hook_score = viral_pack["hook_score"]
        title_score = viral_pack["title_score"]

        emit({
            "type": "viral_detected",
            "timestamp": format_seconds(moment_sec),
            "score": score,
            "hook_formula": hook_formula,
            "viral_score": viral_score,
            "title": clean_title,
        })
        log(f"🎯 Formula: '{hook_formula}' (Score: {viral_score}/100 - {viral_pack['hook_band']})", "VIRAL")
        log(f"📱 Mobile Title: '{clean_title}' (Packaging: {title_score}/100)")

        # Build ASS subtitles
        ass_path = os.path.join(cycle_work, "subtitles.ass")
        if engine_choice == "clips_kitty":
            try:
                from scripts.clips_kitty_engine import build_kitty_ass_file
                build_kitty_ass_file(ass_path, h_title, h_sub, words, caption_margin_v=280)
                log("Engine: Applied Clips Kitty kinetic bounce subtitle styling 🐱✨")
            except Exception as e_ck:
                log(f"Clips Kitty subtitle fallback: {e_ck}", "WARN")
                build_ass_file(ass_path, h_title, h_sub, words, caption_margin_v=280)
        else:
            build_ass_file(ass_path, h_title, h_sub, words, caption_margin_v=280)
        escaped_ass = ass_path.replace("\\", "/").replace(":", "\\:")

        # Build zero-distortion filter graph
        filter_complex, applied_layout = build_filter_complex(template_choice, slice_path, escaped_ass)
        log(f"Layout Applied: '{applied_layout}' (100% unstretched)")

        render_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", slice_path,
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-map", "0:a:0?",
            "-r", "30",
            "-c:v", "libx264", "-profile:v", "main", "-level", "4.1", "-preset", "fast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "128k",
            "-ar", "44100", "-ac", "2",
            "-shortest",
            out_mp4
        ]
        r_res = subprocess.run(render_cmd)
        if r_res.returncode == 0 and os.path.exists(out_mp4):
            # Thumbnail
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", "00:00:03", "-i", out_mp4, "-vframes", "1", "-q:v", "2", out_thumb
            ])

            meta = {
                "id": clip_id,
                "video_file": os.path.basename(out_mp4),
                "thumbnail_file": os.path.basename(out_thumb),
                "title": clean_title,
                "screen_title": h_title,
                "stream_timestamp": f"{format_seconds(moment_sec)} - {format_seconds(moment_sec + 30)}",
                "score": round(score, 2),
                "duration": 30,
                "layout_mode": applied_layout,
                "transcript": transcript_text,
                "created_at": datetime.now().isoformat(),
                "source_url": url,
                "youtube_url": None,
                "instagram_url": None,
                "instagram_post_id": None,
                "viral_score": viral_score,
                "hook_score": hook_score,
                "hook_formula": hook_formula,
                "title_score": title_score,
            }

            # Save engineered metadata so it can be re-uploaded anytime
            meta["description"] = viral_pack.get("description", "")
            meta["instagram_caption"] = viral_pack.get("instagram_caption", "")
            meta["tags"] = viral_pack.get("tags", [])

            # 5. AUTOPILOT UPLOAD TO YOUTUBE SHORTS & INSTAGRAM REELS
            if autopilot_on and not stop_requested:
                # 5a. YouTube Shorts Upload
                if upload_yt and not stop_requested:
                    log(f"🚀 AUTOPILOT [YouTube]: Uploading '{clean_title}' to YouTube Shorts...", "UPLOAD")
                    emit({"type": "progress", "cycle": active_cycle, "status": "YouTube: Uploading Short...", "pct": 0.86})
                    try:
                        client_secrets = youtube_uploader.find_client_secrets_file(ENGINE_DIR)
                        upload_result = youtube_uploader.upload_short_to_youtube(
                            video_path=out_mp4,
                            title=clean_title,
                            description=viral_pack["description"],
                            tags=viral_pack["tags"],
                            privacy_status=privacy_choice,
                            client_secrets_path=client_secrets,
                            progress_callback=lambda p, msg: emit({"type": "progress", "cycle": active_cycle, "status": f"YouTube: {msg}", "pct": 0.85 + p * 0.07}),
                        )
                        meta["youtube_url"] = upload_result.get("short_url")
                        meta["youtube_status"] = "Published"
                        log(f"🎉 YOUTUBE SUCCESS: {upload_result.get('short_url')}", "SUCCESS")
                        emit({"type": "youtube_uploaded", "url": upload_result.get("short_url"), "title": clean_title})
                    except Exception as e:
                        err_str = str(e)
                        log(f"YouTube Upload Error: {err_str}", "ERROR")
                        if "uploadLimitExceeded" in err_str:
                            log("⚠️ YOUTUBE NOTICE: Channel has hit YouTube's daily upload limit (uploadLimitExceeded). YouTube limits new channels to ~6-10 videos/24h. Saved locally.", "WARN")
                            meta["youtube_status"] = "Daily Upload Limit Reached"
                            emit({"type": "upload_limit_hit", "platform": "YouTube", "reason": "Daily limit reached (resets in 24h)"})
                        else:
                            meta["youtube_status"] = f"Failed: {err_str[:60]}"

                # 5b. Instagram Reels Upload via Meta Graph API
                if upload_insta and not stop_requested:
                    ig_log_target = f"@{resolved_handle} Reels" if resolved_handle else "Instagram Reels"
                    log(f"📸 AUTOPILOT [Instagram]: Uploading '{clean_title}' to {ig_log_target}...", "UPLOAD")
                    emit({"type": "progress", "cycle": active_cycle, "status": "Instagram: Uploading Reel...", "pct": 0.93})
                    try:
                        _, fallback_ig_caption, _ = _fallback_clip_metadata({"title": clean_title}, brand_handle=resolved_handle)
                        ig_caption = viral_pack.get("instagram_caption") or fallback_ig_caption
                        ig_res = instagram_uploader.upload_reel_to_instagram(
                            video_path=out_mp4,
                            caption=ig_caption,
                            progress_callback=lambda p, msg: emit({"type": "progress", "cycle": active_cycle, "status": f"Instagram: {msg}", "pct": 0.92 + p * 0.07}),
                        )
                        if ig_res.get("success"):
                            meta["instagram_url"] = ig_res.get("url")
                            meta["instagram_post_id"] = ig_res.get("post_id")
                            meta["instagram_status"] = "Published"
                            log(f"🎉 INSTAGRAM REEL LIVE: {ig_res.get('url')}", "SUCCESS")
                            emit({"type": "instagram_uploaded", "url": ig_res.get("url"), "post_id": ig_res.get("post_id"), "title": clean_title})
                        else:
                            err_msg = str(ig_res.get("error", ""))
                            log(f"Instagram Upload Error: {err_msg}", "ERROR")
                            if "5258005" in err_msg or "API access blocked" in err_msg:
                                log("⚠️ INSTAGRAM NOTICE: Meta App is in Development Mode and hit Meta's daily API limit (subcode 5258005). Saved locally.", "WARN")
                                meta["instagram_status"] = "Meta Dev Mode Limit Reached"
                                emit({"type": "upload_limit_hit", "platform": "Instagram", "reason": "Meta Dev Mode limit reached (subcode 5258005)"})
                            else:
                                meta["instagram_status"] = f"Failed: {err_msg[:60]}"
                    except Exception as e:
                        err_str = str(e)
                        log(f"Instagram Upload Error: {err_str}", "ERROR")
                        if "5258005" in err_str or "API access blocked" in err_str:
                            log("⚠️ INSTAGRAM NOTICE: Meta App is in Development Mode and hit Meta's daily API limit (subcode 5258005). Saved locally.", "WARN")
                            meta["instagram_status"] = "Meta Dev Mode Limit Reached"
                            emit({"type": "upload_limit_hit", "platform": "Instagram", "reason": "Meta Dev Mode limit reached (subcode 5258005)"})
                        else:
                            meta["instagram_status"] = f"Failed: {err_str[:60]}"

            with open(out_json, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2)

            session_clips_count += 1
            meta["_json_path"] = out_json
            meta["_mp4_path"] = out_mp4
            meta["_thumb_path"] = out_thumb

            emit({"type": "clip_ready", "clip": meta})
            log(f"✨ SAVED: '{os.path.basename(out_mp4)}' in outputs!", "SUCCESS")
        else:
            log(f"Render failed with code {r_res.returncode}.", "ERROR")

        current_scan_pointer += window_size

        if max_cycles > 0 and active_cycle >= max_cycles:
            log(f"🏁 Reached target cycle limit ({max_cycles}). Ending loop.", "SUCCESS")
            break

        # Cooldown timer
        if cooldown_sec > 0 and not stop_requested:
            mins = int(cooldown_sec // 60)
            log(f"⏳ Cooldown: Waiting {mins}m before next cycle to maintain natural upload velocity...", "COOLDOWN")
            for remaining in range(int(cooldown_sec), 0, -1):
                if stop_requested:
                    break
                if remaining % 5 == 0 or remaining <= 5:
                    emit({"type": "cooldown", "remaining": remaining, "total": int(cooldown_sec)})
                time.sleep(1)

    emit({"type": "bot_stopped"})
    log("🛑 Continuous Bot Stopped.", "STOP")


# -------------------------------------------------------------
# STDIN LISTENER THREAD
# -------------------------------------------------------------

def stdin_listener():
    global stop_requested
    for line in sys.stdin:
        cmd = line.strip().lower()
        if cmd in ("stop", "quit", "exit"):
            stop_requested = True
            log("Stop signal received from UI.", "STOP")
            break


def main():
    parser = argparse.ArgumentParser(description="Headless Stream Clipper Engine")
    parser.add_argument("--action", default="loop", choices=["loop", "inspect", "check_auth", "check_insta", "connect_youtube", "refresh_tokens", "list_clips", "search_topic", "auto_topic", "upload_clip"])
    parser.add_argument("--url", default="")
    parser.add_argument("--topic", default="")
    parser.add_argument("--clip-id", default="")
    parser.add_argument("--target", default="both", choices=["both", "yt", "insta"])
    parser.add_argument("--window", type=float, default=600.0)
    parser.add_argument("--start", default="00:00:00")
    parser.add_argument("--template", default="Auto Smart (Facecam Split or Cinematic Blur)")
    parser.add_argument("--autopilot", action="store_true")
    parser.add_argument("--headless", action="store_true", default=False)
    parser.add_argument("--privacy", default="unlisted", choices=["public", "unlisted", "private"])
    parser.add_argument("--cooldown", type=float, default=0.0)
    parser.add_argument("--max-cycles", type=int, default=0)
    parser.add_argument("--engine", default="native", choices=["native", "clips_kitty", "whisper_energy"])
    parser.add_argument("--brand-handle", default="")
    parser.add_argument("--no-yt", dest="upload_yt", action="store_false", default=True)
    parser.add_argument("--insta", dest="upload_insta", action="store_true", default=False)

    args, _ = parser.parse_known_args()

    if args.brand_handle and args.brand_handle.strip():
        os.environ["BOT_BRAND_HANDLE"] = bot_config.normalize_handle(args.brand_handle)

    if args.action == "inspect":
        do_inspect(args.url)
    elif args.action == "check_auth":
        do_check_auth()
    elif args.action == "check_insta":
        do_check_insta()
    elif args.action == "connect_youtube":
        do_connect_youtube()
    elif args.action == "refresh_tokens":
        do_refresh_tokens()
    elif args.action == "list_clips":
        do_list_clips()
    elif args.action == "upload_clip":
        if not args.clip_id:
            emit({"type": "error", "message": "Missing required --clip-id for upload_clip."})
            sys.exit(1)
        do_upload_clip(args.clip_id, args.target, brand_handle=args.brand_handle)
    elif args.action == "search_topic":
        if not args.topic:
            emit({"type": "error", "message": "Missing required --topic for search_topic."})
            sys.exit(1)
        do_search_topic(args.topic)
    elif args.action == "auto_topic":
        if not args.topic:
            emit({"type": "error", "message": "Missing required --topic for auto_topic mode."})
            sys.exit(1)
        t = threading.Thread(target=stdin_listener, daemon=True)
        t.start()
        run_auto_topic(
            topic=args.topic,
            window_size=args.window,
            template_choice=args.template,
            autopilot_on=args.autopilot,
            privacy_choice=args.privacy,
            cooldown_sec=args.cooldown,
            upload_yt=args.upload_yt,
            upload_insta=args.upload_insta,
            max_cycles=args.max_cycles,
            engine_choice=args.engine,
            brand_handle=args.brand_handle,
        )
    elif args.action == "loop":
        if not args.url:
            emit({"type": "error", "message": "Missing required --url for loop mode."})
            sys.exit(1)
        t = threading.Thread(target=stdin_listener, daemon=True)
        t.start()
        start_sec = parse_time_str(args.start)
        run_loop(
            url=args.url,
            window_size=args.window,
            start_sec=start_sec,
            template_choice=args.template,
            autopilot_on=args.autopilot,
            privacy_choice=args.privacy,
            cooldown_sec=args.cooldown,
            upload_yt=args.upload_yt,
            upload_insta=args.upload_insta,
            max_cycles=args.max_cycles,
            engine_choice=args.engine,
            brand_handle=args.brand_handle,
        )


if __name__ == "__main__":
    main()
