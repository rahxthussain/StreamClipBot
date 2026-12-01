"""Backend processing engine for GTA-Auto-Clipper GUI.

Encapsulates video downloading, frame inspection, speech analysis,
highlight scoring, FFmpeg vertical rendering, and clip management.
"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

# Import core helpers from clip.py
import clip
from clip import (
    FACE_MODEL,
    HERE,
    OUTPUT_DIR,
    TEST_OUT,
    WORK,
    WordTimings,
    build_video_filter,
    caption_margin_for_video,
    cut,
    detect_smart_frame,
    load_audio,
    media_duration,
    pick_moments,
    reaction_score,
    rms_series,
    source_identity,
    whisper_words,
    ytdlp_cmd,
)

CONFIG_FILE = os.path.join(HERE, "config.json")

DEFAULT_CONFIG = {
    "api_keys": {
        "youtube_api_key": "",
        "openai_api_key": "",
        "gemini_api_key": "",
        "twitch_username": "",
        "twitch_token": "",
        "zernio_api_key": "",
    },
    "directories": {
        "output_dir": OUTPUT_DIR,
        "work_dir": WORK,
    },
    "engine": {
        "whisper_model": "base",
        "device": "cpu",
        "default_clip_len": 30,
        "default_lead_in": 6,
        "default_top_n": 3,
        "default_min_score": 2.0,
        "default_layout": "fill",
    },
}


def load_config() -> Dict:
    """Load settings from config.json or return default configuration."""
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            # Merge with default config to ensure all keys exist
            merged = DEFAULT_CONFIG.copy()
            for sec, vals in saved.items():
                if sec in merged and isinstance(vals, dict):
                    merged[sec] = {**merged[sec], **vals}
                else:
                    merged[sec] = vals
            return merged
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg: Dict) -> None:
    """Save settings dictionary to config.json and inject API keys into os.environ."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    apply_config(cfg)


def apply_config(cfg: Optional[Dict] = None) -> None:
    """Inject configured API keys into os.environ and configure working directories."""
    if cfg is None:
        cfg = load_config()

    api_keys = cfg.get("api_keys", {})
    if api_keys.get("youtube_api_key"):
        os.environ["YOUTUBE_API_KEY"] = api_keys["youtube_api_key"].strip()
    if api_keys.get("openai_api_key"):
        os.environ["OPENAI_API_KEY"] = api_keys["openai_api_key"].strip()
    if api_keys.get("gemini_api_key"):
        os.environ["GEMINI_API_KEY"] = api_keys["gemini_api_key"].strip()
    if api_keys.get("twitch_username"):
        os.environ["TWITCH_CHAT_USERNAME"] = api_keys["twitch_username"].strip()
    if api_keys.get("twitch_token"):
        os.environ["TWITCH_CHAT_TOKEN"] = api_keys["twitch_token"].strip()
    if api_keys.get("zernio_api_key"):
        os.environ["ZERNIO_API_KEY"] = api_keys["zernio_api_key"].strip()

    # Update global output/work directories if configured
    dirs = cfg.get("directories", {})
    if dirs.get("output_dir"):
        clip.OUTPUT_DIR = os.path.abspath(dirs["output_dir"])
    if dirs.get("work_dir"):
        clip.WORK = os.path.abspath(dirs["work_dir"])


def clean_temp_work_files(work_dir: Optional[str] = None) -> int:
    """Purge temporary segmented .ts chunks and part files from work directory."""
    wdir = work_dir or clip.WORK
    if not os.path.isdir(wdir):
        return 0
    removed = 0
    for pat in ("chunk_*.ts", "*.part", "sample_*.jpg", "source_*", "achunk_*.wav", "achunk_*.m4a", "audio_*", "debug_slice*", "test_render*"):
        for f in glob.glob(os.path.join(wdir, pat)):
            try:
                if os.path.isfile(f):
                    os.remove(f)
                    removed += 1
            except Exception:
                pass
        for sub in glob.glob(os.path.join(wdir, "*job_*")):
            try:
                shutil.rmtree(sub, ignore_errors=True)
                removed += 1
            except Exception:
                pass
    return removed


