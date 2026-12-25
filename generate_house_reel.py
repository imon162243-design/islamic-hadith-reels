#!/usr/bin/env python3
"""
Live-Action Solo House-Builder Reel Generator (Treehouse · Forest Cabin · Underground House)
Generates genuine start-to-finish AI live-action video of a man building an entire house from scratch:
  - Primary provider (GEMINI_API_KEY): Google Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`)
    Generates a full 15s 9:16 live-action video with native woodworking/digging/fireplace ASMR audio.
  - Alternative provider (FAL_KEY): fal.ai Veo 3 Fast (`fal-ai/veo3/fast`)
    Generates 3 sequential 6s live-action 9:16 construction stages with native audio and stitches them cleanly.

Post-processes into Instagram Reels specs (1080x1920, 30fps, H.264/AAC -14 LUFS, +faststart)
and renders a dedicated 1080x1920 sRGB JPEG cover thumbnail from the actual generated finished-house reveal frame!
"""

import argparse
import base64
import html
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache" / "houses"
OUTPUT_DIR = BASE_DIR / "output" / "houses"
RENDER_SCRIPT = BASE_DIR / "render_cards.mjs"

WIDTH = 1080
HEIGHT = 1920
FPS = 30


def probe_duration(video_path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ], text=True).strip()
    return float(out)


def has_audio_stream(video_path: Path) -> bool:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-select_streams", "a",
        "-show_entries", "stream=codec_type",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ], text=True).strip()
    return bool(out)


