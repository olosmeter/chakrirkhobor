#!/usr/bin/env python3
"""চাকরির খবর - স্ক্র্যাপার
বাংলাদেশের সরকারি/বেসরকারি সাইট থেকে নতুন বিজ্ঞপ্তি সংগ্রহ করে jobs.json আপডেট করে।
- Gemini (GEMINI_API_KEY) থাকলে: ননজব লিংক বাদ + বাংলা শিরোনাম + ক্যাটাগরি
"""
import os, re, json, time, hashlib, sys
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin, urlparse, quote
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
import urllib3
from bs4 import BeautifulSoup

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BD_TZ = timezone(timedelta(hours=6))
KEEP_DAYS = 30
MAX_PER_SOURCE = 80
MAX_GEMINI_CALLS = 8
# flash-lite: সবচেয়ে দ্রুত ও হালকা, শিরোনাম/ক্যাটাগরির মতো কাজের জন্য আদর্শ; বাকিগুলো ফলব্যাক
GEMINI_MODELS = [os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite",
                 "gemini-3.8-flash", "gemini-3.6-flash"]
GEMINI_DOWN = False
GEMINI_WAITED = False  # মিনিট-সীমা (429) এলে এই রানে একবারই অপেক্ষা
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "bn,en;q=0.8",
}

# ---------------------------------------------------------------- সোর্স তালিকা
# নতুন সাইট যোগ করতে শুধু একটা লাইন যোগ করুন।
SOURCES = [
    # ---- সরকারি ----
    {"name": "Teletalk সরকারি চাকরি", "type": "govt", "url": "https://alljobs.teletalk.com.bd/"},
    {"name": "BPSC", "type": "govt", "url": "https://www.bpsc.gov.bd/site/view/notices"},
    {"name": "NTRCA (শিক্ষক নিয়োগ)", "type": "govt", "url": "https://ntrca.gov.bd/"},
    {"name": "মাধ্যমিক ও উচ্চশিক্ষা", "type": "govt", "url": "https://dshe.gov.bd/site/view/notices"},
    {"name": "জনপ্রশাসন মন্ত্রণালয়", "type": "govt", "url": "https://mopa.gov.bd/site/view/notices"},
    {"name": "স্বাস্থ্য অধিদপ্তর (DGHS)", "type": "govt", "url": "https://dghs.gov.bd/site/view/notices"},
    {"name": "মন্ত্রিপরিষদ বিভাগ", "type": "govt", "url": "https://cabinet.gov.bd/site/view/notices"},
    # ---- আরও সরকারি/সরকারি-মালিকানার প্রতিষ্ঠান (হোমপেজের নিয়োগ লিংক থেকে) ----
    {"name": "বাংলাদেশ ব্যাংক", "type": "govt", "url": "https://www.bb.org.bd/"},
    {"name": "জনপ্রশাসন (DPE)", "type": "govt", "url": "https://www.dpe.gov.bd/"},
    {"name": "কাস্টমস (NBR)", "type": "govt", "url": "https://customs.gov.bd/"},
    {"name": "পুলিশ", "type": "govt", "url": "https://www.police.gov.bd/"},
    {"name": "বাংলাদেশ রেলওয়ে", "type": "govt", "url": "https://www.railway.gov.bd/"},
    {"name": "ডাক বিভাগ", "type": "govt", "url": "https://www.dop.gov.bd/"},
    {"name": "নির্বাচন কমিশন", "type": "govt", "url": "https://www.ecs.gov.bd/"},
    {"name": "শিক্ষা মন্ত্রণালয়", "type": "govt", "url": "https://www.moedu.gov.bd/"},
    {"name": "বিটিআরসি", "type": "govt", "url": "https://www.btrc.gov.bd/"},
    {"name": "রাজউক", "type": "govt", "url": "https://www.rajuk.gov.bd/"},
    {"name": "বিএসসিআইসি", "type": "govt", "url": "https://www.bscic.gov.bd/"},
    {"name": "বিদ্যুৎ উন্নয়ন বোর্ড (BPDB)", "type": "govt", "url": "https://www.bpdb.gov.bd/"},
    {"name": "সোনালী ব্যাংক", "type": "govt", "url": "https://www.sonalibank.com.bd/"},
    {"name": "কৃষি ব্যাংক", "type": "govt", "url": "https://www.krishibank.org.bd/"},
    {"name": "অগ্রণী ব্যাংক", "type": "govt", "url": "https://www.agranibank.org/"},
    {"name": "রূপালী ব্যাংক", "type": "govt", "url": "https://www.rupalibank.org/"},
    # ---- সরকারি বিশ্ববিদ্যালয় ও ইউজিসি ----
    {"name": "ইউজিসি", "type": "govt", "url": "https://www.ugc.gov.bd/"},
    {"name": "ঢাকা বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.du.ac.bd/"},
    {"name": "বুয়েট", "type": "govt", "url": "https://www.buet.ac.bd/"},
    {"name": "রাজশাহী বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.ru.ac.bd/"},
    {"name": "জাহাঙ্গীরনগর বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.ju.ac.bd/"},
    {"name": "চট্টগ্রাম বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.cu.ac.bd/"},
    {"name": "খুলনা বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.ku.ac.bd/"},
    {"name": "বাংলাদেশ প্রকৌশল বিশ্ববিদ্যালয় (কুয়েট)", "type": "govt", "url": "https://www.kuet.ac.bd/"},
    {"name": "চুয়েট", "type": "govt", "url": "https://www.cuet.ac.bd/"},
    {"name": "সিলেট বিজ্ঞান ও প্রযুক্তি বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.sust.edu/"},
    {"name": "বাংলাদেশ কৃষি বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.bau.edu.bd/"},
    {"name": "শেরেবাংলা কৃষি বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.sau.edu.bd/"},
    {"name": "বঙ্গবন্ধু শেখ মুজিব মেডিকেল বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.bsmmu.edu.bd/"},
    {"name": "বরিশাল বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.bu.ac.bd/"},
    {"name": "রবীন্দ্র বিশ্ববিদ্যালয়", "type": "govt", "url": "https://www.rbu.ac.bd/"},
    # ---- বেসরকারি ----
    {"name": "Bdjobs", "type": "private", "js": True, "url": "https://www.bdjobs.com/"},
    {"name": "Bdjobs জব তালিকা", "type": "private", "js": True, "url": "https://bdjobs.com/h/jobs"},
    {"name": "Skill.Jobs", "type": "private", "js": True, "url": "https://www.skill.jobs/"},
    {"name": "Shomvob", "type": "private", "js": True, "url": "https://shomvob.co/"},
    # ---- সংকলন ও অন্যান্য জব সাইট (সরকারি+বেসরকারি মিশ্র) ----
    {"name": "BD Jobs Today", "type": "mixed", "feed": True, "url": "https://bdjobstoday.com/"},
    {"name": "eJobs Circular", "type": "mixed", "feed": True, "url": "https://ejobscircular.com/"},
    {"name": "JagoJobs", "type": "private", "url": "https://www.jagojobs.com/"},
    {"name": "eJobs.com.bd", "type": "private", "url": "https://ejobs.com.bd/"},
    {"name": "NRB Jobs", "type": "private", "url": "https://nrbjobs.com/"},
    {"name": "RMG Jobs", "type": "private", "url": "https://rmgjobs.com/"},
    # ---- পত্রিকার চাকরি বিভাগ ----
    # ---- আরও সংকলন ----
    {"name": "BD Govt Job", "type": "mixed", "feed": True, "url": "https://bdgovtjob.net/"},
]


