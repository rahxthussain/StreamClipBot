<p align="left">
  <img src="assets/logo.png" width="76" alt="StreamClipBot Logo" />
</p>

# StreamClipBot

![License: MIT](https://img.shields.io/badge/License-MIT-15803D.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-16A34A.svg)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Kaggle%20Cloud-141A15.svg)
![Framing](https://img.shields.io/badge/9%3A16%20Framing-YuNet%20%2B%20FFmpeg-65A30D.svg)
![UI](https://img.shields.io/badge/Theme-Volt%20Dark%20Studio-84CC16.svg)

**StreamClipBot** is an open-source automated highlight clipper and vertical short-form publisher for Twitch, Kick, and YouTube VODs/livestreams. It discovers high-energy moments, transcribes word-level kinetic captions with `faster-whisper`, frames zero-distortion `9:16` layouts via OpenCV YuNet facecam detection, and optionally publishes directly to **YouTube Shorts** and **Instagram Reels** — either locally on **Windows** or completely in the cloud via **Kaggle 0-Home-Data Mode**.

---

## Key Features

- **Dual Operating Modes**
  - **Windows Local Mode:** Run headless worker pipelines directly on your PC or through the Flutter Windows desktop dashboard (`run_streamclipbot.bat`).
  - **Kaggle Cloud 0-Home-Data Mode:** Package the engine into `build/StreamClipBot_Cloud.zip` via **StreamClipBot Studio** (`open_kaggle_studio.bat`) and run downloading, Whisper transcription, and FFmpeg rendering on Kaggle servers.
- **3 Launch Modes**
  - **Topic Autopilot:** Automatically discovers top-performing streams for any niche (`Gaming Highlights`, `Valorant`, `Minecraft`, `Podcast Clips`, `Esports`, etc.).
  - **From Link (URL):** Clip any Twitch VOD, Kick stream, or YouTube URL starting at a custom timestamp.
  - **Preview Top Streams:** Inspect discovered streams and view counts before committing to an autopilot run.
- **Smart Zero-Distortion 9:16 Framing**
  - Auto-detects streamer facecams with `face_detection_yunet_2023mar.onnx` (`Split Stack` when a facecam is detected, `Cinematic Blur Canvas` or `Pro Fullscreen 9:16` when absent).
- **Kinetic Captions & Virality Packaging**
  - Word-by-word bouncing captions via `faster-whisper` plus hook/title heuristics adapted from `youtube-agent-skill`.
- **Volt Dark Desktop UI (Flutter App + StreamClipBot Studio)**
  - Unified dark obsidian-carbon & neon-lime workspace across both the native Windows Flutter desktop dashboard (`desktop_app/`) and the lightweight CustomTkinter **StreamClipBot Studio** (`kaggle_studio/`).
  - Supports one-click `client_secrets.json` and `instagram_credentials.json` import, resilient browser Google OAuth with **Open Browser / Copy OAuth Link** fallback, optional spare-account `cookies.txt`, live account verification, copy-paste Kaggle notebook cells, and POSIX-safe `StreamClipBot_Cloud.zip` packaging.

---

## Screenshots

### Autopilot Studio & Live Highlight Telemetry
![StreamClipBot Autopilot Studio](docs/screenshots/autopilot-studio.jpg)

### Live Console & Engine Diagnostics
![StreamClipBot Live Console](docs/screenshots/live-console.png)

---

## Repository Structure

```text
StreamClipBot/
├── kaggle_studio/              # StreamClipBot Studio UI, OAuth & Cloud ZIP packager
│   ├── kaggle_studio_app.py    # CustomTkinter Volt Dark Studio GUI
│   ├── token_manager.py        # Portable credential manager & POSIX ZIP builder CLI
│   └── code_templates.py       # Self-contained Kaggle notebook cell generator
├── engine/                     # Core Python clipping & upload engine
│   ├── cli_worker.py           # Headless JSON-streaming worker entrypoint
│   ├── models/                 # YuNet ONNX facecam detector
│   ├── scripts/                # Clipping, layout, virality, YT & IG upload modules
│   └── skills/                 # youtube-agent-skill templates & linters
├── desktop_app/                # Flutter Windows desktop client source
├── credentials/                # Local OAuth secrets/tokens (gitignored)
├── docs/                       # Documentation & Kaggle Cloud walkthrough
│   └── KAGGLE_GUIDE.md
├── setup_windows.bat           # Portable Windows venv + pip + FFmpeg checker
├── open_kaggle_studio.bat      # Portable launcher for StreamClipBot Studio
├── run_streamclipbot.bat       # Portable launcher for app\StreamClipBot.exe
├── requirements.txt
└── LICENSE
```

---

## Quick Start

### Prerequisites

- **Python 3.10+** (with `pip` and `venv`)
- **FFmpeg** available in `PATH` for local Windows rendering (pre-installed on Kaggle)
- Optional: **Node.js** or **Deno** for `yt-dlp` YouTube JS runtime extraction

### 1. Setup on Windows

Clone the repository and run the portable setup script:

```bat
git clone https://github.com/rahxthussain/StreamClipBot.git
cd StreamClipBot
setup_windows.bat
```

This creates `.venv\`, installs `requirements.txt`, initializes `credentials/`, `outputs/`, `work/`, and `build/`, and checks for `ffmpeg`.

### 2. Option A — Kaggle Cloud 0-Home-Data Mode (Recommended)

1. Launch **StreamClipBot Studio**:
   ```bat
   open_kaggle_studio.bat
   ```
2. In **1. Setup & Accounts**:
   - Click **Import client_secrets.json** and select your Google OAuth Desktop JSON.
   - Click **Generate Fresh YouTube Token** and authorize your channel in the browser.
   - Optionally fill in **Branding & Default Niche** (`config.json`), **Instagram Reels Graph API**, or **YT Download Cookies**.
3. Click **Build Cloud ZIP** (outputs `build/StreamClipBot_Cloud.zip`).
4. Upload `build/StreamClipBot_Cloud.zip` to Kaggle as a **Private Dataset**, attach it to a **Private Kaggle Notebook** with **Internet ON**, and paste Cells 1–4 from the Studio's right-hand Dark Code Inspector.

See the full walkthrough in [docs/KAGGLE_GUIDE.md](docs/KAGGLE_GUIDE.md).

### 3. Option B — Windows Desktop App / Local Engine

- If you have the packaged Windows binary inside `app\StreamClipBot.exe` (or built `desktop_app/` with Flutter):
  ```bat
  run_streamclipbot.bat
  ```
- Or run the headless Python worker directly:
  ```bat
  .venv\Scripts\python.exe engine\cli_worker.py --action auto_topic --topic "Gaming Highlights" --autopilot --privacy unlisted
  ```

---

## Credential Setup Guide

### YouTube Data API v3 (`client_secrets.json` → `token.json`)

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a project.
2. Enable **YouTube Data API v3**.
3. Configure the **OAuth consent screen** (External → add your Google account under **Test users** while in Testing mode).
4. Go to **Credentials → Create Credentials → OAuth client ID → Desktop app** and download the JSON file.
5. In **StreamClipBot Studio → 1. Setup & Accounts**, click **Import client_secrets.json** and then **Generate Fresh YouTube Token**.

### Instagram Reels Graph API (Optional)

1. Requires an **Instagram Professional (Creator/Business)** account linked to a Facebook Page and a Meta App with `instagram_basic` and `instagram_content_publish` permissions.
2. In **Connections & Keys** (or **StreamClipBot Studio → 1. Setup & Accounts**), click **Import `instagram_credentials.json`** or enter your `IG User ID`, `Access Token`, optional `Username`, `Display Name`, and `Facebook Page ID`, then click **Save** / **Verify Live**.

See [credentials/CREDENTIALS_GUIDE.md](credentials/CREDENTIALS_GUIDE.md) and [config.example.json](config.example.json) for template schemas and detailed cloud console walkthroughs.

### CLI Automation (`token_manager.py`)

External scripts and tooling can inspect status or package the Cloud ZIP headlessly:

```bash
python kaggle_studio/token_manager.py --summary
python kaggle_studio/token_manager.py --sync
python kaggle_studio/token_manager.py --build-zip
```

---

## Security & Privacy

- `.gitignore` excludes all local credentials (`credentials/*.json` except `*.example.json`, `token.json`, `cookies.txt`, `config.json`, `channel_cache.json`, `instagram_cache.json`, `build/*.zip`, `outputs/`, and `work/`).
- `token_manager.py --build-zip` **never** includes `cookies.txt`, `channel_cache.json`, `instagram_cache.json`, `outputs/`, `work/`, or `.git/` inside `StreamClipBot_Cloud.zip`.
- Always keep Kaggle Datasets and Notebooks **Private** when credentials or cookies are present.

---

## Disclaimer, Author & License

- **Author:** Built & maintained by **[Rahat Hussain (@rahxthussain)](https://github.com/rahxthussain)**.
- **Fair Use & Platform Terms:** You are solely responsible for ensuring you have rights or permission to clip and publish source broadcasts, and for complying with YouTube, Instagram/Meta, Twitch, and Kick terms of service.
- **License:** Released under the [MIT License](LICENSE). Includes MIT-licensed components and workflow concepts from [youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill).