def generate_ai_metadata(transcript: str, streamer: str = "Creator", stream_title: str = "GTA Gameplay") -> Dict:
    """Generate viral short title, description, and hashtags using configured AI key or rule fallback."""
    cfg = load_config()
    gemini_key = cfg.get("api_keys", {}).get("gemini_api_key", "").strip() or os.environ.get("GEMINI_API_KEY", "")
    openai_key = cfg.get("api_keys", {}).get("openai_api_key", "").strip() or os.environ.get("OPENAI_API_KEY", "")

    # Fallback default metadata
    clean_text = transcript.strip().replace('"', "'")
    fallback = {
        "title": f"GTA - {clean_text[:40]}!" if clean_text else f"{stream_title[:35]} Highlights!",
        "description": f"Insane moment from {streamer}'s stream playing GTA! Subscribe for more clips.",
        "instagram_caption": f"Wait till the end... 💀 #{streamer} #GTA",
        "hashtags": ["#GTA", "#GTAV", "#Gaming", "#Shorts", "#Viral", "#Gameplay"],
    }

    if gemini_key:
        try:
            import urllib.request
            prompt = (
                f"You are a viral YouTube Shorts editor for GTA gameplay.\n"
                f"Creator: {streamer}, Video: {stream_title}\n"
                f"Transcript: \"{transcript}\"\n"
                f"Generate JSON with keys:\n"
                f"- 'title': punchy viral title under 50 characters with emoji\n"
                f"- 'description': 1-sentence engaging description\n"
                f"- 'instagram_caption': hype caption with emojis\n"
                f"- 'hashtags': array of 6 hashtags\n"
                f"Respond with JSON only, no markdown ticks."
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}"
            payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                # Clean markdown backticks if any
                text = re.sub(r"^```(?:json)?\s*", "", text)
                text = re.sub(r"\s*```$", "", text)
                parsed = json.loads(text)
                return {**fallback, **parsed}
        except Exception:
            pass

    if openai_key:
        try:
            import urllib.request
            prompt = (
                f"You are a viral YouTube Shorts editor for GTA gameplay.\n"
                f"Creator: {streamer}, Video: {stream_title}\n"
                f"Transcript: \"{transcript}\"\n"
                f"Generate JSON with keys: 'title' (under 50 chars with emoji), 'description', 'instagram_caption', 'hashtags' (array of strings).\n"
                f"Respond with valid JSON only."
            )
            url = "https://api.openai.com/v1/chat/completions"
            payload = json.dumps({
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
            }).encode("utf-8")
            req = urllib.request.Request(
                url, data=payload, headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"}
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = data["choices"][0]["message"]["content"].strip()
                parsed = json.loads(text)
                return {**fallback, **parsed}
        except Exception:
            pass

    return fallback


# Apply config on module load
apply_config()


class ClipperCallbacks:
    """Interface for GUI updates from the processing thread."""

    def __init__(
        self,
        on_log: Optional[Callable[[str, str], None]] = None,
        on_status: Optional[Callable[[str, int, int], None]] = None,
        on_progress: Optional[Callable[[float], None]] = None,
        on_clip_done: Optional[Callable[[Dict], None]] = None,
        is_cancelled: Optional[Callable[[], bool]] = None,
    ):
        self._on_log = on_log
        self._on_status = on_status
        self._on_progress = on_progress
        self._on_clip_done = on_clip_done
        self._is_cancelled = is_cancelled

    def log(self, text: str, level: str = "info"):
        if self._on_log:
            self._on_log(text, level)

    def status(self, text: str, step: int = 1, total_steps: int = 5):
        if self._on_status:
            self._on_status(text, step, total_steps)

    def progress(self, fraction: float):
        if self._on_progress:
            self._on_progress(max(0.0, min(1.0, float(fraction))))

    def clip_done(self, clip_info: Dict):
        if self._on_clip_done:
            self._on_clip_done(clip_info)

    def is_cancelled(self) -> bool:
        if self._is_cancelled:
            return bool(self._is_cancelled())
        return False


def format_seconds(seconds: float) -> str:
    """Format seconds into HH:MM:SS or MM:SS."""
    s = int(seconds)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def fetch_video_metadata(url: str) -> Dict:
    """Retrieve metadata for a YouTube URL using yt-dlp."""
    cmd = ytdlp_cmd("--dump-single-json", "--no-download", "--no-warnings", url)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        err = res.stderr.strip() or res.stdout.strip()
        raise RuntimeError(f"yt-dlp could not inspect URL: {err[-300:]}")
    data = json.loads(res.stdout)
    duration = float(data.get("duration") or 0.0)
    return {
        "id": data.get("id", ""),
        "title": data.get("title", "Untitled Video"),
        "channel": data.get("uploader") or data.get("channel") or "Unknown Channel",
        "channel_id": data.get("channel_id"),
        "duration": duration,
        "duration_str": format_seconds(duration),
        "thumbnail": data.get("thumbnail"),
        "is_live": bool(data.get("is_live")),
        "webpage_url": data.get("webpage_url", url),
        "description": data.get("description", "")[:200],
    }


def sample_frames(
    source_url_or_path: str,
    duration: float,
    sample_count: int = 3,
    out_dir: str = WORK,
    is_url: bool = False,
) -> List[str]:
    """Sample video frames across duration to inspect and verify GTA gameplay."""
    os.makedirs(out_dir, exist_ok=True)
    frame_paths = []

    if is_url:
        # Get direct stream link for rapid sampling without full download
        cmd = ytdlp_cmd("-g", "--no-warnings", "-f", "bv[height<=720]/b[height<=720]/b", source_url_or_path)
        res = subprocess.run(cmd, capture_output=True, text=True)
        lines = [line.strip() for line in res.stdout.splitlines() if line.startswith("http")]
        if not lines:
            raise RuntimeError(f"Failed to resolve video stream for sampling: {res.stderr[-200:]}")
        input_target = lines[0]
    else:
        input_target = os.path.abspath(source_url_or_path)

    # Determine timestamps (e.g. 15%, 50%, 80%)
    if duration <= 10:
        timestamps = [max(1.0, duration / 2)]
    else:
        fractions = [0.15, 0.50, 0.80] if sample_count == 3 else np.linspace(0.1, 0.9, sample_count)
        timestamps = [max(1.0, duration * f) for f in fractions]

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for i, t in enumerate(timestamps):
        out_jpg = os.path.join(out_dir, f"sample_{stamp}_{i + 1}.jpg")
        ff_cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            f"{t:.2f}",
            "-i",
            input_target,
            "-frames:v",
            "1",
            "-q:v",
            "2",
            out_jpg,
        ]
        subprocess.run(ff_cmd, capture_output=True)
        if os.path.isfile(out_jpg) and os.path.getsize(out_jpg) > 1000:
            frame_paths.append(out_jpg)

    return frame_paths