def _gnews(name, domain, kind="mixed"):
    """পত্রিকার সাইট ব্লক করলেও Google News RSS দিয়ে ওই পত্রিকার নিয়োগ খবর পাওয়া যায়।"""
    q = f"নিয়োগ বিজ্ঞপ্তি site:{domain} when:14d"
    url = "https://news.google.com/rss/search?q=" + quote(q) + "&hl=bn&gl=BD&ceid=BD:bn"
    return {"name": name, "type": kind, "url": url, "rss": True, "nb": True, "need_job": True}


SOURCES += [_gnews(n, d) for n, d in [
    ("প্রথম আলো", "prothomalo.com"), ("কালের কণ্ঠ", "kalerkantho.com"), ("যুগান্তর", "jugantor.com"),
    ("ইত্তেফাক", "ittefaq.com.bd"), ("সমকাল", "samakal.com"), ("বাংলাদেশ প্রতিদিন", "bd-pratidin.com"),
    ("নয়া দিগন্ত", "dailynayadiganta.com"), ("জাগো নিউজ", "jagonews24.com"),
    ("বাংলা ট্রিবিউন", "banglatribune.com"), ("ঢাকা পোস্ট", "dhakapost.com"),
    ("বিডিনিউজ২৪", "bangla.bdnews24.com"), ("আজকের পত্রিকা", "ajkerpatrika.com"),
    ("মানবজমিন", "mzamin.com"), ("জনকণ্ঠ", "dailyjanakantha.com"),
    ("আমাদের সময়", "dainikamadershomoy.com"), ("রাইজিংবিডি", "risingbd.com"), ("কালবেলা", "kalbela.com"),
]]
SRC_TYPE = {s["name"]: s["type"] for s in SOURCES}

JOB_RE = re.compile(
    r"নিয়োগ|বিজ্ঞপ্তি|চাকরি|চাকুরি|পদে|লোকবল|আবেদন|সার্কুলার|"
    r"recruit|circular|vacanc|career|job|hiring|position|apply|opening|"
    r"manager|officer|engineer|executive|assistant|teacher|lecturer",
    re.I,
)
# সরকারি (gov.bd) নোটিশ পেজের জন্য কড়া নিয়ম: শিরোনামেই নিয়োগের শব্দ থাকতে হবে
STRICT_RE = re.compile(
    r"নিয়োগ|পদে|লোকবল|জনবল|চাকরি|চাকুরি|recruit|vacanc|career|hiring", re.I)
NAV_RE = re.compile(
    r"login|log in|sign ?up|sign ?in|register|about|contact|privacy|terms|cookie|"
    r"facebook|twitter|youtube|linkedin|instagram|whatsapp|\bfaq\b|\bhelp\b|\bcv\b|"
    r"resume|employer|post a job|blog|advert|সাইন|লগইন|রেজিস্ট|যোগাযোগ|আমাদের সম্পর্কে|গোপনীয়তা",
    re.I,
)


