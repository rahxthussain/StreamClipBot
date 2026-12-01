"""YouTube Data API v3 Uploader & OAuth Module for StreamClipBot.

Handles:
1. Google OAuth 2.0 authentication from client_secrets.json -> token.json
2. Fetching connected channel details
3. Uploading vertical 9:16 MP4 shorts with titles, tags, and descriptions
"""

import os
import sys
import time
import shutil
import json
import logging
import subprocess
import webbrowser
import urllib.parse
import wsgiref.simple_server
import wsgiref.util
from typing import Dict, List, Optional, Callable

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

try:
    from . import bot_config
except ImportError:
    import bot_config

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

HERE = os.path.dirname(os.path.abspath(__file__))
BOT_ROOT = bot_config.ENGINE_DIR
PROJECT_DIR = bot_config.PROJECT_DIR
CREDENTIALS_DIR = bot_config.CREDENTIALS_DIR
TOKEN_FILE = os.path.join(BOT_ROOT, "token.json")
DEFAULT_CLIENT_SECRETS = os.path.join(BOT_ROOT, "client_secrets.json")


def _is_valid_client_secrets(path: str) -> bool:
    """Return True if path contains a real (non-placeholder) Google OAuth client config."""
    if not path or not os.path.isfile(path):
        return False
    if path.lower().endswith(".example.json"):
        return False
    data = bot_config.read_json_file(path)
    if not data:
        return False
    block = data.get("installed") or data.get("web")
    if not isinstance(block, dict):
        return False
    client_id = block.get("client_id", "")
    client_secret = block.get("client_secret", "")
    if bot_config.is_placeholder(client_id) or bot_config.is_placeholder(client_secret):
        return False
    return True


def open_browser_url(url: str) -> bool:
    """Robustly open a URL in the user's default browser on Windows/macOS/Linux without cmd.exe '&' truncation."""
    if not url:
        return False
    if os.name == "nt":
        try:
            os.startfile(url)  # Win32 ShellExecuteW handles long URLs and '&' natively
            return True
        except Exception:
            pass
    try:
        if webbrowser.open(url, new=1, autoraise=True):
            return True
    except Exception:
        pass
    if os.name == "nt":
        try:
            escaped = url.replace("'", "''")
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-Command", f"Start-Process -FilePath '{escaped}'"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
            return True
        except Exception:
            pass
    return False


def _save_and_mirror_token(creds_json: str, primary_path: Optional[str] = None) -> str:
    """Persist token.json to credentials/ and mirror into engine/ so CLI + Desktop + Studio stay in sync."""
    save_path = get_writable_token_path(primary_path)
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    with open(save_path, "w", encoding="utf-8") as token_out:
        token_out.write(creds_json)

    for target in (
        os.path.join(CREDENTIALS_DIR, "token.json"),
        os.path.join(BOT_ROOT, "token.json"),
    ):
        try:
            if os.path.abspath(target) != os.path.abspath(save_path):
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(save_path, target)
        except Exception:
            pass
    return save_path


class _ReusableWSGIServer(wsgiref.simple_server.WSGIServer):
    allow_reuse_address = True


class _QuietWSGIHandler(wsgiref.simple_server.WSGIRequestHandler):
    def log_message(self, format, *args):
        # Never write HTTP logs to stdout/stderr (pythonw sets them to None; cli_worker reserves stdout for JSON)
        pass


def _pick_oauth_bind_port(secrets_data: Dict) -> int:
    """Pick port=0 for installed desktop OAuth apps, or an explicit localhost port if client is configured as 'web'."""
    if isinstance(secrets_data.get("installed"), dict):
        return 0
    web_cfg = secrets_data.get("web")
    if isinstance(web_cfg, dict):
        for uri in web_cfg.get("redirect_uris") or []:
            try:
                parsed = urllib.parse.urlparse(str(uri))
                if parsed.hostname in ("localhost", "127.0.0.1") and parsed.port:
                    return int(parsed.port)
            except Exception:
                continue
        return 8080
    return 0


