#!/usr/bin/env python3
"""
Cinematic Living House Tour Reel Generator (Treehouse · Forest Cabin · Underground Home)
Creates 1080x1920 (9:16) 15–19s Instagram Reels featuring:
- 4-scene architectural Ken Burns tour with smooth crossfades
- Minimal editorial glass captions positioned safely above Instagram UI chrome
- Real relaxing nature ambience (rain, forest birds, woodland stream, crackling fireplace) at -14 LUFS
- Dedicated 1080x1920 sRGB JPEG cover thumbnail designed for both 9:16 Reels and 1:1 / 3:4 profile grids
"""

import argparse
import html
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache" / "houses"
OUTPUT_DIR = BASE_DIR / "output" / "houses"
RENDER_SCRIPT = BASE_DIR / "render_cards.mjs"

WIDTH = 1080
HEIGHT = 1920
FPS = 30


def base_css() -> str:
    return """
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      width: 1080px;
      height: 1920px;
      overflow: hidden;
      background: transparent;
      -webkit-font-smoothing: antialiased;
      text-rendering: optimizeLegibility;
    }
    """


def build_scrim_html(episode: dict, handle: str = "") -> str:
    """Light edge vignette + subtle top category pill so architecture stays vivid and unobstructed."""
    badge = html.escape(episode["badge"])
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
body {{
  position: relative;
  background:
    linear-gradient(180deg,
      rgba(6, 10, 14, 0.56) 0%,
      rgba(6, 10, 14, 0.08) 18%,
      rgba(6, 10, 14, 0.00) 48%,
      rgba(6, 10, 14, 0.22) 70%,
      rgba(6, 10, 14, 0.78) 100%);
}}
.top-pill-wrap {{
  position: absolute;
  top: 215px;
  left: 0;
  right: 0;
  display: flex;
  justify-content: center;
}}
.top-pill {{
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 10px 28px;
  border-radius: 999px;
  background: rgba(10, 14, 18, 0.50);
  border: 1px solid rgba(244, 211, 148, 0.42);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}}
