#!/usr/bin/env python3
"""সরকারি নিয়োগ পাতা থেকে বিজ্ঞপ্তি সংগ্রহ করে jobs.json-এ যোগ করে।

- শুধু enabled: True উৎস চালায়।
- robots.txt অনুমতি না দিলে বা পাতা খুলতে ব্যর্থ হলে ওই উৎস বাদ যায়, বাকিগুলো চলে।
- প্রতিটি নতুন আইটেমের বিস্তারিত পাতা থেকে শেষ তারিখ খোঁজে।
- পুরোনো আইটেম মোছে না, শুধু নতুন URL যোগ করে।
"""
import hashlib
import json
import os
import re
import time
import urllib.request
import urllib.robotparser
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

BD = timezone(timedelta(hours=6))
OUT = "jobs.json"
UA = "ChakriDakBot/1.0 (+https://chakridak.com)"
DELAY = 3             # দুটি উৎসের মধ্যে সেকেন্ড
DETAIL_DELAY = 1      # বিস্তারিত পাতায় যাওয়ার আগে সেকেন্ড
TIMEOUT = 25          # সেকেন্ড
MAX_PER_SOURCE = 60   # একটি উৎস থেকে সর্বোচ্চ আইটেম

# শিরোনামে এগুলোর একটি থাকলে তবেই আইটেম ধরা হবে
KEYWORDS = re.compile(r"নিয়োগ|বিজ্ঞপ্তি|চাকরি|job|recruit|vacanc|circular|career", re.I)
# এগুলো বাদ যাবে
SKIP = re.compile(
    r"\.(pdf|jpg|jpeg|png|gif|zip|doc|docx|xls|xlsx)(\?|$)|login|javascript:|mailto:|tel:",
    re.I,
)

# নতুন উৎস এখানে যোগ করুন। URL গুলো নিজে ব্রাউজারে খুলে যাচাই করুন।
# যাচাই না হওয়া উৎস enabled: False রাখুন।
SOURCES = [
    {"id": 1, "name": "জনপ্রশাসন মন্ত্রণালয়", "url": "https://dpe.gov.bd/", "type": "govt", "enabled": True},
    {"id": 2, "name": "বাংলাদেশ ব্যাংক", "url": "https://www.bb.org.bd/", "type": "govt", "enabled": True},
    {"id": 3, "name": "সোনালী ব্যাংক", "url": "https://www.sonalibank.com.bd/", "type": "govt", "enabled": False},
    {"id": 4, "name": "বাংলাদেশ পাবলিক সার্ভিস কমিশন", "url": "https://www.bpsc.gov.bd/", "type": "govt", "enabled": False},
    # ... নতুন উৎস এখানে যোগ করুন
]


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


# ---------- HTML ও নেটওয়ার্ক ----------
class LinkParser(HTMLParser):
    """HTML থেকে <a href> ও তার লেখা বের করে।"""

    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._buf = []

    def handle_data(self, data):
        if self._href is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            text = " ".join("".join(self._buf).split())
            self.links.append((self._href.strip(), text))
            self._href = None


def robots_ok(url):
    """robots.txt অনুমতি দিলে True। পড়া না গেলে False (নিরাপদ দিক)।"""
    base = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.set_url(base + "/robots.txt")
        rp.read()
    except Exception:
        return False
    return rp.can_fetch(UA, url)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read()
    return raw.decode("utf-8", errors="replace")


def fetch_deadline(url):
    """বিস্তারিত পাতা থেকে শেষ তারিখ খোঁজে; না পেলে খালি স্ট্রিং।"""
    try:
        html = fetch(url)
    except Exception:
        return ""
    text = re.sub(r"<[^>]+>", " ", html)
    text = " ".join(text.split())
    m = DEADLINE_LABEL.search(text)
    if not m:
        return ""
    return parse_deadline_text(m.group(2))


# ---------- সংগ্রহ ----------
def collect(src):
    """একটি উৎসের পাতা থেকে সম্ভাব্য নিয়োগ-বিজ্ঞপ্তির তালিকা দেয়।"""
    if not robots_ok(src["url"]):
        raise RuntimeError("robots.txt এই পাতা অনুমতি দেয়নি বা পড়া যায়নি")

    parser = LinkParser()
    parser.feed(fetch(src["url"]))

    now = datetime.now(BD).isoformat()
    items, seen = [], set()

    for href, text in parser.links:
        if not href or len(text) < 8:
            continue
        if not KEYWORDS.search(text) or SKIP.search(href):
            continue

        absolute = urljoin(src["url"], href)
        if urlsplit(absolute).scheme not in ("http", "https"):
            continue
        if absolute in seen:
            continue
        seen.add(absolute)

        time.sleep(DETAIL_DELAY)
        deadline = fetch_deadline(absolute)

        items.append({
            "id": hashlib.sha1(absolute.encode("utf-8")).hexdigest()[:12],
            "title": text,
            "title_bn": text,
            "url": absolute,
            "source": src["name"],
            "type": src.get("type", "govt"),
            "category": "",
            "deadline": deadline,
            "first_seen": now,
        })

        if len(items) >= MAX_PER_SOURCE:
            break

    return items


def load_existing():
    if not os.path.exists(OUT):
        return {"jobs": []}
    try:
        with open(OUT, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"jobs": []}
        if not isinstance(data.get("jobs"), list):
            data["jobs"] = []
        return data
    except (json.JSONDecodeError, OSError) as e:
        print(f"[সতর্কতা] {OUT} পড়া যায়নি, খালি তালিকা দিয়ে শুরু: {e}")
        return {"jobs": []}


def save_atomic(db):
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)


def main():
    db = load_existing()
    known = {j.get("url") for j in db["jobs"] if isinstance(j, dict)}

    enabled = [s for s in SOURCES if s.get("enabled", True)]
    if not enabled:
        print("কোনো উৎস enabled নেই। SOURCES তালিকা দেখুন।")
        return

    total_new = 0
    for i, src in enumerate(enabled):
        if i:
            time.sleep(DELAY)
        try:
            items = collect(src)
        except Exception as e:
            print(f"[বাদ] {src['name']}: {e}")
            continue

        new = [it for it in items if it["url"] not in known]
        for it in new:
            db["jobs"].append(it)
            known.add(it["url"])
        total_new += len(new)
        with_deadline = sum(1 for it in new if it["deadline"])
        print(f"[ঠিক] {src['name']}: {len(items)}টি পাওয়া, {len(new)}টি নতুন, তারিখসহ {with_deadline}টি")

    db["updated"] = datetime.now(BD).isoformat()
    save_atomic(db)
    print(f"মোট নতুন যোগ হয়েছে: {total_new}টি")


if __name__ == "__main__":
    main()