def generate_via_gemini_omni(
    prompt: str,
    out_raw_mp4: Path,
    duration_sec: int = 15,
    resolution: str = "720p",
    model: str = "gemini-omni-1.2-flash",
) -> Path:
    """
    Generate a single coherent 15s 9:16 live-action video with native synced audio
    using Google Gemini Omni 1.2 Flash (`google-genai` Interactions API).
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    from google import genai  # Installed in GitHub Actions workflow (`pip install -U google-genai`)

    duration_sec = max(3, min(15, int(duration_sec)))
    client = genai.Client(api_key=api_key)

    print(f"Calling Gemini Omni ({model}, {duration_sec}s, 9:16, {resolution})...")
    interaction = client.interactions.create(
        model=model,
        input=prompt,
        response_format={
            "type": "video",
            "duration": f"{duration_sec}s",
            "aspect_ratio": "9:16",
            "resolution": resolution,
            "delivery": "uri",
        },
    )

    video_output = getattr(interaction, "output_video", None)
    if video_output is None:
        raise RuntimeError(f"Gemini Omni returned no output_video (interaction id={getattr(interaction, 'id', '?')})")

    # Handle inline base64 or URI delivery seamlessly
    if getattr(video_output, "data", None):
        raw_bytes = video_output.data
        if isinstance(raw_bytes, str):
            raw_bytes = base64.b64decode(raw_bytes)
        out_raw_mp4.write_bytes(raw_bytes)
        print(f"Saved Gemini Omni inline video ({out_raw_mp4.stat().st_size / (1024 * 1024):.2f} MB)")
        return out_raw_mp4

    uri = getattr(video_output, "uri", None)
    if not uri:
        raise RuntimeError(f"Gemini Omni output_video had neither data nor uri: {video_output}")

    file_id = uri.rstrip("/").split("/")[-1]
    file_name = file_id if file_id.startswith("files/") else f"files/{file_id}"
    print(f"Waiting for Gemini file {file_name} to become ACTIVE...")
    for _ in range(90):
        f_info = client.files.get(name=file_name)
        state_name = getattr(getattr(f_info, "state", None), "name", str(getattr(f_info, "state", "")))
        if state_name == "ACTIVE":
            break
        if state_name == "FAILED":
            raise RuntimeError(f"Gemini Omni file processing failed for {file_name}")
        time.sleep(5)

    print(f"Downloading generated MP4 to {out_raw_mp4}...")
    downloaded = client.files.download(file=uri)
    if isinstance(downloaded, (bytes, bytearray)):
        out_raw_mp4.write_bytes(downloaded)
    elif not out_raw_mp4.exists():
        # SDK compatibility fallback for download_path kwarg
        client.files.download(file=uri, download_path=str(out_raw_mp4))

    if not out_raw_mp4.exists() or out_raw_mp4.stat().st_size < 10_000:
        raise RuntimeError(f"Downloaded Gemini video is empty or missing: {out_raw_mp4}")
    print(f"Saved Gemini Omni video ({out_raw_mp4.stat().st_size / (1024 * 1024):.2f} MB)")
    return out_raw_mp4


def _fal_request(url: str, fal_key: str, payload: dict | None = None, method: str = "GET") -> dict:
    headers = {
        "Authorization": f"Key {fal_key}",
        "Content-Type": "application/json",
    }
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"fal.ai HTTP {e.code} on {method} {url}: {body}") from e


def generate_via_fal_veo3(
    stage_prompts: list[str],
    work_dir: Path,
    out_raw_mp4: Path,
    model: str = "fal-ai/veo3/fast",
    clip_duration: str = "6s",
    resolution: str = "720p",
) -> Path:
    """
    Generate 3 sequential live-action 9:16 construction stages via fal.ai Veo 3 Fast
    (with native woodworking/digging audio) and concatenate them seamlessly.
    """
    fal_key = os.environ.get("FAL_KEY", "").strip()
    if not fal_key:
        raise RuntimeError("Missing FAL_KEY environment variable.")

    submit_url = f"https://queue.fal.run/{model.strip('/')}"
    clip_paths: list[Path] = []

    for idx, prompt in enumerate(stage_prompts, start=1):
        print(f"Submitting fal.ai stage {idx}/{len(stage_prompts)} ({model}, {clip_duration}, 9:16)...")
        queued = _fal_request(
            submit_url,
            fal_key,
            payload={
                "prompt": prompt,
                "aspect_ratio": "9:16",
                "duration": clip_duration,
                "resolution": resolution,
                "generate_audio": True,
                "enhance_prompt": True,
                "auto_fix": True,
            },
            method="POST",
        )
        status_url = queued.get("status_url")
        response_url = queued.get("response_url")
        if not status_url or not response_url:
            raise RuntimeError(f"Unexpected fal.ai queue response: {queued}")

        for _ in range(120):
            st = _fal_request(status_url, fal_key, method="GET")
            state = st.get("status", "")
            print(f"  Stage {idx} status: {state}")
            if state == "COMPLETED":
                break
            if state in ("FAILED", "CANCELLED"):
                raise RuntimeError(f"fal.ai stage {idx} failed: {st}")
            time.sleep(6)
        else:
            raise RuntimeError(f"Timed out waiting for fal.ai stage {idx}")

        result = _fal_request(response_url, fal_key, method="GET")
        video_info = result.get("video") or result.get("data", {}).get("video") or {}
        video_url = video_info.get("url")
        if not video_url:
            raise RuntimeError(f"No video.url returned by fal.ai stage {idx}: {result}")

        clip_path = work_dir / f"fal_stage_{idx:02d}.mp4"
        print(f"  Downloading stage {idx} -> {clip_path.name}")
        with urllib.request.urlopen(video_url, timeout=180) as r:
            clip_path.write_bytes(r.read())
        clip_paths.append(clip_path)

    # Normalize & concatenate all stage clips cleanly
    norm_paths: list[Path] = []
    for idx, cp in enumerate(clip_paths, start=1):
        np = work_dir / f"fal_norm_{idx:02d}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", str(cp),
            "-vf", f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},fps={FPS},setsar=1,format=yuv420p",
            "-c:v", "libx264", "-preset", "fast", "-crf", "17",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            str(np),
        ], check=True)
        norm_paths.append(np)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in norm_paths) + "\n", encoding="utf-8")
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c", "copy", str(out_raw_mp4),
    ], check=True)
    return out_raw_mp4


def build_video_badge_html(episode: dict, handle: str = "") -> str:
    """Minimal unobtrusive top pill overlay so the live-action house building stays 100% the star."""
    badge = html.escape(episode["badge"])
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  background: transparent;
  -webkit-font-smoothing: antialiased;
}}
.top-pill-wrap {{
  position: absolute;
  top: 200px;
  left: 0;
  right: 0;
  display: flex;
  justify-content: center;
}}
.top-pill {{
  display: inline-flex;
  align-items: center;
  gap: 11px;
  padding: 9px 26px;
  border-radius: 999px;
  background: rgba(10, 14, 18, 0.48);
  border: 1px solid rgba(244, 211, 148, 0.44);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.36);
}}
.dot {{
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #F4C878;
}}
.badge-text {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 3px;
  color: #F8E2B2;
}}
.handle {{
  position: absolute;
  bottom: 295px;
  left: 0;
  right: 0;
  text-align: center;
  font-family: 'Noto Sans', sans-serif;
  font-size: 21px;
  letter-spacing: 2px;
  color: rgba(248, 226, 178, 0.72);
  text-shadow: 0 2px 10px rgba(0, 0, 0, 0.85);
}}
</style></head>
<body>
  <div class="top-pill-wrap">
    <div class="top-pill">
      <span class="dot"></span>
      <span class="badge-text">{badge}</span>
    </div>
  </div>
  {handle_html}
</body>
</html>"""