def now():
    return datetime.now(BD_TZ)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def fetch(url):
    err = None
    for _ in range(2):
        try:
            try:
                r = requests.get(url, headers=HEADERS, timeout=(8, 15))
            except requests.exceptions.SSLError:
                r = requests.get(url, headers=HEADERS, timeout=(8, 15), verify=False)
            r.raise_for_status()
            if not r.encoding or r.encoding.lower() == "iso-8859-1":
                r.encoding = r.apparent_encoding
            return r.text
        except Exception as e:  # noqa
            err = e
            time.sleep(1.5)
    raise err


# ---------- তারিখ শনাক্তকরণ ----------
DEADLINE_LABEL = re.compile(
    r"(শেষ\s*তারিখ|আবেদনের\s*শেষ\s*সময়|আবেদন\s*করার\s*শেষ\s*তারিখ|last\s*date|deadline|closing\s*date)"
    r"[^0-9০-৯A-Za-z]{0,30}"
    r"([0-9০-৯]{1,2}[\s\-/.]+[A-Za-z\u0980-\u09FF]{3,12}[\s\-/.,]+[0-9০-৯]{4}"
    r"|[0-9০-৯]{1,2}[\-/.][0-9০-৯]{1,2}[\-/.][0-9০-৯]{4})",
    re.IGNORECASE,
)

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
MONTHS = {
    "jan": 1, "january": 1, "জানুয়ারি": 1, "জানুয়ারী": 1,
    "feb": 2, "february": 2, "ফেব্রুয়ারি": 2, "ফেব্রুয়ারী": 2,
    "mar": 3, "march": 3, "মার্চ": 3,
    "apr": 4, "april": 4, "এপ্রিল": 4,
    "may": 5, "মে": 5,
    "jun": 6, "june": 6, "জুন": 6,
    "jul": 7, "july": 7, "জুলাই": 7,
    "aug": 8, "august": 8, "আগস্ট": 8,
    "sep": 9, "sept": 9, "september": 9, "সেপ্টেম্বর": 9,
    "oct": 10, "october": 10, "অক্টোবর": 10,
    "nov": 11, "november": 11, "নভেম্বর": 11,
    "dec": 12, "december": 12, "ডিসেম্বর": 12,
}


def parse_deadline_text(s):
    """'30 Jan 2027', '30-01-2027', '৩০ জানুয়ারি ২০২৭' ইত্যাদি থেকে YYYY-MM-DD দেয়।"""
    s = s.translate(BN_DIGITS).strip()
    m = re.match(r"(\d{1,2})[\s\-/.]+([^\s\d\-/.,]+)[\s\-/.,]+(\d{4})", s)
    if m:
        d, mon, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        month = MONTHS.get(mon)
    else:
        m = re.match(r"(\d{1,2})[\-/.](\d{1,2})[\-/.](\d{4})", s)
        if not m:
            return ""
        d, month, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not month:
        return ""
    try:
        return datetime(y, month, d).strftime("%Y-%m-%d")
    except ValueError:
        return ""


DETAIL_BUDGET_SEC = 300   # এক রানে বিস্তারিত পাতা খোঁজার সর্বোচ্চ সময়
DETAIL_MAX = 200          # এক রানে সর্বোচ্চ কতটি পাতা খুলবে


def find_deadline(url):
    """বিস্তারিত পাতা থেকে শেষ তারিখ খোঁজে; না পেলে বা পাতা না খুললে খালি স্ট্রিং।"""
    try:
        html = fetch(url)
    except Exception:  # noqa
        return ""
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    m = DEADLINE_LABEL.search(text)
    return parse_deadline_text(m.group(2)) if m else ""


def fill_missing_deadlines(jobs):
    """শেষ তারিখ নেই এমন জবের বিস্তারিত পাতা থেকে তারিখ নেয়। নতুনগুলো আগে (jobs-এর ক্রমে)।
    একবার খোঁজা জবে আবার চেষ্টা হয় না (dl_tried), যাতে বাজেট ফুরিয়ে না যায়।"""
    started = time.time()
    done = 0
    for j in jobs:
        if j.get("deadline") or j.get("dl_tried"):
            continue
        if done >= DETAIL_MAX or time.time() - started > DETAIL_BUDGET_SEC:
            break
        url = str(j.get("url") or "")
        if not url.startswith("http"):
            j["dl_tried"] = True
            continue
        j["deadline"] = find_deadline(url)
        j["dl_tried"] = True
        done += 1
    print(f"[deadline] বিস্তারিত পাতা খোঁজা: {done}টি, তারিখ পাওয়া গেছে: "
          f"{sum(1 for j in jobs if j.get('deadline'))}টি (মোট)")
    return jobs


GOVT_RE = re.compile(
    r"সরকারি|বাংলাদেশ ব্যাংক|মন্ত্রণালয়|অধিদপ্তর|অধিদফতর|বিসিএস|পিএসসি|পুলিশ|সেনা|নৌবাহিনী|বিমান বাহিনী|রেলওয়ে|"
    r"জেলা প্রশাসক|পরিষদ|বিশ্ববিদ্যালয়|govt|government|ministry|bpsc|\bbcs\b|teletalk|police|"
    r"army|navy|railway|bangladesh bank|directorate|department|ntrca", re.I)

