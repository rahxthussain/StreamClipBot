"""Shared configuration and credential path resolution for StreamClipBot."""

import json
import os
from typing import Any, Dict, List, Optional

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.dirname(SCRIPTS_DIR)
PROJECT_DIR = os.path.dirname(ENGINE_DIR)
CREDENTIALS_DIR = os.path.join(PROJECT_DIR, "credentials")

DEFAULT_HASHTAGS: List[str] = ["Shorts", "Viral", "Clips"]

DEFAULT_BOT_CONFIG: Dict[str, Any] = {
    "brand_handle": "",
    "channel_niche": "Gaming & Highlights",
    "default_hashtags": list(DEFAULT_HASHTAGS),
    "instagram_footer": "",
}

_PLACEHOLDER_VALUES = {
    "your_instagram_handle",
    "your display name",
    "your-google-cloud-project-id",
}


def is_placeholder(value: Any) -> bool:
    """Return True if a credential or config value is empty or an unedited template placeholder."""
    if not isinstance(value, str):
        return value is None
    cleaned = value.strip()
    if not cleaned:
        return True
    upper = cleaned.upper()
    if upper.startswith("YOUR_"):
        return True
    return cleaned.lower() in _PLACEHOLDER_VALUES


def normalize_handle(value: Any) -> str:
    """Normalize a social handle by stripping whitespace and leading '@'."""
    if is_placeholder(value):
        return ""
    return str(value).strip().lstrip("@").strip()


def _dedupe_paths(paths: List[str]) -> List[str]:
    seen = set()
    ordered: List[str] = []
    for path in paths:
        norm = os.path.normcase(os.path.abspath(path))
        if norm not in seen:
            seen.add(norm)
            ordered.append(path)
    return ordered


def candidate_paths(filename: str, check_project_root: bool = False) -> List[str]:
    """Return candidate paths checking both ENGINE_DIR and PROJECT_DIR/credentials."""
    paths = [
        os.path.join(ENGINE_DIR, filename),
        os.path.join(CREDENTIALS_DIR, filename),
    ]
    if check_project_root:
        paths.append(os.path.join(PROJECT_DIR, filename))
    return _dedupe_paths(paths)


def config_candidate_paths() -> List[str]:
    """Return candidate paths for config.json (PROJECT_DIR first, then ENGINE_DIR)."""
    return _dedupe_paths([
        os.path.join(PROJECT_DIR, "config.json"),
        os.path.join(ENGINE_DIR, "config.json"),
        os.path.join(CREDENTIALS_DIR, "config.json"),
    ])


def find_file(
    filename: str,
    check_project_root: bool = False,
    non_empty: bool = True,
) -> Optional[str]:
    """Locate an existing file across ENGINE_DIR, credentials/, and optional PROJECT_DIR."""
    for path in candidate_paths(filename, check_project_root=check_project_root):
        if os.path.isfile(path):
            if not non_empty or os.path.getsize(path) > 0:
                return path
    return None


def read_json_file(path: Optional[str]) -> Optional[Dict[str, Any]]:
    """Safely load a JSON object from disk, returning None on missing or invalid files."""
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _clean_hashtags(raw: Any) -> List[str]:
    if isinstance(raw, str):
        items = [part.strip() for part in raw.split(",")]
    elif isinstance(raw, list):
        items = [str(part).strip() for part in raw]
    else:
        items = []

    cleaned: List[str] = []
    seen = set()
    for item in items:
        tag = item.lstrip("#").strip()
        if not tag or tag.lower() in seen:
            continue
        seen.add(tag.lower())
        cleaned.append(tag)
    return cleaned or list(DEFAULT_HASHTAGS)


