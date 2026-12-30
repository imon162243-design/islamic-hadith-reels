#!/usr/bin/env python3
"""
2D Animated Bengali Islamic Kids Cartoon Generator (1080x1920, 30fps)
Produces charming, kid-friendly Islamic cartoons completely free & self-contained:
  - Real Bangladeshi Bengali neural voices (edge-tts: bn-BD-NabanitaNeural & bn-BD-PradeepNeural)
  - Real audio-amplitude-driven lip-sync for animated characters Zayd & Amina
  - Smooth 30fps 2D vector animation via pycairo (blinking eyes, waving hands, Dua pose,
    bouncing energy, drifting clouds, swaying trees, falling rain, twinkling stars, cute pets)
  - HarfBuzz-shaped Bengali titles, Arabic Duas, and English subtitles via Chromium PNG overlays
  - Gentle halal wordless Islamic hum mixed softly under clear Bengali narration (-14 LUFS)
  - Dedicated 1080x1920 sRGB JPEG cartoon cover thumbnail framed for Instagram 1:1 & 3:4 grids
"""

import argparse
import asyncio
import html
import json
import math
import struct
import subprocess
import unicodedata
import wave
from pathlib import Path

import cairo
import edge_tts

BASE_DIR = Path(__file__).resolve().parent
ASSETS_AUDIO_DIR = BASE_DIR / "assets" / "audio"
CACHE_DIR = BASE_DIR / "cache" / "kids"
OUTPUT_DIR = BASE_DIR / "output" / "kids"
RENDER_SCRIPT = BASE_DIR / "render_cards.mjs"

WIDTH = 1080
HEIGHT = 1920
FPS = 30

# Character voices (Bangladeshi Bengali neural voices, kid-friendly pitch)
VOICE_MAP = {
    "amina": ("bn-BD-NabanitaNeural", "+0%", "+14Hz"),
    "zayd": ("bn-BD-PradeepNeural", "+2%", "+22Hz"),
    "both": ("bn-BD-NabanitaNeural", "+0%", "+12Hz"),
}


def normalize_bangla(text: str) -> str:
    text = text.replace("\u09c7\u09be", "\u09cb").replace("\u09c7\u09d7", "\u09cc")
    return unicodedata.normalize("NFC", text).strip()


def ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def probe_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ], text=True).strip()
    return float(out)


async def synthesize_line_tts(text: str, speaker: str, out_mp3: Path):
    voice, rate, pitch = VOICE_MAP.get(speaker, VOICE_MAP["amina"])
    comm = edge_tts.Communicate(normalize_bangla(text), voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def generate_voiceover_and_envelope(episode: dict, work_dir: Path) -> tuple[Path, list[dict], list[float], float]:
    """
    Generate per-line Bengali TTS audio, build continuous voiceover WAV with crisp pauses,
    and extract a 30fps RMS lip-sync amplitude envelope (0.0..1.0) for each frame.
    """
    tts_dir = work_dir / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)

    intro_pause = 0.85
    gap_sec = 0.38
    outro_pause = 1.25

    async def gen_all():
        tasks = []
        for i, (speaker, _pose, bn_text, _en_text, _show_dua) in enumerate(episode["lines"]):
            tasks.append(synthesize_line_tts(bn_text, speaker, tts_dir / f"line_{i:02d}.mp3"))
        await asyncio.gather(*tasks)

    asyncio.run(gen_all())

    # Convert each line to clean 44.1kHz mono WAV and assemble exact timeline
    timeline = []
    cur_t = intro_pause
    concat_parts = []

    def make_silence(dur: float, dest: Path):
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=44100:cl=mono",
            "-c:a", "pcm_s16le", str(dest),
        ], check=True)

    sil_intro = tts_dir / "sil_intro.wav"
    make_silence(intro_pause, sil_intro)
    concat_parts.append(sil_intro)

    for i, (speaker, pose, bn_text, en_text, show_dua) in enumerate(episode["lines"]):
        mp3 = tts_dir / f"line_{i:02d}.mp3"
        wav = tts_dir / f"line_{i:02d}.wav"
        # Trim tiny trailing silence & normalize each spoken line cleanly
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp3),
            "-af", "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,aresample=44100,aformat=channel_layouts=mono",
            "-c:a", "pcm_s16le", str(wav),
        ], check=True)
        dur = probe_duration(wav)
        timeline.append({
            "index": i,
            "speaker": speaker,
            "pose": pose,
            "bn": normalize_bangla(bn_text),
            "en": en_text.strip(),
            "show_dua": bool(show_dua),
            "start": cur_t,
            "end": cur_t + dur,
        })
        concat_parts.append(wav)
        cur_t += dur
        if i + 1 < len(episode["lines"]):
            sil_gap = tts_dir / f"sil_gap_{i:02d}.wav"
            make_silence(gap_sec, sil_gap)
            concat_parts.append(sil_gap)
            cur_t += gap_sec

    sil_outro = tts_dir / "sil_outro.wav"
    make_silence(outro_pause, sil_outro)
    concat_parts.append(sil_outro)
    total_dur = cur_t + outro_pause

    concat_txt = tts_dir / "voice_concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in concat_parts) + "\n", encoding="utf-8")
    voice_wav = work_dir / "voiceover.wav"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:a", "pcm_s16le", str(voice_wav),
    ], check=True)

    # Extract 30fps RMS lip-sync envelope from WAV samples
    envelope = []
    with wave.open(str(voice_wav), "rb") as wf:
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    step = sr / FPS
    total_video_frames = int(math.ceil(total_dur * FPS))
    for f in range(total_video_frames):
        s0 = int(f * step)
        s1 = min(len(samples), int((f + 1) * step))
        if s1 <= s0:
            envelope.append(0.0)
            continue
        # Subsample every 4th sample for ultra-fast RMS
        acc = 0.0
        cnt = 0
        for idx in range(s0, s1, 4):
            v = samples[idx] / 32768.0
            acc += v * v
            cnt += 1
        rms = math.sqrt(acc / max(1, cnt))
        # Map speech RMS (~0.01..0.22) smoothly to 0.0..1.0 mouth openness
        level = min(1.0, max(0.0, (rms - 0.012) / 0.14))
        envelope.append(level)

    # Smooth envelope lightly so mouth motion looks natural and fluid
    smooth = []
    for i in range(len(envelope)):
        prev_v = envelope[i - 1] if i > 0 else envelope[i]
        next_v = envelope[i + 1] if i + 1 < len(envelope) else envelope[i]
        smooth.append(0.25 * prev_v + 0.50 * envelope[i] + 0.25 * next_v)

    return voice_wav, timeline, smooth, total_dur


# ---------- HARFBUZZ HTML->PNG OVERLAYS (BENGALI + ARABIC + ENGLISH SUBTITLES) ----------

def _card_base_css(w: int, h: int) -> str:
    return f"""
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: {w}px; height: {h}px; overflow: hidden;
      background: transparent;
      -webkit-font-smoothing: antialiased;
      text-rendering: optimizeLegibility;
    }}
    """