# সরকারি কীওয়ার্ডের নতুন মডিউল (govt_keywords.py, scraper.py-র পাশেই রাখুন)।
# মডিউল না পেলে/ভেঙে গেলে আগের GOVT_RE দিয়েই চলবে, তাই বট কখনো থামবে না।
try:
    from govt_keywords import is_govt as _kw_is_govt
except Exception as _e:  # noqa
    print(f"[warn] govt_keywords লোড হয়নি, পুরোনো নিয়মে চলবে: {_e}")
    _kw_is_govt = None


def is_govt_text(text, strict=False):
    """strict=True: শুধু নিশ্চিত সরকারি নাম/ডোমেইন মিললে True।"""
    if _kw_is_govt:
        try:
            return bool(_kw_is_govt(text, strict=strict))
        except Exception:  # noqa
            pass
    return (not strict) and bool(GOVT_RE.search(text))


NONJOB_RE = re.compile(
    r"রেজাল্ট|ফলাফল|প্রবেশপত্র|এডমিট কার্ড|admit card|সিলেবাস|syllabus|ভর্তি বিজ্ঞপ্তি|ভর্তি পরীক্ষা|"
    r"admission test|প্রশিক্ষণ কোর্স|অনলাইন কোর্স|online course|ওয়ার্কশপ|workshop|সেমিনার|টেন্ডার|tender|"
    r"প্রশ্ন ?ব্যাংক|মডেল টেস্ট|সাজেশন|ক্যালকুলেটর|calculator|শুভেচ্ছা|বিজ্ঞাপন দিন|advertise with|"
    r"\bresult\b|বেতন স্কেল ক্যালকুলেটর|নোটিশ বোর্ড|শিক্ষা বৃত্তি|"
    r"সনদ যাচাই|প্রত্যয়ন|যাচাই|সুপারিশকৃত|সুপারিশ বিজ্ঞপ্তি|মৌখিক পরীক্ষা|লিখিত পরীক্ষা|এমসিকিউ|\bmcq\b|"
    r"পরীক্ষার (সময়সূচি|তারিখ|ফল)|উত্তীর্ণ|প্রাথমিক বাছাই|আসন বিন্যাস|ফল প্রকাশ|নিবন্ধন পরীক্ষা|নিবন্ধন সনদ|"
    r"প্রার্থীগণ|প্রার্থীদের তালিকা|ওয়েটিং লিস্ট|স্থগিত|বাতিল|"
    r"দুর্নীতি|গ্রেপ্তার|গ্রেফতার|মামলা|প্রতারণা|ভুয়া|সতর্ক|আন্দোলন|বিক্ষোভ|হত্যা|অনিয়ম|তদন্ত|"
    # --- নতুন: সরকারি অফিসের মেনু/নোটিশ (চাকরি নয়) ---
    r"তথ্য প্রদানকারী|আপিল কর্মকর্তা|অভিযোগ নিষ্পত্তি|ফোকাল পয়েন্ট|নিয়োগ বিধি|নিয়োগ বিধিমালা|"
    r"উপদেষ্টাগণ|পদমর্যাদা|ওয়েবসাইটের|বেতন ভাতা|বেতন বৃদ্ধি|বেতন বাড়|বেতন স্কেল|ভাতা বৃদ্ধি|ভাতা বাড়|"
    r"নবায়ন|হালনাগাদ|প্রজ্ঞাপন|পরিপত্র|তথ্য অধিকার|বার্ষিক কর্মসম্পাদন|"
    r"trust ?& ?safety|^\s*(?:government jobs|private jobs|jobs|careers)\s*$|"
    r"^\s*(?:কর্মকর্তাবৃন্দ|কর্মকর্তা|কর্মচারীবৃন্দ|সার্কুলার|নোটিশ|নিয়োগ বিধি|আদেশ|সংবাদ)\s*$", re.I)

# আবেদন পোর্টাল/নির্দেশনা পেজ চাকরির পোস্ট নয়
NONJOB_RE = re.compile(
    NONJOB_RE.pattern + r"|রোল, ?ব্যাচ|ড্রাফট|final submission|ইউজার আইডি|user id|কাস্টোমার কেয়ার|"
    r"আবেদন প্রক্রিয়া|আবেদনের নিয়মাবলী|আবেদনের নির্দেশনা", re.I)

# সরাসরি IP বা পোর্ট-ওয়ালা লিংক (যেমন http://x.x.x.x:8182/...) আসল বিজ্ঞপ্তি পেজ নয়
BAD_URL_RE = re.compile(r"^https?://(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?:/|$)|^https?://[^/]+:\d{2,5}(?:/|$)")
_BN_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def is_stale_title(title):
    """শিরোনামে শুধু পুরোনো বছর (যেমন ২০২৫) থাকলে true। জানুয়ারি-ফেব্রুয়ারিতে গত বছরেরটা ছাড় দেওয়া হয়।"""
    tt = title.translate(_BN_DIG)
    years = [int(y) for y in re.findall(r"(?<!\d)(20\d\d)(?!\d)", tt)]
    years += [2000 + int(y) for y in re.findall(r"(?<!\d)20\d\d\s*[-–/]\s*(\d\d)(?!\d)", tt)]  # ২০২৫-২৬ অর্থবছর
    if not years:
        return False
    cur = now().year
    floor = cur - 1 if now().month <= 2 else cur
    return max(years) < floor