.dot {{
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #F4C878;
  box-shadow: 0 0 10px rgba(244, 200, 120, 0.8);
}}
.badge-text {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 19px;
  font-weight: 700;
  letter-spacing: 3.2px;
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


def build_beat_html(kicker: str, line: str, step_idx: int, total_steps: int) -> str:
    """Minimal editorial lower-third card leaving upper 65% of house photography completely open."""
    kicker_esc = html.escape(kicker)
    line_esc = html.escape(line)
    dots_html = "".join(
        f'<span class="prog-dot {"active" if i == step_idx else ""}"></span>'
        for i in range(total_steps)
    )
    font_size = 38 if len(line) <= 44 else 33
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
.wrap {{
  position: absolute;
  left: 72px;
  right: 72px;
  bottom: 355px;
  display: flex;
  justify-content: center;
}}
.card {{
  width: 100%;
  padding: 34px 42px 30px 42px;
  border-radius: 28px;
  background: linear-gradient(180deg, rgba(10, 14, 20, 0.68) 0%, rgba(12, 17, 24, 0.58) 100%);
  border: 1.5px solid rgba(244, 211, 148, 0.36);
  box-shadow: 0 20px 56px rgba(0, 0, 0, 0.50);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}
.kicker {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 3.4px;
  color: #F4C878;
  margin-bottom: 14px;
}}
.headline {{
  font-family: 'Noto Serif', serif;
  font-size: {font_size}px;
  font-weight: 600;
  line-height: 1.34;
  color: #FFFDF8;
  text-shadow: 0 3px 16px rgba(0, 0, 0, 0.85);
  margin-bottom: 20px;
}}
.prog {{
  display: flex;
  align-items: center;
  gap: 10px;
}}
.prog-dot {{
  width: 24px;
  height: 4px;
  border-radius: 999px;
  background: rgba(255, 250, 238, 0.25);
}}
.prog-dot.active {{
  width: 44px;
  background: #F4C878;
}}
</style></head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="kicker">{kicker_esc}</div>
      <div class="headline">{line_esc}</div>
      <div class="prog">{dots_html}</div>
    </div>
  </div>
</body>
</html>"""


def build_house_thumbnail_html(episode: dict, handle: str = "") -> str:
    """
    Build a magazine-style 1080x1920 Reels cover overlay designed so:
    - The upper half of Instagram's 1:1 (y: 420–980px) & 3:4 (y: 240–980px) grid shows the
      actual glowing house architecture completely unobstructed and vibrant!
    - The sleek frosted title card sits cleanly in the lower half of the 1:1 square
      (y: 1020–1450px), staying razor-sharp and never clipped on 1:1, 3:4, or 9:16 views.
    """
    badge = html.escape(episode["badge"])
    title = html.escape(episode["cover_title"])
    subtitle = html.escape(episode["cover_subtitle"])
    title_size = 54 if len(episode["cover_title"]) <= 22 else 46
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
body {{
  position: relative;
  background:
    linear-gradient(180deg,
      rgba(6, 10, 14, 0.34) 0%,
      rgba(6, 10, 14, 0.00) 24%,
      rgba(6, 10, 14, 0.00) 50%,
      rgba(6, 10, 14, 0.54) 72%,
      rgba(6, 10, 14, 0.82) 100%);
}}
.cover-band {{
  position: absolute;
  left: 64px;
  right: 64px;
  top: 1030px;
  padding: 40px 44px 36px 44px;
  border-radius: 34px;
  background: linear-gradient(180deg, rgba(8, 12, 18, 0.78) 0%, rgba(10, 15, 22, 0.70) 100%);
  border: 2px solid rgba(244, 211, 148, 0.52);
  box-shadow:
    0 24px 64px rgba(0, 0, 0, 0.62),
    inset 0 0 0 1px rgba(255, 248, 228, 0.10);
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
  background: rgba(244, 200, 120, 0.16);
  border: 1.5px solid rgba(244, 211, 148, 0.48);
  margin-bottom: 20px;
}}
.badge-dot {{
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #F5CE82;
}}
.badge-label {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 19px;
  font-weight: 700;
  letter-spacing: 3px;
  color: #F8DFAA;
}}
.title {{
  font-family: 'Noto Serif', serif;
  font-size: {title_size}px;
  font-weight: 700;
  line-height: 1.18;
  letter-spacing: 0.6px;
  color: #FFFDF8;
  text-shadow: 0 4px 20px rgba(0, 0, 0, 0.90);
  margin-bottom: 16px;
}}
.rule {{
  width: 96px;
  height: 2px;
  background: linear-gradient(90deg, transparent, #F4C878, transparent);
  margin-bottom: 16px;
}}
.subtitle {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 27px;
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
      <span class="badge-label">{badge}</span>
    </div>
    <div class="title">{title}</div>
    <div class="rule"></div>
    <div class="subtitle">{subtitle}</div>
  </div>
  {handle_html}
</body>
</html>"""


def render_thumbnail_jpg(scene_path: Path, overlay_png: Path, out_jpg: Path):
    """Composite the 1080x1920 cover overlay over the hero house scene into an Instagram-compliant JPEG."""
    vf = (
        f"[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},setsar=1[bg];"
        f"[bg][1:v]overlay=0:0:format=auto,format=yuvj420p[out]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", str(scene_path),
        "-i", str(overlay_png),
        "-filter_complex", vf,
        "-map", "[out]",
        "-frames:v", "1",
        "-q:v", "2",
        "-update", "1",
        str(out_jpg),
    ], check=True)


