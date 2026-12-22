#!/usr/bin/env python3
"""
Short-Form Hadith Reel Generator (10–20 seconds) with Gojol / Naat / Nasheed Audio
Creates 1080x1920 (9:16) Instagram Reels featuring:
- Verified authentic Sahih Hadith in Arabic + English + Bangla
- 3-beat Reels pacing: 3s emotional hook -> main Hadith card -> closing Sadaqah Jariyah card
- Gojol / Naat / Vocal Nasheed background audio normalized to -14 LUFS with smooth fades
- Atmospheric Ken Burns scenic backgrounds and HarfBuzz-shaped typography via Chromium
"""

import argparse
import html
import json
import math
import re
import subprocess
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_SCENES_DIR = BASE_DIR / "assets" / "scenes"
ASSETS_AUDIO_DIR = BASE_DIR / "assets" / "audio"
CACHE_DIR = BASE_DIR / "cache"
OUTPUT_DIR = BASE_DIR / "output"
RENDER_SCRIPT = BASE_DIR / "render_cards.mjs"

WIDTH = 1080
HEIGHT = 1920
FPS = 30

# Verified authentic Sahih Hadiths (sourced directly from fawazahmed0/hadith-api: Sahih al-Bukhari)
HADITH_PRESETS = {
    "bukhari_5641": {
        "slug": "hadith_bukhari_5641",
        "topic_en": "COMFORT IN HARDSHIP",
        "topic_bn": "কষ্টের মাঝে প্রশান্তি",
        "hook_en": "When your heart feels heavy…",
        "hook_bn": "যখন মনটা খুব ভারী হয়ে যায়…",
        "ar": "مَا يُصِيبُ الْمُسْلِمَ مِنْ نَصَبٍ وَلَا وَصَبٍ وَلَا هَمٍّ وَلَا حُزْنٍ وَلَا أَذًى وَلَا غَمٍّ حَتَّى الشَّوْكَةِ يُشَاكُهَا، إِلَّا كَفَّرَ اللَّهُ بِهَا مِنْ خَطَايَاهُ",
        "en": "No fatigue, nor disease, nor sorrow, nor sadness, nor hurt, nor distress befalls a Muslim—even the prick of a thorn—except that Allah expiates some of his sins for it.",
        "bn": "মুসলিম ব্যক্তির উপর যে কষ্ট-ক্লেশ, রোগ-ব্যাধি, উদ্বেগ-উৎকণ্ঠা, দুশ্চিন্তা ও পেরেশানী আসে—এমনকি যে কাঁটা তার দেহে ফোটে—এ সবের মাধ্যমে আল্লাহ তার গুনাহসমূহ ক্ষমা করে দেন।",
        "source_en": "Sahih al-Bukhari 5641",
        "source_bn": "সহীহ বুখারী ৫৬৪১",
        "closing_en": "Alhamdulillah in every state",
        "closing_bn": "সর্বাবস্থায় আলহামদুলিল্লাহ",
        "hashtags": "#Hadith #SahihBukhari #IslamicReels #BanglaHadith #IslamicTune #IslamicBackground #IslamicReminder #Sabr #Tawakkul #BanglaIslamic #SadaqahJariyah #Deen",
    },
    "bukhari_6018": {
        "slug": "hadith_bukhari_6018",
        "topic_en": "BEAUTY OF CHARACTER",
        "topic_bn": "উত্তম চরিত্রের শিক্ষা",
        "hook_en": "Three signs of true faith…",
        "hook_bn": "প্রকৃত ঈমানের তিনটি নিদর্শন…",
        "ar": "مَنْ كَانَ يُؤْمِنُ بِاللَّهِ وَالْيَوْمِ الْآخِرِ فَلَا يُؤْذِ جَارَهُ، وَمَنْ كَانَ يُؤْمِنُ بِاللَّهِ وَالْيَوْمِ الْآخِرِ فَلْيُكْرِمْ ضَيْفَهُ، وَمَنْ كَانَ يُؤْمِنُ بِاللَّهِ وَالْيَوْمِ الْآخِرِ فَلْيَقُلْ خَيْرًا أَوْ لِيَصْمُتْ",
        "en": "Whoever believes in Allah and the Last Day should not harm his neighbor, should honor his guest, and should speak good or remain silent.",
        "bn": "যে ব্যক্তি আল্লাহ ও আখিরাতের দিনে বিশ্বাস রাখে, সে যেন তার প্রতিবেশীকে কষ্ট না দেয়, মেহমানকে সম্মান করে এবং ভালো কথা বলে অথবা চুপ থাকে।",
        "source_en": "Sahih al-Bukhari 6018",
        "source_bn": "সহীহ বুখারী ৬০১৮",
        "closing_en": "Speak good, or stay silent",
        "closing_bn": "ভালো কথা বলুন, অথবা চুপ থাকুন",
        "hashtags": "#Hadith #SahihBukhari #IslamicReels #BanglaHadith #IslamicTune #IslamicBackground #GoodCharacter #IslamicReminder #BanglaIslamic #SadaqahJariyah #Deen",
    },
    "bukhari_6406": {
        "slug": "hadith_bukhari_6406",
        "topic_en": "BELOVED WORDS TO ALLAH",
        "topic_bn": "আল্লাহর কাছে প্রিয় দুটি বাক্য",
        "hook_en": "Light on the tongue, heavy on the Scale…",
        "hook_bn": "জিহ্বায় সহজ, আমলনামায় অত্যন্ত ভারী…",
        "ar": "كَلِمَتَانِ خَفِيفَتَانِ عَلَى اللِّسَانِ، ثَقِيلَتَانِ فِي الْمِيزَانِ، حَبِيبَتَانِ إِلَى الرَّحْمَٰنِ: سُبْحَانَ اللَّهِ الْعَظِيمِ، سُبْحَانَ اللَّهِ وَبِحَمْدِهِ",
        "en": "Two words are light on the tongue, heavy on the Scale, and beloved to the Most Merciful: SubhanAllahi Al-Azim, SubhanAllahi wa bihamdihi.",
        "bn": "দুটি বাক্য জিহ্বায় উচ্চারণে অতি সহজ, মীযানের পাল্লায় অত্যন্ত ভারী এবং পরম করুণাময় আল্লাহর কাছে অতি প্রিয়: সুবহানাল্লাহিল আযীম, সুবহানাল্লাহি ওয়া বিহামদিহি।",
        "source_en": "Sahih al-Bukhari 6406",
        "source_bn": "সহীহ বুখারী ৬৪০৬",
        "closing_en": "Say it once before you scroll",
        "closing_bn": "স্ক্রল করার আগে একবার পড়ুন",
        "hashtags": "#Hadith #SahihBukhari #Dhikr #IslamicReels #BanglaHadith #IslamicTune #IslamicBackground #SubhanAllah #IslamicReminder #BanglaIslamic #SadaqahJariyah",
    },
}