CAT_RULES = [
    ("ব্যাংক", r"ব্যাংক|\bbank\b|বীমা|insurance|ইসলামী ব্যাংক|ক্রেডিট"),
    ("শিক্ষা", r"শিক্ষক|শিক্ষা|বিদ্যালয়|বিশ্ববিদ্যালয়|কলেজ|মাদ্রাসা|প্রভাষক|এনটিআরসিএ|ntrca|"
               r"teacher|lecturer|professor|school|college|universit|instructor"),
    ("স্বাস্থ্য", r"ডাক্তার|চিকিৎসক|নার্স|স্বাস্থ্য|হাসপাতাল|মেডিকেল|ফার্মাসিস্ট|doctor|nurse|medical|"
                 r"hospital|health|pharma|clinic|dghs"),
    ("আইটি", r"software|developer|programmer|\bIT\b|\bICT\b|web |data |network|devops|\bqa\b|ui/ux|"
             r"আইটি|সফটওয়্যার|কম্পিউটার|ডেভেলপার|প্রোগ্রামার|system analyst|cyber|digital"),
    ("প্রকৌশল", r"engineer|প্রকৌশল|ইঞ্জিনিয়ার|civil|mechanical|electrical|technician|surveyor|"
               r"টেকনিশিয়ান|সার্ভেয়ার|ওভারসিয়ার|overseer|diploma"),
    ("এনজিও", r"\bngo\b|এনজিও|ব্র্যাক|brac|unicef|usaid|save the children|world vision|\basa\b|grameen|"
              r"গ্রামীণ|undp|unhcr|care bangladesh|plan international|action ?aid"),
]
CAT_RES = [(c, re.compile(r, re.I)) for c, r in CAT_RULES]


def rule_category(it):
    t = it["title"]
    for cat, rx in CAT_RES:
        if rx.search(t):
            return cat
    if it.get("type") == "govt" or is_govt_text(t):
        return "সরকারি"
    return "অন্যান্য"


def fix_type(src, items):
    for it in items:
        if src.get("type") == "mixed":
            it["type"] = "govt" if is_govt_text(it["title"]) else "private"
        elif src.get("type") != "govt" and is_govt_text(it["title"], strict=True):
            # বেসরকারি-ট্যাগ করা সাইটে নিশ্চিত সরকারি নাম (যেমন Sonali Bank, Tax Commissioner) থাকলে আপগ্রেড
            it["type"] = "govt"
    return items


def published_date(item):
    """RSS-এর <pubDate> থেকে বাংলাদেশ সময়ের YYYY-MM-DD; না থাকলে খালি। নতুন রিকোয়েস্ট লাগে না।"""
    tag = item.find("pubDate") or item.find("pubdate") or item.find("published") or item.find("updated")
    if not tag:
        return ""
    raw = tag.get_text(" ", strip=True)
    if not raw:
        return ""
    try:
        from email.utils import parsedate_to_datetime
        dt = parsedate_to_datetime(raw)
    except Exception:  # noqa
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except Exception:  # noqa
            return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(BD_TZ).strftime("%Y-%m-%d")


def parse_feed(src, text):
    soup = BeautifulSoup(text, "xml")
    out = {}
    for it in soup.find_all(["item", "entry"]):
        t, l = it.find("title"), it.find("link")
        title = " ".join(t.get_text(" ", strip=True).split()) if t else ""
        href = ((l.get("href") or l.get_text(strip=True)) if l else "").strip()
        if "news.google.com" in src["url"]:
            title = re.sub(r"\s+-\s+[^-]{2,40}$", "", title)
        if len(title) < 8 or not href.startswith("http") or NAV_RE.search(title):
            continue
        if src.get("need_job") and not JOB_RE.search(title):
            continue
        jid = hashlib.md5(href.encode()).hexdigest()[:12]
        rec = {"id": jid, "title": title[:220], "url": href,
               "source": src["name"], "type": src["type"]}
        try:  # তারিখ না পড়লেও সোর্সটি বাদ যাবে না
            pub = published_date(it)
        except Exception:  # noqa
            pub = ""
        if pub:
            rec["published"] = pub
        out.setdefault(jid, rec)
        if len(out) >= MAX_PER_SOURCE:
            break
    return fix_type(src, list(out.values()))


def scrape_source(src):
    if src.get("rss"):
        return parse_feed(src, fetch(src["url"]))
    if src.get("feed"):  # WordPress-ধরনের সাইটে RSS ফিড আগে চেষ্টা
        try:
            items = parse_feed(src, fetch(src["url"].rstrip("/") + "/feed/"))
            if items:
                return items
        except Exception:  # noqa
            pass
    return parse_html(src, fetch(src["url"]))


