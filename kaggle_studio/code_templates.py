"""
code_templates.py - Generates clean, neutral, self-contained Python cells
ready to copy-paste and run inside Kaggle notebooks.
Every generated cell parses cleanly as valid Python syntax.
"""

import json


def build_kaggle_bootstrap_code() -> str:
    """Generates the Step 1 Kaggle setup cell (upgrade yt-dlp + extract dataset + copy cookies/config)."""
    return '''# ==========================================================
# [STEP 1] KAGGLE CLOUD SETUP (Run Once Per Session)
# ==========================================================
import glob
import os
import shutil
import subprocess
import sys

# 1) Install/upgrade required Python packages (auto-upgrades yt-dlp)
subprocess.check_call([
    sys.executable, "-m", "pip", "install", "-q", "--upgrade",
    "yt-dlp", "faster-whisper", "requests",
    "google-api-python-client", "google-auth-oauthlib",
])

# 2) Copy unzipped engine files from /kaggle/input/ to writable /kaggle/working/engine
src = glob.glob("/kaggle/input/**/cli_worker.py", recursive=True)
if src:
    dataset_dir = os.path.dirname(src[0])
    dst = "/kaggle/working/engine"
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(dataset_dir, dst)

    # Copy cookies.txt if mounted in a separate private Kaggle input dataset
    dst_ck = os.path.join(dst, "cookies.txt")
    if not os.path.isfile(dst_ck):
        for ck in glob.glob("/kaggle/input/**/cookies.txt", recursive=True):
            if os.path.isfile(ck) and os.path.getsize(ck) > 0:
                shutil.copy2(ck, dst_ck)
                print("Copied mounted cookies.txt into writable engine directory.")
                break

    # Copy user config.json if mounted in /kaggle/input/
    dst_cfg = os.path.join(dst, "config.json")
    if not os.path.isfile(dst_cfg):
        for cfg in glob.glob("/kaggle/input/**/config.json", recursive=True):
            if os.path.isfile(cfg) and os.path.getsize(cfg) > 0:
                shutil.copy2(cfg, dst_cfg)
                break
    if os.path.isfile(dst_cfg):
        shutil.copy2(dst_cfg, "/kaggle/working/config.json")
        print("Loaded user config.json into Kaggle working directory.")

    print("StreamClipBot Engine ready at /kaggle/working/engine!")
    print("Files:", sorted(os.listdir(dst)))
else:
    print("Dataset files not found under /kaggle/input. Attach your StreamClipBot dataset first.")
'''


