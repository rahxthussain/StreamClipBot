# StreamClipBot Kaggle Cloud Guide (0-Home-Data Mode)

Run StreamClipBot completely inside a **free Kaggle Notebook** so video downloading, Whisper speech transcription, facecam tracking, FFmpeg 9:16 rendering, and YouTube/Instagram uploading run on Kaggle cloud servers instead of your home internet connection.

---

## Why Use Kaggle Cloud Mode?

- **Zero Home Bandwidth Burn:** Large VODs/livestreams download and render inside `/kaggle/working/` on Kaggle servers.
- **Fast Transcription & Rendering:** Kaggle provides free multi-core CPUs and optional T4/P100 GPUs plus pre-installed FFmpeg.
- **Portable Packaging:** `StreamClipBot Studio` packages your engine, AI skills, YuNet face detector, and your local credentials into `build/StreamClipBot_Cloud.zip` using POSIX `/` paths required by Kaggle Linux.

---

## Security First (Read Before Uploading)

> [!CAUTION]
> Always set **both** your Kaggle Dataset and your Kaggle Notebook visibility to **Private** whenever `client_secrets.json`, `token.json`, `instagram_credentials.json`, or `cookies.txt` are attached.

- `StreamClipBot_Cloud.zip` intentionally **excludes** `cookies.txt`, `channel_cache.json`, `instagram_cache.json`, `outputs/`, `work/`, `.venv/`, and `.git/`.
- If you build the ZIP before importing credentials, `token_manager.py` still produces a clean engine-only `build/StreamClipBot_Cloud.zip` and lists which credential files were omitted.

---

## Step 1: Prepare Credentials in StreamClipBot Studio

Launch the studio UI on Windows:

```bat
open_kaggle_studio.bat
```

Or cross-platform with Python:

```bash
python kaggle_studio/kaggle_studio_app.py
```

Inside **1. Setup & Accounts**:

1. **YouTube OAuth (`client_secrets.json`):**
   - Click **Import client_secrets.json** and select your Google Cloud Desktop OAuth JSON file (validated for `"installed"` or `"web"` credentials and saved to `credentials/` & `engine/`).
   - Click **Generate Fresh YouTube Token** to authorize your channel in the browser. Once complete, your live channel title and handle appear in the readiness inspector.
2. **Branding & Default Niche (Optional):**
   - Enter your creator `@handle`, caption footer/CTA, and default niche (`Gaming Highlights`, `Valorant`, `Minecraft`, `Podcast Clips`, `Esports`, etc.).
   - Click **Save Branding Config (config.json)** to write `config.json` in the repository root.
3. **Instagram Reels Graph API (Optional):**
   - If you also want to cross-post Reels, fill in `IG User ID`, `Instagram Access Token`, `Username`, and `Display Name`, then click **Save Instagram Credentials**.
4. **YT Download Cookies (Optional):**
   - Only needed if Kaggle's shared datacenter IP triggers YouTube bot-checks during **Topic Autopilot**.
   - **Tip:** Twitch VODs and Kick links in **From Link (URL)** work without YouTube cookies.
   - If you need YouTube cookies, sign in with a **spare Google account**, export Netscape `cookies.txt`, and load it via **Load YT cookies.txt** (never bundled into `StreamClipBot_Cloud.zip`).

---

## Step 2: Build `StreamClipBot_Cloud.zip`

Click **Build Cloud ZIP** in the top bar (or go to **3. Verify & Cloud Package** → **Build StreamClipBot_Cloud.zip**), or run via CLI:

```bash
python kaggle_studio/token_manager.py --build-zip
```

This creates `build/StreamClipBot_Cloud.zip` containing:
- `cli_worker.py`
- `scripts/*.py`
- `skills/youtube-agent-skill/`
- `models/face_detection_yunet_2023mar.onnx`
- Your active local `client_secrets.json`, `token.json`, `instagram_credentials.json`, and `config.json` (only if configured)

---

## Step 3: Create Your Private Kaggle Dataset & Notebook

1. Open [kaggle.com/datasets](https://www.kaggle.com/datasets) → **New Dataset**.
2. Upload `build/StreamClipBot_Cloud.zip`.
3. Set visibility to **Private** and click **Create**.
4. Open [kaggle.com/code](https://www.kaggle.com/code) → **New Notebook**.
5. In the Notebook right sidebar:
   - Click **Add Input** → attach your **Private** StreamClipBot dataset.
   - Under **Session options**, turn **Internet** **ON**.
   - Confirm Notebook sharing is set to **Private**.

---

## Step 4: Copy & Run the 4 Generated Cells

Use the Dark Code Inspector on the right side of **StreamClipBot Studio** to copy each cell with 1 click:

### Cell 1 — Bootstrap (`1. Setup & Accounts` → `Step 1: Bootstrap`)
- Auto-upgrades `yt-dlp` and installs `faster-whisper`, `requests`, `google-api-python-client`, and `google-auth-oauthlib`.
- Copies the engine from `/kaggle/input/...` into writable `/kaggle/working/engine`.
- Automatically copies mounted `cookies.txt` or `config.json` if present under `/kaggle/input/`.

### Cell 2 — Token & Config Injection (`1. Setup & Accounts` → `Step 2: Token & Config`)
- Writes your fresh `token.json` and `config.json` directly into `/kaggle/working/engine/` (handy whenever you refresh tokens without re-uploading the Kaggle Dataset).
- *(Optional)* Switch to **Optional: YT Cookies** in the terminal toolbar if you want to inject spare-account `cookies.txt` directly into the private notebook.

### Cell 3 — Verify Accounts (`3. Verify & Cloud Package` → `Step 3: Verify Cell`)
- Runs `cli_worker.py --action check_auth` (and `check_insta` if enabled) live against Google/Meta APIs.
- Confirm you see `ONLINE:` before launching autopilot.

### Cell 4 — Launch Autopilot or From Link (`2. Launch Code Builder`)
Choose one of three modes:
- **Topic Autopilot:** Searches top viral streams for your topic/niche (`--action auto_topic`).
- **From Link (URL):** Processes a specific Twitch VOD, Kick stream, or YouTube URL from a chosen timestamp (`--action loop`).
- **Preview Top Streams:** Lists top discovered streams and URLs without downloading or uploading (`--action search_topic`).

The generated launch cell automatically filters out harmless FFmpeg `libass` emoji font warnings (`fontselect:` / `[Parsed_ass`) and prints clean cycle progress and uploaded Short/Reel URLs.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Dataset files not found under /kaggle/input` | Dataset not attached or session restarted | Re-attach your Private Dataset in Notebook **Add Input** and re-run Cell 1. |
| `Sign in to confirm you're not a bot` on YouTube source | Cloud datacenter IP flagged by `yt-dlp` | Use a **Twitch / Kick URL** in `From Link (URL)`, or load spare-account Netscape `cookies.txt` in Cell 2 / Private Dataset. |
| `uploadLimitExceeded` on YouTube | Channel hit YouTube Data API 24h upload cap | Clips remain saved in `/kaggle/working/outputs/`; retry after quota reset. |
| `Meta Dev Mode` / Subcode `5258005` on Instagram | Meta App in Development Mode hit API threshold | Disable Instagram Reels target for YouTube-only runs, or wait for rate limit reset. |
| `SyntaxError` or backslash archive warning on upload | Old ZIP built with Windows `\` separators | Rebuild using `token_manager.py --build-zip` (enforces POSIX `/`). |