def run_resilient_oauth_flow(
    secrets_file: str,
    scopes: Optional[List[str]] = None,
    on_auth_url: Optional[Callable[[str], None]] = None,
    timeout_seconds: int = 180,
    should_cancel: Optional[Callable[[], bool]] = None,
    open_browser: Optional[bool] = None,
) -> Credentials:
    """Run local loopback Google OAuth with /favicon.ico safety, explicit timeout, and immediate URL callback."""
    secrets_data = bot_config.read_json_file(secrets_file) or {}
    if not _is_valid_client_secrets(secrets_file):
        raise ValueError(
            "Invalid or placeholder client_secrets.json. Download your Google Cloud OAuth 2.0 Desktop App JSON first."
        )

    use_scopes = list(scopes or SCOPES)
    flow = InstalledAppFlow.from_client_secrets_file(secrets_file, use_scopes)
    requested_port = _pick_oauth_bind_port(secrets_data)

    state: Dict[str, Optional[str]] = {"uri": None, "done": None}

    def wsgi_app(environ, start_response):
        path = environ.get("PATH_INFO", "/")
        query = environ.get("QUERY_STRING", "")
        params = urllib.parse.parse_qs(query)

        if "code" in params or "error" in params:
            state["uri"] = wsgiref.util.request_uri(environ)
            state["done"] = "1"
            is_err = "error" in params
            title = "Authorization Failed" if is_err else "YouTube Connected!"
            subtitle = (
                f"Google OAuth returned error: {params.get('error', ['unknown'])[0]}. You can close this tab."
                if is_err
                else "StreamClipBot received your authorization code. You can close this tab and return to the app."
            )
            color = "#DC2626" if is_err else "#15803D"
            html = (
                "<!doctype html><html><head><meta charset='utf-8'>"
                f"<title>{title}</title></head>"
                "<body style='font-family:Segoe UI,Arial,sans-serif;background:#F3F6F3;color:#141A15;"
                "display:flex;align-items:center;justify-content:center;height:90vh;margin:0;'>"
                "<div style='background:#FFFFFF;border:1px solid #DCE5DC;border-radius:14px;"
                "padding:32px 36px;max-width:460px;text-align:center;box-shadow:0 8px 28px rgba(0,0,0,0.06);'>"
                f"<h2 style='margin:0 0 10px;color:{color};'>{title}</h2>"
                f"<p style='margin:0;color:#47544A;line-height:1.5;'>{subtitle}</p>"
                "</div></body></html>"
            ).encode("utf-8")
            start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
            return [html]

        if path == "/favicon.ico":
            start_response("204 No Content", [])
            return [b""]

        start_response("200 OK", [("Content-Type", "text/plain; charset=utf-8")])
        return [b"StreamClipBot OAuth listener active. Waiting for authorization redirect..."]

    try:
        server = wsgiref.simple_server.make_server(
            "localhost",
            requested_port,
            wsgi_app,
            server_class=_ReusableWSGIServer,
            handler_class=_QuietWSGIHandler,
        )
    except OSError as exc:
        if requested_port != 0:
            server = wsgiref.simple_server.make_server(
                "localhost",
                0,
                wsgi_app,
                server_class=_ReusableWSGIServer,
                handler_class=_QuietWSGIHandler,
            )
        else:
            raise RuntimeError(f"Could not bind localhost OAuth callback server: {exc}") from exc

    server.timeout = 0.5
    try:
        flow.redirect_uri = f"http://localhost:{server.server_port}/"
        auth_url, _ = flow.authorization_url(
            prompt="consent",
            access_type="offline",
            include_granted_scopes="true",
        )

        if on_auth_url is not None:
            try:
                on_auth_url(auth_url)
            except Exception:
                pass

        should_open = open_browser
        if should_open is None:
            should_open = os.environ.get("STREAMCLIPBOT_FLUTTER_OPENS_BROWSER", "") != "1"
        if should_open:
            open_browser_url(auth_url)

        deadline = time.monotonic() + max(15, int(timeout_seconds))
        while not state["done"]:
            if should_cancel is not None and should_cancel():
                raise RuntimeError("YouTube authorization was cancelled.")
            if time.monotonic() > deadline:
                raise TimeoutError(
                    f"Timed out after {timeout_seconds}s waiting for Google sign-in redirect. "
                    "Use the copied OAuth link in your browser and ensure http://localhost redirects are allowed."
                )
            server.handle_request()

        callback_uri = state["uri"] or ""
        parsed_cb = urllib.parse.urlparse(callback_uri)
        cb_params = urllib.parse.parse_qs(parsed_cb.query)
        if "error" in cb_params:
            err = cb_params["error"][0]
            desc = cb_params.get("error_description", [""])[0]
            raise RuntimeError(f"Google OAuth declined/failed ({err}){(': ' + desc) if desc else ''}")

        prev_relax = os.environ.get("OAUTHLIB_RELAX_TOKEN_SCOPE")
        os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = "1"
        try:
            auth_response = callback_uri.replace("http://", "https://", 1)
            flow.fetch_token(authorization_response=auth_response)
        finally:
            if prev_relax is None:
                os.environ.pop("OAUTHLIB_RELAX_TOKEN_SCOPE", None)
            else:
                os.environ["OAUTHLIB_RELAX_TOKEN_SCOPE"] = prev_relax

        return flow.credentials
    finally:
        try:
            server.server_close()
        except Exception:
            pass