def parse_html(src, html):
    soup = BeautifulSoup(html, "lxml")
    found = {}
    base = src["url"].rstrip("/")
    for a in soup.find_all("a", href=True):
        text = " ".join(a.get_text(" ", strip=True).split())
        if not (8 <= len(text) <= 220):
            continue
        href = urljoin(src["url"], a["href"].strip())
        if not href.startswith("http") or href.rstrip("/") == base:
            continue
        path = urlparse(href).path
        if NAV_RE.search(text) or NAV_RE.search(path):
            continue
        if ".gov.bd" in src["url"]:  # সরকারি সাইটে শুধু শিরোনামে নিয়োগের শব্দ থাকলেই
            if not STRICT_RE.search(text):
                continue
        elif not (JOB_RE.search(text) or JOB_RE.search(href)):
            continue
        jid = hashlib.md5(href.encode()).hexdigest()[:12]
        found.setdefault(jid, {
            "id": jid, "title": text, "url": href,
            "source": src["name"], "type": src["type"],
        })
        if len(found) >= MAX_PER_SOURCE:
            break
    return fix_type(src, list(found.values()))


BDJOBS_API = "https://gateway.bdjobs.com/recruitment-account-test/api/JobSearch/GetJobSearch"


def _find_rows(obj):
    """JSON-এর ভেতরের সবচেয়ে বড় অবজেক্ট-তালিকা (জবের সারি) খুঁজে বের করে।"""
    best = []
    if isinstance(obj, list):
        if obj and all(isinstance(x, dict) for x in obj):
            best = obj
        for x in obj:
            r = _find_rows(x)
            if len(r) > len(best):
                best = r
    elif isinstance(obj, dict):
        for v in obj.values():
            r = _find_rows(v)
            if len(r) > len(best):
                best = r
    return best


def _pick(d, *names):
    low = {str(k).lower(): v for k, v in d.items()}
    for n in names:
        v = low.get(n.lower())
        if v not in (None, "", 0):
            return v
    return None


def bdjobs_api(pages=4):
    """Bdjobs-এর JSON তালিকা (প্রতি পেজে ~৫০টি) থেকে সর্বশেষ জব।"""
    out = []
    for pg in range(1, pages + 1):
        r = requests.get(BDJOBS_API, params={"isPro": 1, "rpp": 50, "pg": pg},
                         headers=HEADERS, timeout=(8, 25))
        r.raise_for_status()
        rows = _find_rows(r.json())
        if pg == 1:
            print("[bdjobs-api] সারি:", len(rows), "ফিল্ড:",
                  list(rows[0].keys())[:14] if rows else "খালি")
        if not rows:
            break
        for d in rows:
            jid = _pick(d, "jobId", "jobid", "id", "jid")
            title = _pick(d, "jobTitle", "title", "jobtitle", "jobTitleEn")
            if not jid or not title:
                continue
            comp = _pick(d, "companyName", "company", "organization", "orgName")
            bng = _pick(d, "JobTitleBng")
            dl = _pick(d, "deadline")
            url = f"https://bdjobs.com/h/details/{jid}"
            item = {
                "id": hashlib.md5(url.encode()).hexdigest()[:12],
                "title": f"{title} - {comp}" if comp else str(title),
                "url": url, "source": "Bdjobs", "type": "private",
            }
            if bng and str(bng).strip() != str(title).strip():
                item["title_bn"] = (f"{bng} - {comp}" if comp else str(bng))[:200]
            if dl and len(str(dl)) < 30:
                item["deadline"] = str(dl)
            out.append(item)
        time.sleep(0.4)
    return out


