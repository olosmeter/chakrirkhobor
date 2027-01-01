"""মূল বিজ্ঞপ্তি থেকে ছোট তথ্য (প্রতিষ্ঠান, পদসংখ্যা, যোগ্যতা ইত্যাদি) jobs.json-এ যোগ করে।
পুরো বিবরণ কপি করে না। যে সাইটের robots.txt নিষেধ করে, সেটি খোলে না।"""
import json, re, time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup

MAX_PAGES, MAX_SECONDS = 200, 420
UA = {"User-Agent": "Mozilla/5.0 (compatible; ChakriDakBot/1.0; +https://chakridak.com)"}
SKIP_HOSTS = ("news.google.com",)          # রিডাইরেক্ট লিংক, তথ্য পাওয়া যায় না
LABELS = {
    "পদসংখ্যা": r"পদ\s*সংখ্যা|শূন্য\s*পদ|Vacanc(?:y|ies)|No\.? of (?:Vacancies|Posts?)",
    "শিক্ষাগত যোগ্যতা": r"শিক্ষাগত যোগ্যতা|Educational (?:Requirements?|Qualifications?)|Education",
    "অভিজ্ঞতা": r"অভিজ্ঞতা|Experience(?: Requirements?)?",
    "বয়স": r"বয়স(?:সীমা)?|Age(?: Limit)?",
}
robots = {}


def allowed(url):
    p = urlsplit(url)
    root = f"{p.scheme}://{p.netloc}"
    if root not in robots:
        rp = RobotFileParser()
        try:
            r = requests.get(root + "/robots.txt", headers=UA, timeout=8)
            if r.status_code >= 500 or r.status_code in (401, 403):
                rp.disallow_all = True
            else:
                rp.parse(r.text.splitlines() if r.ok else [])
        except requests.RequestException:
            rp.disallow_all = True
        robots[root] = rp
    return robots[root].can_fetch("ChakriDakBot", url)


def short(v):
    v = " ".join(BeautifulSoup(str(v), "html.parser").get_text(" ").split())
    return v if len(v) <= 150 else v[:150].rsplit(" ", 1)[0] + "…"


def find_posting(node):
    """JSON-LD থেকে JobPosting খোঁজে।"""
    if isinstance(node, list):
        return next((r for r in map(find_posting, node) if r), None)
    if isinstance(node, dict):
        if "JobPosting" in str(node.get("@type")):
            return node
        return find_posting(node.get("@graph", []))
    return None


def extract(html):
    soup = BeautifulSoup(html, "html.parser")
    facts, company = {}, ""
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            job = find_posting(json.loads(s.string or ""))
        except ValueError:
            continue
        if not job:
            continue
        org = job.get("hiringOrganization")
        company = short(org.get("name", "") if isinstance(org, dict) else org or "")
        for label, key in (("পদসংখ্যা", "totalJobOpenings"), ("শিক্ষাগত যোগ্যতা", "educationRequirements"),
                           ("অভিজ্ঞতা", "experienceRequirements")):
            if isinstance(job.get(key), (str, int)) and str(job[key]).strip():
                facts[label] = short(job[key])
        break
    for t in soup(["script", "style", "nav", "header", "footer", "aside"]):
        t.decompose()
    lines = [" ".join(x.split()) for x in soup.get_text("\n").split("\n") if x.strip()]
    for label, pattern in LABELS.items():
        if label in facts:
            continue
        rx = re.compile(rf"^(?:{pattern})\s*(?:[:：\-–]\s*(.*))?$", re.I)
        for i, line in enumerate(lines):
            m = rx.match(line)
            if m:
                value = m.group(1) or (lines[i + 1] if i + 1 < len(lines) else "")
                value = value.lstrip(":：-– ")
                if value:
                    facts[label] = short(value)
                    break
    return company, [f"{k}: {v}" for k, v in facts.items()]


def main():
    with open("jobs.json", encoding="utf-8") as f:
        db = json.load(f)
    start, done, found = time.time(), 0, 0
    for j in db["jobs"]:                      # নতুন চাকরি আগে
        url = str(j.get("url") or "")
        if done >= MAX_PAGES or time.time() - start > MAX_SECONDS:
            break
        if (j.get("info_tried") or not url.startswith("http") or ".pdf" in url.lower()
                or urlsplit(url).netloc in SKIP_HOSTS):
            continue
        j["info_tried"] = True
        done += 1
        try:
            if not allowed(url):
                continue
            r = requests.get(url, headers=UA, timeout=(8, 15))
            r.raise_for_status()
            if not r.encoding or r.encoding.lower() == "iso-8859-1":
                r.encoding = r.apparent_encoding
            company, req = extract(r.text)
        except Exception as e:  # noqa
            print("[skip]", urlsplit(url).netloc, type(e).__name__)
            continue
        if company:
            j["company"] = company
        if req:
            j["requirements"] = req
        found += bool(company or req)
        time.sleep(0.5)
    with open("jobs.json", "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)
    print(f"[enrich] খোলা: {done}, তথ্য পাওয়া: {found}")


if __name__ == "__main__":
    main()