def build_background_video(scene_paths: list[Path], total_duration: float, out_path: Path):
    """Render smooth 1080x1920 30fps Ken Burns tour across 4 architectural scenes with crossfades."""
    n = len(scene_paths)
    xfade_dur = 0.75 if n > 1 else 0.0
    clip_dur = (total_duration + xfade_dur * (n - 1)) / n + 0.12
    clip_frames = int(math.ceil(clip_dur * FPS))
    clip_paths = [out_path.parent / f"scene_{i}.mp4" for i in range(n)]

    def render_scene(idx_and_path):
        i, sp = idx_and_path
        # Alternate gentle push-in and pull-out with slight horizontal drift for cinematic motion
        if i % 2 == 0:
            z_expr = f"1.0+0.07*on/{clip_frames}"
            x_expr = f"iw/2-(iw/zoom/2)+10*on/{clip_frames}"
        else:
            z_expr = f"1.07-0.07*on/{clip_frames}"
            x_expr = f"iw/2-(iw/zoom/2)-10*on/{clip_frames}"
        vf = (
            f"scale=1200:2134:force_original_aspect_ratio=increase,"
            f"crop=1200:2134,"
            f"zoompan=z='{z_expr}':x='{x_expr}':y='ih/2-(ih/zoom/2)':d={clip_frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
            f"setsar=1,format=yuv420p"
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", str(sp), "-vf", vf,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            str(clip_paths[i]),
        ], check=True)

    with ThreadPoolExecutor(max_workers=min(n, 4)) as ex:
        list(ex.map(render_scene, enumerate(scene_paths)))

    if n == 1:
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", str(clip_paths[0]), "-t", f"{total_duration:.3f}",
            "-c", "copy", str(out_path),
        ], check=True)
        return

    inputs = []
    for cp in clip_paths:
        inputs.extend(["-i", str(cp)])
    filters = []
    prev = "0:v"
    offset = clip_dur - xfade_dur
    for i in range(1, n):
        nxt = f"xf{i}" if i < n - 1 else "bgxf"
        filters.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={xfade_dur:.2f}:offset={offset:.3f}[{nxt}]")
        prev = nxt
        offset += clip_dur - xfade_dur
    filters.append(f"[bgxf]trim=duration={total_duration:.3f},setpts=PTS-STARTPTS,format=yuv420p[bgout]")

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        *inputs, "-filter_complex", ";".join(filters),
        "-map", "[bgout]",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        str(out_path),
    ], check=True)


def render_silent_video(
    bg_video: Path,
    scrim_png: Path,
    card_events: list[dict],
    total_duration: float,
    out_video_only: Path,
):
    """Composite light scrim + timed editorial beat captions into high-quality H.264 MP4."""
    inputs = ["-i", str(bg_video), "-i", str(scrim_png)]
    for ev in card_events:
        dur = ev["end"] - ev["start"]
        inputs.extend(["-framerate", str(FPS), "-loop", "1", "-t", f"{dur:.3f}", "-i", str(ev["png"])])

    filters = ["[0:v][1:v]overlay=0:0:format=auto[v0]"]
    prev = "v0"
    for i, ev in enumerate(card_events):
        in_idx = 2 + i
        start, end = ev["start"], ev["end"]
        dur = end - start
        fade_in = min(0.40, dur * 0.22)
        fade_out = min(0.35, dur * 0.22)
        fade_out_st = max(0.0, dur - fade_out)
        ov_label = f"ov{i}"
        next_v = f"v{i + 1}"
        filters.append(
            f"[{in_idx}:v]format=rgba,"
            f"fade=t=in:st=0:d={fade_in:.3f}:alpha=1,"
            f"fade=t=out:st={fade_out_st:.3f}:d={fade_out:.3f}:alpha=1,"
            f"setpts=PTS-STARTPTS+{start:.3f}/TB[{ov_label}]"
        )
        filters.append(
            f"[{prev}][{ov_label}]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})':eof_action=pass[{next_v}]"
        )
        prev = next_v

    fade_out_v = max(0.0, total_duration - 0.7)
    filters.append(f"[{prev}]fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_v:.3f}:d=0.7,format=yuv420p[vfinal]")

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[vfinal]",
        "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-profile:v", "high", "-level", "4.2",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-t", f"{total_duration:.3f}",
        str(out_video_only),
    ], check=True)


def mux_with_audio(
    silent_video: Path,
    audio_path: Path,
    audio_start: float,
    total_duration: float,
    out_mp4: Path,
):
    """Trim cozy ambience audio excerpt, normalize to -14 LUFS with smooth fade-in/out, and mux."""
    fade_out_st = max(0.0, total_duration - 1.4)
    af = (
        f"aresample=44100,aformat=channel_layouts=stereo,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d=0.8,"
        f"afade=t=out:st={fade_out_st:.3f}:d=1.3,"
        f"atrim=0:{total_duration:.3f}"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", str(silent_video),
        "-ss", f"{audio_start:.2f}", "-t", f"{total_duration + 0.5:.2f}", "-i", str(audio_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-af", af,
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ], check=True)