ARABIC_RUN_RE = re.compile(r"([\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+)")


def normalize_bangla(text: str) -> str:
    text = text.replace("\u09c7\u09be", "\u09cb").replace("\u09c7\u09d7", "\u09cc")
    return unicodedata.normalize("NFC", text).strip()


def format_mixed_html(text: str) -> str:
    """HTML-escape text while wrapping Arabic/ﷺ runs in an Amiri serif span."""
    escaped = html.escape(text)
    return ARABIC_RUN_RE.sub(r'<span class="ar-glyph">\1</span>', escaped)


def excerpt_text(text: str, max_chars: int) -> str:
    """Trim text cleanly at a word boundary for high-impact thumbnail headlines."""
    clean = " ".join(text.strip().split())
    if len(clean) <= max_chars:
        return clean
    cut = clean[:max_chars].rsplit(" ", 1)[0]
    if len(cut) < int(max_chars * 0.55):
        cut = clean[:max_chars]
    cut = cut.rstrip(" ,;:-—–।.")
    return cut + "…"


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
    .ar-glyph {
      font-family: 'Amiri', 'Noto Naskh Arabic', serif;
      direction: rtl;
      unicode-bidi: isolate;
      font-size: 1.15em;
    }
    """


def build_scrim_html(hadith: dict, handle: str) -> str:
    topic_en = format_mixed_html(hadith["topic_en"])
    topic_bn = format_mixed_html(normalize_bangla(hadith["topic_bn"]))
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
body {{
  position: relative;
  background:
    radial-gradient(ellipse 90% 62% at 50% 47%, rgba(6, 10, 18, 0.56) 0%, rgba(6, 10, 18, 0.36) 58%, rgba(4, 7, 14, 0.66) 100%),
    linear-gradient(180deg, rgba(4, 7, 14, 0.72) 0%, rgba(6, 10, 18, 0.16) 24%, rgba(6, 10, 18, 0.24) 72%, rgba(4, 7, 14, 0.80) 100%);
}}
.top-badge {{
  position: absolute;
  top: 235px;
  left: 0;
  right: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}}
.top-pill {{
  display: inline-flex;
  align-items: center;
  gap: 14px;
  padding: 10px 30px;
  border-radius: 999px;
  border: 1px solid rgba(235, 204, 134, 0.36);
  background: rgba(8, 13, 24, 0.46);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.35);
}}
.top-en {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 2.8px;
  color: #F2D694;
}}
.top-dot {{
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: rgba(235, 204, 134, 0.8);
}}
.top-bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: 22px;
  color: rgba(255, 250, 238, 0.92);
}}
.handle {{
  position: absolute;
  bottom: 390px;
  left: 0;
  right: 0;
  text-align: center;
  font-family: 'Noto Sans', sans-serif;
  font-size: 22px;
  letter-spacing: 2px;
  color: rgba(242, 214, 148, 0.68);
  text-shadow: 0 2px 10px rgba(0, 0, 0, 0.75);
}}
</style></head>
<body>
  <div class="top-badge">
    <div class="top-pill">
      <span class="top-en">{topic_en}</span>
      <span class="top-dot"></span>
      <span class="top-bn">{topic_bn}</span>
    </div>
  </div>
  {handle_html}
</body>
</html>"""


