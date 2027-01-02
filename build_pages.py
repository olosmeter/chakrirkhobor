#!/usr/bin/env python3
"""jobs.json থেকে index.html, sitemap.xml ও robots.txt বানায়।"""
import json
import hashlib
import unicodedata
import os
import re
from html import escape
from collections import Counter
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit

SITE = "https://chakridak.com"
CONTACT = "info@chakridak.com"
BD = timezone(timedelta(hours=6))
NOW = datetime.now(BD)

# টাইমজোনহীন (naive) সময় কোন জোনে ধরা হবে।
NAIVE_TZ = BD

GROUPS = ["আজ", "গতকাল", "এই সপ্তাহ", "নির্ধারিত", "আগের"]

GROUP_TITLE = {
    "আজ": "আজকের চাকরির খবর",
    "গতকাল": "গতকালের চাকরির খবর",
    "এই সপ্তাহ": "এই সপ্তাহের চাকরির খবর",
    "নির্ধারিত": "নির্ধারিত চাকরির বিজ্ঞপ্তি",
    "আগের": "আগের চাকরির বিজ্ঞপ্তি",
}

# ---------- সরকারি / বেসরকারি শনাক্তকরণ ----------
GOVT_STRONG = [
    "সোনালী ব্যাংক", "জনতা ব্যাংক", "অগ্রণী ব্যাংক", "রূপালী ব্যাংক",
    "বাংলাদেশ ব্যাংক", "বেসিক ব্যাংক", "বিডিবিএল", "কৃষি ব্যাংক",
    "বাংলাদেশ ডেভেলপমেন্ট ব্যাংক", "মন্ত্রণালয়", "অধিদপ্তর",
    "অধিদফতর", "গোয়েন্দা",
]

GOVT_KW = [
    "অধিদপ্তর", "অধিদফতর", "মন্ত্রণালয়", "জেলা প্রশাসক",
    "সিভিল সার্জন", "মহাপরিচালক", "কর অঞ্চল", "কমিশনার",
    "পাবলিক সার্ভিস কমিশন", "দুর্নীতি দমন কমিশন", "নির্বাচন কমিশন",
    "বিদ্যুৎ কমিশন", "এনবিআর", "সচিবালয়", "সেনাবাহিনী",
    "বিমানবাহিনী", "নৌবাহিনী", "আনসার", "বিজিবি",
    "কোস্ট গার্ড", "উপজেলা পরিষদ", "জেলা পরিষদ",
    "ইউনিয়ন পরিষদ", "বিসিএস",
    "পুলিশ", "আদালত", "জজ কোর্ট", "ডিএসসিসি",
    "ডিএনসিসি", "সিটি করপোরেশন", "ব্যানবেইস",
    "বোয়েসেল", "সরকারিভাবে", "সরকারি চাকরি",
    "উন্নয়ন বোর্ড", "শিক্ষা বোর্ড",
    "বিমান চলাচল কর্তৃপক্ষ", "বন্দর কর্তৃপক্ষ", "প্রাথমিক বিদ্যালয়",
    "পৌরসভা", "ওয়াসা", "রেলওয়ে", "ডাক বিভাগ", "বিটিসিএল", "বিআরটিএ",
    "ফায়ার সার্ভিস", "কারা অধিদ", "ট্রাইব্যুনাল", "পিডিবি", "পল্লী বিদ্যুৎ",
    "বাংলাদেশ বিমান", "বিসিক", "জাতীয় সংসদ", "রাষ্ট্রায়ত্ত",
    "বেপজা", "বিআইডব্লিউটিসি", "পেট্রোলিয়াম করপোরেশন",
    "পার্বত্য জেলা পরিষদ",
]

GOVT_SURE = [
    "মন্ত্রণালয়", "অধিদপ্তর", "অধিদফতর", "পরিদপ্তর", "বিসিএস", "পিএসসি", "কনস্টেবল",
    "জেলা প্রশাসক", "সিভিল সার্জন", "সিটি কর্পোরেশন", "ডিএসসিসি",
    "ডিএনসিসি", "বিআইডব্লিউটিএ", "কাস্টম হাউস", "সেনাবাহিনী", "গ্রাম পুলিশ",
]

PRIVATE_KW = [
    "লিমিটেড", "পিএলসি", "এনজিও", "প্রাইভেট",
    "বেসরকারি", "গ্রুপ", "গ্রামীণফোন",
    "ফাউন্ডেশন", "ইউনিভার্সিটি",
]

PRIVATE_EN = re.compile(
    r"\b(ltd|limited|plc|ngo|private|pvt|group|foundation|university)\b",
    re.I
)

NOT_GROUP = re.compile(
    r"ব্লাড\s*গ্রুপ|গ্রুপ\s*[-–]\s*\S+|\bgroup\s*[-–]\s*\w+|blood\s*group",
    re.I
)

PRIVATE_UNI = [
    "নর্থ সাউথ", "ইস্ট ওয়েস্ট", "ব্র্যাক", "ইউআইইউ",
    "ইউনাইটেড ইন্টারন্যাশনাল", "ড্যাফোডিল", "স্টামফোর্ড",
    "ইস্টার্ন", "সাউথইস্ট", "সাউথ ইস্ট", "গ্রিন",
    "ইন্ডিপেন্ডেন্ট", "আহসানউল্লাহ",
    "আমেরিকান ইন্টারন্যাশনাল", "প্রাইম এশিয়া",
    "সিটি ইউনিভার্সিটি", "বাংলাদেশ ইউনিভার্সিটি",
    "ইউসিএসআই", "লিডিং",
]

GOVT_WORD = re.compile(r"(?<!বে)সরকারি")
GOVT_WORD_FALSE = re.compile(r"সরকারি\s*(অনুমোদিত|নিবন্ধিত|স্বীকৃত)")


# সরকারি প্রতিষ্ঠান/পদের অতিরিক্ত শব্দ (স্পষ্ট সরকারি, বেসরকারিতে সাধারণত থাকে না)
GOVT_EXTRA = [
    "ক্যাডার", "ডিআইজি", "ডিসি ", "কাস্টমস", "পোস্টাল", "পোস্টম্যান", "পোস্ট অফিস",
    "গবেষণা ইনস্টিটিউট", "গবেষণা কেন্দ্র", "কারিগরি প্রশিক্ষণ কেন্দ্র", "প্রাণিসম্পদ", "মৃত্তিকা",
    "করপোরেশন", "কর্তৃপক্ষ", "কমিশন", "সরকার", "জাতীয়", "কারাগার", "কৃষি", "স্টেনো", "উপজেলা",
    "ইউনিয়ন", "সাধারণ বীমা", "জনস্বাস্থ্য", "মহাপরিচালক", "এক্সটেনশন", "বিস্ফোরক", "জরিপ", "ব্যুরো",
]


def kind_of(j, title):
    """সরকারি/বেসরকারি শনাক্ত। স্পষ্ট সরকারি চিহ্ন থাকলে সরকারি; বেসরকারি চিহ্ন থাকলে বেসরকারি।"""
    t = str(j.get("type", "")).strip().lower()
    if t == "govt":
        return "govt"
    # NFC: একই বাংলা অক্ষর ভিন্নভাবে লেখা থাকলেও (যেমন য় ) মিলবে
    text = unicodedata.normalize("NFC", f"{title} {j.get('title', '')}").lower()
    text = NOT_GROUP.sub(" ", text)
    text = GOVT_WORD_FALSE.sub(" ", text)
    # "University" শব্দটি বাংলা বিশ্ববিদ্যালয়ের ইংরেজি নামেও থাকে; সরকারি বিশ্ববিদ্যালয় ভুল করে বেসরকারি না ধরে
    uni_bn = "বিশ্ববিদ্যালয়" in text
    pe = PRIVATE_EN.search(text)
    if pe and uni_bn and pe.group(0).lower() in ("university", "universities"):
        pe = None
    private = any(k in text for k in PRIVATE_KW) or bool(pe)
    if uni_bn and any(k in text for k in PRIVATE_UNI):
        private = True
    govt = (any(k in text for k in GOVT_STRONG) or any(k in text for k in GOVT_SURE)
            or bool(GOVT_WORD.search(text)) or any(k in text for k in GOVT_EXTRA)
            or any(k in text for k in GOVT_KW))
    if "বিশ্ববিদ্যালয়" in text and not any(k in text for k in PRIVATE_UNI):
        govt = True
    if govt and not private:
        return "govt"
    if private:
        return "private"
    if j.get("category") == "সরকারি":
        return "govt"
    return "private"


CAT_RULES = [
    ("সেনা-পুলিশ", ["সেনাবাহিনী", "বিমানবাহিনী", "নৌবাহিনী", "পুলিশ", "আনসার", "বিজিবি", "সৈনিক"]),
    ("শিক্ষা", ["অধ্যাপক", "প্রভাষক", "লেকচারার", "শিক্ষক", "বিশ্ববিদ্যালয়", "ইউনিভার্সিটি", "স্কুল", "কলেজ", "মাদ্রাসা", "ইনস্ট্রাক্টর", "professor", "lecturer"]),
    ("ব্যাংক", ["ব্যাংক", "bank", "ইসলামী ব্যাংক"]),
    ("স্বাস্থ্য", ["সিভিল সার্জন", "হাসপাতাল", "স্বাস্থ্য", "নার্স", "ডাক্তার", "মেডিকেল", "ফার্মা", "প্যারামেডিক", "ল্যাব", "medical", "hospital"]),
    ("এনজিও", ["এনজিও", "ngo", "ফাউন্ডেশন", "foundation"]),
    ("আইটি", ["সফটওয়্যার", "প্রোগ্রামার", "ডেভেলপার", "developer", "software", "আইটি"]),
    ("প্রকৌশল", ["ইঞ্জিনিয়ার", "প্রকৌশলী", "টেকনিশিয়ান", "আর্কিটেক্ট", "engineer"]),
    ("সেলস ও মার্কেটিং", ["সেলস", "মার্কেটিং", "বিজনেস ডেভেলপমেন্ট", "টেলিসেলস", "টেরিটরি", "sales", "marketing"]),
    ("অ্যাকাউন্টস ও ফাইন্যান্স", ["অ্যাকাউন্ট", "একাউন্ট", "হিসাব", "ফাইন্যান্স", "ফিন্যান্স", "অডিট", "নিরীক্ষা", "accounts", "finance", "audit"]),
    ("ডিজাইন ও মিডিয়া", ["গ্রাফিক", "ভিডিও এডিটর", "ভিডিওগ্রাফার", "কনটেন্ট", "ডিজাইনার", "ফটোগ্রাফার", "সাংবাদিক", "রিপোর্টার", "ভিডিও এডিটিং"]),
    ("প্রশাসন ও অফিস", ["অফিস সহায়ক", "অফিস সহকারী", "অফিস সাপোর্ট", "রিসেপশন", "ফ্রন্ট ডেস্ক", "পার্সোনাল", "অ্যাডমিন", "এইচআর", "ডেটা এন্ট্রি", "ডাটা এন্ট্রি", "কম্পিউটার অপারেটর", "টাইপিস্ট", "সেক্রেটারি", "কাস্টমার"]),
    ("নিরাপত্তা ও ড্রাইভার", ["সিকিউরিটি", "নিরাপত্তা প্রহরী", "গার্ড", "ড্রাইভার", "রাইডার", "পিয়ন", "ক্লিনার", "মালী", "লিফট", "অপারেটর"]),
]

DISTRICTS = (
    "ঢাকা ফরিদপুর গাজীপুর গোপালগঞ্জ কিশোরগঞ্জ মাদারীপুর মানিকগঞ্জ মুন্সিগঞ্জ নারায়ণগঞ্জ নরসিংদী রাজবাড়ী শরীয়তপুর টাঙ্গাইল "
    "চট্টগ্রাম বান্দরবান ব্রাহ্মণবাড়িয়া চাঁদপুর কুমিল্লা কক্সবাজার ফেনী খাগড়াছড়ি লক্ষ্মীপুর নোয়াখালী রাঙ্গামাটি রাজশাহী বগুড়া জয়পুরহাট "
    "নওগাঁ নাটোর চাঁপাইনবাবগঞ্জ পাবনা সিরাজগঞ্জ খুলনা বাগেরহাট চুয়াডাঙ্গা যশোর ঝিনাইদহ কুষ্টিয়া মাগুরা মেহেরপুর নড়াইল সাতক্ষীরা "
    "বরিশাল বরগুনা ভোলা ঝালকাঠি পটুয়াখালী পিরোজপুর সিলেট হবিগঞ্জ মৌলভীবাজার সুনামগঞ্জ রংপুর দিনাজপুর গাইবান্ধা কুড়িগ্রাম "
    "লালমনিরহাট নীলফামারী পঞ্চগড় ঠাকুরগাঁও ময়মনসিংহ জামালপুর নেত্রকোণা শেরপুর"
).split()

DIVISION_MAP = {
    "ঢাকা": "ঢাকা", "ফরিদপুর": "ঢাকা", "গাজীপুর": "ঢাকা", "গোপালগঞ্জ": "ঢাকা", "কিশোরগঞ্জ": "ঢাকা",
    "মাদারীপুর": "ঢাকা", "মানিকগঞ্জ": "ঢাকা", "মুন্সিগঞ্জ": "ঢাকা", "নারায়ণগঞ্জ": "ঢাকা", "নরসিংদী": "ঢাকা",
    "রাজবাড়ী": "ঢাকা", "শরীয়তপুর": "ঢাকা", "টাঙ্গাইল": "ঢাকা",
    "চট্টগ্রাম": "চট্টগ্রাম", "বান্দরবান": "চট্টগ্রাম", "ব্রাহ্মণবাড়িয়া": "চট্টগ্রাম", "চাঁদপুর": "চট্টগ্রাম",
    "কুমিল্লা": "চট্টগ্রাম", "কক্সবাজার": "চট্টগ্রাম", "ফেনী": "চট্টগ্রাম", "খাগড়াছড়ি": "চট্টগ্রাম",
    "লক্ষ্মীপুর": "চট্টগ্রাম", "নোয়াখালী": "চট্টগ্রাম", "রাঙ্গামাটি": "চট্টগ্রাম",
    "রাজশাহী": "রাজশাহী", "বগুড়া": "রাজশাহী", "জয়পুরহাট": "রাজশাহী", "নওগাঁ": "রাজশাহী",
    "নাটোর": "রাজশাহী", "চাঁপাইনবাবগঞ্জ": "রাজশাহী", "পাবনা": "রাজশাহী", "সিরাজগঞ্জ": "রাজশাহী",
    "খুলনা": "খুলনা", "বাগেরহাট": "খুলনা", "চুয়াডাঙ্গা": "খুলনা", "যশোর": "খুলনা", "ঝিনাইদহ": "খুলনা",
    "কুষ্টিয়া": "খুলনা", "মাগুরা": "খুলনা", "মেহেরপুর": "খুলনা", "নড়াইল": "খুলনা", "সাতক্ষীরা": "খুলনা",
    "বরিশাল": "বরিশাল", "বরগুনা": "বরিশাল", "ভোলা": "বরিশাল", "ঝালকাঠি": "বরিশাল", "পটুয়াখালী": "বরিশাল", "পিরোজপুর": "বরিশাল",
    "সিলেট": "সিলেট", "হবিগঞ্জ": "সিলেট", "মৌলভীবাজার": "সিলেট", "সুনামগঞ্জ": "সিলেট",
    "রংপুর": "রংপুর", "দিনাজপুর": "রংপুর", "গাইবান্ধা": "রংপুর", "কুড়িগ্রাম": "রংপুর",
    "লালমনিরহাট": "রংপুর", "নীলফামারী": "রংপুর", "পঞ্চগড়": "রংপুর", "ঠাকুরগাঁও": "রংপুর",
    "ময়মনসিংহ": "ময়মনসিংহ", "জামালপুর": "ময়মনসিংহ", "নেত্রকোণা": "ময়মনসিংহ", "শেরপুর": "ময়মনসিংহ",
}