def build_title_banner_html(episode: dict) -> str:
    cat_bn = html.escape(normalize_bangla(episode["category_bn"]))
    cat_en = html.escape(episode["category_en"])
    title_bn = html.escape(normalize_bangla(episode["title_bn"]))
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_card_base_css(1080, 260)}
.wrap {{
  width: 1080px; height: 260px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 0 56px;
}}
.cat-pill {{
  display: inline-flex; align-items: center; gap: 10px;
  padding: 7px 24px; border-radius: 999px;
  background: linear-gradient(135deg, #FF9F43, #F5B041);
  border: 3px solid #FFFDF6;
  box-shadow: 0 6px 18px rgba(34, 24, 52, 0.28);
  margin-bottom: 12px;
}}
.cat-bn {{
  font-family: 'Noto Sans Bengali', 'Noto Serif Bengali', sans-serif;
  font-size: 22px; font-weight: 700; color: #2D1E12;
}}
.cat-dot {{ width: 6px; height: 6px; border-radius: 50%; background: #2D1E12; }}
.cat-en {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 17px; font-weight: 800; letter-spacing: 2px; color: #2D1E12;
}}
.title-box {{
  padding: 16px 38px; border-radius: 30px;
  background: rgba(255, 253, 247, 0.94);
  border: 4px solid #F6B93B;
  box-shadow: 0 12px 28px rgba(26, 20, 48, 0.28);
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: 46px; font-weight: 800; color: #1E3A5F;
  text-align: center; line-height: 1.25;
}}
</style></head>
<body><div class="wrap">
  <div class="cat-pill">
    <span class="cat-bn">{cat_bn}</span>
    <span class="cat-dot"></span>
    <span class="cat-en">{cat_en}</span>
  </div>
  <div class="title-box">{title_bn}</div>
</div></body></html>"""


def build_dua_bubble_html(episode: dict) -> str:
    ar_txt = html.escape(episode["ar"].strip())
    ar_bn = html.escape(normalize_bangla(episode["ar_bn"]))
    ar_size = 56 if len(episode["ar"]) <= 24 else 44
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_card_base_css(960, 260)}
.wrap {{
  width: 960px; height: 260px;
  display: flex; align-items: center; justify-content: center;
  padding: 12px 24px;
}}
.bubble {{
  width: 100%; padding: 24px 36px; border-radius: 42px;
  background: linear-gradient(180deg, rgba(255, 253, 244, 0.97) 0%, rgba(255, 245, 218, 0.96) 100%);
  border: 5px solid #F3B63A;
  box-shadow: 0 16px 36px rgba(28, 22, 54, 0.30);
  text-align: center;
}}
.ar {{
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  font-size: {ar_size}px; font-weight: 700; line-height: 1.48;
  color: #1A5E53; direction: rtl; unicode-bidi: isolate;
  margin-bottom: 8px;
}}
.bn {{
  font-family: 'Noto Sans Bengali', 'Noto Serif Bengali', sans-serif;
  font-size: 27px; font-weight: 700; line-height: 1.38;
  color: #2F3640;
}}
</style></head>
<body><div class="wrap"><div class="bubble">
  <div class="ar">{ar_txt}</div>
  <div class="bn">{ar_bn}</div>
</div></div></body></html>"""


def build_subtitle_html(speaker: str, en_text: str, bn_text: str) -> str:
    speaker_label = "জায়িদ · Zayd" if speaker == "zayd" else "আমিনা · Amina"
    badge_bg = "#1B9AAA" if speaker == "zayd" else "#E06D94"
    en_size = 33 if len(en_text) <= 58 else 29
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_card_base_css(1080, 290)}
.wrap {{
  width: 1080px; height: 290px;
  display: flex; flex-direction: column; align-items: center; justify-content: flex-start;
  padding: 12px 58px 0 58px;
}}
.speaker {{
  display: inline-block; padding: 6px 24px; border-radius: 999px;
  background: {badge_bg}; border: 3px solid #FFFFFF;
  font-family: 'Noto Sans Bengali', 'Noto Sans', sans-serif;
  font-size: 21px; font-weight: 700; color: #FFFFFF;
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.28);
  margin-bottom: -16px; z-index: 2;
}}
.box {{
  width: 100%; padding: 28px 34px 22px 34px; border-radius: 30px;
  background: rgba(18, 28, 48, 0.88);
  border: 3.5px solid rgba(255, 224, 140, 0.90);
  box-shadow: 0 14px 32px rgba(0, 0, 0, 0.38);
  text-align: center;
}}
.en {{
  font-family: 'Noto Sans', sans-serif;
  font-size: {en_size}px; font-weight: 700; line-height: 1.32;
  color: #FFFFFF;
  text-shadow: 0 2px 8px rgba(0, 0, 0, 0.6);
  margin-bottom: 10px;
}}
.bn {{
  font-family: 'Noto Sans Bengali', 'Noto Serif Bengali', sans-serif;
  font-size: 24px; font-weight: 500; line-height: 1.4;
  color: #FFE49E;
}}
</style></head>
<body><div class="wrap">
  <div class="speaker">{html.escape(speaker_label)}</div>
  <div class="box">
    <div class="en">{html.escape(en_text)}</div>
    <div class="bn">{html.escape(normalize_bangla(bn_text))}</div>
  </div>
</div></body></html>"""


def build_cover_card_html(episode: dict, handle: str = "") -> str:
    """Grid-safe colorful cartoon cover title card positioned inside Instagram 1:1 (y: 1030–1470px)."""
    cat_bn = html.escape(normalize_bangla(episode["category_bn"]))
    title_bn = html.escape(normalize_bangla(episode["title_bn"]))
    title_en = html.escape(episode["title_en"])
    ar_txt = html.escape(episode["ar"].strip())
    title_size = 56 if len(episode["title_bn"]) <= 24 else 46
    ar_size = 44 if len(episode["ar"]) <= 24 else 36
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_card_base_css(1080, 1920)}
.top-tag {{
  position: absolute; top: 448px; left: 0; right: 0;
  display: flex; justify-content: center;
}}
.top-pill {{
  display: inline-flex; align-items: center; gap: 12px;
  padding: 10px 30px; border-radius: 999px;
  background: linear-gradient(135deg, #FF9F43, #F7C948);
  border: 4px solid #FFFDF6;
  box-shadow: 0 10px 24px rgba(24, 18, 44, 0.34);
  font-family: 'Noto Sans Bengali', 'Noto Sans', sans-serif;
  font-size: 26px; font-weight: 800; color: #2B1B0E;
}}
.bottom-card {{
  position: absolute; left: 56px; right: 56px; top: 1040px;
  padding: 32px 38px 30px 38px; border-radius: 40px;
  background: linear-gradient(180deg, rgba(255, 253, 245, 0.97) 0%, rgba(255, 247, 224, 0.96) 100%);
  border: 6px solid #F5B041;
  box-shadow: 0 22px 48px rgba(18, 16, 40, 0.42);
  display: flex; flex-direction: column; align-items: center; text-align: center;
}}
.ar-pill {{
  display: inline-block; padding: 6px 30px; border-radius: 999px;
  background: #1B7A6E; border: 3px solid #F7D16C;
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  font-size: {ar_size}px; font-weight: 700; color: #FFF9E6;
  direction: rtl; unicode-bidi: isolate;
  margin-bottom: 16px;
}}
.title-bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: {title_size}px; font-weight: 800; line-height: 1.24;
  color: #18365A;
  margin-bottom: 12px;
}}
.sub-en {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 27px; font-weight: 700; color: #C75D2C;
  letter-spacing: 0.4px;
}}
.handle {{
  position: absolute; bottom: 265px; left: 0; right: 0; text-align: center;
  font-family: 'Noto Sans', sans-serif; font-size: 24px; font-weight: 700;
  color: #FFFDF6; text-shadow: 0 3px 12px rgba(0, 0, 0, 0.75);
}}
</style></head>
<body>
  <div class="top-tag"><div class="top-pill">✨ {cat_bn} · ইসলামিক কার্টুন ✨</div></div>
  <div class="bottom-card">
    <div class="ar-pill">{ar_txt}</div>
    <div class="title-bn">{title_bn}</div>
    <div class="sub-en">{title_en} · English Subtitles</div>
  </div>
  {handle_html}
</body></html>"""