def _kaggle_compat_patch_block(include_worker_patches: bool = False) -> str:
    """Returns an idempotent Python block for Kaggle runtime compatibility."""
    lines = [
        "# Ensure youtube_uploader compatibility helpers exist",
        '_up_path = "/kaggle/working/engine/scripts/youtube_uploader.py"',
        "if os.path.exists(_up_path):",
        "    try:",
        '        with open(_up_path, "r", encoding="utf-8") as _f:',
        "            _src = _f.read()",
        '        if "def get_authenticated_channel_info" not in _src:',
        '            with open(_up_path, "a", encoding="utf-8") as _f:',
        '                _f.write("\\n\\ndef get_authenticated_channel_info(client_secrets_path=None, token_path=None):\\n    creds = get_credentials(client_secrets_path=client_secrets_path, interactive=False)\\n    return get_channel_info(creds)\\n\\ndef get_authenticated_service(client_secrets_path=None, token_path=None, interactive=True):\\n    creds = get_credentials(client_secrets_path=client_secrets_path, interactive=interactive)\\n    from googleapiclient.discovery import build\\n    return build(\'youtube\', \'v3\', credentials=creds)\\n")',
        "    except Exception:",
        "        pass",
    ]
    if include_worker_patches:
        lines.extend([
            "",
            "# Copy user-provided cookies.txt (if mounted in /kaggle/input) to writable engine dir",
            "import glob",
            "import shutil",
            '_ck_dst = "/kaggle/working/engine/cookies.txt"',
            "if not os.path.isfile(_ck_dst):",
            '    for _ck in glob.glob("/kaggle/input/**/cookies.txt", recursive=True):',
            "        if os.path.isfile(_ck) and os.path.getsize(_ck) > 0:",
            "            try:",
            "                shutil.copy2(_ck, _ck_dst)",
            "                break",
            "            except Exception:",
            "                pass",
            "",
            "# Suppress harmless FFmpeg libass emoji font warnings & wire cookies.txt if present",
            '_cw_path = "/kaggle/working/engine/cli_worker.py"',
            "if os.path.exists(_cw_path):",
            "    try:",
            '        with open(_cw_path, "r", encoding="utf-8") as _f:',
            "            _c = _f.read()",
            "        _changed = False",
            '        if \'"-loglevel", "warning"\' in _c:',
            '            _c = _c.replace(\'"-loglevel", "warning"\', \'"-loglevel", "error"\')',
            "            _changed = True",
            '        if "cookies.txt" not in _c and "_orig_ytdlp_cmd" not in _c and \'if __name__ == "__main__":\' in _c:',
            '            _hook = "\\n_orig_ytdlp_cmd = ytdlp_cmd\\ndef ytdlp_cmd(*args):\\n    _cmd = _orig_ytdlp_cmd(*args)\\n    for _p in (\'/kaggle/working/engine/cookies.txt\', os.path.join(ENGINE_DIR, \'cookies.txt\')):\\n        if os.path.isfile(_p) and os.path.getsize(_p) > 0:\\n            return [_cmd[0], \'--cookies\', _p] + _cmd[1:]\\n    return _cmd\\n\\n"',
            '            _c = _c.replace(\'if __name__ == "__main__":\', _hook + \'if __name__ == "__main__":\', 1)',
            "            _changed = True",
            "        if _changed:",
            '            with open(_cw_path, "w", encoding="utf-8") as _f:',
            "                _f.write(_c)",
            "    except Exception:",
            "        pass",
        ])
    return "\n".join(lines)


def _build_config_write_block(config_raw: str) -> str:
    """Returns Python code snippet that writes config.json if config_raw is non-empty."""
    clean_cfg = config_raw.strip()
    if not clean_cfg:
        return ""
    cfg_literal = json.dumps(clean_cfg)
    return "\n".join([
        "# Inject user branding & niche configuration (config.json)",
        f"user_config = {cfg_literal}",
        'for _cfg_dst in ("/kaggle/working/config.json", os.path.join("/kaggle/working/engine", "config.json")):',
        "    os.makedirs(os.path.dirname(_cfg_dst), exist_ok=True)",
        '    with open(_cfg_dst, "w", encoding="utf-8") as _cf:',
        "        _cf.write(user_config)",
        'print("Applied user config.json to Kaggle workspace.")',
    ])


