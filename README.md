# Automated Daily Islamic Hadith Reels (10 Reels/Day)

Automatically creates **10 short (14–17s) Sahih Hadith Reels every day** in **Arabic + English + Bangla** with **wordless Islamic vocal background tunes** and publishes them to Instagram via the official **Meta Instagram Graph API** on a spaced-out daily schedule using **GitHub Actions**.

## Features
- **Authentic Sahih Hadiths**: Pulls verified Arabic, English, and Islamic Foundation Bangla text from Sahih al-Bukhari (`fawazahmed0/hadith-api`) with **465+ short Hadiths** and automatic deduplication (`state/posted_hadiths.json`).
- **Islamic Tune Only**: Uses 3 wordless Islamic vocal humming/Ahat tunes (`assets/audio/`) — zero singing lyrics, zero musical instruments, normalized to `-14 LUFS`.
- **Cinematic Visuals & Typography**: Rotates across 5 atmospheric 9:16 vertical scenes (`assets/scenes/`) with smooth Ken Burns motion and HarfBuzz-shaped `Amiri` + `Noto Serif Bengali` + `Noto Serif` cards.
- **Direct Resumable Upload**: Uploads local MP4s directly to Meta (`rupload.facebook.com`) — no external video hosting server required.
- **10x Daily Schedule (Bangladesh Peak Hours)**: Posts 1 reel at 7 AM, 9 AM, 11 AM, 1 PM, 3 PM, 5 PM, 6:30 PM, 8 PM, 9:30 PM, and 11 PM BST.

---

## One-Time Instagram Setup (5–10 Minutes)

Instagram's official API requires a free **Instagram Business Account** linked to a **Facebook Page** and a **Meta Access Token**:

### Step 1 — Switch to an Instagram Business Account (Free)
1. Open the Instagram app → **Settings & Privacy** → **Account type and tools** → **Switch to professional account** → choose **Business**.
2. Link your Instagram Business account to a **Facebook Page** (**Settings** → **Business tools** → **Connect a Facebook Page**).

### Step 2 — Create a Meta App & Never-Expiring Token
1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps/) → **Create App** → choose **Other** → **Business**.
2. Add the **Instagram Graph API** product to your app.
3. Open **Meta Business Suite** → **Business Settings** → **Users → System Users**:
   - Create a System User (Role: **Admin**).
   - Click **Assign Assets** → grant full access to your **App**, **Facebook Page**, and **Instagram Account**.
   - Click **Generate New Token** → select your App → enable:
     - `instagram_basic`
     - `instagram_content_publish`
     - `pages_show_list`
     - `pages_read_engagement`
   - Copy the generated **Access Token** (System User tokens do not expire every 60 days!).

### Step 3 — Get Your `IG_USER_ID`
Run this URL in your browser (or Meta Graph API Explorer) replacing `<YOUR_TOKEN>`:
```
https://graph.facebook.com/v25.0/me/accounts?fields=name,instagram_business_account&access_token=<YOUR_TOKEN>
```
Copy the numeric `id` inside `"instagram_business_account": { "id": "1784..." }` — that is your **`IG_USER_ID`**.

### Step 4 — Add GitHub Secrets & Test!
1. Open your GitHub repository → **Settings** → **Secrets and variables** → **Actions**.
2. Under **Secrets**, add two repository secrets:
   - `IG_USER_ID` → your numeric Instagram Business Account ID (`1784...`)
   - `IG_ACCESS_TOKEN` → your Meta System User Access Token
3. *(Optional)* Under **Variables**, add:
   - `IG_HANDLE` → your `@username` watermark (e.g., `@dailyhadithbd`)
4. Go to the **Actions** tab → **Daily Islamic Hadith Reels (10/day)** → **Run workflow**:
   - First test with `dry_run = true` (renders a preview MP4 artifact without posting).
   - Once happy, run once with `dry_run = false` to verify live Instagram posting — after that, the 10x/day schedule runs automatically!

---

## Local Usage

```bash
# Dry-run test (renders 1 reel locally without uploading)
python3 daily_runner.py --count 1 --dry-run

# Live upload of 1 reel (requires IG_USER_ID and IG_ACCESS_TOKEN env vars)
python3 daily_runner.py --count 1
```
