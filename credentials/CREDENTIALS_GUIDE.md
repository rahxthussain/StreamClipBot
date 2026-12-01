# Credentials & Configuration Setup Guide

StreamClipBot never ships with pre-configured API keys, OAuth tokens, or account cookies.
Follow the sections below to connect your own YouTube, Instagram, and optional `yt-dlp` credentials.

> **Security Note:** Never commit real `client_secrets.json`, `token.json`, `instagram_credentials.json`, `cookies.txt`, `channel_cache.json`, `instagram_cache.json`, or `config.json` files to version control. Local credentials live in this `credentials/` directory (or inside `engine/` for standalone/Kaggle deployments).

---

## 1. YouTube Data API v3 (`client_secrets.json` -> `token.json`)

To upload YouTube Shorts automatically, create your own free Google Cloud OAuth 2.0 credentials in **Testing** mode (no Google app verification required for personal use):

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a new project (e.g., `StreamClipBot`).
2. Go to **APIs & Services -> Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Go to **APIs & Services -> OAuth consent screen**:
   - Choose **External** user type and click **Create**.
   - Fill in App Name, User Support Email, and Developer Contact Email.
   - Under **Scopes**, add:
     - `https://www.googleapis.com/auth/youtube.upload`
     - `https://www.googleapis.com/auth/youtube.readonly`
   - Leave Publishing Status in **Testing** mode.
   - Under **Test users**, click **+ ADD USERS** and add the exact Google/YouTube email address you will sign in with. *(Skipping this step causes Error 403 `access_denied` during login.)*
4. Go to **APIs & Services -> Credentials -> + CREATE CREDENTIALS -> OAuth client ID**:
   - Application type: **Desktop app**.
   - Download the JSON file, rename it to `client_secrets.json`, and place it at:
     `credentials/client_secrets.json` *(see `client_secrets.example.json` for the expected structure)*.
5. Authorize your YouTube channel once locally to generate `token.json`:
   ```bash
   python engine/cli_worker.py --action connect_youtube
   ```
   A browser window will open. Sign in with your Test User Google account and approve access. Your refreshable token is saved as `token.json`.
6. Verify your connection at any time:
   ```bash
   python engine/cli_worker.py --action check_auth
   ```

---

## 2. Instagram Reels Graph API (Optional)

To auto-publish Reels via Meta's official Graph API (no third-party hosting required):

1. Convert your Instagram account to a **Professional (Business or Creator)** account and link it to a **Facebook Page**.
2. Create an app at [Meta for Developers](https://developers.facebook.com/) (type: **Business** or **Other -> Business**), and add the **Instagram Graph API** / **Facebook Login for Business** products.
3. Using the **Graph API Explorer**, generate a User Access Token with these permissions:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_show_list`
   - `pages_read_engagement`
4. Exchange the short-lived token for a 60-day long-lived token, then query `/me/accounts` to get your `page_id` and `/{page_id}?fields=instagram_business_account` to get your `ig_user_id`.
5. Copy `instagram_credentials.example.json` to `credentials/instagram_credentials.json` and fill in your values (or set `IG_USER_ID`, `IG_ACCESS_TOKEN`, `IG_USERNAME`, `IG_NAME`, and `PAGE_ID` environment variables).
6. Verify your Instagram connection:
   ```bash
   python engine/cli_worker.py --action check_insta
   ```

---

## 3. Optional `yt-dlp` Cookies (`cookies.txt`)

When downloading streams from cloud environments (such as Kaggle) or accessing age-restricted VODs, YouTube may prompt *"Sign in to confirm you're not a bot"*.

- **Use a dedicated spare Google account** — never export cookies from your primary YouTube creator channel.
- Open a private/incognito browser window, sign in to the spare account on YouTube, export cookies in Netscape format (`cookies.txt`), and save the file to:
  `credentials/cookies.txt` *(or `engine/cookies.txt` for standalone/Kaggle runs)*.
- Close the incognito window without signing out so the session cookies remain valid.

---

## 4. Branding & Hashtags (`config.json`)

Copy `config.example.json` in the project root to `config.json` (or `engine/config.json`) to customize:
- `brand_handle`: Your `@handle` without `@` (leave empty `""` to omit follow CTAs in captions).
- `channel_niche`: Your channel topic/niche (default: `"Gaming & Highlights"`).
- `default_hashtags`: Fallback hashtag list (default: `["Shorts", "Viral", "Clips"]`).
- `instagram_footer`: Custom footer line for Instagram captions (overrides the default follow CTA when set).