def build_token_injection_code(
    token_raw: str,
    config_raw: str = "",
    secrets_raw: str = "",
    insta_raw: str = "",
) -> str:
    """Generates the Step 2 Kaggle cell injecting token.json and optional config.json."""
    clean_tok = token_raw.strip()
    clean_cfg = config_raw.strip()
    clean_sec = secrets_raw.strip()
    clean_ig = insta_raw.strip()

    if not clean_tok and not clean_cfg and not clean_sec and not clean_ig:
        return (
            "# ==========================================================\n"
            "# [STEP 2] YOUTUBE TOKEN & CONFIG INJECTION\n"
            "# ==========================================================\n"
            "# No local token.json or config.json found yet.\n"
            "# 1) Import your Google OAuth client_secrets.json in '1. Setup & Accounts'\n"
            "# 2) Click 'Generate Fresh YouTube Token'\n"
            "# 3) Optionally save Branding Settings (config.json)\n"
        )

    blocks = [
        "# ==========================================================",
        "# [STEP 2] INJECT CREDENTIALS & USER CONFIG INTO KAGGLE",
        "# ==========================================================",
        "import os",
        "",
        'ENGINE_DIR = "/kaggle/working/engine"',
        "os.makedirs(ENGINE_DIR, exist_ok=True)",
        "",
    ]

    if clean_sec:
        blocks.extend([
            f"client_secrets_json = {json.dumps(clean_sec)}",
            'with open(os.path.join(ENGINE_DIR, "client_secrets.json"), "w", encoding="utf-8") as f:',
            "    f.write(client_secrets_json)",
            'print("Applied client_secrets.json to Kaggle engine.")',
            "",
        ])

    if clean_tok:
        blocks.extend([
            f"fresh_token = {json.dumps(clean_tok)}",
            'with open(os.path.join(ENGINE_DIR, "token.json"), "w", encoding="utf-8") as f:',
            "    f.write(fresh_token)",
            "",
            "# Remove stale cache so Verify validates token.json live",
            'cache_file = os.path.join(ENGINE_DIR, "channel_cache.json")',
            "if os.path.exists(cache_file):",
            "    os.remove(cache_file)",
            "",
            _kaggle_compat_patch_block(include_worker_patches=False),
            "",
            'print("Fresh token.json applied to Kaggle engine!")',
        ])
    else:
        blocks.append('# Note: YouTube token.json not generated yet — generate it in Setup & Accounts to enable YouTube uploads.')

    if clean_ig:
        blocks.extend([
            "",
            f"instagram_creds_json = {json.dumps(clean_ig)}",
            'with open(os.path.join(ENGINE_DIR, "instagram_credentials.json"), "w", encoding="utf-8") as f:',
            "    f.write(instagram_creds_json)",
            'print("Applied optional instagram_credentials.json to Kaggle engine.")',
        ])

    if clean_cfg:
        blocks.extend([
            "",
            _build_config_write_block(clean_cfg),
        ])

    return "\n".join(blocks) + "\n"


def build_cookies_injection_code(cookies_raw: str) -> str:
    """Generates an optional Kaggle cell writing user-supplied yt-dlp cookies.txt."""
    clean_ck = cookies_raw.strip()
    if not clean_ck:
        return (
            "# ==========================================================\n"
            "# [OPTIONAL] YOUTUBE DOWNLOAD COOKIES (FOR KAGGLE BOT CHECK)\n"
            "# ==========================================================\n"
            "# No cookies.txt is loaded yet.\n"
            "#\n"
            "# TWO WAYS TO RUN ON KAGGLE WITHOUT BURNING HOME BANDWIDTH:\n"
            "#   Option A (Easiest - No cookies needed):\n"
            "#     Use 'From Link (URL)' in Launch Code Builder and paste a\n"
            "#     Twitch VOD or Kick URL. Kaggle clips & uploads to your\n"
            "#     connected YouTube / Instagram accounts via official APIs.\n"
            "#\n"
            "#   Option B (For YouTube Topic Autopilot on Kaggle):\n"
            "#     1. Sign into youtube.com in Chrome/Edge with a SPARE Google account.\n"
            "#     2. Export cookies.txt in Netscape format.\n"
            "#     3. Click 'Load YT cookies.txt' in Setup & Accounts, keep your\n"
            "#        Kaggle Notebook PRIVATE, then copy & run this generated cell.\n"
        )

    ck_literal = json.dumps(clean_ck + "\n")
    return f'''# ==========================================================
# [OPTIONAL AUTH] WRITE YT-DLP COOKIES TO KAGGLE ENGINE
# Keep this Kaggle Notebook PRIVATE while cookies are inside!
# ==========================================================
import os

ENGINE_DIR = "/kaggle/working/engine"
os.makedirs(ENGINE_DIR, exist_ok=True)

cookies_txt = {ck_literal}

ck_path = os.path.join(ENGINE_DIR, "cookies.txt")
with open(ck_path, "w", encoding="utf-8", newline="\\n") as f:
    f.write(cookies_txt)

print(f"Wrote YouTube auth cookies ({{os.path.getsize(ck_path)}} bytes) to {{ck_path}}")
'''


