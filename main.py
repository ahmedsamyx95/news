import html, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# عدّل كلمات البحث أو عدد الأخبار من هنا
SECTIONS = {
    "عسكرية": ["الجيش المصري", "أخبار عسكرية عالمية"],
    "سياسة واقتصاد": ["السياسة في مصر والعالم", "الاقتصاد المصري والعالمي"],
    "رياضة": ["الرياضة المصرية", "كرة القدم العالمية"],
}
PER_QUERY = 5

def words(title):
    return set(re.findall(r"\w{3,}", title))

def fetch(query):
    params = urllib.parse.urlencode(
        {"q": query + " when:1d", "hl": "ar", "gl": "EG", "ceid": "EG:ar"})
    req = urllib.request.Request(
        "https://news.google.com/rss/search?" + params,
        headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return ET.fromstring(res.read()).findall(".//item")

def collect():
    seen, result = [], {}
    for section, queries in SECTIONS.items():
        result[section] = []
        for query in queries:
            try:
                items = fetch(query)
            except Exception as error:
                print("تعذر تحميل:", query, error)
                continue
            count = 0
            for item in items:
                source = item.findtext("source", "")
                title = item.findtext("title", "").removesuffix(" - " + source)
                w = words(title)
                # لو أغلب الكلمات متشابهة يبقى خبر مكرر
                if not w or any(len(w & s) / len(w | s) > 0.5 for s in seen):
                    continue
                seen.append(w)
                date = item.findtext("pubDate")
                time = (parsedate_to_datetime(date)
                        .astimezone(ZoneInfo("Africa/Cairo"))
                        .strftime("%H:%M")) if date else ""
                result[section].append((title, item.findtext("link", ""), source, time))
                count += 1
                if count == PER_QUERY:
                    break
    return result

def build(news):
    esc = html.escape
    nav = "".join(f'<a href="#s{i}">{esc(n)}</a>' for i, n in enumerate(news))
    body = ""
    for i, (name, items) in enumerate(news.items()):
        rows = "".join(
            f'<li><a href="{esc(link)}" target="_blank" rel="noopener">{esc(title)}</a>'
            f'<small>{esc(source)}، {time}</small></li>'
            for title, link, source, time in items)
        body += f'<h2 id="s{i}">{esc(name)}</h2><ul>{rows or "<li>مفيش أخبار دلوقتي</li>"}</ul>'
    today = datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y/%m/%d الساعة %H:%M")
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>نشرة الصبح</title><style>
:root{{--bg:#f3f6f8;--fg:#14232e;--mute:#5b6b76;--line:#cdd8df;--accent:#0b6e75;color-scheme:light dark}}
@media(prefers-color-scheme:dark){{:root{{--bg:#101b22;--fg:#e6eef2;--mute:#93a6b2;--line:#2a3c47;--accent:#59c3c3}}}}
body{{background:var(--bg);color:var(--fg);font-family:Tahoma,sans-serif;max-width:640px;margin:auto;padding:20px;line-height:1.7}}
h1{{font-size:2.4rem;margin:0}} h2{{color:var(--accent);border-bottom:3px solid;margin-top:40px}}
nav{{display:flex;gap:16px;flex-wrap:wrap}} nav a{{color:var(--accent)}}
ul{{list-style:none;padding:0}} li{{padding:14px 0;border-bottom:1px solid var(--line)}}
li a{{color:inherit;text-decoration:none;display:block}} small{{color:var(--mute)}}
</style></head><body><h1>نشرة الصبح</h1><small>آخر تحديث {today}</small>
<nav>{nav}</nav>{body}</body></html>"""

if __name__ == "__main__":
    news = collect()
    if not any(news.values()):
        raise SystemExit("مفيش أخبار اتحملت، الصفحة القديمة زي ما هي")
    Path("docs").mkdir(exist_ok=True)
    Path("docs/index.html").write_text(build(news), encoding="utf-8")