def render_text_overlays(episode: dict, timeline: list[dict], work_dir: Path, handle: str) -> dict:
    """Render all Bengali/Arabic/English transparent PNG overlays once via Chromium HarfBuzz."""
    cards_dir = work_dir / "overlays"
    cards_dir.mkdir(parents=True, exist_ok=True)

    title_png = cards_dir / "title.png"
    dua_png = cards_dir / "dua.png"
    cover_png = cards_dir / "cover_card.png"
    sub_pngs = [cards_dir / f"sub_{i:02d}.png" for i in range(len(timeline))]

    # Render full-canvas cover card separately (1080x1920), compact cards at exact sizes
    manifest_full = {
        "width": 1080,
        "height": 1920,
        "cards": [
            {"html": build_cover_card_html(episode, handle), "output": str(cover_png), "omitBackground": True},
        ],
    }
    m1 = work_dir / "manifest_cover.json"
    m1.write_text(json.dumps(manifest_full, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", str(RENDER_SCRIPT), str(m1)], check=True)

    manifest_title = {
        "width": 1080,
        "height": 260,
        "cards": [
            {"html": build_title_banner_html(episode), "output": str(title_png), "omitBackground": True},
        ],
    }
    m2 = work_dir / "manifest_title.json"
    m2.write_text(json.dumps(manifest_title, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", str(RENDER_SCRIPT), str(m2)], check=True)

    manifest_dua = {
        "width": 960,
        "height": 260,
        "cards": [
            {"html": build_dua_bubble_html(episode), "output": str(dua_png), "omitBackground": True},
        ],
    }
    m3 = work_dir / "manifest_dua.json"
    m3.write_text(json.dumps(manifest_dua, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", str(RENDER_SCRIPT), str(m3)], check=True)

    manifest_subs = {
        "width": 1080,
        "height": 290,
        "cards": [
            {
                "html": build_subtitle_html(item["speaker"], item["en"], item["bn"]),
                "output": str(sub_pngs[i]),
                "omitBackground": True,
            }
            for i, item in enumerate(timeline)
        ],
    }
    m4 = work_dir / "manifest_subs.json"
    m4.write_text(json.dumps(manifest_subs, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", str(RENDER_SCRIPT), str(m4)], check=True)

    return {
        "title": cairo.ImageSurface.create_from_png(str(title_png)),
        "dua": cairo.ImageSurface.create_from_png(str(dua_png)),
        "cover_card": cairo.ImageSurface.create_from_png(str(cover_png)),
        "subs": [cairo.ImageSurface.create_from_png(str(p)) for p in sub_pngs],
    }


# ---------- 2D VECTOR CARTOON ENGINE (PYCAIRO, 30FPS) ----------

def rounded_rect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def draw_star(ctx, cx, cy, r_outer, r_inner, color, alpha=1.0, rot=0.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(rot)
    ctx.new_path()
    for i in range(10):
        ang = i * math.pi / 5.0 - math.pi / 2.0
        r = r_outer if i % 2 == 0 else r_inner
        px, py = math.cos(ang) * r, math.sin(ang) * r
        if i == 0:
            ctx.move_to(px, py)
        else:
            ctx.line_to(px, py)
    ctx.close_path()
    ctx.set_source_rgba(color[0], color[1], color[2], alpha)
    ctx.fill()
    ctx.restore()


def draw_heart(ctx, cx, cy, size, color, alpha=1.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(size, size)
    ctx.new_path()
    ctx.move_to(0, 0.35)
    ctx.curve_to(-0.9, -0.25, -0.65, -1.05, 0, -0.45)
    ctx.curve_to(0.65, -1.05, 0.9, -0.25, 0, 0.35)
    ctx.close_path()
    ctx.set_source_rgba(color[0], color[1], color[2], alpha)
    ctx.fill()
    ctx.restore()


def draw_cloud(ctx, cx, cy, scale, alpha=0.92):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(scale, scale)
    ctx.set_source_rgba(1.0, 1.0, 1.0, alpha)
    for ox, oy, r in [(-55, 10, 34), (-20, -14, 44), (24, -10, 40), (60, 10, 32), (0, 16, 36)]:
        ctx.arc(ox, oy, r, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


def draw_crescent_moon(ctx, cx, cy, r, color=(1.0, 0.92, 0.52)):
    ctx.save()
    # Soft glow
    glow = cairo.RadialGradient(cx, cy, r * 0.4, cx, cy, r * 2.4)
    glow.add_color_stop_rgba(0, color[0], color[1], color[2], 0.36)
    glow.add_color_stop_rgba(1, color[0], color[1], color[2], 0.0)
    ctx.set_source(glow)
    ctx.arc(cx, cy, r * 2.4, 0, 2 * math.pi)
    ctx.fill()

    # Crescent using clipping path trick via temporary group
    ctx.push_group()
    ctx.set_source_rgb(*color)
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_operator(cairo.OPERATOR_DEST_OUT)
    ctx.arc(cx + r * 0.42, cy - r * 0.16, r * 0.85, 0, 2 * math.pi)
    ctx.fill()
    ctx.pop_group_to_source()
    ctx.paint()
    ctx.restore()


def draw_lantern(ctx, cx, top_y, t, phase=0.0, scale=1.0):
    sway = math.sin(t * 1.7 + phase) * 0.07
    ctx.save()
    ctx.translate(cx, top_y)
    ctx.rotate(sway)
    ctx.scale(scale, scale)

    # Chain
    ctx.set_source_rgb(0.84, 0.66, 0.28)
    ctx.set_line_width(4)
    ctx.move_to(0, 0)
    ctx.line_to(0, 72)
    ctx.stroke()

    # Warm flickering aura
    flicker = 0.86 + 0.14 * math.sin(t * 8.5 + phase)
    glow = cairo.RadialGradient(0, 128, 10, 0, 128, 115 * flicker)
    glow.add_color_stop_rgba(0, 1.0, 0.86, 0.38, 0.55)
    glow.add_color_stop_rgba(1, 1.0, 0.72, 0.20, 0.0)
    ctx.set_source(glow)
    ctx.arc(0, 128, 115 * flicker, 0, 2 * math.pi)
    ctx.fill()

    # Lantern dome cap
    ctx.set_source_rgb(0.85, 0.62, 0.20)
    ctx.move_to(-26, 94)
    ctx.curve_to(-20, 68, 20, 68, 26, 94)
    ctx.close_path()
    ctx.fill()

    # Glowing glass body
    rounded_rect(ctx, -28, 94, 56, 68, 12)
    grad = cairo.LinearGradient(0, 94, 0, 162)
    grad.add_color_stop_rgb(0, 1.0, 0.96, 0.70)
    grad.add_color_stop_rgb(1, 1.0, 0.74, 0.24)
    ctx.set_source(grad)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.62, 0.40, 0.12)
    ctx.set_line_width(4)
    ctx.stroke()

    # Bottom rim
    rounded_rect(ctx, -32, 160, 64, 12, 6)
    ctx.set_source_rgb(0.76, 0.52, 0.16)
    ctx.fill()
    ctx.restore()


def draw_mosque_silhouette(ctx, cx, base_y, scale=1.0):
    ctx.save()
    ctx.translate(cx, base_y)
    ctx.scale(scale, scale)

    # Twin minarets
    for mx in (-240, 240):
        rounded_rect(ctx, mx - 24, -270, 48, 270, 8)
        ctx.set_source_rgb(0.95, 0.93, 0.85)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.76, 0.72, 0.62)
        ctx.set_line_width(3)
        ctx.stroke()
        # Balcony
        rounded_rect(ctx, mx - 32, -210, 64, 14, 5)
        ctx.set_source_rgb(0.92, 0.72, 0.28)
        ctx.fill()
        # Minaret dome
        ctx.move_to(mx - 24, -270)
        ctx.curve_to(mx - 24, -320, mx + 24, -320, mx + 24, -270)
        ctx.close_path()
        ctx.set_source_rgb(0.16, 0.64, 0.62)
        ctx.fill()
        # Finial
        ctx.set_source_rgb(0.94, 0.76, 0.26)
        ctx.set_line_width(4)
        ctx.move_to(mx, -308)
        ctx.line_to(mx, -335)
        ctx.stroke()

    # Main wall
    rounded_rect(ctx, -205, -170, 410, 170, 14)
    ctx.set_source_rgb(0.97, 0.95, 0.89)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.76, 0.72, 0.62)
    ctx.set_line_width(3)
    ctx.stroke()

    # Side domes
    for dx in (-125, 125):
        ctx.move_to(dx - 55, -170)
        ctx.curve_to(dx - 55, -248, dx + 55, -248, dx + 55, -170)
        ctx.close_path()
        ctx.set_source_rgb(0.20, 0.68, 0.65)
        ctx.fill()

    # Central grand dome
    ctx.move_to(-108, -170)
    ctx.curve_to(-114, -325, 114, -325, 108, -170)
    ctx.close_path()
    dome_grad = cairo.LinearGradient(-100, -310, 100, -170)
    dome_grad.add_color_stop_rgb(0, 0.24, 0.78, 0.72)
    dome_grad.add_color_stop_rgb(1, 0.11, 0.52, 0.54)
    ctx.set_source(dome_grad)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.09, 0.40, 0.42)
    ctx.set_line_width(3.5)
    ctx.stroke()

    # Golden crescent finial on main dome
    ctx.set_source_rgb(0.96, 0.76, 0.24)
    ctx.set_line_width(5)
    ctx.move_to(0, -288)
    ctx.line_to(0, -335)
    ctx.stroke()
    draw_crescent_moon(ctx, 0, -346, 16, color=(0.98, 0.80, 0.26))

    # Arched doorway & windows
    for ax, aw, ah in [(0, 88, 120), (-115, 48, 72), (115, 48, 72)]:
        ctx.new_path()
        ctx.move_to(ax - aw / 2, 0 if ax == 0 else -42)
        ctx.line_to(ax - aw / 2, -ah + aw / 2)
        ctx.arc(ax, -ah + aw / 2, aw / 2, math.pi, 2 * math.pi)
        ctx.line_to(ax + aw / 2, 0 if ax == 0 else -42)
        ctx.close_path()
        ctx.set_source_rgb(0.15, 0.44, 0.48) if ax == 0 else ctx.set_source_rgb(0.96, 0.84, 0.48)
        ctx.fill()

    ctx.restore()


def draw_flower(ctx, cx, cy, sway, petal_color):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(sway)
    # Stem
    ctx.set_source_rgb(0.24, 0.62, 0.28)
    ctx.set_line_width(5)
    ctx.move_to(0, 0)
    ctx.line_to(0, -34)
    ctx.stroke()
    # Petals
    ctx.set_source_rgb(*petal_color)
    for k in range(5):
        a = k * 2 * math.pi / 5
        ctx.arc(math.cos(a) * 10, -38 + math.sin(a) * 10, 8, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(1.0, 0.84, 0.26)
    ctx.arc(0, -38, 6.5, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def draw_butterfly(ctx, cx, cy, t, phase, color):
    flap = abs(math.sin(t * 11.0 + phase))
    x = cx + math.sin(t * 1.4 + phase) * 68
    y = cy + math.cos(t * 2.1 + phase) * 32
    ctx.save()
    ctx.translate(x, y)
    ctx.set_source_rgb(*color)
    # Wings
    ctx.save()
    ctx.scale(max(0.25, flap), 1.0)
    ctx.arc(-13, -7, 13, 0, 2 * math.pi)
    ctx.arc(13, -7, 13, 0, 2 * math.pi)
    ctx.arc(-10, 8, 9, 0, 2 * math.pi)
    ctx.arc(10, 8, 9, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.25, 0.18, 0.28)
    rounded_rect(ctx, -3, -12, 6, 24, 3)
    ctx.fill()
    ctx.restore()


def draw_scene_background(ctx, scene: str, t: float):
    """Draw one of 6 rich animated 2D storybook cartoon worlds."""
    if scene == "starry_bedroom":
        # Deep cozy night sky + nursery wall
        wall = cairo.LinearGradient(0, 0, 0, HEIGHT)
        wall.add_color_stop_rgb(0, 0.11, 0.14, 0.30)
        wall.add_color_stop_rgb(0.62, 0.18, 0.22, 0.42)
        wall.add_color_stop_rgb(1.0, 0.22, 0.18, 0.34)
        ctx.set_source(wall)
        ctx.rectangle(0, 0, WIDTH, HEIGHT)
        ctx.fill()

        # Big arched bedroom window showing crescent moon & stars
        ctx.save()
        ctx.new_path()
        ctx.move_to(260, 950)
        ctx.line_to(260, 560)
        ctx.arc(540, 560, 280, math.pi, 2 * math.pi)
        ctx.line_to(820, 950)
        ctx.close_path()
        sky = cairo.LinearGradient(0, 280, 0, 950)
        sky.add_color_stop_rgb(0, 0.05, 0.08, 0.22)
        sky.add_color_stop_rgb(1, 0.14, 0.20, 0.44)
        ctx.set_source(sky)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.95, 0.84, 0.62)
        ctx.set_line_width(14)
        ctx.stroke()

        # Stars & moon inside window
        draw_crescent_moon(ctx, 640, 470, 58)
        for sx, sy, ph in [(360, 430, 0.0), (455, 365, 1.4), (535, 495, 2.6), (735, 585, 3.8), (390, 610, 4.9), (680, 380, 5.5)]:
            tw = 0.45 + 0.55 * abs(math.sin(t * 2.4 + ph))
            draw_star(ctx, sx, sy, 14 * tw + 5, 6 * tw + 2, (1.0, 0.94, 0.64), alpha=tw, rot=t * 0.4 + ph)
        ctx.restore()

        # Hanging warm Ramadan lanterns on both sides
        draw_lantern(ctx, 145, 220, t, phase=0.2, scale=1.05)
        draw_lantern(ctx, 935, 220, t, phase=1.8, scale=1.05)

        # Warm wooden floor & cozy pastel rug
        ctx.set_source_rgb(0.32, 0.23, 0.26)
        ctx.rectangle(0, 1270, WIDTH, 650)
        ctx.fill()
        ctx.save()
        ctx.translate(540, 1405)
        ctx.scale(1.0, 0.26)
        ctx.arc(0, 0, 440, 0, 2 * math.pi)
        ctx.set_source_rgb(0.45, 0.34, 0.58)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.95, 0.78, 0.36)
        ctx.set_line_width(16)
        ctx.stroke()
        ctx.restore()
        return

    if scene == "cozy_dining":
        # Warm pastel cream kitchen/dining wall
        wall = cairo.LinearGradient(0, 0, 0, HEIGHT)
        wall.add_color_stop_rgb(0, 1.0, 0.95, 0.84)
        wall.add_color_stop_rgb(0.65, 0.99, 0.89, 0.74)
        wall.add_color_stop_rgb(1.0, 0.84, 0.65, 0.44)
        ctx.set_source(wall)
        ctx.rectangle(0, 0, WIDTH, HEIGHT)
        ctx.fill()

        # Sunlit arched window in center-back
        ctx.new_path()
        ctx.move_to(300, 920)
        ctx.line_to(300, 560)
        ctx.arc(540, 560, 240, math.pi, 2 * math.pi)
        ctx.line_to(780, 920)
        ctx.close_path()
        sky = cairo.LinearGradient(0, 320, 0, 920)
        sky.add_color_stop_rgb(0, 0.48, 0.82, 0.98)
        sky.add_color_stop_rgb(1, 0.82, 0.95, 1.0)
        ctx.set_source(sky)
        ctx.fill()
        ctx.save()
        ctx.new_path()
        ctx.move_to(300, 920)
        ctx.line_to(300, 560)
        ctx.arc(540, 560, 240, math.pi, 2 * math.pi)
        ctx.line_to(780, 920)
        ctx.close_path()
        ctx.clip()
        draw_cloud(ctx, 360 + ((t * 22) % 480) - 80, 520, 0.75)
        draw_cloud(ctx, 640 + ((t * 16) % 480) - 180, 620, 0.60)
        ctx.restore()
        # Crisp window frame arch
        ctx.new_path()
        ctx.move_to(300, 920)
        ctx.line_to(300, 560)
        ctx.arc(540, 560, 240, math.pi, 2 * math.pi)
        ctx.line_to(780, 920)
        ctx.close_path()
        ctx.set_source_rgb(0.76, 0.54, 0.30)
        ctx.set_line_width(14)
        ctx.stroke()

        draw_lantern(ctx, 140, 240, t, phase=0.5, scale=0.95)
        draw_lantern(ctx, 940, 240, t, phase=2.1, scale=0.95)

        # Warm floor
        ctx.set_source_rgb(0.78, 0.57, 0.36)
        ctx.rectangle(0, 1260, WIDTH, 660)
        ctx.fill()

        # Cozy dining table positioned neatly in the center between Zayd & Amina
        for lx in (442, 622):
            rounded_rect(ctx, lx, 1272, 18, 92, 6)
            ctx.set_source_rgb(0.46, 0.28, 0.14)
            ctx.fill()
        rounded_rect(ctx, 412, 1252, 256, 30, 14)
        ctx.set_source_rgb(0.58, 0.36, 0.19)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.38, 0.22, 0.10)
        ctx.set_line_width(4)
        ctx.stroke()
        # Steaming bowl of food + red apple + water jug on table
        ctx.set_source_rgb(0.95, 0.46, 0.34)
        ctx.arc(540, 1252, 42, 0, math.pi)
        ctx.close_path()
        ctx.fill()
        # Rising steam wisps
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.78)
        ctx.set_line_width(4.5)
        for sx, ph in [(524, 0.0), (540, 1.3), (556, 2.5)]:
            off = math.sin(t * 3.5 + ph) * 7
            ctx.move_to(sx, 1236)
            ctx.curve_to(sx - 9 + off, 1214, sx + 9 - off, 1196, sx + off, 1176)
            ctx.stroke()
        # Red apple
        ctx.set_source_rgb(0.88, 0.22, 0.24)
        ctx.arc(458, 1238, 16, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(0.24, 0.68, 0.30)
        ctx.arc(466, 1222, 6, 0, 2 * math.pi)
        ctx.fill()
        # Water jug
        rounded_rect(ctx, 600, 1206, 32, 46, 10)
        ctx.set_source_rgb(0.42, 0.80, 0.94)
        ctx.fill()
        return

    if scene == "school_classroom":
        wall = cairo.LinearGradient(0, 0, 0, HEIGHT)
        wall.add_color_stop_rgb(0, 0.98, 0.96, 0.88)
        wall.add_color_stop_rgb(0.68, 0.94, 0.90, 0.78)
        wall.add_color_stop_rgb(1.0, 0.76, 0.60, 0.42)
        ctx.set_source(wall)
        ctx.rectangle(0, 0, WIDTH, HEIGHT)
        ctx.fill()

        # Classroom green chalkboard with golden crescent & star
        rounded_rect(ctx, 160, 460, 760, 440, 26)
        ctx.set_source_rgb(0.14, 0.42, 0.34)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.68, 0.44, 0.22)
        ctx.set_line_width(18)
        ctx.stroke()
        draw_crescent_moon(ctx, 320, 610, 42, color=(1.0, 0.90, 0.45))
        for i, (sx, sy) in enumerate([(470, 560), (570, 620), (670, 555), (770, 615)]):
            tw = 0.7 + 0.3 * math.sin(t * 3.0 + i)
            draw_star(ctx, sx, sy, 22 * tw, 10 * tw, (1.0, 0.92, 0.55), alpha=0.92, rot=t * 0.3 + i)

        # Warm wooden classroom floor
        ctx.set_source_rgb(0.75, 0.56, 0.38)
        ctx.rectangle(0, 1265, WIDTH, 655)
        ctx.fill()
        return

    if scene == "rainy_courtyard":
        # Soft atmospheric rainy sky
        sky = cairo.LinearGradient(0, 0, 0, 1320)
        sky.add_color_stop_rgb(0, 0.28, 0.45, 0.64)
        sky.add_color_stop_rgb(0.6, 0.48, 0.66, 0.80)
        sky.add_color_stop_rgb(1, 0.68, 0.82, 0.88)
        ctx.set_source(sky)
        ctx.rectangle(0, 0, WIDTH, 1350)
        ctx.fill()

        # Soft drifting rainclouds
        for i, (bx, by, sc, spd) in enumerate([(180, 390, 1.35, 16), (620, 450, 1.25, 12), (920, 370, 1.15, 20)]):
            cx = (bx + t * spd) % (WIDTH + 260) - 130
            draw_cloud(ctx, cx, by, sc, alpha=0.72)

        # Courtyard mosque arch silhouette in distance
        draw_mosque_silhouette(ctx, 540, 1220, scale=0.88)

        # Courtyard stone tiles floor
        ctx.set_source_rgb(0.62, 0.68, 0.72)
        ctx.rectangle(0, 1220, WIDTH, 700)
        ctx.fill()
        # Subtle puddle reflections
        ctx.set_source_rgba(0.45, 0.68, 0.86, 0.42)
        for px, py, rx in [(240, 1370, 88), (540, 1350, 110), (830, 1380, 84)]:
            ctx.save()
            ctx.translate(px, py)
            ctx.scale(1.0, 0.24)
            ctx.arc(0, 0, rx, 0, 2 * math.pi)
            ctx.fill()
            # Expanding raindrop ripple
            rip = ((t * 1.4 + px * 0.01) % 1.0)
            ctx.set_source_rgba(1.0, 1.0, 1.0, (1.0 - rip) * 0.6)
            ctx.set_line_width(4)
            ctx.arc(0, 0, rx * 0.2 + rx * 0.65 * rip, 0, 2 * math.pi)
            ctx.stroke()
            ctx.restore()

        draw_lantern(ctx, 135, 240, t, phase=0.4, scale=1.0)
        draw_lantern(ctx, 945, 240, t, phase=2.0, scale=1.0)

        # Animated falling raindrops!
        ctx.set_source_rgba(0.88, 0.96, 1.0, 0.58)
        ctx.set_line_width(3.5)
        for i in range(44):
            rx = ((i * 97) % WIDTH + (t * 95)) % WIDTH
            ry = ((i * 151) % 1380 + (t * 620)) % 1380
            ctx.move_to(rx, ry)
            ctx.line_to(rx - 10, ry + 32)
            ctx.stroke()
        return

    # Default sunny worlds: "mosque_garden" or "sunny_park"
    sky = cairo.LinearGradient(0, 0, 0, 1280)
    sky.add_color_stop_rgb(0, 0.34, 0.74, 0.98)
    sky.add_color_stop_rgb(0.55, 0.66, 0.90, 1.0)
    sky.add_color_stop_rgb(1.0, 0.98, 0.96, 0.80)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, WIDTH, 1340)
    ctx.fill()

    # Smiling golden sun with gently rotating rays
    sun_x, sun_y = 890, 420
    sun_glow = cairo.RadialGradient(sun_x, sun_y, 35, sun_x, sun_y, 175)
    sun_glow.add_color_stop_rgba(0, 1.0, 0.94, 0.52, 0.75)
    sun_glow.add_color_stop_rgba(1, 1.0, 0.88, 0.35, 0.0)
    ctx.set_source(sun_glow)
    ctx.arc(sun_x, sun_y, 175, 0, 2 * math.pi)
    ctx.fill()
    ctx.save()
    ctx.translate(sun_x, sun_y)
    ctx.rotate(t * 0.25)
    ctx.set_source_rgba(1.0, 0.90, 0.38, 0.65)
    ctx.set_line_width(7)
    for k in range(12):
        a = k * math.pi / 6.0
        ctx.move_to(math.cos(a) * 76, math.sin(a) * 76)
        ctx.line_to(math.cos(a) * 108, math.sin(a) * 108)
        ctx.stroke()
    ctx.restore()
    ctx.set_source_rgb(1.0, 0.88, 0.30)
    ctx.arc(sun_x, sun_y, 64, 0, 2 * math.pi)
    ctx.fill()

    # Drifting fluffy cartoon clouds
    for bx, by, sc, spd in [(180, 420, 1.15, 18), (540, 505, 0.95, 13), (860, 560, 0.85, 22)]:
        cx = (bx + t * spd) % (WIDTH + 280) - 140
        draw_cloud(ctx, cx, by, sc, alpha=0.92)

    # Back rolling hill
    ctx.set_source_rgb(0.46, 0.80, 0.44)
    ctx.move_to(0, 1180)
    ctx.curve_to(320, 1020, 760, 1040, WIDTH, 1160)
    ctx.line_to(WIDTH, HEIGHT)
    ctx.line_to(0, HEIGHT)
    ctx.close_path()
    ctx.fill()

    # Background mosque for mosque_garden, or fluffy trees for sunny_park
    if scene == "mosque_garden":
        draw_mosque_silhouette(ctx, 540, 1155, scale=0.92)
    else:
        for tx, ty, sc in [(165, 1120, 1.1), (915, 1130, 1.15), (540, 1085, 0.85)]:
            sway = math.sin(t * 1.5 + tx * 0.01) * 7
            ctx.save()
            ctx.translate(tx, ty)
            ctx.scale(sc, sc)
            rounded_rect(ctx, -18, -120, 36, 130, 10)
            ctx.set_source_rgb(0.55, 0.36, 0.22)
            ctx.fill()
            ctx.set_source_rgb(0.24, 0.66, 0.34)
            for ox, oy, r in [(-44 + sway, -145, 58), (44 + sway, -145, 58), (sway, -195, 68)]:
                ctx.arc(ox, oy, r, 0, 2 * math.pi)
                ctx.fill()
            ctx.restore()

    # Foreground vibrant meadow
    meadow = cairo.LinearGradient(0, 1160, 0, HEIGHT)
    meadow.add_color_stop_rgb(0, 0.38, 0.78, 0.36)
    meadow.add_color_stop_rgb(1, 0.22, 0.56, 0.26)
    ctx.set_source(meadow)
    ctx.move_to(0, 1230)
    ctx.curve_to(360, 1170, 720, 1180, WIDTH, 1230)
    ctx.line_to(WIDTH, HEIGHT)
    ctx.line_to(0, HEIGHT)
    ctx.close_path()
    ctx.fill()

    # Swaying colorful flowers & fluttering butterflies
    flowers = [
        (115, 1345, (1.0, 0.48, 0.58)),
        (185, 1380, (1.0, 0.78, 0.28)),
        (895, 1365, (0.98, 0.52, 0.78)),
        (965, 1340, (0.58, 0.78, 1.0)),
    ]
    for fx, fy, col in flowers:
        draw_flower(ctx, fx, fy, math.sin(t * 2.2 + fx * 0.02) * 0.14, col)

    draw_butterfly(ctx, 210, 775, t, 0.4, (1.0, 0.66, 0.28))
    draw_butterfly(ctx, 860, 785, t, 2.3, (0.96, 0.52, 0.76))


def draw_pet(ctx, pet: str, t: float):
    if pet == "cat":
        cx, cy = 540, 1320
        bob = math.sin(t * 3.0) * 3.5
        blink = (t % 3.6) > 3.45
        ctx.save()
        ctx.translate(cx, cy + bob)
        # Wagging tail
        wag = math.sin(t * 4.5) * 18
        ctx.set_source_rgb(0.96, 0.62, 0.26)
        ctx.set_line_width(14)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(38, 18)
        ctx.curve_to(74, 8, 72 + wag, -34, 54 + wag, -46)
        ctx.stroke()
        # Body
        ctx.save()
        ctx.scale(1.0, 0.85)
        ctx.arc(0, 14, 48, 0, 2 * math.pi)
        ctx.set_source_rgb(0.98, 0.68, 0.32)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.32, 0.20, 0.14)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.restore()
        # Ears
        for s in (-1, 1):
            ctx.move_to(s * 34, -44)
            ctx.line_to(s * 42, -82)
            ctx.line_to(s * 10, -60)
            ctx.close_path()
            ctx.set_source_rgb(0.98, 0.68, 0.32)
            ctx.fill_preserve()
            ctx.set_source_rgb(0.32, 0.20, 0.14)
            ctx.set_line_width(4)
            ctx.stroke()
        # Head
        ctx.arc(0, -38, 42, 0, 2 * math.pi)
        ctx.set_source_rgb(0.99, 0.72, 0.36)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.32, 0.20, 0.14)
        ctx.set_line_width(4)
        ctx.stroke()
        # Eyes
        for ex in (-15, 15):
            if blink:
                ctx.set_source_rgb(0.22, 0.16, 0.14)
                ctx.set_line_width(4)
                ctx.arc(ex, -42, 7, 0.1, math.pi - 0.1)
                ctx.stroke()
            else:
                ctx.set_source_rgb(0.16, 0.14, 0.18)
                ctx.arc(ex, -42, 6.5, 0, 2 * math.pi)
                ctx.fill()
                ctx.set_source_rgb(1, 1, 1)
                ctx.arc(ex - 2, -44, 2.4, 0, 2 * math.pi)
                ctx.fill()
        # Cute nose & smile
        ctx.set_source_rgb(0.92, 0.45, 0.52)
        ctx.arc(0, -31, 4.5, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(0.28, 0.18, 0.16)
        ctx.set_line_width(3)
        ctx.arc(-5, -26, 5, 0, math.pi)
        ctx.stroke()
        ctx.arc(5, -26, 5, 0, math.pi)
        ctx.stroke()
        ctx.restore()
    elif pet == "bird":
        hop = abs(math.sin(t * 3.8)) * 18
        cx, cy = 540, 1300 - hop
        wing_ang = math.sin(t * 14.0) * 0.45
        ctx.save()
        ctx.translate(cx, cy)
        # Round cute bluebird body
        ctx.set_source_rgb(0.26, 0.72, 0.96)
        ctx.arc(0, 0, 32, 0, 2 * math.pi)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.16, 0.34, 0.52)
        ctx.set_line_width(3.5)
        ctx.stroke()
        # Belly
        ctx.set_source_rgb(0.94, 0.98, 1.0)
        ctx.arc(4, 8, 19, 0, 2 * math.pi)
        ctx.fill()
        # Flapping wing
        ctx.save()
        ctx.translate(-8, -2)
        ctx.rotate(wing_ang)
        ctx.set_source_rgb(0.18, 0.58, 0.86)
        ctx.scale(1.0, 0.6)
        ctx.arc(-8, 0, 18, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
        # Eye & beak
        ctx.set_source_rgb(0.12, 0.14, 0.20)
        ctx.arc(12, -8, 5, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(1, 1, 1)
        ctx.arc(13.5, -10, 2, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.74, 0.18)
        ctx.move_to(28, -5)
        ctx.line_to(44, 0)
        ctx.line_to(28, 7)
        ctx.close_path()
        ctx.fill()
        ctx.restore()


def draw_kid_character(
    ctx,
    kind: str,
    cx: float,
    base_y: float,
    t: float,
    is_speaking: bool,
    mouth_open: float,
    pose: str,
    scale: float = 1.0,
):
    """
    Draw adorable animated Muslim kid character ('zayd' or 'amina') with:
      - Smooth breathing & cheerful speaker bounce
      - Natural periodic eye blinking + happy eyes
      - Real audio-driven lip-sync mouth movement
      - Animated waving arm, Dua hands pose (with golden sparkles), or expressive gesture
    """
    outline = (0.20, 0.16, 0.26)
    skin = (0.98, 0.82, 0.69) if kind == "amina" else (0.95, 0.77, 0.63)
    cheek = (0.98, 0.56, 0.62)

    # Gentle motion
    phase = 0.0 if kind == "zayd" else 1.7
    breath = math.sin(t * 2.6 + phase) * 5.0
    talk_bounce = abs(math.sin(t * 7.0)) * (8.0 * mouth_open) if is_speaking else 0.0
    happy_bounce = abs(math.sin(t * 5.2 + phase)) * 12.0 if pose == "happy" else 0.0
    head_tilt = math.sin(t * 2.2 + phase) * (0.055 if is_speaking else 0.025)
    if pose == "think":
        head_tilt = -0.11

    blink_cycle = (t + phase * 1.1) % 3.4
    is_blinking = blink_cycle > 3.24
    happy_eyes = (pose == "happy" and not is_speaking) or (pose == "dua" and math.sin(t * 1.8) > 0.4)

    ctx.save()
    ctx.translate(cx, base_y - talk_bounce - happy_bounce)
    ctx.scale(scale, scale)

    # Soft ground shadow
    ctx.save()
    ctx.translate(0, 12)
    ctx.scale(1.0, 0.22)
    ctx.arc(0, 0, 118, 0, 2 * math.pi)
    ctx.set_source_rgba(0.08, 0.12, 0.20, 0.22)
    ctx.fill()
    ctx.restore()

    # Shoes / feet
    for fx in (-38, 38):
        ctx.save()
        ctx.translate(fx, -6)
        ctx.scale(1.2, 0.65)
        ctx.arc(0, 0, 26, 0, 2 * math.pi)
        ctx.set_source_rgb(0.28, 0.24, 0.34)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.restore()

    # Torso / Modest Outfit (Zayd: teal kurta, Amina: pastel rose dress)
    ctx.save()
    ctx.translate(0, breath * 0.4)
    if kind == "zayd":
        outfit_top = (0.16, 0.66, 0.72)
        outfit_bot = (0.11, 0.50, 0.58)
        trim = (0.97, 0.82, 0.38)
        # Pants peeking below kurta
        for lx in (-34, 34):
            rounded_rect(ctx, lx - 19, -86, 38, 72, 14)
            ctx.set_source_rgb(0.95, 0.94, 0.90)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(4)
            ctx.stroke()
        # Kurta tunic
        ctx.new_path()
        ctx.move_to(-66, -245)
        ctx.line_to(66, -245)
        ctx.line_to(84, -62)
        ctx.line_to(-84, -62)
        ctx.close_path()
        grad = cairo.LinearGradient(0, -245, 0, -62)
        grad.add_color_stop_rgb(0, *outfit_top)
        grad.add_color_stop_rgb(1, *outfit_bot)
        ctx.set_source(grad)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.5)
        ctx.stroke()
        # Embroidered gold collar placket
        rounded_rect(ctx, -14, -244, 28, 68, 10)
        ctx.set_source_rgb(*trim)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(3)
        ctx.stroke()
    else:
        outfit_top = (0.93, 0.52, 0.66)
        outfit_bot = (0.82, 0.38, 0.55)
        trim = (1.0, 0.90, 0.55)
        # Flowing pastel dress
        ctx.new_path()
        ctx.move_to(-62, -242)
        ctx.line_to(62, -242)
        ctx.curve_to(94, -140, 104, -50, 96, -20)
        ctx.line_to(-96, -20)
        ctx.curve_to(-104, -50, -94, -140, -62, -242)
        ctx.close_path()
        grad = cairo.LinearGradient(0, -242, 0, -20)
        grad.add_color_stop_rgb(0, *outfit_top)
        grad.add_color_stop_rgb(1, *outfit_bot)
        ctx.set_source(grad)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.5)
        ctx.stroke()
        # Pretty sash & bow
        rounded_rect(ctx, -74, -162, 148, 22, 10)
        ctx.set_source_rgb(*trim)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(3)
        ctx.stroke()

    # Arms (Left & Right) with smooth animated poses
    sleeve_col = (0.16, 0.66, 0.72) if kind == "zayd" else (0.93, 0.52, 0.66)

    def draw_arm(side: int, angle_deg: float, raise_for_dua: bool = False):
        sx = side * 64
        sy = -218
        ctx.save()
        ctx.translate(sx, sy)
        if raise_for_dua:
            # Cupped hands raised gently inward in front of chest for Dua
            ctx.rotate(math.radians(side * 46 + math.sin(t * 2.5) * 3.5))
            rounded_rect(ctx, -16, 0, 32, 74, 15)
            ctx.set_source_rgb(*sleeve_col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(4)
            ctx.stroke()
            # Hand cupped gently upward together
            ctx.set_source_rgb(*skin)
            ctx.arc(0, 78, 19, 0, 2 * math.pi)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(3.5)
            ctx.stroke()
        else:
            ctx.rotate(math.radians(angle_deg))
            rounded_rect(ctx, -16, 0, 32, 92, 15)
            ctx.set_source_rgb(*sleeve_col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(4)
            ctx.stroke()
            ctx.set_source_rgb(*skin)
            ctx.arc(0, 98, 18, 0, 2 * math.pi)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(3.5)
            ctx.stroke()
        ctx.restore()

    if pose == "dua":
        draw_arm(-1, 0, raise_for_dua=True)
        draw_arm(1, 0, raise_for_dua=True)
    elif pose == "wave":
        wave_ang = math.sin(t * 8.0 + phase) * 20
        if kind == "zayd":
            draw_arm(-1, 138 + wave_ang)
            draw_arm(1, -18 - math.sin(t * 2.4) * 5)
        else:
            draw_arm(-1, 18 + math.sin(t * 2.4) * 5)
            draw_arm(1, -138 + wave_ang)
    elif pose == "happy":
        cheer = math.sin(t * 6.5 + phase) * 14
        draw_arm(-1, 125 + cheer)
        draw_arm(1, -125 - cheer)
    elif pose == "talk" and is_speaking:
        gest = math.sin(t * 5.2 + phase) * 18 * (0.4 + mouth_open)
        draw_arm(-1, 32 + gest)
        draw_arm(1, -32 - gest * 0.7)
    else:
        idle = math.sin(t * 2.2 + phase) * 5
        draw_arm(-1, 16 + idle)
        draw_arm(1, -16 - idle)
    ctx.restore()

    # Head + Hijab / Tupi
    ctx.save()
    ctx.translate(0, -318 + breath)
    ctx.rotate(head_tilt)

    if kind == "amina":
        # Soft pastel hijab draping gently over shoulders
        hijab_main = (0.97, 0.74, 0.84)
        hijab_shade = (0.89, 0.56, 0.70)
        ctx.new_path()
        ctx.arc(0, -8, 94, math.pi * 0.88, math.pi * 2.12)
        ctx.curve_to(98, 65, 84, 110, 56, 114)
        ctx.curve_to(24, 124, -24, 124, -56, 114)
        ctx.curve_to(-84, 110, -98, 65, -88, 22)
        ctx.close_path()
        hgrad = cairo.LinearGradient(0, -100, 0, 120)
        hgrad.add_color_stop_rgb(0, *hijab_main)
        hgrad.add_color_stop_rgb(1, *hijab_shade)
        ctx.set_source(hgrad)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.5)
        ctx.stroke()

        # Cute flower pin on hijab
        draw_flower(ctx, 62, -40, 0.35, (1.0, 0.94, 0.52))
    else:
        # Ears & soft dark hair peeking under tupi
        for ex in (-76, 76):
            ctx.set_source_rgb(*skin)
            ctx.arc(ex, 6, 17, 0, 2 * math.pi)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(3.5)
            ctx.stroke()

    # Face oval
    ctx.save()
    ctx.scale(1.0, 0.96)
    ctx.arc(0, 0, 76 if kind == "zayd" else 69, 0, 2 * math.pi)
    ctx.set_source_rgb(*skin)
    ctx.fill_preserve()
    ctx.set_source_rgb(*outline)
    ctx.set_line_width(4.5)
    ctx.stroke()
    ctx.restore()

    if kind == "zayd":
        # Hair fringe & crisp white embroidered Tupi (kufi cap)
        ctx.set_source_rgb(0.18, 0.14, 0.16)
        ctx.arc(0, -18, 74, math.pi * 1.08, math.pi * 1.92)
        ctx.close_path()
        ctx.fill()
        # Crisp white kufi cap
        rounded_rect(ctx, -64, -102, 128, 56, 26)
        ctx.set_source_rgb(0.99, 0.98, 0.95)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.5)
        ctx.stroke()
        # Gold embroidery band on tupi
        ctx.set_source_rgb(0.94, 0.76, 0.28)
        ctx.set_line_width(5)
        ctx.move_to(-56, -58)
        ctx.line_to(56, -58)
        ctx.stroke()
    else:
        # Inner hijab soft trim arc framing face cleanly
        ctx.set_source_rgb(0.98, 0.88, 0.92)
        ctx.set_line_width(6)
        ctx.arc(0, -4, 71, math.pi * 1.05, math.pi * 1.95)
        ctx.stroke()

    # Rosy cartoon cheeks
    for cx_b in (-42, 42):
        ctx.save()
        ctx.translate(cx_b, 20)
        ctx.scale(1.3, 0.75)
        ctx.arc(0, 0, 12, 0, 2 * math.pi)
        ctx.set_source_rgba(cheek[0], cheek[1], cheek[2], 0.42)
        ctx.fill()
        ctx.restore()

    # Expressive eyebrows
    ctx.set_source_rgb(0.22, 0.16, 0.18)
    ctx.set_line_width(4.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    brow_lift = -5 if (pose in ("happy", "wave") or mouth_open > 0.45) else 0
    for s in (-1, 1):
        ctx.move_to(s * 16, -26 + brow_lift)
        ctx.curve_to(s * 26, -34 + brow_lift, s * 36, -33 + brow_lift, s * 44, -25 + brow_lift)
        ctx.stroke()

    # Expressive big glossy eyes (blinking / happy / sparkly open)
    for ex in (-28, 28):
        if is_blinking:
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(5)
            ctx.arc(ex, -4, 12, 0.15, math.pi - 0.15)
            ctx.stroke()
        elif happy_eyes:
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(5.5)
            ctx.arc(ex, 4, 13, math.pi + 0.2, 2 * math.pi - 0.2)
            ctx.stroke()
        else:
            # White sclera + dark pupil + dual catchlights
            ctx.set_source_rgb(1, 1, 1)
            ctx.arc(ex, -4, 15.5, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(0.14, 0.12, 0.18)
            ctx.arc(ex, -4, 11.5, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(1, 1, 1)
            ctx.arc(ex - 4, -9, 4.4, 0, 2 * math.pi)
            ctx.fill()
            ctx.arc(ex + 4, 0, 2.1, 0, 2 * math.pi)
            ctx.fill()

    # Cute tiny nose
    ctx.set_source_rgb(0.84, 0.62, 0.50)
    ctx.arc(0, 12, 4.2, 0, 2 * math.pi)
    ctx.fill()

    # Audio-synced lip-sync mouth!
    if is_speaking and mouth_open > 0.08:
        mh = 7 + mouth_open * 19
        mw = 14 + mouth_open * 10
        ctx.save()
        ctx.translate(0, 32)
        ctx.scale(mw / 16.0, mh / 14.0)
        ctx.arc(0, 0, 14, 0, 2 * math.pi)
        ctx.set_source_rgb(0.58, 0.16, 0.24)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(3.0)
        ctx.stroke()
        # Cute little tongue highlight
        ctx.set_source_rgb(0.95, 0.45, 0.52)
        ctx.arc(0, 6, 7.5, math.pi, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    else:
        # Warm joyful smile
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.8)
        ctx.arc(0, 24, 18, 0.22, math.pi - 0.22)
        ctx.stroke()

    ctx.restore()  # end head

    # Golden Dua sparkles / floating hearts when making Dua or showing kindness
    if pose == "dua":
        for k in range(5):
            ang = t * 2.2 + k * (2 * math.pi / 5)
            sp_x = math.cos(ang) * 95
            sp_y = -210 - ((t * 48 + k * 35) % 130)
            a = 0.45 + 0.55 * abs(math.sin(t * 4.0 + k))
            draw_star(ctx, sp_x, sp_y, 13, 5.5, (1.0, 0.88, 0.34), alpha=a, rot=t + k)
    elif pose in ("kind", "happy") and is_speaking:
        for k in range(3):
            hx = -55 + k * 55 + math.sin(t * 3 + k) * 14
            hy = -390 - ((t * 42 + k * 45) % 110)
            draw_heart(ctx, hx, hy, 16, (1.0, 0.42, 0.58), alpha=0.82)

    ctx.restore()


def blit_centered(ctx, surface: cairo.ImageSurface, cx: float, cy: float, scale: float = 1.0, alpha: float = 1.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    w, h = surface.get_width(), surface.get_height()
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(scale, scale)
    ctx.set_source_surface(surface, -w / 2.0, -h / 2.0)
    ctx.paint_with_alpha(alpha)
    ctx.restore()


def render_animated_video_and_cover(
    episode: dict,
    timeline: list[dict],
    envelope: list[float],
    total_dur: float,
    overlays: dict,
    out_silent_mp4: Path,
    out_cover_jpg: Path,
):
    """Stream 30fps anti-aliased 2D cartoon frames directly into ffmpeg and render custom JPEG cover."""
    total_frames = int(math.ceil(total_dur * FPS))
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, WIDTH, HEIGHT)
    ctx = cairo.Context(surface)

    # First render crisp 1080x1920 cartoon cover JPEG (both characters smiling/waving inside 1:1 grid!)
    t_cover = 1.2
    draw_scene_background(ctx, episode["scene"], t_cover)
    draw_pet(ctx, episode.get("pet", "none"), t_cover)
    draw_kid_character(ctx, "zayd", 330, 1085, t_cover, is_speaking=False, mouth_open=0.0, pose="wave", scale=0.96)
    draw_kid_character(ctx, "amina", 750, 1085, t_cover, is_speaking=False, mouth_open=0.0, pose="dua", scale=0.96)
    # Floating golden sparkles around characters on cover
    for sx, sy, r in [(175, 620, 18), (540, 560, 22), (905, 610, 18), (540, 960, 15)]:
        draw_star(ctx, sx, sy, r, r * 0.44, (1.0, 0.90, 0.36), alpha=0.95, rot=0.3)
    # Composite grid-safe Bengali/Arabic/English cartoon cover overlay
    ctx.set_source_surface(overlays["cover_card"], 0, 0)
    ctx.paint()

    cover_tmp_png = out_cover_jpg.with_suffix(".tmp.png")
    surface.write_to_png(str(cover_tmp_png))
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-i", str(cover_tmp_png),
        "-vf", "format=yuvj420p",
        "-frames:v", "1", "-q:v", "2", "-update", "1",
        str(out_cover_jpg),
    ], check=True)
    cover_tmp_png.unlink(missing_ok=True)
    print(f"Rendered custom cartoon cover JPEG: {out_cover_jpg}")

    # Pipe 30fps raw BGRA frames directly into ffmpeg H.264 encoder
    ff_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgra", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS),
        "-i", "-",
        "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-profile:v", "high", "-level", "4.2",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        str(out_silent_mp4),
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)

    # Track when Dua bubble first activates for smooth bouncy pop-in
    dua_first_start = next((item["start"] for item in timeline if item["show_dua"]), None)

    try:
        for f in range(total_frames):
            t = f / FPS
            amp = envelope[f] if f < len(envelope) else 0.0

            # Determine active dialogue line
            active_item = None
            for item in timeline:
                if item["start"] <= t <= item["end"] + 0.12:
                    active_item = item
                    break

            zayd_speak = active_item is not None and active_item["speaker"] in ("zayd", "both")
            amina_speak = active_item is not None and active_item["speaker"] in ("amina", "both")

            if active_item is None:
                zayd_pose = "wave" if t < 1.2 else "happy"
                amina_pose = "wave" if t < 1.2 else "happy"
            else:
                zayd_pose = active_item["pose"] if zayd_speak else ("happy" if active_item["pose"] == "happy" else "talk")
                amina_pose = active_item["pose"] if amina_speak else ("happy" if active_item["pose"] == "happy" else "talk")
                if active_item["pose"] == "dua":
                    zayd_pose = "dua"
                    amina_pose = "dua"

            # 1. Animated storybook background
            draw_scene_background(ctx, episode["scene"], t)

            # 2. Animated pet sidekick (if episode has cat/bird)
            draw_pet(ctx, episode.get("pet", "none"), t)

            # 3. Animated Muslim kid characters Zayd & Amina with real lip-sync!
            draw_kid_character(
                ctx, "zayd", 315, 1345, t,
                is_speaking=zayd_speak, mouth_open=amp if zayd_speak else 0.0,
                pose=zayd_pose, scale=1.05 if zayd_speak else 0.99,
            )
            draw_kid_character(
                ctx, "amina", 765, 1345, t,
                is_speaking=amina_speak, mouth_open=amp if amina_speak else 0.0,
                pose=amina_pose, scale=1.05 if amina_speak else 0.99,
            )

            # 4. Top Bengali Title Banner (bouncy spring entrance)
            title_scale = ease_out_back(min(1.0, t / 0.55))
            blit_centered(ctx, overlays["title"], WIDTH / 2.0, 275, scale=title_scale, alpha=min(1.0, t / 0.30))

            # 5. Sparkling Arabic + Bengali Dua Bubble when active
            if dua_first_start is not None and t >= dua_first_start:
                dt_dua = t - dua_first_start
                dua_scale = ease_out_back(min(1.0, dt_dua / 0.50))
                dua_alpha = min(1.0, dt_dua / 0.25)
                float_y = math.sin(t * 2.4) * 7.0
                blit_centered(ctx, overlays["dua"], WIDTH / 2.0, 540 + float_y, scale=dua_scale, alpha=dua_alpha)
                # Orbiting golden stars beside Dua bubble
                for sx, sy, ph in [(92, 465, 0.0), (988, 465, 1.5), (120, 615, 3.0), (960, 615, 4.5)]:
                    tw = 0.55 + 0.45 * abs(math.sin(t * 3.8 + ph))
                    draw_star(ctx, sx, sy + float_y, 17 * tw, 7.5 * tw, (1.0, 0.90, 0.35), alpha=tw * dua_alpha, rot=t + ph)

            # 6. Synchronized English (+ Bengali) Subtitle Card above Instagram bottom UI
            if active_item is not None:
                sub_surf = overlays["subs"][active_item["index"]]
                dt_sub = t - active_item["start"]
                sub_alpha = min(1.0, dt_sub / 0.16)
                sub_y = 1525 + (1.0 - ease_out_cubic(min(1.0, dt_sub / 0.22))) * 20.0
                blit_centered(ctx, sub_surf, WIDTH / 2.0, sub_y, scale=1.0, alpha=sub_alpha)

            # Gentle fade-in / fade-out at very start/end
            if t < 0.25:
                ctx.set_source_rgba(0, 0, 0, 1.0 - t / 0.25)
                ctx.rectangle(0, 0, WIDTH, HEIGHT)
                ctx.fill()
            elif t > total_dur - 0.55:
                ctx.set_source_rgba(0, 0, 0, min(1.0, (t - (total_dur - 0.55)) / 0.55))
                ctx.rectangle(0, 0, WIDTH, HEIGHT)
                ctx.fill()

            proc.stdin.write(surface.get_data())
    finally:
        if proc.stdin:
            proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg video encoding failed with exit code {ret}")


def mux_voice_and_halal_bg(
    silent_mp4: Path,
    voice_wav: Path,
    bg_tune: Path,
    total_dur: float,
    out_mp4: Path,
):
    """Mix clear Bengali voiceover with soft halal wordless Islamic hum (-22 dB bed) at -14 LUFS."""
    fade_out_st = max(0.0, total_dur - 1.2)
    if bg_tune.exists():
        fc = (
            f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.08[v];"
            f"[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.11,"
            f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out_st:.3f}:d=1.1,atrim=0:{total_dur:.3f}[bg];"
            f"[v][bg]amix=inputs=2:duration=first:normalize=0,"
            f"loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", str(silent_mp4),
            "-i", str(voice_wav),
            "-stream_loop", "-1", "-i", str(bg_tune),
            "-filter_complex", fc,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            "-shortest",
            str(out_mp4),
        ], check=True)
    else:
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", str(silent_mp4),
            "-i", str(voice_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-af", "aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            "-shortest",
            str(out_mp4),
        ], check=True)