def load_bot_config() -> Dict[str, Any]:
    """Load config.json from PROJECT_DIR or ENGINE_DIR with env var and safe neutral fallbacks."""
    cfg: Dict[str, Any] = {
        "brand_handle": DEFAULT_BOT_CONFIG["brand_handle"],
        "channel_niche": DEFAULT_BOT_CONFIG["channel_niche"],
        "default_hashtags": list(DEFAULT_HASHTAGS),
        "instagram_footer": DEFAULT_BOT_CONFIG["instagram_footer"],
    }

    for path in config_candidate_paths():
        loaded = read_json_file(path)
        if loaded is not None:
            for key in ("brand_handle", "channel_niche", "instagram_footer"):
                if key in loaded and isinstance(loaded[key], str):
                    cfg[key] = loaded[key].strip()
            if "default_hashtags" in loaded:
                cfg["default_hashtags"] = _clean_hashtags(loaded["default_hashtags"])
            break

    env_handle = os.getenv("BOT_BRAND_HANDLE")
    if env_handle is not None and env_handle.strip():
        cfg["brand_handle"] = env_handle.strip()

    env_niche = os.getenv("BOT_CHANNEL_NICHE")
    if env_niche is not None and env_niche.strip():
        cfg["channel_niche"] = env_niche.strip()

    env_tags = os.getenv("BOT_DEFAULT_HASHTAGS")
    if env_tags is not None and env_tags.strip():
        cfg["default_hashtags"] = _clean_hashtags(env_tags)

    env_footer = os.getenv("BOT_INSTAGRAM_FOOTER")
    if env_footer is not None and env_footer.strip():
        cfg["instagram_footer"] = env_footer.strip()

    cfg["brand_handle"] = normalize_handle(cfg.get("brand_handle", ""))
    cfg["default_hashtags"] = _clean_hashtags(cfg.get("default_hashtags"))
    return cfg


def resolve_brand_handle(cli_override: Optional[str] = None) -> str:
    """Resolve creator handle from CLI, env, config.json, instagram_cache.json, or credentials."""
    override = normalize_handle(cli_override)
    if override:
        return override

    env_handle = normalize_handle(os.getenv("BOT_BRAND_HANDLE", ""))
    if env_handle:
        return env_handle

    cfg_handle = normalize_handle(load_bot_config().get("brand_handle", ""))
    if cfg_handle:
        return cfg_handle

    for filename in ("instagram_cache.json", "instagram_credentials.json"):
        for path in candidate_paths(filename):
            data = read_json_file(path)
            if data:
                handle = normalize_handle(data.get("username"))
                if handle:
                    return handle

    return normalize_handle(os.getenv("IG_USERNAME", ""))


def write_cache_file(filename: str, payload: Dict[str, Any]) -> None:
    """Write a runtime account cache file to ENGINE_DIR and credentials/ (if present)."""
    targets = [os.path.join(ENGINE_DIR, filename)]
    if os.path.isdir(CREDENTIALS_DIR):
        targets.append(os.path.join(CREDENTIALS_DIR, filename))
    for path in _dedupe_paths(targets):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
        except Exception:
            pass


def format_hashtag_list(tags: List[str], lowercase: bool = False) -> str:
    """Format a tag list into a deduplicated space-separated '#Tag' string."""
    formatted: List[str] = []
    seen = set()
    for raw in tags:
        clean = str(raw or "").strip().lstrip("#").replace(" ", "")
        if not clean:
            continue
        if lowercase:
            clean = clean.lower()
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        formatted.append(f"#{clean}")
    return " ".join(formatted)


def build_instagram_cta_footer(
    brand_handle: str = "",
    config: Optional[Dict[str, Any]] = None,
) -> str:
    """Return configured Instagram footer or follow CTA when brand_handle is set, else ''."""
    cfg = config if config is not None else load_bot_config()
    custom_footer = str(cfg.get("instagram_footer") or "").strip()
    if custom_footer:
        return custom_footer
    handle = normalize_handle(brand_handle)
    if handle:
        return f"👉 Follow @{handle} for daily viral moments!"
    return ""