def build_builder_thumbnail_html(episode: dict, handle: str = "") -> str:
    """
    Build a high-impact 1080x1920 Reels cover overlay composited onto the actual generated
    finished-house reveal frame:
    - Upper half of Instagram's 1:1 (y: 420–990px) & 3:4 (y: 240–990px) grid shows the
      actual craftsman & finished house completely unobstructed!
    - Crisp frosted editorial title band sits cleanly in y: 1030–1450px (inside 1:1 & 3:4 safe zone).
    """
    badge = html.escape(episode["badge"])
    title = html.escape(episode["cover_title"])
    subtitle = html.escape(episode["cover_subtitle"])
    title_size = 52 if len(episode["cover_title"]) <= 24 else 44
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  background: transparent;
  -webkit-font-smoothing: antialiased;
}}
body {{
  position: relative;
  background:
    linear-gradient(180deg,
      rgba(6, 10, 14, 0.30) 0%,
      rgba(6, 10, 14, 0.00) 24%,
      rgba(6, 10, 14, 0.00) 50%,
      rgba(6, 10, 14, 0.56) 72%,
      rgba(6, 10, 14, 0.84) 100%);
}}
.cover-band {{
  position: absolute;
  left: 60px;
  right: 60px;
  top: 1025px;
  padding: 38px 42px 34px 42px;
  border-radius: 34px;
  background: linear-gradient(180deg, rgba(8, 12, 18, 0.80) 0%, rgba(10, 15, 22, 0.72) 100%);
  border: 2px solid rgba(244, 211, 148, 0.56);
  box-shadow:
    0 24px 64px rgba(0, 0, 0, 0.65),
    inset 0 0 0 1px rgba(255, 248, 228, 0.12);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}
.badge-pill {{
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 8px 24px;
  border-radius: 999px;
  background: rgba(244, 200, 120, 0.18);
  border: 1.5px solid rgba(244, 211, 148, 0.50);
  margin-bottom: 18px;
}}
.badge-dot {{
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #F5CE82;
}}
.badge-label {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 3px;
  color: #F8DFAA;
}}
.title {{
  font-family: 'Noto Serif', serif;
  font-size: {title_size}px;
  font-weight: 700;
  line-height: 1.18;
  letter-spacing: 0.5px;
  color: #FFFDF8;
  text-shadow: 0 4px 20px rgba(0, 0, 0, 0.90);
  margin-bottom: 14px;
}}
.rule {{
  width: 96px;
  height: 2px;
  background: linear-gradient(90deg, transparent, #F4C878, transparent);
  margin-bottom: 14px;
}}
.subtitle {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 26px;
  font-weight: 500;
  line-height: 1.35;
  color: #F6DFB0;
  text-shadow: 0 2px 12px rgba(0, 0, 0, 0.85);
}}
.handle {{
  position: absolute;
  bottom: 265px;
  left: 0;
  right: 0;
  text-align: center;
  font-family: 'Noto Sans', sans-serif;
  font-size: 23px;
  letter-spacing: 2.2px;
  color: rgba(248, 226, 178, 0.80);
  text-shadow: 0 2px 12px rgba(0, 0, 0, 0.85);
}}
</style></head>
<body>
  <div class="cover-band">
    <div class="badge-pill">
      <span class="badge-dot"></span>
      <span class="badge-label">{badge} · START TO FINISH</span>
    </div>
    <div class="title">{title}</div>
    <div class="rule"></div>
    <div class="subtitle">{subtitle}</div>
  </div>
  {handle_html}