def build_hook_html(hadith: dict) -> str:
    hook_en = format_mixed_html(hadith["hook_en"])
    hook_bn = format_mixed_html(normalize_bangla(hadith["hook_bn"]))
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
.wrap {{
  width: 1080px;
  height: 1920px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 290px 92px 420px 92px;
}}
.card {{
  width: 100%;
  padding: 72px 58px;
  border-radius: 34px;
  background: linear-gradient(180deg, rgba(8, 13, 24, 0.54) 0%, rgba(10, 15, 26, 0.44) 100%);
  border: 1px solid rgba(235, 204, 134, 0.28);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.45);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}
.kicker {{
  font-family: 'Noto Sans', 'Amiri', sans-serif;
  font-size: 21px;
  font-weight: 600;
  letter-spacing: 3.4px;
  text-transform: uppercase;
  color: #EBC97C;
  margin-bottom: 10px;
}}
.kicker-ar {{
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  font-size: 40px;
  color: #F4D896;
  direction: rtl;
  unicode-bidi: isolate;
  margin-bottom: 24px;
}}
.ornament {{
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 36px;
}}
.line {{
  width: 84px;
  height: 1.5px;
  background: linear-gradient(90deg, transparent, rgba(235, 204, 134, 0.85), transparent);
}}
.diamond {{
  width: 9px;
  height: 9px;
  transform: rotate(45deg);
  background: #EBCC86;
}}
.hook-en {{
  font-family: 'Noto Serif', serif;
  font-size: 46px;
  line-height: 1.42;
  color: #FFFDF7;
  text-shadow: 0 4px 20px rgba(0, 0, 0, 0.82);
  margin-bottom: 24px;
}}
.hook-bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: 42px;
  line-height: 1.58;
  color: #F5E1B3;
  text-shadow: 0 4px 18px rgba(0, 0, 0, 0.85);
}}
</style></head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="kicker">Hadith of the Prophet</div>
      <div class="kicker-ar">قَالَ رَسُولُ اللَّهِ ﷺ</div>
      <div class="ornament"><span class="line"></span><span class="diamond"></span><span class="line"></span></div>
      <div class="hook-en">{hook_en}</div>
      <div class="hook-bn">{hook_bn}</div>
    </div>
  </div>
