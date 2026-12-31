#!/usr/bin/env python3
"""jobs.json থেকে ChakriDak.com OS v6 Ultra index.html, sitemap.xml ও robots.txt বানায়।"""
import json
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


def kind_of(j, title):
    t = str(j.get("type", "")).strip().lower()
    if t == "govt":
        return t
    if t == "private":
        head = f"{title} {j.get('title', '')}"
        if any(k in head for k in GOVT_SURE) and not any(k in head for k in PRIVATE_KW):
            return "govt"
        return t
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
        return "private" if any(k in text for k in PRIVATE_UNI) else "govt"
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

DISTRICTS = (
    "ঢাকা ফরিদপুর গাজীপুর গোপালগঞ্জ কিশোরগঞ্জ মাদারীপুর মানিকগঞ্জ মুন্সিগঞ্জ নারায়ণগঞ্জ নরসিংদী রাজবাড়ী শরীয়তপুর টাঙ্গাইল "
    "চট্টগ্রাম বান্দরবান ব্রাহ্মণবাড়িয়া চাঁদপুর কুমিল্লা কক্সবাজার ফেনী খাগড়াছড়ি লক্ষ্মীপুর নোয়াখালী রাঙ্গামাটি রাজশাহী বগুড়া জয়পুরহাট "
    "নওগাঁ নাটোর চাঁপাইনবাবগঞ্জ পাবনা সিরাজগঞ্জ খুলনা বাগেরহাট চুয়াডাঙ্গা যশোর ঝিনাইদহ কুষ্টিয়া মাগুরা মেহেরপুর নড়াইল সাতক্ষীরা "
    "বরিশাল বরগুনা ভোলা ঝালকাঠি পটুয়াখালী পিরোজপুর সিলেট হবিগঞ্জ মৌলভীবাজার সুনামগঞ্জ রংপুর দিনাজপুর গাইবান্ধা কুড়িগ্রাম "
    "লালমনিরহাট নীলফামারী পঞ্চগড় ঠাকুরগাঁও ময়মনসিংহ জামালপুর নেত্রকোণা শেরপুর"
).split()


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


def district_of(title_text):
    head = nfc(title_text)
    for d in DISTRICTS:
        if nfc(d) in head:
            return d
    return "সর্বত্র"


def bn(n):
    return str(n).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def parse(iso):
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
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
    return f"{bn(dt.strftime('%d/%m/%Y'))}, {bn_period(dt.hour)} {bn(h12)}:{bn(dt.strftime('%M'))}"


def fmt_deadline(d):
    if not d:
        return ""
    dt = parse(d)
    return bn(dt.strftime("%d/%m/%Y")) if dt else str(d)


BAD_SCRIPT = re.compile(r"[\u0400-\u04FF\u0600-\u06FF\u0900-\u097F]")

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
    jobs.append(j)

_MIN_DT = datetime.min.replace(tzinfo=BD)
jobs.sort(key=lambda j: parse(j.get("first_seen", "")) or _MIN_DT, reverse=True)

updated = parse(db.get("updated", ""))

buckets = {g: [] for g in GROUPS}
cats = Counter()
today_count = 0
client_jobs = []

SKILL_HINTS = [
    "ব্যাংক", "শিক্ষক", "অফিস", "ইঞ্জিনিয়ার", "সফটওয়্যার", "ডেভেলপার",
    "সেলস", "মার্কেটিং", "হিসাব", "অ্যাকাউন্ট", "স্বাস্থ্য", "নার্স",
    "পুলিশ", "সেনা", "এনজিও", "ড্রাইভার", "রিসেপশন", "ডেটা", "কম্পিউটার",
    "রিমোট", "স্নাতক", "স্নাতকোত্তর", "ডিপ্লোমা", "এসএসসি", "এক্সেল", "Excel"
]

for idx, j in enumerate(jobs, 1):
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
    age_seconds = (NOW - dt).total_seconds() if dt is not None else None
    fresh = age_seconds is not None and 0 <= age_seconds < 86400
    dist = district_of(f"{title} {raw_title}")

    # deadline ISO YYYY-MM-DD বের করা
    deadline_iso = ""
    if j.get("deadline"):
        d_dt = parse(j.get("deadline"))
        if d_dt:
            deadline_iso = d_dt.strftime("%Y-%m-%d")
        else:
            m = re.match(r"(\d{4}-\d{2}-\d{2})", str(j.get("deadline")))
            if m:
                deadline_iso = m.group(1)

    sal_raw = str(j.get("salary") or "").strip()
    sal_max = 0
    if sal_raw:
        nums = re.findall(r"\d+", sal_raw)
        if nums:
            sal_max = max(int(x) for x in nums)

    display_type = (
        "ইন্টার্নশিপ"
        if ("ইন্টার্ন" in title or "intern" in title.lower())
        else ("সরকারি" if kind == "govt" else "বেসরকারি")
    )

    tags = [display_type]
    if cat and cat != "অন্যান্য":
        tags.append(cat)
    if dist and dist != "সর্বত্র":
        tags.append(dist)
    tl = f"{title} {raw_title}".lower()
    for sk in SKILL_HINTS:
        if sk.lower() in tl and sk not in tags:
            tags.append(sk)

    org_clean = source.strip()
    logo_char = org_clean[0] if org_clean else (title[0] if title else "চ")
    desc = str(
        j.get("description")
        or f"{source}-এ প্রকাশিত «{title}» পদের নিয়োগ বিজ্ঞপ্তি। মূল সোর্স থেকে বিস্তারিত দেখে আবেদন করুন।"
    )
    req_list = (
        j.get("requirements")
        if isinstance(j.get("requirements"), list) and j.get("requirements")
        else [
            f"প্রতিষ্ঠান / সোর্স: {source}",
            f"ক্যাটাগরি: {cat}",
            f"ধরন: {display_type}",
            f"কর্মস্থল: {dist}",
            "বিস্তারিত যোগ্যতা, বেতন ও শর্তাবলি মূল বিজ্ঞপ্তিতে দেখুন।",
        ]
    )

    client_jobs.append({
        "id": idx,
        "title": title,
        "org": source,
        "logo": logo_char,
        "type": display_type,
        "cat": cat,
        "district": dist,
        "salary": sal_raw if sal_raw else "আলোচনা সাপেক্ষে",
        "salaryMax": sal_max,
        "unit": str(j.get("unit") or ("হাজার" if sal_max else "")),
        "due": deadline_iso,
        "firstSeen": dt.strftime("%Y-%m-%d %H:%M") if dt else "",
        "ago": ago(dt),
        "tags": tags[:6],
        "hot": fresh,
        "desc": desc,
        "req": req_list,
        "url": str(j.get("url", "")).strip(),
    })

    # পুরনো extra_pages.py-compatible buckets (যদি দরকার হয়)
    q = escape(nfc(f"{title} {raw_title} {source} {cat}".lower()))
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
        f'<span class="ttl">{escape(title)}{dot_html}</span>'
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
            f'<section class="grp"><h2>{GROUP_TITLE[g]}'
            f'<small>{bn(len(buckets[g]))}টি</small></h2>'
            f'<div class="list">{"".join(buckets[g])}</div></section>'
        )

chips = "".join(
    f'<button class="chip" data-c="{escape(c)}">{escape(c)} <small>{bn(n)}</small></button>'
    for c, n in cats.most_common(8)
)

upd = fmt_updated(updated) if updated else "এখনো হয়নি"

