"""
instagram_uploader.py - Official Meta Instagram Graph API Reels Uploader
Uploads local MP4 video files directly to Instagram using Meta's Resumable Upload API.
No third-party cloud hosting needed.
"""

import os
import time
import json
from typing import Dict, Any, Optional, Callable
import requests

try:
    from . import bot_config
except ImportError:
    import bot_config

GRAPH_API_VERSION = "v19.0"
BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

CREDENTIALS_FILE = os.path.join(
    bot_config.ENGINE_DIR,
    "instagram_credentials.json"
)


def _clean_cred_value(value: Any) -> str:
    """Return stripped value or empty string if missing/placeholder."""
    if bot_config.is_placeholder(value):
        return ""
    return str(value).strip()


def load_credentials() -> Dict[str, str]:
    """Loads Instagram credentials from ENGINE_DIR, credentials/, or environment variables."""
    file_data: Dict[str, Any] = {}
    cred_path = bot_config.find_file("instagram_credentials.json", check_project_root=True)
    if cred_path:
        loaded = bot_config.read_json_file(cred_path)
        if loaded:
            file_data = loaded

    ig_user_id = _clean_cred_value(file_data.get("ig_user_id")) or _clean_cred_value(os.getenv("IG_USER_ID", ""))
    access_token = _clean_cred_value(file_data.get("access_token")) or _clean_cred_value(os.getenv("IG_ACCESS_TOKEN", ""))
    username = bot_config.normalize_handle(file_data.get("username")) or bot_config.normalize_handle(os.getenv("IG_USERNAME", ""))
    name = _clean_cred_value(file_data.get("name")) or _clean_cred_value(os.getenv("IG_NAME", ""))
    page_id = _clean_cred_value(file_data.get("page_id")) or _clean_cred_value(os.getenv("PAGE_ID", ""))

    return {
        "ig_user_id": ig_user_id,
        "access_token": access_token,
        "username": username,
        "name": name,
        "page_id": page_id,
    }


def get_instagram_profile() -> Dict[str, Any]:
    """Fetches verified Instagram profile details using Graph API."""
    creds = load_credentials()
    ig_user_id = creds.get("ig_user_id")
    token = creds.get("access_token")

    if not ig_user_id or not token:
        return {"success": False, "error": "Missing Instagram credentials"}

    url = f"{BASE_URL}/{ig_user_id}"
    params = {
        "fields": "id,name,username,media_count,followers_count,profile_picture_url",
        "access_token": token
    }

    try:
        res = requests.get(url, params=params, timeout=15).json()
        if "id" in res:
            return {
                "success": True,
                "id": res.get("id"),
                "name": res.get("name") or creds.get("name") or "Instagram Account",
                "username": bot_config.normalize_handle(res.get("username") or creds.get("username") or ""),
                "media_count": res.get("media_count", 0),
                "followers_count": res.get("followers_count", 0),
                "profile_picture_url": res.get("profile_picture_url")
            }
        return {"success": False, "error": res.get("error", {}).get("message", "API Error")}
    except Exception as e:
        return {"success": False, "error": str(e)}