def browser_scrape(sources, budget=200):
    """JavaScript-নির্ভর সাইটের জন্য আসল ব্রাউজার (Playwright)।"""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # noqa
        print(f"[browser] Playwright নেই: {e}")
        return [], 0
    out, ok, start = [], 0, time.time()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
            ctx = browser.new_context(user_agent=HEADERS["User-Agent"], locale="bn-BD", ignore_https_errors=True,
                                      viewport={"width": 1280, "height": 900})
            for src in sources:
                if time.time() - start > budget:
                    print(f"[browser] সময় শেষ, বাদ: {src['name']}")
                    continue
                page = ctx.new_page()
                try:
                    page.goto(src["url"], wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_timeout(4000)
                    for _ in range(3):
                        page.mouse.wheel(0, 2500)
                        page.wait_for_timeout(1000)
                    items = parse_html(src, page.content())
                    ok += 1
                    print(f"[ok-browser] {src['name']}: {len(items)}টি লিংক")
                    out.extend(items)
                except Exception as e:  # noqa
                    print(f"[fail-browser] {src['name']}: {type(e).__name__}: {str(e)[:120]}")
                finally:
                    page.close()
            browser.close()
    except Exception as e:  # noqa
        print(f"[browser] চালু হয়নি: {str(e)[:150]}")
    return out, ok


def gemini_classify(items):
    """রিটার্ন: {id: {"is_job":bool,"title_bn":str,"category":str}}"""
    global GEMINI_DOWN, GEMINI_WAITED
    default = {i["id"]: {"is_job": True, "title_bn": "", "category": "অন্যান্য"} for i in items}
    key = os.getenv("GEMINI_API_KEY")
    if not key or not items or GEMINI_DOWN:
        return default
    result = dict(default)
    models = list(GEMINI_MODELS)
    t0 = time.time()
    think = True  # দ্রুত উত্তরের জন্য কম 'চিন্তা'
    for n, i in enumerate(range(0, len(items), 12)):
        if n >= MAX_GEMINI_CALLS or time.time() - t0 > 400:
            break
        if n > 0:
            time.sleep(4.5)  # প্রতি মিনিটে ~১৩টির বেশি রিকোয়েস্ট নয় (ফ্রি সীমা এড়াতে)
        chunk = items[i:i + 12]
        lines = "\n".join(f'{c["id"]} | {c["source"]} | {c["title"]}' for c in chunk)
        prompt = (
            "নিচে বাংলাদেশের চাকরির সাইট থেকে পাওয়া লিংকের তালিকা (id | সোর্স | শিরোনাম)।\n"
            "প্রতিটির জন্য JSON array দাও: "
            '[{"id":"...","is_job":true/false,"title_bn":"সংক্ষিপ্ত পরিষ্কার বাংলা শিরোনাম","category":"..."}]\n'
            "is_job=true শুধু আসল নিয়োগ বিজ্ঞপ্তি/চাকরির পোস্ট হলে; মেনু, বিজ্ঞাপন, প্রশিক্ষণ, "
            "রেজাল্ট, সাধারণ খবর হলে false।\n"
            'category হবে এর একটি: "সরকারি","ব্যাংক","শিক্ষা","এনজিও","আইটি","প্রকৌশল","স্বাস্থ্য","অন্যান্য"।\n'
            "শুধু JSON দাও।\n\n" + lines
        )
        text = None
        for m in list(models):
            for attempt in range(3):
                if time.time() - t0 > 400:
                    break
                gc = {"responseMimeType": "application/json"}
                if think and "lite" not in m:  # flash-lite-এর ডিফল্ট minimal-ই দ্রুততম
                    gc["thinkingConfig"] = {"thinkingLevel": "low"}
                try:
                    r = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                        headers={"x-goog-api-key": key}, timeout=60,
                        json={"contents": [{"parts": [{"text": prompt}]}],
                              "generationConfig": gc},
                    )
                except requests.RequestException as e:
                    print(f"[gemini] {m} -> {type(e).__name__}")
                    break
                if r.ok:
                    try:
                        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    except Exception:  # noqa
                        text = None
                    break
                try:
                    detail = r.json().get("error", {}).get("message", "")[:220].replace("\n", " ")
                except Exception:  # noqa
                    detail = r.text[:220].replace("\n", " ")
                print(f"[gemini] {m} -> HTTP {r.status_code} {detail}")
                if r.status_code == 429 and not GEMINI_WAITED:
                    GEMINI_WAITED = True
                    print("[gemini] মিনিট-সীমা ছুঁয়েছে, ৫০ সেকেন্ড অপেক্ষা করে আবার চেষ্টা")
                    time.sleep(50)
                    continue
                if r.status_code in (404, 429):
                    models.remove(m)
                    break
                if r.status_code == 400 and think:
                    think = False  # এই মডেল thinkingLevel নেয় না, ছাড়া চেষ্টা
                    continue
                if r.status_code in (429, 500, 502, 503, 504):
                    time.sleep(8)
                    continue
                break
            if text:
                models = [m]
                print(f"[gemini] মডেল: {m}")
                break
        if not text:
            print("[gemini] এখন কাজ করছে না, এই রানে বাকিটা ফিল্টার ছাড়াই চলবে")
            GEMINI_DOWN = True
            break
        try:
            text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
            try:
                rows = json.loads(text)
            except Exception:  # ভাঙা JSON: সম্পূর্ণ অবজেক্টগুলো আলাদা করে বাঁচাই
                rows = []
                for blob in re.findall(r"\{[^{}]*\}", text):
                    try:
                        rows.append(json.loads(blob))
                    except Exception:  # noqa
                        pass
            for row in rows:
                if isinstance(row, dict) and row.get("id") in result:
                    result[row["id"]] = {
                        "is_job": bool(row.get("is_job", True)),
                        "title_bn": str(row.get("title_bn", ""))[:200],
                        "category": str(row.get("category", "অন্যান্য")),
                    }
        except Exception as e:  # noqa
            print(f"[gemini] উত্তর পড়া যায়নি: {e}")
    return result