</body>
</html>"""


def build_hadith_html(hadith: dict) -> str:
    ar_txt = hadith["ar"].strip()
    en_txt = hadith["en"].strip()
    bn_txt = normalize_bangla(hadith["bn"])

    ar_len = len(ar_txt)
    if ar_len <= 95:
        ar_size = 48
    elif ar_len <= 165:
        ar_size = 42
    else:
        ar_size = 37

    trans_len = max(len(en_txt), len(bn_txt))
    if trans_len <= 125:
        en_size, bn_size = 32, 33
    elif trans_len <= 200:
        en_size, bn_size = 29, 30
    else:
        en_size, bn_size = 26, 27

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
.wrap {{
  width: 1080px;
  height: 1920px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 295px 84px 410px 84px;
}}
.card {{
  width: 100%;
  padding: 48px 50px 44px 50px;
  border-radius: 34px;
  background: linear-gradient(180deg, rgba(8, 13, 24, 0.56) 0%, rgba(10, 15, 26, 0.48) 100%);
  border: 1px solid rgba(235, 204, 134, 0.28);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.48);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}
.lead-ar {{
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  font-size: 32px;
  color: #EBC97C;
  direction: rtl;
  unicode-bidi: isolate;
  margin-bottom: 10px;
}}
.arabic {{
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  font-size: {ar_size}px;
  line-height: 1.92;
  color: #FFFDF7;
  direction: rtl;
  unicode-bidi: isolate;
  text-shadow: 0 3px 20px rgba(0, 0, 0, 0.82);
  padding: 4px 6px;
}}
.divider {{
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  margin: 22px 0 24px 0;
}}
.divider-line {{
  width: 92px;
  height: 1.5px;
  background: linear-gradient(90deg, transparent, rgba(235, 204, 134, 0.80), transparent);
}}
.divider-dot {{
  width: 8px;
  height: 8px;
  transform: rotate(45deg);
  background: #EBC97C;
}}
.en {{
  font-family: 'Noto Serif', serif;
  font-size: {en_size}px;
  line-height: 1.52;
  color: rgba(255, 255, 255, 0.95);
  text-shadow: 0 2px 14px rgba(0, 0, 0, 0.85);
  margin-bottom: 20px;
}}
.bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: {bn_size}px;
  line-height: 1.66;
  color: #F5E1B3;
  text-shadow: 0 2px 14px rgba(0, 0, 0, 0.85);
  margin-bottom: 30px;
}}
.ref {{
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 9px 26px;
  border-radius: 999px;
  background: rgba(235, 204, 134, 0.12);
  border: 1px solid rgba(235, 204, 134, 0.30);
  font-family: 'Noto Sans', 'Noto Sans Bengali', sans-serif;
  font-size: 21px;
  font-weight: 500;
  color: #F4D896;
}}
</style></head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="lead-ar">قَالَ رَسُولُ اللَّهِ ﷺ</div>
      <div class="arabic">«{html.escape(ar_txt)}»</div>
      <div class="divider">
        <span class="divider-line"></span>
        <span class="divider-dot"></span>
        <span class="divider-line"></span>
      </div>
      <div class="en">“{html.escape(en_txt)}”</div>
      <div class="bn">“{html.escape(bn_txt)}”</div>
      <div class="ref">{html.escape(hadith['source_en'])} &nbsp;·&nbsp; {html.escape(normalize_bangla(hadith['source_bn']))}</div>
    </div>
  </div>
</body>
</html>"""