def upload_reel_to_instagram(
    video_path: str,
    caption: str = "",
    progress_callback: Optional[Callable[[float, str], None]] = None
) -> Dict[str, Any]:
    """
    Uploads a local video file directly to Instagram Reels using Meta Resumable Upload API.
    """
    creds = load_credentials()
    ig_user_id = creds.get("ig_user_id")
    token = creds.get("access_token")
    handle = bot_config.normalize_handle(creds.get("username") or "")
    target_label = f"@{handle}" if handle else "Instagram"
    profile_url = f"https://www.instagram.com/{handle}/" if handle else "https://www.instagram.com/"

    if not ig_user_id or not token:
        return {"success": False, "error": "Missing Instagram credentials"}

    if not os.path.exists(video_path):
        return {"success": False, "error": f"File not found: {video_path}"}

    file_size = os.path.getsize(video_path)

    def _notify(pct: float, msg: str):
        if progress_callback:
            progress_callback(pct, msg)

    _notify(0.1, f"Initializing Instagram Reel session ({file_size / (1024*1024):.1f} MB)...")

    container_id = None
    last_upload_err = ""
    for attempt in range(1, 4):
        _notify(0.1 + attempt * 0.05, f"Connecting to Instagram Reels (Attempt {attempt}/3)...")
        init_url = f"{BASE_URL}/{ig_user_id}/media"
        init_params = {
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "access_token": token
        }
        try:
            init_res = requests.post(init_url, data=init_params, timeout=30).json()
            if "id" not in init_res or "uri" not in init_res:
                err_dict = init_res.get("error", {})
                err_code = err_dict.get("code")
                subcode = err_dict.get("error_subcode")
                err_msg = err_dict.get("message", str(init_res))
                if subcode == 5258005 or "API access blocked" in err_msg:
                    return {
                        "success": False,
                        "error": "Meta Development Mode security rate limit reached (Subcode 5258005: API access blocked). The video has been saved locally and will be automatically uploaded when Meta lifts the rate limit hold."
                    }
                last_upload_err = f"Meta session init failed: {err_msg}"
                time.sleep(3)
                continue

            c_id = init_res["id"]
            upload_uri = init_res["uri"]

            _notify(0.25 + attempt * 0.05, f"Uploading video bytes directly to Meta servers (Attempt {attempt}/3)...")
            headers = {
                "Authorization": f"OAuth {token}",
                "Content-Type": "application/octet-stream",
                "offset": "0",
                "file_offset": "0",
                "file_size": str(file_size)
            }
            with open(video_path, "rb") as f:
                file_bytes = f.read()

            upload_res = requests.post(upload_uri, headers=headers, data=file_bytes, timeout=180)
            if upload_res.status_code in (200, 201):
                container_id = c_id
                break
            else:
                last_upload_err = f"Binary upload failed with HTTP {upload_res.status_code}: {upload_res.text}"
                time.sleep(4)
        except Exception as e:
            last_upload_err = f"Network error during binary upload: {e}"
            time.sleep(4)

    if not container_id:
        return {"success": False, "error": last_upload_err}

    _notify(0.7, "Video uploaded. Waiting for Meta processing & transcoding...")

    # Step 3: Wait for Meta to process the video container
    status_url = f"{BASE_URL}/{container_id}"
    start_time = time.time()
    max_wait = 180  # seconds

    while time.time() - start_time < max_wait:
        try:
            status_res = requests.get(
                status_url,
                params={"fields": "status_code,status", "access_token": token},
                timeout=20
            ).json()

            code = status_res.get("status_code")
            elapsed = int(time.time() - start_time)

            if code == "FINISHED":
                _notify(0.85, f"Meta transcoding complete. Publishing Reel to {target_label}...")
                break
            elif code == "ERROR":
                return {
                    "success": False,
                    "error": f"Meta video processing error: {status_res}"
                }
            elif code == "EXPIRED":
                return {"success": False, "error": "Meta container expired."}

            _notify(0.7 + min(0.12, elapsed * 0.005), f"Processing video on Meta servers ({elapsed}s)...")
        except Exception:
            pass

        time.sleep(4)

    # Step 4: Publish Reel Container
    publish_url = f"{BASE_URL}/{ig_user_id}/media_publish"
    try:
        publish_res = requests.post(
            publish_url,
            data={"creation_id": container_id, "access_token": token},
            timeout=30
        ).json()

        if "id" in publish_res:
            post_id = publish_res["id"]
            reel_url = f"https://www.instagram.com/reel/{post_id}/"
            _notify(1.0, f"🎉 Live on Instagram Reels: {target_label}!")
            return {
                "success": True,
                "post_id": post_id,
                "url": reel_url,
                "profile_url": profile_url
            }
        else:
            err = publish_res.get("error", {}).get("message", str(publish_res))
            return {"success": False, "error": f"Failed to publish Reel: {err}"}
    except Exception as e:
        return {"success": False, "error": f"Publish request error: {e}"}


if __name__ == "__main__":
    profile = get_instagram_profile()
    print("Instagram Profile:", json.dumps(profile, indent=2))
