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

# টাইমজোনহীন (naive) সময় কোন জোনে ধরা হবে। আপনার বট/স্ক্র্যাপার UTC-তে naive সময়
# লিখলে এটি timezone.utc করুন। এখন আগের মতোই BD ধরা হচ্ছে (আচরণ বদলায়নি)।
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

# "কমিশন" ও "কর্তৃপক্ষ" খুব সাধারণ শব্দ ("কমিশন ভিত্তিক সেলস") — তাই সরাসরি না রেখে
# নির্দিষ্ট প্রতিষ্ঠানের নাম রাখা হয়েছে।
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

# বট "private" দিলেও এগুলো থাকলে সরকারি
GOVT_SURE = [
    "মন্ত্রণালয়", "অধিদপ্তর", "অধিদফতর", "পরিদপ্তর", "বিসিএস", "পিএসসি", "কনস্টেবল",
    "জেলা প্রশাসক", "সিভিল সার্জন", "সিটি কর্পোরেশন", "সিটি করপোরেশন", "ডিএসসিসি",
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

# "ব্লাড গ্রুপ", "গ্রুপ-সি" ইত্যাদি বেসরকারি-সংকেত নয়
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


# "সরকারি" শব্দ — কিন্তু "বেসরকারি"-র ভেতরের "সরকারি" নয়
GOVT_WORD = re.compile(r"(?<!বে)সরকারি")

# বেসরকারি হলেও "সরকারি" লেখা থাকতে পারে এমন বাক্যাংশ (যেমন "সরকারি অনুমোদিত")
GOVT_WORD_FALSE = re.compile(r"সরকারি\s*(অনুমোদিত|নিবন্ধিত|স্বীকৃত)")


def kind_of(j, title):
    """সরকারি/বেসরকারি নির্ণয়। অগ্রাধিকার ক্রম:
    1. বট/জেমিনি যদি type দেয় (govt/private) — সেটাই চূড়ান্ত
    2. নিশ্চিত সরকারি নাম (মন্ত্রণালয়, সরকারি ব্যাংক ইত্যাদি)
    3. নিশ্চিত বেসরকারি সংকেত (লিমিটেড, পিএলসি, এনজিও, বেসরকারি)
    4. শিরোনামে আলাদা শব্দ হিসেবে "সরকারি" (সরকারি হাসপাতাল, সরকারি কলেজ)
    5. বিশ্ববিদ্যালয়: পরিচিত প্রাইভেট তালিকায় থাকলে বেসরকারি, নইলে সরকারি
    6. সাধারণ সরকারি কীওয়ার্ড
    7. বটের category == "সরকারি"
    8. কিছুই না মিললে বেসরকারি
    """
    t = str(j.get("type", "")).strip().lower()

    if t == "govt":
        return t

    if t == "private":
        head = f"{title} {j.get('title', '')}"
        if any(k in head for k in GOVT_SURE) and not any(k in head for k in PRIVATE_KW):
            return "govt"
        return t

    # বট type-এ বাংলা/ভিন্ন বানান দিলেও ধরার চেষ্টা
    if t in ("সরকারি", "government", "gov"):
        return "govt"
    if t in ("বেসরকারি", "pvt"):
        return "private"

    text = f"{title} {j.get('title', '')}".lower()
    text = NOT_GROUP.sub(" ", text)
    text = GOVT_WORD_FALSE.sub(" ", text)

    if any(k in text for k in GOVT_STRONG):
        return "govt"

    if any(k in text for k in PRIVATE_KW) or PRIVATE_EN.search(text):
        return "private"

    if GOVT_WORD.search(text):
        return "govt"

    if "বিশ্ববিদ্যালয়" in text:
        return (
            "private"
            if any(k in text for k in PRIVATE_UNI)
            else "govt"
        )

    if any(k in text for k in GOVT_KW):
        return "govt"

    if j.get("category") == "সরকারি":
        return "govt"

    return "private"


CAT_RULES = [
    ("সেনা-পুলিশ", [
        "সেনাবাহিনী", "বিমানবাহিনী", "নৌবাহিনী",
        "পুলিশ", "আনসার", "বিজিবি", "সৈনিক"
    ]),
    ("শিক্ষা", [
        "অধ্যাপক", "প্রভাষক", "লেকচারার", "শিক্ষক",
        "বিশ্ববিদ্যালয়", "ইউনিভার্সিটি", "স্কুল",
        "কলেজ", "মাদ্রাসা", "ইনস্ট্রাক্টর",
        "professor", "lecturer"
    ]),
    ("ব্যাংক", ["ব্যাংক", "bank", "ইসলামী ব্যাংক"]),
    ("স্বাস্থ্য", [
        "সিভিল সার্জন", "হাসপাতাল", "স্বাস্থ্য",
        "নার্স", "ডাক্তার", "মেডিকেল", "ফার্মা",
        "প্যারামেডিক", "ল্যাব", "medical", "hospital"
    ]),
    ("এনজিও", ["এনজিও", "ngo", "ফাউন্ডেশন", "foundation"]),
    ("আইটি", [
        "সফটওয়্যার", "প্রোগ্রামার", "ডেভেলপার",
        "developer", "software", "আইটি"
    ]),
    ("প্রকৌশল", [
        "ইঞ্জিনিয়ার", "প্রকৌশলী", "টেকনিশিয়ান",
        "আর্কিটেক্ট", "engineer"
    ]),
    ("সেলস ও মার্কেটিং", [
        "সেলস", "মার্কেটিং", "বিজনেস ডেভেলপমেন্ট",
        "টেলিসেলস", "টেরিটরি", "sales", "marketing"
    ]),
    ("অ্যাকাউন্টস ও ফাইন্যান্স", [
        "অ্যাকাউন্ট", "একাউন্ট", "হিসাব",
        "ফাইন্যান্স", "ফিন্যান্স", "অডিট",
        "নিরীক্ষা", "accounts", "finance", "audit"
    ]),
    ("ডিজাইন ও মিডিয়া", [
        "গ্রাফিক", "ভিডিও এডিটর", "ভিডিওগ্রাফার",
        "কনটেন্ট", "ডিজাইনার", "ফটোগ্রাফার",
        "সাংবাদিক", "রিপোর্টার", "ভিডিও এডিটিং"
    ]),
    ("প্রশাসন ও অফিস", [
        "অফিস সহায়ক", "অফিস সহকারী", "অফিস সাপোর্ট",
        "রিসেপশন", "ফ্রন্ট ডেস্ক", "পার্সোনাল",
        "অ্যাডমিন", "এইচআর", "ডেটা এন্ট্রি",
        "ডাটা এন্ট্রি", "কম্পিউটার অপারেটর",
        "টাইপিস্ট", "সেক্রেটারি", "কাস্টমার"
    ]),
    ("নিরাপত্তা ও ড্রাইভার", [
        "সিকিউরিটি", "নিরাপত্তা প্রহরী", "গার্ড",
        "ড্রাইভার", "রাইডার", "পিয়ন",
        "ক্লিনার", "মালী", "লিফট", "অপারেটর"
    ]),
]

DISTRICTS = ("ঢাকা ফরিদপুর গাজীপুর গোপালগঞ্জ কিশোরগঞ্জ মাদারীপুর মানিকগঞ্জ মুন্সিগঞ্জ নারায়ণগঞ্জ নরসিংদী রাজবাড়ী শরীয়তপুর টাঙ্গাইল "
    "চট্টগ্রাম বান্দরবান ব্রাহ্মণবাড়িয়া চাঁদপুর কুমিল্লা কক্সবাজার ফেনী খাগড়াছড়ি লক্ষ্মীপুর নোয়াখালী রাঙ্গামাটি রাজশাহী বগুড়া জয়পুরহাট "
    "নওগাঁ নাটোর চাঁপাইনবাবগঞ্জ পাবনা সিরাজগঞ্জ খুলনা বাগেরহাট চুয়াডাঙ্গা যশোর ঝিনাইদহ কুষ্টিয়া মাগুরা মেহেরপুর নড়াইল সাতক্ষীরা "
    "বরিশাল বরগুনা ভোলা ঝালকাঠি পটুয়াখালী পিরোজপুর সিলেট হবিগঞ্জ মৌলভীবাজার সুনামগঞ্জ রংপুর দিনাজপুর গাইবান্ধা কুড়িগ্রাম "
    "লালমনিরহাট নীলফামারী পঞ্চগড় ঠাকুরগাঁও ময়মনসিংহ জামালপুর নেত্রকোণা শেরপুর").split()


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


# ---------- হেল্পার ----------
def bn(n):
    return str(n).translate(
        str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
    )


def parse(iso):
    if not iso:
        return None

    try:
        dt = datetime.fromisoformat(
            str(iso).replace("Z", "+00:00")
        )
    except (ValueError, TypeError):
        return None

    return (
        dt.replace(tzinfo=NAIVE_TZ).astimezone(BD)
        if dt.tzinfo is None
        else dt.astimezone(BD)
    )


def group_of(dt):
    if not dt:
        return "আগের"

    d = (NOW.date() - dt.date()).days

    if d < 0:
        return "নির্ধারিত"
    if d == 0:
        return "আজ"
    if d == 1:
        return "গতকাল"
    if d <= 7:
        return "এই সপ্তাহ"

    return "আগের"


def ago(dt):
    if not dt:
        return ""

    seconds = (NOW - dt).total_seconds()

    if seconds < 0:
        return "প্রকাশের সময় আসেনি"

    h = int(seconds // 3600)

    if h < 1:
        return "এইমাত্র"
    if h < 24:
        return f"{bn(h)} ঘণ্টা আগে"

    days = h // 24

    if days < 30:
        return f"{bn(days)} দিন আগে"
    if days < 365:
        return f"{bn(days // 30)} মাস আগে"

    return f"{bn(days // 365)} বছর আগে"


def bn_period(hour):
    if hour < 4:
        return "রাত"
    if hour < 6:
        return "ভোর"
    if hour < 12:
        return "সকাল"
    if hour < 15:
        return "দুপুর"
    if hour < 18:
        return "বিকাল"
    if hour < 20:
        return "সন্ধ্যা"
    return "রাত"


def fmt_updated(dt):
    h12 = dt.hour % 12 or 12
    return (
        f"{bn(dt.strftime('%d/%m/%Y'))}, "
        f"{bn_period(dt.hour)} {bn(h12)}:{bn(dt.strftime('%M'))}"
    )


def fmt_deadline(d):
    if not d:
        return ""

    dt = parse(d)

    return bn(dt.strftime("%d/%m/%Y")) if dt else str(d)


BAD_SCRIPT = re.compile(
    r"[\u0400-\u04FF\u0600-\u06FF\u0900-\u097F]"
)

JUNK_URL = (
    "/policies/",
    "privacy-policy",
    "terms-and-conditions",
    "terms-of-service",
    "shipping-policy",
    "refund-policy",
    "rmgjobs.com/pages/",
)


def clean_title(j):
    tb = str(j.get("title_bn") or "")
    raw = str(j.get("title") or "")

    if (
        tb and BAD_SCRIPT.search(tb)
        and raw and not BAD_SCRIPT.search(raw)
    ):
        tb = raw

    t = tb or raw

    if BAD_SCRIPT.search(t):
        t = BAD_SCRIPT.sub("", t)

    return re.sub(r"\s+", " ", t).strip()


def norm_title(t):
    """সোর্স-নিরপেক্ষ ডুপ্লিকেট ধরার জন্য শিরোনাম স্বাভাবিক করে।"""
    # \W ব্যবহার করা যাবে না: বাংলা স্বরচিহ্ন (ি, া ইত্যাদি) \w নয়, মুছে যেত
    return re.sub(r"[\s।,.;:!?\-–—_'\"()\[\]]+", "", t.lower())


def _write_atomic(path, text):
    """আগে .tmp-এ লিখে পরে বদলায়, যাতে মাঝপথে ব্যর্থ হলে অর্ধেক ফাইল না থাকে।"""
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
    raise SystemExit(
        f"ERROR: jobs.json-এ JSON সমস্যা আছে: {e}"
    )

if not isinstance(db, dict):
    raise SystemExit(
        "ERROR: jobs.json-এর মূল ডেটা অবজেক্ট হতে হবে"
    )

raw_jobs = db.get("jobs", [])

if not isinstance(raw_jobs, list):
    raise SystemExit(
        "ERROR: jobs.json-এর jobs অবশ্যই একটি তালিকা হতে হবে"
    )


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

    # একই বিজ্ঞপ্তি ভিন্ন সোর্সে এলে বাদ দেওয়া হয়। শুধু লম্বা (নির্দিষ্ট) শিরোনামে
    # প্রযোজ্য, যাতে "অফিস সহায়ক"-এর মতো ছোট সাধারণ শিরোনাম ভুলে বাদ না পড়ে।
    gkey = norm_title(title_fixed)
    use_global = len(gkey) >= 20

    if use_global and gkey in seen_global:
        continue

    seen_urls.add(ukey)
    seen_titles.add(tkey)

    if use_global:
        seen_global.add(gkey)

    j["title_bn"] = title_fixed
    jobs.append(j)


# টাইমজোন-সেফ সর্ট; ম্যালফর্মেড first_seen সবার শেষে
_MIN_DT = datetime.min.replace(tzinfo=BD)

jobs.sort(
    key=lambda j: parse(j.get("first_seen", "")) or _MIN_DT,
    reverse=True
)

updated = parse(db.get("updated", ""))

buckets = {g: [] for g in GROUPS}
cats = Counter()
today_count = 0

for j in jobs:
    dt = parse(j.get("first_seen", ""))
    g = group_of(dt)

    raw_title = str(j.get("title", ""))
    title = str(j.get("title_bn") or raw_title)
    source = str(j.get("source", "") or "অজানা সোর্স")

    kind = kind_of(j, title)
    cat = cat_of(j, title)

    cats[cat] += 1

    if g == "আজ":
        today_count += 1

    age_seconds = (
        (NOW - dt).total_seconds()
        if dt is not None
        else None
    )

    fresh = (
        age_seconds is not None
        and 0 <= age_seconds < 86400
    )

    q = escape(
        nfc(f"{title} {raw_title} {source} {cat}".lower())
    )

    head = nfc(f"{title} {raw_title}")
    dist = " ".join(d for d in DISTRICTS if nfc(d) in head)

    deadline_html = (
        f'<span>শেষ: {escape(fmt_deadline(j.get("deadline")))}</span>'
        if j.get("deadline")
        else ""
    )

    dot_html = '<i class="dot" title="নতুন"></i>' if fresh else ""

    buckets[g].append(
        f'<a class="job {kind}" href="{escape(str(j["url"]).strip())}" '
        f'target="_blank" rel="nofollow noopener noreferrer" '
        f'data-k="{kind}" data-c="{escape(cat)}" data-q="{q}" data-d="{dist}">'
        f'<span class="ttl">{escape(title)}'
        f'{dot_html}</span>'
        f'<span class="meta">'
        f'<b class="tag">{"সরকারি" if kind == "govt" else "বেসরকারি"}</b>'
        f'<span>{escape(cat)}</span>'
        f'<span>{escape(source)}</span>'
        + deadline_html +
        f'<span class="when">{ago(dt)}</span>'
        f'</span></a>'
    )


sections = []

for g in GROUPS:
    if buckets[g]:
        sections.append(
            f'<section class="grp">'
            f'<h2>{GROUP_TITLE[g]}'
            f'<small>{bn(len(buckets[g]))}টি</small></h2>'
            f'<div class="list">{"".join(buckets[g])}</div>'
            f'</section>'
        )


chips = "".join(
    f'<button class="chip" data-c="{escape(c)}">'
    f'{escape(c)} <small>{bn(n)}</small></button>'
    for c, n in cats.most_common(8)
)

upd = fmt_updated(updated) if updated else "এখনো হয়নি"



def _career_job_record(j, index):
    """চাকরির মূল ডেটা থেকে v6 UI-এর নিরাপদ রেকর্ড তৈরি করে; অজানা তথ্য বানায় না।"""
    title = str(j.get("title_bn") or j.get("title") or "").strip()
    source = str(j.get("source") or "প্রতিষ্ঠানের নাম উল্লেখ নেই").strip()
    category = cat_of(j, title)
    kind = kind_of(j, title)
    job_type = "সরকারি" if kind == "govt" else "বেসরকারি"

    # পরিচিত স্কিল ট্যাগ শুধু শিরোনাম/ক্যাটাগরিতে সরাসরি থাকলে যোগ হয়।
    skill_pool = [
        "JavaScript", "Excel", "SQL", "রিমোট", "স্নাতক", "স্নাতকোত্তর",
        "বিএড", "হিসাববিজ্ঞান", "সোশ্যাল মিডিয়া", "সিভিল", "ডিপ্লোমা",
        "এসএসসি", "প্রশিক্ষণ", "৩+ বছর"
    ]
    haystack = f"{title} {j.get('title', '')} {category}".casefold()
    tags = [s for s in skill_pool if s.casefold() in haystack]

    district = next((d for d in DISTRICTS if d in title), "উল্লেখ নেই")
    deadline = parse(j.get("deadline"))
    due = deadline.strftime("%Y-%m-%d") if deadline else ""

    # Optional fields are used only if the scraper has actually supplied them.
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
            # Raw salary numeric unit is not established by the current source schema.
            salary = "উল্লেখ নেই"
            salary_max = 0
            unit = ""
    else:
        salary, unit, salary_max = "উল্লেখ নেই", "", 0

    desc = str(j.get("description") or j.get("summary") or
               "বিস্তারিত তথ্য ও যোগ্যতা জানতে মূল বিজ্ঞপ্তি দেখুন।").strip()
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
        "logo": (source[:1] or "চ"),
        "type": job_type,
        "cat": category,
        "district": district,
        "salary": salary,
        "salaryMax": salary_max,
        "unit": unit,
        "due": due,
        "tags": tags,
        "hot": bool(parse(j.get("first_seen")) and (NOW - parse(j.get("first_seen"))).total_seconds() < 86400),
        "desc": desc,
        "req": req,
        "url": str(j.get("url") or "")
    }

career_jobs = [_career_job_record(j, i) for i, j in enumerate(jobs)]
career_jobs_json = json.dumps(career_jobs, ensure_ascii=False, separators=(",", ":"))
career_jobs_json = career_jobs_json.replace("</", "<\\/")


PAGE = '<!doctype html>\n<html lang="bn">\n<head>\n  <meta charset="utf-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n  <title>ChakriDak.com | বাংলাদেশের সরকারি ও বেসরকারি চাকরি</title>\n  <meta name="description" content="বাংলাদেশের সরকারি ও বেসরকারি চাকরির বিজ্ঞপ্তি, আবেদন লিংক ও ক্যারিয়ার টুলস এক জায়গায়।">\n  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@500;600&display=swap">\n  <style>\n    :root {\n      --bg: #f4f2ec;\n      --bg-2: #eae5d9;\n      --glass: rgba(255, 255, 255, 0.72);\n      --glass-strong: rgba(255, 255, 255, 0.88);\n      --surface: #ffffff;\n      --surface-2: #f1eee7;\n      --ink: #090c12;\n      --muted: #566070;\n      --line: rgba(9, 12, 18, 0.08);\n      --line-strong: rgba(9, 12, 18, 0.16);\n      --brand: #ff4518;\n      --brand-2: #ff8a3d;\n      --brand-soft: rgba(255, 69, 24, 0.11);\n      --emerald: #0e8a5e;\n      --emerald-soft: rgba(14, 138, 94, 0.12);\n      --cobalt: #2563eb;\n      --cobalt-soft: rgba(37, 99, 235, 0.11);\n      --violet: #7c3aed;\n      --violet-soft: rgba(124, 58, 237, 0.12);\n      --amber: #d97706;\n      --amber-soft: rgba(217, 119, 6, 0.12);\n      --hero-bg: #070a10;\n      --hero-fg: #f8f7f4;\n      --shadow-sm: 0 10px 30px -18px rgba(9, 12, 18, 0.16);\n      --shadow-lg: 0 36px 90px -28px rgba(9, 12, 18, 0.28);\n      --r: 24px;\n      color-scheme: light;\n    }\n\n    :root[data-theme="dark"] {\n      --bg: #04060a;\n      --bg-2: #0a0e17;\n      --glass: rgba(12, 16, 26, 0.72);\n      --glass-strong: rgba(14, 19, 32, 0.9);\n      --surface: #0c111b;\n      --surface-2: #141c2c;\n      --ink: #f4f6fa;\n      --muted: #8f9cb5;\n      --line: rgba(255, 255, 255, 0.08);\n      --line-strong: rgba(255, 255, 255, 0.16);\n      --brand: #ff6238;\n      --brand-2: #ff9c59;\n      --brand-soft: rgba(255, 98, 56, 0.17);\n      --emerald: #34d399;\n      --emerald-soft: rgba(52, 211, 153, 0.14);\n      --cobalt: #60a5fa;\n      --cobalt-soft: rgba(96, 165, 250, 0.14);\n      --violet: #a78bfa;\n      --violet-soft: rgba(167, 139, 250, 0.15);\n      --amber: #fbbf24;\n      --amber-soft: rgba(251, 191, 36, 0.14);\n      --hero-bg: #090e18;\n      --hero-fg: #f4f6fa;\n      --shadow-sm: 0 12px 32px -20px rgba(0, 0, 0, 0.72);\n      --shadow-lg: 0 40px 100px -28px rgba(0, 0, 0, 0.9);\n      color-scheme: dark;\n    }\n\n    * { box-sizing: border-box; }\n    html { scroll-behavior: smooth; }\n    body {\n      margin: 0;\n      min-height: 100dvh;\n      color: var(--ink);\n      font-family: "Hind Siliguri", system-ui, sans-serif;\n      line-height: 1.55;\n      background-color: var(--bg);\n      overflow-x: hidden;\n      padding: 0 max(16px, env(safe-area-inset-left)) 110px max(16px, env(safe-area-inset-right));\n    }\n\n    /* Ambient Mesh + Subtle Grid */\n    .aurora { position: fixed; inset: 0; z-index: -1; pointer-events: none; overflow: hidden; }\n    .aurora span {\n      position: absolute; border-radius: 50%; filter: blur(105px); opacity: 0.48;\n      animation: drift 22s ease-in-out infinite alternate;\n    }\n    .aurora span:nth-child(1) { width: 46vw; height: 46vw; top: -18vw; right: -8vw; background: var(--brand-soft); }\n    .aurora span:nth-child(2) { width: 38vw; height: 38vw; bottom: -14vw; left: -10vw; background: var(--cobalt-soft); animation-delay: -7s; }\n    .aurora span:nth-child(3) { width: 32vw; height: 32vw; top: 38vh; left: 30vw; background: var(--violet-soft); opacity: 0.28; animation-delay: -13s; }\n    @keyframes drift {\n      from { transform: translate3d(0, 0, 0) scale(1); }\n      to { transform: translate3d(3vw, -2vh, 0) scale(1.08); }\n    }\n\n    .wrap { max-width: 1290px; margin: 0 auto; }\n    .mono { font-family: "JetBrains Mono", ui-monospace, monospace; font-variant-numeric: tabular-nums; }\n    .num-font { font-family: "Plus Jakarta Sans", "Hind Siliguri", sans-serif; }\n    button, input, select, textarea, a { font: inherit; color: inherit; }\n    :focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; }\n\n    /* Top Nav */\n    .nav { position: sticky; top: max(10px, env(safe-area-inset-top)); z-index: 40; padding-block: 12px; }\n    .nav-shell {\n      display: flex; align-items: center; gap: 10px;\n      padding: 8px 10px 8px 14px; border-radius: 999px;\n      background: var(--glass); border: 1px solid var(--line);\n      backdrop-filter: blur(28px) saturate(1.7); -webkit-backdrop-filter: blur(28px) saturate(1.7);\n      box-shadow: var(--shadow-sm);\n    }\n    .logo {\n      width: 38px; height: 38px; border-radius: 12px; flex: none;\n      display: grid; place-items: center; font-weight: 800; font-size: 19px; color: #fff;\n      background: linear-gradient(135deg, var(--brand), var(--brand-2));\n      box-shadow: 0 10px 24px -8px var(--brand);\n    }\n    .brand-name { font-weight: 700; font-size: 18px; letter-spacing: -0.02em; white-space: nowrap; }\n    .beta-tag {\n      font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;\n      background: linear-gradient(135deg, var(--brand-soft), var(--violet-soft));\n      color: var(--brand); white-space: nowrap;\n    }\n    .cmd-trigger {\n      margin-left: auto; display: inline-flex; align-items: center; gap: 10px;\n      padding: 8px 14px; border-radius: 999px;\n      background: var(--surface); border: 1px solid var(--line);\n      color: var(--muted); font-size: 13px; cursor: pointer;\n      transition: border-color .2s ease, color .2s ease;\n    }\n    .cmd-trigger:hover { border-color: var(--brand); color: var(--ink); }\n    .kbd {\n      font-family: "JetBrains Mono", monospace; font-size: 11px;\n      padding: 2px 6px; border-radius: 6px; background: var(--surface-2); border: 1px solid var(--line);\n    }\n    .icon-btn {\n      position: relative; width: 38px; height: 38px; border-radius: 50%; flex: none;\n      border: 1px solid var(--line); background: var(--surface);\n      display: grid; place-items: center; cursor: pointer; font-size: 15px;\n      transition: transform .2s ease, border-color .2s ease;\n    }\n    .icon-btn:hover { transform: translateY(-1px); border-color: var(--brand); }\n    .notif-dot {\n      position: absolute; top: 7px; right: 8px; width: 7px; height: 7px;\n      border-radius: 50%; background: var(--brand); box-shadow: 0 0 0 2px var(--surface);\n    }\n\n    /* Live Ticker */\n    .ticker-wrap {\n      overflow: hidden; border-radius: 999px; border: 1px solid var(--line);\n      background: var(--glass); backdrop-filter: blur(12px);\n      padding: 7px 14px; margin-bottom: 12px; display: flex; align-items: center; gap: 12px;\n      font-size: 13px;\n    }\n    .ticker-label {\n      flex: none; font-weight: 700; font-size: 11px; color: var(--brand);\n      padding: 2px 9px; border-radius: 999px; background: var(--brand-soft);\n    }\n    .ticker-track { display: flex; gap: 28px; white-space: nowrap; animation: marquee 28s linear infinite; }\n    .ticker-wrap:hover .ticker-track { animation-play-state: paused; }\n    @keyframes marquee { from { transform: translateX(0); } to { transform: translateX(-50%); } }\n\n    /* Bento Hero */\n    .hero { display: grid; grid-template-columns: minmax(0, 1.66fr) minmax(0, 1fr); gap: 16px; }\n    .hero-main {\n      position: relative; overflow: hidden;\n      border-radius: calc(var(--r) + 6px);\n      padding: clamp(26px, 4.2vw, 48px);\n      background:\n        radial-gradient(44rem 30rem at 96% -8%, rgba(255, 69, 24, 0.4), transparent 62%),\n        radial-gradient(32rem 22rem at -6% 106%, rgba(124, 58, 237, 0.28), transparent 68%),\n        var(--hero-bg);\n      color: var(--hero-fg);\n      box-shadow: var(--shadow-lg);\n      display: flex; flex-direction: column; justify-content: space-between; gap: 22px;\n    }\n    .hero-grid-bg {\n      position: absolute; inset: 0; pointer-events: none;\n      background-image: linear-gradient(rgba(255,255,255,0.038) 1px, transparent 1px),\n                        linear-gradient(90deg, rgba(255,255,255,0.038) 1px, transparent 1px);\n      background-size: 36px 36px;\n      mask-image: radial-gradient(circle at 74% 22%, black, transparent 74%);\n    }\n    .hero-main > * { position: relative; z-index: 1; }\n    .live-badge {\n      display: inline-flex; align-items: center; gap: 8px; width: fit-content;\n      padding: 6px 13px; border-radius: 999px; font-size: 13px;\n      background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14);\n    }\n    .pulse {\n      width: 8px; height: 8px; border-radius: 50%; background: #34d399;\n      box-shadow: 0 0 0 4px rgba(52, 211, 153, 0.24);\n      animation: pulse 2s ease-in-out infinite;\n    }\n    @keyframes pulse { 50% { box-shadow: 0 0 0 9px transparent; } }\n\n    h1 {\n      margin: 14px 0 10px;\n      font-size: clamp(32px, 4.9vw, 56px);\n      line-height: 1.05; letter-spacing: -0.03em; font-weight: 700; text-wrap: balance;\n    }\n    h1 em {\n      font-style: normal;\n      background: linear-gradient(92deg, #ff8f6b 0%, #ffd28a 48%, #a78bfa 100%);\n      -webkit-background-clip: text; background-clip: text; color: transparent;\n    }\n    .hero-sub { margin: 0; max-width: 54ch; opacity: 0.82; font-size: 15.5px; }\n\n    .search-bar {\n      display: flex; align-items: center; gap: 8px;\n      padding: 6px 6px 6px 16px; border-radius: 999px;\n      background: var(--surface); color: var(--ink);\n      border: 1px solid rgba(255,255,255,0.22);\n      box-shadow: 0 22px 50px -20px rgba(0, 0, 0, 0.65);\n    }\n    .search-bar input {\n      flex: 1; min-width: 0; border: 0; background: transparent;\n      padding: 11px 0; font-size: 15px; outline: none;\n    }\n    .btn {\n      border: 0; border-radius: 999px; padding: 10px 18px;\n      cursor: pointer; font-weight: 600; font-size: 14px; text-decoration: none;\n      display: inline-flex; align-items: center; justify-content: center; gap: 6px;\n      transition: transform .18s ease, box-shadow .18s ease, background .18s ease;\n      white-space: nowrap;\n    }\n    .btn:active { transform: scale(0.97); }\n    .btn.primary {\n      background: linear-gradient(135deg, var(--brand), var(--brand-2));\n      color: #fff; box-shadow: 0 12px 24px -10px var(--brand);\n    }\n    .btn.violet {\n      background: linear-gradient(135deg, var(--violet), #9f67ff);\n      color: #fff; box-shadow: 0 12px 24px -10px var(--violet);\n    }\n    .btn.ghost { background: transparent; border: 1px solid var(--line); color: var(--ink); }\n    .btn.ghost:hover { border-color: var(--brand); }\n\n    .intents { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }\n    .intent-chip {\n      border: 1px solid rgba(255,255,255,0.16);\n      background: rgba(255,255,255,0.06);\n      color: rgba(255,255,255,0.92);\n      padding: 5px 12px; border-radius: 999px; font-size: 12.5px; cursor: pointer;\n      transition: background .2s ease, border-color .2s ease;\n    }\n    .intent-chip:hover { background: rgba(255,255,255,0.16); border-color: var(--brand-2); }\n\n    .hero-side { display: grid; gap: 16px; grid-template-rows: 1.05fr 0.95fr; }\n    .bento {\n      border-radius: var(--r); padding: 20px 22px;\n      background: var(--surface); border: 1px solid var(--line);\n      box-shadow: var(--shadow-sm);\n      display: flex; flex-direction: column; justify-content: space-between; gap: 10px;\n    }\n    .bento-top { display: flex; justify-content: space-between; align-items: center; font-size: 13px; color: var(--muted); }\n    .big-stat { font-size: clamp(34px, 3.6vw, 46px); font-weight: 800; line-height: 1; letter-spacing: -0.03em; }\n    .big-stat small { font-family: "Hind Siliguri", sans-serif; font-size: 15px; font-weight: 600; color: var(--muted); margin-left: 4px; }\n    .split-bars { display: grid; gap: 7px; }\n    .sbar { display: grid; grid-template-columns: 74px 1fr 26px; align-items: center; gap: 8px; font-size: 12.5px; color: var(--muted); }\n    .sbar-track { height: 7px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }\n    .sbar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }\n    .sbar-fill.gov { background: linear-gradient(90deg, var(--emerald), #34d399); }\n    .sbar-fill.int { background: linear-gradient(90deg, var(--cobalt), #60a5fa); }\n\n    .profile-pill-row { display: flex; flex-wrap: wrap; gap: 6px; }\n    .skill-chip {\n      font-size: 12px; padding: 3px 9px; border-radius: 999px;\n      background: var(--violet-soft); color: var(--violet); font-weight: 600;\n    }\n\n    .note { margin: 12px 4px 0; font-size: 12.5px; color: var(--muted); }\n\n    /* Control Dock */\n    .dock {\n      margin-top: 16px; padding: 12px 14px; border-radius: var(--r);\n      background: var(--glass); border: 1px solid var(--line);\n      backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);\n      box-shadow: var(--shadow-sm);\n      display: flex; flex-wrap: wrap; align-items: center; gap: 10px;\n    }\n    .seg {\n      display: inline-flex; flex-wrap: wrap; padding: 3px; border-radius: 999px;\n      background: var(--surface-2); border: 1px solid var(--line);\n    }\n    .seg button {\n      border: 0; background: transparent; padding: 7px 13px; border-radius: 999px;\n      cursor: pointer; font-size: 13.5px; color: var(--muted); font-weight: 500;\n      transition: background .2s ease, color .2s ease;\n    }\n    .seg button[aria-pressed="true"] { background: var(--ink); color: var(--bg); }\n    .select {\n      appearance: none;\n      padding: 8px 26px 8px 13px; border-radius: 999px;\n      border: 1px solid var(--line); background: var(--surface);\n      font-size: 13.5px; cursor: pointer;\n    }\n    .result-count { margin-left: auto; font-size: 13px; color: var(--muted); padding-inline: 6px; }\n\n    /* Spotlight Cards */\n    .grid {\n      display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));\n      gap: 16px; padding-block: 18px 40px;\n    }\n    .card {\n      position: relative; overflow: hidden;\n      display: flex; flex-direction: column; gap: 13px;\n      padding: 22px; border-radius: var(--r);\n      background: var(--surface); border: 1px solid var(--line);\n      box-shadow: var(--shadow-sm); cursor: pointer;\n      transition: transform .24s cubic-bezier(.2,.8,.2,1), border-color .24s ease, box-shadow .24s ease;\n    }\n    .card::before {\n      content: ""; position: absolute; inset: 0; pointer-events: none; opacity: 0;\n      background: radial-gradient(360px circle at var(--mx, 50%) var(--my, 50%), var(--brand-soft), transparent 45%);\n      transition: opacity .25s ease;\n    }\n    .card:hover { transform: translateY(-4px); border-color: color-mix(in srgb, var(--brand) 48%, var(--line)); box-shadow: var(--shadow-lg); }\n    .card:hover::before { opacity: 1; }\n    .card > * { position: relative; z-index: 1; }\n\n    .card-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; }\n    .avatar {\n      width: 46px; height: 46px; border-radius: 14px;\n      display: grid; place-items: center; font-weight: 800; font-size: 19px;\n      background: var(--surface-2); border: 1px solid var(--line);\n    }\n    .match-pill {\n      font-size: 11.5px; font-weight: 700; padding: 4px 10px; border-radius: 999px;\n      background: var(--emerald-soft); color: var(--emerald);\n    }\n    .match-pill.mid { background: var(--amber-soft); color: var(--amber); }\n    .cmp-btn, .save-btn {\n      width: 34px; height: 34px; border-radius: 50%;\n      border: 1px solid var(--line); background: transparent;\n      cursor: pointer; font-size: 14px; color: var(--muted); display: grid; place-items: center;\n    }\n    .save-btn[aria-pressed="true"] { background: var(--brand-soft); border-color: transparent; color: var(--brand); }\n    .cmp-btn[aria-pressed="true"] { background: var(--violet-soft); border-color: transparent; color: var(--violet); }\n    .card h3 { margin: 0; font-size: 19px; line-height: 1.3; }\n    .org { font-size: 13.5px; color: var(--muted); margin-top: 2px; }\n    .salary-row { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }\n    .salary { font-size: 24px; font-weight: 800; letter-spacing: -0.02em; }\n    .salary small { font-family: "Hind Siliguri", sans-serif; font-size: 12.5px; color: var(--muted); font-weight: 500; }\n    .sal-meter { width: 76px; height: 6px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }\n    .sal-meter i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }\n\n    .tags { display: flex; flex-wrap: wrap; gap: 6px; }\n    .tag {\n      font-size: 12px; padding: 3px 10px; border-radius: 999px;\n      background: var(--surface-2); color: var(--muted); border: 1px solid var(--line);\n    }\n    .tag.gov { background: var(--emerald-soft); color: var(--emerald); border-color: transparent; font-weight: 600; }\n    .tag.hot { background: var(--brand-soft); color: var(--brand); border-color: transparent; font-weight: 600; }\n    .tag.int { background: var(--cobalt-soft); color: var(--cobalt); border-color: transparent; font-weight: 600; }\n\n    .card-foot {\n      margin-top: auto; padding-top: 12px; border-top: 1px dashed var(--line);\n      display: flex; align-items: center; justify-content: space-between; gap: 8px;\n      font-size: 13px; color: var(--muted);\n    }\n    .badge {\n      font-family: "JetBrains Mono", monospace; font-size: 11.5px; font-weight: 600;\n      padding: 4px 10px; border-radius: 999px; background: var(--surface-2);\n    }\n    .badge.soon { background: var(--brand-soft); color: var(--brand); }\n    .badge.past { opacity: 0.5; }\n    .stage-pill {\n      font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px;\n      background: var(--emerald-soft); color: var(--emerald);\n    }\n\n    /* Timeline View */\n    .timeline { display: grid; gap: 20px; padding-block: 18px 40px; }\n    .t-group { display: grid; gap: 10px; }\n    .t-head { display: flex; align-items: center; gap: 10px; font-size: 15px; font-weight: 700; }\n    .t-head span { font-size: 12px; padding: 2px 9px; border-radius: 999px; background: var(--surface-2); color: var(--muted); }\n    .t-row {\n      display: grid; grid-template-columns: 115px 1fr auto; align-items: center; gap: 16px;\n      padding: 16px 20px; border-radius: 18px;\n      background: var(--surface); border: 1px solid var(--line); cursor: pointer;\n      transition: border-color .2s ease, transform .2s ease;\n    }\n    .t-row:hover { border-color: var(--brand); transform: translateX(3px); }\n\n    /* Analytics View */\n    .insights { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; padding-block: 18px 40px; }\n    .chart-card {\n      background: var(--surface); border: 1px solid var(--line); border-radius: var(--r);\n      padding: 24px; box-shadow: var(--shadow-sm); display: grid; gap: 15px;\n    }\n    .chart-card h3 { margin: 0; font-size: 18px; }\n    .h-bar { display: grid; grid-template-columns: 110px 1fr 78px; align-items: center; gap: 10px; font-size: 13.5px; }\n    .h-track { height: 10px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }\n    .h-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }\n\n    /* Kanban Tracker */\n    .board {\n      display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));\n      gap: 14px; padding-block: 18px 40px; align-items: start;\n    }\n    .col {\n      background: var(--surface); border: 1px solid var(--line);\n      border-radius: var(--r); padding: 14px; display: grid; gap: 10px;\n      box-shadow: var(--shadow-sm);\n    }\n    .col-head { display: flex; justify-content: space-between; align-items: center; padding: 4px 6px; font-weight: 700; font-size: 14px; }\n    .col-head b { font-family: "JetBrains Mono", monospace; font-size: 12px; padding: 2px 8px; border-radius: 999px; background: var(--surface-2); }\n    .mini {\n      border: 1px solid var(--line); background: var(--bg);\n      border-radius: 16px; padding: 13px; display: grid; gap: 6px;\n    }\n    .mini-actions { display: flex; flex-wrap: wrap; gap: 6px; }\n    .mini-btn {\n      border: 1px solid var(--line); background: var(--surface);\n      border-radius: 999px; padding: 3px 10px; font-size: 12px; cursor: pointer;\n    }\n    .mini-btn:hover { border-color: var(--brand); color: var(--brand); }\n\n    .empty {\n      grid-column: 1 / -1; text-align: center; padding: 56px 20px;\n      border-radius: var(--r); border: 1px dashed var(--line-strong);\n      background: var(--surface); color: var(--muted);\n    }\n\n    /* Floating Compare Tray */\n    .compare-tray {\n      position: fixed; left: 50%; bottom: 20px; transform: translateX(-50%) translateY(150%);\n      z-index: 45; display: flex; align-items: center; gap: 12px;\n      padding: 10px 14px 10px 18px; border-radius: 999px;\n      background: var(--hero-bg); color: var(--hero-fg);\n      border: 1px solid rgba(255,255,255,0.14);\n      box-shadow: var(--shadow-lg);\n      transition: transform .3s cubic-bezier(.2,.8,.2,1);\n    }\n    .compare-tray.show { transform: translateX(-50%) translateY(0); }\n\n    /* Dialogs */\n    dialog {\n      border: 1px solid var(--line); padding: 0; border-radius: 26px;\n      background: var(--surface); color: var(--ink);\n      width: min(680px, calc(100vw - 24px)); max-height: 88dvh;\n      box-shadow: var(--shadow-lg);\n    }\n    dialog::backdrop { background: rgba(5, 7, 12, 0.68); backdrop-filter: blur(8px); }\n    .sheet { padding: 26px; display: grid; gap: 16px; }\n    .sheet h2 { margin: 0; font-size: 24px; line-height: 1.2; }\n    .sheet p { margin: 0; color: var(--muted); }\n    .kv { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }\n    .kv div { padding: 12px 14px; border-radius: 16px; background: var(--surface-2); font-size: 12.5px; color: var(--muted); }\n    .kv b { display: block; color: var(--ink); font-size: 15px; margin-top: 2px; }\n    .req { margin: 0; padding: 0; list-style: none; display: grid; gap: 8px; }\n    .req li { padding: 10px 14px; border-radius: 12px; background: var(--surface-2); font-size: 14px; }\n    .rem-box { padding: 14px; border-radius: 18px; background: var(--surface-2); display: grid; gap: 10px; }\n    .note-area, .cover-area {\n      width: 100%; min-height: 76px; resize: vertical;\n      border-radius: 14px; border: 1px solid var(--line-strong);\n      background: var(--bg); padding: 10px 12px; outline: none;\n    }\n    .cover-area { min-height: 180px; line-height: 1.6; }\n    .actions { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }\n\n    .skill-check { display: flex; flex-wrap: wrap; gap: 6px; }\n    .sc-ok { background: var(--emerald-soft); color: var(--emerald); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }\n    .sc-miss { background: var(--amber-soft); color: var(--amber); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }\n\n    .cmp-table { width: 100%; border-collapse: collapse; font-size: 14px; }\n    .cmp-table th, .cmp-table td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--line); }\n    .cmp-table th { color: var(--muted); font-weight: 600; width: 110px; }\n\n    .cmd-list { display: grid; gap: 6px; max-height: 320px; overflow-y: auto; }\n    .cmd-item {\n      width: 100%; text-align: left; border: 1px solid transparent;\n      background: var(--surface-2); border-radius: 12px; padding: 10px 14px;\n      cursor: pointer; display: flex; justify-content: space-between; align-items: center;\n    }\n    .cmd-item:hover { border-color: var(--brand); }\n\n    .profile-grid { display: flex; flex-wrap: wrap; gap: 8px; }\n    .p-chip {\n      border: 1px solid var(--line-strong); background: var(--surface-2);\n      padding: 6px 13px; border-radius: 999px; cursor: pointer; font-size: 13px;\n    }\n    .p-chip[aria-pressed="true"] {\n      background: var(--violet-soft); color: var(--violet); border-color: var(--violet); font-weight: 600;\n    }\n\n    footer {\n      padding: 20px 0 28px; text-align: center; color: var(--muted);\n      font-size: 13px; border-top: 1px solid var(--line);\n    }\n\n    @media (max-width: 980px) { .board { grid-template-columns: repeat(2, minmax(0, 1fr)); } .insights { grid-template-columns: 1fr; } }\n    @media (max-width: 860px) {\n      .hero { grid-template-columns: 1fr; }\n      .hero-side { grid-template-rows: auto; grid-template-columns: 1fr 1fr; }\n      .t-row { grid-template-columns: 1fr auto; }\n    }\n    @media (max-width: 580px) {\n      .hero-side, .board, .kv { grid-template-columns: 1fr; }\n      .beta-tag, .cmd-trigger .label-text { display: none; }\n      .result-count { width: 100%; margin-left: 0; }\n      .t-row { grid-template-columns: 1fr; gap: 8px; }\n    }\n    @media (prefers-reduced-motion: reduce) {\n      *, *::before, *::after { transition: none !important; animation: none !important; }\n    }\n  </style>\n</head>\n<body>\n  <div class="aurora" aria-hidden="true"><span></span><span></span><span></span></div>\n\n  <header class="nav wrap">\n    <div class="nav-shell">\n      <div class="logo" aria-hidden="true">ক</div>\n      <div class="brand-name">ChakriDak.com</div>\n      <span class="beta-tag">OS v6 Ultra</span>\n      <button class="cmd-trigger" id="cmdBtn" type="button" aria-label="কমান্ড প্যালেট খুলুন">\n        <span>⌕</span>\n        <span class="label-text">দ্রুত খুঁজুন বা অ্যাকশন...</span>\n        <span class="kbd">Ctrl+K</span>\n      </button>\n      <button class="icon-btn" id="profileBtn" type="button" aria-label="আমার স্কিল প্রোফাইল" title="স্কিল প্রোফাইল সেট করুন">✦</button>\n      <button class="icon-btn" id="notifBtn" type="button" aria-label="নোটিফিকেশন" title="সর্বশেষ আপডেট">🔔<span class="notif-dot"></span></button>\n      <button class="icon-btn" id="themeBtn" type="button" aria-label="থিম বদলান" title="লাইট/ডার্ক থিম">◐</button>\n    </div>\n  </header>\n\n  <main class="wrap">\n    <div class="ticker-wrap" aria-label="সর্বশেষ আপডেট">\n      <span class="ticker-label">LIVE</span>\n      <div class="ticker-track" id="tickerTrack"></div>\n    </div>\n\n    <section class="hero">\n      <div class="hero-main">\n        <div class="hero-grid-bg" aria-hidden="true"></div>\n        <div>\n          <div class="live-badge"><span class="pulse" aria-hidden="true"></span> এআই জব ওএস • সংস্করণ ৬ আল্ট্রা</div>\n          <h1>বাংলাদেশের <em>সবচেয়ে আধুনিক</em><br>ক্যারিয়ার প্ল্যাটফর্ম</h1>\n          <p class="hero-sub">ডাইনামিক স্কিল ম্যাচিং, এক ক্লিকে বাংলা/ইংরেজি কভার লেটার জেনারেটর, পার্সোনাল নোট, ৩টি চাকরি তুলনা, স্যালারি অ্যানালিটিক্স ও কানবান ট্র্যাকার।</p>\n        </div>\n\n        <div>\n          <form class="search-bar" id="searchForm">\n            <span aria-hidden="true">⌕</span>\n            <input id="q" type="search" placeholder="পদবি, প্রতিষ্ঠান, স্কিল বা জেলা লিখুন..." autocomplete="off" aria-label="চাকরি খুঁজুন">\n            <button class="btn primary" type="submit">খুঁজুন</button>\n          </form>\n          <div class="intents" aria-label="দ্রুত ফিল্টার">\n            <button class="intent-chip" type="button" data-intent="gov">★ সরকারি চাকরি</button>\n            <button class="intent-chip" type="button" data-intent="remote">⚡ রিমোট ও টেক</button>\n            <button class="intent-chip" type="button" data-intent="high">৳ ৫০ হাজার+ বেতন</button>\n            <button class="intent-chip" type="button" data-intent="intern">◎ ইন্টার্নশিপ</button>\n          </div>\n        </div>\n      </div>\n\n      <div class="hero-side">\n        <div class="bento">\n          <div class="bento-top">\n            <span>সক্রিয় বিজ্ঞপ্তি</span>\n            <span class="mono" style="color:var(--brand)">LIVE FEED</span>\n          </div>\n          <div class="big-stat num-font" id="sTotal">০<small>টি</small></div>\n          <div class="split-bars" id="splitBars"></div>\n        </div>\n\n        <div class="bento">\n          <div class="bento-top">\n            <span>আপনার স্কিল প্রোফাইল</span>\n            <button class="mini-btn" type="button" id="editSkillQuick">এডিট করুন</button>\n          </div>\n          <div class="profile-pill-row" id="activeSkillsPreview"></div>\n        </div>\n      </div>\n    </section>\n\n    <p class="note">* যেকোনো চাকরির বিস্তারিত খুলে <strong>«কভার লেটার তৈরি করুন»</strong> বাটনে ক্লিক করে তাৎক্ষণিক আবেদনের খসড়া তৈরি ও কপি করতে পারবেন।</p>\n\n    <section class="dock" aria-label="কন্ট্রোল ডক">\n      <div class="seg" id="viewSeg" role="group" aria-label="ভিউ মোড">\n        <button type="button" data-view="grid" aria-pressed="true">বোর্ড</button>\n        <button type="button" data-view="timeline" aria-pressed="false">টাইমলাইন</button>\n        <button type="button" data-view="insights" aria-pressed="false">অ্যানালিটিক্স</button>\n      </div>\n      <div class="seg" id="typeSeg" role="group" aria-label="চাকরির ধরন"></div>\n      <select class="select" id="catSelect" aria-label="ক্যাটাগরি"></select>\n      <select class="select" id="districtSelect" aria-label="জেলা"></select>\n      <select class="select" id="sortSelect" aria-label="সাজান">\n        <option value="match">ম্যাচ স্কোর (সেরা আগে)</option>\n        <option value="due">শেষ তারিখ (নিকটতম)</option>\n        <option value="salary">বেতন (বেশি থেকে কম)</option>\n      </select>\n      <span class="result-count mono" id="count"></span>\n    </section>\n\n    <section id="main" aria-live="polite"></section>\n  </main>\n\n  <div class="compare-tray" id="cmpTray" role="region" aria-label="তুলনা ট্রে">\n    <span id="cmpText" style="font-size:13.5px">০টি নির্বাচিত</span>\n    <button class="btn primary" type="button" id="openCmpBtn" style="padding:7px 14px;font-size:13px">তুলনা করুন</button>\n    <button class="btn ghost" type="button" id="clearCmpBtn" style="padding:7px 12px;font-size:12px;color:#fff;border-color:rgba(255,255,255,0.2)">মুছুন</button>\n  </div>\n\n  <footer>© 2026 ChakriDak.com. All rights reserved.</footer>\n\n  <dialog id="dlg"><div class="sheet" id="sheetBody"></div></dialog>\n  <dialog id="coverDlg"><div class="sheet" id="coverBody"></div></dialog>\n  <dialog id="cmpDlg"><div class="sheet" id="cmpBody"></div></dialog>\n  <dialog id="profileDlg"><div class="sheet" id="profileBody"></div></dialog>\n  <dialog id="notifDlg"><div class="sheet" id="notifBody"></div></dialog>\n  <dialog id="cmdDlg">\n    <div class="sheet">\n      <div style="display:flex;justify-content:space-between;align-items:center">\n        <strong style="font-size:15px">কমান্ড প্যালেট</strong>\n        <button class="btn ghost" type="button" id="closeCmd" style="padding:4px 10px;font-size:12px">ESC</button>\n      </div>\n      <input id="cmdInput" type="search" placeholder="চাকরি খুঁজুন বা অ্যাকশন লিখুন..." style="width:100%;padding:12px 14px;border-radius:14px;border:1px solid var(--line-strong);background:var(--bg);outline:none">\n      <div class="cmd-list" id="cmdList"></div>\n    </div>\n  </dialog>\n\n  <script>\n    const TODAY = new Date();\n    const ALL_SKILLS = ["JavaScript", "Excel", "SQL", "রিমোট", "স্নাতক", "স্নাতকোত্তর", "বিএড", "হিসাববিজ্ঞান", "সোশ্যাল মিডিয়া", "সিভিল", "ডিপ্লোমা", "এসএসসি", "প্রশিক্ষণ", "৩+ বছর"];\n    const JOBS = __JOBS_JSON__;\n\n    const TYPES = ["সব", "সরকারি", "বেসরকারি", "ইন্টার্নশিপ"];\n    const CATEGORIES = ["সব ক্যাটাগরি", ...new Set(JOBS.map(j => j.cat))];\n    const DISTRICTS = ["সব জেলা", ...new Set(JOBS.map(j => j.district))];\n    const STAGES = [\n      { key: "saved", label: "সেভ করা" },\n      { key: "applied", label: "আবেদন করেছি" },\n      { key: "interview", label: "সাক্ষাৎকার" },\n      { key: "result", label: "ফলাফল" }\n    ];\n    const BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"];\n\n    const state = { view: "grid", type: "সব", cat: "সব ক্যাটাগরি", district: "সব জেলা", sort: "match", q: "", minSal: 0 };\n    let compareIds = [];\n    let track = {};\n    let notes = {};\n    let userSkills = [];\n\n    try { track = JSON.parse(localStorage.getItem("job-track") || "{}"); } catch {}\n    try { notes = JSON.parse(localStorage.getItem("job-notes") || "{}"); } catch {}\n    try { const s = JSON.parse(localStorage.getItem("job-skills")); if (Array.isArray(s)) userSkills = s; } catch {}\n\n    const persistTrack = () => { try { localStorage.setItem("job-track", JSON.stringify(track)); } catch {} };\n    const persistNotes = () => { try { localStorage.setItem("job-notes", JSON.stringify(notes)); } catch {} };\n    const persistSkills = () => { try { localStorage.setItem("job-skills", JSON.stringify(userSkills)); } catch {} };\n\n    const bn = s => String(s).replace(/\\d/g, d => "০১২৩৪৫৬৭৮৯"[d]);\n    const esc = s => String(s).replace(/[&<>"\']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", \'"\': "&quot;", "\'": "&#39;" }[c]));\n    const stageOf = id => track[id] || null;\n    const dueLabel = iso => {\n      if (!iso) return "শেষ তারিখ উল্লেখ নেই";\n      const [y, m, d] = iso.split("-").map(Number);\n      return `${bn(d)} ${BN_MONTHS[m - 1]} ${bn(y)}`;\n    };\n    const daysLeft = iso => {\n      if (!iso) return null;\n      const [y, m, d] = iso.split("-").map(Number);\n      const due = new Date(y, m - 1, d);\n      const today = new Date(TODAY.getFullYear(), TODAY.getMonth(), TODAY.getDate());\n      return Math.round((due - today) / 86400000);\n    };\n    const countdown = n => n === null ? { text: "তারিখ নেই", cls: "" } : n < 0 ? { text: "শেষ", cls: "past" } : n === 0 ? { text: "আজই শেষ", cls: "soon" } : { text: `${bn(n)} দিন বাকি`, cls: n <= 10 ? "soon" : "" };\n    const typeClass = t => t === "সরকারি" ? "gov" : t === "ইন্টার্নশিপ" ? "int" : "hot";\n\n    function computeMatch(job) {\n      const tags = job.tags || [];\n      if (!tags.length) return 0;\n      const hits = tags.filter(t => userSkills.includes(t)).length;\n      return Math.round((hits / tags.length) * 100);\n    }\n\n    function calLink(j, daysBefore) {\n      const [y, m, d] = j.due.split("-").map(Number);\n      const dt = new Date(Date.UTC(y, m - 1, d));\n      dt.setUTCDate(dt.getUTCDate() - daysBefore);\n      const ymd = dt.toISOString().slice(0, 10).replace(/-/g, "");\n      const text = encodeURIComponent(`আবেদনের শেষ ${bn(daysBefore)} দিন বাকি: ${j.title}`);\n      const details = encodeURIComponent(`${j.org}। শেষ তারিখ: ${dueLabel(j.due)}`);\n      return `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${text}&dates=${ymd}T090000/${ymd}T093000&details=${details}&ctz=Asia/Dhaka`;\n    }\n\n    function renderTicker() {\n      const items = JOBS.slice(0, 5).map(j => `<span><strong>${esc(j.title)}</strong> (${esc(j.district)}) — ৳${bn(j.salary)} ${esc(j.unit)}</span>`).join("<span>•</span>");\n      document.getElementById("tickerTrack").innerHTML = `${items}<span>•</span>${items}`;\n    }\n\n    function filteredJobs() {\n      const q = state.q.trim().toLowerCase();\n      const list = JOBS.filter(j =>\n        (state.type === "সব" || j.type === state.type) &&\n        (state.cat === "সব ক্যাটাগরি" || j.cat === state.cat) &&\n        (state.district === "সব জেলা" || j.district === state.district) &&\n        (j.salaryMax >= state.minSal) &&\n        (!q || [j.title, j.org, j.cat, j.district, ...j.tags].join(" ").toLowerCase().includes(q))\n      );\n      if (state.sort === "salary") return [...list].sort((a, b) => b.salaryMax - a.salaryMax);\n      if (state.sort === "match") return [...list].sort((a, b) => computeMatch(b) - computeMatch(a));\n      return [...list].sort((a, b) => a.due.localeCompare(b.due));\n    }\n\n    function renderStats() {\n      const total = JOBS.length;\n      const gov = JOBS.filter(j => j.type === "সরকারি").length;\n      const pvt = JOBS.filter(j => j.type === "বেসরকারি").length;\n      const intern = JOBS.filter(j => j.type === "ইন্টার্নশিপ").length;\n      document.getElementById("sTotal").innerHTML = `${bn(total)}<small>টি</small>`;\n      document.getElementById("splitBars").innerHTML = `\n        <div class="sbar"><span>সরকারি</span><div class="sbar-track"><div class="sbar-fill gov" style="width:${(gov/total)*100}%"></div></div><b class="mono">${bn(gov)}</b></div>\n        <div class="sbar"><span>বেসরকারি</span><div class="sbar-track"><div class="sbar-fill" style="width:${(pvt/total)*100}%"></div></div><b class="mono">${bn(pvt)}</b></div>\n        <div class="sbar"><span>ইন্টার্নশিপ</span><div class="sbar-track"><div class="sbar-fill int" style="width:${(intern/total)*100}%"></div></div><b class="mono">${bn(intern)}</b></div>`;\n      document.getElementById("activeSkillsPreview").innerHTML = userSkills.slice(0, 4).map(s => `<span class="skill-chip">${esc(s)}</span>`).join("") + (userSkills.length > 4 ? `<span class="skill-chip">+${bn(userSkills.length - 4)}</span>` : "");\n    }\n\n    function renderDock() {\n      document.querySelectorAll("[data-view]").forEach(b => {\n        if (b.closest("#viewSeg")) b.setAttribute("aria-pressed", String(b.dataset.view === state.view));\n      });\n      document.getElementById("typeSeg").innerHTML = TYPES.map(v => `<button type="button" data-type="${esc(v)}" aria-pressed="${state.type === v}">${esc(v)}</button>`).join("");\n      document.getElementById("catSelect").innerHTML = CATEGORIES.map(c => `<option ${c === state.cat ? "selected" : ""}>${esc(c)}</option>`).join("");\n      document.getElementById("districtSelect").innerHTML = DISTRICTS.map(d => `<option ${d === state.district ? "selected" : ""}>${esc(d)}</option>`).join("");\n      document.getElementById("sortSelect").value = state.sort;\n    }\n\n    function updateCompareTray() {\n      const tray = document.getElementById("cmpTray");\n      document.getElementById("cmpText").textContent = `${bn(compareIds.length)}টি চাকরি তুলনায়`;\n      tray.classList.toggle("show", compareIds.length > 0);\n    }\n\n    function cardHTML(j) {\n      const c = countdown(daysLeft(j.due));\n      const st = stageOf(j.id);\n      const stage = st ? STAGES.find(s => s.key === st) : null;\n      const isCmp = compareIds.includes(j.id);\n      const match = computeMatch(j);\n      const pct = Math.min(100, Math.round((j.salaryMax / 95) * 100));\n      const hasNote = !!(notes[j.id] && notes[j.id].trim());\n      return `\n        <article class="card" data-id="${j.id}" tabindex="0" role="button" aria-label="${esc(j.title)} বিস্তারিত">\n          <div class="card-top">\n            <div class="avatar" aria-hidden="true">${esc(j.logo)}</div>\n            <div style="display:flex;align-items:center;gap:6px">\n              <span class="match-pill mono ${match < 75 ? \'mid\' : \'\'}">${bn(match)}% ম্যাচ</span>\n              <button class="cmp-btn" type="button" data-cmp="${j.id}" aria-pressed="${isCmp}" title="তুলনায় যোগ করুন" aria-label="তুলনায় যোগ করুন">⇄</button>\n              <button class="save-btn" type="button" data-save="${j.id}" aria-pressed="${!!st}" aria-label="সেভ করুন">${st ? "★" : "☆"}</button>\n            </div>\n          </div>\n          <div>\n            <h3>${esc(j.title)}</h3>\n            <div class="org">${esc(j.org)} ${hasNote ? \'• <span style="color:var(--brand)">নোট আছে</span>\' : \'\'}</div>\n          </div>\n          <div class="salary-row">\n            <div class="salary num-font">${j.salaryMax > 0 ? `৳${bn(j.salary)} <small>${esc(j.unit || "মাসিক")}</small>` : "বেতন উল্লেখ নেই"}</div>\n            <div class="sal-meter" title="বেতন তুলনা"><i style="width:${pct}%"></i></div>\n          </div>\n          <div class="tags">\n            <span class="tag ${typeClass(j.type)}">${esc(j.type)}</span>\n            <span class="tag">${esc(j.cat)}</span>\n            <span class="tag">${esc(j.district)}</span>\n            ${j.tags.map(t => `<span class="tag">${esc(t)}</span>`).join("")}\n          </div>\n          <div class="card-foot">\n            ${stage ? `<span class="stage-pill">${esc(stage.label)}</span>` : `<span>শেষ ${dueLabel(j.due)}</span>`}\n            <span class="badge ${c.cls}">${c.text}</span>\n          </div>\n        </article>`;\n    }\n\n    function renderInsights() {\n      const catStats = CATEGORIES.slice(1).map(cat => {\n        const items = JOBS.filter(j => j.cat === cat);\n        const paid = items.filter(j => j.salaryMax > 0);\n        const avg = paid.length ? Math.round(paid.reduce((a, b) => a + b.salaryMax, 0) / paid.length) : 0;\n        return { label: cat, avg, count: items.length, paid: paid.length };\n      }).sort((a, b) => b.avg - a.avg);\n\n      const distStats = DISTRICTS.slice(1).map(d => ({\n        label: d, count: JOBS.filter(j => j.district === d).length\n      })).sort((a, b) => b.count - a.count);\n\n      return `\n        <div class="insights">\n          <div class="chart-card">\n            <h3>ক্যাটাগরি অনুযায়ী গড় সর্বোচ্চ বেতন</h3>\n            ${catStats.map(s => `\n              <div class="h-bar">\n                <span>${esc(s.label)}</span>\n                <div class="h-track"><div class="h-fill" style="width:${Math.round((s.avg / 90) * 100)}%"></div></div>\n                <strong class="mono" style="text-align:right">${s.paid ? `৳${bn(s.avg)}k` : "তথ্য নেই"}</strong>\n              </div>`).join("")}\n          </div>\n          <div class="chart-card">\n            <h3>জেলাভিত্তিক চাকরির ঘনত্ব</h3>\n            ${distStats.map(s => `\n              <div class="h-bar">\n                <span>${esc(s.label)}</span>\n                <div class="h-track"><div class="h-fill" style="width:${Math.round((s.count / 3) * 100)}%;background:linear-gradient(90deg,var(--emerald),#34d399)"></div></div>\n                <strong class="mono" style="text-align:right">${bn(s.count)}টি</strong>\n              </div>`).join("")}\n          </div>\n        </div>`;\n    }\n\n    function renderMain() {\n      const main = document.getElementById("main");\n      const countEl = document.getElementById("count");\n\n      if (state.view === "insights") {\n        countEl.textContent = "মার্কেট ওভারভিউ";\n        main.innerHTML = renderInsights();\n        return;\n      }\n\n      if (state.view === "tracker") {\n        const tracked = JOBS.filter(j => stageOf(j.id));\n        countEl.textContent = `${bn(tracked.length)}টি ট্র্যাক হচ্ছে`;\n        const exportBar = `<div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn ghost" type="button" id="exportBtn">↓ ডেটা ব্যাকআপ (JSON)</button></div>`;\n        if (!tracked.length) {\n          main.innerHTML = `<div class="empty" style="margin-top:16px"><p>এখনো কোনো চাকরি ট্র্যাকারে যোগ করেননি। যেকোনো কার্ডের ☆ বাটনে ক্লিক করুন।</p><button class="btn primary" type="button" data-view="grid">চাকরি দেখুন</button></div>`;\n          return;\n        }\n        main.innerHTML = exportBar + `<div class="board">${STAGES.map((s, idx) => {\n          const items = tracked.filter(j => stageOf(j.id) === s.key);\n          const next = STAGES[idx + 1];\n          return `\n            <div class="col">\n              <div class="col-head">${esc(s.label)} <b>${bn(items.length)}</b></div>\n              ${items.length ? items.map(j => `\n                <div class="mini">\n                  <strong>${esc(j.title)}</strong>\n                  <span style="font-size:12.5px;color:var(--muted)">${esc(j.org)} • ${dueLabel(j.due)}</span>\n                  <div class="mini-actions">\n                    ${next ? `<button class="mini-btn" type="button" data-move="${j.id}" data-to="${next.key}">→ ${esc(next.label)}</button>` : ""}\n                    <button class="mini-btn" type="button" data-open="${j.id}">বিস্তারিত</button>\n                  </div>\n                </div>`).join("") : `<div style="font-size:13px;color:var(--muted);padding:8px">খালি</div>`}\n            </div>`;\n        }).join("")}</div>`;\n        const eb = document.getElementById("exportBtn");\n        if (eb) eb.onclick = exportData;\n        return;\n      }\n\n      const list = filteredJobs();\n      countEl.textContent = `${bn(list.length)}টি চাকরি`;\n\n      if (!list.length) {\n        main.innerHTML = `<div class="grid"><div class="empty"><p>এই ফিল্টারে কোনো চাকরি মেলেনি।</p><button class="btn ghost" type="button" id="resetBtn">সব ফিল্টার রিসেট</button></div></div>`;\n        document.getElementById("resetBtn").onclick = resetAll;\n        return;\n      }\n\n      if (state.view === "timeline") {\n        const soon = list.filter(j => j.due && daysLeft(j.due) <= 12);\n        const later = list.filter(j => !j.due || daysLeft(j.due) > 12);\n        const groupHTML = (title, items) => items.length ? `\n          <div class="t-group">\n            <div class="t-head">${title} <span class="mono">${bn(items.length)}</span></div>\n            ${items.map(j => {\n              const c = countdown(daysLeft(j.due));\n              const match = computeMatch(j);\n              return `\n                <div class="t-row" data-id="${j.id}">\n                  <span class="badge ${c.cls}">${c.text}</span>\n                  <div>\n                    <strong>${esc(j.title)}</strong>\n                    <div style="font-size:13px;color:var(--muted)">${esc(j.org)} • ${esc(j.district)} • ${j.salaryMax > 0 ? `৳${bn(j.salary)} ${esc(j.unit)}` : "বেতন উল্লেখ নেই"}</div>\n                  </div>\n                  <span class="match-pill mono ${match < 75 ? \'mid\' : \'\'}">${bn(match)}% ম্যাচ</span>\n                </div>`;\n            }).join("")}\n          </div>` : "";\n        main.innerHTML = `<div class="timeline">${groupHTML("দ্রুত শেষ হচ্ছে (১২ দিনের মধ্যে)", soon)}${groupHTML("পরবর্তী সময়সীমা", later)}</div>`;\n        return;\n      }\n\n      main.innerHTML = `<div class="grid">${list.map(cardHTML).join("")}</div>`;\n    }\n\n    function render() { renderStats(); renderDock(); renderMain(); updateCompareTray(); }\n\n    function exportData() {\n      const payload = JSON.stringify({ track, notes, userSkills, exportedAt: new Date().toISOString() }, null, 2);\n      const blob = new Blob([payload], { type: "application/json" });\n      const a = document.createElement("a");\n      a.href = URL.createObjectURL(blob);\n      a.download = "chakridak-career-backup.json";\n      a.click();\n      toast("ব্যাকআপ ফাইল ডাউনলোড হয়েছে");\n    }\n\n    function resetAll() {\n      Object.assign(state, { view: "grid", type: "সব", cat: "সব ক্যাটাগরি", district: "সব জেলা", sort: "match", q: "", minSal: 0 });\n      document.getElementById("q").value = "";\n      render();\n    }\n\n    const coverDlg = document.getElementById("coverDlg");\n    function openCoverLetter(j) {\n      const bnDraft = `বিষয়: ${j.title} পদে চাকরির জন্য আবেদন।\n\nমহোদয়,\n${j.org}-এ প্রকাশিত «${j.title}» পদের বিজ্ঞপ্তি দেখে আমি অত্যন্ত আগ্রহী। আমার দক্ষতা ও অভিজ্ঞতা (${userSkills.join(", ")}) এই পদের চাহিদার সাথে সামঞ্জস্যপূর্ণ।\n\nআমি বিশ্বাস করি, আমার কাজের প্রতি নিষ্ঠা ও দ্রুত শেখার মানসিকতা দিয়ে আপনার প্রতিষ্ঠানে কার্যকর ভূমিকা রাখতে পারবো। বিস্তারিত আলোচনার জন্য সাক্ষাৎকারের সুযোগ পেলে কৃতজ্ঞ থাকবো।\n\nবিনীত নিবেদক,\n[আপনার নাম]\nফোন: [আপনার মোবাইল নম্বর]`;\n      const enDraft = `Subject: Application for ${j.title} at ${j.org}\n\nDear Hiring Manager,\nI am excited to apply for the ${j.title} position at ${j.org}. With my skills in ${userSkills.join(", ")}, I am confident in my ability to contribute effectively to your team.\n\nI would welcome the opportunity to discuss how my background aligns with your goals. Thank you for your time and consideration.\n\nSincerely,\n[Your Name]\nPhone: [Your Phone Number]`;\n\n      document.getElementById("coverBody").innerHTML = `\n        <div style="display:flex;justify-content:space-between;align-items:center">\n          <h2>✦ এআই কভার লেটার জেনারেটর</h2>\n          <button class="btn ghost" type="button" id="closeCover">বন্ধ</button>\n        </div>\n        <p>${esc(j.title)} — ${esc(j.org)} এর জন্য তাৎক্ষণিক খসড়া।</p>\n        <div class="seg" role="group" aria-label="ভাষা">\n          <button type="button" id="clBn" aria-pressed="true">বাংলা</button>\n          <button type="button" id="clEn" aria-pressed="false">English</button>\n        </div>\n        <textarea class="cover-area" id="coverText">${esc(bnDraft)}</textarea>\n        <div class="actions">\n          <button class="btn primary" type="button" id="copyCover">কপি করুন</button>\n        </div>`;\n\n      const txt = document.getElementById("coverText");\n      document.getElementById("clBn").onclick = e => {\n        txt.value = bnDraft;\n        e.target.setAttribute("aria-pressed", "true");\n        document.getElementById("clEn").setAttribute("aria-pressed", "false");\n      };\n      document.getElementById("clEn").onclick = e => {\n        txt.value = enDraft;\n        e.target.setAttribute("aria-pressed", "true");\n        document.getElementById("clBn").setAttribute("aria-pressed", "false");\n      };\n      document.getElementById("copyCover").onclick = () => {\n        navigator.clipboard?.writeText(txt.value);\n        toast("কভার লেটার কপি হয়েছে");\n      };\n      document.getElementById("closeCover").onclick = () => coverDlg.close();\n      coverDlg.showModal();\n    }\n\n    const dlg = document.getElementById("dlg");\n    function openJob(id) {\n      const j = JOBS.find(x => x.id === Number(id));\n      if (!j) return;\n      const c = countdown(daysLeft(j.due));\n      const cur = stageOf(j.id);\n      const match = computeMatch(j);\n      const skillGapHTML = j.tags.map(t => userSkills.includes(t)\n        ? `<span class="sc-ok">✓ ${esc(t)}</span>`\n        : `<span class="sc-miss">+ ${esc(t)} (শেখার সুযোগ)</span>`).join("");\n\n      document.getElementById("sheetBody").innerHTML = `\n        <div style="display:flex;align-items:center;gap:12px">\n          <div class="avatar" style="background:linear-gradient(135deg,var(--brand),var(--brand-2));color:#fff;border:0">${esc(j.logo)}</div>\n          <div style="flex:1">\n            <h2>${esc(j.title)}</h2>\n            <p>${esc(j.org)}</p>\n          </div>\n          <span class="match-pill mono ${match < 75 ? \'mid\' : \'\'}">${bn(match)}% ম্যাচ</span>\n        </div>\n        <div class="kv">\n          <div>বেতন<b>${j.salaryMax > 0 ? `৳${bn(j.salary)} ${esc(j.unit)}` : "উল্লেখ নেই"}</b></div>\n          <div>কর্মস্থল<b>${esc(j.district)}</b></div>\n          <div>ধরন ও ক্যাটাগরি<b>${esc(j.type)} • ${esc(j.cat)}</b></div>\n          <div>শেষ তারিখ<b>${dueLabel(j.due)} <span class="badge ${c.cls}">${c.text}</span></b></div>\n        </div>\n        <div>\n          <div style="font-size:12.5px;color:var(--muted);margin-bottom:6px">আপনার স্কিল ম্যাচ বিশ্লেষণ</div>\n          <div class="skill-check">${skillGapHTML}</div>\n        </div>\n        <p>${esc(j.desc)}</p>\n        <ul class="req">${j.req.map(r => `<li>${esc(r)}</li>`).join("")}</ul>\n        <div class="rem-box">\n          <div style="font-size:12.5px;color:var(--muted)">স্মার্ট টুলস ও রিমাইন্ডার</div>\n          <div style="display:flex;gap:8px;flex-wrap:wrap">\n            <button class="btn violet" type="button" id="genCoverBtn">✦ কভার লেটার তৈরি করুন</button>\n            ${j.due ? `<a class="btn ghost" href="${calLink(j, 7)}" target="_blank" rel="noopener">৭ দিন আগে</a>\n            <a class="btn ghost" href="${calLink(j, 1)}" target="_blank" rel="noopener">১ দিন আগে</a>` : ""}\n            <button class="btn ghost" type="button" id="copyBtn">কপি</button>\n          </div>\n        </div>\n        <div class="actions">\n          <button class="btn ghost" type="button" id="closeDlg">বন্ধ</button>\n          <button class="btn primary" type="button" id="applyBtn">আবেদন করুন</button>\n        </div>`;\n      document.getElementById("genCoverBtn").onclick = () => openCoverLetter(j);\n      document.getElementById("closeDlg").onclick = () => dlg.close();\n      document.getElementById("copyBtn").onclick = () => {\n        navigator.clipboard?.writeText(`${j.title} — ${j.org} (শেষ: ${dueLabel(j.due)})`);\n        toast("বিজ্ঞপ্তির তথ্য কপি হয়েছে");\n      };\n      document.getElementById("applyBtn").onclick = () => {\n        const link = j.url || j.link || "";\n        if (/^https?:\\/\\//i.test(link)) window.open(link, "_blank", "noopener");\n        else toast("এই চাকরির আবেদনের লিংক যোগ করা নেই");\n      };\n      document.querySelectorAll("[data-stage]").forEach(btn => {\n        btn.onclick = () => {\n          const val = btn.dataset.stage;\n          if (val) track[j.id] = val; else delete track[j.id];\n          persistTrack(); render(); openJob(j.id);\n        };\n      });\n      if (!dlg.open) dlg.showModal();\n    }\n\n    // Skill Profile Modal\n    const profileDlg = document.getElementById("profileDlg");\n    function openProfile() {\n      document.getElementById("profileBody").innerHTML = `\n        <div style="display:flex;justify-content:space-between;align-items:center">\n          <h2>আপনার স্কিল প্রোফাইল</h2>\n          <button class="btn ghost" type="button" id="closeProfile">বন্ধ</button>\n        </div>\n        <p>নিজের দক্ষতা ও যোগ্যতাগুলো নির্বাচন করুন — সব চাকরির ম্যাচ স্কোর ও কভার লেটার সাথে সাথে আপডেট হবে।</p>\n        <div class="profile-grid">\n          ${ALL_SKILLS.map(s => `<button class="p-chip" type="button" data-skill="${esc(s)}" aria-pressed="${userSkills.includes(s)}">${esc(s)}</button>`).join("")}\n        </div>\n        <div class="actions">\n          <button class="btn primary" type="button" id="saveProfile">সেভ করুন</button>\n        </div>`;\n      document.querySelectorAll("[data-skill]").forEach(btn => {\n        btn.onclick = () => {\n          const sk = btn.dataset.skill;\n          if (userSkills.includes(sk)) userSkills = userSkills.filter(x => x !== sk);\n          else userSkills.push(sk);\n          btn.setAttribute("aria-pressed", String(userSkills.includes(sk)));\n        };\n      });\n      document.getElementById("closeProfile").onclick = () => profileDlg.close();\n      document.getElementById("saveProfile").onclick = () => {\n        persistSkills(); profileDlg.close(); render(); toast("প্রোফাইল ও ম্যাচ স্কোর আপডেট হয়েছে");\n      };\n      profileDlg.showModal();\n    }\n\n    // Notifications Modal\n    const notifDlg = document.getElementById("notifDlg");\n    function openNotifs() {\n      const soon = JOBS.filter(j => daysLeft(j.due) <= 12).sort((a, b) => a.due.localeCompare(b.due));\n      document.getElementById("notifBody").innerHTML = `\n        <div style="display:flex;justify-content:space-between;align-items:center">\n          <h2>জরুরি নোটিফিকেশন</h2>\n          <button class="btn ghost" type="button" id="closeNotif">বন্ধ</button>\n        </div>\n        <ul class="req">\n          ${soon.map(j => `<li style="cursor:pointer" data-nopen="${j.id}"><strong>${esc(j.title)}</strong> — ${esc(j.org)}<br><span style="font-size:12.5px;color:var(--brand)">শেষ হতে বাকি: ${bn(daysLeft(j.due))} দিন</span></li>`).join("")}\n        </ul>`;\n      document.getElementById("closeNotif").onclick = () => notifDlg.close();\n      document.querySelectorAll("[data-nopen]").forEach(el => {\n        el.onclick = () => { notifDlg.close(); openJob(el.dataset.nopen); };\n      });\n      notifDlg.showModal();\n    }\n\n    // Compare Modal\n    const cmpDlg = document.getElementById("cmpDlg");\n    document.getElementById("openCmpBtn").onclick = () => {\n      const items = JOBS.filter(j => compareIds.includes(j.id));\n      document.getElementById("cmpBody").innerHTML = `\n        <div style="display:flex;justify-content:space-between;align-items:center">\n          <h2>পাশাপাশি তুলনা</h2>\n          <button class="btn ghost" type="button" id="closeCmp">বন্ধ</button>\n        </div>\n        <div style="overflow-x:auto">\n          <table class="cmp-table">\n            <tr><th>পদবি</th>${items.map(j => `<td><strong>${esc(j.title)}</strong></td>`).join("")}</tr>\n            <tr><th>প্রতিষ্ঠান</th>${items.map(j => `<td>${esc(j.org)}</td>`).join("")}</tr>\n            <tr><th>ধরন</th>${items.map(j => `<td>${esc(j.type)}</td>`).join("")}</tr>\n            <tr><th>বেতন</th>${items.map(j => `<td><strong>৳${bn(j.salary)} ${esc(j.unit)}</strong></td>`).join("")}</tr>\n            <tr><th>কর্মস্থল</th>${items.map(j => `<td>${esc(j.district)}</td>`).join("")}</tr>\n            <tr><th>ম্যাচ</th>${items.map(j => `<td><span class="match-pill mono">${bn(computeMatch(j))}%</span></td>`).join("")}</tr>\n            <tr><th>শেষ তারিখ</th>${items.map(j => `<td>${dueLabel(j.due)}</td>`).join("")}</tr>\n          </table>\n        </div>`;\n      document.getElementById("closeCmp").onclick = () => cmpDlg.close();\n      cmpDlg.showModal();\n    };\n    document.getElementById("clearCmpBtn").onclick = () => { compareIds = []; render(); };\n\n    // Command Palette\n    const cmdDlg = document.getElementById("cmdDlg");\n    function renderCmd(filter = "") {\n      const f = filter.trim().toLowerCase();\n      const actions = [\n        { label: "আমার স্কিল প্রোফাইল এডিট করুন", meta: "প্রোফাইল", run: () => { cmdDlg.close(); openProfile(); } },\n        { label: "সব ডেটা ব্যাকআপ নিন (JSON)", meta: "এক্সপোর্ট", run: () => { cmdDlg.close(); exportData(); } },\n        { label: "সব ফিল্টার রিসেট করুন", meta: "অ্যাকশন", run: () => { resetAll(); cmdDlg.close(); } },\n        { label: "স্যালারি অ্যানালিটিক্স দেখুন", meta: "ভিউ", run: () => { state.view = "insights"; render(); cmdDlg.close(); } },\n        { label: "টাইমলাইন ভিউ চালু করুন", meta: "ভিউ", run: () => { state.view = "timeline"; render(); cmdDlg.close(); } },\n        { label: "আমার ট্র্যাকার খুলুন", meta: "ভিউ", run: () => { state.view = "tracker"; render(); cmdDlg.close(); } },\n        { label: "থিম বদলান (লাইট/ডার্ক)", meta: "থিম", run: () => { toggleTheme(); cmdDlg.close(); } },\n        ...JOBS.map(j => ({ label: `${j.title} — ${j.org}`, meta: j.district, run: () => { cmdDlg.close(); openJob(j.id); } }))\n      ];\n      const matches = actions.filter(a => !f || a.label.toLowerCase().includes(f) || a.meta.toLowerCase().includes(f));\n      const listEl = document.getElementById("cmdList");\n      listEl.innerHTML = matches.map((m, i) => `<button class="cmd-item" type="button" data-cmd="${i}"><span>${esc(m.label)}</span><span class="kbd">${esc(m.meta)}</span></button>`).join("");\n      listEl.querySelectorAll("[data-cmd]").forEach(btn => {\n        btn.onclick = () => matches[Number(btn.dataset.cmd)].run();\n      });\n    }\n    function openCmd() {\n      document.getElementById("cmdInput").value = "";\n      renderCmd(); cmdDlg.showModal(); document.getElementById("cmdInput").focus();\n    }\n\n    function toggleTheme() {\n      const root = document.documentElement;\n      const isDark = root.dataset.theme === "dark" || (!root.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);\n      root.dataset.theme = isDark ? "light" : "dark";\n    }\n\n    function toast(msg) {\n      let t = document.getElementById("toast");\n      if (!t) {\n        t = document.createElement("div");\n        t.id = "toast"; t.setAttribute("role", "status");\n        t.style.cssText = "position:fixed;left:50%;bottom:74px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 18px;border-radius:999px;font-size:14px;z-index:60;pointer-events:none;transition:opacity .25s ease";\n        document.body.appendChild(t);\n      }\n      t.textContent = msg; t.style.opacity = "1";\n      clearTimeout(t._t); t._t = setTimeout(() => { t.style.opacity = "0"; }, 2200);\n    }\n\n    document.addEventListener("pointermove", e => {\n      const card = e.target.closest && e.target.closest(".card");\n      if (!card) return;\n      const r = card.getBoundingClientRect();\n      card.style.setProperty("--mx", `${e.clientX - r.left}px`);\n      card.style.setProperty("--my", `${e.clientY - r.top}px`);\n    });\n\n    document.addEventListener("click", e => {\n      const vBtn = e.target.closest("[data-view]");\n      if (vBtn) { if (vBtn.dataset.view === "tracker") { return document.getElementById("homeTracker").scrollIntoView({ behavior: "smooth" }); } state.view = vBtn.dataset.view; return render(); }\n\n      const tBtn = e.target.closest("[data-type]");\n      if (tBtn) { state.type = tBtn.dataset.type; state.minSal = 0; return render(); }\n\n      const intent = e.target.closest("[data-intent]");\n      if (intent) {\n        const k = intent.dataset.intent;\n        state.q = ""; document.getElementById("q").value = ""; state.minSal = 0; state.type = "সব"; state.cat = "সব ক্যাটাগরি";\n        if (k === "gov") state.type = "সরকারি";\n        if (k === "remote") { state.q = "রিমোট"; document.getElementById("q").value = "রিমোট"; }\n        if (k === "high") state.minSal = 50;\n        if (k === "intern") state.type = "ইন্টার্নশিপ";\n        state.view = "grid"; render();\n        return document.querySelector(".dock").scrollIntoView({ behavior: "smooth" });\n      }\n\n      const cmpBtn = e.target.closest("[data-cmp]");\n      if (cmpBtn) {\n        e.stopPropagation();\n        const id = Number(cmpBtn.dataset.cmp);\n        if (compareIds.includes(id)) compareIds = compareIds.filter(x => x !== id);\n        else if (compareIds.length < 3) compareIds.push(id);\n        else return toast("সর্বোচ্চ ৩টি চাকরি তুলনা করা যাবে");\n        return render();\n      }\n\n      const saveBtn = e.target.closest("[data-save]");\n      if (saveBtn) {\n        e.stopPropagation();\n        const id = Number(saveBtn.dataset.save);\n        if (track[id]) delete track[id]; else track[id] = "saved";\n        persistTrack(); return render();\n      }\n\n      const moveBtn = e.target.closest("[data-move]");\n      if (moveBtn) {\n        e.stopPropagation();\n        track[Number(moveBtn.dataset.move)] = moveBtn.dataset.to;\n        persistTrack(); toast("ধাপ আপডেট হয়েছে"); return render();\n      }\n\n      const openBtn = e.target.closest("[data-open]");\n      if (openBtn) return openJob(openBtn.dataset.open);\n\n      const card = e.target.closest(".card, .t-row");\n      if (card) openJob(card.dataset.id);\n    });\n\n    document.addEventListener("keydown", e => {\n      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openCmd(); }\n      const card = e.target.closest && e.target.closest(".card");\n      if (card && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); openJob(card.dataset.id); }\n    });\n\n    document.getElementById("cmdBtn").onclick = openCmd;\n    document.getElementById("closeCmd").onclick = () => cmdDlg.close();\n    document.getElementById("cmdInput").addEventListener("input", e => renderCmd(e.target.value));\n    document.getElementById("profileBtn").onclick = openProfile;\n    document.getElementById("editSkillQuick").onclick = openProfile;\n    document.getElementById("notifBtn").onclick = openNotifs;\n    document.getElementById("themeBtn").onclick = toggleTheme;\n    document.getElementById("searchForm").addEventListener("submit", e => {\n      e.preventDefault(); document.querySelector(".dock").scrollIntoView({ behavior: "smooth" });\n    });\n    document.getElementById("q").addEventListener("input", e => { state.q = e.target.value; renderMain(); });\n    document.getElementById("catSelect").addEventListener("change", e => { state.cat = e.target.value; renderMain(); });\n    document.getElementById("districtSelect").addEventListener("change", e => { state.district = e.target.value; renderMain(); });\n    document.getElementById("sortSelect").addEventListener("change", e => { state.sort = e.target.value; renderMain(); });\n\n    renderTicker();\n    render();\n    const syncSaved = () => { try { track = JSON.parse(localStorage.getItem("job-track") || "{}"); notes = JSON.parse(localStorage.getItem("job-notes") || "{}"); } catch {} render(); };\n    addEventListener("storage", syncSaved); addEventListener("pageshow", syncSaved);\n    const isOutside = e => {\n      if (!e.target.matches("dialog")) return false;\n      const r = e.target.getBoundingClientRect();\n      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;\n    };\n    let downOutside = false;\n    document.addEventListener("pointerdown", e => { downOutside = isOutside(e); }, true);\n    document.addEventListener("click", e => { if (downOutside && isOutside(e)) e.target.close(); });\n  </script>\n</body>\n</html>\n'


body = (
    "".join(sections)
    if sections
    else '<p class="empty">এখনো কোনো বিজ্ঞপ্তি নেই। কিছুক্ষণ পর আবার দেখুন।</p>'
)

html = (
    PAGE.replace("__JOBS_JSON__", career_jobs_json)
    .replace("__SITE__", SITE)
    .replace("__CONTACT__", CONTACT)
    .replace("__TODAY__", bn(today_count))
    .replace("__COUNT__", bn(len(jobs)))
    .replace("__UPD__", escape(upd))
    .replace("__CHIPS__", chips)
    .replace("__DISTRICTS__", "".join(f"<option>{d}</option>" for d in DISTRICTS))
    .replace("__LIST__", body)
)

_write_atomic("index.html", html)


def write_sitemap(extra_urls=None):
    """Home URL এবং বৈধ অতিরিক্ত URL দিয়ে sitemap.xml তৈরি করে।"""

    lastmod = (updated or NOW).strftime("%Y-%m-%d")
    site_host = urlsplit(SITE).netloc.lower()

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        f"<url><loc>{escape(SITE + '/')}</loc>"
        f"<lastmod>{lastmod}</lastmod></url>",
    ]

    seen = {SITE.rstrip("/") + "/"}

    if isinstance(extra_urls, (list, tuple, set)):
        for u in extra_urls:
            raw = str(u).strip()

            if not raw:
                continue

            if raw.startswith("/") and not raw.startswith("//"):
                loc = SITE.rstrip("/") + raw

            elif raw.lower().startswith(("http://", "https://")):
                loc = raw

            else:
                continue

            parsed = urlsplit(loc)

            if parsed.scheme not in ("http", "https"):
                continue

            if parsed.netloc.lower() != site_host:
                continue

            if loc in seen:
                continue

            seen.add(loc)

            lines.append(
                f"<url><loc>{escape(loc)}</loc>"
                f"<lastmod>{lastmod}</lastmod></url>"
            )

    lines.append("</urlset>")

    _write_atomic("sitemap.xml", "\n".join(lines) + "\n")