def build_closing_html(hadith: dict) -> str:
    closing_en = html.escape(hadith["closing_en"])
    closing_bn = html.escape(normalize_bangla(hadith["closing_bn"]))
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
.wrap {{
  width: 1080px;
  height: 1920px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 290px 92px 420px 92px;
}}
.card {{
  width: 100%;
  padding: 66px 56px;
  border-radius: 34px;
  background: linear-gradient(180deg, rgba(8, 13, 24, 0.56) 0%, rgba(10, 15, 26, 0.46) 100%);
  border: 1px solid rgba(235, 204, 134, 0.28);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.46);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}
.ar {{
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  font-size: 62px;
  line-height: 1.9;
  color: #F4D896;
  direction: rtl;
  unicode-bidi: isolate;
  text-shadow: 0 4px 24px rgba(0, 0, 0, 0.8);
  margin-bottom: 20px;
}}
.en {{
  font-family: 'Noto Serif', serif;
  font-size: 36px;
  line-height: 1.45;
  color: #FFFDF7;
  margin-bottom: 14px;
}}
.bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: 35px;
  line-height: 1.6;
  color: #F5E1B3;
  margin-bottom: 32px;
}}
.cta {{
  font-family: 'Noto Sans', 'Noto Sans Bengali', sans-serif;
  font-size: 22px;
  color: rgba(255, 250, 238, 0.80);
  line-height: 1.7;
}}
</style></head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="ar">الْحَمْدُ لِلَّهِ عَلَىٰ كُلِّ حَالٍ</div>
      <div class="en">{closing_en}</div>
      <div class="bn">{closing_bn}</div>
      <div class="cta">
        Share as Sadaqah Jariyah · সদকায়ে জারিয়ার জন্য শেয়ার করুন<br/>
        {html.escape(hadith['source_en'])} · {html.escape(normalize_bangla(hadith['source_bn']))}
      </div>
    </div>
  </div>
