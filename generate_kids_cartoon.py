#!/usr/bin/env python3
"""
2D Animated Bengali Islamic Kids Cartoon Generator (1080x1920, 30fps)
Features:
  - True Bengali Kids' Voices: Bangladeshi neural TTS (bn-BD-NabanitaNeural & bn-BD-PradeepNeural)
    with natural vocal-tract formant scaling (`asetrate` + `atempo`) so Amina & Zayd genuinely
    sound like cheerful 6–7 year old kids talking together
  - Real audio-amplitude-driven lip-sync + natural blinking + eye-gaze tracking toward each other
  - 4 Active Cartoon Modes:
      * going_school : Scrolling neighborhood & mosque sidewalk, school backpacks, animated walk cycle
      * playing      : Sunny park with spinning bouncing play ball arcing between Zayd & Amina
      * studying     : Classroom study desks with open books, notebooks & animated writing pencils
      * talking      : Expressive face-to-face storytelling & cupped-hand Dua poses with gentle camera pan
  - HarfBuzz-shaped Bengali titles, Arabic Duas, and synchronized English subtitles via Chromium PNGs
  - Gentle halal wordless Islamic hum mixed softly underneath (-14 LUFS)
  - Custom activity-matched 1080x1920 sRGB JPEG cartoon cover thumbnail framed for 1:1 & 3:4 grids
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

# True child-like Bangladeshi Bengali voices: (voice_name, rate, tts_pitch, vocal_tract_ratio)
# Vocal-tract scaling via asetrate+atempo shortens formants naturally into cute 6-7yo kid voices!
VOICE_MAP = {
    "amina": ("bn-BD-NabanitaNeural", "+4%", "+8Hz", 1.22),   # Cute 6yo Bangladeshi girl
    "zayd": ("bn-BD-PradeepNeural", "+4%", "+26Hz", 1.32),    # Cheerful 7yo Bangladeshi boy
    "both": ("bn-BD-NabanitaNeural", "+4%", "+8Hz", 1.22),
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
    voice, rate, pitch, _ratio = VOICE_MAP.get(speaker, VOICE_MAP["amina"])
    comm = edge_tts.Communicate(normalize_bangla(text), voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def generate_voiceover_and_envelope(episode: dict, work_dir: Path) -> tuple[Path, list[dict], list[float], float]:
    """
    Generate per-line Bengali kid voices (with formant vocal-tract shift), assemble continuous WAV,
    and extract a smooth 30fps lip-sync RMS amplitude envelope (0.0..1.0).
    """
    tts_dir = work_dir / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)

    intro_pause = 0.85
    gap_sec = 0.36
    outro_pause = 1.25

    async def gen_all():
        tasks = []
        for i, (speaker, _pose, bn_text, _en_text, _show_dua) in enumerate(episode["lines"]):
            tasks.append(synthesize_line_tts(bn_text, speaker, tts_dir / f"line_{i:02d}.mp3"))
        await asyncio.gather(*tasks)

    asyncio.run(gen_all())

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
        _voice, _rate, _pitch, ratio = VOICE_MAP.get(speaker, VOICE_MAP["amina"])
        # Vocal-tract formant shortening (asetrate + atempo) produces bright natural kids' voices
        kid_af = (
            f"silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,"
            f"aresample=44100,asetrate={int(44100 * ratio)},aresample=44100,"
            f"atempo={1.0 / ratio:.4f},highpass=f=145,treble=g=2.2,"
            f"aformat=channel_layouts=mono"
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp3), "-af", kid_af, "-c:a", "pcm_s16le", str(wav),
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

    # Extract 30fps RMS lip-sync envelope
    envelope = []
    with wave.open(str(voice_wav), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    step = sr / FPS
    total_video_frames = int(math.ceil(total_dur * FPS))
    for f in range(total_video_frames):
        s0 = int(f * step)
        s1 = min(len(samples), int((f + 1) * step))
        if s1 <= s0:
            envelope.append(0.0)
            continue
        acc = 0.0
        cnt = 0
        for idx in range(s0, s1, 4):
            v = samples[idx] / 32768.0
            acc += v * v
            cnt += 1
        rms = math.sqrt(acc / max(1, cnt))
        level = min(1.0, max(0.0, (rms - 0.012) / 0.14))
        envelope.append(level)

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
    t_size = 44 if len(episode["title_bn"]) <= 28 else 38
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_card_base_css(1080, 260)}
.wrap {{
  width: 1080px; height: 260px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 0 54px;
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
  padding: 15px 36px; border-radius: 30px;
  background: rgba(255, 253, 247, 0.95);
  border: 4px solid #F6B93B;
  box-shadow: 0 12px 28px rgba(26, 20, 48, 0.28);
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: {t_size}px; font-weight: 800; color: #1E3A5F;
  text-align: center; line-height: 1.24;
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
    ar_size = 54 if len(episode["ar"]) <= 24 else 42
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_card_base_css(960, 260)}
.wrap {{
  width: 960px; height: 260px;
  display: flex; align-items: center; justify-content: center;
  padding: 12px 24px;
}}
.bubble {{
  width: 100%; padding: 22px 36px; border-radius: 42px;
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
  font-size: 26px; font-weight: 700; line-height: 1.38;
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
    en_size = 33 if len(en_text) <= 58 else 28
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
  font-size: 23px; font-weight: 500; line-height: 1.4;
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
    """Grid-safe colorful cartoon cover title card positioned inside Instagram 1:1 (y: 1040–1470px)."""
    cat_bn = html.escape(normalize_bangla(episode["category_bn"]))
    title_bn = html.escape(normalize_bangla(episode["title_bn"]))
    title_en = html.escape(episode["title_en"])
    ar_txt = html.escape(episode["ar"].strip())
    title_size = 54 if len(episode["title_bn"]) <= 25 else 44
    ar_size = 42 if len(episode["ar"]) <= 24 else 34
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
{_card_base_css(1080, 1920)}
.top-tag {{
  position: absolute; top: 446px; left: 0; right: 0;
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
  position: absolute; left: 56px; right: 56px; top: 1045px;
  padding: 30px 38px 28px 38px; border-radius: 40px;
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
  margin-bottom: 14px;
}}
.title-bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: {title_size}px; font-weight: 800; line-height: 1.24;
  color: #18365A;
  margin-bottom: 10px;
}}
.sub-en {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 26px; font-weight: 700; color: #C75D2C;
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

    for m_name, w, h, cards in [
        ("manifest_cover.json", 1080, 1920, [{"html": build_cover_card_html(episode, handle), "output": str(cover_png), "omitBackground": True}]),
        ("manifest_title.json", 1080, 260, [{"html": build_title_banner_html(episode), "output": str(title_png), "omitBackground": True}]),
        ("manifest_dua.json", 960, 260, [{"html": build_dua_bubble_html(episode), "output": str(dua_png), "omitBackground": True}]),
        ("manifest_subs.json", 1080, 290, [
            {"html": build_subtitle_html(item["speaker"], item["en"], item["bn"]), "output": str(sub_pngs[i]), "omitBackground": True}
            for i, item in enumerate(timeline)
        ]),
    ]:
        mp = work_dir / m_name
        mp.write_text(json.dumps({"width": w, "height": h, "cards": cards}, ensure_ascii=False), encoding="utf-8")
        subprocess.run(["node", str(RENDER_SCRIPT), str(mp)], check=True)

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
    glow = cairo.RadialGradient(cx, cy, r * 0.4, cx, cy, r * 2.4)
    glow.add_color_stop_rgba(0, color[0], color[1], color[2], 0.36)
    glow.add_color_stop_rgba(1, color[0], color[1], color[2], 0.0)
    ctx.set_source(glow)
    ctx.arc(cx, cy, r * 2.4, 0, 2 * math.pi)
    ctx.fill()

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

    ctx.set_source_rgb(0.84, 0.66, 0.28)
    ctx.set_line_width(4)
    ctx.move_to(0, 0)
    ctx.line_to(0, 72)
    ctx.stroke()

    flicker = 0.86 + 0.14 * math.sin(t * 8.5 + phase)
    glow = cairo.RadialGradient(0, 128, 10, 0, 128, 115 * flicker)
    glow.add_color_stop_rgba(0, 1.0, 0.86, 0.38, 0.55)
    glow.add_color_stop_rgba(1, 1.0, 0.72, 0.20, 0.0)
    ctx.set_source(glow)
    ctx.arc(0, 128, 115 * flicker, 0, 2 * math.pi)
    ctx.fill()

    ctx.set_source_rgb(0.85, 0.62, 0.20)
    ctx.move_to(-26, 94)
    ctx.curve_to(-20, 68, 20, 68, 26, 94)
    ctx.close_path()
    ctx.fill()

    rounded_rect(ctx, -28, 94, 56, 68, 12)
    grad = cairo.LinearGradient(0, 94, 0, 162)
    grad.add_color_stop_rgb(0, 1.0, 0.96, 0.70)
    grad.add_color_stop_rgb(1, 1.0, 0.74, 0.24)
    ctx.set_source(grad)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.62, 0.40, 0.12)
    ctx.set_line_width(4)
    ctx.stroke()

    rounded_rect(ctx, -32, 160, 64, 12, 6)
    ctx.set_source_rgb(0.76, 0.52, 0.16)
    ctx.fill()
    ctx.restore()


def draw_mosque_silhouette(ctx, cx, base_y, scale=1.0):
    ctx.save()
    ctx.translate(cx, base_y)
    ctx.scale(scale, scale)

    for mx in (-240, 240):
        rounded_rect(ctx, mx - 24, -270, 48, 270, 8)
        ctx.set_source_rgb(0.95, 0.93, 0.85)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.76, 0.72, 0.62)
        ctx.set_line_width(3)
        ctx.stroke()
        rounded_rect(ctx, mx - 32, -210, 64, 14, 5)
        ctx.set_source_rgb(0.92, 0.72, 0.28)
        ctx.fill()
        ctx.move_to(mx - 24, -270)
        ctx.curve_to(mx - 24, -320, mx + 24, -320, mx + 24, -270)
        ctx.close_path()
        ctx.set_source_rgb(0.16, 0.64, 0.62)
        ctx.fill()
        ctx.set_source_rgb(0.94, 0.76, 0.26)
        ctx.set_line_width(4)
        ctx.move_to(mx, -308)
        ctx.line_to(mx, -335)
        ctx.stroke()

    rounded_rect(ctx, -205, -170, 410, 170, 14)
    ctx.set_source_rgb(0.97, 0.95, 0.89)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.76, 0.72, 0.62)
    ctx.set_line_width(3)
    ctx.stroke()

    for dx in (-125, 125):
        ctx.move_to(dx - 55, -170)
        ctx.curve_to(dx - 55, -248, dx + 55, -248, dx + 55, -170)
        ctx.close_path()
        ctx.set_source_rgb(0.20, 0.68, 0.65)
        ctx.fill()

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

    ctx.set_source_rgb(0.96, 0.76, 0.24)
    ctx.set_line_width(5)
    ctx.move_to(0, -288)
    ctx.line_to(0, -335)
    ctx.stroke()
    draw_crescent_moon(ctx, 0, -346, 16, color=(0.98, 0.80, 0.26))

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


def draw_school_building(ctx, cx, base_y, scale=1.0):
    """Cute pastel Islamic school / madrasa building along the neighborhood path."""
    ctx.save()
    ctx.translate(cx, base_y)
    ctx.scale(scale, scale)

    # Main school wall
    rounded_rect(ctx, -170, -175, 340, 175, 14)
    ctx.set_source_rgb(1.0, 0.94, 0.82)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.76, 0.56, 0.34)
    ctx.set_line_width(4)
    ctx.stroke()

    # Sloped coral-red roof
    ctx.move_to(-195, -170)
    ctx.line_to(0, -255)
    ctx.line_to(195, -170)
    ctx.close_path()
    ctx.set_source_rgb(0.90, 0.44, 0.34)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.62, 0.24, 0.18)
    ctx.set_line_width(4)
    ctx.stroke()

    # Golden crescent emblem on gable
    draw_crescent_moon(ctx, 0, -208, 18, color=(1.0, 0.88, 0.34))

    # Door & classroom windows
    rounded_rect(ctx, -34, -104, 68, 104, 18)
    ctx.set_source_rgb(0.22, 0.58, 0.60)
    ctx.fill()
    for wx in (-112, 112):
        rounded_rect(ctx, wx - 32, -125, 64, 56, 10)
        ctx.set_source_rgb(0.64, 0.88, 0.98)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.74, 0.52, 0.28)
        ctx.set_line_width(4)
        ctx.stroke()
    ctx.restore()


def draw_flower(ctx, cx, cy, sway, petal_color):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(sway)
    ctx.set_source_rgb(0.24, 0.62, 0.28)
    ctx.set_line_width(5)
    ctx.move_to(0, 0)
    ctx.line_to(0, -34)
    ctx.stroke()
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
    x = cx + math.sin(t * 1.4 + phase) * 62
    y = cy + math.cos(t * 2.1 + phase) * 26
    ctx.save()
    ctx.translate(x, y)
    ctx.set_source_rgb(*color)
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


def draw_play_ball(ctx, t: float, is_cover: bool = False):
    """Colorful spinning striped play ball bouncing in a real parabolic arc between Zayd & Amina!"""
    if is_cover:
        bx, by, ground_y = 540.0, 910.0, 1085.0
        rot = 0.35
    else:
        cycle = (t * 0.55) % 2.0  # 0..1 goes Zayd->Amina, 1..2 goes Amina->Zayd
        u = cycle if cycle <= 1.0 else (2.0 - cycle)
        bx = 355.0 + u * (725.0 - 355.0)
        # Parabolic arc with a cheerful mid-bounce
        arc = 4.0 * u * (1.0 - u)
        by = 1235.0 - arc * 260.0
        ground_y = 1355.0
        rot = t * 5.2 if cycle <= 1.0 else -t * 5.2

    height_norm = max(0.0, min(1.0, (ground_y - by) / 360.0))
    shadow_scale = 1.0 - 0.55 * height_norm

    # Ground shadow shrinks cleanly as ball rises
    ctx.save()
    ctx.translate(bx, ground_y)
    ctx.scale(shadow_scale, 0.22 * shadow_scale)
    ctx.arc(0, 0, 42, 0, 2 * math.pi)
    ctx.set_source_rgba(0.08, 0.18, 0.12, 0.26)
    ctx.fill()
    ctx.restore()

    # Colorful beach/play ball
    r = 40
    ctx.save()
    ctx.translate(bx, by)
    ctx.rotate(rot)
    ctx.arc(0, 0, r, 0, 2 * math.pi)
    ctx.set_source_rgb(1.0, 0.96, 0.86)
    ctx.fill()
    ctx.save()
    ctx.arc(0, 0, r, 0, 2 * math.pi)
    ctx.clip()
    for ang, col in [
        (0, (0.98, 0.38, 0.36)),
        (2 * math.pi / 3, (0.20, 0.68, 0.94)),
        (4 * math.pi / 3, (1.0, 0.80, 0.22)),
    ]:
        ctx.move_to(0, 0)
        ctx.arc(0, 0, r + 4, ang, ang + math.pi / 3)
        ctx.close_path()
        ctx.set_source_rgb(*col)
        ctx.fill()
    ctx.restore()
    # Center button & glossy highlight
    ctx.set_source_rgb(1.0, 1.0, 1.0)
    ctx.arc(0, 0, 9, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.55)
    ctx.arc(-13, -14, 9, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(0.20, 0.16, 0.26)
    ctx.set_line_width(4)
    ctx.arc(0, 0, r, 0, 2 * math.pi)
    ctx.stroke()
    ctx.restore()


def draw_study_desks(ctx, t: float, base_y: float = 1350.0, scale: float = 1.0):
    """Draw two wooden study desks right in front of Zayd & Amina with open books & moving pencils."""
    for idx, dx in enumerate((315.0, 765.0)):
        ctx.save()
        ctx.translate(dx, base_y)
        ctx.scale(scale, scale)

        # Desk legs
        for lx in (-132, 112):
            rounded_rect(ctx, lx, -108, 20, 112, 6)
            ctx.set_source_rgb(0.50, 0.32, 0.16)
            ctx.fill_preserve()
            ctx.set_source_rgb(0.24, 0.15, 0.10)
            ctx.set_line_width(3.5)
            ctx.stroke()

        # Front modesty panel
        rounded_rect(ctx, -120, -96, 240, 56, 8)
        ctx.set_source_rgb(0.68, 0.46, 0.24)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.24, 0.15, 0.10)
        ctx.set_line_width(3.5)
        ctx.stroke()

        # Tabletop
        rounded_rect(ctx, -155, -128, 310, 32, 12)
        ctx.set_source_rgb(0.80, 0.56, 0.30)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.24, 0.15, 0.10)
        ctx.set_line_width(4)
        ctx.stroke()

        # Open illustrated book / Quran notebook on desk
        # Left & right open pages
        ctx.set_source_rgb(0.16, 0.58, 0.52) if idx == 0 else ctx.set_source_rgb(0.84, 0.38, 0.54)
        rounded_rect(ctx, -78, -144, 156, 20, 6)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.99, 0.94)
        ctx.move_to(-72, -138)
        ctx.curve_to(-40, -156, -12, -152, 0, -138)
        ctx.curve_to(12, -152, 40, -156, 72, -138)
        ctx.line_to(72, -128)
        ctx.line_to(-72, -128)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_source_rgb(0.24, 0.18, 0.22)
        ctx.set_line_width(3)
        ctx.stroke()

        # Animated writing yellow pencil scribbling gently across page!
        scribble_x = 18 + math.sin(t * 7.5 + idx * 1.9) * 24
        scribble_y = -148 + math.cos(t * 15.0 + idx) * 4
        ctx.save()
        ctx.translate(scribble_x, scribble_y)
        ctx.rotate(0.45 + math.sin(t * 7.5 + idx) * 0.12)
        rounded_rect(ctx, -5, -46, 10, 42, 3)
        ctx.set_source_rgb(1.0, 0.80, 0.18)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.24, 0.18, 0.22)
        ctx.set_line_width(2.5)
        ctx.stroke()
        # Pencil tip & pink eraser
        ctx.move_to(-5, -4)
        ctx.line_to(0, 8)
        ctx.line_to(5, -4)
        ctx.close_path()
        ctx.set_source_rgb(0.95, 0.80, 0.62)
        ctx.fill()
        rounded_rect(ctx, -5, -54, 10, 10, 3)
        ctx.set_source_rgb(0.95, 0.48, 0.58)
        ctx.fill()
        ctx.restore()

        ctx.restore()


def draw_scene_background(ctx, scene: str, t: float):
    """Draw one of 7 rich animated 2D storybook cartoon worlds (including scrolling school walk!)."""
    if scene == "school_walk":
        # Bright morning sky
        sky = cairo.LinearGradient(0, 0, 0, 1250)
        sky.add_color_stop_rgb(0, 0.34, 0.74, 0.98)
        sky.add_color_stop_rgb(0.55, 0.68, 0.91, 1.0)
        sky.add_color_stop_rgb(1.0, 0.99, 0.96, 0.82)
        ctx.set_source(sky)
        ctx.rectangle(0, 0, WIDTH, 1300)
        ctx.fill()

        # Cheerful morning sun
        sun_x, sun_y = 885, 420
        sun_glow = cairo.RadialGradient(sun_x, sun_y, 35, sun_x, sun_y, 175)
        sun_glow.add_color_stop_rgba(0, 1.0, 0.94, 0.52, 0.72)
        sun_glow.add_color_stop_rgba(1, 1.0, 0.88, 0.35, 0.0)
        ctx.set_source(sun_glow)
        ctx.arc(sun_x, sun_y, 175, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.88, 0.30)
        ctx.arc(sun_x, sun_y, 60, 0, 2 * math.pi)
        ctx.fill()

        # Parallax Layer 1: Clouds drifting gently left
        for bx, by, sc, spd in [(200, 420, 1.1, 24), (660, 500, 0.95, 18), (980, 560, 0.85, 28)]:
            cx = (bx - t * spd) % (WIDTH + 280) - 140
            draw_cloud(ctx, cx, by, sc, alpha=0.92)

        # Parallax Layer 2: Green rolling hills
        ctx.set_source_rgb(0.46, 0.82, 0.44)
        ctx.move_to(0, 1140)
        ctx.curve_to(320, 1000, 760, 1020, WIDTH, 1130)
        ctx.line_to(WIDTH, HEIGHT)
        ctx.line_to(0, HEIGHT)
        ctx.close_path()
        ctx.fill()

        # Parallax Layer 3: Scrolling Mosque + Schoolhouse + Trees (smoothly moving right-to-left!)
        span = 1900.0
        mosque_x = ((520.0 - t * 52.0) % span) - 360.0
        school_x = ((1460.0 - t * 52.0) % span) - 360.0
        draw_mosque_silhouette(ctx, mosque_x, 1155, scale=0.80)
        draw_school_building(ctx, school_x, 1155, scale=0.92)

        # Parallax Layer 4: Scrolling leafy trees & white picket fence along grass verge
        for i in range(4):
            tx = ((i * 380.0 + 140.0 - t * 88.0) % 1520.0) - 220.0
            ctx.save()
            ctx.translate(tx, 1185)
            rounded_rect(ctx, -14, -100, 28, 105, 8)
            ctx.set_source_rgb(0.55, 0.36, 0.22)
            ctx.fill()
            ctx.set_source_rgb(0.24, 0.68, 0.34)
            for ox, oy, r in [(-36, -118, 46), (36, -118, 46), (0, -158, 54)]:
                ctx.arc(ox, oy, r, 0, 2 * math.pi)
                ctx.fill()
            ctx.restore()

        # Scrolling white picket fence
        fence_off = (t * 95.0) % 64.0
        ctx.set_source_rgb(0.98, 0.97, 0.93)
        ctx.rectangle(0, 1168, WIDTH, 10)
        ctx.rectangle(0, 1200, WIDTH, 10)
        ctx.fill()
        for fx in range(-64, WIDTH + 64, 64):
            px = fx - fence_off
            rounded_rect(ctx, px, 1142, 18, 84, 6)
            ctx.set_source_rgb(0.99, 0.98, 0.95)
            ctx.fill_preserve()
            ctx.set_source_rgb(0.76, 0.74, 0.68)
            ctx.set_line_width(2.5)
            ctx.stroke()

        # Sunny cobblestone school sidewalk scrolling smoothly beneath their feet!
        ctx.set_source_rgb(0.36, 0.76, 0.36)
        ctx.rectangle(0, 1215, WIDTH, 705)
        ctx.fill()
        # Warm cream sidewalk band
        ctx.set_source_rgb(0.92, 0.87, 0.76)
        ctx.rectangle(0, 1245, WIDTH, 180)
        ctx.fill()
        ctx.set_source_rgb(0.78, 0.72, 0.60)
        ctx.set_line_width(5)
        ctx.move_to(0, 1245)
        ctx.line_to(WIDTH, 1245)
        ctx.move_to(0, 1425)
        ctx.line_to(WIDTH, 1425)
        ctx.stroke()
        # Scrolling sidewalk tile seams
        tile_off = (t * 135.0) % 140.0
        ctx.set_source_rgba(0.68, 0.62, 0.50, 0.65)
        ctx.set_line_width(4)
        for tx in range(-140, WIDTH + 140, 140):
            sx = tx - tile_off
            ctx.move_to(sx, 1245)
            ctx.line_to(sx - 28, 1425)
            ctx.stroke()
        return

    if scene == "starry_bedroom":
        wall = cairo.LinearGradient(0, 0, 0, HEIGHT)
        wall.add_color_stop_rgb(0, 0.11, 0.14, 0.30)
        wall.add_color_stop_rgb(0.62, 0.18, 0.22, 0.42)
        wall.add_color_stop_rgb(1.0, 0.22, 0.18, 0.34)
        ctx.set_source(wall)
        ctx.rectangle(0, 0, WIDTH, HEIGHT)
        ctx.fill()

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

        draw_crescent_moon(ctx, 640, 470, 58)
        for sx, sy, ph in [(360, 430, 0.0), (455, 365, 1.4), (535, 495, 2.6), (735, 585, 3.8), (390, 610, 4.9), (680, 380, 5.5)]:
            tw = 0.45 + 0.55 * abs(math.sin(t * 2.4 + ph))
            draw_star(ctx, sx, sy, 14 * tw + 5, 6 * tw + 2, (1.0, 0.94, 0.64), alpha=tw, rot=t * 0.4 + ph)
        ctx.restore()

        draw_lantern(ctx, 145, 220, t, phase=0.2, scale=1.05)
        draw_lantern(ctx, 935, 220, t, phase=1.8, scale=1.05)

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
        wall = cairo.LinearGradient(0, 0, 0, HEIGHT)
        wall.add_color_stop_rgb(0, 1.0, 0.95, 0.84)
        wall.add_color_stop_rgb(0.65, 0.99, 0.89, 0.74)
        wall.add_color_stop_rgb(1.0, 0.84, 0.65, 0.44)
        ctx.set_source(wall)
        ctx.rectangle(0, 0, WIDTH, HEIGHT)
        ctx.fill()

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

        ctx.set_source_rgb(0.78, 0.57, 0.36)
        ctx.rectangle(0, 1260, WIDTH, 660)
        ctx.fill()

        # Cozy dining table neatly centered between Zayd & Amina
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
        ctx.set_source_rgb(0.95, 0.46, 0.34)
        ctx.arc(540, 1252, 42, 0, math.pi)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.78)
        ctx.set_line_width(4.5)
        for sx, ph in [(524, 0.0), (540, 1.3), (556, 2.5)]:
            off = math.sin(t * 3.5 + ph) * 7
            ctx.move_to(sx, 1236)
            ctx.curve_to(sx - 9 + off, 1214, sx + 9 - off, 1196, sx + off, 1176)
            ctx.stroke()
        ctx.set_source_rgb(0.88, 0.22, 0.24)
        ctx.arc(458, 1238, 16, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(0.24, 0.68, 0.30)
        ctx.arc(466, 1222, 6, 0, 2 * math.pi)
        ctx.fill()
        rounded_rect(ctx, 600, 1206, 32, 46, 10)
        ctx.set_source_rgb(0.42, 0.80, 0.94)
        ctx.fill()
        return

    if scene == "school_classroom":
        wall = cairo.LinearGradient(0, 0, 0, HEIGHT)
        wall.add_color_stop_rgb(0, 0.99, 0.96, 0.88)
        wall.add_color_stop_rgb(0.68, 0.95, 0.91, 0.80)
        wall.add_color_stop_rgb(1.0, 0.76, 0.60, 0.42)
        ctx.set_source(wall)
        ctx.rectangle(0, 0, WIDTH, HEIGHT)
        ctx.fill()

        # Classroom chalkboard with golden crescent & animated stars
        rounded_rect(ctx, 150, 460, 780, 430, 26)
        ctx.set_source_rgb(0.14, 0.42, 0.34)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.68, 0.44, 0.22)
        ctx.set_line_width(18)
        ctx.stroke()
        draw_crescent_moon(ctx, 315, 610, 40, color=(1.0, 0.90, 0.45))
        for i, (sx, sy) in enumerate([(470, 560), (570, 620), (670, 555), (770, 615)]):
            tw = 0.7 + 0.3 * math.sin(t * 3.0 + i)
            draw_star(ctx, sx, sy, 22 * tw, 10 * tw, (1.0, 0.92, 0.55), alpha=0.92, rot=t * 0.3 + i)

        # Bookshelf accent on far left & right
        for bx in (26, 976):
            rounded_rect(ctx, bx, 640, 78, 250, 10)
            ctx.set_source_rgb(0.66, 0.45, 0.24)
            ctx.fill()
            for row_y, col in [(670, (0.92, 0.42, 0.42)), (740, (0.24, 0.68, 0.72)), (810, (0.94, 0.74, 0.26))]:
                rounded_rect(ctx, bx + 10, row_y, 58, 46, 6)
                ctx.set_source_rgb(*col)
                ctx.fill()

        ctx.set_source_rgb(0.75, 0.56, 0.38)
        ctx.rectangle(0, 1265, WIDTH, 655)
        ctx.fill()
        return

    if scene == "rainy_courtyard":
        sky = cairo.LinearGradient(0, 0, 0, 1320)
        sky.add_color_stop_rgb(0, 0.28, 0.45, 0.64)
        sky.add_color_stop_rgb(0.6, 0.48, 0.66, 0.80)
        sky.add_color_stop_rgb(1, 0.68, 0.82, 0.88)
        ctx.set_source(sky)
        ctx.rectangle(0, 0, WIDTH, 1350)
        ctx.fill()

        for bx, by, sc, spd in [(180, 390, 1.35, 16), (620, 450, 1.25, 12), (920, 370, 1.15, 20)]:
            cx = (bx + t * spd) % (WIDTH + 260) - 130
            draw_cloud(ctx, cx, by, sc, alpha=0.72)

        draw_mosque_silhouette(ctx, 540, 1220, scale=0.88)

        ctx.set_source_rgb(0.62, 0.68, 0.72)
        ctx.rectangle(0, 1220, WIDTH, 700)
        ctx.fill()
        for px, py, rx in [(240, 1370, 88), (540, 1350, 110), (830, 1380, 84)]:
            ctx.save()
            ctx.translate(px, py)
            ctx.scale(1.0, 0.24)
            ctx.set_source_rgba(0.45, 0.68, 0.86, 0.42)
            ctx.arc(0, 0, rx, 0, 2 * math.pi)
            ctx.fill()
            rip = ((t * 1.4 + px * 0.01) % 1.0)
            ctx.set_source_rgba(1.0, 1.0, 1.0, (1.0 - rip) * 0.6)
            ctx.set_line_width(4)
            ctx.arc(0, 0, rx * 0.2 + rx * 0.65 * rip, 0, 2 * math.pi)
            ctx.stroke()
            ctx.restore()

        draw_lantern(ctx, 135, 240, t, phase=0.4, scale=1.0)
        draw_lantern(ctx, 945, 240, t, phase=2.0, scale=1.0)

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

    for bx, by, sc, spd in [(180, 420, 1.15, 18), (540, 505, 0.95, 13), (860, 560, 0.85, 22)]:
        cx = (bx + t * spd) % (WIDTH + 280) - 140
        draw_cloud(ctx, cx, by, sc, alpha=0.92)

    ctx.set_source_rgb(0.46, 0.80, 0.44)
    ctx.move_to(0, 1180)
    ctx.curve_to(320, 1020, 760, 1040, WIDTH, 1160)
    ctx.line_to(WIDTH, HEIGHT)
    ctx.line_to(0, HEIGHT)
    ctx.close_path()
    ctx.fill()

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

    for fx, fy, col in [
        (115, 1345, (1.0, 0.48, 0.58)),
        (185, 1380, (1.0, 0.78, 0.28)),
        (895, 1365, (0.98, 0.52, 0.78)),
        (965, 1340, (0.58, 0.78, 1.0)),
    ]:
        draw_flower(ctx, fx, fy, math.sin(t * 2.2 + fx * 0.02) * 0.14, col)

    draw_butterfly(ctx, 210, 775, t, 0.4, (1.0, 0.66, 0.28))
    draw_butterfly(ctx, 860, 785, t, 2.3, (0.96, 0.52, 0.76))


def draw_pet(ctx, pet: str, t: float):
    if pet == "cat":
        cx, cy = 540, 1332
        bob = math.sin(t * 3.0) * 3.5
        blink = (t % 3.6) > 3.45
        ctx.save()
        ctx.translate(cx, cy + bob)
        wag = math.sin(t * 4.5) * 18
        ctx.set_source_rgb(0.96, 0.62, 0.26)
        ctx.set_line_width(14)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(38, 18)
        ctx.curve_to(74, 8, 72 + wag, -34, 54 + wag, -46)
        ctx.stroke()
        ctx.save()
        ctx.scale(1.0, 0.85)
        ctx.arc(0, 14, 48, 0, 2 * math.pi)
        ctx.set_source_rgb(0.98, 0.68, 0.32)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.32, 0.20, 0.14)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.restore()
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
        ctx.arc(0, -38, 42, 0, 2 * math.pi)
        ctx.set_source_rgb(0.99, 0.72, 0.36)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.32, 0.20, 0.14)
        ctx.set_line_width(4)
        ctx.stroke()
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
        cx, cy = 540, 1310 - hop
        wing_ang = math.sin(t * 14.0) * 0.45
        ctx.save()
        ctx.translate(cx, cy)
        ctx.set_source_rgb(0.26, 0.72, 0.96)
        ctx.arc(0, 0, 32, 0, 2 * math.pi)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.16, 0.34, 0.52)
        ctx.set_line_width(3.5)
        ctx.stroke()
        ctx.set_source_rgb(0.94, 0.98, 1.0)
        ctx.arc(4, 8, 19, 0, 2 * math.pi)
        ctx.fill()
        ctx.save()
        ctx.translate(-8, -2)
        ctx.rotate(wing_ang)
        ctx.set_source_rgb(0.18, 0.58, 0.86)
        ctx.scale(1.0, 0.6)
        ctx.arc(-8, 0, 18, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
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
    action: str = "talking",
    scale: float = 1.0,
    look_dir: float = 0.0,
):
    """
    Draw animated Muslim kid character ('zayd' or 'amina') with:
      - Walking cycle & colorful school backpacks when action == 'going_school'
      - Playful hopping/kicking motion when action == 'playing'
      - Seated study posture when action == 'studying'
      - Real eye-gaze tracking (`look_dir` toward partner) + natural blinking
      - Audio-amplitude lip-sync mouth movement + cupped Dua hands + waving
    """
    outline = (0.20, 0.16, 0.26)
    skin = (0.98, 0.82, 0.69) if kind == "amina" else (0.95, 0.77, 0.63)
    cheek = (0.98, 0.56, 0.62)

    phase = 0.0 if kind == "zayd" else 1.7
    breath = math.sin(t * 2.6 + phase) * 4.5
    walk_bounce = abs(math.sin(t * 6.8 + phase)) * 13.0 if action == "going_school" else 0.0
    play_bounce = abs(math.sin(t * 4.8 + phase)) * 10.0 if action == "playing" else 0.0
    talk_bounce = abs(math.sin(t * 7.0)) * (7.0 * mouth_open) if is_speaking else 0.0
    happy_bounce = abs(math.sin(t * 5.2 + phase)) * 10.0 if pose == "happy" else 0.0
    head_tilt = math.sin(t * 2.4 + phase) * (0.055 if is_speaking else 0.025)
    if pose == "think":
        head_tilt = -0.11

    blink_cycle = (t + phase * 1.1) % 3.4
    is_blinking = blink_cycle > 3.24
    happy_eyes = (pose == "happy" and not is_speaking) or (pose == "dua" and math.sin(t * 1.8) > 0.45)

    ctx.save()
    ctx.translate(cx, base_y - walk_bounce - play_bounce - talk_bounce - happy_bounce)
    ctx.scale(scale, scale)

    # Soft ground shadow
    if action != "studying":
        ctx.save()
        ctx.translate(0, 12 + walk_bounce * 0.6)
        ctx.scale(1.0, 0.22)
        ctx.arc(0, 0, 114, 0, 2 * math.pi)
        ctx.set_source_rgba(0.08, 0.12, 0.20, 0.22)
        ctx.fill()
        ctx.restore()

    # Colorful School Backpack behind torso when going_school!
    if action == "going_school":
        pack_col = (0.96, 0.54, 0.18) if kind == "zayd" else (0.64, 0.46, 0.88)
        pack_pocket = (1.0, 0.78, 0.30) if kind == "zayd" else (0.96, 0.74, 0.86)
        ctx.save()
        ctx.translate(0, breath * 0.4)
        rounded_rect(ctx, -98, -238, 196, 152, 34)
        ctx.set_source_rgb(*pack_col)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.5)
        ctx.stroke()
        # Side bottle/pocket accents peeking out
        for px in (-94, 72):
            rounded_rect(ctx, px, -162, 22, 54, 8)
            ctx.set_source_rgb(*pack_pocket)
            ctx.fill()
        ctx.restore()

    # Animated Feet / Walking or Kicking Legs
    if action != "studying":
        step_l = math.sin(t * 6.8 + phase) * 18.0 if action == "going_school" else 0.0
        step_r = -step_l
        lift_l = max(0.0, math.cos(t * 6.8 + phase)) * 16.0 if action == "going_school" else 0.0
        lift_r = max(0.0, -math.cos(t * 6.8 + phase)) * 16.0 if action == "going_school" else 0.0

        # Occasional playful kick lift when action == "playing"
        if action == "playing":
            cycle = (t * 0.55) % 2.0
            if kind == "zayd" and cycle < 0.25:
                lift_r = math.sin(cycle / 0.25 * math.pi) * 26.0
                step_r = 22.0
            elif kind == "amina" and 0.9 < cycle < 1.15:
                lift_l = math.sin((cycle - 0.9) / 0.25 * math.pi) * 26.0
                step_l = -22.0

        for fx, dx, dy in [(-38, step_l, lift_l), (38, step_r, lift_r)]:
            ctx.save()
            ctx.translate(fx + dx, -6 - dy)
            ctx.scale(1.2, 0.65)
            ctx.arc(0, 0, 26, 0, 2 * math.pi)
            ctx.set_source_rgb(0.28, 0.24, 0.34)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(4)
            ctx.stroke()
            ctx.restore()

    # Torso / Modest Outfit
    ctx.save()
    ctx.translate(0, breath * 0.4)
    if kind == "zayd":
        outfit_top = (0.16, 0.66, 0.72)
        outfit_bot = (0.11, 0.50, 0.58)
        trim = (0.97, 0.82, 0.38)
        if action != "studying":
            for lx in (-34, 34):
                rounded_rect(ctx, lx - 19, -86, 38, 72, 14)
                ctx.set_source_rgb(0.95, 0.94, 0.90)
                ctx.fill_preserve()
                ctx.set_source_rgb(*outline)
                ctx.set_line_width(4)
                ctx.stroke()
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
        rounded_rect(ctx, -74, -162, 148, 22, 10)
        ctx.set_source_rgb(*trim)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(3)
        ctx.stroke()

    # Backpack shoulder straps across front when going_school!
    if action == "going_school":
        strap_col = (0.96, 0.54, 0.18) if kind == "zayd" else (0.64, 0.46, 0.88)
        for sx in (-46, 46):
            rounded_rect(ctx, sx - 9, -242, 18, 96, 8)
            ctx.set_source_rgb(*strap_col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(3)
            ctx.stroke()

    # Animated Arms
    sleeve_col = (0.16, 0.66, 0.72) if kind == "zayd" else (0.93, 0.52, 0.66)

    def draw_arm(side: int, angle_deg: float, raise_for_dua: bool = False):
        sx = side * 64
        sy = -218
        ctx.save()
        ctx.translate(sx, sy)
        if raise_for_dua:
            ctx.rotate(math.radians(side * 46 + math.sin(t * 2.5) * 3.5))
            rounded_rect(ctx, -16, 0, 32, 74, 15)
            ctx.set_source_rgb(*sleeve_col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(4)
            ctx.stroke()
            ctx.set_source_rgb(*skin)
            ctx.arc(0, 78, 19, 0, 2 * math.pi)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(3.5)
            ctx.stroke()
        else:
            ctx.rotate(math.radians(angle_deg))
            rounded_rect(ctx, -16, 0, 32, 90, 15)
            ctx.set_source_rgb(*sleeve_col)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(4)
            ctx.stroke()
            ctx.set_source_rgb(*skin)
            ctx.arc(0, 96, 18, 0, 2 * math.pi)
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
            draw_arm(1, -18 - math.sin(t * 6.8 if action == "going_school" else t * 2.4) * 14)
        else:
            draw_arm(-1, 18 + math.sin(t * 6.8 if action == "going_school" else t * 2.4) * 14)
            draw_arm(1, -138 + wave_ang)
    elif action == "studying":
        # Arms angled down onto desk / slight raised speaking gesture
        if is_speaking:
            gest = math.sin(t * 5.0 + phase) * 14
            draw_arm(-1, 22 + gest)
            draw_arm(1, -34)
        else:
            draw_arm(-1, 24)
            draw_arm(1, -24)
    elif action == "going_school":
        swing = math.sin(t * 6.8 + phase) * 26
        draw_arm(-1, 18 + swing)
        draw_arm(1, -18 + swing)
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
        draw_flower(ctx, 62, -40, 0.35, (1.0, 0.94, 0.52))
    else:
        for ex in (-76, 76):
            ctx.set_source_rgb(*skin)
            ctx.arc(ex, 6, 17, 0, 2 * math.pi)
            ctx.fill_preserve()
            ctx.set_source_rgb(*outline)
            ctx.set_line_width(3.5)
            ctx.stroke()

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
        ctx.set_source_rgb(0.18, 0.14, 0.16)
        ctx.arc(0, -18, 74, math.pi * 1.08, math.pi * 1.92)
        ctx.close_path()
        ctx.fill()
        rounded_rect(ctx, -64, -102, 128, 56, 26)
        ctx.set_source_rgb(0.99, 0.98, 0.95)
        ctx.fill_preserve()
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.5)
        ctx.stroke()
        ctx.set_source_rgb(0.94, 0.76, 0.28)
        ctx.set_line_width(5)
        ctx.move_to(-56, -58)
        ctx.line_to(56, -58)
        ctx.stroke()
    else:
        ctx.set_source_rgb(0.98, 0.88, 0.92)
        ctx.set_line_width(6)
        ctx.arc(0, -4, 71, math.pi * 1.05, math.pi * 1.95)
        ctx.stroke()

    for cx_b in (-42, 42):
        ctx.save()
        ctx.translate(cx_b, 20)
        ctx.scale(1.3, 0.75)
        ctx.arc(0, 0, 12, 0, 2 * math.pi)
        ctx.set_source_rgba(cheek[0], cheek[1], cheek[2], 0.42)
        ctx.fill()
        ctx.restore()

    ctx.set_source_rgb(0.22, 0.16, 0.18)
    ctx.set_line_width(4.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    brow_lift = -5 if (pose in ("happy", "wave") or mouth_open > 0.45) else 0
    for s in (-1, 1):
        ctx.move_to(s * 16, -26 + brow_lift)
        ctx.curve_to(s * 26, -34 + brow_lift, s * 36, -33 + brow_lift, s * 44, -25 + brow_lift)
        ctx.stroke()

    # Expressive big glossy eyes with real gaze tracking toward each other!
    pupil_dx = max(-4.0, min(4.0, look_dir * 3.8))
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
            ctx.set_source_rgb(1, 1, 1)
            ctx.arc(ex, -4, 15.5, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(0.14, 0.12, 0.18)
            ctx.arc(ex + pupil_dx, -4, 11.2, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(1, 1, 1)
            ctx.arc(ex + pupil_dx - 3.5, -9, 4.2, 0, 2 * math.pi)
            ctx.fill()
            ctx.arc(ex + pupil_dx + 3.5, 0, 2.0, 0, 2 * math.pi)
            ctx.fill()

    ctx.set_source_rgb(0.84, 0.62, 0.50)
    ctx.arc(0, 12, 4.2, 0, 2 * math.pi)
    ctx.fill()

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
        ctx.set_source_rgb(0.95, 0.45, 0.52)
        ctx.arc(0, 6, 7.5, math.pi, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    else:
        ctx.set_source_rgb(*outline)
        ctx.set_line_width(4.8)
        ctx.arc(0, 24, 18, 0.22, math.pi - 0.22)
        ctx.stroke()

    ctx.restore()  # end head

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
    """Stream 30fps anti-aliased 2D cartoon frames directly into ffmpeg and render activity-matched cover."""
    total_frames = int(math.ceil(total_dur * FPS))
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, WIDTH, HEIGHT)
    ctx = cairo.Context(surface)
    action = episode.get("action", "talking")

    # 1. Render crisp activity-matched 1080x1920 cartoon cover JPEG
    t_cover = 1.35
    draw_scene_background(ctx, episode["scene"], t_cover)
    draw_pet(ctx, episode.get("pet", "none"), t_cover)
    draw_kid_character(
        ctx, "zayd", 325, 1085, t_cover,
        is_speaking=False, mouth_open=0.0, pose="wave",
        action=action, scale=0.95, look_dir=0.6,
    )
    draw_kid_character(
        ctx, "amina", 755, 1085, t_cover,
        is_speaking=False, mouth_open=0.0,
        pose="happy" if action in ("playing", "going_school") else "dua",
        action=action, scale=0.95, look_dir=-0.6,
    )
    if action == "playing":
        draw_play_ball(ctx, t_cover, is_cover=True)
    elif action == "studying":
        draw_study_desks(ctx, t_cover, base_y=1085, scale=0.92)
    for sx, sy, r in [(175, 620, 18), (540, 560, 22), (905, 610, 18), (540, 960, 15)]:
        draw_star(ctx, sx, sy, r, r * 0.44, (1.0, 0.90, 0.36), alpha=0.95, rot=0.3)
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

    # 2. Stream 30fps animated frames to ffmpeg H.264 encoder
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
    dua_first_start = next((item["start"] for item in timeline if item["show_dua"]), None)

    # Smooth virtual camera pan/zoom state
    cam_zoom = 1.0
    cam_pan_x = 0.0

    try:
        for f in range(total_frames):
            t = f / FPS
            amp = envelope[f] if f < len(envelope) else 0.0

            active_item = None
            for item in timeline:
                if item["start"] <= t <= item["end"] + 0.12:
                    active_item = item
                    break

            zayd_speak = active_item is not None and active_item["speaker"] in ("zayd", "both")
            amina_speak = active_item is not None and active_item["speaker"] in ("amina", "both")

            # Smooth virtual camera gently frames active speaker and pulls back for group finale
            if zayd_speak and not amina_speak:
                target_zoom, target_pan = 1.055, 34.0
            elif amina_speak and not zayd_speak:
                target_zoom, target_pan = 1.055, -34.0
            else:
                target_zoom, target_pan = 1.0, 0.0
            cam_zoom += (target_zoom - cam_zoom) * 0.08
            cam_pan_x += (target_pan - cam_pan_x) * 0.08

            if active_item is None:
                zayd_pose = "wave" if t < 1.2 else "happy"
                amina_pose = "wave" if t < 1.2 else "happy"
            else:
                zayd_pose = active_item["pose"] if zayd_speak else ("happy" if active_item["pose"] == "happy" else "talk")
                amina_pose = active_item["pose"] if amina_speak else ("happy" if active_item["pose"] == "happy" else "talk")
                if active_item["pose"] == "dua":
                    zayd_pose = "dua"
                    amina_pose = "dua"

            # Eye-gaze tracking: look toward each other during conversation!
            zayd_look = 0.85 if (amina_speak or zayd_speak) else 0.25
            amina_look = -0.85 if (zayd_speak or amina_speak) else -0.25

            # World layer with smooth virtual camera framing
            ctx.save()
            ctx.translate(WIDTH / 2.0 + cam_pan_x, HEIGHT * 0.56)
            ctx.scale(cam_zoom, cam_zoom)
            ctx.translate(-WIDTH / 2.0, -HEIGHT * 0.56)

            draw_scene_background(ctx, episode["scene"], t)
            draw_pet(ctx, episode.get("pet", "none"), t)

            # Subtle playful horizontal sway when playing ball
            play_shift_z = math.sin(t * 1.9) * 14.0 if action == "playing" else 0.0
            play_shift_a = -play_shift_z

            draw_kid_character(
                ctx, "zayd", 315 + play_shift_z, 1345, t,
                is_speaking=zayd_speak, mouth_open=amp if zayd_speak else 0.0,
                pose=zayd_pose, action=action,
                scale=1.04 if zayd_speak else 0.99, look_dir=zayd_look,
            )
            draw_kid_character(
                ctx, "amina", 765 + play_shift_a, 1345, t,
                is_speaking=amina_speak, mouth_open=amp if amina_speak else 0.0,
                pose=amina_pose, action=action,
                scale=1.04 if amina_speak else 0.99, look_dir=amina_look,
            )

            # Foreground action props (bouncing play ball or classroom study desks with moving pencils!)
            if action == "playing":
                draw_play_ball(ctx, t, is_cover=False)
            elif action == "studying":
                draw_study_desks(ctx, t, base_y=1355, scale=1.0)

            ctx.restore()  # end virtual camera

            # UI / Text Overlays (steady on screen)
            title_scale = ease_out_back(min(1.0, t / 0.55))
            blit_centered(ctx, overlays["title"], WIDTH / 2.0, 275, scale=title_scale, alpha=min(1.0, t / 0.30))

            if dua_first_start is not None and t >= dua_first_start:
                dt_dua = t - dua_first_start
                dua_scale = ease_out_back(min(1.0, dt_dua / 0.50))
                dua_alpha = min(1.0, dt_dua / 0.25)
                float_y = math.sin(t * 2.4) * 7.0
                blit_centered(ctx, overlays["dua"], WIDTH / 2.0, 540 + float_y, scale=dua_scale, alpha=dua_alpha)
                for sx, sy, ph in [(92, 465, 0.0), (988, 465, 1.5), (120, 615, 3.0), (960, 615, 4.5)]:
                    tw = 0.55 + 0.45 * abs(math.sin(t * 3.8 + ph))
                    draw_star(ctx, sx, sy + float_y, 17 * tw, 7.5 * tw, (1.0, 0.90, 0.35), alpha=tw * dua_alpha, rot=t + ph)

            if active_item is not None:
                sub_surf = overlays["subs"][active_item["index"]]
                dt_sub = t - active_item["start"]
                sub_alpha = min(1.0, dt_sub / 0.16)
                sub_y = 1525 + (1.0 - ease_out_cubic(min(1.0, dt_sub / 0.22))) * 20.0
                blit_centered(ctx, sub_surf, WIDTH / 2.0, sub_y, scale=1.0, alpha=sub_alpha)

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
    """Mix crisp Bengali kids' voices with soft halal wordless Islamic hum (-22 dB bed) at -14 LUFS."""
    fade_out_st = max(0.0, total_dur - 1.2)
    if bg_tune.exists():
        fc = (
            f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.10[v];"
            f"[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.10,"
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

    print(f"1/4 Generating Bengali kids' voices & 30fps lip-sync envelope for '{episode['title_bn']}' (action={episode.get('action', 'talking')})...")
    voice_wav, timeline, envelope, total_dur = generate_voiceover_and_envelope(episode, work_dir)
    print(f"    Kids voiceover ready: {total_dur:.2f}s ({len(timeline)} animated dialogue beats)")

    print("2/4 Rendering crisp Bengali/Arabic/English overlays via Chromium HarfBuzz...")
    overlays = render_text_overlays(episode, timeline, work_dir, args.handle)

    silent_mp4 = work_dir / "cartoon_silent.mp4"
    cover_jpg = OUTPUT_DIR / f"{slug}_cover.jpg"
    print(f"3/4 Rendering 30fps 2D animated cartoon ({int(math.ceil(total_dur * FPS))} frames) + activity cover...")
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
    print("4/4 Muxing Bengali kids' voices with gentle halal background hum...")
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
