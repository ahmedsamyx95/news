import html, json, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# عدّل كلمات البحث أو عدد الأخبار من هنا
SECTIONS = {
    "عسكرية": ["الجيش المصري", "أخبار عسكرية عالمية"],
    "سياسة": ["السياسة المصرية", "السياسة الدولية"],
    "اقتصاد": ["الاقتصاد المصري", "الاقتصاد العالمي"],
    "رياضة": ["الرياضة المصرية", "كرة القدم العالمية"],
}
PER_QUERY = 5

# المصادر الموثوقة بس، زوّد أو شيل براحتك
SITES = ["youm7.com", "almasryalyoum.com", "shorouknews.com", "aawsat.com",
         "skynewsarabia.com", "aljazeera.net", "bbc.com", "arabic.rt.com",
         "filgoal.com", "yallakora.com"]

def words(title):
    return set(re.findall(r"\w{3,}", title))

def fetch(query):
    params = urllib.parse.urlencode(
        {"q": f"{query} ({' OR '.join('site:' + x for x in SITES)}) when:1d", "hl": "ar", "gl": "EG", "ceid": "EG:ar"})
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
                # استبعاد السوشيال ميديا والعناوين اللي فيها هاشتاجات
                social = ("facebook", "youtube", "tiktok", "instagram", "x.com")
                if "#" in title or any(n in source.lower() for n in social):
                    continue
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

def trends():
    req = urllib.request.Request(
        "https://trends.google.com/trending/rss?geo=EG",
        headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            items = ET.fromstring(res.read()).findall(".//item")
    except Exception as error:
        print("تعذر تحميل الترند:", error)
        return []
    result = []
    for item in items[:15]:
        name = item.findtext("title", "")
        news = item.find("{*}news_item")
        if news is None:
            continue
        title = news.findtext("{*}news_item_title", "")
        traffic = item.findtext("{*}approx_traffic", "")
        result.append((f"#{name.replace(' ', '_')}: {title}",
                       news.findtext("{*}news_item_url", ""),
                       news.findtext("{*}news_item_source", ""),
                       f"عمليات البحث {traffic}"))
    return result

def social():
    cards = []
    token = os.environ.get("X_BEARER_TOKEN")
    if token:
        # هاشتاجات X في مصر من الـ API الرسمي (بفلوس)
        req = urllib.request.Request(
            "https://api.x.com/2/trends/by/woeid/23424802",
            headers={"Authorization": "Bearer " + token})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                for t in json.load(res).get("data", []):
                    name = t["trend_name"]
                    link = "https://x.com/search?q=" + urllib.parse.quote(name)
                    cards.append((name, link, "X", "ترند مصر"))
        except Exception as error:
            print("تعذر تحميل ترند X:", error)
    cards += [
        ("هاشتاجات X الأكثر تداولاً في مصر", "https://trends24.in/egypt/", "trends24", "موقع خارجي"),
        ("استكشاف TikTok", "https://www.tiktok.com/explore", "TikTok", "بيفتح الموقع"),
        ("استكشاف Instagram", "https://www.instagram.com/explore/", "Instagram", "محتاج تسجيل دخول"),
    ]
    return cards

def build(news):
    esc = html.escape
    nav = body = ""
    for i, (name, items) in enumerate(news.items()):
        nav += f'<button onclick="show({i})">{esc(name)}</button>'
        cards = "".join(
            f'<a class="card" href="{esc(link)}" target="_blank" rel="noopener">'
            f'<h2>{esc(title)}</h2><small>{esc(source)}، {esc(time)}</small>'
            f'<b>اقرأ الخبر كامل</b></a>'
            for title, link, source, time in items)
        body += f'<section>{cards or "<p>مفيش أخبار دلوقتي</p>"}</section>'
    today = datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y/%m/%d الساعة %H:%M")
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>نشرة الصبح</title><style>
:root{{--bg:#eef2f5;--card:#fff;--fg:#14232e;--mute:#5b6b76;--accent:#0b6e75;--on:#fff;color-scheme:light dark}}
@media(prefers-color-scheme:dark){{:root{{--bg:#0f1a21;--card:#1a2a34;--fg:#e8f0f3;--mute:#93a6b2;--accent:#59c3c3;--on:#0f1a21}}}}
body{{background:var(--bg);color:var(--fg);font-family:Tahoma,sans-serif;max-width:1000px;margin:auto;padding:16px;line-height:1.7}}
h1{{margin:0;font-size:2rem}} small{{color:var(--mute)}}
nav{{position:sticky;top:0;background:var(--bg);display:flex;gap:8px;overflow-x:auto;padding:12px 0}}
button{{font:inherit;white-space:nowrap;padding:8px 18px;border-radius:30px;border:2px solid var(--accent);background:none;color:var(--fg);cursor:pointer}}
button.on{{background:var(--accent);color:var(--on)}}
section{{display:none;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}} section.on{{display:grid}}
.card{{display:flex;flex-direction:column;gap:8px;background:var(--card);color:inherit;text-decoration:none;padding:18px;border-radius:14px;border-top:5px solid var(--accent)}}
h2{{font-size:1.05rem;margin:0;flex:1}} b{{color:var(--accent)}}
</style></head><body><h1>نشرة الصبح</h1><small>آخر تحديث {today}</small>
<nav>{nav}</nav>{body}
<script>
function show(n){{document.querySelectorAll("section").forEach((s,i)=>s.classList.toggle("on",i==n));
document.querySelectorAll("button").forEach((b,i)=>b.classList.toggle("on",i==n))}}
show(0)
</script></body></html>"""

if __name__ == "__main__":
    news = collect()
    if not any(news.values()):
        raise SystemExit("مفيش أخبار اتحملت، الصفحة القديمة زي ما هي")
    news["الترند"] = trends()
    news["السوشيال"] = social()
    Path("docs").mkdir(exist_ok=True)
    Path("docs/index.html").write_text(build(news), encoding="utf-8")