def main():
    db = load_json("jobs.json", {})
    jobs = db.get("jobs", []) if isinstance(db, dict) else []
    if not (isinstance(db, dict) and db.get("bdjobs_api_purged")):
        before = len(jobs)
        jobs = [j for j in jobs if j.get("source") != "Bdjobs"]
        print(f"[purge] ভাঙা Bdjobs API-লিংক মুছেছি: {before - len(jobs)}টি")
    skipped = load_json("skipped.json", [])
    if not isinstance(skipped, list):
        skipped = []
    known = {j["id"] for j in jobs} | {s["id"] for s in skipped if isinstance(s, dict)}

    collected, ok = [], 0
    retry = [s for s in SOURCES if s.get("js")]

    # Bdjobs: আগে JSON API, ব্যর্থ হলে নিচে ব্রাউজার ফলব্যাক
    api_items = []
    if os.getenv("BDJOBS_API") == "1":  # ডিফল্টে বন্ধ: API-র জব-লিংক খোলে না
        try:
            api_items = bdjobs_api()
        except Exception as e:  # noqa
            print(f"[bdjobs-api] ব্যর্থ: {type(e).__name__}: {str(e)[:120]}")
    if api_items:
        collected.extend(api_items)
        ok += 1
        retry = [x for x in retry if x["name"] != "Bdjobs"]
        print(f"[ok-api] Bdjobs: {len(api_items)}টি জব")
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(scrape_source, s): s for s in SOURCES if not s.get("js")}
        try:
            for f in as_completed(futs, timeout=240):
                s = futs[f]
                try:
                    items = f.result()
                    if not items:
                        print(f"[empty] {s['name']}: ০টি লিংক" + ("" if s.get("nb") else ", ব্রাউজারে আবার চেষ্টা হবে"))
                        if not s.get("nb"):
                            retry.append(s)
                        continue
                    ok += 1
                    print(f"[ok]   {s['name']}: {len(items)}টি লিংক")
                    collected.extend(items)
                except Exception as e:  # noqa
                    dead = "NameResolution" in str(e) or "Failed to resolve" in str(e)
                    print(f"[fail] {s['name']}: {type(e).__name__}: {str(e)[:120]}"
                          + (" (ডোমেইন মেলেনি, বাদ)" if dead else " -> ব্রাউজারে আবার চেষ্টা"))
                    if not dead and not s.get("nb"):
                        retry.append(s)
        except Exception:
            print("[warn] কিছু সোর্স সময়মতো শেষ হয়নি, যা পাওয়া গেছে তা নিয়েই এগোচ্ছি")

    if retry:
        got, okb = browser_scrape(retry)
        collected.extend(got)
        ok += okb

    new_items = [i for i in {c["id"]: c for c in collected}.values() if i["id"] not in known]
    print(f"নতুন লিংক: {len(new_items)}")

    keep = []
    for it in new_items:  # নিজস্ব ফিল্টার: ননজব আগেই বাদ (Gemini কোটা বাঁচে)
        if NONJOB_RE.search(it["title"]) or BAD_URL_RE.search(it["url"]) or is_stale_title(it["title"]):
            skipped.append({"id": it["id"], "title": it["title"]})
        else:
            keep.append(it)
    new_items = keep

    info = gemini_classify(new_items)
    added = []
    ts = now().isoformat(timespec="seconds")
    for it in new_items:
        meta = info.get(it["id"], {})
        if not meta.get("is_job", True):
            skipped.append({"id": it["id"], "title": it["title"]})
            continue
        it.update({
            "title_bn": meta.get("title_bn") or it.get("title_bn", ""),
            "category": meta["category"] if meta.get("title_bn") else rule_category(it),
            "deadline": it.get("deadline", ""),
            "first_seen": ts,
        })
        added.append(it)

    jobs = added + jobs

    # পুরোনো জব: নিজস্ব ফিল্টার ও ক্যাটাগরি (Gemini-র শিরোনাম না থাকলে)
    cleaned = []
    for j in jobs:
        if (NONJOB_RE.search(j["title"]) or NONJOB_RE.search(j.get("title_bn", ""))
                or BAD_URL_RE.search(j.get("url", "")) or is_stale_title(j["title"])):
            skipped.append({"id": j["id"], "title": j["title"]})
            continue
        # আগে ভুল ট্যাগ হওয়া জবও ঠিক হবে (যেমন "বেসরকারি" লেখাকে সরকারি ধরা, বা নিশ্চিত সরকারি নাম বেসরকারি থাকা)
        st = SRC_TYPE.get(j.get("source"))
        txt = f'{j["title"]} {j.get("title_bn", "")}'
        if st == "mixed":
            j["type"] = "govt" if is_govt_text(txt) else "private"
        elif st not in ("govt", None) and is_govt_text(txt, strict=True):
            j["type"] = "govt"
        if not j.get("title_bn"):
            j["category"] = rule_category(j)
        cleaned.append(j)
    jobs = cleaned

    # আগে Gemini ছাড়া যোগ হওয়া জবগুলো আবার ফিল্টার/বাংলা শিরোনাম
    pending = [j for j in jobs if not j.get("title_bn")][:120]
    if pending and os.getenv("GEMINI_API_KEY") and not GEMINI_DOWN:
        old = gemini_classify(pending)
        drop = set()
        for j in pending:
            meta = old.get(j["id"], {})
            if not meta.get("is_job", True):
                drop.add(j["id"])
                skipped.append({"id": j["id"], "title": j["title"]})
            elif meta.get("title_bn"):
                j["title_bn"] = meta["title_bn"]
                j["category"] = meta.get("category") or j.get("category", "অন্যান্য")
        jobs = [j for j in jobs if j["id"] not in drop]
    cutoff = now() - timedelta(days=KEEP_DAYS)
    jobs = [j for j in jobs if datetime.fromisoformat(j["first_seen"]) >= cutoff]
    try:
        jobs = fill_missing_deadlines(jobs)
    except Exception as e:  # noqa
        print(f"[warn] deadline খোঁজা ব্যর্থ, বাকি কাজ চলবে: {type(e).__name__}: {str(e)[:120]}")

    save_json("jobs.json", {"updated": ts, "count": len(jobs), "bdjobs_api_purged": True, "jobs": jobs})
    save_json("skipped.json", skipped[-3000:])
    print(f"যোগ হয়েছে: {len(added)}, মোট: {len(jobs)}, সফল সোর্স: {ok}/{len(SOURCES)}")

    if ok == 0:
        print("কোনো সোর্সই কাজ করেনি!")
        sys.exit(1)


if __name__ == "__main__":
    main()