</body>
</html>"""


def build_thumbnail_html(hadith: dict, handle: str = "") -> str:
    """
    Build a dedicated 1080x1920 Reels cover overlay designed to look crisp on:
    - Full 9:16 Reels tab & Explore feed
    - Center 3:4 profile grid crop (y: 240–1680px)
    - Center 1:1 square profile grid crop (y: 420–1500px)
    """
    topic_en = format_mixed_html(hadith["topic_en"])
    topic_bn = format_mixed_html(normalize_bangla(hadith["topic_bn"]))
    en_excerpt = excerpt_text(hadith["en"], 78)
    bn_excerpt = excerpt_text(normalize_bangla(hadith["bn"]), 86)
    source_en = html.escape(hadith["source_en"])
    source_bn = html.escape(normalize_bangla(hadith["source_bn"]))

    en_size = 44 if len(en_excerpt) <= 58 else 39
    bn_size = 38 if len(bn_excerpt) <= 66 else 34
    handle_html = f'<div class="handle">{html.escape(handle)}</div>' if handle else ""

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>
{base_css()}
body {{
  position: relative;
  background:
    radial-gradient(ellipse 92% 60% at 50% 50%, rgba(5, 9, 18, 0.62) 0%, rgba(5, 9, 18, 0.34) 58%, rgba(4, 7, 14, 0.72) 100%),
    linear-gradient(180deg, rgba(4, 7, 14, 0.70) 0%, rgba(6, 10, 18, 0.14) 22%, rgba(6, 10, 18, 0.18) 78%, rgba(4, 7, 14, 0.78) 100%);
}}
.wrap {{
  width: 1080px;
  height: 1920px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 450px 72px 450px 72px;
}}
.card {{
  width: 100%;
  padding: 50px 52px 46px 52px;
  border-radius: 38px;
  background: linear-gradient(180deg, rgba(7, 12, 23, 0.74) 0%, rgba(9, 15, 28, 0.64) 100%);
  border: 2px solid rgba(242, 214, 148, 0.46);
  box-shadow:
    0 28px 72px rgba(0, 0, 0, 0.62),
    inset 0 0 0 1px rgba(255, 245, 214, 0.10);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}
.topic-pill {{
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 9px 26px;
  border-radius: 999px;
  border: 1px solid rgba(242, 214, 148, 0.42);
  background: rgba(242, 214, 148, 0.12);
  margin-bottom: 24px;
}}
.topic-en {{
  font-family: 'Noto Sans', sans-serif;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 2.6px;
  color: #F5DA95;
}}
.topic-dot {{
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: rgba(245, 218, 149, 0.85);
}}
.topic-bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: 21px;
  color: rgba(255, 250, 238, 0.96);
}}
.arabic-header {{
  font-family: 'Amiri', 'Noto Naskh Arabic', serif;
  font-size: 56px;
  line-height: 1.5;
  color: #F7DD9B;
  direction: rtl;
  unicode-bidi: isolate;
  text-shadow: 0 4px 24px rgba(0, 0, 0, 0.88);
  margin-bottom: 14px;
}}
.ornament {{
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  margin-bottom: 26px;
}}
.line {{
  width: 108px;
  height: 2px;
  background: linear-gradient(90deg, transparent, rgba(242, 214, 148, 0.90), transparent);
}}
.diamond {{
  width: 10px;
  height: 10px;
  transform: rotate(45deg);
  background: #F5DA95;
}}
.headline-en {{
  font-family: 'Noto Serif', serif;
  font-size: {en_size}px;
  font-weight: 700;
  line-height: 1.34;
  color: #FFFDF8;
  text-shadow: 0 4px 20px rgba(0, 0, 0, 0.90);
  margin-bottom: 22px;
}}
.headline-bn {{
  font-family: 'Noto Serif Bengali', 'Noto Sans Bengali', serif;
  font-size: {bn_size}px;
  font-weight: 600;
  line-height: 1.54;
  color: #F6E2B3;
  text-shadow: 0 4px 18px rgba(0, 0, 0, 0.90);
  margin-bottom: 32px;
}}
.ref-pill {{
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 10px 28px;
  border-radius: 999px;
  background: rgba(242, 214, 148, 0.16);
  border: 1.5px solid rgba(242, 214, 148, 0.44);
  font-family: 'Noto Sans', 'Noto Sans Bengali', sans-serif;
  font-size: 22px;
  font-weight: 600;
  color: #F7DF9E;
  letter-spacing: 0.4px;
}}
.handle {{
  position: absolute;
  bottom: 280px;
  left: 0;
  right: 0;
  text-align: center;
  font-family: 'Noto Sans', sans-serif;
  font-size: 24px;
  letter-spacing: 2.2px;
  color: rgba(245, 218, 149, 0.78);
  text-shadow: 0 2px 12px rgba(0, 0, 0, 0.85);
}}
</style></head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="topic-pill">
        <span class="topic-en">{topic_en}</span>
        <span class="topic-dot"></span>
        <span class="topic-bn">{topic_bn}</span>
      </div>
      <div class="arabic-header">قَالَ رَسُولُ اللَّهِ ﷺ</div>
      <div class="ornament"><span class="line"></span><span class="diamond"></span><span class="line"></span></div>
      <div class="headline-en">“{format_mixed_html(en_excerpt)}”</div>
      <div class="headline-bn">“{format_mixed_html(bn_excerpt)}”</div>
      <div class="ref-pill">{source_en} &nbsp;·&nbsp; {source_bn}</div>
    </div>
  </div>
  {handle_html}
</body>
</html>"""


