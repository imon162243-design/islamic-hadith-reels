#!/usr/bin/env python3
"""
Daily Automated Bengali Islamic Kids Cartoon Runner (5 Videos / Day)
Picks the next unposted Bengali Islamic kids cartoon episode, renders a 30fps 2D animated
cartoon (Bengali neural voices + audio lip-sync + Arabic Duas + English subtitles + custom
1080x1920 JPEG cartoon cover thumbnail), uploads to Instagram via Meta Graph API
(cover_url + thumb_offset fallback), and records history in state/posted_kids_cartoons.json.
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from instagram_uploader import upload_reel, upload_via_webhook
from kids_cartoon_pool import load_posted_state, pick_next_episode, save_posted_state

BASE_DIR = Path(__file__).resolve().parent
AUDIO_DIR = BASE_DIR / "assets" / "audio"
OUTPUT_DIR = BASE_DIR / "output" / "kids"
CACHE_DIR = BASE_DIR / "cache" / "kids"
GENERATOR_SCRIPT = BASE_DIR / "generate_kids_cartoon.py"


def pick_bg_tune(index: int) -> Path:
    tunes = sorted(p for p in AUDIO_DIR.iterdir() if p.suffix.lower() in {".mp3", ".m4a", ".wav"})
    if not tunes:
        return AUDIO_DIR / "tune_01_warm_humming.mp3"
    return tunes[index % len(tunes)]


def run_one(index: int, dry_run: bool, handle: str) -> dict:
    state = load_posted_state()
    posted_list = state.get("posted", [])
    posted_ids = {item["id"] for item in posted_list}

    episode = pick_next_episode(posted_ids, len(posted_list))
    bg_tune = pick_bg_tune(index)

    daily_cache = CACHE_DIR / "daily"
    daily_cache.mkdir(parents=True, exist_ok=True)
    ep_json = daily_cache / f"{episode['slug']}.json"
    ep_json.write_text(json.dumps(episode, ensure_ascii=False, indent=2), encoding="utf-8")

    out_slug = episode["slug"]
    cmd = [
        sys.executable, "-u", str(GENERATOR_SCRIPT),
        "--episode-json", str(ep_json),
        "--bg-audio", str(bg_tune),
        "--output-name", out_slug,
    ]
    if handle:
        cmd.extend(["--handle", handle])

    print(f"\n=== Generating Islamic Kids Cartoon #{index + 1}: {episode['id']} ({episode['title_bn']} | {episode['title_en']}) ===")
    print(f"Scene: {episode['scene']} | Pet: {episode.get('pet', 'none')} | BG Hum: {bg_tune.name}")
    subprocess.run(cmd, check=True)

    video_path = OUTPUT_DIR / f"{out_slug}.mp4"
    cover_path = OUTPUT_DIR / f"{out_slug}_cover.jpg"
    caption_path = OUTPUT_DIR / f"{out_slug}_caption.txt"
    meta_path = CACHE_DIR / "work" / out_slug / "cartoon_meta.json"
    caption = caption_path.read_text(encoding="utf-8").strip()

    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    thumb_offset_ms = int(meta.get("thumb_offset_ms", 10000))

    record = {
        "id": episode["id"],
        "title_bn": episode["title_bn"],
        "title_en": episode["title_en"],
        "scene": episode["scene"],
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
            hadith_id=episode["id"],
            source=episode["title_en"],
            cover_path=cover_path,
            thumb_offset_ms=thumb_offset_ms,
        )
    else:
        res = upload_reel(
            video_path=video_path,
            caption=caption,
            audio_name="Bengali Islamic Kids Cartoon",
            cover_path=cover_path,
            thumb_offset_ms=thumb_offset_ms,
        )

    record["media_id"] = res.get("media_id")
    record["container_id"] = res.get("container_id")
    if res.get("cover_url"):
        record["cover_url"] = res["cover_url"]

    state.setdefault("posted", []).append({
        "id": episode["id"],
        "title_bn": episode["title_bn"],
        "title_en": episode["title_en"],
        "published_at": record["published_at"],
        "media_id": record["media_id"],
    })
    save_posted_state(state)
    print(f"Saved state for {episode['id']} (Media ID: {record['media_id']})")
    return record


def main():
    parser = argparse.ArgumentParser(description="Daily Bengali Islamic Kids Cartoon generator & Instagram publisher")
    parser.add_argument("--count", type=int, default=1, help="Number of cartoon reels to produce in this run (default: 1)")
    parser.add_argument("--delay-sec", type=int, default=45, help="Delay between uploads when count > 1")
    parser.add_argument("--dry-run", action="store_true", help="Render cartoons without publishing or modifying state")
    parser.add_argument("--handle", type=str, default=os.environ.get("IG_HANDLE", ""), help="Optional @handle watermark")
    args = parser.parse_args()

    if not args.dry_run and not os.environ.get("MAKE_WEBHOOK_URL") and not os.environ.get("IG_ACCESS_TOKEN"):
        print("ERROR: Set IG_ACCESS_TOKEN (or MAKE_WEBHOOK_URL) in GitHub Secrets for live Instagram upload.")
        sys.exit(1)

    state = load_posted_state()
    base_idx = len(state.get("posted", []))

    results = []
    for i in range(args.count):
        res = run_one(index=base_idx + i, dry_run=args.dry_run, handle=args.handle)
        results.append(res)
        if i + 1 < args.count and not args.dry_run and args.delay_sec > 0:
            print(f"Waiting {args.delay_sec}s before next cartoon reel...")
            time.sleep(args.delay_sec)

    print("\n=== ISLAMIC KIDS CARTOON RUN SUMMARY ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
