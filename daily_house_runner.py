#!/usr/bin/env python3
"""
Daily Automated Living House Reel Runner (Treehouse · Forest Cabin · Underground Home)
Picks the next unposted cozy living house tour episode, renders a 16–19s 1080x1920 Reel
with relaxing rain/forest/fireplace ambience and a custom 1080x1920 JPEG thumbnail,
publishes to Instagram via Meta Graph API (with cover_url + thumb_offset fallback),
and persists posted history in state/posted_houses.json.
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from house_pool import (
    build_interleaved_catalog,
    load_posted_state,
    pick_next_episode,
    save_posted_state,
)
from instagram_uploader import upload_reel, upload_via_webhook

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output" / "houses"
CACHE_DIR = BASE_DIR / "cache" / "houses" / "daily"
GENERATOR_SCRIPT = BASE_DIR / "generate_house_reel.py"

DURATIONS = [16.5, 17.5, 18.0, 17.0, 18.5]


def pick_episode_for_category(category: str, posted_ids: set[str], total_posted: int) -> dict:
    if not category or category == "auto":
        return pick_next_episode(posted_ids, total_posted)
    filtered = [ep for ep in build_interleaved_catalog() if ep["category"] == category]
    for ep in filtered:
        if ep["id"] not in posted_ids:
            return ep
    base = dict(filtered[total_posted % len(filtered)])
    base["id"] = f"{base['id']}:m{total_posted + 1}"
    base["slug"] = f"{base['slug']}_m{total_posted + 1}"
    return base


def run_one(index: int, dry_run: bool, handle: str, category: str = "auto") -> dict:
    state = load_posted_state()
    posted_list = state.get("posted", [])
    posted_ids = {item["id"] for item in posted_list}

    episode = pick_episode_for_category(category, posted_ids, len(posted_list))
    duration = DURATIONS[index % len(DURATIONS)]
    audio_start = float((index * 5) % 18 + 2)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ep_json = CACHE_DIR / f"{episode['slug']}.json"
    ep_json.write_text(json.dumps(episode, ensure_ascii=False, indent=2), encoding="utf-8")

    out_slug = f"{episode['slug']}_{int(round(duration))}s"
    cmd = [
        sys.executable, "-u", str(GENERATOR_SCRIPT),
        "--episode-json", str(ep_json),
        "--duration", str(duration),
        "--audio-start", str(audio_start),
        "--output-name", out_slug,
    ]
    if handle:
        cmd.extend(["--handle", handle])

    print(f"\n=== Generating Living House Reel #{index + 1}: {episode['id']} ({episode['cover_title']}) ===")
    print(f"Category: {episode['category']} | Audio: {episode['audio_label']} @{audio_start}s | Duration: {duration}s")
    subprocess.run(cmd, check=True)

    video_path = OUTPUT_DIR / f"{out_slug}.mp4"
    cover_path = OUTPUT_DIR / f"{out_slug}_cover.jpg"
    caption_path = OUTPUT_DIR / f"{out_slug}_caption.txt"
    caption = caption_path.read_text(encoding="utf-8").strip()

    seg_dur = duration / max(1, len(episode["beats"]))
    thumb_offset_ms = int(round((seg_dur * 0.5) * 1000))

    record = {
        "id": episode["id"],
        "category": episode["category"],
        "title": episode["cover_title"],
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
            source=episode["cover_title"],
            cover_path=cover_path,
            thumb_offset_ms=thumb_offset_ms,
        )
    else:
        res = upload_reel(
            video_path=video_path,
            caption=caption,
            audio_name=episode["audio_label"],
            cover_path=cover_path,
            thumb_offset_ms=thumb_offset_ms,
        )
    record["media_id"] = res.get("media_id")
    record["container_id"] = res.get("container_id")
    if res.get("cover_url"):
        record["cover_url"] = res["cover_url"]

    state.setdefault("posted", []).append({
        "id": episode["id"],
        "category": episode["category"],
        "title": episode["cover_title"],
        "published_at": record["published_at"],
        "media_id": record["media_id"],
    })
    save_posted_state(state)
    print(f"Saved state for {episode['id']} (Media ID: {record['media_id']})")
    return record


def main():
    parser = argparse.ArgumentParser(description="Daily Living House Reel generator & Instagram publisher")
    parser.add_argument("--count", type=int, default=1, help="Number of house reels to produce in this run (default: 1)")
    parser.add_argument(
        "--category",
        choices=["auto", "tree", "forest", "underground"],
        default="auto",
        help="Habitat category (default: auto rotates tree -> forest -> underground)",
    )
    parser.add_argument("--delay-sec", type=int, default=45, help="Delay between uploads when count > 1")
    parser.add_argument("--dry-run", action="store_true", help="Render reels without publishing or modifying state")
    parser.add_argument("--handle", type=str, default=os.environ.get("IG_HANDLE", ""), help="Optional @handle watermark")
    args = parser.parse_args()

    state = load_posted_state()
    base_idx = len(state.get("posted", []))

    if not args.dry_run and not os.environ.get("MAKE_WEBHOOK_URL") and not os.environ.get("IG_ACCESS_TOKEN"):
        print("ERROR: Set IG_ACCESS_TOKEN (or MAKE_WEBHOOK_URL) in GitHub Secrets for live upload.")
        print("Tip: Run with --dry-run to test rendering without credentials.")
        sys.exit(1)

    results = []
    for i in range(args.count):
        res = run_one(index=base_idx + i, dry_run=args.dry_run, handle=args.handle, category=args.category)
        results.append(res)
        if i + 1 < args.count and not args.dry_run and args.delay_sec > 0:
            print(f"Waiting {args.delay_sec}s before next reel...")
            time.sleep(args.delay_sec)

    print("\n=== LIVING HOUSE RUN SUMMARY ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
