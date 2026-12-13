#!/usr/bin/env python3
"""
Verified Sahih Hadith Pool Manager (Arabic + English + Bangla)
Pulls authentic short Prophetic Hadiths from Sahih al-Bukhari via fawazahmed0/hadith-api,
cleans narrator chains & footnotes for crisp 10–20s Reels cards, and tracks posted IDs so
no Hadith is ever repeated across 10 daily uploads.
"""

import json
import re
import unicodedata
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache" / "hadith_api"
STATE_FILE = BASE_DIR / "state" / "posted_hadiths.json"

BANGLA_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

# High-resonance Sahih al-Bukhari sections prioritized for short daily Islamic reminders
PRIORITY_SECTIONS = {
    78: ("GOOD MANNERS", "উত্তম চরিত্র", "A gentle reminder on character…", "উত্তম চরিত্রের এক সুন্দর শিক্ষা…"),
    80: ("INVOCATIONS & DHIKR", "দোয়া ও জিকির", "Words that bring peace to the heart…", "যে কথায় অন্তরে প্রশান্তি আসে…"),
    81: ("SOFTENING THE HEART", "অন্তর নরম করার কথা", "Pause and reflect on this Hadith…", "একটু থামুন, এই হাদীসটি পড়ুন…"),
    75: ("PATIENCE & COMFORT", "ধৈর্য ও প্রশান্তি", "When life feels heavy…", "জীবন যখন কঠিন মনে হয়…"),
    2: ("TRUE BELIEF", "ঈমানের সৌন্দর্য", "A sign of true faith…", "প্রকৃত ঈমানের নিদর্শন…"),
    66: ("VIRTUES OF QURAN", "কুরআনের ফযীলত", "The honor of the Quran…", "পবিত্র কুরআনের মর্যাদা…"),
    24: ("CHARITY & MERCY", "দান ও দয়া", "Never underestimate small kindness…", "ছোট্ট ভালো কাজকেও তুচ্ছ ভাববেন না…"),
    30: ("FASTING & TAQWA", "সিয়াম ও তাকওয়া", "A timeless lesson from the Prophet ﷺ…", "নবীজী ﷺ-এর এক অমূল্য শিক্ষা…"),
    10: ("PRAYER & PEACE", "সালাত ও প্রশান্তি", "Find calm in remembrance of Allah…", "আল্লাহর স্মরণেই অন্তরের শান্তি…"),
    79: ("PEACE & GREETING", "সালাম ও ভালোবাসা", "Spread peace wherever you go…", "চারদিকে সালাম ও শান্তি ছড়িয়ে দিন…"),
}

DEFAULT_META = (
    "HADITH OF THE PROPHET",
    "হাদীসে নববী ﷺ",
    "A timeless reminder from the Prophet ﷺ…",
    "নবীজী ﷺ-এর এক অমূল্য বাণী…",
)

CLOSING_ROTATION = [
    ("Alhamdulillah in every state", "সর্বাবস্থায় আলহামদুলিল্লাহ"),
    ("Share to remind someone today", "আজই কাউকে মনে করিয়ে দিতে শেয়ার করুন"),
    ("May Allah guide our hearts", "আল্লাহ আমাদের অন্তরকে হিদায়াত দিন"),
    ("Save & reflect on this Hadith", "হাদীসটি সংরক্ষণ করুন ও আমল করুন"),
    ("Allah loves consistent small deeds", "আল্লাহ নিয়মিত ছোট আমল ভালোবাসেন"),
]