def render_thumbnail_jpg(scene_path: Path, overlay_png: Path, out_jpg: Path):
    """Composite the 1080x1920 thumbnail overlay over the scene into an Instagram-compliant sRGB JPEG."""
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
    """Render smooth 1080x1920 30fps Ken Burns background across 1–2 scenes."""
    n = len(scene_paths)
    xfade_dur = 1.0 if n > 1 else 0.0
    clip_dur = (total_duration + xfade_dur * (n - 1)) / n + 0.15
    clip_frames = int(math.ceil(clip_dur * FPS))
    clip_paths = [out_path.parent / f"hscene_{i}.mp4" for i in range(n)]

    def render_scene(idx_and_path):
        i, sp = idx_and_path
        z_expr = f"1+0.06*on/{clip_frames}" if i % 2 == 0 else f"1.06-0.06*on/{clip_frames}"
        vf = (
            f"scale=1200:2134:force_original_aspect_ratio=increase,"
            f"crop=1200:2134,"
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={clip_frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
            f"setsar=1,format=yuv420p"
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-i", str(sp), "-vf", vf,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            str(clip_paths[i]),
        ], check=True)

    with ThreadPoolExecutor(max_workers=min(n, 3)) as ex:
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
    """Composite scrim + 3 timed cards with smooth fades into a silent high-quality H.264 MP4."""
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
        fade_in = min(0.45, dur * 0.25)
        fade_out = min(0.40, dur * 0.25)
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

    fade_out_v = max(0.0, total_duration - 0.8)
    filters.append(f"[{prev}]fade=t=in:st=0:d=0.45,fade=t=out:st={fade_out_v:.3f}:d=0.8,format=yuv420p[vfinal]")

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
    """Trim Gojol/Naat audio excerpt, normalize to -14 LUFS with smooth fade-in/out, and mux."""
    fade_out_st = max(0.0, total_duration - 1.6)
    af = (
        f"aresample=44100,aformat=channel_layouts=stereo,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11,"
        f"afade=t=in:st=0:d=0.8,"
        f"afade=t=out:st={fade_out_st:.3f}:d=1.5,"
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


def write_caption(hadith: dict, audio_label: str, dest: Path):
    lines = [
        f"🤍 {hadith['hook_en']}",
        f"🤍 {normalize_bangla(hadith['hook_bn'])}",
        "",
        f"📖 {hadith['source_en']} | {normalize_bangla(hadith['source_bn'])}",
        f"“{hadith['en']}”",
        f"“{normalize_bangla(hadith['bn'])}”",
        "",
        f"🎵 Audio: {audio_label}",
        "Save & share as Sadaqah Jariyah 🌿",
        "সদকায়ে জারিয়ার নিয়তে সংরক্ষণ ও শেয়ার করুন 🌿",
        "",
        hadith["hashtags"],
    ]
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate 10–20s Hadith Reels with wordless Islamic background tune")
    parser.add_argument("--preset", choices=sorted(HADITH_PRESETS.keys()), default="bukhari_5641")
    parser.add_argument("--hadith-json", type=str, default="", help="Optional custom Hadith JSON file")
    parser.add_argument("--duration", type=float, default=15.5, help="Total reel duration in seconds (10–20)")
    parser.add_argument("--audio", type=str, default=str(ASSETS_AUDIO_DIR / "tune_01_warm_humming.mp3"), help="Path to Islamic background tune MP3")
    parser.add_argument("--audio-start", type=float, default=5.0, help="Start offset in seconds inside audio file")
    parser.add_argument("--audio-label", type=str, default="Islamic Vocal Background Tune (No Music)", help="Audio label for caption")
    parser.add_argument("--alt-tune", type=str, default="", help="Optional second Islamic tune MP3 to mux instantly from same video")
    parser.add_argument("--alt-tune-start", type=float, default=2.0, help="Start offset in seconds for second tune")
    parser.add_argument("--scenes", type=str, default="", help="Comma-separated scene image paths (overrides default rotation)")
    parser.add_argument("--handle", type=str, default="", help="Optional Instagram @handle watermark")
    parser.add_argument("--output-name", type=str, default="", help="Custom base output name")
    args = parser.parse_args()

    if not (10.0 <= args.duration <= 20.0):
        raise ValueError("Duration must be between 10 and 20 seconds.")

    if args.hadith_json:
        hadith = json.loads(Path(args.hadith_json).read_text(encoding="utf-8"))
    else:
        hadith = dict(HADITH_PRESETS[args.preset])

    total_dur = args.duration
    # 3-beat timing scaled cleanly for 10–20s reels
    hook_end = round(min(3.4, total_dur * 0.22), 2)
    closing_dur = round(min(3.3, total_dur * 0.22), 2)
    hadith_start = round(hook_end - 0.15, 2)
    hadith_end = round(total_dur - closing_dur, 2)
    closing_start = round(hadith_end - 0.15, 2)

    slug = args.output_name or f"{hadith['slug']}_{int(round(total_dur))}s"
    work_dir = CACHE_DIR / "work" / slug
    cards_dir = work_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    scrim_png = cards_dir / "scrim.png"
    hook_png = cards_dir / "01_hook.png"
    hadith_png = cards_dir / "02_hadith.png"
    closing_png = cards_dir / "03_closing.png"
    thumb_overlay_png = cards_dir / "04_thumbnail_overlay.png"

    manifest = {
        "width": WIDTH,
        "height": HEIGHT,
        "cards": [
            {"html": build_scrim_html(hadith, args.handle), "output": str(scrim_png), "omitBackground": True},
            {"html": build_hook_html(hadith), "output": str(hook_png), "omitBackground": True},
            {"html": build_hadith_html(hadith), "output": str(hadith_png), "omitBackground": True},
            {"html": build_closing_html(hadith), "output": str(closing_png), "omitBackground": True},
            {"html": build_thumbnail_html(hadith, args.handle), "output": str(thumb_overlay_png), "omitBackground": True},
        ],
    }
    manifest_path = work_dir / "render_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")

    print(f"Rendering Hadith cards & cover overlay ({total_dur:.1f}s reel) via Chromium...")
    subprocess.run(["node", str(RENDER_SCRIPT), str(manifest_path)], check=True)

    # Use 2 atmospheric scenes with a gentle crossfade at the midpoint
    if args.scenes:
        scene_paths = [Path(p.strip()) for p in args.scenes.split(",") if p.strip()]
    else:
        all_scenes = sorted(p for p in ASSETS_SCENES_DIR.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})
        scene_paths = all_scenes[:2] if len(all_scenes) >= 2 else all_scenes

    bg_video = work_dir / "background.mp4"
    print(f"Rendering smooth Ken Burns background ({len(scene_paths)} scenes)...")
    build_background_video(scene_paths, total_dur, bg_video)

    card_events = [
        {"png": hook_png, "start": 0.25, "end": hook_end},
        {"png": hadith_png, "start": hadith_start, "end": hadith_end},
        {"png": closing_png, "start": closing_start, "end": total_dur - 0.2},
    ]

    silent_video = work_dir / "video_silent.mp4"
    print("Compositing Hadith video track...")
    render_silent_video(bg_video, scrim_png, card_events, total_dur, silent_video)

    # Primary Islamic tune mux
    out_primary = OUTPUT_DIR / f"{slug}_islamic_tune.mp4"
    print(f"Muxing Islamic tune ({args.audio}) -> {out_primary}")
    mux_with_audio(silent_video, Path(args.audio), args.audio_start, total_dur, out_primary)
    write_caption(hadith, args.audio_label, OUTPUT_DIR / f"{slug}_caption.txt")

    # Dedicated 1080x1920 sRGB JPEG thumbnail (Instagram Reels cover_url requires JPEG)
    cover_path = OUTPUT_DIR / f"{slug}_cover.jpg"
    print(f"Rendering custom Reels cover thumbnail -> {cover_path}")
    render_thumbnail_jpg(scene_paths[0], thumb_overlay_png, cover_path)
    thumb_offset_ms = int(round(((hadith_start + hadith_end) / 2.0) * 1000))

    outputs = [str(out_primary)]

    if args.alt_tune:
        out_alt = OUTPUT_DIR / f"{slug}_calm_ahat.mp4"
        print(f"Muxing alternate Islamic tune ({args.alt_tune}) -> {out_alt}")
        mux_with_audio(silent_video, Path(args.alt_tune), args.alt_tune_start, total_dur, out_alt)
        outputs.append(str(out_alt))

    print("\nDONE!")
    for o in outputs:
        print(f"Reel MP4    : {o}")
    print(f"Cover JPG   : {cover_path}")
    print(f"Thumb Offset: {thumb_offset_ms} ms")
    print(f"Caption     : {OUTPUT_DIR / f'{slug}_caption.txt'}")


if __name__ == "__main__":
    main()
