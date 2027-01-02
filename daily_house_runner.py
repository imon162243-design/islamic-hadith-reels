#!/usr/bin/env python3
"""
Daily Automated Solo House-Builder Reel Runner (Tree · Forest · Underground)
Picks the next unposted start-to-finish construction episode, generates live-action AI video
of a man building an entire house from scratch (via GEMINI_API_KEY Gemini Omni 1.2 Flash
or FAL_KEY fal.ai Veo 3 Fast), extracts a custom 1080x1920 JPEG thumbnail from the actual
finished-house reveal frame, uploads to Instagram with cover_url + thumb_offset fallback,
and persists history in state/posted_houses.json.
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
from youtube_uploader import upload_youtube_short, youtube_credentials_configured

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output" / "houses"
CACHE_DIR = BASE_DIR / "cache" / "houses"
GENERATOR_SCRIPT = BASE_DIR / "generate_house_reel.py"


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


def run_one(
    index: int,
    dry_run: bool,
    handle: str,
    category: str = "auto",
    provider: str = "auto",
    duration: int = 15,
    resolution: str = "720p",
    input_video: str = "",
) -> dict:
    state = load_posted_state()
    posted_list = state.get("posted", [])
    posted_ids = {item["id"] for item in posted_list}

    episode = pick_episode_for_category(category, posted_ids, len(posted_list))

    daily_cache = CACHE_DIR / "daily"
    daily_cache.mkdir(parents=True, exist_ok=True)
    ep_json = daily_cache / f"{episode['slug']}.json"
    ep_json.write_text(json.dumps(episode, ensure_ascii=False, indent=2), encoding="utf-8")

    out_slug = episode["slug"]
    cmd = [
        sys.executable, "-u", str(GENERATOR_SCRIPT),
        "--episode-json", str(ep_json),
        "--provider", provider,
        "--duration", str(duration),
        "--resolution", resolution,
        "--output-name", out_slug,
    ]
    if handle:
        cmd.extend(["--handle", handle])
    if input_video:
        cmd.extend(["--input-video", input_video])

    print(f"\n=== Generating Solo House-Builder Reel #{index + 1}: {episode['id']} ({episode['cover_title']}) ===")
    print(f"Category: {episode['category']} | Provider: {provider} | Resolution: {resolution}")
    subprocess.run(cmd, check=True)

    video_path = OUTPUT_DIR / f"{out_slug}.mp4"
    cover_path = OUTPUT_DIR / f"{out_slug}_cover.jpg"
    caption_path = OUTPUT_DIR / f"{out_slug}_caption.txt"
    meta_path = CACHE_DIR / "work" / out_slug / "build_meta.json"
    caption = caption_path.read_text(encoding="utf-8").strip()

    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    thumb_offset_ms = int(meta.get("thumb_offset_ms", 13500))

    record = {
        "id": episode["id"],
        "category": episode["category"],
        "title": episode["cover_title"],
        "video": str(video_path),
        "cover": str(cover_path),
        "thumb_offset_ms": thumb_offset_ms,
        "published_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "media_id": None,
        "youtube_id": None,
        "youtube_url": None,
        "dry_run": dry_run,
    }

    if dry_run:
        print(f"[DRY RUN] Skipping Instagram & YouTube upload for {video_path.name} (cover: {cover_path.name})")
        return record

    audio_label = (
        "Primitive Earth Building ASMR"
        if episode["category"] == "underground"
        else "Solo Bushcraft & Woodworking ASMR"
    )

    ig_configured = bool(os.environ.get("MAKE_WEBHOOK_URL", "").strip() or os.environ.get("IG_ACCESS_TOKEN", "").strip())
    if ig_configured:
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
                audio_name=audio_label,
                cover_path=cover_path,
                thumb_offset_ms=thumb_offset_ms,
            )
        record["media_id"] = res.get("media_id")
        record["container_id"] = res.get("container_id")
        if res.get("cover_url"):
            record["cover_url"] = res["cover_url"]

    if youtube_credentials_configured():
        yt_title = f"{episode['cover_title']} — {episode['cover_subtitle']} #Shorts"
        yt_tags = [
            "SoloBuild",
            "Bushcraft",
            "HouseBuilding",
            "OffGrid",
            "Treehouse",
            "ForestCabin",
            "UndergroundHouse",
            "PrimitiveBuilding",
            "ASMR",
            "Shorts",
        ]
        try:
            yt_res = upload_youtube_short(
                video_path=video_path,
                title=yt_title,
                description=caption,
                tags=yt_tags,
                category_id="26",
                made_for_kids=False,
                cover_path=cover_path,
                default_language="en",
            )
            record["youtube_id"] = yt_res.get("youtube_id")
            record["youtube_url"] = yt_res.get("youtube_url")
            record["youtube_thumbnail_set"] = yt_res.get("thumbnail_set")
        except Exception as exc:
            record["youtube_error"] = str(exc)
            print(f"::warning::YouTube Short upload failed for {episode['id']}: {exc}")
            if not ig_configured or os.environ.get("YOUTUBE_STRICT", "").lower() == "true":
                raise
    else:
        print("[YouTube] Skipped — set YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN in GitHub Secrets to enable YouTube Shorts upload.")

    state_entry = {
        "id": episode["id"],
        "category": episode["category"],
        "title": episode["cover_title"],
        "published_at": record["published_at"],
        "media_id": record["media_id"],
    }
    if record.get("youtube_id"):
        state_entry["youtube_id"] = record["youtube_id"]
        state_entry["youtube_url"] = record["youtube_url"]
    state.setdefault("posted", []).append(state_entry)
    save_posted_state(state)
    print(f"Saved state for {episode['id']} (IG Media ID: {record['media_id']} | YouTube ID: {record['youtube_id']})")
    return record


def main():
    parser = argparse.ArgumentParser(description="Daily Solo House-Builder Reel generator & Instagram + YouTube Shorts publisher")
    parser.add_argument("--count", type=int, default=1, help="Number of builder reels to produce in this run")
    parser.add_argument(
        "--category",
        choices=["auto", "tree", "forest", "underground"],
        default="auto",
        help="Build category (default: auto rotates tree -> forest -> underground)",
    )
    parser.add_argument("--provider", choices=["auto", "gemini", "fal"], default="auto")
    parser.add_argument("--duration", type=int, default=15, help="Clip duration in seconds for Gemini Omni (3–15)")
    parser.add_argument("--resolution", choices=["720p", "1080p"], default=os.environ.get("HOUSE_VIDEO_RESOLUTION", "720p"))
    parser.add_argument("--delay-sec", type=int, default=45, help="Delay between uploads when count > 1")
    parser.add_argument("--dry-run", action="store_true", help="Render reels without publishing or modifying state")
    parser.add_argument("--handle", type=str, default=os.environ.get("IG_HANDLE", ""), help="Optional @handle watermark")
    parser.add_argument("--input-video", type=str, default="", help="Optional local MP4 for offline pipeline test")
    args = parser.parse_args()

    if not args.input_video and not os.environ.get("GEMINI_API_KEY") and not os.environ.get("FAL_KEY"):
        print("ERROR: Set GEMINI_API_KEY (recommended — Gemini Omni 1.2 Flash) or FAL_KEY (fal.ai Veo 3 Fast) in GitHub Secrets.")
        sys.exit(1)

    has_ig = bool(os.environ.get("MAKE_WEBHOOK_URL") or os.environ.get("IG_ACCESS_TOKEN"))
    has_yt = youtube_credentials_configured()
    if not args.dry_run and not has_ig and not has_yt:
        print("ERROR: Set IG_ACCESS_TOKEN / MAKE_WEBHOOK_URL and/or YOUTUBE_* secrets in GitHub Secrets for live upload.")
        sys.exit(1)

    state = load_posted_state()
    base_idx = len(state.get("posted", []))

    results = []
    for i in range(args.count):
        res = run_one(
            index=base_idx + i,
            dry_run=args.dry_run,
            handle=args.handle,
            category=args.category,
            provider=args.provider,
            duration=args.duration,
            resolution=args.resolution,
            input_video=args.input_video,
        )
        results.append(res)
        if i + 1 < args.count and not args.dry_run and args.delay_sec > 0:
            print(f"Waiting {args.delay_sec}s before next reel...")
            time.sleep(args.delay_sec)

    print("\n=== SOLO HOUSE-BUILDER RUN SUMMARY ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