def download_youtube_video(
    url: str,
    out_dir: str = WORK,
    callbacks: Optional[ClipperCallbacks] = None,
) -> Tuple[str, Optional[Dict]]:
    """Download up to 1080p YouTube video with progress tracking."""
    os.makedirs(out_dir, exist_ok=True)
    out_template = os.path.join(out_dir, "source_%(id)s.%(ext)s")

    cmd = ytdlp_cmd(
        "-f",
        "bv[height<=1080]+ba/b[height<=1080]/b",
        "--write-info-json",
        "--newline",
        "--no-playlist",
        "-o",
        out_template,
        url,
    )

    if callbacks:
        callbacks.log(f"Starting download: {url}", "info")
        callbacks.status("Downloading video...", 2, 5)

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    downloaded_file = None
    info_json_path = None

    try:
        pct_regex = re.compile(r"\[download\]\s+(\d+\.?\d*)%")
        dest_regex = re.compile(r"\[(?:download|Merger)\]\s+Destination:\s+(.+)$")
        merge_regex = re.compile(r"\[Merger\]\s+Merging formats into\s+\"(.+)\"")

        for line in iter(proc.stdout.readline, ""):
            line_str = line.strip()
            if not line_str:
                continue

            if callbacks and callbacks.is_cancelled():
                proc.terminate()
                proc.wait()
                if callbacks:
                    callbacks.log("Download cancelled by user.", "warning")
                raise InterruptedError("Download cancelled.")

            m_pct = pct_regex.search(line_str)
            if m_pct and callbacks:
                pct = float(m_pct.group(1))
                callbacks.progress(pct / 100.0)
                callbacks.status(f"Downloading: {pct:.1f}%", 2, 5)

            m_dest = dest_regex.search(line_str) or merge_regex.search(line_str)
            if m_dest:
                cand = m_dest.group(1).strip()
                if cand.endswith((".mp4", ".mkv", ".webm")):
                    downloaded_file = os.path.abspath(cand)

        proc.wait()
    except Exception:
        proc.kill()
        raise

    if proc.returncode != 0:
        raise RuntimeError("yt-dlp download failed.")

    # Locate downloaded file if not caught by regex
    if not downloaded_file or not os.path.isfile(downloaded_file):
        candidates = glob.glob(os.path.join(out_dir, "source_*.*"))
        video_cands = [f for f in candidates if f.endswith((".mp4", ".mkv", ".webm"))]
        if video_cands:
            video_cands.sort(key=os.path.getmtime, reverse=True)
            downloaded_file = os.path.abspath(video_cands[0])

    if not downloaded_file or not os.path.isfile(downloaded_file):
        raise FileNotFoundError("Could not find downloaded video file in work directory.")

    # Locate info JSON
    base_no_ext = os.path.splitext(downloaded_file)[0]
    possible_json = base_no_ext + ".info.json"
    info = None
    if os.path.isfile(possible_json):
        try:
            with open(possible_json, "r", encoding="utf-8") as jf:
                info = json.load(jf)
        except Exception:
            pass

    if callbacks:
        callbacks.progress(1.0)
        callbacks.log(f"Download complete: {os.path.basename(downloaded_file)}", "success")

    return downloaded_file, info


def download_youtube_audio(
    url: str,
    out_dir: str = WORK,
    scan_start_sec: float = 0.0,
    scan_duration_sec: float = 0.0,
    callbacks: Optional[ClipperCallbacks] = None,
) -> Tuple[str, Optional[Dict]]:
    """Download ONLY lightweight audio stream from YouTube for rapid highlight detection."""
    os.makedirs(out_dir, exist_ok=True)
    out_template = os.path.join(out_dir, "audio_%(id)s.%(ext)s")

    args = [
        "-f",
        "ba/b[height<=360]/b",
        "--write-info-json",
        "--newline",
        "--no-playlist",
    ]

    if scan_duration_sec > 0:
        start_str = format_seconds(scan_start_sec)
        end_str = format_seconds(scan_start_sec + scan_duration_sec)
        args += ["--download-sections", f"*{start_str}-{end_str}"]
        if callbacks:
            callbacks.log(f"Audio scan window: {start_str} to {end_str}", "info")

    args += ["-o", out_template, url]
    cmd = ytdlp_cmd(*args)

    if callbacks:
        callbacks.log(f"Downloading lightweight audio track only (skipping multi-gigabyte video download)...", "info")
        callbacks.status("Fetching audio track...", 2, 5)

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    downloaded_file = None

    try:
        pct_regex = re.compile(r"\[download\]\s+(\d+\.?\d*)%")
        dest_regex = re.compile(r"\[(?:download|ExtractAudio)\]\s+Destination:\s+(.+)$")

        for line in iter(proc.stdout.readline, ""):
            line_str = line.strip()
            if not line_str:
                continue

            if callbacks and callbacks.is_cancelled():
                proc.terminate()
                proc.wait()
                raise InterruptedError("Cancelled by user.")

            m_pct = pct_regex.search(line_str)
            if m_pct and callbacks:
                pct = float(m_pct.group(1))
                callbacks.progress(pct / 100.0)
                callbacks.status(f"Downloading Audio: {pct:.1f}%", 2, 5)

            m_dest = dest_regex.search(line_str)
            if m_dest:
                cand = m_dest.group(1).strip()
                if cand.endswith((".m4a", ".opus", ".mp3", ".webm", ".mp4")):
                    downloaded_file = os.path.abspath(cand)

        proc.wait()
    except Exception:
        proc.kill()
        raise

    if proc.returncode != 0:
        raise RuntimeError("Failed to download YouTube audio stream.")

    if not downloaded_file or not os.path.isfile(downloaded_file):
        candidates = glob.glob(os.path.join(out_dir, "audio_*.*"))
        audio_cands = [f for f in candidates if f.endswith((".m4a", ".opus", ".mp3", ".webm", ".mp4"))]
        if audio_cands:
            audio_cands.sort(key=os.path.getmtime, reverse=True)
            downloaded_file = os.path.abspath(audio_cands[0])

    if not downloaded_file or not os.path.isfile(downloaded_file):
        raise FileNotFoundError("Could not locate downloaded audio file.")

    base_no_ext = os.path.splitext(downloaded_file)[0]
    possible_json = base_no_ext + ".info.json"
    info = None
    if os.path.isfile(possible_json):
        try:
            with open(possible_json, "r", encoding="utf-8") as jf:
                info = json.load(jf)
        except Exception:
            pass

    if callbacks:
        callbacks.progress(1.0)
        size_mb = os.path.getsize(downloaded_file) / (1024 * 1024)
        callbacks.log(f"Audio download ready: {os.path.basename(downloaded_file)} ({size_mb:.1f} MB)", "success")

    return downloaded_file, info