</body>
</html>"""


def finalize_reel_and_cover(
    raw_mp4: Path,
    episode: dict,
    work_dir: Path,
    out_mp4: Path,
    out_cover_jpg: Path,
    handle: str = "",
) -> tuple[float, int]:
    """
    Master raw AI live-action video to crisp Instagram Reels 1080x1920 30fps H.264/AAC (-14 LUFS)
    with a subtle top badge, then extract the finished-house reveal frame and render the JPEG cover.
    """
    cards_dir = work_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    badge_png = cards_dir / "badge.png"
    cover_overlay_png = cards_dir / "cover_overlay.png"

    manifest = {
        "width": WIDTH,
        "height": HEIGHT,
        "cards": [
            {"html": build_video_badge_html(episode, handle), "output": str(badge_png), "omitBackground": True},
            {"html": build_builder_thumbnail_html(episode, handle), "output": str(cover_overlay_png), "omitBackground": True},
        ],
    }
    manifest_path = work_dir / "render_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", str(RENDER_SCRIPT), str(manifest_path)], check=True)

    dur = probe_duration(raw_mp4)
    has_aud = has_audio_stream(raw_mp4)
    fade_out_st = max(0.0, dur - 0.65)

    vf = (
        f"[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},fps={FPS},setsar=1[scaled];"
        f"[scaled][1:v]overlay=0:0:format=auto,"
        f"fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out_st:.3f}:d=0.55,format=yuv420p[vout]"
    )

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", str(raw_mp4),
        "-i", str(badge_png),
    ]
    if not has_aud:
        cmd.extend(["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo"])
        af_map = ["-map", "2:a:0"]
    else:
        af_map = [
            "-map", "0:a:0",
            "-af", f"aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.0, dur - 0.8):.3f}:d=0.75",
        ]

    cmd.extend([
        "-filter_complex", vf,
        "-map", "[vout]",
        *af_map,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-profile:v", "high", "-level", "4.2",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ])
    subprocess.run(cmd, check=True)

    # Extract peak finished-house reveal frame from the live-action video (near the end before fade-out)
    reveal_ts = max(1.0, dur - 1.35)
    raw_frame = work_dir / "reveal_frame.png"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-ss", f"{reveal_ts:.2f}",
        "-i", str(raw_mp4),
        "-vf", f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},setsar=1",
        "-frames:v", "1", "-update", "1",
        str(raw_frame),
    ], check=True)

    # Composite custom 1080x1920 JPEG cover onto the extracted reveal frame
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", str(raw_frame),
        "-i", str(cover_overlay_png),
        "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuvj420p[out]",
        "-map", "[out]",
        "-frames:v", "1", "-q:v", "2", "-update", "1",
        str(out_cover_jpg),
    ], check=True)

    thumb_offset_ms = int(round(reveal_ts * 1000))
    return dur, thumb_offset_ms


def write_caption(episode: dict, dest: Path):
    lines = [
        episode["caption_hook"],
        "",
        f"🔨 {episode['cover_title'].title()} — {episode['cover_subtitle']}",
        f"📍 Location: {episode['location'].capitalize()}",
        "",
        "Watch start to finish with sound ON for pure bushcraft & woodworking ASMR 🎧🔥",
        "Would you live in a house you built yourself? Rate this build 1–10 below 👇",
        "",
        episode["hashtags"],
    ]
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate live-action solo house-building Reel + custom JPEG thumbnail")
    parser.add_argument("--episode-json", required=True, help="Path to episode JSON file")
    parser.add_argument("--provider", choices=["auto", "gemini", "fal"], default="auto", help="AI video provider")
    parser.add_argument("--duration", type=int, default=15, help="Target clip duration for Gemini Omni (3–15s)")
    parser.add_argument("--resolution", choices=["720p", "1080p"], default=os.environ.get("HOUSE_VIDEO_RESOLUTION", "720p"))
    parser.add_argument("--handle", type=str, default="", help="Optional Instagram @handle watermark")
    parser.add_argument("--output-name", type=str, default="", help="Custom output base name")
    parser.add_argument("--input-video", type=str, default="", help="Optional existing MP4 to test mastering & thumbnail locally without calling AI API")
    args = parser.parse_args()

    episode = json.loads(Path(args.episode_json).read_text(encoding="utf-8"))
    slug = args.output_name or episode["slug"]
    work_dir = CACHE_DIR / "work" / slug
    work_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    raw_mp4 = work_dir / "ai_raw.mp4"
    if args.input_video:
        raw_mp4 = Path(args.input_video)
        if not raw_mp4.exists():
            raise FileNotFoundError(raw_mp4)
        print(f"Using local input video for mastering test: {raw_mp4}")
    else:
        provider = args.provider
        if provider == "auto":
            if os.environ.get("GEMINI_API_KEY", "").strip():
                provider = "gemini"
            elif os.environ.get("FAL_KEY", "").strip():
                provider = "fal"
            else:
                raise RuntimeError(
                    "Missing AI video API key! Add GEMINI_API_KEY (recommended — Google Gemini Omni 1.2 Flash) "
                    "or FAL_KEY (fal.ai Veo 3 Fast) in GitHub Secrets."
                )

        if provider == "gemini":
            model = os.environ.get("GEMINI_VIDEO_MODEL", "gemini-omni-1.2-flash").strip()
            generate_via_gemini_omni(
                prompt=episode["omni_prompt"],
                out_raw_mp4=raw_mp4,
                duration_sec=args.duration,
                resolution=args.resolution,
                model=model,
            )
        else:
            fal_model = os.environ.get("FAL_VIDEO_MODEL", "fal-ai/veo3/fast").strip()
            generate_via_fal_veo3(
                stage_prompts=episode["fal_stage_prompts"],
                work_dir=work_dir,
                out_raw_mp4=raw_mp4,
                model=fal_model,
                clip_duration="6s",
                resolution=args.resolution,
            )

    out_mp4 = OUTPUT_DIR / f"{slug}.mp4"
    out_cover_jpg = OUTPUT_DIR / f"{slug}_cover.jpg"
    out_caption = OUTPUT_DIR / f"{slug}_caption.txt"

    print("Mastering live-action Reel and generating custom 1080x1920 JPEG cover from reveal frame...")
    final_dur, thumb_offset_ms = finalize_reel_and_cover(
        raw_mp4=raw_mp4,
        episode=episode,
        work_dir=work_dir,
        out_mp4=out_mp4,
        out_cover_jpg=out_cover_jpg,
        handle=args.handle,
    )
    write_caption(episode, out_caption)

    meta = {
        "video": str(out_mp4),
        "cover": str(out_cover_jpg),
        "caption": str(out_caption),
        "duration": round(final_dur, 2),
        "thumb_offset_ms": thumb_offset_ms,
    }
    (work_dir / "build_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print("\nDONE!")
    print(f"Reel MP4    : {out_mp4} ({final_dur:.1f}s)")
    print(f"Cover JPG   : {out_cover_jpg}")
    print(f"Thumb Offset: {thumb_offset_ms} ms")
    print(f"Caption     : {out_caption}")


if __name__ == "__main__":
    main()