def build_verify_code(
    verify_yt: bool = True,
    verify_insta: bool = True,
    yt_label: str = "YouTube",
    ig_label: str = "Instagram",
) -> str:
    """Generates the Kaggle account verification cell with neutral dynamic labels."""
    if not verify_yt and not verify_insta:
        return "# Enable at least one platform (YouTube or Instagram) to generate verification code.\n"

    patch_block = _kaggle_compat_patch_block(include_worker_patches=False)
    lines = [
        "# ==========================================================",
        "# [STEP 3] VERIFY CONNECTED ACCOUNTS ON KAGGLE",
        "# ==========================================================",
        "import json",
        "import os",
        "import subprocess",
        "import sys",
        "",
        patch_block,
        "",
        'WORKER = "/kaggle/working/engine/cli_worker.py"',
        "",
        "def _run_check(action, label):",
        '    print(f"--- Checking {label} ---")',
        '    res = subprocess.run([sys.executable, WORKER, "--action", action], capture_output=True, text=True)',
        "    found = None",
        "    for line in res.stdout.splitlines():",
        "        line = line.strip()",
        "        print(line)",
        '        if line.startswith("{") and line.endswith("}"):',
        "            try:",
        "                obj = json.loads(line)",
        '                if obj.get("type") in ("auth_result", "insta_auth"):',
        "                    found = obj",
        "            except Exception:",
        "                pass",
        '    if found and found.get("connected"):',
        '        info = found.get("channel") or found.get("account") or {}',
        '        name = info.get("title") or info.get("name") or "Verified"',
        '        handle = info.get("custom_url") or info.get("username") or ""',
        '        suffix = f" ({handle})" if handle else ""',
        '        print(f"ONLINE: {label} -> {name}{suffix}\\n")',
        "    else:",
        '        print(f"NOT CONNECTED: {label} — Check credentials/token!\\n")',
        "",
    ]

    if verify_yt:
        lines.append(f'_run_check("check_auth", {json.dumps(yt_label)})')
    if verify_insta:
        lines.append(f'_run_check("check_insta", {json.dumps(ig_label)})')

    return "\n".join(lines) + "\n"