def download_video_section(
    url: str,
    start_sec: float,
    duration_sec: float,
    out_file: str,
    callbacks: Optional[ClipperCallbacks] = None,
) -> str:
    """Download ONLY a 30s video slice directly from YouTube via --download-sections."""
    out_dir = os.path.dirname(out_file)
    os.makedirs(out_dir, exist_ok=True)

    start_str = format_seconds(max(0.0, start_sec))
    end_str = format_seconds(start_sec + duration_sec)
    # yt-dlp section syntax: *start-end (no trailing asterisk)
    section_arg = f"*{start_str}-{end_str}"

    cmd = ytdlp_cmd(
        "-f",
        "bv*[height<=1080]+ba/b[height<=1080]/b",
        "--merge-output-format",
        "mp4",
        "--download-sections",
        section_arg,
        "--force-overwrites",
        "--no-playlist",
        "-o",
        out_file,
        url,
    )

    if callbacks:
        callbacks.log(f"Downloading 1080p video clip slice: {start_str} to {end_str}...", "info")

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    pct_regex = re.compile(r"\[download\]\s+(\d+\.?\d*)%")
    output_lines = []

    try:
        for line in iter(proc.stdout.readline, ""):
            line_str = line.strip()
            if not line_str:
                continue
            output_lines.append(line_str)
            if len(output_lines) > 200:
                output_lines.pop(0)

            if callbacks and callbacks.is_cancelled():
                proc.terminate()
                proc.wait()
                raise InterruptedError("Cancelled by user.")

            m = pct_regex.search(line_str)
            if m and callbacks:
                try:
                    pct = float(m.group(1))
                    callbacks.status(f"Downloading clip slice: {pct:.1f}%", 3, 5)
                except Exception:
                    pass

        proc.wait(timeout=300)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise TimeoutError(f"Slice download timed out for {start_str} to {end_str}")
    except Exception:
        proc.kill()
        raise

    # Resolve output file (check target and extensions)
    if os.path.isfile(out_file) and os.path.getsize(out_file) > 10000:
        return os.path.abspath(out_file)

    base_no_ext = os.path.splitext(out_file)[0]
    cands = glob.glob(f"{base_no_ext}.*")
    for c in cands:
        if os.path.isfile(c) and os.path.getsize(c) > 10000:
            return os.path.abspath(c)

    if proc.returncode != 0:
        err_tail = "\n".join(output_lines[-10:])
        raise RuntimeError(f"yt-dlp failed (code {proc.returncode}):\n{err_tail}")

    raise FileNotFoundError(f"Section download produced no file for {out_file}")


