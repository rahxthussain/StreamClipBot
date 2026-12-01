"""
token_manager.py - Portable credential management, OAuth renewal, workspace sync,
cloud ZIP packaging, and local connection testing for StreamClipBot.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

STUDIO_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(STUDIO_DIR)

ENGINE_DIR = os.path.join(REPO_ROOT, "engine")
CREDENTIALS_DIR = os.path.join(REPO_ROOT, "credentials")
BUILD_DIR = os.path.join(REPO_ROOT, "build")
DIST_ZIP_PATH = os.path.join(BUILD_DIR, "StreamClipBot_Cloud.zip")
CONFIG_PATH = os.path.join(REPO_ROOT, "config.json")

PRIMARY_TOKEN_PATH = os.path.join(CREDENTIALS_DIR, "token.json")
PRIMARY_SECRETS_PATH = os.path.join(CREDENTIALS_DIR, "client_secrets.json")
PRIMARY_INSTA_PATH = os.path.join(CREDENTIALS_DIR, "instagram_credentials.json")
PRIMARY_CH_CACHE_PATH = os.path.join(CREDENTIALS_DIR, "channel_cache.json")
PRIMARY_IG_CACHE_PATH = os.path.join(CREDENTIALS_DIR, "instagram_cache.json")
PRIMARY_COOKIES_PATH = os.path.join(CREDENTIALS_DIR, "cookies.txt")

DEFAULT_NICHE = "Gaming Highlights"
DEFAULT_HASHTAGS = ["Shorts", "Viral", "Clips"]

_PLACEHOLDER_VALUES = {
    "your_instagram_handle",
    "your display name",
    "your-google-cloud-project-id",
}


def _is_placeholder(value: Any) -> bool:
    """Returns True when a string value is empty or an unedited example template placeholder."""
    if not isinstance(value, str):
        return value is None
    cleaned = value.strip()
    if not cleaned:
        return True
    if cleaned.upper().startswith("YOUR_"):
        return True
    return cleaned.lower() in _PLACEHOLDER_VALUES

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

EXCLUDED_DIR_NAMES = {"__pycache__", ".git", ".venv", "outputs", "work", "build", "whisper-base"}
EXCLUDED_FILE_EXTS = (".pyc", ".pyo", ".bin")


def _get_sync_targets(filename: str) -> List[str]:
    """Returns repo-relative sync target paths for a credential or runtime file."""
    targets = [
        os.path.join(CREDENTIALS_DIR, filename),
        os.path.join(ENGINE_DIR, filename),
    ]
    packaged_engine = os.path.join(REPO_ROOT, "app", "engine")
    if os.path.isdir(packaged_engine):
        targets.append(os.path.join(packaged_engine, filename))
    return targets


def _sync_file_to_targets(src_path: str, targets: List[str]) -> List[str]:
    """Copies src_path cleanly to all valid repo-relative engine/credential targets."""
    synced_paths: List[str] = []
    src_abs = os.path.abspath(src_path)
    for target in targets:
        target_abs = os.path.abspath(target)
        if target_abs == src_abs:
            synced_paths.append(target)
            continue
        parent = os.path.dirname(target_abs)
        if os.path.isdir(parent) or parent == os.path.abspath(CREDENTIALS_DIR) or parent == os.path.abspath(ENGINE_DIR):
            try:
                os.makedirs(parent, exist_ok=True)
                shutil.copy2(src_abs, target_abs)
                synced_paths.append(target)
            except OSError:
                pass
    return synced_paths


def _is_valid_client_secrets_data(data: Any) -> Tuple[bool, str]:
    """Validates parsed JSON structure of a Google OAuth client_secrets.json file."""
    if not isinstance(data, dict):
        return False, "JSON root must be an object."
    for key in ("installed", "web"):
        block = data.get(key)
        if isinstance(block, dict):
            cid = block.get("client_id")
            if cid and not _is_placeholder(str(cid)):
                return True, key
            return False, f"Invalid or placeholder client_id inside '{key}' OAuth block."
    return False, "JSON must contain an 'installed' or 'web' Google OAuth configuration block."


def _find_client_secrets() -> Optional[str]:
    """Finds a valid Google OAuth client_secrets.json inside repo-relative folders."""
    candidates = [
        PRIMARY_SECRETS_PATH,
        os.path.join(CREDENTIALS_DIR, "client_secret.json"),
        os.path.join(ENGINE_DIR, "client_secrets.json"),
        os.path.join(ENGINE_DIR, "client_secret.json"),
        os.path.join(REPO_ROOT, "client_secrets.json"),
    ]
    for folder in (CREDENTIALS_DIR, ENGINE_DIR):
        if os.path.isdir(folder):
            for fname in sorted(os.listdir(folder)):
                if fname.startswith("client_secret") and fname.endswith(".json") and not fname.endswith(".example.json"):
                    candidates.append(os.path.join(folder, fname))

    seen = set()
    for path in candidates:
        abs_p = os.path.abspath(path)
        if abs_p in seen or not os.path.isfile(abs_p):
            continue
        seen.add(abs_p)
        try:
            with open(abs_p, "r", encoding="utf-8") as f:
                data = json.load(f)
            ok, _ = _is_valid_client_secrets_data(data)
            if ok:
                return abs_p
        except Exception:
            continue
    return None


def _first_existing_file(*paths: str) -> Optional[str]:
    """Returns the first existing non-empty file path from candidates."""
    for p in paths:
        if p and os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
    return None


def import_client_secrets(src_path: str) -> Tuple[bool, str]:
    """Validates and imports a user's Google client_secrets.json into credentials/ and engine/."""
    if not src_path or not os.path.isfile(src_path):
        return False, "Selected client_secrets.json file does not exist."
    if os.path.getsize(src_path) == 0:
        return False, "Selected client_secrets.json file is empty."
    if os.path.getsize(src_path) > 1024 * 1024:
        return False, "Selected file is larger than 1 MB and not a valid client_secrets.json."

    try:
        with open(src_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        return False, f"Invalid JSON file: {exc}"

    ok, detail = _is_valid_client_secrets_data(data)
    if not ok:
        return False, detail

    os.makedirs(CREDENTIALS_DIR, exist_ok=True)
    with open(PRIMARY_SECRETS_PATH, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2)

    synced = _sync_file_to_targets(PRIMARY_SECRETS_PATH, _get_sync_targets("client_secrets.json"))
    return True, f"Imported client_secrets.json ({detail} OAuth client) & synced to {len(synced)} location(s)."


def load_branding_config() -> Dict[str, Any]:
    """Reads branding & niche settings from REPO_ROOT/config.json (matching bot_config.py schema)."""
    result: Dict[str, Any] = {
        "exists": False,
        "brand_handle": "",
        "footer_text": "",
        "default_niche": DEFAULT_NICHE,
        "default_hashtags": list(DEFAULT_HASHTAGS),
        "path": CONFIG_PATH,
    }
    cfg_file = _first_existing_file(CONFIG_PATH, os.path.join(ENGINE_DIR, "config.json"))
    if not cfg_file:
        return result

    try:
        with open(cfg_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return result
        branding = data.get("branding") if isinstance(data.get("branding"), dict) else {}
        raw_handle = str(data.get("brand_handle") or branding.get("handle") or "").strip()
        handle = "" if _is_placeholder(raw_handle) else raw_handle
        footer = str(data.get("instagram_footer") or data.get("footer_text") or branding.get("footer") or "").strip()
        niche = str(
            data.get("channel_niche")
            or data.get("default_niche")
            or branding.get("default_niche")
            or DEFAULT_NICHE
        ).strip() or DEFAULT_NICHE
        tags = data.get("default_hashtags") if isinstance(data.get("default_hashtags"), list) else list(DEFAULT_HASHTAGS)
        result.update({
            "exists": True,
            "brand_handle": handle,
            "footer_text": footer,
            "default_niche": niche,
            "default_hashtags": tags or list(DEFAULT_HASHTAGS),
            "path": cfg_file,
        })
    except Exception:
        pass
    return result


def save_branding_config(brand_handle: str, footer_text: str, default_niche: str) -> Tuple[bool, str]:
    """Writes branding & niche settings cleanly to REPO_ROOT/config.json in bot_config.py format."""
    clean_handle = brand_handle.strip()
    if _is_placeholder(clean_handle):
        clean_handle = ""
    elif clean_handle and not clean_handle.startswith("@"):
        clean_handle = f"@{clean_handle}"
    clean_footer = footer_text.strip()
    clean_niche = default_niche.strip() or DEFAULT_NICHE

    existing: Dict[str, Any] = {}
    if os.path.isfile(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {}

    existing["brand_handle"] = clean_handle
    existing["channel_niche"] = clean_niche
    if "default_hashtags" not in existing or not isinstance(existing["default_hashtags"], list):
        existing["default_hashtags"] = list(DEFAULT_HASHTAGS)
    existing["instagram_footer"] = clean_footer

    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)
        if os.path.isdir(ENGINE_DIR):
            shutil.copy2(CONFIG_PATH, os.path.join(ENGINE_DIR, "config.json"))
        return True, f"Saved branding configuration to {os.path.relpath(CONFIG_PATH, REPO_ROOT)}."
    except Exception as exc:
        return False, f"Failed to write config.json: {exc}"


def read_config_raw() -> str:
    """Returns minified JSON string of REPO_ROOT/config.json if present."""
    cfg_file = _first_existing_file(CONFIG_PATH, os.path.join(ENGINE_DIR, "config.json"))
    if not cfg_file:
        return ""
    try:
        with open(cfg_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return json.dumps(data, ensure_ascii=False)
    except Exception:
        return ""


def read_token_raw() -> str:
    """Returns raw minified JSON string of active YouTube token.json if present."""
    tok_file = _first_existing_file(PRIMARY_TOKEN_PATH, os.path.join(ENGINE_DIR, "token.json"))
    if not tok_file:
        return ""
    try:
        with open(tok_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return json.dumps(data)
    except Exception:
        try:
            with open(tok_file, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            return ""


def read_cookies_raw() -> str:
    """Returns raw Netscape cookies.txt content if user loaded YouTube download cookies."""
    ck_file = _first_existing_file(PRIMARY_COOKIES_PATH, os.path.join(ENGINE_DIR, "cookies.txt"))
    if not ck_file:
        return ""
    try:
        with open(ck_file, "r", encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    except Exception:
        return ""


def save_cookies_from_file(src_path: str) -> Tuple[bool, str]:
    """Validates and saves user-exported cookies.txt for yt-dlp authentication (never zipped)."""
    if not src_path or not os.path.isfile(src_path):
        return False, "Selected cookies.txt file does not exist."
    if os.path.getsize(src_path) == 0:
        return False, "Selected cookies.txt file is empty."
    if os.path.getsize(src_path) > 2 * 1024 * 1024:
        return False, "Selected file is too large (> 2 MB) to be a cookies.txt file."

    with open(src_path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()

    cookie_rows = [
        ln for ln in text.splitlines()
        if ln.strip() and not ln.lstrip().startswith("#") and "\t" in ln
    ]
    if not cookie_rows:
        return False, "Invalid cookies.txt format (expected Netscape tab-separated cookies)."

    os.makedirs(CREDENTIALS_DIR, exist_ok=True)
    with open(PRIMARY_COOKIES_PATH, "w", encoding="utf-8", newline="\n") as out:
        out.write(text.strip() + "\n")

    synced = _sync_file_to_targets(PRIMARY_COOKIES_PATH, _get_sync_targets("cookies.txt"))
    return (
        True,
        f"Loaded {len(cookie_rows)} cookie entries & synced to {len(synced)} location(s) (excluded from Cloud ZIP).",
    )


def save_instagram_credentials(
    ig_user_id: str,
    access_token: str,
    username: str = "",
    name: str = "",
    page_id: str = "",
    app_id: str = "",
) -> Tuple[bool, str]:
    """Validates and stores optional Instagram Graph API credentials locally."""
    uid = ig_user_id.strip()
    tok = access_token.strip()
    if _is_placeholder(uid) or _is_placeholder(tok):
        return False, "Both valid Instagram User ID (ig_user_id) and Access Token are required."

    preserved_app_id = "" if _is_placeholder(app_id) else app_id.strip()
    if not preserved_app_id:
        existing_file = _first_existing_file(
            PRIMARY_INSTA_PATH, os.path.join(ENGINE_DIR, "instagram_credentials.json")
        )
        if existing_file:
            try:
                with open(existing_file, "r", encoding="utf-8") as ef:
                    ed = json.load(ef)
                if isinstance(ed, dict) and ed.get("app_id"):
                    preserved_app_id = str(ed["app_id"]).strip()
            except Exception:
                pass

    clean_user = "" if _is_placeholder(username) else username.strip().lstrip("@")
    clean_name = "" if _is_placeholder(name) else name.strip()
    clean_name = clean_name or clean_user or "Instagram Creator"
    payload = {
        "ig_user_id": uid,
        "access_token": tok,
        "username": clean_user,
        "name": clean_name,
        "page_id": "" if _is_placeholder(page_id) else page_id.strip(),
    }
    if preserved_app_id:
        payload["app_id"] = preserved_app_id

    os.makedirs(CREDENTIALS_DIR, exist_ok=True)
    with open(PRIMARY_INSTA_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    synced = _sync_file_to_targets(PRIMARY_INSTA_PATH, _get_sync_targets("instagram_credentials.json"))
    label = f"@{clean_user}" if clean_user else uid
    return True, f"Saved Instagram credentials ({label}) & synced to {len(synced)} location(s)."


def import_instagram_credentials(src_path: str) -> Tuple[bool, str]:
    """Validates an existing instagram_credentials.json file and copies it into credentials/ & engine/."""
    if not src_path or not os.path.isfile(src_path):
        return False, "Selected Instagram JSON file does not exist."
    try:
        with open(src_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        return False, f"Invalid JSON file: {exc}"

    if not isinstance(data, dict):
        return False, "Expected a JSON object containing ig_user_id and access_token."

    return save_instagram_credentials(
        ig_user_id=str(data.get("ig_user_id") or ""),
        access_token=str(data.get("access_token") or ""),
        username=str(data.get("username") or ""),
        name=str(data.get("name") or ""),
        page_id=str(data.get("page_id") or ""),
        app_id=str(data.get("app_id") or ""),
    )


def read_instagram_form_values() -> Dict[str, str]:
    """Reads stored instagram_credentials.json values locally for desktop form hydration."""
    src = _first_existing_file(
        PRIMARY_INSTA_PATH, os.path.join(ENGINE_DIR, "instagram_credentials.json")
    )
    out = {"ig_user_id": "", "access_token": "", "username": "", "name": "", "page_id": ""}
    if not src:
        return out
    try:
        with open(src, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k in out:
                val = str(data.get(k) or "").strip()
                out[k] = "" if _is_placeholder(val) else val
    except Exception:
        pass
    return out


def open_oauth_url_in_browser(url: str) -> bool:
    """Opens an OAuth URL via youtube_uploader.open_browser_url (fallback webbrowser.open)."""
    try:
        scripts_dir = os.path.join(ENGINE_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import youtube_uploader

        return youtube_uploader.open_browser_url(url)
    except Exception:
        import webbrowser

        try:
            return bool(webbrowser.open(url, new=1, autoraise=True))
        except Exception:
            return False


def get_credentials_summary() -> Dict[str, Any]:
    """Reads YouTube, Instagram, cookies, branding, and Cloud ZIP status with neutral defaults."""
    secrets_path = _find_client_secrets()
    yt_info: Dict[str, Any] = {
        "exists": False,
        "has_secrets": bool(secrets_path),
        "secrets_path": secrets_path or "",
        "has_refresh": False,
        "expiry_utc": "N/A",
        "access_expired": True,
        "scopes": [],
        "channel_title": "",
        "custom_url": "",
        "connected_label": "Not Connected",
    }

    ch_cache_path = _first_existing_file(PRIMARY_CH_CACHE_PATH, os.path.join(ENGINE_DIR, "channel_cache.json"))
    if ch_cache_path:
        try:
            with open(ch_cache_path, "r", encoding="utf-8") as f:
                ch = json.load(f)
            if isinstance(ch, dict):
                yt_info["channel_title"] = str(ch.get("title") or "").strip()
                yt_info["custom_url"] = str(ch.get("custom_url") or "").strip()
        except Exception:
            pass

    tok_path = _first_existing_file(PRIMARY_TOKEN_PATH, os.path.join(ENGINE_DIR, "token.json"))
    if tok_path:
        try:
            with open(tok_path, "r", encoding="utf-8") as f:
                tok = json.load(f)
            yt_info["exists"] = True
            yt_info["has_refresh"] = bool(tok.get("refresh_token"))
            yt_info["scopes"] = tok.get("scopes", [])
            expiry_str = str(tok.get("expiry") or "")
            yt_info["expiry_utc"] = expiry_str or "Unknown"
            if expiry_str:
                try:
                    dt = datetime.fromisoformat(expiry_str.replace("Z", "+00:00"))
                    yt_info["access_expired"] = datetime.now(timezone.utc) >= dt
                except Exception:
                    pass
            if yt_info["channel_title"]:
                handle_part = f" ({yt_info['custom_url']})" if yt_info["custom_url"] else ""
                yt_info["connected_label"] = f"{yt_info['channel_title']}{handle_part}"
            else:
                yt_info["connected_label"] = "Token Ready (Run Verify to fetch channel)"
        except Exception:
            pass

    ig_info: Dict[str, Any] = {
        "exists": False,
        "username": "",
        "name": "",
        "ig_user_id": "",
        "has_token": False,
        "connected_label": "Not Configured (Optional)",
    }
    ig_path = _first_existing_file(PRIMARY_INSTA_PATH, os.path.join(ENGINE_DIR, "instagram_credentials.json"))
    if ig_path:
        try:
            with open(ig_path, "r", encoding="utf-8") as f:
                ig = json.load(f)
            if isinstance(ig, dict):
                raw_uid = str(ig.get("ig_user_id") or "").strip()
                raw_tok = str(ig.get("access_token") or "").strip()
                raw_user = str(ig.get("username") or "").strip().lstrip("@")
                raw_name = str(ig.get("name") or "").strip()
                if not _is_placeholder(raw_uid) and not _is_placeholder(raw_tok):
                    ig_info["exists"] = True
                    ig_info["ig_user_id"] = raw_uid
                    ig_info["has_token"] = True
                    ig_info["username"] = "" if _is_placeholder(raw_user) else raw_user
                    ig_info["name"] = "" if _is_placeholder(raw_name) else raw_name
                    handle = f"@{ig_info['username']}" if ig_info["username"] else ig_info["ig_user_id"]
                    ig_info["connected_label"] = f"{ig_info['name'] or 'Instagram'} ({handle})"
        except Exception:
            pass

    cookies_info: Dict[str, Any] = {"exists": False, "entries": 0}
    ck_raw = read_cookies_raw()
    if ck_raw:
        ck_rows = [
            ln for ln in ck_raw.splitlines()
            if ln.strip() and not ln.lstrip().startswith("#") and "\t" in ln
        ]
        cookies_info = {"exists": True, "entries": len(ck_rows)}

    branding_info = load_branding_config()
    zip_exists = os.path.isfile(DIST_ZIP_PATH)
    cloud_zip_info = {
        "exists": zip_exists,
        "path": DIST_ZIP_PATH,
        "size_bytes": os.path.getsize(DIST_ZIP_PATH) if zip_exists else 0,
    }

    return {
        "repo_root": REPO_ROOT,
        "youtube": yt_info,
        "instagram": ig_info,
        "cookies": cookies_info,
        "branding": branding_info,
        "cloud_zip": cloud_zip_info,
    }


def sync_all_credentials() -> Tuple[int, List[str]]:
    """Syncs all existing credentials from credentials/ into engine/ (and app/engine/ if present)."""
    synced_files: List[str] = []
    sync_pairs = [
        ("client_secrets.json", _find_client_secrets()),
        ("token.json", _first_existing_file(PRIMARY_TOKEN_PATH, os.path.join(ENGINE_DIR, "token.json"))),
        ("instagram_credentials.json", _first_existing_file(PRIMARY_INSTA_PATH, os.path.join(ENGINE_DIR, "instagram_credentials.json"))),
        ("channel_cache.json", _first_existing_file(PRIMARY_CH_CACHE_PATH, os.path.join(ENGINE_DIR, "channel_cache.json"))),
        ("instagram_cache.json", _first_existing_file(PRIMARY_IG_CACHE_PATH, os.path.join(ENGINE_DIR, "instagram_cache.json"))),
        ("cookies.txt", _first_existing_file(PRIMARY_COOKIES_PATH, os.path.join(ENGINE_DIR, "cookies.txt"))),
    ]
    for filename, src in sync_pairs:
        if src:
            synced = _sync_file_to_targets(src, _get_sync_targets(filename))
            synced_files.extend(synced)
    return len(synced_files), synced_files


def _copy_clean_tree(src_dir: str, dst_dir: str) -> None:
    """Copies directory tree while stripping __pycache__, .pyc, and excluded cache folders."""
    os.makedirs(dst_dir, exist_ok=True)
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIR_NAMES)
        rel_root = os.path.relpath(root, src_dir)
        out_root = dst_dir if rel_root == "." else os.path.join(dst_dir, rel_root)
        os.makedirs(out_root, exist_ok=True)
        for fname in sorted(files):
            if fname.endswith(EXCLUDED_FILE_EXTS):
                continue
            shutil.copy2(os.path.join(root, fname), os.path.join(out_root, fname))


def build_cloud_zip_detailed(output_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Packages engine scripts, agent skills, lightweight ONNX models, and ONLY the
    active user's local credentials/config (if present) into StreamClipBot_Cloud.zip.
    Enforces strict POSIX forward-slash ('/') archive paths and never bundles
    cookies.txt, outputs/, work/, caches, or .git/.
    """
    target_zip = os.path.abspath(output_path) if output_path else DIST_ZIP_PATH
    if not os.path.isdir(ENGINE_DIR):
        raise FileNotFoundError(f"Engine directory not found at {ENGINE_DIR}")

    os.makedirs(os.path.dirname(target_zip), exist_ok=True)

    included_credentials: List[str] = []
    skipped_credentials: List[str] = []
    warnings: List[str] = []
    engine_files_count = 0

    with tempfile.TemporaryDirectory(prefix="streamclipbot_zip_") as staging:
        # 1. Core worker
        worker_src = os.path.join(ENGINE_DIR, "cli_worker.py")
        if not os.path.isfile(worker_src):
            raise FileNotFoundError(f"Required engine entrypoint missing: {worker_src}")
        shutil.copy2(worker_src, os.path.join(staging, "cli_worker.py"))
        engine_files_count += 1

        # 2. Engine scripts (*.py)
        scripts_src = os.path.join(ENGINE_DIR, "scripts")
        scripts_dst = os.path.join(staging, "scripts")
        os.makedirs(scripts_dst, exist_ok=True)
        if os.path.isdir(scripts_src):
            for fname in sorted(os.listdir(scripts_src)):
                if fname.endswith(".py") and os.path.isfile(os.path.join(scripts_src, fname)):
                    shutil.copy2(os.path.join(scripts_src, fname), os.path.join(scripts_dst, fname))
                    engine_files_count += 1

        # 3. YouTube agent skill pack
        skill_src = os.path.join(ENGINE_DIR, "skills", "youtube-agent-skill")
        for sub in ("skills", "templates"):
            sub_path = os.path.join(skill_src, sub)
            if os.path.isdir(sub_path):
                _copy_clean_tree(sub_path, os.path.join(staging, "skills", "youtube-agent-skill", sub))

        # 4. Lightweight ONNX face detection model (exclude whisper-base/*.bin)
        models_src = os.path.join(ENGINE_DIR, "models")
        if os.path.isdir(models_src):
            for fname in sorted(os.listdir(models_src)):
                fpath = os.path.join(models_src, fname)
                if fname.endswith(".onnx") and os.path.isfile(fpath):
                    os.makedirs(os.path.join(staging, "models"), exist_ok=True)
                    shutil.copy2(fpath, os.path.join(staging, "models", fname))
                    engine_files_count += 1

        # 5. Active user credentials & config (ONLY if present; never cookies or caches)
        optional_user_files = [
            ("client_secrets.json", _find_client_secrets(), "YouTube OAuth client secrets"),
            ("token.json", _first_existing_file(PRIMARY_TOKEN_PATH, os.path.join(ENGINE_DIR, "token.json")), "YouTube OAuth token"),
            ("instagram_credentials.json", _first_existing_file(PRIMARY_INSTA_PATH, os.path.join(ENGINE_DIR, "instagram_credentials.json")), "Instagram Graph API credentials (optional)"),
            ("config.json", _first_existing_file(CONFIG_PATH, os.path.join(ENGINE_DIR, "config.json")), "Branding & default niche config (optional)"),
        ]
        for archive_name, src_path, desc in optional_user_files:
            if src_path and os.path.isfile(src_path):
                shutil.copy2(src_path, os.path.join(staging, archive_name))
                included_credentials.append(archive_name)
            else:
                skipped_credentials.append(archive_name)
                if archive_name in ("client_secrets.json", "token.json"):
                    warnings.append(f"{archive_name} not present locally ({desc}) — built clean engine package.")

        if os.path.isfile(target_zip):
            os.remove(target_zip)

        arcnames: List[str] = []
        with zipfile.ZipFile(target_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(staging):
                dirs.sort()
                for fname in sorted(files):
                    full_p = os.path.join(root, fname)
                    rel_p = os.path.relpath(full_p, staging)
                    arcname = rel_p.replace("\\", "/")
                    zf.write(full_p, arcname)
                    arcnames.append(arcname)

    posix_ok = all("\\" not in name for name in arcnames)
    return {
        "zip_path": target_zip,
        "size_bytes": os.path.getsize(target_zip),
        "file_count": len(arcnames),
        "engine_files_count": engine_files_count,
        "included_credentials": included_credentials,
        "skipped_credentials": skipped_credentials,
        "excluded_sensitive": ["cookies.txt", "channel_cache.json", "instagram_cache.json", "outputs/", "work/", ".git/"],
        "warnings": warnings,
        "posix_ok": posix_ok,
        "sample_entries": arcnames[:25],
    }


def rebuild_cloud_zip(output_path: Optional[str] = None) -> List[str]:
    """Builds StreamClipBot_Cloud.zip cleanly with POSIX paths and returns [zip_path]."""
    report = build_cloud_zip_detailed(output_path=output_path)
    return [report["zip_path"]]


def sync_token_and_rebuild_zip() -> Tuple[int, List[str]]:
    """Syncs active credentials across repo-relative folders and rebuilds StreamClipBot_Cloud.zip."""
    sync_count, _ = sync_all_credentials()
    report = build_cloud_zip_detailed()
    return sync_count, [report["zip_path"]]


def generate_fresh_youtube_token(
    on_auth_url: Optional[Callable[[str], None]] = None,
    timeout_seconds: int = 180,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Runs interactive browser Google OAuth 2.0 flow, saves fresh token.json,
    fetches verified YouTube channel info, syncs across repo folders, and rebuilds Cloud ZIP.
    """
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    secrets_file = _find_client_secrets()
    if not secrets_file:
        return (
            False,
            "client_secrets.json not found. Click 'Import client_secrets.json' first.",
            None,
        )

    try:
        scripts_dir = os.path.join(ENGINE_DIR, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import youtube_uploader

        creds = youtube_uploader.run_resilient_oauth_flow(
            secrets_file=secrets_file,
            scopes=SCOPES,
            on_auth_url=on_auth_url,
            timeout_seconds=timeout_seconds,
        )

        os.makedirs(CREDENTIALS_DIR, exist_ok=True)
        with open(PRIMARY_TOKEN_PATH, "w", encoding="utf-8") as f:
            f.write(creds.to_json())

        youtube = build("youtube", "v3", credentials=creds)
        resp = youtube.channels().list(mine=True, part="snippet,statistics").execute()
        items = resp.get("items", [])
        ch_info: Optional[Dict[str, Any]] = None
        if items:
            item = items[0]
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            ch_info = {
                "channel_id": item.get("id"),
                "title": snippet.get("title", "Connected YouTube Channel"),
                "custom_url": snippet.get("customUrl", ""),
                "subscriber_count": stats.get("subscriberCount", "0"),
                "video_count": stats.get("videoCount", "0"),
                "thumbnail": snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
            }
            with open(PRIMARY_CH_CACHE_PATH, "w", encoding="utf-8") as cf:
                json.dump(ch_info, cf, indent=2)

        sync_count, zips = sync_token_and_rebuild_zip()
        title = ch_info.get("title", "Authorized").strip() if ch_info else "Authorized"
        handle = ch_info.get("custom_url", "") if ch_info else ""
        handle_txt = f" ({handle})" if handle else ""
        return (
            True,
            f"Connected '{title}'{handle_txt} — synced {sync_count} file(s) & built {os.path.basename(zips[0])}.",
            ch_info,
        )
    except Exception as exc:
        return False, f"OAuth error: {exc}", None


def test_local_account(action: str) -> Dict[str, Any]:
    """Runs cli_worker.py check_auth or check_insta silently and returns parsed JSON result."""
    worker = os.path.join(ENGINE_DIR, "cli_worker.py")
    if not os.path.isfile(worker):
        return {"ok": False, "error": f"cli_worker.py not found at {worker}"}

    py_exe = sys.executable
    if os.name == "nt" and py_exe.lower().endswith("pythonw.exe"):
        sibling = os.path.join(os.path.dirname(py_exe), "python.exe")
        if os.path.isfile(sibling):
            py_exe = sibling

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        res = subprocess.run(
            [py_exe, worker, "--action", action],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=45,
            creationflags=creation_flags,
        )
        parsed = None
        for line in res.stdout.splitlines():
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    obj = json.loads(line)
                    if obj.get("type") in ("auth_result", "insta_auth"):
                        parsed = obj
                except Exception:
                    pass
        if parsed:
            return {"ok": True, "data": parsed, "raw": res.stdout.strip()}
        return {"ok": False, "error": res.stderr.strip() or res.stdout.strip() or "No JSON returned"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _main_cli() -> int:
    parser = argparse.ArgumentParser(
        description="StreamClipBot portable credential & Cloud ZIP CLI"
    )
    parser.add_argument("--summary", action="store_true", help="Print JSON summary of credentials and ZIP readiness")
    parser.add_argument("--sync", action="store_true", help="Sync existing credentials/ files into engine/")
    parser.add_argument("--build-zip", action="store_true", help="Build StreamClipBot_Cloud.zip with POSIX paths")
    parser.add_argument("--output", default="", help="Optional custom output path for --build-zip")
    args = parser.parse_args()

    if not (args.summary or args.sync or args.build_zip):
        parser.print_help()
        return 0

    payload: Dict[str, Any] = {}
    if args.sync:
        count, synced = sync_all_credentials()
        payload["sync"] = {"synced_count": count, "synced_paths": synced}
    if args.build_zip:
        report = build_cloud_zip_detailed(output_path=args.output or None)
        payload["build_zip"] = report
    if args.summary:
        payload["summary"] = get_credentials_summary()

    if len(payload) == 1:
        payload = next(iter(payload.values()))

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_main_cli())