def write_caption(episode: dict, dest: Path):
    beats_summary = "\n".join(f"• {line}" for _, line in episode["beats"][:3])
    lines = [
        episode["caption_hook"],
        "",
        f"🏡 {episode['cover_title'].title()} — {episode['cover_subtitle']}",
        beats_summary,
        "",
        f"🎧 Sound on: {episode['audio_label']}",
        "Save this sanctuary for your dream home & rate it 1–10 below ✨",
        "",
        episode["hashtags"],
    ]
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate 15–19s Living House Tour Reels with custom JPEG thumbnail")
    parser.add_argument("--episode-json", required=True, help="Path to episode JSON file")
    parser.add_argument("--duration", type=float, default=17.0, help="Total reel duration in seconds (14–20)")
    parser.add_argument("--audio-start", type=float, default=3.0, help="Start offset inside ambience MP3")
    parser.add_argument("--handle", type=str, default="", help="Optional Instagram @handle watermark")
    parser.add_argument("--output-name", type=str, default="", help="Custom output base name")
    args = parser.parse_args()

    if not (12.0 <= args.duration <= 22.0):
        raise ValueError("Duration must be between 12 and 22 seconds.")

    episode = json.loads(Path(args.episode_json).read_text(encoding="utf-8"))
    total_dur = args.duration
    slug = args.output_name or f"{episode['slug']}_{int(round(total_dur))}s"

    work_dir = CACHE_DIR / "work" / slug
    cards_dir = work_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    scrim_png = cards_dir / "scrim.png"
    thumb_overlay_png = cards_dir / "cover_overlay.png"
    beats = episode["beats"]
    beat_pngs = [cards_dir / f"beat_{i + 1:02d}.png" for i in range(len(beats))]

    cards = [
        {"html": build_scrim_html(episode, args.handle), "output": str(scrim_png), "omitBackground": True},
        {"html": build_house_thumbnail_html(episode, args.handle), "output": str(thumb_overlay_png), "omitBackground": True},
    ]
    for i, (kicker, line) in enumerate(beats):
        cards.append({
            "html": build_beat_html(kicker, line, i, len(beats)),
            "output": str(beat_pngs[i]),
            "omitBackground": True,
        })

    manifest = {"width": WIDTH, "height": HEIGHT, "cards": cards}
    manifest_path = work_dir / "render_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    print(f"Rendering House Tour cards & cover overlay ({total_dur:.1f}s) via Chromium...")
    subprocess.run(["node", str(RENDER_SCRIPT), str(manifest_path)], check=True)

    scene_paths = [Path(p) for p in episode["scene_paths"]]
    for sp in scene_paths:
        if not sp.exists():
            raise FileNotFoundError(f"Scene image missing: {sp}")

    bg_video = work_dir / "background.mp4"
    print(f"Rendering smooth Ken Burns tour ({len(scene_paths)} scenes)...")
    build_background_video(scene_paths, total_dur, bg_video)

    # Space the 4 editorial captions evenly across the 4 scenes
    seg_dur = total_dur / len(beats)
    card_events = []
    for i, png in enumerate(beat_pngs):
        st = round(max(0.25, i * seg_dur + 0.15), 2)
        en = round(min(total_dur - 0.25, (i + 1) * seg_dur - 0.15), 2)
        card_events.append({"png": png, "start": st, "end": en})

    silent_video = work_dir / "video_silent.mp4"
    print("Compositing Living House video track...")
    render_silent_video(bg_video, scrim_png, card_events, total_dur, silent_video)

    out_mp4 = OUTPUT_DIR / f"{slug}.mp4"
    audio_path = Path(episode["audio_file"])
    print(f"Muxing cozy ambience ({audio_path.name}) -> {out_mp4}")
    mux_with_audio(silent_video, audio_path, args.audio_start, total_dur, out_mp4)

    caption_path = OUTPUT_DIR / f"{slug}_caption.txt"
    write_caption(episode, caption_path)

    cover_path = OUTPUT_DIR / f"{slug}_cover.jpg"
    print(f"Rendering custom 1080x1920 JPEG cover thumbnail -> {cover_path}")
    render_thumbnail_jpg(scene_paths[0], thumb_overlay_png, cover_path)
    thumb_offset_ms = int(round((seg_dur * 0.5) * 1000))

    print("\nDONE!")
    print(f"Reel MP4    : {out_mp4}")
    print(f"Cover JPG   : {cover_path}")
    print(f"Thumb Offset: {thumb_offset_ms} ms")
    print(f"Caption     : {caption_path}")


if __name__ == "__main__":
    main()
