# Automated Daily Islamic Hadith Reels (10 Reels/Day)

Automatically creates **10 short (14–17s) Sahih Hadith Reels every day** in **Arabic + English + Bangla** with **wordless Islamic vocal background tunes** and publishes them to Instagram via the official **Meta Instagram Graph API** on a spaced-out daily schedule using **GitHub Actions**.

## Features
- **Authentic Sahih Hadiths**: Pulls verified Arabic, English, and Islamic Foundation Bangla text from Sahih al-Bukhari (`fawazahmed0/hadith-api`) with **465+ short Hadiths** and automatic deduplication (`state/posted_hadiths.json`).
- **Islamic Tune Only**: Uses 3 wordless Islamic vocal humming/Ahat tunes (`assets/audio/`) — zero singing lyrics, zero musical instruments, normalized to `-14 LUFS`.
- **Cinematic Visuals & Typography**: Rotates across 5 atmospheric 9:16 vertical scenes (`assets/scenes/`) with smooth Ken Burns motion and HarfBuzz-shaped `Amiri` + `Noto Serif Bengali` + `Noto Serif` cards.
- **Direct Resumable Upload**: Uploads local MP4s directly to Meta (`rupload.facebook.com`) — no external video hosting server required.
- **10x Daily Schedule (Bangladesh Peak Hours)**: Posts 1 reel at 7 AM, 9 AM, 11 AM, 1 PM, 3 PM, 5 PM, 6:30 PM, 8 PM, 9:30 PM, and 11 PM BST.

---

## One-Time Instagram Setup (~3 Minutes — Easiest Method)

You only need **ONE secret (`IG_ACCESS_TOKEN`)** — `IG_USER_ID` is automatically detected from your token!

### Step 1 — Make sure your Instagram account is Professional & Public (Free)
1. In the Instagram app: **Settings & Privacy → Account type and tools → Switch to professional account** (choose **Business** or **Creator**).
2. Make sure **Account privacy** is set to **Public** (not Private).

### Step 2 — Generate your `IG_ACCESS_TOKEN` on Meta for Developers
1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps/) (log in with Facebook and click **Get Started** if it's your first time).
2. Click **Create App**:
   - **Use case**: choose **Other** (or **Manage messaging & content on Instagram** if shown).
   - **App type**: choose **Business** → enter any app name (e.g., `Hadith Reels Bot`) → **Create App**.
3. Inside your App Dashboard, find **Instagram** and click **Set up**.
4. In the left sidebar, click **Instagram → API setup with Instagram login**.
5. Under **1. Generate access tokens**:
   - Click **Add account** (if asked, first add your Instagram username under **App roles → Roles → Add People → Instagram Tester**, then accept the invite in your Instagram app under **Settings → Website permissions → Apps and websites → Tester Invites**).
   - Click **Generate token** next to your Instagram account → log into Instagram → click **Allow**.
   - Check **"I understand"** and **Copy** the token (it starts with `IG...` and is valid for 60 days; just click **Generate token** again every ~55 days to renew).

### Step 3 — Paste `IG_ACCESS_TOKEN` into GitHub Secrets & Test!
1. Open your GitHub repo → **Settings → Secrets and variables → Actions**.
2. Under **Secrets**, click **New repository secret**:
   - Name: `IG_ACCESS_TOKEN`
   - Secret: paste your copied `IG...` token (no quotes or spaces)
   *(You do NOT need to add `IG_USER_ID` — the uploader auto-detects it from your token!)*
3. *(Optional)* Under **Variables**, add `IG_HANDLE` (e.g., `@yourpage`) for a watermark.
4. Go to the **Actions** tab → **Daily Islamic Hadith Reels (10/day)** → **Run workflow** with `dry_run = false` to publish your first live Reel!

---

## Local Usage

```bash
# Dry-run test (renders 1 reel locally without uploading)
python3 daily_runner.py --count 1 --dry-run

# Live upload of 1 reel (requires IG_USER_ID and IG_ACCESS_TOKEN env vars)
python3 daily_runner.py --count 1
```