def build_launch_code(
    mode: str,
    topic: str,
    stream_url: str,
    start_time: str,
    engine_key: str,
    template_label: str,
    window_sec: int,
    cooldown_sec: int,
    max_cycles: int,
    privacy: str,
    upload_yt: bool,
    upload_insta: bool,
    config_raw: str = "",
) -> str:
    """
    Generates Kaggle launch code for:
      - 'auto_topic': Autonomous Topic Discovery & Autopilot
      - 'loop': Direct Stream Link / URL Autopilot
      - 'search_topic': Search & Preview top streams for a topic
    """
    patch_block = _kaggle_compat_patch_block(include_worker_patches=True)
    cfg_block = _build_config_write_block(config_raw)
    cfg_section = f"\n{cfg_block}\n" if cfg_block else ""

    if mode == "search_topic":
        topic_lit = json.dumps(topic.strip())
        return f'''# ==========================================================
# [PREVIEW] SEARCH TOP STREAMS FOR TOPIC
# ==========================================================
import json
import os
import subprocess
import sys

{patch_block}
{cfg_section}
TOPIC = {topic_lit}
print(f"Searching top streams for: {{TOPIC}} ...")

res = subprocess.run(
    [sys.executable, "/kaggle/working/engine/cli_worker.py", "--action", "search_topic", "--topic", TOPIC],
    capture_output=True, text=True,
)

parsed = None
for line in res.stdout.splitlines():
    line = line.strip()
    if line.startswith("{{") and line.endswith("}}"):
        try:
            obj = json.loads(line)
            if obj.get("type") == "topic_search_results":
                parsed = obj
        except Exception:
            pass

if parsed and parsed.get("success"):
    videos = parsed.get("videos", [])
    print(f"\\nFound {{len(videos)}} stream(s):\\n")
    for idx, v in enumerate(videos, 1):
        print(f"#{{idx}}. {{v.get('title')}}")
        print(f"    Uploader : {{v.get('uploader')}} | Views: {{v.get('view_count', 0):,}} | Duration: {{v.get('duration_str')}}")
        print(f"    URL      : {{v.get('url')}}\\n")
else:
    print("Search error:", res.stdout, res.stderr)
'''

    topic_lit = json.dumps(topic.strip())
    url_lit = json.dumps(stream_url.strip())
    start_lit = json.dumps(start_time.strip() or "00:00:00")
    tmpl_lit = json.dumps(template_label)

    targets = []
    if upload_yt:
        targets.append("YouTube Shorts")
    if upload_insta:
        targets.append("Instagram Reels")
    target_desc = " + ".join(targets) if targets else "Local Save Only"

    if mode == "auto_topic":
        mode_header = f"TOPIC AUTOPILOT: {topic.strip()}"
        action_args = [
            '    "--action", "auto_topic",',
            '    "--topic", TOPIC,',
        ]
        var_block = f"TOPIC = {topic_lit}"
    else:
        mode_header = "FROM LINK / DIRECT URL AUTOPILOT"
        action_args = [
            '    "--action", "loop",',
            '    "--url", STREAM_URL,',
            '    "--start", START_TIME,',
        ]
        var_block = f"STREAM_URL = {url_lit}\nSTART_TIME = {start_lit}"

    extra_flags = [
        '    "--headless",',
        '    "--autopilot",',
    ]
    if not upload_yt:
        extra_flags.append('    "--no-yt",')
    if upload_insta:
        extra_flags.append('    "--insta",')

    action_block = "\n".join(action_args)
    flags_block = "\n".join(extra_flags)

    return f'''# ==========================================================
# [STEP 4 - LAUNCH] {mode_header}
# Targets: {target_desc}
# ==========================================================
import json
import os
import subprocess
import sys

{patch_block}
{cfg_section}
{var_block}
ENGINE = {json.dumps(engine_key)}
TEMPLATE = {tmpl_lit}
WINDOW_SEC = {int(window_sec)}
COOLDOWN_SEC = {int(cooldown_sec)}
MAX_CYCLES = {int(max_cycles)}       # 0 = Continuous run
PRIVACY = {json.dumps(privacy)}

cmd = [
    sys.executable, "-u", "/kaggle/working/engine/cli_worker.py",
{action_block}
    "--engine", ENGINE,
    "--template", TEMPLATE,
    "--window", str(WINDOW_SEC),
    "--cooldown", str(COOLDOWN_SEC),
    "--max-cycles", str(MAX_CYCLES),
    "--privacy", PRIVACY,
{flags_block}
]

print(f"Starting StreamClipBot on Kaggle | Engine={{ENGINE}} | Targets={target_desc}\\n")

process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
for raw_line in process.stdout:
    line = raw_line.strip()
    if not line:
        continue
    # Suppress harmless FFmpeg libass emoji font fallback warnings
    if "fontselect:" in line or "[Parsed_ass" in line:
        continue
    if line.startswith("{{") and line.endswith("}}"):
        try:
            ev = json.loads(line)
            etype = ev.get("type", "")
            if etype == "log":
                print(f"[{{ev.get('level', 'INFO')}}] {{ev.get('message')}}")
            elif etype == "progress":
                print(f"Cycle #{{ev.get('cycle', 1)}}: {{ev.get('status')}} ({{int(ev.get('pct', 0) * 100)}}%)")
            elif etype in ("clip_done", "clip_ready"):
                c = ev.get("clip", {{}})
                print(f"CLIP READY: {{c.get('title')}} | YT={{c.get('youtube_url')}} | IG={{c.get('instagram_url')}}")
            elif etype == "error":
                print(f"ERROR: {{ev.get('message')}}")
            else:
                print(line)
            continue
        except Exception:
            pass
    print(line)

process.wait()
print(f"\\nEngine finished with exit code: {{process.returncode}}")
'''