def nfc(s):
    return unicodedata.normalize("NFC", s)


NOT_CATS = {"", "সরকারি", "বেসরকারি", "অন্যান্য"}


def cat_of(j, title):
    c = str(j.get("category") or "").strip()
    if c not in NOT_CATS:
        return c
    text = f"{title} {j.get('title', '')}".lower()
    for name, kws in CAT_RULES:
        if any(k in text for k in kws):
            return name
    return "অন্যান্য"


def bn(n):
    return str(n).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def parse(iso):
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    return dt.replace(tzinfo=NAIVE_TZ).astimezone(BD) if dt.tzinfo is None else dt.astimezone(BD)


def group_of(dt):
    if not dt:
        return "আগের"
    d = (NOW.date() - dt.date()).days
    if d < 0: return "নির্ধারিত"
    if d == 0: return "আজ"
    if d == 1: return "গতকাল"
    if d <= 7: return "এই সপ্তাহ"
    return "আগের"


def ago(dt):
    if not dt:
        return ""
    seconds = (NOW - dt).total_seconds()
    if seconds < 0:
        return "প্রকাশের সময় আসেনি"
    h = int(seconds // 3600)
    if h < 1: return "এইমাত্র"
    if h < 24: return f"{bn(h)} ঘণ্টা আগে"
    days = h // 24
    if days < 30: return f"{bn(days)} দিন আগে"
    if days < 365: return f"{bn(days // 30)} মাস আগে"
    return f"{bn(days // 365)} বছর আগে"


def bn_period(hour):
    if hour < 4: return "রাত"
    if hour < 6: return "ভোর"
    if hour < 12: return "সকাল"
    if hour < 15: return "দুপুর"
    if hour < 18: return "বিকাল"
    if hour < 20: return "সন্ধ্যা"
    return "রাত"


def fmt_updated(dt):
    h12 = dt.hour % 12 or 12
    return f"{bn(dt.strftime('%d/%m/%Y'))}, {bn_period(dt.hour)} {bn(h12)}:{bn(dt.strftime('%M'))}"


def fmt_deadline(d):
    if not d:
        return ""
    dt = parse(d)
    return bn(dt.strftime("%d/%m/%Y")) if dt else str(d)


BAD_SCRIPT = re.compile(r"[\u0400-\u04FF\u0600-\u06FF\u0900-\u097F]")
JUNK_URL = (
    "/policies/", "privacy-policy", "terms-and-conditions", "terms-of-service",
    "shipping-policy", "refund-policy", "rmgjobs.com/pages/",
)


def clean_title(j):
    tb = str(j.get("title_bn") or "")
    raw = str(j.get("title") or "")
    if tb and BAD_SCRIPT.search(tb) and raw and not BAD_SCRIPT.search(raw):
        tb = raw
    t = tb or raw
    if BAD_SCRIPT.search(t):
        t = BAD_SCRIPT.sub("", t)
    return re.sub(r"\s+", " ", t).strip()


def norm_title(t):
    return re.sub(r"[\s।,.;:!?\-–—_'\"()\[\]]+", "", t.lower())


def _write_atomic(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


# ---------- ডেটা লোড ----------
try:
    with open("jobs.json", encoding="utf-8") as f:
        db = json.load(f)
except FileNotFoundError:
    raise SystemExit("ERROR: jobs.json ফাইল পাওয়া যায়নি")
except json.JSONDecodeError as e:
    raise SystemExit(f"ERROR: jobs.json-এ JSON সমস্যা আছে: {e}")

if not isinstance(db, dict):
    raise SystemExit("ERROR: jobs.json-এর মূল ডেটা অবজেক্ট হতে হবে")
raw_jobs = db.get("jobs", [])
if not isinstance(raw_jobs, list):
    raise SystemExit("ERROR: jobs.json-এর jobs অবশ্যই একটি তালিকা হতে হবে")

# ---------- শিরোনাম থেকে শেষ তারিখ (যেমন "আবেদন শেষ ২ জানুয়ারি", "৯ জানুয়ারি পর্যন্ত") ----------
_DL_BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_DL_MONTHS = {
    "জানুয়ারি": 1, "জানুয়ারী": 1, "january": 1, "jan": 1,
    "ফেব্রুয়ারি": 2, "ফেব্রুয়ারী": 2, "february": 2, "feb": 2,
    "মার্চ": 3, "march": 3, "mar": 3,
    "এপ্রিল": 4, "april": 4, "apr": 4,
    "মে": 5, "may": 5,
    "জুন": 6, "june": 6, "jun": 6,
    "জুলাই": 7, "july": 7, "jul": 7,
    "আগস্ট": 8, "august": 8, "aug": 8,
    "সেপ্টেম্বর": 9, "september": 9, "sep": 9, "sept": 9,
    "অক্টোবর": 10, "october": 10, "oct": 10,
    "নভেম্বর": 11, "november": 11, "nov": 11,
    "ডিসেম্বর": 12, "december": 12, "dec": 12,
}
_DL_RE = re.compile(
    r"(?:শেষ|পর্যন্ত|deadline|last\s*date|closing)\s*(?:তারিখ\s*)?(?:[:\-–]\s*)?"
    r"(?:(\d{1,2})\s*(?:তারিখ\s*)?([^\s\d,.\-/।:()]+)|([^\s\d,.\-/।:()]+)\s*(\d{1,2}))"
    r"(?:[\s,.-]*(\d{4}))?",
    re.IGNORECASE,
)
_DL_RE2 = re.compile(
    r"(\d{1,2})\s*([^\s\d,.\-/।:()]+)\s*(?:পর্যন্ত|তারিখ পর্যন্ত|শেষ)",
    re.IGNORECASE,
)


def title_deadline(title, first_seen=""):
    """শিরোনামে আবেদনের শেষ তারিখ থাকলে YYYY-MM-DD দেয়, না থাকলে খালি।"""
    t = str(title or "").translate(_DL_BN)
    nm = re.search(r"(?:শেষ|পর্যন্ত|deadline|last\s*date|closing)\s*(?:তারিখ\s*)?[:\-–]?\s*(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", t, re.IGNORECASE)
    if nm:
        try:
            return datetime(int(nm.group(3)), int(nm.group(2)), int(nm.group(1))).strftime("%Y-%m-%d")
        except ValueError:
            return ""
    m = _DL_RE.search(t)
    if m:
        if m.group(1):
            day, mon, year = m.group(1), m.group(2), m.group(5)
        else:
            mon, day, year = m.group(3), m.group(4), m.group(5)
    else:
        m = _DL_RE2.search(t)
        if not m:
            return ""
        day, mon, year = m.group(1), m.group(2), None
    month = _DL_MONTHS.get(mon.lower())
    if not month:
        return ""
    base = parse(first_seen) or NOW
    try:
        if year:
            return datetime(int(year), month, int(day)).strftime("%Y-%m-%d")
        # বছর না লেখা থাকলে: প্রকাশের তারিখের সবচেয়ে কাছের বছরটি ধরা হয়
        # (যেমন ডিসেম্বরে প্রকাশ হওয়া "২ জানুয়ারি" = পরের বছর, জানুয়ারিতে প্রকাশ হওয়া "২০ ডিসেম্বর" = আগের বছর)
        best = None
        for y in (base.year - 1, base.year, base.year + 1):
            cand = datetime(y, month, int(day), tzinfo=BD)
            gap = abs((cand - base).total_seconds())
            if best is None or gap < best[0]:
                best = (gap, cand)
        return best[1].strftime("%Y-%m-%d")
    except ValueError:
        return ""


EMPLOYER_PATS = [
    re.compile(r"নিয়োগ দেবে\s+(.+?)\s*[,।|]"),
    re.compile(r"^(.+?)(?:এ|তে|ে)\s+(?:চাকরি|চাকুরি|নিয়োগ|জব|লোকবল|পদে)"),
    # প্রতিষ্ঠানের নাম: '...বিশ্ববিদ্যালয়', '...ব্যাংক', '...করপোরেশন' ইত্যাদি দিয়ে শেষ হওয়া অংশ
    re.compile(r"^(.+?(?:বিশ্ববিদ্যালয়|ব্যাংক|করপোরেশন|কর্পোরেশন|কার্যালয়|অধিদপ্তর|মন্ত্রণালয়|কমিশন|ফাউন্ডেশন|ইনস্টিটিউট|লিমিটেড|হাসপাতাল|কলেজ|একাডেমি|ট্রাস্ট))"),
]
NO_EMPLOYER = "প্রতিষ্ঠানের নাম উল্লেখ নেই"


def employer_from_title(title):
    """শিরোনাম থেকে নিয়োগকর্তার নাম, যেমন 'নিয়োগ দেবে এনসিসি ব্যাংক, ...' -> 'এনসিসি ব্যাংক'।"""
    t = str(title or "").strip()
    for rx in EMPLOYER_PATS:
        m = rx.search(t)
        if m:
            name = m.group(1).strip()
            if 2 <= len(name) <= 50 and not re.search(r"বিজ্ঞপ্তি|আবেদন|চাকরি|নিয়োগ|পদ", name):
                return name
    return ""


OFFICIAL_RE = re.compile(r"অধিদপ্তর|মন্ত্রণালয়|কমিশন|ব্যাংক|বোর্ড|দপ্তর|কার্যালয়|বিশ্ববিদ্যালয়|BPSC|NTRCA|Teletalk|DGHS|Bangladesh Bank", re.IGNORECASE)

AGGREGATOR_RE = re.compile(r"^\s*bdjobs", re.IGNORECASE)

def display_org(j):
    """নিয়োগকর্তার নাম। প্ল্যাটফর্ম/পত্রিকার নাম নয়: শিরোনাম থেকে নেওয়া হয়, না পেলে সোর্স (সরকারি অফিস) বা 'উল্লেখ নেই'।"""
    if str(j.get("company") or "").strip():
        return str(j["company"]).strip()
    src = str(j.get("source") or "").strip()
    emp = employer_from_title(j.get("title_bn") or j.get("title"))
    if not emp:
        title = str(j.get("title") or "")
        if AGGREGATOR_RE.search(src) and " - " in title:
            comp = title.rsplit(" - ", 1)[1].strip()
            if 2 <= len(comp) <= 60 and not re.search(
                    r"bdjobs|deadline|experience|anywhere|salary|test|\d{4}", comp, re.IGNORECASE):
                emp = comp
    if emp:
        return emp
    # সংবাদপত্র/জব-সাইটের নাম নিয়োগকর্তা নয়; শুধু সরকারি/ব্যাংক প্রতিষ্ঠানের নাম হলে তা দেখানো হয়
    if src and OFFICIAL_RE.search(src) and not AGGREGATOR_RE.search(src):
        return src
    return NO_EMPLOYER



jobs = []
seen_urls, seen_titles, seen_global = set(), set(), set()

for j in raw_jobs:
    if not isinstance(j, dict):
        continue
    url = str(j.get("url", "")).strip()
    if not url.lower().startswith(("http://", "https://")):
        continue
    low = url.lower()
    if any(x in low for x in JUNK_URL):
        continue
    ukey = low.split("#")[0].rstrip("/")
    if ukey in seen_urls:
        continue
    title_fixed = clean_title(j)
    if not title_fixed:
        continue
    tkey = (title_fixed, str(j.get("source", "")))
    if tkey in seen_titles:
        continue
    gkey = norm_title(title_fixed)
    use_global = len(gkey) >= 20
    if use_global and gkey in seen_global:
        continue
    seen_urls.add(ukey)
    seen_titles.add(tkey)
    if use_global:
        seen_global.add(gkey)
    j["title_bn"] = title_fixed
    if not j.get("deadline"):
        # title_bn (Gemini অনুবাদ) প্রায়ই তারিখ বাদ দেয়, তাই মূল শিরোনামও দেখা হয়
        j["deadline"] = (title_deadline(title_fixed, j.get("first_seen", ""))
                         or title_deadline(str(j.get("title") or ""), j.get("first_seen", "")))
    jobs.append(j)

_MIN_DT = datetime.min.replace(tzinfo=BD)
jobs.sort(key=lambda j: parse(j.get("first_seen", "")) or _MIN_DT, reverse=True)
updated = parse(db.get("updated", ""))

buckets = {g: [] for g in GROUPS}
cats = Counter()
today_count = 0

for j in jobs:
    dt = parse(j.get("first_seen", ""))
    g = group_of(dt)
    raw_title = str(j.get("title", ""))
    title = str(j.get("title_bn") or raw_title)
    source = display_org(j) or "অজানা সোর্স"
    kind = kind_of(j, title)
    cat = cat_of(j, title)
    cats[cat] += 1
    if g == "আজ":
        today_count += 1
    age_seconds = (NOW - dt).total_seconds() if dt is not None else None
    fresh = age_seconds is not None and 0 <= age_seconds < 86400
    q = escape(nfc(f"{title} {raw_title} {source} {cat}".lower()))
    head = nfc(f"{title} {raw_title}")
    dist = " ".join(d for d in DISTRICTS if nfc(d) in head)
    _dd = parse(j.get("deadline")) if j.get("deadline") else None
    _left = (_dd.date() - NOW.date()).days if _dd else None
    _red = _left is not None and 0 <= _left <= 4
    deadline_html = (f'<span style="color:#dc2626;font-weight:700">শেষ: {escape(fmt_deadline(j.get("deadline")))}</span>' if _red else f'<span>শেষ: {escape(fmt_deadline(j.get("deadline")))}</span>') if j.get("deadline") else ""
    dot_html = '<i class="dot" title="নতুন"></i>' if fresh else ""
    buckets[g].append(
        f'<a class="job {kind}" href="{escape(str(j["url"]).strip())}" '
        f'target="_blank" rel="nofollow noopener noreferrer" '
        f'data-k="{kind}" data-c="{escape(cat)}" data-q="{q}" data-d="{dist}">'
        f'<span class="ttl">{escape(title)}{dot_html}</span>'
        f'<span class="meta">'
        f'<b class="tag">{"সরকারি" if kind == "govt" else "বেসরকারি"}</b>'
        f'<span>{escape(cat)}</span>'
        f'<span>{escape(source)}</span>'
        + deadline_html +
        f'<span class="when">{ago(dt)}</span>'
        + (f'<span>শুরু: {bn(dt.strftime("%d/%m/%Y"))}</span>' if dt else "") +
        f'</span></a>'
    )

sections = []
for g in GROUPS:
    if buckets[g]:
        sections.append(
            f'<section class="grp"><h2>{GROUP_TITLE[g]}<small>{bn(len(buckets[g]))}টি</small></h2>'
            f'<div class="list">{"".join(buckets[g])}</div></section>'
        )

chips = "".join(
    f'<button class="chip" data-c="{escape(c)}">{escape(c)} <small>{bn(n)}</small></button>'
    for c, n in cats.most_common(8)
)
upd = fmt_updated(updated) if updated else "এখনো হয়নি"


_BN_CLUSTER = re.compile(r"[\u0980-\u09FF](?:\u09CD[\u0980-\u09FF])*[\u0981-\u0983\u09BC\u09BE-\u09CC\u09D7\u09E2\u09E3]*")


def org_mark(name):
    """প্রতিষ্ঠানের নাম থেকে ২ অক্ষরের চিহ্ন: 'BD Govt Job' -> 'BG', 'জাগো নিউজ' -> 'জা', 'প্রথম আলো' -> 'প্রথ'."""
    words = [w for w in re.split(r"[\s\-–.,&()/]+", str(name or "").strip()) if w]
    if not words:
        return "চা"
    if re.match(r"[A-Za-z]", words[0]):
        if len(words) >= 2 and re.match(r"[A-Za-z]", words[1]):
            return (words[0][0] + words[1][0]).upper()
        return words[0][:2].upper()
    picked = ""
    for c in _BN_CLUSTER.findall(words[0]):
        picked += c
        if len(picked) >= 2:
            break
    return picked or words[0][:2]


def _career_job_record(j, index):
    """চাকরির মূল ডেটা থেকে নিরাপদ রেকর্ড তৈরি করে; অজানা তথ্য বানায় না।"""
    title = str(j.get("title_bn") or j.get("title") or "").strip()
    source = display_org(j)
    category = cat_of(j, title)
    kind = kind_of(j, title)
    job_type = "সরকারি" if kind == "govt" else "বেসরকারি"

    skill_pool = [
        "JavaScript", "Excel", "SQL", "রিমোট", "স্নাতক", "স্নাতকোত্তর",
        "বিএড", "হিসাববিজ্ঞান", "সোশ্যাল মিডিয়া", "সিভিল", "ডিপ্লোমা",
        "এসএসসি", "প্রশিক্ষণ", "৩+ বছর", "মুদ্রাক্ষরিক", "পাওয়ার পয়েন্ট"
    ]
    haystack = f"{title} {j.get('title', '')} {category}".casefold()
    tags = [s for s in skill_pool if s.casefold() in haystack]

    raw_loc = str(j.get("district") or j.get("location") or "").strip()
    search_loc = f"{raw_loc} {title} {j.get('title', '')}"
    district = next((d for d in DISTRICTS if d in search_loc), "")
    division = DIVISION_MAP.get(district, "")
    if not division:
        division = next((v for v in set(DIVISION_MAP.values()) if v in search_loc), "সারা বাংলাদেশ")
    if not district:
        district = "সারা বাংলাদেশ"

    deadline = parse(j.get("deadline"))
    due = deadline.strftime("%Y-%m-%d") if deadline else ""

    salary_raw = j.get("salary_max", j.get("salaryMax", j.get("salary", 0)))
    try:
        salary_max = float(re.sub(r"[^0-9.]", "", str(salary_raw)) or 0)
    except (TypeError, ValueError):
        salary_max = 0
    salary_min_raw = j.get("salary_min", j.get("salaryMin"))
    try:
        salary_min = float(re.sub(r"[^0-9.]", "", str(salary_min_raw)) or 0)
    except (TypeError, ValueError):
        salary_min = 0

    if salary_max > 0:
        salary = (
            f"{bn(int(salary_min))}–{bn(int(salary_max))}"
            if salary_min > 0 and salary_min != salary_max
            else bn(int(salary_max))
        )
        unit = str(j.get("salary_unit") or j.get("unit") or "টাকা").strip()
        if "হাজার" not in unit and "লাখ" not in unit:
            salary = "আলোচনা সাপেক্ষে"
            salary_max = 0
            unit = ""
    else:
        salary, unit, salary_max = "আলোচনা সাপেক্ষে", "", 0

    if job_type == "সরকারি" and salary == "আলোচনা সাপেক্ষে":
        salary = "গেজেট অনুযায়ী"
    desc = str(j.get("description") or j.get("summary") or "").strip()
    req_raw = j.get("requirements") or j.get("qualifications") or []
    if isinstance(req_raw, str):
        req = [x.strip() for x in re.split(r"[;\n•]+", req_raw) if x.strip()]
    elif isinstance(req_raw, list):
        req = [str(x).strip() for x in req_raw if str(x).strip()]
    else:
        req = []

    stable_id = int(hashlib.sha1(str(j.get("url", index)).encode("utf-8")).hexdigest()[:8], 16)
    return {
        "id": stable_id,
        "title": title,
        "org": source,
        "logo": ("চা" if source == NO_EMPLOYER else org_mark(source)),
        "type": job_type,
        "cat": category,
        "district": district,
        "division": division,
        "salary": salary,
        "salaryMax": salary_max,
        "unit": unit,
        "due": due,
        "posted": (str(j.get("published") or "") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(j.get("published") or "")) else (parse(j.get("first_seen")).strftime("%Y-%m-%d") if parse(j.get("first_seen")) else "")),
        "tags": tags,
        "hot": bool(parse(j.get("first_seen")) and (NOW - parse(j.get("first_seen"))).total_seconds() < 86400),
        "desc": desc,
        "req": req,
        "url": str(j.get("url") or "")
    }


career_jobs = [_career_job_record(j, i) for i, j in enumerate(jobs)]
# মেয়াদ শেষ হওয়া চাকরি সাইটের তালিকা থেকে বাদ (শেষ তারিখ না থাকলে রাখা হয়)
_today_iso = NOW.strftime("%Y-%m-%d")
career_jobs = [r for r in career_jobs if not (r.get("due") and r["due"] < _today_iso)]
career_jobs_json = json.dumps(career_jobs, ensure_ascii=False, separators=(",", ":"))
career_jobs_json = career_jobs_json.replace("</", "<\\/")

PAGE = '<!doctype html>\n<html lang="bn">\n<head>\n  <meta charset="utf-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n  <title>ChakriDak.com | বাংলাদেশের সরকারি ও বেসরকারি চাকরির খবর</title>\n  <meta name="description" content="বাংলাদেশের সর্বশেষ সরকারি ও বেসরকারি চাকরির বিজ্ঞপ্তি, বিভাগ ও জেলাভিত্তিক চাকরি, বেতন এবং আবেদনের সরাসরি লিংক।">\n  <link rel="canonical" href="__SITE__/">\n  <meta name="robots" content="index, follow">\n  <meta property="og:type" content="website">\n  <meta property="og:title" content="ChakriDak.com | বাংলাদেশের সরকারি ও বেসরকারি চাকরির খবর">\n  <meta property="og:description" content="প্রতিদিনের সরকারি ও বেসরকারি চাকরির বিজ্ঞপ্তি, বিভাগ ও জেলাভিত্তিক ফিল্টার এবং আবেদনের লিংক।">\n  <meta property="og:url" content="__SITE__/">\n  <meta property="og:site_name" content="ChakriDak.com">\n  <meta name="twitter:card" content="summary_large_image">\n  <meta name="twitter:title" content="ChakriDak.com | বাংলাদেশের সরকারি ও বেসরকারি চাকরির খবর">\n  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@500;600&display=swap">\n  <style>\n    :root {\n      --bg: #f4f2ec;\n      --bg-2: #eae5d9;\n      --glass: rgba(255, 255, 255, 0.78);\n      --glass-strong: rgba(255, 255, 255, 0.92);\n      --surface: #ffffff;\n      --surface-2: #f1eee7;\n      --ink: #090c12;\n      --muted: #566070;\n      --line: rgba(9, 12, 18, 0.08);\n      --line-strong: rgba(9, 12, 18, 0.16);\n      --brand: #ff4518;\n      --brand-2: #ff8a3d;\n      --brand-soft: rgba(255, 69, 24, 0.11);\n      --emerald: #0e8a5e;\n      --emerald-soft: rgba(14, 138, 94, 0.12);\n      --cobalt: #2563eb;\n      --cobalt-soft: rgba(37, 99, 235, 0.11);\n      --violet: #7c3aed;\n      --violet-soft: rgba(124, 58, 237, 0.12);\n      --amber: #d97706;\n      --amber-soft: rgba(217, 119, 6, 0.12);\n      --hero-bg: #070a10;\n      --hero-fg: #f8f7f4;\n      --shadow-sm: 0 10px 30px -18px rgba(9, 12, 18, 0.16);\n      --shadow-lg: 0 36px 90px -28px rgba(9, 12, 18, 0.28);\n      --r: 22px;\n      color-scheme: light;\n    }\n    :root[data-theme="dark"] {\n      --bg: #04060a;\n      --bg-2: #0a0e17;\n      --glass: rgba(12, 16, 26, 0.78);\n      --glass-strong: rgba(14, 19, 32, 0.92);\n      --surface: #0c111b;\n      --surface-2: #141c2c;\n      --ink: #f4f6fa;\n      --muted: #8f9cb5;\n      --line: rgba(255, 255, 255, 0.08);\n      --line-strong: rgba(255, 255, 255, 0.16);\n      --brand: #ff6238;\n      --brand-2: #ff9c59;\n      --brand-soft: rgba(255, 98, 56, 0.17);\n      --emerald: #34d399;\n      --emerald-soft: rgba(52, 211, 153, 0.14);\n      --cobalt: #60a5fa;\n      --cobalt-soft: rgba(96, 165, 250, 0.14);\n      --violet: #a78bfa;\n      --violet-soft: rgba(167, 139, 250, 0.15);\n      --amber: #fbbf24;\n      --amber-soft: rgba(251, 191, 36, 0.14);\n      --hero-bg: #090e18;\n      --hero-fg: #f4f6fa;\n      --shadow-sm: 0 12px 32px -20px rgba(0, 0, 0, 0.72);\n      --shadow-lg: 0 40px 100px -28px rgba(0, 0, 0, 0.9);\n      color-scheme: dark;\n    }\n    * { box-sizing: border-box; }\n    html { scroll-behavior: smooth; max-width: 100%; overflow-x: clip; }\n    body {\n      margin: 0; max-width: 100%; min-height: 100dvh; color: var(--ink);\n      font-family: "Hind Siliguri", system-ui, sans-serif; line-height: 1.55;\n      background-color: var(--bg); overflow-x: clip;\n      padding: 0 max(12px, env(safe-area-inset-left)) 110px max(12px, env(safe-area-inset-right));\n    }\n    .aurora { position: fixed; inset: 0; z-index: -1; pointer-events: none; overflow: hidden; }\n    .aurora span { position: absolute; border-radius: 50%; filter: blur(105px); opacity: 0.44; animation: drift 22s ease-in-out infinite alternate; }\n    .aurora span:nth-child(1) { width: 46vw; height: 46vw; top: -18vw; right: -8vw; background: var(--brand-soft); }\n    .aurora span:nth-child(2) { width: 38vw; height: 38vw; bottom: -14vw; left: -10vw; background: var(--cobalt-soft); animation-delay: -7s; }\n    .aurora span:nth-child(3) { width: 32vw; height: 32vw; top: 38vh; left: 30vw; background: var(--violet-soft); opacity: 0.25; animation-delay: -13s; }\n    @keyframes drift { from { transform: translate3d(0,0,0) scale(1); } to { transform: translate3d(3vw,-2vh,0) scale(1.08); } }\n    .wrap { width: 100%; max-width: 1290px; margin: 0 auto; }\n    .mono { font-family: "JetBrains Mono", ui-monospace, monospace; font-variant-numeric: tabular-nums; }\n    .num-font { font-family: "Plus Jakarta Sans", "Hind Siliguri", sans-serif; }\n    button, input, select, textarea, a { font: inherit; color: inherit; }\n    :focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; }\n\n    .nav { position: sticky; top: max(8px, env(safe-area-inset-top)); z-index: 40; padding-block: 10px; }\n    .nav-shell {\n      display: flex; align-items: center; gap: 8px; min-width: 0;\n      padding: 7px 8px 7px 12px; border-radius: 999px;\n      background: var(--glass); border: 1px solid var(--line);\n      backdrop-filter: blur(26px) saturate(1.7); -webkit-backdrop-filter: blur(26px) saturate(1.7);\n      box-shadow: var(--shadow-sm);\n    }\n    .brand-link { display: inline-flex; align-items: center; gap: 8px; text-decoration: none; min-width: 0; cursor: pointer; }\n    .logo {\n      width: 34px; height: 34px; border-radius: 10px; flex: none;\n      display: grid; place-items: center; font-weight: 800; font-size: 17px; color: #fff;\n      background: linear-gradient(135deg, var(--brand), var(--brand-2));\n      box-shadow: 0 8px 20px -8px var(--brand);\n    }\n    .brand-name { font-weight: 700; font-size: 16.5px; letter-spacing: -0.02em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n    .beta-tag {\n      font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;\n      background: var(--emerald-soft); color: var(--emerald); white-space: nowrap; flex: none;\n    }\n    .cmd-trigger {\n      margin-left: auto; display: inline-flex; align-items: center; gap: 8px; min-width: 0;\n      padding: 7px 12px; border-radius: 999px;\n      background: var(--surface); border: 1px solid var(--line);\n      color: var(--muted); font-size: 13px; cursor: pointer;\n      transition: border-color .2s ease, color .2s ease;\n    }\n    .cmd-trigger:hover { border-color: var(--brand); color: var(--ink); }\n    .kbd { font-family: "JetBrains Mono", monospace; font-size: 11px; padding: 2px 6px; border-radius: 6px; background: var(--surface-2); border: 1px solid var(--line); }\n    .icon-btn {\n      position: relative; width: 34px; height: 34px; border-radius: 50%; flex: none;\n      border: 1px solid var(--line); background: var(--surface);\n      display: grid; place-items: center; cursor: pointer; font-size: 14px;\n      transition: transform .2s ease, border-color .2s ease;\n    }\n    .icon-btn:hover { transform: translateY(-1px); border-color: var(--brand); }\n    .notif-dot { position: absolute; top: 6px; right: 7px; width: 7px; height: 7px; border-radius: 50%; background: var(--brand); box-shadow: 0 0 0 2px var(--surface); }\n\n    .ticker-wrap {\n      position: relative; overflow: hidden; border-radius: 999px; border: 1px solid var(--line);\n      background: var(--glass); backdrop-filter: blur(12px);\n      padding: 7px 12px; margin-bottom: 12px; display: flex; align-items: center; gap: 10px; font-size: 13px;\n    }\n    .ticker-label {\n      position: relative; z-index: 2; flex: none; font-weight: 700; font-size: 11px; color: var(--brand);\n      padding: 2px 9px; border-radius: 999px; background: var(--surface); box-shadow: 6px 0 12px var(--surface);\n    }\n    .ticker-mask { flex: 1; min-width: 0; overflow: hidden; }\n    .ticker-track { display: flex; width: max-content; gap: 28px; white-space: nowrap; animation: marquee 32s linear infinite; }\n    .ticker-wrap:hover .ticker-track { animation-play-state: paused; }\n    @keyframes marquee { from { transform: translateX(0); } to { transform: translateX(-50%); } }\n\n    .hero { display: grid; grid-template-columns: minmax(0, 1.66fr) minmax(0, 1fr); gap: 16px; }\n    .hero-main {\n      position: relative; overflow: hidden; border-radius: calc(var(--r) + 6px);\n      padding: clamp(24px, 4vw, 46px);\n      background: radial-gradient(44rem 30rem at 96% -8%, rgba(255,69,24,0.38), transparent 62%), radial-gradient(32rem 22rem at -6% 106%, rgba(124,58,237,0.25), transparent 68%), var(--hero-bg);\n      color: var(--hero-fg); box-shadow: var(--shadow-lg);\n      display: flex; flex-direction: column; justify-content: space-between; gap: 20px;\n    }\n    .hero-grid-bg {\n      position: absolute; inset: 0; pointer-events: none;\n      background-image: linear-gradient(rgba(255,255,255,0.038) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.038) 1px, transparent 1px);\n      background-size: 36px 36px; mask-image: radial-gradient(circle at 74% 22%, black, transparent 74%);\n    }\n    .hero-main > * { position: relative; z-index: 1; }\n    .live-badge {\n      display: inline-flex; align-items: center; gap: 8px; width: fit-content;\n      padding: 6px 13px; border-radius: 999px; font-size: 13px;\n      background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14);\n    }\n    .pulse { width: 8px; height: 8px; border-radius: 50%; background: #34d399; box-shadow: 0 0 0 4px rgba(52,211,153,0.24); animation: pulse 2s ease-in-out infinite; }\n    @keyframes pulse { 50% { box-shadow: 0 0 0 9px transparent; } }\n    h1 { margin: 14px 0 10px; font-size: clamp(30px, 4.7vw, 54px); line-height: 1.08; letter-spacing: -0.025em; font-weight: 700; text-wrap: balance; }\n    h1 em { font-style: normal; background: linear-gradient(92deg, #ff8f6b 0%, #ffd28a 52%, #a78bfa 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }\n    .hero-sub { margin: 0; max-width: 54ch; opacity: 0.84; font-size: 15px; }\n    .search-bar {\n      display: flex; align-items: center; gap: 8px; padding: 6px 6px 6px 14px; border-radius: 999px;\n      background: var(--surface); color: var(--ink); border: 1px solid rgba(255,255,255,0.22);\n      box-shadow: 0 22px 50px -20px rgba(0,0,0,0.65);\n    }\n    .search-bar input { flex: 1; min-width: 0; border: 0; background: transparent; padding: 10px 0; font-size: 15px; outline: none; }\n    .btn {\n      border: 0; border-radius: 999px; padding: 10px 18px; cursor: pointer; font-weight: 600; font-size: 14px; text-decoration: none;\n      display: inline-flex; align-items: center; justify-content: center; gap: 6px;\n      transition: transform .18s ease, box-shadow .18s ease, background .18s ease; white-space: nowrap;\n    }\n    .btn:active { transform: scale(0.97); }\n    .btn.primary { background: linear-gradient(135deg, var(--brand), var(--brand-2)); color: #fff; box-shadow: 0 12px 24px -10px var(--brand); }\n    .btn.violet { background: linear-gradient(135deg, var(--violet), #9f67ff); color: #fff; box-shadow: 0 12px 24px -10px var(--violet); }\n    .btn.ghost { background: transparent; border: 1px solid var(--line); color: var(--ink); }\n    .btn.ghost:hover { border-color: var(--brand); }\n    .intents { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-top: 12px; }\n    .intent-chip {\n      border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.06); color: rgba(255,255,255,0.92);\n      padding: 7px 6px; border-radius: 16px; font-size: 12px; line-height: 1.35; text-align: center; cursor: pointer; transition: background .2s ease, border-color .2s ease;\n    }\n    .intent-chip:hover { background: rgba(255,255,255,0.16); border-color: var(--brand-2); }\n    .hero-side { display: grid; gap: 16px; grid-template-rows: 1.05fr 0.95fr; }\n    .bento { border-radius: var(--r); padding: 20px 22px; background: var(--surface); border: 1px solid var(--line); box-shadow: var(--shadow-sm); display: flex; flex-direction: column; justify-content: space-between; gap: 10px; }\n    .bento-top { display: flex; justify-content: space-between; align-items: center; font-size: 13px; color: var(--muted); }\n    .big-stat { font-size: clamp(34px, 3.6vw, 46px); font-weight: 800; line-height: 1; letter-spacing: -0.03em; }\n    .big-stat small { font-family: "Hind Siliguri", sans-serif; font-size: 15px; font-weight: 600; color: var(--muted); margin-left: 4px; }\n    .split-bars { display: grid; gap: 7px; }\n    .sbar { display: grid; grid-template-columns: 74px 1fr 34px; align-items: center; gap: 8px; font-size: 12.5px; color: var(--muted); }\n    .sbar-track { height: 7px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }\n    .sbar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }\n    .sbar-fill.gov { background: linear-gradient(90deg, var(--emerald), #34d399); }\n    .sbar-fill.int { background: linear-gradient(90deg, var(--cobalt), #60a5fa); }\n    .profile-pill-row { display: flex; flex-wrap: wrap; gap: 6px; }\n    .skill-chip { font-size: 12px; padding: 3px 9px; border-radius: 999px; background: var(--violet-soft); color: var(--violet); font-weight: 600; }\n    .note { margin: 12px 4px 0; font-size: 12.5px; color: var(--muted); }\n\n    .dock {\n      margin-top: 16px; padding: 12px 14px; border-radius: var(--r);\n      background: var(--glass); border: 1px solid var(--line); backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);\n      box-shadow: var(--shadow-sm); display: flex; flex-wrap: wrap; align-items: center; gap: 10px;\n    }\n    .seg { display: inline-flex; flex-wrap: wrap; padding: 3px; border-radius: 999px; background: var(--surface-2); border: 1px solid var(--line); }\n    .seg button { border: 0; background: transparent; padding: 7px 13px; border-radius: 999px; cursor: pointer; font-size: 13.5px; color: var(--muted); font-weight: 500; }\n    .seg button[aria-pressed="true"] { background: var(--ink); color: var(--bg); }\n    .select { appearance: none; padding: 8px 26px 8px 13px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); font-size: 13.5px; cursor: pointer; }\n    .result-count { margin-left: auto; font-size: 13px; color: var(--muted); padding-inline: 6px; }\n\n    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 16px; padding-block: 18px 40px; }\n    .card {\n      position: relative; overflow: hidden; display: flex; flex-direction: column; gap: 12px;\n      padding: 20px; border-radius: var(--r); background: var(--surface); border: 1px solid var(--line);\n      box-shadow: var(--shadow-sm); cursor: pointer; transition: transform .22s ease, border-color .22s ease, box-shadow .22s ease;\n    }\n    .card:hover { transform: translateY(-3px); border-color: color-mix(in srgb, var(--brand) 48%, var(--line)); box-shadow: var(--shadow-lg); }\n    .card-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; }\n    .avatar { width: 44px; height: 44px; border-radius: 14px; display: grid; place-items: center; font-weight: 800; font-size: 18px; background: var(--surface-2); border: 1px solid var(--line); }\n    .match-pill { font-size: 11.5px; font-weight: 700; padding: 4px 10px; border-radius: 999px; background: var(--emerald-soft); color: var(--emerald); }\n    .match-pill.mid { background: var(--amber-soft); color: var(--amber); }\n    .cmp-btn, .save-btn { width: 34px; height: 34px; border-radius: 50%; border: 1px solid var(--line); background: transparent; cursor: pointer; font-size: 14px; color: var(--muted); display: grid; place-items: center; }\n    .save-btn[aria-pressed="true"] { background: var(--brand-soft); border-color: transparent; color: var(--brand); }\n    .cmp-btn[aria-pressed="true"] { background: var(--violet-soft); border-color: transparent; color: var(--violet); }\n    .card h3 { margin: 0; font-size: 18.5px; line-height: 1.32; }\n    .org { font-size: 13.5px; color: var(--muted); margin-top: 2px; }\n    .salary-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px; }\n    .deadline-line { font-size: 14px; color: var(--ink); }\n    .salary-sub { font-size: 12.5px; color: var(--muted); }\n    .salary { font-size: 20px; font-weight: 700; letter-spacing: -0.01em; }\n    .salary small { font-family: "Hind Siliguri", sans-serif; font-size: 12.5px; color: var(--muted); font-weight: 500; }\n    .sal-meter { width: 70px; height: 6px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }\n    .sal-meter i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }\n    .tags { display: flex; flex-wrap: wrap; gap: 6px; }\n    .tag { font-size: 12px; padding: 3px 10px; border-radius: 999px; background: var(--surface-2); color: var(--muted); border: 1px solid var(--line); }\n    .tag.gov { background: var(--emerald-soft); color: var(--emerald); border-color: transparent; font-weight: 600; }\n    .tag.hot { background: var(--brand-soft); color: var(--brand); border-color: transparent; font-weight: 600; }\n    .tag.int { background: var(--cobalt-soft); color: var(--cobalt); border-color: transparent; font-weight: 600; }\n    .card-foot { margin-top: auto; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 13px; color: var(--muted); }\n    .badge { font-family: "JetBrains Mono", monospace; font-size: 11.5px; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: var(--surface-2); }\n    .badge.soon { background: var(--brand-soft); color: var(--brand); }\n    .badge.past { opacity: 0.5; }\n    .stage-pill { font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: var(--emerald-soft); color: var(--emerald); }\n\n    .timeline { display: grid; gap: 20px; padding-block: 18px 40px; }\n    .t-group { display: grid; gap: 10px; }\n    .t-head { display: flex; align-items: center; gap: 10px; font-size: 15px; font-weight: 700; }\n    .t-head span { font-size: 12px; padding: 2px 9px; border-radius: 999px; background: var(--surface-2); color: var(--muted); }\n    .t-row { display: grid; grid-template-columns: 115px 1fr auto; align-items: center; gap: 16px; padding: 16px 20px; border-radius: 18px; background: var(--surface); border: 1px solid var(--line); cursor: pointer; }\n    .t-row:hover { border-color: var(--brand); }\n\n    .insights { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; padding-block: 18px 40px; }\n    .chart-card { background: var(--surface); border: 1px solid var(--line); border-radius: var(--r); padding: 24px; box-shadow: var(--shadow-sm); display: grid; gap: 14px; }\n    .chart-card h3 { margin: 0; font-size: 18px; }\n    .h-bar { display: grid; grid-template-columns: 110px 1fr 78px; align-items: center; gap: 10px; font-size: 13.5px; }\n    .h-track { height: 10px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }\n    .h-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }\n\n    .board { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; padding-block: 18px 40px; align-items: start; }\n    .col { background: var(--surface); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; display: grid; gap: 10px; box-shadow: var(--shadow-sm); }\n    .col-head { display: flex; justify-content: space-between; align-items: center; padding: 4px 6px; font-weight: 700; font-size: 14px; }\n    .col-head b { font-family: "JetBrains Mono", monospace; font-size: 12px; padding: 2px 8px; border-radius: 999px; background: var(--surface-2); }\n    .mini { border: 1px solid var(--line); background: var(--bg); border-radius: 16px; padding: 13px; display: grid; gap: 6px; }\n    .mini-actions { display: flex; flex-wrap: wrap; gap: 6px; }\n    .mini-btn { border: 1px solid var(--line); background: var(--surface); border-radius: 999px; padding: 3px 10px; font-size: 12px; cursor: pointer; }\n    .mini-btn:hover { border-color: var(--brand); color: var(--brand); }\n    .empty { grid-column: 1 / -1; text-align: center; padding: 56px 20px; border-radius: var(--r); border: 1px dashed var(--line-strong); background: var(--surface); color: var(--muted); }\n\n    .compare-tray { position: fixed; left: 50%; bottom: 20px; transform: translateX(-50%) translateY(150%); z-index: 45; display: flex; align-items: center; gap: 12px; padding: 10px 14px 10px 18px; border-radius: 999px; background: var(--hero-bg); color: var(--hero-fg); border: 1px solid rgba(255,255,255,0.14); box-shadow: var(--shadow-lg); transition: transform .3s ease; }\n    .compare-tray.show { transform: translateX(-50%) translateY(0); }\n\n    dialog { border: 1px solid var(--line); padding: 0; border-radius: 26px; background: var(--surface); color: var(--ink); width: min(680px, calc(100vw - 24px)); max-height: 88dvh; box-shadow: var(--shadow-lg); }\n    dialog::backdrop { background: rgba(5, 7, 12, 0.68); backdrop-filter: blur(8px); }\n    .sheet { padding: 24px; display: grid; gap: 15px; }\n    .sheet h2 { margin: 0; font-size: 22px; line-height: 1.25; }\n    .sheet p { margin: 0; color: var(--muted); }\n    .kv { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }\n    .kv div { padding: 12px 14px; border-radius: 16px; background: var(--surface-2); font-size: 12.5px; color: var(--muted); }\n    .kv b { display: block; color: var(--ink); font-size: 15px; margin-top: 2px; }\n    .req { margin: 0; padding: 0; list-style: none; display: grid; gap: 8px; }\n    .req li { padding: 10px 14px; border-radius: 12px; background: var(--surface-2); font-size: 14px; }\n    .rem-box { padding: 14px; border-radius: 18px; background: var(--surface-2); display: grid; gap: 10px; }\n    .note-area, .cover-area { width: 100%; min-height: 76px; resize: vertical; border-radius: 14px; border: 1px solid var(--line-strong); background: var(--bg); padding: 10px 12px; outline: none; }\n    .cover-area { min-height: 180px; line-height: 1.6; }\n    .actions { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }\n    .skill-check { display: flex; flex-wrap: wrap; gap: 6px; }\n    .sc-ok { background: var(--emerald-soft); color: var(--emerald); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }\n    .sc-miss { background: var(--amber-soft); color: var(--amber); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }\n    .cmp-table { width: 100%; border-collapse: collapse; font-size: 14px; }\n    .cmp-table th, .cmp-table td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--line); }\n    .cmp-table th { color: var(--muted); font-weight: 600; width: 110px; }\n    .cmd-list { display: grid; gap: 6px; max-height: 320px; overflow-y: auto; }\n    .cmd-item { width: 100%; text-align: left; border: 1px solid transparent; background: var(--surface-2); border-radius: 12px; padding: 10px 14px; cursor: pointer; display: flex; justify-content: space-between; align-items: center; }\n    .cmd-item:hover { border-color: var(--brand); }\n    .profile-grid { display: flex; flex-wrap: wrap; gap: 8px; }\n    .p-chip { border: 1px solid var(--line-strong); background: var(--surface-2); padding: 6px 13px; border-radius: 999px; cursor: pointer; font-size: 13px; }\n    .p-chip[aria-pressed="true"] { background: var(--violet-soft); color: var(--violet); border-color: var(--violet); font-weight: 600; }\n    @media print { body * { visibility: hidden; } #cvPreview, #cvPreview * { visibility: visible; } #cvPreview { position: absolute; left: 0; top: 0; width: 100%; } }\n    footer { padding: 20px 0 28px; text-align: center; color: var(--muted); font-size: 13px; border-top: 1px solid var(--line); }\n\n    @media (max-width: 980px) { .board { grid-template-columns: repeat(2, minmax(0, 1fr)); } .insights { grid-template-columns: 1fr; } }\n    @media (max-width: 860px) { .hero { grid-template-columns: 1fr; } .hero-side { grid-template-rows: auto; grid-template-columns: 1fr 1fr; } .t-row { grid-template-columns: 1fr auto; } }\n    @media (max-width: 580px) {\n      .hero-side, .board, .kv, .grid { grid-template-columns: 1fr; }\n      .brand-name { font-size: 15px; }\n      .beta-tag, .cmd-trigger .label-text, .cmd-trigger .kbd { display: none; }\n      .cmd-trigger { padding: 7px 10px; gap: 0; }\n      .icon-btn { width: 32px; height: 32px; font-size: 13px; }\n      .search-bar { border-radius: 22px; padding: 6px 10px; }\n      .search-bar .btn { padding: 9px 14px; font-size: 13px; }\n      .result-count { width: 100%; margin-left: 0; }\n      .t-row { grid-template-columns: 1fr; gap: 8px; }\n    }\n    @media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }\n\n    /* ---- হালকা পারফরম্যান্স (ল্যাগ কমাতে) ---- */\n    * { -webkit-tap-highlight-color: transparent; }\n    .aurora { display: none; }\n    .pulse { animation: none; }\n    .nav-shell, .dock, .bento, .hero-main, .ticker-wrap, .compare-tray, dialog { backdrop-filter: none; -webkit-backdrop-filter: none; }\n    .card:hover { transform: none; }\n    .card { transition: border-color .15s ease; }\n    .more-wrap { display: flex; justify-content: center; padding: 8px 0 40px; }\n    .more-btn { border: 1px solid var(--line-strong); background: var(--surface); padding: 10px 22px; border-radius: 999px; cursor: pointer; font-size: 14px; font-weight: 600; }\n  [data-tag]{cursor:pointer}[data-tag]:hover{text-decoration:underline}\n    .org-none { display: none; }\n    .card { content-visibility: auto; contain-intrinsic-size: auto 340px; }\n    @media (max-width: 860px) { .aurora { display: none; } *, *::before, *::after { backdrop-filter: none !important; -webkit-backdrop-filter: none !important; } .nav-shell, .ticker-wrap { background: var(--surface); } }\n  </style>\n</head>\n<body id="top">\n  <div class="aurora" aria-hidden="true"><span></span><span></span><span></span></div>\n\n  <header class="nav wrap">\n    <div class="nav-shell">\n      <a class="brand-link" href="/" id="homeLink" aria-label="ChakriDak.com হোম"><span class="logo" aria-hidden="true">ক</span><span class="brand-name">ChakriDak.com</span></a>\n      <span class="beta-tag">লাইভ ফিড</span>\n      <button class="cmd-trigger" id="cmdBtn" type="button" aria-label="দ্রুত খুঁজুন">\n        <span>⌕</span>\n        <span class="label-text">দ্রুত খুঁজুন বা অ্যাকশন...</span>\n        <span class="kbd">Ctrl+K</span>\n      </button>\n      <button class="icon-btn" id="profileBtn" type="button" aria-label="স্কিল প্রোফাইল" title="স্কিল প্রোফাইল">✦</button>\n      <button class="icon-btn" id="notifBtn" type="button" aria-label="নোটিফিকেশন" title="সর্বশেষ আপডেট">🔔<span class="notif-dot"></span></button>\n      <button class="icon-btn" id="themeBtn" type="button" aria-label="থিম বদলান" title="লাইট/ডার্ক থিম">◐</button>\n    </div>\n  </header>\n\n  <main class="wrap">\n    <div class="ticker-wrap" aria-label="সর্বশেষ আপডেট">\n      <span class="ticker-label">LIVE</span>\n      <div class="ticker-mask"><div class="ticker-track" id="tickerTrack"></div></div>\n    </div>\n\n    <section class="hero">\n      <div class="hero-main">\n        <div class="hero-grid-bg" aria-hidden="true"></div>\n        <div>\n          <div class="live-badge"><span class="pulse" aria-hidden="true"></span> সরকারি ও বেসরকারি চাকরির বিজ্ঞপ্তি</div>\n          <h1>বাংলাদেশের <em>সবচেয়ে নির্ভরযোগ্য</em><br>চাকরির পোর্টাল</h1>\n          <p class="hero-sub">বিভাগ ও জেলাভিত্তিক ফিল্টার, বেতন ও শেষ তারিখের তথ্য, এক ক্লিকে বাংলা/ইংরেজি কভার লেটার খসড়া এবং ব্যক্তিগত আবেদন ট্র্যাকার।</p>\n        </div>\n        <div>\n          <form class="search-bar" id="searchForm">\n            <span aria-hidden="true">⌕</span>\n            <input id="q" type="search" placeholder="পদবি, প্রতিষ্ঠান, বিভাগ বা জেলা লিখুন..." autocomplete="off" aria-label="চাকরি খুঁজুন">\n            <button class="btn primary" type="submit">খুঁজুন</button>\n          </form>\n          <div class="intents" aria-label="দ্রুত ফিল্টার">\n            <button class="intent-chip" type="button" data-intent="gov">★ সরকারি চাকরি</button>\n            <button class="intent-chip" type="button" data-intent="remote">⚡ রিমোট ও টেক</button>\n            <button class="intent-chip" type="button" data-intent="private">▣ বেসরকারি</button>\n            <button class="intent-chip" type="button" data-intent="high">৳ ৫০ হাজার+ বেতন</button>\n            <button class="intent-chip" type="button" data-intent="intern">◎ ইন্টার্নশিপ</button>\n            <a class="intent-chip" href="/cv/" style="text-decoration:none">📄 সিভি বানান</a>\n          </div>\n        </div>\n      </div>\n      <div class="hero-side">\n        <div class="bento">\n          <div class="bento-top"><span>সক্রিয় বিজ্ঞপ্তি</span><span class="mono" style="color:var(--brand)">আপডেট: __UPD__</span></div>\n          <div class="big-stat num-font" id="sTotal">__COUNT__<small>টি</small></div>\n          <div class="split-bars" id="splitBars"></div>\n        </div>\n        <div class="bento">\n          <div class="bento-top"><span>আপনার স্কিল প্রোফাইল</span><button class="mini-btn" type="button" id="editSkillQuick">এডিট করুন</button></div>\n          <div class="profile-pill-row" id="activeSkillsPreview"></div>\n        </div>\n      </div>\n    </section>\n\n    <p class="note">* যেকোনো চাকরির বিস্তারিত খুলে <strong>«কভার লেটার তৈরি করুন»</strong> বাটনে ক্লিক করে তাৎক্ষণিক আবেদনের খসড়া তৈরি ও কপি করতে পারবেন।</p>\n\n    <section class="dock" aria-label="কন্ট্রোল ডক">\n      <div class="seg" id="viewSeg" role="group" aria-label="ভিউ মোড">\n        <button type="button" data-view="grid" aria-pressed="true">বোর্ড</button>\n        <button type="button" data-view="timeline" aria-pressed="false">টাইমলাইন</button>\n        <button type="button" data-view="insights" aria-pressed="false">অ্যানালিটিক্স</button>\n        <button type="button" data-view="tracker" aria-pressed="false">ট্র্যাকার</button>\n      </div>\n      <div class="seg" id="typeSeg" role="group" aria-label="চাকরির ধরন"></div>\n      <select class="select" id="catSelect" aria-label="ক্যাটাগরি"></select>\n      <select class="select" id="divSelect" aria-label="বিভাগ"></select>\n      <select class="select" id="districtSelect" aria-label="জেলা"></select>\n      <select class="select" id="sortSelect" autocomplete="off" aria-label="সাজান">\n        <option value="default" selected>সাধারণ ক্রম</option>\n        <option value="due">শেষ তারিখ (নিকটতম)</option>\n        <option value="match">ম্যাচ স্কোর (সেরা আগে)</option>\n        <option value="salary">বেতন (বেশি থেকে কম)</option>\n      </select>\n      <span class="result-count mono" id="count"></span>\n    </section>\n\n    <section id="main" aria-live="polite"><noscript>__LIST__</noscript></section>\n  </main>\n\n  <div class="compare-tray" id="cmpTray" role="region" aria-label="তুলনা ট্রে">\n    <span id="cmpText" style="font-size:13.5px">০টি নির্বাচিত</span>\n    <button class="btn primary" type="button" id="openCmpBtn" style="padding:7px 14px;font-size:13px">তুলনা করুন</button>\n    <button class="btn ghost" type="button" id="clearCmpBtn" style="padding:7px 12px;font-size:12px;color:#fff;border-color:rgba(255,255,255,0.2)">মুছুন</button>\n  </div>\n\n  <footer>© 2026 ChakriDak.com. All rights reserved.</footer>\n\n  <dialog id="dlg"><div class="sheet" id="sheetBody"></div></dialog>\n  <dialog id="coverDlg"><div class="sheet" id="coverBody"></div></dialog>\n  <dialog id="cmpDlg"><div class="sheet" id="cmpBody"></div></dialog>\n  <dialog id="profileDlg"><div class="sheet" id="profileBody"></div></dialog>\n  <dialog id="notifDlg"><div class="sheet" id="notifBody"></div></dialog>\n  <dialog id="cvDlg"><div class="sheet" id="cvBody"></div></dialog>\n  <dialog id="cmdDlg">\n    <div class="sheet">\n      <div style="display:flex;justify-content:space-between;align-items:center">\n        <strong style="font-size:15px">দ্রুত খুঁজুন</strong>\n        <button class="btn ghost" type="button" id="closeCmd" style="padding:4px 10px;font-size:12px">ESC</button>\n      </div>\n      <input id="cmdInput" type="search" placeholder="চাকরি খুঁজুন বা অ্যাকশন লিখুন..." style="width:100%;padding:12px 14px;border-radius:14px;border:1px solid var(--line-strong);background:var(--bg);outline:none">\n      <div class="cmd-list" id="cmdList"></div>\n    </div>\n  </dialog>\n\n  <script>\n    const TODAY = new Date();\n    const ALL_SKILLS = ["মুদ্রাক্ষরিক", "পাওয়ার পয়েন্ট", "JavaScript", "Excel", "SQL", "রিমোট", "স্নাতক", "স্নাতকোত্তর", "বিএড", "হিসাববিজ্ঞান", "সোশ্যাল মিডিয়া", "সিভিল", "ডিপ্লোমা", "এসএসসি", "প্রশিক্ষণ", "৩+ বছর"];\n    const JOBS = __JOBS_JSON__;\n    const TYPES = ["সব", "সরকারি", "বেসরকারি", "ইন্টার্নশিপ"];\n    const CATEGORIES = ["সব ক্যাটাগরি", ...new Set(JOBS.map(j => j.cat))];\n    const DIVISIONS = ["সব বিভাগ", ...new Set(JOBS.map(j => j.division))];\n    const DISTRICTS = ["সব জেলা", ...new Set(JOBS.map(j => j.district))];\n    const STAGES = [\n      { key: "saved", label: "সেভ করা" },\n      { key: "applied", label: "আবেদন করেছি" },\n      { key: "interview", label: "সাক্ষাৎকার" },\n      { key: "result", label: "ফলাফল" }\n    ];\n    const BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"];\n    const state = { view: "grid", type: "সব", cat: "সব ক্যাটাগরি", div: "সব বিভাগ", district: "সব জেলা", sort: "default", q: "", minSal: 0, limit: 40 };\n    function resetLimit() { state.limit = 40; }\n    let compareIds = []; let track = {}; let notes = {}; let userSkills = [];\n    try { track = JSON.parse(localStorage.getItem("job-track") || "{}"); } catch {}\n    try { notes = JSON.parse(localStorage.getItem("job-notes") || "{}"); } catch {}\n    try { const s = JSON.parse(localStorage.getItem("job-skills")); if (Array.isArray(s)) userSkills = s; } catch {}\n    const persistTrack = () => { try { localStorage.setItem("job-track", JSON.stringify(track)); } catch {} };\n    const persistSkills = () => { try { localStorage.setItem("job-skills", JSON.stringify(userSkills)); } catch {} };\n    const bn = s => String(s).replace(/\\d/g, d => "০১২৩৪৫৬৭৮৯"[d]);\n    const esc = s => String(s).replace(/[&<>"\']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", \'"\': "&quot;", "\'": "&#39;" }[c]));\n    const stageOf = id => track[id] || null;\n    const dueLabel = iso => {\n      if (!iso) return "শেষ তারিখ উল্লেখ নেই";\n      const [y, m, d] = iso.split("-").map(Number);\n      return `${bn(d)} ${BN_MONTHS[m - 1]} ${bn(y)}`;\n    };\n    const postedLabel = iso => iso ? dueLabel(iso) : "উল্লেখ নেই";\n    const daysLeft = iso => {\n      if (!iso) return null;\n      const [y, m, d] = iso.split("-").map(Number);\n      const due = new Date(y, m - 1, d);\n      const today = new Date(TODAY.getFullYear(), TODAY.getMonth(), TODAY.getDate());\n      return Math.round((due - today) / 86400000);\n    };\n    const countdown = n => n === null ? { text: "তারিখ নেই", cls: "" } : n < 0 ? { text: "শেষ", cls: "past" } : n === 0 ? { text: "আজই শেষ", cls: "soon" } : { text: `${bn(n)} দিন বাকি`, cls: n <= 10 ? "soon" : "" };\n    const typeClass = t => t === "সরকারি" ? "gov" : t === "ইন্টার্নশিপ" ? "int" : "hot";\n    function computeMatch(job) {\n      if (!userSkills.length) return 0;\n      const text = [job.title, job.cat, job.desc, ...(job.req || []), ...(job.tags || [])].join(" ").toLowerCase();\n      return Math.round(userSkills.filter(s => text.includes(s.toLowerCase())).length / userSkills.length * 100);\n    }\n    function calLink(j, daysBefore) {\n      const [y, m, d] = j.due.split("-").map(Number);\n      const dt = new Date(Date.UTC(y, m - 1, d));\n      dt.setUTCDate(dt.getUTCDate() - daysBefore);\n      const ymd = dt.toISOString().slice(0, 10).replace(/-/g, "");\n      return `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${encodeURIComponent(`আবেদনের শেষ ${bn(daysBefore)} দিন বাকি: ${j.title}`)}&dates=${ymd}T090000/${ymd}T093000&details=${encodeURIComponent(`${j.org}। শেষ তারিখ: ${dueLabel(j.due)}`)}&ctz=Asia/Dhaka`;\n    }\n    function renderTicker() {\n      const items = JOBS.slice(0, 5).map(j => `<span><strong>${esc(j.title)}</strong> (${esc(j.division)} • ${esc(j.district)}) — শেষ: ${esc(dueLabel(j.due))}</span>`).join("<span>•</span>");\n      document.getElementById("tickerTrack").innerHTML = `${items}<span>•</span>${items}`;\n      const t = document.getElementById("tickerTrack");\n      const go = () => { t.style.animationDuration = (t.scrollWidth / 2 / 45) + "s"; };\n      go(); document.fonts?.ready.then(go);\n    }\n    function filteredJobs() {\n      const q = state.q.trim().toLowerCase();\n      const list = JOBS.filter(j =>\n        (state.type === "সব" || j.type === state.type) &&\n        (state.cat === "সব ক্যাটাগরি" || j.cat === state.cat) &&\n        (state.div === "সব বিভাগ" || j.division === state.div) &&\n        (state.district === "সব জেলা" || j.district === state.district) &&\n        (j.salaryMax >= state.minSal) &&\n        (!q || [j.title, j.org, j.cat, j.division, j.district, ...j.tags].join(" ").toLowerCase().includes(q))\n      );\n      if (state.sort === "salary") return [...list].sort((a, b) => b.salaryMax - a.salaryMax);\n      if (state.sort === "match" || (state.sort === "default" && userSkills.length)) return [...list].sort((a, b) => computeMatch(b) - computeMatch(a));\n      if (state.sort === "default") return list;\n      return [...list].sort((a, b) => (a.due || "9999-99-99").localeCompare(b.due || "9999-99-99"));\n    }\n    function renderStats() {\n      const total = JOBS.length || 1;\n      const gov = JOBS.filter(j => j.type === "সরকারি").length;\n      const pvt = JOBS.filter(j => j.type === "বেসরকারি").length;\n      const intern = JOBS.filter(j => j.type === "ইন্টার্নশিপ").length;\n      document.getElementById("sTotal").innerHTML = `${bn(JOBS.length)}<small>টি</small>`;\n      document.getElementById("splitBars").innerHTML = `\n        <div class="sbar"><span>সরকারি</span><div class="sbar-track"><div class="sbar-fill gov" style="width:${(gov/total)*100}%"></div></div><b class="mono">${bn(gov)}</b></div>\n        <div class="sbar"><span>বেসরকারি</span><div class="sbar-track"><div class="sbar-fill" style="width:${(pvt/total)*100}%"></div></div><b class="mono">${bn(pvt)}</b></div>\n        <div class="sbar"><span>ইন্টার্নশিপ</span><div class="sbar-track"><div class="sbar-fill int" style="width:${(intern/total)*100}%"></div></div><b class="mono">${bn(intern)}</b></div>`;\n      document.getElementById("activeSkillsPreview").innerHTML = userSkills.slice(0, 4).map(s => `<span class="skill-chip">${esc(s)}</span>`).join("") + (userSkills.length > 4 ? `<span class="skill-chip">+${bn(userSkills.length - 4)}</span>` : (!userSkills.length ? `<span style="font-size:12.5px;color:var(--muted)">আপনার দক্ষতা যোগ করুন</span>` : ""));\n    }\n    function renderDock() {\n      document.querySelectorAll("[data-view]").forEach(b => { if (b.closest("#viewSeg")) b.setAttribute("aria-pressed", String(b.dataset.view === state.view)); });\n      document.getElementById("typeSeg").innerHTML = TYPES.map(v => `<button type="button" data-type="${esc(v)}" aria-pressed="${state.type === v}">${esc(v)}</button>`).join("");\n      document.getElementById("catSelect").innerHTML = CATEGORIES.map(c => `<option ${c === state.cat ? "selected" : ""}>${esc(c)}</option>`).join("");\n      document.getElementById("divSelect").innerHTML = DIVISIONS.map(d => `<option ${d === state.div ? "selected" : ""}>${esc(d)}</option>`).join("");\n      document.getElementById("districtSelect").innerHTML = DISTRICTS.map(d => `<option ${d === state.district ? "selected" : ""}>${esc(d)}</option>`).join("");\n      document.getElementById("sortSelect").value = state.sort;\n    }\n    function updateCompareTray() {\n      document.getElementById("cmpText").textContent = `${bn(compareIds.length)}টি চাকরি তুলনায়`;\n      document.getElementById("cmpTray").classList.toggle("show", compareIds.length > 0);\n    }\n    function cardHTML(j) {\n      const c = countdown(daysLeft(j.due));\n      const st = stageOf(j.id);\n      const stage = st ? STAGES.find(s => s.key === st) : null;\n      const isCmp = compareIds.includes(j.id);\n      const match = computeMatch(j);\n      const pct = Math.min(100, Math.round((j.salaryMax / 95) * 100));\n      const locLabel = j.district === j.division ? j.district : `${j.division} • ${j.district}`;\n      return `\n        <article class="card" data-id="${j.id}" tabindex="0" role="button" aria-label="${esc(j.title)} বিস্তারিত">\n          <div class="card-top">\n            <div class="avatar" aria-hidden="true">${esc(j.logo)}</div>\n            <div style="display:flex;align-items:center;gap:6px">\n              <span class="match-pill mono ${match < 75 ? \'mid\' : \'\'}">${bn(match)}% ম্যাচ</span>\n              <button class="cmp-btn" type="button" data-cmp="${j.id}" aria-pressed="${isCmp}" title="তুলনায় যোগ করুন">⇄</button>\n              <button class="save-btn" type="button" data-save="${j.id}" aria-pressed="${!!st}" aria-label="সেভ করুন">${st ? "★" : "☆"}</button>\n            </div>\n          </div>\n          <div><h3><a href="/job/${j.id}/" style="color:inherit;text-decoration:none" onclick="event.stopPropagation()">${esc(j.title)}</a></h3><div class="org${j.org === "প্রতিষ্ঠানের নাম উল্লেখ নেই" ? " org-none" : ""}"${j.org && j.org !== "প্রতিষ্ঠানের নাম উল্লেখ নেই" ? ` data-tag="${esc(j.org)}" data-kind="q" role="link" title="এই প্রতিষ্ঠানের সব চাকরি দেখুন"` : ""}>${esc(j.org)}</div></div>\n          <div class="salary-row">\n            <div class="deadline-line">শুরু: <strong>${postedLabel(j.posted)}</strong></div>\n            <div class="deadline-line">বেতন: <strong>${j.salaryMax > 0 ? `৳${bn(j.salary)} ${esc(j.unit || "মাসিক")}` : esc(j.salary)}</strong></div>\n            \n          </div>\n          <div class="tags">\n            <span class="tag ${typeClass(j.type)}" data-tag="${esc(j.type)}" data-kind="type" role="link">${esc(j.type)}</span>\n            <span class="tag" data-tag="${esc(j.cat)}" data-kind="cat" role="link">${esc(j.cat)}</span>\n            <span class="tag" data-tag="${esc(j.district)}" data-kind="district" role="link">${esc(locLabel)}</span>\n            ${j.tags.map(t => `<span class="tag" data-tag="${esc(t)}" data-kind="q" role="link">${esc(t)}</span>`).join("")}\n          </div>\n          <div class="card-foot">\n            ${stage ? `<span class="stage-pill">${esc(stage.label)}</span> <span>শুরু: <strong>${postedLabel(j.posted)}</strong><br>শেষ তারিখ: <strong style="${(daysLeft(j.due) !== null && daysLeft(j.due) >= 0 && daysLeft(j.due) <= 4) ? \'color:#dc2626\' : \'\'}">${dueLabel(j.due)}</strong></span>` : `<span>শুরু: <strong>${postedLabel(j.posted)}</strong><br>শেষ তারিখ: <strong style="${(daysLeft(j.due) !== null && daysLeft(j.due) >= 0 && daysLeft(j.due) <= 4) ? \'color:#dc2626\' : \'\'}">${dueLabel(j.due)}</strong></span>`}\n            <span class="badge ${c.cls}">${c.text}</span>\n          </div>\n        </article>`;\n    }\n    function renderInsights() {\n      const catStats = CATEGORIES.slice(1).map(cat => {\n        const items = JOBS.filter(j => j.cat === cat);\n        const paid = items.filter(j => j.salaryMax > 0);\n        const avg = paid.length ? Math.round(paid.reduce((a, b) => a + b.salaryMax, 0) / paid.length) : 0;\n        return { label: cat, avg, paid: paid.length };\n      }).sort((a, b) => b.avg - a.avg);\n      const divStats = DIVISIONS.slice(1).map(d => ({ label: d, count: JOBS.filter(j => j.division === d).length })).sort((a, b) => b.count - a.count);\n      const maxDiv = Math.max(1, ...divStats.map(s => s.count));\n      return `\n        <div class="insights">\n          <div class="chart-card"><h3>ক্যাটাগরি অনুযায়ী গড় সর্বোচ্চ বেতন</h3>${catStats.map(s => `<div class="h-bar"><span>${esc(s.label)}</span><div class="h-track"><div class="h-fill" style="width:${Math.round((s.avg / 90) * 100)}%"></div></div><strong class="mono" style="text-align:right">${s.paid ? `৳${bn(s.avg)}k` : "উল্লেখ নেই"}</strong></div>`).join("")}</div>\n          <div class="chart-card"><h3>বিভাগভিত্তিক চাকরির সংখ্যা</h3>${divStats.map(s => `<div class="h-bar"><span>${esc(s.label)}</span><div class="h-track"><div class="h-fill" style="width:${Math.round((s.count / maxDiv) * 100)}%;background:linear-gradient(90deg,var(--emerald),#34d399)"></div></div><strong class="mono" style="text-align:right">${bn(s.count)}টি</strong></div>`).join("")}</div>\n        </div>`;\n    }\n    function renderMain() {\n      const main = document.getElementById("main");\n      const countEl = document.getElementById("count");\n      if (state.view === "insights") { countEl.textContent = "মার্কেট ওভারভিউ"; main.innerHTML = renderInsights(); return; }\n      if (state.view === "tracker") {\n        const tracked = JOBS.filter(j => stageOf(j.id));\n        countEl.textContent = `${bn(tracked.length)}টি ট্র্যাক হচ্ছে`;\n        const exportBar = `<div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn ghost" type="button" id="exportBtn">↓ ডেটা ব্যাকআপ (JSON)</button></div>`;\n        if (!tracked.length) { main.innerHTML = `<div class="empty" style="margin-top:16px"><p>এখনো কোনো চাকরি ট্র্যাকারে যোগ করেননি। যেকোনো কার্ডের ☆ বাটনে ক্লিক করুন।</p><button class="btn primary" type="button" data-view="grid">চাকরি দেখুন</button></div>`; return; }\n        main.innerHTML = exportBar + `<div class="board">${STAGES.map((s, idx) => {\n          const items = tracked.filter(j => stageOf(j.id) === s.key);\n          const next = STAGES[idx + 1];\n          return `<div class="col"><div class="col-head">${esc(s.label)} <b>${bn(items.length)}</b></div>${items.length ? items.map(j => `<div class="mini"><strong>${esc(j.title)}</strong><span style="font-size:12.5px;color:var(--muted)">${esc(j.org)} • ${dueLabel(j.due)}</span><div class="mini-actions">${next ? `<button class="mini-btn" type="button" data-move="${j.id}" data-to="${next.key}">→ ${esc(next.label)}</button>` : ""}<button class="mini-btn" type="button" data-open="${j.id}">বিস্তারিত</button></div></div>`).join("") : `<div style="font-size:13px;color:var(--muted);padding:8px">খালি</div>`}</div>`;\n        }).join("")}</div>`;\n        const eb = document.getElementById("exportBtn"); if (eb) eb.onclick = exportData;\n        return;\n      }\n      const list = filteredJobs();\n      countEl.textContent = `${bn(list.length)}টি চাকরি`;\n      if (!list.length) { main.innerHTML = `<div class="grid"><div class="empty"><p>এই ফিল্টারে কোনো চাকরি মেলেনি।</p><button class="btn ghost" type="button" id="resetBtn">সব ফিল্টার রিসেট</button></div></div>`; document.getElementById("resetBtn").onclick = resetAll; return; }\n      if (state.view === "timeline") {\n        const soon = list.filter(j => j.due && daysLeft(j.due) <= 12);\n        const later = list.filter(j => !j.due || daysLeft(j.due) > 12);\n        const groupHTML = (title, items) => items.length ? `<div class="t-group"><div class="t-head">${title} <span class="mono">${bn(items.length)}</span></div>${items.map(j => { const c = countdown(daysLeft(j.due)); const match = computeMatch(j); return `<div class="t-row" data-id="${j.id}"><span class="badge ${c.cls}">${c.text}</span><div><strong>${esc(j.title)}</strong><div style="font-size:13px;color:var(--muted)">${esc(j.org)} • ${esc(j.division)} • ${esc(j.district)} • ${j.salaryMax > 0 ? `৳${bn(j.salary)} ${esc(j.unit)}` : "আলোচনা সাপেক্ষে"}</div></div><span class="match-pill mono ${match < 75 ? \'mid\' : \'\'}">${bn(match)}% ম্যাচ</span></div>`; }).join("")}</div>` : "";\n        main.innerHTML = `<div class="timeline">${groupHTML("দ্রুত শেষ হচ্ছে (১২ দিনের মধ্যে)", soon)}${groupHTML("পরবর্তী সময়সীমা", later)}</div>`;\n        return;\n      }\n      const shown = list.slice(0, state.limit);\n      main.innerHTML = `<div class="grid">${shown.map(cardHTML).join("")}</div>` +\n        (list.length > shown.length\n          ? `<div class="more-wrap"><button class="more-btn" type="button" id="moreBtn">আরও দেখুন (${bn(list.length - shown.length)}টি বাকি)</button></div>`\n          : "");\n      const mb = document.getElementById("moreBtn");\n      if (mb) mb.onclick = () => { state.limit += 40; renderMain(); };\n    }\n    function render() { renderStats(); renderDock(); renderMain(); updateCompareTray(); }\n    function exportData() {\n      const blob = new Blob([JSON.stringify({ track, notes, userSkills, exportedAt: new Date().toISOString() }, null, 2)], { type: "application/json" });\n      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "chakridak-career-backup.json"; a.click(); toast("ব্যাকআপ ফাইল ডাউনলোড হয়েছে");\n    }\n    function resetAll() {\n      Object.assign(state, { view: "grid", type: "সব", cat: "সব ক্যাটাগরি", div: "সব বিভাগ", district: "সব জেলা", sort: "default", q: "", minSal: 0, limit: 40 });\n      document.getElementById("q").value = ""; render();\n    }\n    const coverDlg = document.getElementById("coverDlg");\n    function openCoverLetter(j) {\n      const bnDraft = `বিষয়: ${j.title} পদে চাকরির জন্য আবেদন।\\n\\nমহোদয়,\\n${j.org}-এ প্রকাশিত «${j.title}» পদের বিজ্ঞপ্তি দেখে আমি অত্যন্ত আগ্রহী। আমার দক্ষতা ও অভিজ্ঞতা (${userSkills.join(", ") || "প্রাসঙ্গিক দক্ষতা"}) এই পদের চাহিদার সাথে সামঞ্জস্যপূর্ণ।\\n\\nবিনীত নিবেদক,\\n[আপনার নাম]\\nফোন: [আপনার মোবাইল নম্বর]`;\n      const enDraft = `Subject: Application for ${j.title} at ${j.org}\\n\\nDear Hiring Manager,\\nI am interested in applying for the ${j.title} position at ${j.org}. With my skills in ${userSkills.join(", ") || "relevant areas"}, I am confident I can contribute effectively.\\n\\nSincerely,\\n[Your Name]\\nPhone: [Your Phone Number]`;\n      document.getElementById("coverBody").innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><h2>কভার লেটার খসড়া</h2><button class="btn ghost" type="button" id="closeCover">বন্ধ</button></div><p>${esc(j.title)} — ${esc(j.org)}</p><div class="seg"><button type="button" id="clBn" aria-pressed="true">বাংলা</button><button type="button" id="clEn" aria-pressed="false">English</button></div><textarea class="cover-area" id="coverText">${esc(bnDraft)}</textarea><div class="actions"><button class="btn primary" type="button" id="copyCover">কপি করুন</button></div>`;\n      const txt = document.getElementById("coverText");\n      document.getElementById("clBn").onclick = e => { txt.value = bnDraft; e.target.setAttribute("aria-pressed", "true"); document.getElementById("clEn").setAttribute("aria-pressed", "false"); };\n      document.getElementById("clEn").onclick = e => { txt.value = enDraft; e.target.setAttribute("aria-pressed", "true"); document.getElementById("clBn").setAttribute("aria-pressed", "false"); };\n      document.getElementById("copyCover").onclick = () => { navigator.clipboard?.writeText(txt.value); toast("কভার লেটার কপি হয়েছে"); };\n      document.getElementById("closeCover").onclick = () => coverDlg.close(); coverDlg.showModal();\n    }\n    const dlg = document.getElementById("dlg");\n    function openJob(id) {\n      const j = JOBS.find(x => x.id === Number(id)); if (!j) return;\n      const c = countdown(daysLeft(j.due)); const match = computeMatch(j);\n      const skillGapHTML = j.tags.map(t => userSkills.includes(t) ? `<span class="sc-ok">✓ ${esc(t)}</span>` : `<span class="sc-miss">+ ${esc(t)}</span>`).join("");\n      document.getElementById("sheetBody").innerHTML = `<div style="display:flex;align-items:center;gap:12px"><div class="avatar" style="background:linear-gradient(135deg,var(--brand),var(--brand-2));color:#fff;border:0">${esc(j.logo)}</div><div style="flex:1"><h2>${esc(j.title)}</h2><p>${esc(j.org)}</p></div><span class="match-pill mono ${match < 75 ? \'mid\' : \'\'}">${bn(match)}% ম্যাচ</span></div><div class="kv"><div>বেতন<b>${j.salaryMax > 0 ? `৳${bn(j.salary)} ${esc(j.unit)}` : "আলোচনা সাপেক্ষে"}</b></div><div>অবস্থান<b>${esc(j.division)} • ${esc(j.district)}</b></div><div>ধরন ও ক্যাটাগরি<b>${esc(j.type)} • ${esc(j.cat)}</b></div><div>শেষ তারিখ<b>${dueLabel(j.due)} <span class="badge ${c.cls}">${c.text}</span></b></div></div>${skillGapHTML ? `<div><div style="font-size:12.5px;color:var(--muted);margin-bottom:6px">স্কিল ম্যাচ</div><div class="skill-check">${skillGapHTML}</div></div>` : ""}<p>${esc(j.desc || "বিস্তারিত তথ্য ও যোগ্যতা জানতে মূল বিজ্ঞপ্তি দেখুন।")}</p><ul class="req">${j.req.map(r => `<li>${esc(r)}</li>`).join("")}</ul><div class="rem-box"><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn violet" type="button" id="genCoverBtn">✦ কভার লেটার</button>${j.due ? `<a class="btn ghost" href="${calLink(j, 7)}" target="_blank" rel="noopener">৭ দিন আগে</a><a class="btn ghost" href="${calLink(j, 1)}" target="_blank" rel="noopener">১ দিন আগে</a>` : ""}<button class="btn ghost" type="button" id="copyBtn">কপি</button></div></div><div class="actions"><button class="btn ghost" type="button" id="closeDlg">বন্ধ</button><button class="btn primary" type="button" id="applyBtn">আবেদন করুন</button></div>`;\n      document.getElementById("genCoverBtn").onclick = () => openCoverLetter(j);\n      document.getElementById("closeDlg").onclick = () => dlg.close();\n      document.getElementById("copyBtn").onclick = () => { navigator.clipboard?.writeText(`${j.title} — ${j.org} (শেষ: ${dueLabel(j.due)})`); toast("বিজ্ঞপ্তির তথ্য কপি হয়েছে"); };\n      document.getElementById("applyBtn").onclick = () => { if (/^https?:\\/\\//i.test(j.url || "")) window.open(j.url, "_blank", "noopener"); else toast("আবেদনের লিংক পাওয়া যায়নি"); };\n      if (!dlg.open) dlg.showModal();\n    }\n    const profileDlg = document.getElementById("profileDlg");\n    function openProfile() {\n      document.getElementById("profileBody").innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><h2>আপনার স্কিল প্রোফাইল</h2><button class="btn ghost" type="button" id="closeProfile">বন্ধ</button></div><p>দক্ষতা নির্বাচন করুন — চাকরির ম্যাচ স্কোর আপডেট হবে।</p><div class="profile-grid">${ALL_SKILLS.map(s => `<button class="p-chip" type="button" data-skill="${esc(s)}" aria-pressed="${userSkills.includes(s)}">${esc(s)}</button>`).join("")}</div><div class="actions"><button class="btn primary" type="button" id="saveProfile">সেভ করুন</button></div>`;\n      document.querySelectorAll("[data-skill]").forEach(btn => { btn.onclick = () => { const sk = btn.dataset.skill; userSkills = userSkills.includes(sk) ? userSkills.filter(x => x !== sk) : [...userSkills, sk]; btn.setAttribute("aria-pressed", String(userSkills.includes(sk))); }; });\n      document.getElementById("closeProfile").onclick = () => profileDlg.close();\n      document.getElementById("saveProfile").onclick = () => { persistSkills(); profileDlg.close(); render(); toast("প্রোফাইল আপডেট হয়েছে"); };\n      profileDlg.showModal();\n    }\n    function openCv() {\n  const cvDlg = document.getElementById("cvDlg");\n  const b = document.getElementById("cvBody");\n  const inp = (id, label, ph) => `<label style="display:grid;gap:4px;font-size:13px;color:var(--muted)">${label}<input class="cv-in" id="${id}" placeholder="${ph}" style="padding:10px 12px;border-radius:12px;border:1px solid var(--line-strong);background:var(--bg);color:var(--ink)"></label>`;\n  const area = (id, label, ph) => `<label style="display:grid;gap:4px;font-size:13px;color:var(--muted)">${label}<textarea class="cv-in" id="${id}" rows="2" placeholder="${ph}" style="padding:10px 12px;border-radius:12px;border:1px solid var(--line-strong);background:var(--bg);color:var(--ink)"></textarea></label>`;\n  b.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><h2>সিভি বানান</h2><button class="btn ghost" type="button" id="closeCv">বন্ধ</button></div><p>তথ্য লিখুন, নিচে সিভি দেখা যাবে।</p><div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px">${inp("cvName","নাম","আপনার নাম")}${inp("cvPhone","মোবাইল","০১XXXXXXXXX")}${inp("cvEmail","ইমেইল","you@example.com")}${inp("cvAddr","ঠিকানা","জেলা, বিভাগ")}</div>${area("cvEdu","শিক্ষাগত যোগ্যতা","যেমন: স্নাতক, ঢাকা বিশ্ববিদ্যালয়, ২০২৩")}${area("cvExp","কাজের অভিজ্ঞতা","যেমন: অফিস সহায়ক, ABC লিমিটেড, ২০২৪ থেকে বর্তমান")}${inp("cvSkills","দক্ষতা (কমা দিয়ে লিখুন)","যেমন: Excel, মুদ্রাক্ষরিক")}<div id="cvPreview" style="padding:18px;border-radius:16px;background:#fff;color:#111;font-size:14px;line-height:1.7;display:grid;gap:6px"></div><div class="actions"><button class="btn primary" type="button" id="printCv">প্রিন্ট / PDF</button></div>`;\n  const val = id => (document.getElementById(id)?.value || "").trim();\n  const sec = (t, v) => v ? `<div style="margin-top:8px"><strong style="font-size:15px;border-bottom:1px solid #ddd;display:block">${t}</strong><div style="white-space:pre-line">${esc(v)}</div></div>` : "";\n  const render = () => {\n    const name = val("cvName") || "আপনার নাম";\n    const contact = esc([val("cvPhone"), val("cvEmail"), val("cvAddr")].filter(Boolean).join(" • "));\n    const skills = val("cvSkills").split(",").map(s => s.trim()).filter(Boolean).join(", ");\n    document.getElementById("cvPreview").innerHTML = `<div style="font-size:22px;font-weight:800">${esc(name)}</div><div style="color:#555;font-size:13px">${contact}</div>${sec("শিক্ষা", val("cvEdu"))}${sec("অভিজ্ঞতা", val("cvExp"))}${sec("দক্ষতা", skills)}`;\n  };\n  b.querySelectorAll(".cv-in").forEach(el => el.addEventListener("input", render));\n  document.getElementById("closeCv").onclick = () => cvDlg.close();\n  document.getElementById("printCv").onclick = () => window.print();\n  render();\n  cvDlg.showModal();\n}\n    const notifDlg = document.getElementById("notifDlg");\n    function openNotifs() {\n      const soon = JOBS.filter(j => { const d = daysLeft(j.due); return d !== null && d >= 0 && d <= 12; }).sort((a, b) => a.due.localeCompare(b.due));\n      document.getElementById("notifBody").innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><h2>জরুরি নোটিফিকেশন</h2><button class="btn ghost" type="button" id="closeNotif">বন্ধ</button></div><ul class="req">${soon.length ? soon.map(j => `<li style="cursor:pointer" data-nopen="${j.id}"><strong>${esc(j.title)}</strong> — ${esc(j.org)}<br><span style="font-size:12.5px;color:var(--brand)">শেষ হতে বাকি: ${bn(daysLeft(j.due))} দিন</span></li>`).join("") : `<li>সামনে ১২ দিনের মধ্যে শেষ হওয়ার মতো কোনো বিজ্ঞপ্তি নেই।</li>`}</ul>`;\n      document.getElementById("closeNotif").onclick = () => notifDlg.close();\n      document.querySelectorAll("[data-nopen]").forEach(el => { el.onclick = () => { notifDlg.close(); openJob(el.dataset.nopen); }; });\n      notifDlg.showModal();\n    }\n    const cmpDlg = document.getElementById("cmpDlg");\n    document.getElementById("openCmpBtn").onclick = () => {\n      const items = JOBS.filter(j => compareIds.includes(j.id));\n      document.getElementById("cmpBody").innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><h2>পাশাপাশি তুলনা</h2><button class="btn ghost" type="button" id="closeCmp">বন্ধ</button></div><div style="overflow-x:auto"><table class="cmp-table"><tr><th>পদবি</th>${items.map(j => `<td><strong>${esc(j.title)}</strong></td>`).join("")}</tr><tr><th>প্রতিষ্ঠান</th>${items.map(j => `<td>${esc(j.org)}</td>`).join("")}</tr><tr><th>বিভাগ / জেলা</th>${items.map(j => `<td>${esc(j.division)} • ${esc(j.district)}</td>`).join("")}</tr><tr><th>বেতন</th>${items.map(j => `<td><strong>${j.salaryMax > 0 ? `৳${bn(j.salary)} ${esc(j.unit)}` : "আলোচনা সাপেক্ষে"}</strong></td>`).join("")}</tr><tr><th>শেষ তারিখ</th>${items.map(j => `<td>${dueLabel(j.due)}</td>`).join("")}</tr></table></div>`;\n      document.getElementById("closeCmp").onclick = () => cmpDlg.close(); cmpDlg.showModal();\n    };\n    document.getElementById("clearCmpBtn").onclick = () => { compareIds = []; render(); };\n    const cmdDlg = document.getElementById("cmdDlg");\n    function renderCmd(filter = "") {\n      const f = filter.trim().toLowerCase();\n      const actions = [\n        { label: "আমার স্কিল প্রোফাইল এডিট করুন", meta: "প্রোফাইল", run: () => { cmdDlg.close(); openProfile(); } },\n        { label: "আমার ট্র্যাকার খুলুন", meta: "ভিউ", run: () => { state.view = "tracker"; render(); cmdDlg.close(); } },\n        { label: "অ্যানালিটিক্স দেখুন", meta: "ভিউ", run: () => { state.view = "insights"; render(); cmdDlg.close(); } },\n        { label: "থিম বদলান (লাইট/ডার্ক)", meta: "থিম", run: () => { toggleTheme(); cmdDlg.close(); } },\n        ...JOBS.slice(0, 60).map(j => ({ label: `${j.title} — ${j.org}`, meta: j.district, run: () => { cmdDlg.close(); openJob(j.id); } }))\n      ];\n      const matches = actions.filter(a => !f || a.label.toLowerCase().includes(f) || a.meta.toLowerCase().includes(f));\n      const listEl = document.getElementById("cmdList");\n      listEl.innerHTML = matches.map((m, i) => `<button class="cmd-item" type="button" data-cmd="${i}"><span>${esc(m.label)}</span><span class="kbd">${esc(m.meta)}</span></button>`).join("");\n      listEl.querySelectorAll("[data-cmd]").forEach(btn => { btn.onclick = () => matches[Number(btn.dataset.cmd)].run(); });\n    }\n    function openCmd() { document.getElementById("cmdInput").value = ""; renderCmd(); cmdDlg.showModal(); document.getElementById("cmdInput").focus(); }\n    function toggleTheme() { const root = document.documentElement; const isDark = root.dataset.theme === "dark" || (!root.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches); root.dataset.theme = isDark ? "light" : "dark"; }\n    function toast(msg) {\n      let t = document.getElementById("toast");\n      if (!t) { t = document.createElement("div"); t.id = "toast"; t.setAttribute("role", "status"); t.style.cssText = "position:fixed;left:50%;bottom:74px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 18px;border-radius:999px;font-size:14px;z-index:60;pointer-events:none;transition:opacity .25s ease"; document.body.appendChild(t); }\n      t.textContent = msg; t.style.opacity = "1"; clearTimeout(t._t); t._t = setTimeout(() => { t.style.opacity = "0"; }, 2200);\n    }\n    document.addEventListener("click", e => {\n      const vBtn = e.target.closest("[data-view]"); if (vBtn) { state.view = vBtn.dataset.view; resetLimit(); return render(); }\n      const tBtn = e.target.closest("[data-type]"); if (tBtn) { state.type = tBtn.dataset.type; state.minSal = 0; resetLimit(); return render(); }\n      const intent = e.target.closest("[data-intent]");\n      if (intent) {\n        const k = intent.dataset.intent; state.q = ""; document.getElementById("q").value = ""; state.minSal = 0; state.type = "সব"; state.cat = "সব ক্যাটাগরি";\n        if (k === "gov") state.type = "সরকারি"; if (k === "remote") { state.q = "রিমোট"; document.getElementById("q").value = "রিমোট"; } if (k === "high") state.minSal = 50; if (k === "intern") state.type = "ইন্টার্নশিপ"; if (k === "private") state.type = "বেসরকারি"; if (k === "cv") { openCv(); return; }\n        state.view = "grid"; resetLimit(); render(); return document.querySelector(".dock").scrollIntoView({ behavior: "smooth" });\n      }\n      const cmpBtn = e.target.closest("[data-cmp]"); if (cmpBtn) { e.stopPropagation(); const id = Number(cmpBtn.dataset.cmp); compareIds = compareIds.includes(id) ? compareIds.filter(x => x !== id) : (compareIds.length < 3 ? [...compareIds, id] : compareIds); return render(); }\n      const saveBtn = e.target.closest("[data-save]"); if (saveBtn) { e.stopPropagation(); const id = Number(saveBtn.dataset.save); if (track[id]) delete track[id]; else track[id] = "saved"; persistTrack(); return render(); }\n      const moveBtn = e.target.closest("[data-move]"); if (moveBtn) { e.stopPropagation(); track[Number(moveBtn.dataset.move)] = moveBtn.dataset.to; persistTrack(); toast("ধাপ আপডেট হয়েছে"); return render(); }\n      const openBtn = e.target.closest("[data-open]"); if (openBtn) return openJob(openBtn.dataset.open);\n      const card = e.target.closest(".card, .t-row"); if (card) openJob(card.dataset.id);\n    });\n    document.addEventListener("keydown", e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openCmd(); } });\n    const homeLink = document.getElementById("homeLink"); if (homeLink) homeLink.addEventListener("click", e => { e.preventDefault(); location.assign("/"); }); document.getElementById("cmdBtn").onclick = openCmd; document.getElementById("closeCmd").onclick = () => cmdDlg.close();\n    document.getElementById("cmdInput").addEventListener("input", e => renderCmd(e.target.value));\n    document.getElementById("profileBtn").onclick = openProfile; document.getElementById("editSkillQuick").onclick = openProfile;\n    document.getElementById("notifBtn").onclick = openNotifs; document.getElementById("themeBtn").onclick = toggleTheme;\n    document.getElementById("searchForm").addEventListener("submit", e => { e.preventDefault(); document.querySelector(".dock").scrollIntoView({ behavior: "smooth" }); });\n    document.getElementById("q").addEventListener("input", e => { state.q = e.target.value; resetLimit(); renderMain(); });\n    document.getElementById("catSelect").addEventListener("change", e => { state.cat = e.target.value; resetLimit(); renderMain(); });\n    document.getElementById("divSelect").addEventListener("change", e => { state.div = e.target.value; resetLimit(); renderMain(); });\n    document.getElementById("districtSelect").addEventListener("change", e => { state.district = e.target.value; resetLimit(); renderMain(); });\n    document.getElementById("sortSelect").addEventListener("change", e => { state.sort = e.target.value; resetLimit(); renderMain(); });\n    function applyTag(kind, val) { resetLimit(); state.q = ""; state.type = "সব"; state.cat = "সব ক্যাটাগরি"; state.district = "সব জেলা"; state.minSal = 0; if (kind === "type") { state.type = val; } else if (kind === "cat") { state.cat = val; } else if (kind === "district") { state.district = val; } else { state.q = val; } document.getElementById("q").value = state.q; render(); document.getElementById("main").scrollIntoView({ behavior: "smooth", block: "start" }); }\n    document.getElementById("main").addEventListener("click", e => { const t = e.target.closest("[data-tag]"); if (!t) return; e.preventDefault(); e.stopImmediatePropagation(); applyTag(t.dataset.kind || "q", t.dataset.tag); }, true);\n    try { const qp = new URLSearchParams(location.search).get("q"); if (qp) { state.q = qp; document.getElementById("q").value = qp; } } catch (err) {}\n    renderTicker(); render();\n  </script>\n</body>\n</html>\n'

body = "".join(sections) if sections else '<p class="empty">এখনো কোনো বিজ্ঞপ্তি নেই। কিছুক্ষণ পর আবার দেখুন।</p>'
html = (
    PAGE.replace("__JOBS_JSON__", career_jobs_json)
    .replace("__SITE__", SITE)
    .replace("__CONTACT__", CONTACT)
    .replace("__TODAY__", bn(today_count))
    .replace("__COUNT__", bn(len(jobs)))
    .replace("__UPD__", escape(upd))
    .replace("__CHIPS__", chips)
    .replace("__DISTRICTS__", "".join(f"<option>{d}</option>" for d in DISTRICTS))
    .replace("__LIST__", "".join(f'<p><a href="{escape(x["url"])}">{escape(x["title"])}</a></p>' for x in career_jobs[:150]))
)
_write_atomic("index.html", html)


def write_sitemap(extra_urls=None):
    lastmod = (updated or NOW).strftime("%Y-%m-%d")
    site_host = urlsplit(SITE).netloc.lower()
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', f"<url><loc>{escape(SITE + '/')}</loc><lastmod>{lastmod}</lastmod></url>"]
    seen = {SITE.rstrip("/") + "/"}
    if isinstance(extra_urls, (list, tuple, set)):
        for u in extra_urls:
            raw = str(u).strip()
            if not raw: continue
            loc = SITE.rstrip("/") + raw if (raw.startswith("/") and not raw.startswith("//")) else (raw if raw.lower().startswith(("http://", "https://")) else "")
            if not loc: continue
            parsed = urlsplit(loc)
            if parsed.scheme not in ("http", "https") or parsed.netloc.lower() != site_host or loc in seen: continue
            seen.add(loc)
            lines.append(f"<url><loc>{escape(loc)}</loc><lastmod>{lastmod}</lastmod></url>")
    lines.append("</urlset>")
    _write_atomic("sitemap.xml", "\n".join(lines) + "\n")

write_sitemap(["/cv/"])
_write_atomic("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
print(f"index.html, sitemap.xml ও robots.txt তৈরি ({len(jobs)}টি জব)")

try:
    with open("extra_pages.py", encoding="utf-8") as _f:
        _src = _f.read()
    exec(compile(_src, "extra_pages.py", "exec"), globals())
    _extra = globals().get("EXTRA_URLS")
    if _extra:
        try:
            write_sitemap(["/cv/", *_extra])
            print(f"sitemap.xml extended with {len(_extra)} extra URL(s)")
        except Exception as e:
            print("sitemap extend ব্যর্থ:", e)
except FileNotFoundError:
    print("extra_pages.py পাওয়া যায়নি, শুধু হোমপেজ তৈরি হয়েছে")
except Exception as e:
    import traceback
    traceback.print_exc()
    print("extra_pages ব্যর্থ:", e)


# ---------- প্রতিটি চাকরির আলাদা পেজ: /job/<id>/ ----------
def write_job_pages():
    import shutil
    from html import escape as esc
    if not career_jobs:
        return
    shutil.rmtree("job", ignore_errors=True)   # পুরোনো ও মেয়াদ শেষ পেজ সরানো
    today = NOW.strftime("%Y-%m-%d")
    urls = []
    for j in career_jobs:
        if j["due"] and j["due"] < today:
            continue
        link = f"{SITE}/job/{j['id']}/"
        org = "" if j["org"] == NO_EMPLOYER else j["org"]
        due = bn("-".join(reversed(j["due"].split("-")))) if j["due"] else ""
        rows = [("প্রতিষ্ঠান", org), ("ধরন", j["type"]), ("ক্যাটাগরি", j["cat"]),
                ("জেলা", j["district"]), ("বেতন", j["salary"]), ("আবেদনের শেষ তারিখ", due)]
        facts = "".join(f"<p><b>{k}:</b> {esc(str(v))}</p>" for k, v in rows if v)
        more = f"<p>{esc(j['desc'])}</p>" if j["desc"] else ""
        if j["req"]:
            more += "<ul>" + "".join(f"<li>{esc(r)}</li>" for r in j["req"]) + "</ul>"
        source = (f'<p><a class="btn" href="{esc(j["url"])}" rel="nofollow noopener" target="_blank">মূল বিজ্ঞপ্তি দেখুন</a></p>'
                  if j["url"].startswith(("http://", "https://")) else "")
        summary = " | ".join(str(v) for v in (j["title"], org, j["district"], due and "শেষ তারিখ " + due) if v)
        page = f"""<!doctype html>
<html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(j['title'])} | ChakriDak.com</title>
<meta name="description" content="{esc(summary)}">
<link rel="canonical" href="{link}">
<style>body{{font-family:system-ui,sans-serif;max-width:640px;margin:auto;padding:16px;line-height:1.7}}.btn{{display:inline-block;background:#e8552d;color:#fff;padding:10px 18px;border-radius:99px;text-decoration:none}}</style>
</head><body><p><a href="/">← ChakriDak.com</a></p>
<h1>{esc(j['title'])}</h1>{facts}{more}{source}
</body></html>"""
        os.makedirs(f"job/{j['id']}", exist_ok=True)
        _write_atomic(f"job/{j['id']}/index.html", page)
        urls.append(link)
    with open("sitemap.xml", encoding="utf-8") as f:
        xml = f.read()
    add = "".join(f"<url><loc>{u}</loc></url>\n" for u in dict.fromkeys(urls))
    _write_atomic("sitemap.xml", xml.replace("</urlset>", add + "</urlset>"))
    print(f"জব পেজ: {len(urls)}টি")


write_job_pages()


# ডিজাইন ও লেখার সংশোধন
import runpy
runpy.run_path("fix_ui.py")


# ---------- লাইভ টিকার: নতুন সরকারি চাকরি (লিংকসহ) ----------
NEW_TICKER = r"""function renderTicker() {
      const t = document.getElementById("tickerTrack");
      const items = JOBS
        .filter(j => j.type === "সরকারি" && (!j.due || daysLeft(j.due) >= 0))
        .slice(0, 10)
        .map(j => `<a href="/job/${j.id}/" style="color:inherit;text-decoration:none">${j.hot ? "🔥 " : ""}<strong>${esc(j.title)}</strong> — ${j.due ? "শেষ: " + esc(dueLabel(j.due)) : "বিস্তারিত দেখুন"}</a>`)
        .join("<span>•</span>");
      if (!items) { t.closest(".ticker-wrap").style.display = "none"; return; }
      t.innerHTML = `${items}<span>•</span>${items}`;
      t.onpointerdown = () => t.style.animationPlayState = "paused";
      t.onpointerup = t.onpointercancel = t.onpointerleave = () => t.style.animationPlayState = "";
      const go = () => { t.style.animationDuration = (t.scrollWidth / 2 / 45) + "s"; };
      go(); document.fonts?.ready.then(go);
    }
    """

with open("index.html", encoding="utf-8") as f:
    _page = f.read()
_page, _n = re.subn(r"function renderTicker\(\)\s*\{.*?(?=function filteredJobs)",
                    lambda m: NEW_TICKER, _page, count=1, flags=re.S)
if _n == 1:
    _write_atomic("index.html", _page)
    print("টিকার আপডেট হয়েছে")
else:
    print("সতর্কতা: টিকার কোড পাওয়া যায়নি, কিছু বদলানো হয়নি")

# ---------- স্কিল বাটনের লেখা ----------
with open("index.html", encoding="utf-8") as f:
    _page = f.read()
_page, _n = re.subn(r'(id="editSkillQuick">)[^<]*(</button>)', r"\1+ স্কিল যোগ করুন\2", _page)
if _n:
    _write_atomic("index.html", _page)
else:
    print("সতর্কতা: স্কিল বাটন পাওয়া যায়নি")

# ---------- দক্ষতা কার্ড: একই কথা একবার ----------
with open("index.html", encoding="utf-8") as f:
    _page = f.read()
_page = _page.replace("আপনার স্কিল প্রোফাইল", "আপনার দক্ষতা")
_page = _page.replace("আমার স্কিল প্রোফাইল এডিট করুন", "আমার দক্ষতা যোগ করুন")
_page = _page.replace(">আপনার দক্ষতা যোগ করুন</span>", ">এখনো কিছু যোগ করা হয়নি</span>")
_page = re.sub(r'(id="editSkillQuick">)[^<]*(</button>)', r"\1+ যোগ করুন\2", _page)
_write_atomic("index.html", _page)

# ---------- বক্সের বাইরে চাপলে বন্ধ ----------
CLOSE_OUTSIDE = """<script>
document.querySelectorAll("dialog:not(#dlg)").forEach(d => {
  const outside = e => { const r = d.getBoundingClientRect(); return e.target === d && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom); };
  let started = false;
  d.addEventListener("pointerdown", e => { started = outside(e); });
  d.addEventListener("click", e => { if (started && outside(e)) d.close(); started = false; });
});
</script>
</body>"""
with open("index.html", encoding="utf-8") as f:
    _page = f.read()
_at = _page.rfind("</body>")
if _at != -1:
    _write_atomic("index.html", _page[:_at] + CLOSE_OUTSIDE + _page[_at + 7:])

# ---------- দক্ষতা কার্ডের ডিজাইন ----------
SKILL_CSS = """<style>
.skill-card{background:linear-gradient(135deg,var(--violet-soft),var(--brand-soft)),var(--surface);border-color:var(--violet-soft);gap:14px}
.skill-card .bento-top>span{display:flex;align-items:center;gap:10px;font-size:17px;font-weight:700;color:var(--ink)}
.skill-card .bento-top>span::before{content:"🎯";display:grid;place-items:center;width:38px;height:38px;border-radius:12px;background:var(--surface);font-size:19px}
.skill-card #editSkillQuick{background:linear-gradient(135deg,var(--violet),#9f67ff);color:#fff;border:0;padding:8px 16px;font-size:13.5px;font-weight:600;white-space:nowrap}
.skill-card .profile-pill-row{padding:10px 12px;border:1px dashed var(--line-strong);border-radius:14px;background:var(--glass)}
</style>
</head>"""
with open("index.html", encoding="utf-8") as f:
    _page = f.read()
_page, _n = re.subn(r'<div class="bento">(?=\s*<div class="bento-top">(?:(?!</div>).)*?id="editSkillQuick")',
                    '<div class="bento skill-card">', _page, count=1, flags=re.S)
if _n:
    _write_atomic("index.html", _page.replace("</head>", SKILL_CSS, 1))
else:
    print("সতর্কতা: দক্ষতা কার্ড পাওয়া যায়নি")