# Curated verified starter Hadiths (Sahih al-Bukhari) with bespoke hooks
CURATED_HADITHS = [
    {
        "id": "bukhari:5641",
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
    {
        "id": "bukhari:6018",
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
    {
        "id": "bukhari:6406",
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
]


def normalize_bangla(text: str) -> str:
    text = text.replace("\u09c7\u09be", "\u09cb").replace("\u09c7\u09d7", "\u09cc")
    return unicodedata.normalize("NFC", text).strip()


def to_bangla_num(n: int) -> str:
    return str(n).translate(BANGLA_DIGITS)


def load_posted_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"posted": []}


def save_posted_state(state: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch_edition(edition: str) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dest = CACHE_DIR / f"{edition}.min.json"
    if dest.exists() and dest.stat().st_size > 10000:
        return json.loads(dest.read_text(encoding="utf-8"))

    url = f"https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/{edition}.min.json"
    print(f"Downloading verified Hadith edition: {edition}...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 IslamicReelsBot/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read()
    dest.write_bytes(raw)
    return json.loads(raw.decode("utf-8"))


def extract_arabic_matn(raw: str) -> str | None:
    """Extract clean Prophetic quote from full Arabic Hadith with isnad."""
    text = raw.replace("\u200f", "").replace("\u200e", "").strip()
    # Look for quoted matn inside "..."
    quotes = re.findall(r'"([^"]+)"', text)
    if quotes:
        matn = " ".join(q.strip() for q in quotes).strip(" .،؛")
        return matn if matn else None
    # Fallback: text after صلى الله عليه وسلم قال
    m = re.search(r'صلى الله عليه وسلم\s*(?:قَالَ|يَقُولُ)\s*[:،]?\s*(.+)$', text)
    if m:
        return m.group(1).strip(' ."«»')
    return None


def extract_english_matn(raw: str) -> str | None:
    """Extract clean English Prophetic saying without long narrator prefix."""
    text = re.sub(r"\s+", " ", raw).strip()
    quotes = re.findall(r'"([^"]+)"', text)
    if quotes:
        matn = " ".join(q.strip() for q in quotes).strip()
        matn = re.sub(r"[,\s]+$", "", matn)
        if matn and not matn.endswith((".", "!", "?")):
            matn += "."
        return matn
    m = re.search(r'(?:said|saying)[,:]\s*["“]?(.+?)["”]?\s*$', text, flags=re.IGNORECASE)
    if m:
        matn = re.sub(r"[,\s]+$", "", m.group(1).strip(' "“”'))
        if matn and not matn.endswith((".", "!", "?")):
            matn += "."
        return matn
    return None


def extract_bangla_matn(raw: str) -> str | None:
    """Extract clean Bangla Prophetic saying and strip reference brackets/footnotes."""
    text = normalize_bangla(raw)
    # Strip trailing publisher citations (with or without parentheses)
    text = re.sub(r"\s*\(?\s*(?:আধুনিক প্রকাশনী|ইসলামিক ফাউন্ডেশন|ইসলামী ফাউন্ডেশন|তাওহীদ পাবলিকেশন).*$", "", text)
    text = re.sub(r"\s*\[[^\]]*\]\s*", " ", text)
    text = re.sub(r"\s*\([^)]*(?:প্রকাশনী|ফাউন্ডেশন|ইসলামিক|হাদিস|হাঃ)[^)]*\)?\s*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    m = re.search(r'(?:সাল্লাল্লাহু আলাইহি ওয়াসাল্লাম|নবী\s*ﷺ|রাসূলুল্লাহ\s*ﷺ)\s*(?:বলেছেন|বলেন)[ঃ:]\s*(.+)$', text)
    if m:
        matn = m.group(1).strip(" .\"“”(")
        return matn if matn else None

    m2 = re.search(r'(?:বলেছেন|বলেন)[ঃ:]\s*(.+)$', text)
    if m2:
        matn = m2.group(1).strip(" .\"“”(")
        return matn if matn else None

    return None


def build_bukhari_candidates() -> list[dict]:
    """Build deterministic list of verified, clean, short Sahih al-Bukhari Hadiths."""
    ara_data = fetch_edition("ara-bukhari")
    eng_data = fetch_edition("eng-bukhari")
    ben_data = fetch_edition("ben-bukhari")

    ara_map = {int(h["hadithnumber"]): h for h in ara_data.get("hadiths", []) if str(h.get("hadithnumber", "")).isdigit()}
    eng_map = {int(h["hadithnumber"]): h for h in eng_data.get("hadiths", []) if str(h.get("hadithnumber", "")).isdigit()}
    ben_map = {int(h["hadithnumber"]): h for h in ben_data.get("hadiths", []) if str(h.get("hadithnumber", "")).isdigit()}

    common_nums = sorted(set(ara_map) & set(eng_map) & set(ben_map))

    # Order priority sections first, then the rest
    priority_order = list(PRIORITY_SECTIONS.keys())

    def sort_key(num: int):
        book = int(ara_map[num].get("reference", {}).get("book", 999))
        prio = priority_order.index(book) if book in priority_order else 999
        return (prio, num)

    candidates = []
    for num in sorted(common_nums, key=sort_key):
        ar_m = extract_arabic_matn(ara_map[num].get("text", ""))
        en_m = extract_english_matn(eng_map[num].get("text", ""))
        bn_m = extract_bangla_matn(ben_map[num].get("text", ""))
        if not (ar_m and en_m and bn_m):
            continue

        # Strict length & cleanliness filters for crisp 10–20s Reels readability
        if not (35 <= len(ar_m) <= 230):
            continue
        if not (45 <= len(en_m) <= 235):
            continue
        if not (45 <= len(bn_m) <= 255):
            continue
        # Skip incomplete fragments or cross-reference-only entries
        if "see hadith" in en_m.lower() or "অনুরূপ" in bn_m or "পূর্বোক্ত" in bn_m:
            continue

        book = int(ara_map[num].get("reference", {}).get("book", 0))
        topic_en, topic_bn, hook_en, hook_bn = PRIORITY_SECTIONS.get(book, DEFAULT_META)
        closing_en, closing_bn = CLOSING_ROTATION[num % len(CLOSING_ROTATION)]

        candidates.append({
            "id": f"bukhari:{num}",
            "slug": f"hadith_bukhari_{num}",
            "topic_en": topic_en,
            "topic_bn": topic_bn,
            "hook_en": hook_en,
            "hook_bn": hook_bn,
            "ar": ar_m,
            "en": en_m,
            "bn": bn_m,
            "source_en": f"Sahih al-Bukhari {num}",
            "source_bn": f"সহীহ বুখারী {to_bangla_num(num)}",
            "closing_en": closing_en,
            "closing_bn": closing_bn,
            "hashtags": "#Hadith #SahihBukhari #IslamicReels #BanglaHadith #IslamicTune #IslamicBackground #IslamicReminder #BanglaIslamic #SadaqahJariyah #Deen",
        })

    return candidates


def pick_next_hadith(posted_ids: set[str]) -> dict:
    """Return the next unposted verified Sahih Hadith (curated queue first, then Bukhari pool)."""
    for h in CURATED_HADITHS:
        if h["id"] not in posted_ids:
            return dict(h)

    candidates = build_bukhari_candidates()
    for h in candidates:
        if h["id"] not in posted_ids:
            return h

    raise RuntimeError("All verified Hadiths in the current pool have been posted!")


if __name__ == "__main__":
    state = load_posted_state()
    posted = {item["id"] for item in state.get("posted", [])}
    cands = build_bukhari_candidates()
    print(f"Verified short Sahih al-Bukhari pool size: {len(cands)} Hadiths ({len(cands)//10} days at 10/day!)")
    nxt = pick_next_hadith(posted)
    print(f"Next unposted Hadith: {nxt['id']} ({nxt['source_en']})")
    print(f"  AR: {nxt['ar']}")
    print(f"  EN: {nxt['en']}")
    print(f"  BN: {nxt['bn']}")