def generate_clip_thumbnail(video_path: str, out_jpg: str, seek_sec: float = 1.0) -> Optional[str]:
    """Extract a frame from a clip to serve as a thumbnail."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        f"{seek_sec:.2f}",
        "-i",
        video_path,
        "-frames:v",
        "1",
        "-q:v",
        "2",
        out_jpg,
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode == 0 and os.path.isfile(out_jpg) and os.path.getsize(out_jpg) > 0:
        return out_jpg
    return None


def run_clip_only_youtube_pipeline(
    url: str,
    meta_info: Optional[Dict] = None,
    clip_len: int = 30,
    lead_in: int = 6,
    top_n: int = 3,
    min_score: float = 2.0,
    layout: str = "fill",
    moment_source: str = "audio",
    scan_start_sec: float = 0.0,
    scan_duration_sec: float = 0.0,
    out_dir: str = OUTPUT_DIR,
    callbacks: Optional[ClipperCallbacks] = None,
) -> List[Dict]:
    """Smart pipeline: downloads ONLY audio first, scores highlight moments,
    then downloads ONLY the specific 30s video slices for those moments!"""
    os.makedirs(out_dir, exist_ok=True)
    session_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    wdir = os.path.join(WORK, f"smart_job_{session_id}")
    os.makedirs(wdir, exist_ok=True)

    info = meta_info or {}
    streamer_name = info.get("uploader") or info.get("channel") or "YouTube Streamer"
    stream_title = info.get("title") or "GTA Stream"

    if callbacks:
        callbacks.log("⚡ Clip-Only Smart Mode: Extracting lightweight audio track first (no full video download)...", "info")
        callbacks.status("Fetching audio track...", 1, 5)

    # 1. Download audio only
    audio_file, dl_info = download_youtube_audio(
        url,
        out_dir=wdir,
        scan_start_sec=scan_start_sec,
        scan_duration_sec=scan_duration_sec,
        callbacks=callbacks,
    )
    if dl_info:
        info = {**info, **dl_info}
        streamer_name = info.get("uploader") or info.get("channel") or streamer_name
        stream_title = info.get("title") or stream_title

    if callbacks and callbacks.is_cancelled():
        shutil.rmtree(wdir, ignore_errors=True)
        raise InterruptedError("Cancelled by user.")

    # 2. Segment audio into 16kHz mono WAV chunks (handles Opus, AAC, WebM, MP4 seamlessly)
    if callbacks:
        callbacks.status("Segmenting audio into speech & reaction analysis chunks...", 2, 5)
        callbacks.log("Splitting audio into 16kHz mono segments for rapid analysis...", "info")

    chunk_size = 180
    chunk_pat = os.path.join(wdir, "achunk_%05d.wav")
    seg_cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", audio_file, "-vn", "-ac", "1", "-ar", "16000",
        "-f", "segment", "-segment_time", str(chunk_size),
        "-reset_timestamps", "1", chunk_pat,
    ]
    subprocess.run(seg_cmd, capture_output=True)
    chunks = sorted(glob.glob(os.path.join(wdir, "achunk_*.wav")))
    if not chunks:
        # Fallback convert single audio file to 16kHz WAV
        single_wav = os.path.join(wdir, "single_16k.wav")
        conv_cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", audio_file, "-vn", "-ac", "1", "-ar", "16000", single_wav]
        subprocess.run(conv_cmd, capture_output=True)
        if os.path.isfile(single_wav):
            chunks = [single_wav]
        else:
            chunks = [audio_file]

    total_chunks = len(chunks)
    if callbacks:
        callbacks.log(f"Audio ready: {total_chunks} segment(s) across timeline.", "info")

    # If stream is long (> 10 chunks / 30 mins), pre-screen peak loudness spikes in seconds
    chunks_to_analyze = []
    if total_chunks > 10:
        if callbacks:
            callbacks.status("Scanning audio timeline for volume spikes & scream peaks...", 2, 5)
            callbacks.log(f"Pre-screening {total_chunks} audio segments for peak energy spikes...", "info")

        chunk_spikes = []
        for idx, c_path in enumerate(chunks):
            if callbacks and callbacks.is_cancelled():
                shutil.rmtree(wdir, ignore_errors=True)
                raise InterruptedError("Cancelled by user.")
            try:
                audio = load_audio(c_path)
                if len(audio) < 16000:
                    continue
                db = rms_series(audio)
                med = np.median(db)
                mad = np.median(np.abs(db - med)) + 1.0
                spike = (db - med) / mad
                chunk_spikes.append((float(np.max(spike)), c_path, idx))
            except Exception:
                continue

        chunk_spikes.sort(key=lambda x: x[0], reverse=True)
        # Select top chunks (at least top_n * 3, up to 15 chunks)
        num_to_pick = min(len(chunk_spikes), max(10, top_n * 3))
        chunks_to_analyze = chunk_spikes[:num_to_pick]
        if callbacks:
            callbacks.log(f"Selected top {len(chunks_to_analyze)} most energetic stream segments for Whisper transcription.", "info")
    else:
        for idx, c_path in enumerate(chunks):
            chunks_to_analyze.append((0.0, c_path, idx))

    all_candidate_moments = []
    chunk_words_map = {}

    for rank, (spike_peak, c_path, idx) in enumerate(chunks_to_analyze):
        if callbacks and callbacks.is_cancelled():
            shutil.rmtree(wdir, ignore_errors=True)
            raise InterruptedError("Cancelled by user.")

        c_offset = idx * chunk_size if total_chunks > 1 else 0.0
        time_offset_str = format_seconds(scan_start_sec + c_offset)
        if callbacks:
            progress_frac = 0.25 + (rank / len(chunks_to_analyze)) * 0.35
            callbacks.progress(progress_frac)
            callbacks.status(f"Transcribing segment {rank + 1}/{len(chunks_to_analyze)} ({time_offset_str})...", 2, 5)

        moments, words = pick_moments(
            c_path,
            clip_len,
            top=top_n + 2,
            min_score=min_score,
            lead_in=lead_in,
            chat_messages=None,
            moment_source=moment_source,
        )
        chunk_words_map[c_path] = words

        for score, start_in_c in moments:
            all_candidate_moments.append({
                "score": score,
                "chunk_path": c_path,
                "start_in_chunk": start_in_c,
                "global_start": scan_start_sec + c_offset + start_in_c,
            })

    if not all_candidate_moments:
        if callbacks:
            callbacks.log(f"No highlights met score {min_score}. Lowering threshold to 0.0 to capture best moments...", "warning")
        for rank, (spike_peak, c_path, idx) in enumerate(chunks_to_analyze):
            c_offset = idx * chunk_size if total_chunks > 1 else 0.0
            moments, words = pick_moments(
                c_path, clip_len, top=top_n, min_score=0.0, lead_in=lead_in,
                chat_messages=None, moment_source=moment_source,
            )
            chunk_words_map[c_path] = words
            for score, start_in_c in moments:
                all_candidate_moments.append({
                    "score": score,
                    "chunk_path": c_path,
                    "start_in_chunk": start_in_c,
                    "global_start": scan_start_sec + c_offset + start_in_c,
                })
            if all_candidate_moments:
                break

    # 3. Sort & select top N non-overlapping moments
    all_candidate_moments.sort(key=lambda m: m["score"], reverse=True)
    selected_moments = []
    for cand in all_candidate_moments:
        if len(selected_moments) >= top_n:
            break
        if any(abs(cand["global_start"] - s["global_start"]) < clip_len for s in selected_moments):
            continue
        selected_moments.append(cand)

    if callbacks:
        callbacks.log(f"Identified {len(selected_moments)} viral moment(s). Now downloading ONLY those video slices...", "success")
        callbacks.status("Downloading video slices & rendering...", 3, 5)

    # 4. Download ONLY the specific video slices and render 9:16 shorts
    generated_clips = []
    for c_idx, moment in enumerate(selected_moments):
        if callbacks and callbacks.is_cancelled():
            shutil.rmtree(wdir, ignore_errors=True)
            raise InterruptedError("Cancelled by user.")

        score = moment["score"]
        g_start = moment["global_start"]
        time_str = format_seconds(g_start)

        if callbacks:
            callbacks.log(f"Highlight #{c_idx + 1} at {time_str} (Score: {score:.1f}) — Downloading ~30s video slice...", "info")
            render_pct = 0.6 + ((c_idx + 1) / len(selected_moments)) * 0.35
            callbacks.progress(render_pct)

        slice_target = os.path.join(wdir, f"raw_slice_{c_idx + 1}.mp4")
        try:
            actual_slice = download_video_section(url, g_start, clip_len, slice_target, callbacks)
        except Exception as e:
            if callbacks:
                callbacks.log(f"Error downloading slice for moment at {time_str}: {e}", "error")
            continue

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        clip_name = f"gta-{stamp}-{c_idx + 1}"
        out_mp4 = os.path.join(out_dir, clip_name + ".mp4")
        out_json = os.path.join(out_dir, clip_name + ".json")
        out_thumb = os.path.join(out_dir, clip_name + "_thumb.jpg")

        crop_offset, source_roi = detect_smart_frame(actual_slice, 0.0, clip_len) if layout == "fill" else (0.5, None)
        smart_crop = (layout == "fill")
        pan_keys = None
        if smart_crop and source_roi is None:
            try:
                from player_track import track_player
                pan_keys = track_player(actual_slice, 0.0, clip_len)
            except Exception:
                pan_keys = None
            if pan_keys is None:
                crop_offset = 0.5

        caption_margin_v = caption_margin_for_video(actual_slice, crop=smart_crop, source_roi=None if smart_crop else source_roi)

        c_words = chunk_words_map.get(moment["chunk_path"], WordTimings())
        start_in_chunk = moment["start_in_chunk"]
        snippet_words = [
            (max(0.0, round(w[0] - start_in_chunk, 2)),
             max(0.0, round(w[1] - start_in_chunk, 2)),
             w[2])
            for w in c_words if start_in_chunk <= w[0] < start_in_chunk + clip_len
        ]
        aligned_timings = WordTimings(
            snippet_words,
            spoken_language=getattr(c_words, "spoken_language", "unknown"),
            caption_language=getattr(c_words, "caption_language", "English"),
        )

        success = cut(
            actual_slice,
            aligned_timings,
            0.0,
            clip_len,
            out_mp4,
            streamer_name,
            crop=smart_crop,
            crop_offset=crop_offset,
            source_roi=source_roi,
            caption_margin_v=caption_margin_v,
            layout=layout,
            pan_keys=pan_keys,
        )

        if os.path.isfile(actual_slice):
            try:
                os.remove(actual_slice)
            except Exception:
                pass
                pass

        if not success:
            if callbacks:
                callbacks.log(f"FFmpeg render failed for {clip_name}", "error")
            continue

        clip_text = " ".join(w[2] for w in snippet_words)
        generate_clip_thumbnail(out_mp4, out_thumb, seek_sec=min(2.0, clip_len / 2))

        meta_dict = {
            "video": clip_name + ".mp4",
            "thumbnail": os.path.basename(out_thumb) if os.path.isfile(out_thumb) else None,
            "channel": "gta",
            "source_url": url,
            "streamer": streamer_name,
            "stream_title": stream_title,
            "timestamp_in_stream": time_str,
            "score": score,
            "duration": clip_len,
            "transcript": clip_text,
            "spoken_language": getattr(aligned_timings, "spoken_language", "unknown"),
            "caption_language": getattr(aligned_timings, "caption_language", "English"),
            "framing": "fill-9x16" if smart_crop else "fit-9x16",
            "gameplay_confirmed": True,
            "selection_signals": ["audio", "speech"],
            "created_at": datetime.now().isoformat(),
            "test": False,
        }

        with open(out_json, "w", encoding="utf-8") as jf:
            json.dump(meta_dict, jf, indent=2, ensure_ascii=False)

        clip_record = {
            "name": clip_name,
            "mp4_path": out_mp4,
            "json_path": out_json,
            "thumb_path": out_thumb if os.path.isfile(out_thumb) else None,
            "score": score,
            "duration": clip_len,
            "transcript": clip_text,
            "title": stream_title,
            "channel": streamer_name,
        }
        generated_clips.append(clip_record)

        if callbacks:
            callbacks.clip_done(clip_record)
            callbacks.log(f"Generated {clip_name}.mp4 (Moment at {time_str}, Score: {score:.1f})", "success")

    shutil.rmtree(wdir, ignore_errors=True)

    if callbacks:
        callbacks.progress(1.0)
        callbacks.status(f"Finished! {len(generated_clips)} short(s) created.", 5, 5)
        callbacks.log(f"Clip-Only processing complete. {len(generated_clips)} clip(s) saved without downloading the full video!", "success")

    return generated_clips


def run_clipping_pipeline(
    input_file: str,
    meta_info: Optional[Dict] = None,
    clip_len: int = 30,
    lead_in: int = 6,
    top_n: int = 3,
    min_score: float = 2.0,
    layout: str = "fill",
    moment_source: str = "audio",
    out_dir: str = OUTPUT_DIR,
    callbacks: Optional[ClipperCallbacks] = None,
) -> List[Dict]:
    """Execute the full audio analysis, scoring, and 9:16 rendering pipeline."""
    input_file = os.path.abspath(input_file)
    if not os.path.isfile(input_file):
        raise FileNotFoundError(f"Input file not found: {input_file}")

    os.makedirs(out_dir, exist_ok=True)
    total_duration = media_duration(input_file)
    if total_duration < clip_len:
        raise ValueError(f"Video duration ({total_duration:.1f}s) is shorter than clip length ({clip_len}s).")

    info = meta_info or {}
    streamer_name = info.get("uploader") or info.get("channel") or "local source"
    stream_title = info.get("title") or os.path.basename(input_file)
    source_url = info.get("webpage_url") or input_file

    session_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    wdir = os.path.join(WORK, f"job_{session_id}")
    os.makedirs(wdir, exist_ok=True)

    if callbacks:
        callbacks.log(f"Processing '{stream_title}' ({format_seconds(total_duration)})", "info")
        callbacks.status("Splitting and analyzing audio...", 3, 5)

    # Step 1: Segment video into manageable chunks (e.g. 120s)
    chunk_size = 120
    chunk_pat = os.path.join(wdir, "chunk_%05d.ts")
    seg_cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        input_file,
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-c",
        "copy",
        "-f",
        "segment",
        "-segment_time",
        str(chunk_size),
        "-reset_timestamps",
        "1",
        chunk_pat,
    ]
    res = subprocess.run(seg_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg segmentation failed: {res.stderr[-300:]}")

    chunks = sorted(glob.glob(os.path.join(wdir, "chunk_*.ts")))
    if not chunks:
        raise RuntimeError("No media chunks were created.")

    # Step 2: Analyze each chunk with Faster-Whisper and RMS loudness
    all_candidate_moments = []
    chunk_words_map = {}

    for idx, chunk_path in enumerate(chunks):
        if callbacks and callbacks.is_cancelled():
            shutil.rmtree(wdir, ignore_errors=True)
            raise InterruptedError("Cancelled by user.")

        chunk_start_offset = idx * chunk_size
        if callbacks:
            progress_frac = (idx / len(chunks)) * 0.4 + 0.1  # 10% to 50%
            callbacks.progress(progress_frac)
            callbacks.status(f"Transcribing & scoring chunk {idx + 1}/{len(chunks)}...", 3, 5)
            callbacks.log(f"Transcribing audio in chunk {idx + 1}...", "info")

        # pick_moments from clip.py
        moments, words = pick_moments(
            chunk_path,
            clip_len,
            top=top_n + 2,
            min_score=min_score,
            lead_in=lead_in,
            chat_messages=None,
            moment_source=moment_source,
        )
        chunk_words_map[chunk_path] = words

        for score, start_in_chunk in moments:
            all_candidate_moments.append({
                "score": score,
                "chunk_path": chunk_path,
                "start_in_chunk": start_in_chunk,
                "global_start": chunk_start_offset + start_in_chunk,
            })

    if not all_candidate_moments:
        if callbacks:
            callbacks.log(f"No moments reached min score ({min_score}). Retrying with score threshold 0.0...", "warning")
        # Retry with lower threshold
        for chunk_path in chunks:
            moments, words = pick_moments(
                chunk_path,
                clip_len,
                top=top_n,
                min_score=0.0,
                lead_in=lead_in,
                chat_messages=None,
                moment_source=moment_source,
            )
            for score, start_in_chunk in moments:
                all_candidate_moments.append({
                    "score": score,
                    "chunk_path": chunk_path,
                    "start_in_chunk": start_in_chunk,
                    "global_start": 0.0,
                })
            if all_candidate_moments:
                break

    # Step 3: Rank moments globally and filter overlaps
    all_candidate_moments.sort(key=lambda m: m["score"], reverse=True)
    selected_moments = []
    for cand in all_candidate_moments:
        if len(selected_moments) >= top_n:
            break
        # Avoid overlapping moments
        if any(abs(cand["global_start"] - s["global_start"]) < clip_len for s in selected_moments):
            continue
        selected_moments.append(cand)

    if callbacks:
        callbacks.log(f"Selected {len(selected_moments)} top highlight moment(s).", "success")
        callbacks.status("Rendering 9:16 vertical clips...", 4, 5)

    # Step 4: Render each selected moment
    generated_clips = []
    for c_idx, moment in enumerate(selected_moments):
        if callbacks and callbacks.is_cancelled():
            shutil.rmtree(wdir, ignore_errors=True)
            raise InterruptedError("Cancelled by user.")

        c_path = moment["chunk_path"]
        start = moment["start_in_chunk"]
        score = moment["score"]
        words = chunk_words_map.get(c_path, WordTimings())

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        clip_name = f"gta-{stamp}-{c_idx + 1}"
        out_mp4 = os.path.join(out_dir, clip_name + ".mp4")
        out_json = os.path.join(out_dir, clip_name + ".json")
        out_thumb = os.path.join(out_dir, clip_name + "_thumb.jpg")

        if callbacks:
            callbacks.log(f"Rendering Clip {c_idx + 1}/{len(selected_moments)} (Score: {score:.2f})...", "info")
            render_progress = 0.5 + ((c_idx + 1) / len(selected_moments)) * 0.45  # 50% to 95%
            callbacks.progress(render_progress)

        # Smart facecam framing detection
        crop_offset, source_roi = detect_smart_frame(c_path, start, clip_len) if layout == "fill" else (0.5, None)
        smart_crop = (layout == "fill")
        pan_keys = None
        if smart_crop and source_roi is None:
            try:
                from player_track import track_player
                pan_keys = track_player(c_path, start, clip_len)
            except Exception:
                pan_keys = None
            if pan_keys is None:
                crop_offset = 0.5

        caption_margin_v = caption_margin_for_video(c_path, crop=smart_crop, source_roi=None if smart_crop else source_roi)

        success = cut(
            c_path,
            words,
            start,
            clip_len,
            out_mp4,
            streamer_name,
            crop=smart_crop,
            crop_offset=crop_offset,
            source_roi=source_roi,
            caption_margin_v=caption_margin_v,
            layout=layout,
            pan_keys=pan_keys,
        )

        if not success:
            if callbacks:
                callbacks.log(f"Failed to render {clip_name}.mp4", "error")
            continue

        # Extract transcript text for this clip
        clip_text = " ".join(w[2] for w in words if start <= w[0] < start + clip_len)

        # Generate thumbnail
        generate_clip_thumbnail(out_mp4, out_thumb, seek_sec=min(2.0, clip_len / 2))

        # Write metadata JSON
        meta_dict = {
            "video": clip_name + ".mp4",
            "thumbnail": os.path.basename(out_thumb) if os.path.isfile(out_thumb) else None,
            "channel": "gta",
            "source_url": source_url,
            "streamer": streamer_name,
            "stream_title": stream_title,
            "score": score,
            "duration": clip_len,
            "transcript": clip_text,
            "spoken_language": getattr(words, "spoken_language", "unknown"),
            "caption_language": getattr(words, "caption_language", "English"),
            "framing": "fill-9x16" if smart_crop else "fit-9x16",
            "gameplay_confirmed": True,
            "selection_signals": ["audio", "speech"],
            "created_at": datetime.now().isoformat(),
            "test": False,
        }

        with open(out_json, "w", encoding="utf-8") as jf:
            json.dump(meta_dict, jf, indent=2, ensure_ascii=False)

        clip_record = {
            "name": clip_name,
            "mp4_path": out_mp4,
            "json_path": out_json,
            "thumb_path": out_thumb if os.path.isfile(out_thumb) else None,
            "score": score,
            "duration": clip_len,
            "transcript": clip_text,
            "title": stream_title,
            "channel": streamer_name,
        }
        generated_clips.append(clip_record)

        if callbacks:
            callbacks.clip_done(clip_record)
            callbacks.log(f"Generated {clip_name}.mp4 (Score: {score:.2f})", "success")

    # Cleanup temporary session folder
    shutil.rmtree(wdir, ignore_errors=True)

    if callbacks:
        callbacks.progress(1.0)
        callbacks.status(f"Completed! {len(generated_clips)} clip(s) ready.", 5, 5)
        callbacks.log(f"All processing complete. {len(generated_clips)} clip(s) saved to output.", "success")

    return generated_clips


def list_output_clips(out_dir: str = OUTPUT_DIR) -> List[Dict]:
    """Scan output directory and return a structured list of clips with thumbnails."""
    if not os.path.isdir(out_dir):
        return []

    json_files = glob.glob(os.path.join(out_dir, "*.json"))
    clips = []

    for jpath in json_files:
        try:
            with open(jpath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue

        video_name = data.get("video")
        if not video_name:
            continue

        mp4_path = os.path.join(out_dir, video_name)
        if not os.path.isfile(mp4_path):
            continue

        base_name = os.path.splitext(video_name)[0]
        thumb_path = os.path.join(out_dir, f"{base_name}_thumb.jpg")
        if not os.path.isfile(thumb_path):
            generate_clip_thumbnail(mp4_path, thumb_path)

        clips.append({
            "name": base_name,
            "video_file": video_name,
            "mp4_path": mp4_path,
            "json_path": jpath,
            "thumb_path": thumb_path if os.path.isfile(thumb_path) else None,
            "score": data.get("score", 0.0),
            "duration": data.get("duration") or media_duration(mp4_path),
            "transcript": data.get("transcript", ""),
            "title": data.get("stream_title", "GTA Highlight"),
            "channel": data.get("streamer", "Unknown"),
            "created_at": data.get("created_at") or os.path.getmtime(mp4_path),
        })

    # Sort descending by creation date or mtime
    clips.sort(key=lambda c: os.path.getmtime(c["mp4_path"]), reverse=True)
    return clips
