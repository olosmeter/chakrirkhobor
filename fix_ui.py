#!/usr/bin/env python3
"""build_pages.py চলার পর চলে: index.html ও /job/ পেজ ঠিক করে।"""
import glob
import re


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


# ---------- হোম পেজ ----------
FIXES = [
    # শিরোনামে চাপ দিলে পপআপ খুলবে
    ('style="color:inherit;text-decoration:none" onclick="event.stopPropagation()"',
     'style="color:inherit;text-decoration:none" onclick="event.preventDefault()"'),
    # কার্ডে "তারিখ নেই"-এর বদলে "বিস্তারিত দেখুন"
    ('<span class="badge ${c.cls}">${c.text}</span>\n',
     '<span class="badge ${c.cls}">${daysLeft(j.due) === null ? "বিস্তারিত দেখুন →" : c.text}</span>\n'),
    # পপআপ থেকে বাড়তি "তারিখ নেই" সরানো
    ('${dueLabel(j.due)} <span class="badge ${c.cls}">${c.text}</span></b>',
     '${dueLabel(j.due)} ${daysLeft(j.due) === null ? "" : `<span class="badge ${c.cls}">${c.text}</span>`}</b>'),
    ('বিস্তারিত তথ্য ও যোগ্যতা জানতে মূল বিজ্ঞপ্তি দেখুন।',
     'বিস্তারিত তথ্য ও যোগ্যতা জানতে «আবেদন করুন» চাপুন।'),
    # ট্যাগের পাশে চাপ পড়লে ফিল্টার না হয়ে পোস্ট খুলবে
    ('const t = e.target.closest("[data-tag]"); if (!t) return;',
     'const t = e.target.closest("[data-tag]"); if (!t) return; const card = t.closest(".card"); '
     'if (card && tapAt && e.detail) { const r = t.getBoundingClientRect(); '
     'if (tapAt.x < r.left || tapAt.x > r.right || tapAt.y < r.top || tapAt.y > r.bottom) '
     '{ e.preventDefault(); e.stopImmediatePropagation(); return openJob(card.dataset.id); } }'),
    ('document.getElementById("main").addEventListener("click"',
     'let tapAt = null; document.addEventListener("pointerdown", e => { tapAt = { x: e.clientX, y: e.clientY }; }, true);\n'
     '    document.getElementById("main").addEventListener("click"'),
    # প্রতিষ্ঠানের নামের পাশের ফাঁকা জায়গা ফিল্টার করবে না; ঝাপসা ইফেক্ট বাদ
    ('dialog::backdrop { background: rgba(5, 7, 12, 0.68); backdrop-filter: blur(8px); }',
     '.card .org[data-tag] { width: fit-content; max-width: 100%; }\n'
     '    dialog::backdrop { background: rgba(5, 7, 12, 0.68); }'),
]

FIXES.append(('n === null ? { text: "তারিখ নেই"', 'n === null ? { text: "বিস্তারিত দেখুন"'))

for path in ["index.html", *glob.glob("*/index.html")]:
    html = read(path)
    if "const JOBS = " not in html or "let tapAt" in html:  # তালিকার পেজ না হলে বা আগে ঠিক করা থাকলে বাদ
        continue
    for i, (old, new) in enumerate(FIXES, 1):
        if old in html:
            html = html.replace(old, new, 1)
        else:
            print(f"::warning::fix_ui: {path}: {i} নম্বর পরিবর্তনের জায়গা পাওয়া যায়নি")
    write(path, html)


# ---------- চাকরির আলাদা পেজ ----------
CSS = """<style>
body{margin:0;background:#f4f2ec;color:#090c12;font-family:"Hind Siliguri",system-ui,sans-serif;line-height:1.6}
.top{max-width:640px;margin:auto;padding:12px}
.top a{display:flex;align-items:center;gap:10px;background:#fff;border-radius:99px;padding:8px 14px;text-decoration:none;color:inherit;font-weight:700}
.logo{width:36px;height:36px;border-radius:10px;display:grid;place-items:center;color:#fff;background:linear-gradient(135deg,#ff4518,#ff8a3d)}
main{max-width:616px;margin:0 12px 24px;background:#fff;border-radius:22px;padding:20px}
@media(min-width:640px){main{margin:0 auto 24px}}
h1{font-size:22px;line-height:1.35;margin:0 0 16px}
main p,main li{background:#f1eee7;border-radius:14px;padding:10px 14px;margin:0 0 10px}
main p b{display:block;font-weight:500;font-size:13px;color:#566070}
main ul{list-style:none;padding:0;margin:0}
main p:has(.btn){background:none;padding:0;margin:16px 0 0}
.btn{display:block;text-align:center;background:linear-gradient(135deg,#ff4518,#ff8a3d);color:#fff;padding:13px;border-radius:99px;text-decoration:none;font-weight:700}
</style>"""
HEADER = '<div class="top"><a href="/"><span class="logo">ক</span>ChakriDak.com</a></div><main>'

count = 0
for path in glob.glob("job/*/index.html"):
    page = read(path)
    if "<main>" in page:
        continue
    page = re.sub(r"<style>.*?</style>", lambda m: CSS, page, count=1, flags=re.S)
    page = page.replace('<p><a href="/">← ChakriDak.com</a></p>', HEADER, 1)
    page = page.replace(">মূল বিজ্ঞপ্তি দেখুন</a>", ">আবেদন করুন</a>")
    page = page.replace("</body>", "</main></body>", 1)
    write(path, page)
    count += 1
print(f"fix_ui: হোম পেজ ও {count}টি জব পেজ ঠিক হয়েছে")