def connect_youtube_interactive(
    client_secrets_path: Optional[str] = None,
    token_path: Optional[str] = None,
    on_auth_url: Optional[Callable[[str], None]] = None,
    timeout_seconds: int = 180,
) -> Credentials:
    """Perform a fresh interactive browser OAuth flow and save/mirror token.json."""
    secrets_file = find_client_secrets_file(client_secrets_path)
    if not secrets_file:
        raise FileNotFoundError(
            f"No valid Google client_secrets.json found. Please import it into {CREDENTIALS_DIR}."
        )
    creds = run_resilient_oauth_flow(
        secrets_file=secrets_file,
        scopes=SCOPES,
        on_auth_url=on_auth_url,
        timeout_seconds=timeout_seconds,
    )
    _save_and_mirror_token(creds.to_json(), token_path)
    return creds





def find_client_secrets_file(custom_path: Optional[str] = None) -> Optional[str]:
    """Finds a valid Google client_secrets JSON file in ENGINE_DIR, credentials/, or PROJECT_DIR."""
    if custom_path and _is_valid_client_secrets(custom_path):
        return custom_path

    candidates: List[str] = []
    search_dirs = [BOT_ROOT, CREDENTIALS_DIR, PROJECT_DIR]
    for directory in search_dirs:
        if os.path.isdir(directory):
            for fname in os.listdir(directory):
                if fname.startswith("client_secret") and fname.endswith(".json") and not fname.endswith(".example.json"):
                    candidates.append(os.path.join(directory, fname))
        candidates.append(os.path.join(directory, "client_secrets.json"))
        candidates.append(os.path.join(directory, "client_secret.json"))

    seen = set()
    for candidate in candidates:
        norm = os.path.normcase(os.path.abspath(candidate))
        if norm in seen:
            continue
        seen.add(norm)
        if _is_valid_client_secrets(candidate):
            return candidate
    return None


def find_token_file(custom_path: Optional[str] = None) -> Optional[str]:
    """Finds an existing OAuth token.json in custom_path, ENGINE_DIR, credentials/, or PROJECT_DIR."""
    if custom_path and os.path.isfile(custom_path) and os.path.getsize(custom_path) > 0:
        return custom_path
    return bot_config.find_file("token.json", check_project_root=True)


def get_writable_token_path(custom_path: Optional[str] = None) -> str:
    """Determines where to persist OAuth token.json."""
    if custom_path:
        return custom_path
    existing = find_token_file()
    if existing:
        return existing
    if os.path.isdir(CREDENTIALS_DIR):
        return os.path.join(CREDENTIALS_DIR, "token.json")
    return TOKEN_FILE


def get_credentials(
    client_secrets_path: Optional[str] = None,
    interactive: bool = True,
    token_path: Optional[str] = None,
) -> Optional[Credentials]:
    """Loads existing token.json or runs the local browser OAuth flow."""
    creds = None
    resolved_token = find_token_file(token_path)
    if resolved_token:
        try:
            creds = Credentials.from_authorized_user_file(resolved_token, SCOPES)
        except Exception as e:
            logger.warning(f"Failed to load existing token.json: {e}")
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                save_path = resolved_token or get_writable_token_path(token_path)
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                with open(save_path, "w", encoding="utf-8") as token_out:
                    token_out.write(creds.to_json())
                return creds
            except Exception as e:
                logger.warning(f"Could not refresh token: {e}")
                creds = None

        if not creds and interactive:
            secrets_file = find_client_secrets_file(client_secrets_path)
            if not secrets_file:
                raise FileNotFoundError(
                    f"No Google client_secrets.json file found. Please place your client_secrets.json in {CREDENTIALS_DIR} or {BOT_ROOT}."
                )

            creds = run_resilient_oauth_flow(secrets_file=secrets_file, scopes=SCOPES)
            _save_and_mirror_token(creds.to_json(), token_path)

    return creds


