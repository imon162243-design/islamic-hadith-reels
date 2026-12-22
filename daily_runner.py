#!/usr/bin/env python3
"""
Daily Automated Hadith Reel Runner
Picks the next unposted verified Sahih Hadith, rotates scenic backgrounds & wordless Islamic tunes,
renders a 12–18s 1080x1920 Reel (Arabic + English + Bangla), publishes to Instagram via Meta Graph API,
and persists posted history in state/posted_hadiths.json.
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from hadith_pool import load_posted_state, pick_next_hadith, save_posted_state
from instagram_uploader import upload_reel, upload_via_webhook

BASE_DIR = Path(__file__).resolve().parent
SCENES_DIR = BASE_DIR / "assets" / "scenes"
AUDIO_DIR = BASE_DIR / "assets" / "audio"
OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIR = BASE_DIR / "cache" / "daily"
GENERATOR_SCRIPT = BASE_DIR / "generate_hadith_reel.py"

DURATIONS = [14.5, 15.5, 16.0, 15.0, 16.5]


def pick_assets(index: int) -> tuple[list[Path], Path, float, float]:
    scenes = sorted(p for p in SCENES_DIR.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})
    tunes = sorted(p for p in AUDIO_DIR.iterdir() if p.suffix.lower() in {".mp3", ".m4a", ".wav"})
    if not scenes:
        raise RuntimeError(f"No scene images in {SCENES_DIR}")
    if not tunes:
        raise RuntimeError(f"No Islamic tune audio files in {AUDIO_DIR}")

    s1 = scenes[index % len(scenes)]
    s2 = scenes[(index + 1) % len(scenes)]
    tune = tunes[index % len(tunes)]
    audio_start = float((index * 7) % 22 + 2)
    duration = DURATIONS[index % len(DURATIONS)]
    return [s1, s2], tune, audio_start, duration


def run_one(index: int, dry_run: bool, handle: str) -> dict:
    state = load_posted_state()
    posted_ids = {item["id"] for item in state.get("posted", [])}

    hadith = pick_next_hadith(posted_ids)
    scenes, tune, audio_start, duration = pick_assets(index)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    hadith_json = CACHE_DIR / f"{hadith['slug']}.json"
    hadith_json.write_text(json.dumps(hadith, ensure_ascii=False, indent=2), encoding="utf-8")

    out_slug = f"{hadith['slug']}_{int(round(duration))}s"
    cmd = [
        sys.executable, "-u", str(GENERATOR_SCRIPT),
        "--hadith-json", str(hadith_json),
        "--duration", str(duration),
        "--audio", str(tune),
        "--audio-start", str(audio_start),
        "--audio-label", "Islamic Vocal Background Tune (No Music)",
        "--scenes", ",".join(str(s) for s in scenes),
        "--output-name", out_slug,
    ]
    if handle:
        cmd.extend(["--handle", handle])

    print(f"\n=== Generating Reel #{index + 1}: {hadith['id']} ({hadith['source_en']}) ===")
    print(f"Scenes: {[s.name for s in scenes]} | Tune: {tune.name} @{audio_start}s | Duration: {duration}s")
    subprocess.run(cmd, check=True)

    video_path = OUTPUT_DIR / f"{out_slug}_islamic_tune.mp4"
    cover_path = OUTPUT_DIR / f"{out_slug}_cover.jpg"
    caption_path = OUTPUT_DIR / f"{out_slug}_caption.txt"
    caption = caption_path.read_text(encoding="utf-8").strip()

    # Fallback frame timestamp (midpoint of main Hadith card) if cover_url hosting is unavailable
    hook_end = round(min(3.4, duration * 0.22), 2)
    closing_dur = round(min(3.3, duration * 0.22), 2)
    hadith_start = round(hook_end - 0.15, 2)
    hadith_end = round(duration - closing_dur, 2)
    thumb_offset_ms = int(round(((hadith_start + hadith_end) / 2.0) * 1000))

    record = {
        "id": hadith["id"],
        "source": hadith["source_en"],
        "video": str(video_path),
        "cover": str(cover_path),
        "thumb_offset_ms": thumb_offset_ms,
        "published_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "media_id": None,
        "dry_run": dry_run,
    }

    if dry_run:
        print(f"[DRY RUN] Skipping Instagram upload for {video_path.name} (cover: {cover_path.name})")
        return record

    webhook_url = os.environ.get("MAKE_WEBHOOK_URL", "").strip()
    if webhook_url:
        res = upload_via_webhook(
            video_path=video_path,
            caption=caption,
            webhook_url=webhook_url,
            hadith_id=hadith["id"],
            source=hadith["source_en"],
            cover_path=cover_path,
            thumb_offset_ms=thumb_offset_ms,
        )
    else:
        res = upload_reel(
            video_path=video_path,
            caption=caption,
            audio_name="Islamic Background Tune",
            cover_path=cover_path,
            thumb_offset_ms=thumb_offset_ms,
        )
    record["media_id"] = res.get("media_id")
    record["container_id"] = res.get("container_id")
    if res.get("cover_url"):
        record["cover_url"] = res["cover_url"]

    state.setdefault("posted", []).append({
        "id": hadith["id"],
        "source": hadith["source_en"],
        "published_at": record["published_at"],
        "media_id": record["media_id"],
    })
    save_posted_state(state)
    print(f"Saved state for {hadith['id']} (Media ID: {record['media_id']})")
    return record


def main():
    parser = argparse.ArgumentParser(description="Daily Hadith Reel generator & Instagram publisher")
    parser.add_argument("--count", type=int, default=1, help="Number of reels to produce in this run (default: 1)")
    parser.add_argument("--delay-sec", type=int, default=45, help="Delay between uploads when count > 1")
    parser.add_argument("--dry-run", action="store_true", help="Render reels without publishing or modifying state")
    parser.add_argument("--handle", type=str, default=os.environ.get("IG_HANDLE", ""), help="Optional @handle watermark")
    args = parser.parse_args()

    state = load_posted_state()
    base_idx = len(state.get("posted", []))

    if not args.dry_run and not os.environ.get("MAKE_WEBHOOK_URL") and not os.environ.get("IG_ACCESS_TOKEN"):
        print("ERROR: Set MAKE_WEBHOOK_URL (recommended) or IG_ACCESS_TOKEN in GitHub Secrets for live upload.")
        print("Tip: Run with --dry-run to test rendering without credentials.")
        sys.exit(1)

    results = []
    for i in range(args.count):
        res = run_one(index=base_idx + i, dry_run=args.dry_run, handle=args.handle)
        results.append(res)
        if i + 1 < args.count and not args.dry_run and args.delay_sec > 0:
            print(f"Waiting {args.delay_sec}s before next reel...")
            time.sleep(args.delay_sec)

    print("\n=== RUN SUMMARY ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