# ---------- v6 Ultra PAGE টেমপ্লেট ----------
PAGE = r"""<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>ChakriDak.com — ফিউচারিস্টিক জব ওএস (v6 Ultra) | সরকারি ও বেসরকারি চাকরি</title>
  <meta name="description" content="বাংলাদেশের সরকারি ও বেসরকারি সব নতুন চাকরির বিজ্ঞপ্তি এক জায়গায়। ডাইনামিক স্কিল ম্যাচিং, কভার লেটার জেনারেটর, চাকরি তুলনা, টাইমলাইন ও স্যালারি অ্যানালিটিক্স।">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="theme-color" content="#070a10">
  <link rel="canonical" href="__SITE__/">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%23ff4518'/%3E%3Ctext x='32' y='45' font-size='36' text-anchor='middle' fill='white'%3EC%3C/text%3E%3C/svg%3E">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="ChakriDak.com">
  <meta property="og:locale" content="bn_BD">
  <meta property="og:url" content="__SITE__/">
  <meta property="og:title" content="ChakriDak.com — ফিউচারিস্টিক জব ওএস (v6 Ultra)">
  <meta property="og:description" content="বাংলাদেশের সরকারি ও বেসরকারি নতুন চাকরির বিজ্ঞপ্তি, প্রতি কয়েক ঘণ্টায় আপডেট।">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="ChakriDak.com — ফিউচারিস্টিক জব ওএস (v6 Ultra)">
  <meta name="twitter:description" content="বাংলাদেশের সরকারি ও বেসরকারি নতুন চাকরির বিজ্ঞপ্তি, প্রতি কয়েক ঘণ্টায় আপডেট।">
  <script type="application/ld+json">{"@context":"https://schema.org","@type":"WebSite","name":"ChakriDak.com","url":"__SITE__/","inLanguage":"bn-BD"}</script>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@500;600&display=swap">
  <style>
    :root {
      --bg: #f4f2ec;
      --bg-2: #eae5d9;
      --glass: rgba(255, 255, 255, 0.72);
      --glass-strong: rgba(255, 255, 255, 0.88);
      --surface: #ffffff;
      --surface-2: #f1eee7;
      --ink: #090c12;
      --muted: #566070;
      --line: rgba(9, 12, 18, 0.08);
      --line-strong: rgba(9, 12, 18, 0.16);
      --brand: #ff4518;
      --brand-2: #ff8a3d;
      --brand-soft: rgba(255, 69, 24, 0.11);
      --emerald: #0e8a5e;
      --emerald-soft: rgba(14, 138, 94, 0.12);
      --cobalt: #2563eb;
      --cobalt-soft: rgba(37, 99, 235, 0.11);
      --violet: #7c3aed;
      --violet-soft: rgba(124, 58, 237, 0.12);
      --amber: #d97706;
      --amber-soft: rgba(217, 119, 6, 0.12);
      --hero-bg: #070a10;
      --hero-fg: #f8f7f4;
      --shadow-sm: 0 10px 30px -18px rgba(9, 12, 18, 0.16);
      --shadow-lg: 0 36px 90px -28px rgba(9, 12, 18, 0.28);
      --r: 24px;
      color-scheme: light;
    }
    :root[data-theme="dark"] {
      --bg: #04060a;
      --bg-2: #0a0e17;
      --glass: rgba(12, 16, 26, 0.72);
      --glass-strong: rgba(14, 19, 32, 0.9);
      --surface: #0c111b;
      --surface-2: #141c2c;
      --ink: #f4f6fa;
      --muted: #8f9cb5;
      --line: rgba(255, 255, 255, 0.08);
      --line-strong: rgba(255, 255, 255, 0.16);
      --brand: #ff6238;
      --brand-2: #ff9c59;
      --brand-soft: rgba(255, 98, 56, 0.17);
      --emerald: #34d399;
      --emerald-soft: rgba(52, 211, 153, 0.14);
      --cobalt: #60a5fa;
      --cobalt-soft: rgba(96, 165, 250, 0.14);
      --violet: #a78bfa;
      --violet-soft: rgba(167, 139, 250, 0.15);
      --amber: #fbbf24;
      --amber-soft: rgba(251, 191, 36, 0.14);
      --hero-bg: #090e18;
      --hero-fg: #f4f6fa;
      --shadow-sm: 0 12px 32px -20px rgba(0, 0, 0, 0.72);
      --shadow-lg: 0 40px 100px -28px rgba(0, 0, 0, 0.9);
      color-scheme: dark;
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      min-height: 100dvh;
      color: var(--ink);
      font-family: "Hind Siliguri", system-ui, sans-serif;
      line-height: 1.55;
      background-color: var(--bg);
      overflow-x: hidden;
      padding: 0 max(16px, env(safe-area-inset-left)) 110px max(16px, env(safe-area-inset-right));
    }
    .aurora { position: fixed; inset: 0; z-index: -1; pointer-events: none; overflow: hidden; }
    .aurora span { position: absolute; border-radius: 50%; filter: blur(105px); opacity: 0.48; animation: drift 22s ease-in-out infinite alternate; }
    .aurora span:nth-child(1) { width: 46vw; height: 46vw; top: -18vw; right: -8vw; background: var(--brand-soft); }
    .aurora span:nth-child(2) { width: 38vw; height: 38vw; bottom: -14vw; left: -10vw; background: var(--cobalt-soft); animation-delay: -7s; }
    .aurora span:nth-child(3) { width: 32vw; height: 32vw; top: 38vh; left: 30vw; background: var(--violet-soft); opacity: 0.28; animation-delay: -13s; }
    @keyframes drift { from { transform: translate3d(0, 0, 0) scale(1); } to { transform: translate3d(3vw, -2vh, 0) scale(1.08); } }
    .wrap { max-width: 1290px; margin: 0 auto; }
    .mono { font-family: "JetBrains Mono", ui-monospace, monospace; font-variant-numeric: tabular-nums; }
    .num-font { font-family: "Plus Jakarta Sans", "Hind Siliguri", sans-serif; }
    button, input, select, textarea, a { font: inherit; color: inherit; }
    :focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; }

    .nav { position: sticky; top: max(10px, env(safe-area-inset-top)); z-index: 40; padding-block: 12px; }
    .nav-shell {
      display: flex; align-items: center; gap: 10px;
      padding: 8px 10px 8px 14px; border-radius: 999px;
      background: var(--glass); border: 1px solid var(--line);
      backdrop-filter: blur(28px) saturate(1.7); -webkit-backdrop-filter: blur(28px) saturate(1.7);
      box-shadow: var(--shadow-sm);
    }
    .logo {
      width: 38px; height: 38px; border-radius: 12px; flex: none;
      display: grid; place-items: center; font-weight: 800; font-size: 18px; color: #fff;
      background: linear-gradient(135deg, var(--brand), var(--brand-2));
      box-shadow: 0 10px 24px -8px var(--brand);
    }
    .brand-name { font-weight: 700; font-size: 17px; letter-spacing: -0.02em; white-space: nowrap; }
    .beta-tag {
      font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;
      background: linear-gradient(135deg, var(--brand-soft), var(--violet-soft));
      color: var(--brand); white-space: nowrap;
    }
    .cmd-trigger {
      margin-left: auto; display: inline-flex; align-items: center; gap: 10px;
      padding: 8px 14px; border-radius: 999px;
      background: var(--surface); border: 1px solid var(--line);
      color: var(--muted); font-size: 13px; cursor: pointer;
      transition: border-color .2s ease, color .2s ease;
    }
    .cmd-trigger:hover { border-color: var(--brand); color: var(--ink); }
    .kbd {
      font-family: "JetBrains Mono", monospace; font-size: 11px;
      padding: 2px 6px; border-radius: 6px; background: var(--surface-2); border: 1px solid var(--line);
    }
    .icon-btn {
      position: relative; width: 38px; height: 38px; border-radius: 50%; flex: none;
      border: 1px solid var(--line); background: var(--surface);
      display: grid; place-items: center; cursor: pointer; font-size: 15px;
      transition: transform .2s ease, border-color .2s ease;
    }
    .icon-btn:hover { transform: translateY(-1px); border-color: var(--brand); }
    .notif-dot { position: absolute; top: 7px; right: 8px; width: 7px; height: 7px; border-radius: 50%; background: var(--brand); box-shadow: 0 0 0 2px var(--surface); }
    .cv-link { padding: 7px 13px; font-size: 13px; }

    .ticker-wrap {
      overflow: hidden; border-radius: 999px; border: 1px solid var(--line);
      background: var(--glass); backdrop-filter: blur(12px);
      padding: 7px 14px; margin-bottom: 12px; display: flex; align-items: center; gap: 12px;
      font-size: 13px;
    }
    .ticker-label { flex: none; font-weight: 700; font-size: 11px; color: var(--brand); padding: 2px 9px; border-radius: 999px; background: var(--brand-soft); }
    .ticker-track { display: flex; gap: 28px; white-space: nowrap; animation: marquee 28s linear infinite; }
    .ticker-wrap:hover .ticker-track { animation-play-state: paused; }
    @keyframes marquee { from { transform: translateX(0); } to { transform: translateX(-50%); } }

    .hero { display: grid; grid-template-columns: minmax(0, 1.66fr) minmax(0, 1fr); gap: 16px; }
    .hero-main {
      position: relative; overflow: hidden; border-radius: calc(var(--r) + 6px);
      padding: clamp(26px, 4.2vw, 48px);
      background:
        radial-gradient(44rem 30rem at 96% -8%, rgba(255, 69, 24, 0.4), transparent 62%),
        radial-gradient(32rem 22rem at -6% 106%, rgba(124, 58, 237, 0.28), transparent 68%),
        var(--hero-bg);
      color: var(--hero-fg);
      box-shadow: var(--shadow-lg);
      display: flex; flex-direction: column; justify-content: space-between; gap: 22px;
    }
    .hero-grid-bg {
      position: absolute; inset: 0; pointer-events: none;
      background-image: linear-gradient(rgba(255,255,255,0.038) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.038) 1px, transparent 1px);
      background-size: 36px 36px;
      mask-image: radial-gradient(circle at 74% 22%, black, transparent 74%);
    }
    .hero-main > * { position: relative; z-index: 1; }
    .live-badge {
      display: inline-flex; align-items: center; gap: 8px; width: fit-content;
      padding: 6px 13px; border-radius: 999px; font-size: 13px;
      background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14);
    }
    .pulse { width: 8px; height: 8px; border-radius: 50%; background: #34d399; box-shadow: 0 0 0 4px rgba(52, 211, 153, 0.24); animation: pulse 2s ease-in-out infinite; }
    @keyframes pulse { 50% { box-shadow: 0 0 0 9px transparent; } }
    h1 { margin: 14px 0 10px; font-size: clamp(32px, 4.9vw, 56px); line-height: 1.05; letter-spacing: -0.03em; font-weight: 700; text-wrap: balance; }
    h1 em { font-style: normal; background: linear-gradient(92deg, #ff8f6b 0%, #ffd28a 48%, #a78bfa 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
    .hero-sub { margin: 0; max-width: 54ch; opacity: 0.82; font-size: 15.5px; }
    .search-bar {
      display: flex; align-items: center; gap: 8px;
      padding: 6px 6px 6px 16px; border-radius: 999px;
      background: var(--surface); color: var(--ink);
      border: 1px solid rgba(255,255,255,0.22);
      box-shadow: 0 22px 50px -20px rgba(0, 0, 0, 0.65);
    }
    .search-bar input { flex: 1; min-width: 0; border: 0; background: transparent; padding: 11px 0; font-size: 15px; outline: none; }
    .btn {
      border: 0; border-radius: 999px; padding: 10px 18px;
      cursor: pointer; font-weight: 600; font-size: 14px; text-decoration: none;
      display: inline-flex; align-items: center; justify-content: center; gap: 6px;
      transition: transform .18s ease, box-shadow .18s ease, background .18s ease;
      white-space: nowrap;
    }
    .btn:active { transform: scale(0.97); }
    .btn.primary { background: linear-gradient(135deg, var(--brand), var(--brand-2)); color: #fff; box-shadow: 0 12px 24px -10px var(--brand); }
    .btn.violet { background: linear-gradient(135deg, var(--violet), #9f67ff); color: #fff; box-shadow: 0 12px 24px -10px var(--violet); }
    .btn.ghost { background: transparent; border: 1px solid var(--line); color: var(--ink); }
    .btn.ghost:hover { border-color: var(--brand); }
    .intents { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
    .intent-chip {
      border: 1px solid rgba(255,255,255,0.16);
      background: rgba(255,255,255,0.06);
      color: rgba(255,255,255,0.92);
      padding: 5px 12px; border-radius: 999px; font-size: 12.5px; cursor: pointer;
      transition: background .2s ease, border-color .2s ease;
    }
    .intent-chip:hover { background: rgba(255,255,255,0.16); border-color: var(--brand-2); }

    .hero-side { display: grid; gap: 16px; grid-template-rows: 1.05fr 0.95fr; }
    .bento {
      border-radius: var(--r); padding: 20px 22px;
      background: var(--surface); border: 1px solid var(--line);
      box-shadow: var(--shadow-sm);
      display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
    }
    .bento-top { display: flex; justify-content: space-between; align-items: center; font-size: 13px; color: var(--muted); }
    .big-stat { font-size: clamp(34px, 3.6vw, 46px); font-weight: 800; line-height: 1; letter-spacing: -0.03em; }
    .big-stat small { font-family: "Hind Siliguri", sans-serif; font-size: 15px; font-weight: 600; color: var(--muted); margin-left: 4px; }
    .split-bars { display: grid; gap: 7px; }
    .sbar { display: grid; grid-template-columns: 74px 1fr 26px; align-items: center; gap: 8px; font-size: 12.5px; color: var(--muted); }
    .sbar-track { height: 7px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }
    .sbar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }
    .sbar-fill.gov { background: linear-gradient(90deg, var(--emerald), #34d399); }
    .sbar-fill.int { background: linear-gradient(90deg, var(--cobalt), #60a5fa); }
    .profile-pill-row { display: flex; flex-wrap: wrap; gap: 6px; }
    .skill-chip { font-size: 12px; padding: 3px 9px; border-radius: 999px; background: var(--violet-soft); color: var(--violet); font-weight: 600; }
    .mini-btn { border: 1px solid var(--line); background: var(--surface-2); border-radius: 999px; padding: 3px 10px; font-size: 12px; cursor: pointer; color: var(--muted); }
    .note { margin: 12px 4px 0; font-size: 12.5px; color: var(--muted); }

    .dock {
      margin-top: 16px; padding: 12px 14px; border-radius: var(--r);
      background: var(--glass); border: 1px solid var(--line);
      backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
      box-shadow: var(--shadow-sm);
      display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    }
    .seg { display: inline-flex; flex-wrap: wrap; padding: 3px; border-radius: 999px; background: var(--surface-2); border: 1px solid var(--line); }
    .seg button { border: 0; background: transparent; padding: 7px 13px; border-radius: 999px; cursor: pointer; font-size: 13.5px; color: var(--muted); font-weight: 500; transition: background .2s ease, color .2s ease; }
    .seg button[aria-pressed="true"] { background: var(--ink); color: var(--bg); }
    .select { appearance: none; padding: 8px 26px 8px 13px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); font-size: 13.5px; cursor: pointer; }
    .result-count { margin-left: auto; font-size: 13px; color: var(--muted); padding-inline: 6px; }

    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 16px; padding-block: 18px 40px; }
    .card {
      position: relative; overflow: hidden;
      display: flex; flex-direction: column; gap: 13px;
      padding: 22px; border-radius: var(--r);
      background: var(--surface); border: 1px solid var(--line);
      box-shadow: var(--shadow-sm); cursor: pointer;
      transition: transform .24s cubic-bezier(.2,.8,.2,1), border-color .24s ease, box-shadow .24s ease;
    }
    .card::before {
      content: ""; position: absolute; inset: 0; pointer-events: none; opacity: 0;
      background: radial-gradient(360px circle at var(--mx, 50%) var(--my, 50%), var(--brand-soft), transparent 45%);
      transition: opacity .25s ease;
    }
    .card:hover { transform: translateY(-4px); border-color: color-mix(in srgb, var(--brand) 48%, var(--line)); box-shadow: var(--shadow-lg); }
    .card:hover::before { opacity: 1; }
    .card > * { position: relative; z-index: 1; }
    .card-top { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
    .avatar { width: 46px; height: 46px; border-radius: 14px; display: grid; place-items: center; font-weight: 800; font-size: 19px; background: var(--surface-2); border: 1px solid var(--line); }
    .match-pill { font-size: 11.5px; font-weight: 700; padding: 4px 10px; border-radius: 999px; background: var(--emerald-soft); color: var(--emerald); }
    .match-pill.mid { background: var(--amber-soft); color: var(--amber); }
    .cmp-btn { width: 34px; height: 34px; border-radius: 50%; border: 1px solid var(--line); background: transparent; cursor: pointer; font-size: 14px; color: var(--muted); display: grid; place-items: center; }
    .cmp-btn[aria-pressed="true"] { background: var(--violet-soft); border-color: transparent; color: var(--violet); }
    .card h3 { margin: 0; font-size: 19px; line-height: 1.3; }
    .card h3 a { text-decoration: none; }
    .org { font-size: 13.5px; color: var(--muted); margin-top: 2px; }
    .salary-row { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
    .salary { font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }
    .salary small { font-family: "Hind Siliguri", sans-serif; font-size: 12.5px; color: var(--muted); font-weight: 500; }
    .sal-meter { width: 76px; height: 6px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }
    .sal-meter i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }
    .tags { display: flex; flex-wrap: wrap; gap: 6px; }
    .tag { font-size: 12px; padding: 3px 10px; border-radius: 999px; background: var(--surface-2); color: var(--muted); border: 1px solid var(--line); }
    .tag.gov { background: var(--emerald-soft); color: var(--emerald); border-color: transparent; font-weight: 600; }
    .tag.hot { background: var(--brand-soft); color: var(--brand); border-color: transparent; font-weight: 600; }
    .tag.int { background: var(--cobalt-soft); color: var(--cobalt); border-color: transparent; font-weight: 600; }
    .card-foot { margin-top: auto; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 13px; color: var(--muted); }
    .badge { font-family: "JetBrains Mono", monospace; font-size: 11.5px; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: var(--surface-2); }
    .badge.soon { background: var(--brand-soft); color: var(--brand); }
    .badge.past { opacity: 0.5; }
    .apply-mini { font-size: 12px; padding: 4px 10px; border-radius: 999px; background: var(--brand-soft); color: var(--brand); text-decoration: none; font-weight: 600; }

    .timeline { display: grid; gap: 20px; padding-block: 18px 40px; }
    .t-group { display: grid; gap: 10px; }
    .t-head { display: flex; align-items: center; gap: 10px; font-size: 15px; font-weight: 700; }
    .t-head span { font-size: 12px; padding: 2px 9px; border-radius: 999px; background: var(--surface-2); color: var(--muted); }
    .t-row { display: grid; grid-template-columns: 115px 1fr auto; align-items: center; gap: 16px; padding: 16px 20px; border-radius: 18px; background: var(--surface); border: 1px solid var(--line); cursor: pointer; transition: border-color .2s ease, transform .2s ease; }
    .t-row:hover { border-color: var(--brand); transform: translateX(3px); }

    .insights { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; padding-block: 18px 40px; }
    .chart-card { background: var(--surface); border: 1px solid var(--line); border-radius: var(--r); padding: 24px; box-shadow: var(--shadow-sm); display: grid; gap: 15px; }
    .chart-card h3 { margin: 0; font-size: 18px; }
    .h-bar { display: grid; grid-template-columns: 130px 1fr 64px; align-items: center; gap: 10px; font-size: 13.5px; }
    .h-track { height: 10px; border-radius: 999px; background: var(--surface-2); overflow: hidden; }
    .h-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--brand), var(--brand-2)); }
    .empty { grid-column: 1 / -1; text-align: center; padding: 56px 20px; border-radius: var(--r); border: 1px dashed var(--line-strong); background: var(--surface); color: var(--muted); }

    .compare-tray {
      position: fixed; left: 50%; bottom: 20px; transform: translateX(-50%) translateY(150%);
      z-index: 45; display: flex; align-items: center; gap: 12px;
      padding: 10px 14px 10px 18px; border-radius: 999px;
      background: var(--hero-bg); color: var(--hero-fg);
      border: 1px solid rgba(255,255,255,0.14);
      box-shadow: var(--shadow-lg);
      transition: transform .3s cubic-bezier(.2,.8,.2,1);
    }
    .compare-tray.show { transform: translateX(-50%) translateY(0); }

    dialog { border: 1px solid var(--line); padding: 0; border-radius: 26px; background: var(--surface); color: var(--ink); width: min(680px, calc(100vw - 24px)); max-height: 88dvh; box-shadow: var(--shadow-lg); }
    dialog::backdrop { background: rgba(5, 7, 12, 0.68); backdrop-filter: blur(8px); }
    .sheet { padding: 26px; display: grid; gap: 16px; }
    .sheet h2 { margin: 0; font-size: 24px; line-height: 1.2; }
    .sheet p { margin: 0; color: var(--muted); }
    .kv { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .kv div { padding: 12px 14px; border-radius: 16px; background: var(--surface-2); font-size: 12.5px; color: var(--muted); }
    .kv b { display: block; color: var(--ink); font-size: 15px; margin-top: 2px; }
    .req { margin: 0; padding: 0; list-style: none; display: grid; gap: 8px; }
    .req li { padding: 10px 14px; border-radius: 12px; background: var(--surface-2); font-size: 14px; }
    .rem-box { padding: 14px; border-radius: 18px; background: var(--surface-2); display: grid; gap: 10px; }
    .cover-area { width: 100%; min-height: 180px; resize: vertical; border-radius: 14px; border: 1px solid var(--line-strong); background: var(--bg); padding: 10px 12px; outline: none; line-height: 1.6; }
    .actions { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }
    .skill-check { display: flex; flex-wrap: wrap; gap: 6px; }
    .sc-ok { background: var(--emerald-soft); color: var(--emerald); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
    .sc-miss { background: var(--amber-soft); color: var(--amber); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
    .cmp-table { width: 100%; border-collapse: collapse; font-size: 14px; }
    .cmp-table th, .cmp-table td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--line); }
    .cmp-table th { color: var(--muted); font-weight: 600; width: 110px; }
    .cmd-list { display: grid; gap: 6px; max-height: 320px; overflow-y: auto; }
    .cmd-item { width: 100%; text-align: left; border: 1px solid transparent; background: var(--surface-2); border-radius: 12px; padding: 10px 14px; cursor: pointer; display: flex; justify-content: space-between; align-items: center; }
    .cmd-item:hover { border-color: var(--brand); }
    .profile-grid { display: flex; flex-wrap: wrap; gap: 8px; }
    .p-chip { border: 1px solid var(--line-strong); background: var(--surface-2); padding: 6px 13px; border-radius: 999px; cursor: pointer; font-size: 13px; }
    .p-chip[aria-pressed="true"] { background: var(--violet-soft); color: var(--violet); border-color: var(--violet); font-weight: 600; }
    footer { padding: 20px 0 28px; text-align: center; color: var(--muted); font-size: 13px; border-top: 1px solid var(--line); }

    @media (max-width: 980px) { .insights { grid-template-columns: 1fr; } }
    @media (max-width: 860px) {
      .hero { grid-template-columns: 1fr; }
      .hero-side { grid-template-rows: auto; grid-template-columns: 1fr 1fr; }
      .t-row { grid-template-columns: 1fr auto; }
    }
    @media (max-width: 580px) {
      .hero-side, .kv { grid-template-columns: 1fr; }
      .beta-tag, .cmd-trigger .label-text, .cv-link .cv-text { display: none; }
      .result-count { width: 100%; margin-left: 0; }
      .t-row { grid-template-columns: 1fr; gap: 8px; }
    }
    @media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }
  </style>
</head>
<body>
  <div class="aurora" aria-hidden="true"><span></span><span></span><span></span></div>

  <header class="nav wrap">
    <div class="nav-shell">
      <div class="logo" aria-hidden="true">C</div>
      <div class="brand-name">ChakriDak.com</div>
      <span class="beta-tag">OS v6 Ultra</span>
      <button class="cmd-trigger" id="cmdBtn" type="button" aria-label="কমান্ড প্যালেট খুলুন">
        <span>⌕</span>
        <span class="label-text">দ্রুত খুঁজুন বা অ্যাকশন...</span>
        <span class="kbd">Ctrl+K</span>
      </button>
      <a class="btn ghost cv-link" href="/cv/" title="সিভি বানান"><span>📄</span><span class="cv-text">সিভি</span></a>
      <button class="icon-btn" id="profileBtn" type="button" aria-label="আমার স্কিল প্রোফাইল" title="স্কিল প্রোফাইল সেট করুন">✦</button>
      <button class="icon-btn" id="notifBtn" type="button" aria-label="নোটিফিকেশন" title="সর্বশেষ আপডেট">🔔<span class="notif-dot"></span></button>
      <button class="icon-btn" id="themeBtn" type="button" aria-label="থিম বদলান" title="লাইট/ডার্ক থিম">◐</button>
    </div>
  </header>

  <main class="wrap">
    <div class="ticker-wrap" aria-label="সর্বশেষ আপডেট">
      <span class="ticker-label">LIVE</span>
      <div class="ticker-track" id="tickerTrack"></div>
    </div>

    <section class="hero">
      <div class="hero-main">
        <div class="hero-grid-bg" aria-hidden="true"></div>
        <div>
          <div class="live-badge"><span class="pulse" aria-hidden="true"></span> ChakriDak.com • OS v6 Ultra</div>
          <h1>বাংলাদেশের <em>সবচেয়ে আধুনিক</em><br>ক্যারিয়ার প্ল্যাটফর্ম</h1>
          <p class="hero-sub">ডাইনামিক স্কিল ম্যাচিং, এক ক্লিকে বাংলা/ইংরেজি কভার লেটার জেনারেটর, ৩টি চাকরি তুলনা, টাইমলাইন ও অ্যানালিটিক্স। সর্বশেষ আপডেট: __UPD__</p>
        </div>
        <div>
          <form class="search-bar" id="searchForm">
            <span aria-hidden="true">⌕</span>
            <input id="q" type="search" placeholder="পদবি, প্রতিষ্ঠান, ক্যাটাগরি বা জেলা লিখুন..." autocomplete="off" aria-label="চাকরি খুঁজুন">
            <button class="btn primary" type="submit">খুঁজুন</button>
          </form>
          <div class="intents" aria-label="দ্রুত ফিল্টার">
            <button class="intent-chip" type="button" data-intent="gov">★ সরকারি চাকরি</button>
            <button class="intent-chip" type="button" data-intent="remote">⚡ আইটি ও রিমোট</button>
            <button class="intent-chip" type="button" data-intent="high">৳ ৫০ হাজার+ বেতন</button>
            <button class="intent-chip" type="button" data-intent="intern">◎ ইন্টার্নশিপ</button>
          </div>
        </div>
      </div>

      <div class="hero-side">
        <div class="bento">
          <div class="bento-top">
            <span>সক্রিয় বিজ্ঞপ্তি</span>
            <span class="mono" style="color:var(--brand)">LIVE FEED</span>
          </div>
          <div class="big-stat num-font" id="sTotal">__COUNT__<small>টি</small></div>
          <div class="split-bars" id="splitBars"></div>
        </div>
        <div class="bento">
          <div class="bento-top">
            <span>আপনার স্কিল প্রোফাইল</span>
            <button class="mini-btn" type="button" id="editSkillQuick">এডিট করুন</button>
          </div>
          <div class="profile-pill-row" id="activeSkillsPreview"></div>
        </div>
      </div>
    </section>

    <p class="note">* যেকোনো চাকরিতে ক্লিক করে <strong>«কভার লেটার তৈরি করুন»</strong> ও সরাসরি মূল সোর্সে আবেদন করতে পারবেন।</p>

    <section class="dock" aria-label="কন্ট্রোল ডক">
      <div class="seg" id="viewSeg" role="group" aria-label="ভিউ মোড">
        <button type="button" data-view="grid" aria-pressed="true">বোর্ড</button>
        <button type="button" data-view="timeline" aria-pressed="false">টাইমলাইন</button>
        <button type="button" data-view="insights" aria-pressed="false">অ্যানালিটিক্স</button>
      </div>
      <div class="seg" id="typeSeg" role="group" aria-label="চাকরির ধরন"></div>
      <select class="select" id="catSelect" aria-label="ক্যাটাগরি"></select>
      <select class="select" id="districtSelect" aria-label="জেলা"></select>
      <select class="select" id="sortSelect" aria-label="সাজান">
        <option value="match">ম্যাচ স্কোর (সেরা আগে)</option>
        <option value="due">শেষ তারিখ (নিকটতম)</option>
        <option value="newest">সর্বশেষ প্রকাশিত</option>
        <option value="salary">বেতন (বেশি থেকে কম)</option>
      </select>
      <span class="result-count mono" id="count"></span>
    </section>

    <section id="main" aria-live="polite">__INITIAL_HTML__</section>
  </main>

  <div class="compare-tray" id="cmpTray" role="region" aria-label="তুলনা ট্রে">
    <span id="cmpText" style="font-size:13.5px">০টি নির্বাচিত</span>
    <button class="btn primary" type="button" id="openCmpBtn" style="padding:7px 14px;font-size:13px">তুলনা করুন</button>
    <button class="btn ghost" type="button" id="clearCmpBtn" style="padding:7px 12px;font-size:12px;color:#fff;border-color:rgba(255,255,255,0.2)">মুছুন</button>
  </div>

  <footer>© 2026 ChakriDak.com. All rights reserved. | তথ্য সরাসরি মূল সোর্স থেকে সংগৃহীত। আবেদনের আগে মূল বিজ্ঞপ্তি যাচাই করুন।</footer>

  <dialog id="dlg"><div class="sheet" id="sheetBody"></div></dialog>
  <dialog id="coverDlg"><div class="sheet" id="coverBody"></div></dialog>
  <dialog id="cmpDlg"><div class="sheet" id="cmpBody"></div></dialog>
  <dialog id="profileDlg"><div class="sheet" id="profileBody"></div></dialog>
  <dialog id="notifDlg"><div class="sheet" id="notifBody"></div></dialog>
  <dialog id="cmdDlg">
    <div class="sheet">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <strong style="font-size:15px">কমান্ড প্যালেট</strong>
        <button class="btn ghost" type="button" id="closeCmd" style="padding:4px 10px;font-size:12px">ESC</button>
      </div>
      <input id="cmdInput" type="search" placeholder="চাকরি খুঁজুন বা অ্যাকশন লিখুন..." style="width:100%;padding:12px 14px;border-radius:14px;border:1px solid var(--line-strong);background:var(--bg);outline:none">
      <div class="cmd-list" id="cmdList"></div>
    </div>
  </dialog>

  <script>
    const TODAY = new Date();
    const JOBS = __CLIENT_JOBS__;
    const ALL_SKILLS = ["ব্যাংক", "শিক্ষক", "অফিস", "ইঞ্জিনিয়ার", "সফটওয়্যার", "ডেভেলপার", "সেলস", "মার্কেটিং", "হিসাব", "অ্যাকাউন্ট", "স্বাস্থ্য", "নার্স", "পুলিশ", "সেনা", "এনজিও", "ড্রাইভার", "রিসেপশন", "ডেটা", "কম্পিউটার", "রিমোট", "স্নাতক", "স্নাতকোত্তর", "ডিপ্লোমা", "এসএসসি", "Excel"];
    const TYPES = ["সব", "সরকারি", "বেসরকারি", "ইন্টার্নশিপ"];
    const CATEGORIES = ["সব ক্যাটাগরি", ...new Set(JOBS.map(j => j.cat))];
    const DISTRICTS = ["সব জেলা", ...new Set(JOBS.map(j => j.district))];
    const BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"];
    const HAS_SALARY = JOBS.some(j => j.salaryMax > 0);

    const state = { view: "grid", type: "সব", cat: "সব ক্যাটাগরি", district: "সব জেলা", sort: "match", q: "", minSal: 0 };
    let compareIds = [];
    let userSkills = [];
    try { const s = JSON.parse(localStorage.getItem("chakridak-skills")); if (Array.isArray(s)) userSkills = s; } catch {}
    const persistSkills = () => { try { localStorage.setItem("chakridak-skills", JSON.stringify(userSkills)); } catch {} };

    const bn = s => String(s).replace(/\d/g, d => "০১২৩৪৫৬৭৮৯"[d]);
    const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    const dueLabel = iso => { if (!iso) return "চলমান"; const [y, m, d] = iso.split("-").map(Number); return `${bn(d)} ${BN_MONTHS[m - 1]} ${bn(y)}`; };
    const daysLeft = iso => {
      if (!iso) return Infinity;
      const [y, m, d] = iso.split("-").map(Number);
      const due = new Date(y, m - 1, d);
      const today = new Date(TODAY.getFullYear(), TODAY.getMonth(), TODAY.getDate());
      return Math.round((due - today) / 86400000);
    };
    const countdown = n => n === Infinity ? { text: "চলমান", cls: "" } : n < 0 ? { text: "শেষ", cls: "past" } : n === 0 ? { text: "আজই শেষ", cls: "soon" } : { text: `${bn(n)} দিন বাকি`, cls: n <= 10 ? "soon" : "" };
    const typeClass = t => t === "সরকারি" ? "gov" : t === "ইন্টার্নশিপ" ? "int" : "hot";

    function computeMatch(job) {
      if (!userSkills.length) return 100;
      const hay = `${job.title} ${job.cat} ${job.org} ${(job.tags || []).join(" ")}`.toLowerCase();
      const hits = userSkills.filter(s => hay.includes(s.toLowerCase())).length;
      return Math.round((hits / userSkills.length) * 100);
    }

    function calLink(j, daysBefore) {
      if (!j.due) return "#";
      const [y, m, d] = j.due.split("-").map(Number);
      const dt = new Date(Date.UTC(y, m - 1, d));
      dt.setUTCDate(dt.getUTCDate() - daysBefore);
      const ymd = dt.toISOString().slice(0, 10).replace(/-/g, "");
      const text = encodeURIComponent(`আবেদনের শেষ ${bn(daysBefore)} দিন বাকি: ${j.title}`);
      const details = encodeURIComponent(`${j.org}। শেষ তারিখ: ${dueLabel(j.due)}। লিংক: ${j.url}`);
      return `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${text}&dates=${ymd}T090000/${ymd}T093000&details=${details}&ctz=Asia/Dhaka`;
    }

    function renderTicker() {
      const top = JOBS.slice(0, 6);
      if (!top.length) { document.getElementById("tickerTrack").innerHTML = "<span>কোনো চাকরি নেই</span>"; return; }
      const items = top.map(j => `<span><strong>${esc(j.title)}</strong> (${esc(j.district)}) — ${esc(j.type)}</span>`).join("<span>•</span>");
      document.getElementById("tickerTrack").innerHTML = `${items}<span>•</span>${items}`;
    }

    function filteredJobs() {
      const q = state.q.trim().toLowerCase();
      const list = JOBS.filter(j =>
        (state.type === "সব" || j.type === state.type) &&
        (state.cat === "সব ক্যাটাগরি" || j.cat === state.cat) &&
        (state.district === "সব জেলা" || j.district === state.district) &&
        (!state.minSal || !HAS_SALARY || j.salaryMax >= state.minSal) &&
        (!q || [j.title, j.org, j.cat, j.district, ...(j.tags || [])].join(" ").toLowerCase().includes(q))
      );
      if (state.sort === "salary") return [...list].sort((a, b) => b.salaryMax - a.salaryMax);
      if (state.sort === "match") return [...list].sort((a, b) => computeMatch(b) - computeMatch(a));
      if (state.sort === "newest") return [...list].sort((a, b) => b.id - a.id);
      const rank = j => { const n = daysLeft(j.due); return n === Infinity ? 1e6 : (n < 0 ? 1e9 : Math.min(n, 1e8)); };
      return [...list].sort((a, b) => rank(a) - rank(b));
    }

    function renderStats() {
      const total = JOBS.length || 1;
      const gov = JOBS.filter(j => j.type === "সরকারি").length;
      const pvt = JOBS.filter(j => j.type === "বেসরকারি").length;
      const intern = JOBS.filter(j => j.type === "ইন্টার্নশিপ").length;
      document.getElementById("sTotal").innerHTML = `${bn(JOBS.length)}<small>টি</small>`;
      document.getElementById("splitBars").innerHTML = `
        <div class="sbar"><span>সরকারি</span><div class="sbar-track"><div class="sbar-fill gov" style="width:${(gov/total)*100}%"></div></div><b class="mono">${bn(gov)}</b></div>
        <div class="sbar"><span>বেসরকারি</span><div class="sbar-track"><div class="sbar-fill" style="width:${(pvt/total)*100}%"></div></div><b class="mono">${bn(pvt)}</b></div>
        <div class="sbar"><span>ইন্টার্নশিপ</span><div class="sbar-track"><div class="sbar-fill int" style="width:${(intern/total)*100}%"></div></div><b class="mono">${bn(intern)}</b></div>`;
      document.getElementById("activeSkillsPreview").innerHTML = userSkills.length
        ? userSkills.slice(0, 4).map(s => `<span class="skill-chip">${esc(s)}</span>`).join("") + (userSkills.length > 4 ? `<span class="skill-chip">+${bn(userSkills.length - 4)}</span>` : "")
        : `<span style="font-size:12.5px;color:var(--muted)">এখনো সেট করা হয়নি — ✦ চাপুন</span>`;
    }

    function renderDock() {
      document.querySelectorAll("#viewSeg [data-view]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.view === state.view)));
      document.getElementById("typeSeg").innerHTML = TYPES.map(v => `<button type="button" data-type="${esc(v)}" aria-pressed="${state.type === v}">${esc(v)}</button>`).join("");
      document.getElementById("catSelect").innerHTML = CATEGORIES.map(c => `<option ${c === state.cat ? "selected" : ""}>${esc(c)}</option>`).join("");
      document.getElementById("districtSelect").innerHTML = DISTRICTS.map(d => `<option ${d === state.district ? "selected" : ""}>${esc(d)}</option>`).join("");
      document.getElementById("sortSelect").value = state.sort;
    }

    function updateCompareTray() {
      const tray = document.getElementById("cmpTray");
      document.getElementById("cmpText").textContent = `${bn(compareIds.length)}টি চাকরি তুলনায়`;
      tray.classList.toggle("show", compareIds.length > 0);
    }

    function cardHTML(j) {
      const c = countdown(daysLeft(j.due));
      const isCmp = compareIds.includes(j.id);
      const match = computeMatch(j);
      const hasSal = j.salaryMax > 0;
      const pct = hasSal ? Math.min(100, Math.round((j.salaryMax / 95) * 100)) : 55;
      return `
        <article class="card" data-id="${j.id}" tabindex="0" role="button" aria-label="${esc(j.title)} বিস্তারিত">
          <div class="card-top">
            <div class="avatar" aria-hidden="true">${esc(j.logo)}</div>
            <div style="display:flex;align-items:center;gap:6px">
              <span class="match-pill mono ${match < 60 ? 'mid' : ''}">${userSkills.length ? bn(match) + '% ম্যাচ' : 'নতুন'}</span>
              <button class="cmp-btn" type="button" data-cmp="${j.id}" aria-pressed="${isCmp}" title="তুলনায় যোগ করুন" aria-label="তুলনায় যোগ করুন">⇄</button>
            </div>
          </div>
          <div>
            <h3><a href="${esc(j.url)}" target="_blank" rel="nofollow noopener noreferrer" onclick="event.stopPropagation()">${esc(j.title)}</a></h3>
            <div class="org">${esc(j.org)}</div>
          </div>
          <div class="salary-row">
            <div class="salary num-font">${hasSal ? '৳' + bn(j.salary) + ' <small>' + esc(j.unit) + '/মাস</small>' : '<span style="font-size:15px;color:var(--muted)">' + esc(j.salary) + '</span>'}</div>
            <div class="sal-meter" title="তথ্য"><i style="width:${pct}%"></i></div>
          </div>
          <div class="tags">
            <span class="tag ${typeClass(j.type)}">${esc(j.type)}</span>
            <span class="tag">${esc(j.cat)}</span>
            <span class="tag">${esc(j.district)}</span>
            ${(j.tags || []).slice(0, 3).map(t => `<span class="tag">${esc(t)}</span>`).join("")}
          </div>
          <div class="card-foot">
            <span>${j.due ? 'শেষ ' + dueLabel(j.due) : 'প্রকাশ: ' + esc(j.ago || 'সম্প্রতি')}</span>
            <span style="display:flex;align-items:center;gap:6px">
              <span class="badge ${c.cls}">${j.due ? c.text : (j.hot ? 'নতুন' : esc(j.ago || 'চলমান'))}</span>
              <a class="apply-mini" href="${esc(j.url)}" target="_blank" rel="nofollow noopener noreferrer" onclick="event.stopPropagation()">আবেদন ↗</a>
            </span>
          </div>
        </article>`;
    }

    function renderInsights() {
      const catMap = {};
      JOBS.forEach(j => { catMap[j.cat] = (catMap[j.cat] || 0) + 1; });
      const catStats = Object.entries(catMap).map(([label, count]) => ({ label, count })).sort((a, b) => b.count - a.count);
      const maxCat = Math.max(1, ...catStats.map(x => x.count));

      const distMap = {};
      JOBS.forEach(j => { distMap[j.district] = (distMap[j.district] || 0) + 1; });
      const distStats = Object.entries(distMap).map(([label, count]) => ({ label, count })).sort((a, b) => b.count - a.count).slice(0, 12);
      const maxDist = Math.max(1, ...distStats.map(x => x.count));

      return `
        <div class="insights">
          <div class="chart-card">
            <h3>ক্যাটাগরি অনুযায়ী চাকরির সংখ্যা</h3>
            ${catStats.slice(0, 12).map(s => `
              <div class="h-bar">
                <span>${esc(s.label)}</span>
                <div class="h-track"><div class="h-fill" style="width:${Math.round((s.count / maxCat) * 100)}%"></div></div>
                <strong class="mono" style="text-align:right">${bn(s.count)}টি</strong>
              </div>`).join("")}
          </div>
          <div class="chart-card">
            <h3>জেলাভিত্তিক চাকরির ঘনত্ব (শীর্ষ ১২)</h3>
            ${distStats.map(s => `
              <div class="h-bar">
                <span>${esc(s.label)}</span>
                <div class="h-track"><div class="h-fill" style="width:${Math.round((s.count / maxDist) * 100)}%;background:linear-gradient(90deg,var(--emerald),#34d399)"></div></div>
                <strong class="mono" style="text-align:right">${bn(s.count)}টি</strong>
              </div>`).join("")}
          </div>
        </div>`;
    }

    function renderMain() {
      const main = document.getElementById("main");
      const countEl = document.getElementById("count");

      if (state.view === "insights") {
        countEl.textContent = "মার্কেট ওভারভিউ";
        main.innerHTML = renderInsights();
        return;
      }

      const list = filteredJobs();
      countEl.textContent = `${bn(list.length)}টি চাকরি`;

      if (!list.length) {
        main.innerHTML = `<div class="grid"><div class="empty"><p>এই ফিল্টারে কোনো চাকরি মেলেনি।</p><button class="btn ghost" type="button" id="resetBtn">সব ফিল্টার রিসেট</button></div></div>`;
        document.getElementById("resetBtn").onclick = resetAll;
        return;
      }

      if (state.view === "timeline") {
        const soon = list.filter(j => { const n = daysLeft(j.due); return n !== Infinity && n >= 0 && n <= 7; });
        const later = list.filter(j => { const n = daysLeft(j.due); return n !== Infinity && n > 7; });
        const active = list.filter(j => daysLeft(j.due) === Infinity);
        const past = list.filter(j => daysLeft(j.due) < 0);
        const groupHTML = (title, items) => items.length ? `
          <div class="t-group">
            <div class="t-head">${title} <span class="mono">${bn(items.length)}</span></div>
            ${items.map(j => {
              const c = countdown(daysLeft(j.due));
              const match = computeMatch(j);
              return `
                <div class="t-row" data-id="${j.id}">
                  <span class="badge ${c.cls}">${j.due ? c.text : 'চলমান'}</span>
                  <div>
                    <strong>${esc(j.title)}</strong>
                    <div style="font-size:13px;color:var(--muted)">${esc(j.org)} • ${esc(j.district)} • ${esc(j.cat)} • ${esc(j.ago)}</div>
                  </div>
                  <span class="match-pill mono ${match < 60 ? 'mid' : ''}">${userSkills.length ? bn(match) + '% ম্যাচ' : 'নতুন'}</span>
                </div>`;
            }).join("")}
          </div>` : "";
        main.innerHTML = `<div class="timeline">${groupHTML("দ্রুত শেষ হচ্ছে (৭ দিনের মধ্যে)", soon)}${groupHTML("আসন্ন সময়সীমা", later)}${groupHTML("চলমান (তারিখ নেই)", active)}${groupHTML("মেয়াদ শেষ", past)}</div>`;
        return;
      }

      main.innerHTML = `<div class="grid">${list.map(cardHTML).join("")}</div>`;
    }

    function render() { renderStats(); renderDock(); renderMain(); updateCompareTray(); }

    function resetAll() {
      Object.assign(state, { view: "grid", type: "সব", cat: "সব ক্যাটাগরি", district: "সব জেলা", sort: "match", q: "", minSal: 0 });
      document.getElementById("q").value = "";
      render();
    }

    const coverDlg = document.getElementById("coverDlg");
    function openCoverLetter(j) {
      const bnDraft = `বিষয়: ${j.title} পদে চাকরির জন্য আবেদন।

মহোদয়,
${j.org}-এ প্রকাশিত «${j.title}» পদের বিজ্ঞপ্তি দেখে আমি অত্যন্ত আগ্রহী। আমার দক্ষতা ও অভিজ্ঞতা${userSkills.length ? ` (${userSkills.join(", ")})` : ""} এই পদের চাহিদার সাথে সামঞ্জস্যপূর্ণ।

আমি বিশ্বাস করি, আমার কাজের প্রতি নিষ্ঠা ও দ্রুত শেখার মানসিকতা দিয়ে আপনার প্রতিষ্ঠানে কার্যকর ভূমিকা রাখতে পারবো। বিস্তারিত আলোচনার জন্য সাক্ষাৎকারের সুযোগ পেলে কৃতজ্ঞ থাকবো।

বিনীত নিবেদক,
[আপনার নাম]
ফোন: [আপনার মোবাইল নম্বর]`;
      const enDraft = `Subject: Application for ${j.title} at ${j.org}

Dear Hiring Manager,
I am excited to apply for the ${j.title} position at ${j.org}. ${userSkills.length ? `With my skills in ${userSkills.join(", ")}, ` : ""}I am confident in my ability to contribute effectively to your team.

I would welcome the opportunity to discuss how my background aligns with your goals. Thank you for your time and consideration.

Sincerely,
[Your Name]
Phone: [Your Phone Number]`;

      document.getElementById("coverBody").innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center">
          <h2>✦ কভার লেটার খসড়া</h2>
          <button class="btn ghost" type="button" id="closeCover">বন্ধ</button>
        </div>
        <p>${esc(j.title)} — ${esc(j.org)} এর জন্য তাৎক্ষণিক খসড়া।</p>
        <div class="seg" role="group" aria-label="ভাষা">
          <button type="button" id="clBn" aria-pressed="true">বাংলা</button>
          <button type="button" id="clEn" aria-pressed="false">English</button>
        </div>
        <textarea class="cover-area" id="coverText">${esc(bnDraft)}</textarea>
        <div class="actions">
          <button class="btn primary" type="button" id="copyCover">কপি করুন</button>
        </div>`;

      const txt = document.getElementById("coverText");
      document.getElementById("clBn").onclick = e => {
        txt.value = bnDraft;
        e.target.setAttribute("aria-pressed", "true");
        document.getElementById("clEn").setAttribute("aria-pressed", "false");
      };
      document.getElementById("clEn").onclick = e => {
        txt.value = enDraft;
        e.target.setAttribute("aria-pressed", "true");
        document.getElementById("clBn").setAttribute("aria-pressed", "false");
      };
      document.getElementById("copyCover").onclick = () => {
        navigator.clipboard?.writeText(txt.value);
        toast("কভার লেটার কপি হয়েছে");
      };
      document.getElementById("closeCover").onclick = () => coverDlg.close();
      coverDlg.showModal();
    }

    const dlg = document.getElementById("dlg");
    function openJob(id) {
      const j = JOBS.find(x => x.id === Number(id));
      if (!j) return;
      const c = countdown(daysLeft(j.due));
      const match = computeMatch(j);
      const skillGapHTML = (j.tags || []).map(t => (userSkills.length ? userSkills.includes(t) : false)
        ? `<span class="sc-ok">✓ ${esc(t)}</span>`
        : `<span class="sc-miss">+ ${esc(t)}</span>`).join("");

      document.getElementById("sheetBody").innerHTML = `
        <div style="display:flex;align-items:center;gap:12px">
          <div class="avatar" style="background:linear-gradient(135deg,var(--brand),var(--brand-2));color:#fff;border:0">${esc(j.logo)}</div>
          <div style="flex:1">
            <h2>${esc(j.title)}</h2>
            <p>${esc(j.org)}</p>
          </div>
          <span class="match-pill mono ${match < 60 ? 'mid' : ''}">${userSkills.length ? bn(match) + '% ম্যাচ' : 'নতুন'}</span>
        </div>
        <div class="kv">
          <div>বেতন<b>${j.salaryMax ? '৳' + bn(j.salary) + ' ' + esc(j.unit) : esc(j.salary)}</b></div>
          <div>কর্মস্থল<b>${esc(j.district)}</b></div>
          <div>ধরন ও ক্যাটাগরি<b>${esc(j.type)} • ${esc(j.cat)}</b></div>
          <div>শেষ তারিখ<b>${j.due ? dueLabel(j.due) + ' <span class="badge ' + c.cls + '">' + c.text + '</span>' : 'চলমান'}</b></div>
        </div>
        <div>
          <div style="font-size:12.5px;color:var(--muted);margin-bottom:6px">স্কিল ও ট্যাগ বিশ্লেষণ</div>
          <div class="skill-check">${skillGapHTML}</div>
        </div>
        <p>${esc(j.desc)}</p>
        <ul class="req">${(j.req || []).map(r => `<li>${esc(r)}</li>`).join("")}</ul>
        <div class="rem-box">
          <div style="font-size