def write_caption(episode: dict, dest: Path):
    lines = [
        f"🌙 {normalize_bangla(episode['title_bn'])} ✨",
        f"📖 {episode['ar']} — {normalize_bangla(episode['ar_bn'])}",
        "",
        f"🎬 {episode['title_en']} (Bengali Islamic Kids Cartoon with English Subtitles)",
        "শিশুদের সুন্দর ইসলামিক শিক্ষা ও আদব শেখাতে ভিডিওটি সংরক্ষণ ও শেয়ার করুন 🌿",
        "Save & share as Sadaqah Jariyah for little Muslims 🤍",
        "",
        episode["hashtags"],
    ]
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate 30fps 2D Animated Bengali Islamic Kids Cartoon Reel")
    parser.add_argument("--episode-json", required=True, help="Path to episode JSON file")
    parser.add_argument("--bg-audio", type=str, default=str(ASSETS_AUDIO_DIR / "tune_01_warm_humming.mp3"))
    parser.add_argument("--handle", type=str, default="", help="Optional Instagram @handle watermark")
    parser.add_argument("--output-name", type=str, default="", help="Custom output base name")
    args = parser.parse_args()

    episode = json.loads(Path(args.episode_json).read_text(encoding="utf-8"))
    slug = args.output_name or episode["slug"]
    work_dir = CACHE_DIR / "work" / slug
    work_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"1/4 Generating Bengali neural voiceover & 30fps lip-sync envelope for '{episode['title_bn']}'...")
    voice_wav, timeline, envelope, total_dur = generate_voiceover_and_envelope(episode, work_dir)
    print(f"    Voiceover ready: {total_dur:.2f}s ({len(timeline)} animated dialogue beats)")

    print("2/4 Rendering crisp Bengali/Arabic/English overlays via Chromium HarfBuzz...")
    overlays = render_text_overlays(episode, timeline, work_dir, args.handle)

    silent_mp4 = work_dir / "cartoon_silent.mp4"
    cover_jpg = OUTPUT_DIR / f"{slug}_cover.jpg"
    print(f"3/4 Rendering 30fps 2D animated cartoon ({int(math.ceil(total_dur * FPS))} frames) + custom cover...")
    render_animated_video_and_cover(
        episode=episode,
        timeline=timeline,
        envelope=envelope,
        total_dur=total_dur,
        overlays=overlays,
        out_silent_mp4=silent_mp4,
        out_cover_jpg=cover_jpg,
    )

    out_mp4 = OUTPUT_DIR / f"{slug}.mp4"
    print("4/4 Muxing Bengali voiceover with gentle halal background hum...")
    mux_voice_and_halal_bg(silent_mp4, voice_wav, Path(args.bg_audio), total_dur, out_mp4)

    caption_path = OUTPUT_DIR / f"{slug}_caption.txt"
    write_caption(episode, caption_path)

    thumb_offset_ms = int(round((total_dur * 0.52) * 1000))
    meta = {
        "video": str(out_mp4),
        "cover": str(cover_jpg),
        "caption": str(caption_path),
        "duration": round(total_dur, 2),
        "thumb_offset_ms": thumb_offset_ms,
    }
    (work_dir / "cartoon_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print("\nDONE!")
    print(f"Cartoon MP4 : {out_mp4} ({total_dur:.1f}s)")
    print(f"Cover JPG   : {cover_jpg}")
    print(f"Thumb Offset: {thumb_offset_ms} ms")
    print(f"Caption     : {caption_path}")


if __name__ == "__main__":
    main()