def get_channel_info(creds: Optional[Credentials] = None) -> Optional[Dict]:
    """Retrieves authenticated YouTube channel snippet (name, ID, thumbnail)."""
    try:
        credentials = creds or get_credentials(interactive=False)
        if not credentials:
            return None

        youtube = build("youtube", "v3", credentials=credentials)
        resp = youtube.channels().list(mine=True, part="snippet,statistics").execute()
        items = resp.get("items", [])
        if not items:
            return None

        item = items[0]
        snippet = item.get("snippet", {})
        stats = item.get("statistics", {})
        return {
            "channel_id": item.get("id"),
            "title": snippet.get("title", "My YouTube Channel"),
            "custom_url": snippet.get("customUrl", ""),
            "subscriber_count": stats.get("subscriberCount", "0"),
            "video_count": stats.get("videoCount", "0"),
            "thumbnail": snippet.get("thumbnails", {}).get("default", {}).get("url", ""),
        }
    except Exception as e:
        logger.error(f"Error fetching channel info: {e}")
        return None


def get_authenticated_channel_info(client_secrets_path: Optional[str] = None, token_path: Optional[str] = None) -> Optional[Dict]:
    """Compatibility alias for get_channel_info."""
    try:
        creds = get_credentials(client_secrets_path=client_secrets_path, interactive=False, token_path=token_path)
        return get_channel_info(creds)
    except Exception:
        return None


def get_authenticated_service(client_secrets_path: Optional[str] = None, token_path: Optional[str] = None, interactive: bool = True):
    """Returns an authorized YouTube service instance."""
    creds = get_credentials(client_secrets_path=client_secrets_path, interactive=interactive, token_path=token_path)
    if not creds:
        return None
    return build("youtube", "v3", credentials=creds)


def upload_short_to_youtube(
    video_path: str,
    title: str,
    description: str,
    tags: Optional[list] = None,
    privacy_status: str = "public",
    category_id: str = "20",  # 20 = Gaming
    progress_callback: Optional[Callable[[float, str], None]] = None,
    client_secrets_path: Optional[str] = None,
    token_path: Optional[str] = None,
) -> Dict:
    """Uploads a vertical 9:16 video as a YouTube Short.

    Args:
        video_path: Absolute path to the .mp4 file.
        title: Title of the short (up to 100 characters).
        description: Description text (automatically appends #Shorts).
        tags: List of tag strings.
        privacy_status: 'public', 'unlisted', or 'private'.
        category_id: YouTube category ('20' for Gaming).
        progress_callback: Optional func(fraction, status_msg).

    Returns:
        Dict with video_id, url, and snippet.
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    creds = get_credentials(client_secrets_path=client_secrets_path, interactive=False, token_path=token_path)
    if not creds:
        raise PermissionError("Not authenticated with YouTube. Please connect your Google JSON file first.")

    youtube = build("youtube", "v3", credentials=creds)

    # Clean and format title & description for Shorts
    clean_title = title.strip()
    if len(clean_title) > 90:
        clean_title = clean_title[:87] + "..."
    if "#Shorts" not in clean_title and "#shorts" not in clean_title:
        clean_title = f"{clean_title} #Shorts"

    cfg = bot_config.load_bot_config()
    cfg_tags = cfg.get("default_hashtags") or ["Shorts", "Viral", "Clips"]
    default_tags = list(dict.fromkeys([*cfg_tags, "Gaming"]))
    tag_list = tags or default_tags
    if "#shorts" not in description.lower():
        footer_tags = bot_config.format_hashtag_list(default_tags)
        description = f"{description}\n\n{footer_tags}"

    body = {
        "snippet": {
            "title": clean_title,
            "description": description,
            "tags": tag_list,
            "categoryId": category_id,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": privacy_status.lower(),
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(video_path, chunksize=1024 * 1024 * 2, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    if progress_callback:
        progress_callback(0.05, "Starting YouTube Short upload...")

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status and progress_callback:
            progress_callback(status.progress(), f"Uploading to YouTube: {int(status.progress() * 100)}%")

    video_id = response.get("id")
    short_url = f"https://youtube.com/shorts/{video_id}"
    watch_url = f"https://www.youtube.com/watch?v={video_id}"

    if progress_callback:
        progress_callback(1.0, f"Uploaded! {short_url}")

    return {
        "video_id": video_id,
        "short_url": short_url,
        "watch_url": watch_url,
        "title": clean_title,
        "privacy": privacy_status,
        "response": response,
    }