write_sitemap(["/cv/"])

_write_atomic(
    "robots.txt",
    f"User-agent: *\n"
    f"Allow: /\n\n"
    f"Sitemap: {SITE}/sitemap.xml\n"
)

print(
    f"index.html, sitemap.xml ও robots.txt তৈরি ({len(jobs)}টি জব)"
)


# extra_pages.py এই স্ক্রিপ্টের গ্লোবাল ভ্যারিয়েবল (jobs, SITE, bn, NOW ইত্যাদি) ব্যবহার করে,
# তাই exec পদ্ধতি ইচ্ছা করেই রাখা হয়েছে — import করলে ওই ফাইল ভেঙে যেত।
try:
    with open("extra_pages.py", encoding="utf-8") as _f:
        _src = _f.read()

    exec(compile(_src, "extra_pages.py", "exec"), globals())

    _extra = globals().get("EXTRA_URLS")

    if _extra:
        try:
            write_sitemap(["/cv/", *_extra])
            print(
                f"sitemap.xml extended with {len(_extra)} extra URL(s)"
            )

        except Exception as e:
            print("sitemap extend ব্যর্থ:", e)

except FileNotFoundError:
    print(
        "extra_pages.py পাওয়া যায়নি, শুধু হোমপেজ তৈরি হয়েছে"
    )

except Exception as e:
    import traceback
    traceback.print_exc()
    print("extra_pages ব্যর্থ:", e)
