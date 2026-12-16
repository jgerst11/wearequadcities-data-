"""org_feeds.py (12/16/26): events straight from local organizations' own public feeds. NOT used by events_fetch.py yet.
Facts only: name, date, time, venue, link to the organizer's page. No descriptions and no photos are copied.
Each source is recorded in the EVENT SOURCES tab (WAQC events sheet) with its terms and permission status.
    python org_feeds.py      # prints what each feed would add; writes nothing
"""
import hashlib, json, re, urllib.request
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
import xml.etree.ElementTree as ET

UA = {"User-Agent": "Mozilla/5.0 (compatible; WeAreQuadCities calendar)"}
DAYS = 90
TRIBE = [   # The Events Calendar (WordPress) public API
    ("commonchordqc.org", "https://commonchordqc.org", "Common Chord", "Davenport", "IA", "Live Music"),
    ("qcso.org", "https://qcso.org", "", "Davenport", "IA", "Live Music"),
    ("mvfair.com", "https://www.mvfair.com", "Mississippi Valley Fairgrounds", "Davenport", "IA", "Festivals & Events"),
]
CIVIC = [   # CivicPlus city calendars (RSS)
    ("moline.il.us", "https://www.moline.il.us/RSSFeed.aspx?ModID=58&CID=All-calendar.xml", "Moline", "IL", "Family-Friendly"),
    ("rigov.org", "https://www.rigov.org/RSSFeed.aspx?ModID=58&CID=All-calendar.xml", "Rock Island", "IL", "Family-Friendly"),
]
SKIP = re.compile(r"cancel+ed|commission|council|committee|board\b|hearing|meeting|cacup|office closed|offices closed|holiday observed|collection", re.I)
IL = {"rock island", "moline", "east moline", "silvis", "milan", "coal valley", "geneseo", "aledo", "colona"}

def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r: return r.read().decode("utf-8", "replace")
def clean(s): return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
def title(s): return re.sub(r"(['\u2019])S\b", r"\1s", s.title()) if s.isupper() else s
def ev(src, name, start, end, venue, addr, city, st, cat, url):
    return {"id": "org_" + hashlib.md5(f"{src}|{name}|{start}".encode()).hexdigest()[:12], "name": title(name), "start": start, "end": end,
            "venue": venue, "address": addr, "city": city, "state": st, "category": cat, "description": "", "url": url, "image": "", "is_free": False, "source": src}

def tribe(src, base, venue, city, st, cat):
    out, u = [], f"{base}/wp-json/tribe/events/v1/events?per_page=50&start_date={date.today()}&end_date={date.today()+timedelta(days=DAYS)}"
    while u:
        j = json.loads(get(u)); u = j.get("next_rest_url")
        for e in j.get("events", []):
            v = e.get("venue") if isinstance(e.get("venue"), dict) else {}
            c = clean(v.get("city")) or city
            out.append(ev(src, clean(e["title"]), e["start_date"][:10] if e.get("all_day") else e["start_date"].replace(" ", "T"), "",
                          clean(v.get("venue")) or venue, clean(v.get("address")), c, "IL" if c.lower() in IL else st, cat, e["url"]))
    return out

def civic(src, u, city, st, cat):
    out = []
    for i in ET.fromstring(get(u)).iter("item"):
        f = {c.tag.split("}")[-1]: (c.text or "") for c in i}
        m = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})", f.get("EventDates", "") + " " + f.get("description", ""))
        if not m: continue
        d = datetime.strptime(m.group(1), "%B %d, %Y"); t = re.search(r"(\d{1,2}:\d{2}) ?([AP]M)", f.get("EventTimes", ""))
        s = d.strftime("%Y-%m-%d") + (("T" + datetime.strptime(" ".join(t.groups()), "%I:%M %p").strftime("%H:%M:%S")) if t else "")
        out.append(ev(src, clean(f["title"]), s, "", "", re.sub(r",? ?" + city + r",? IL.*$", "", clean(f.get("Location"))), city, st, cat, f.get("link", "")))
    return out

def fetch_org_feeds():
    out, report = [], []
    for fn, rows in ((tribe, TRIBE), (civic, CIVIC)):
        for r in rows:
            try:
                got = fn(*r); keep = [e for e in got if not SKIP.search(e["name"]) and date.today().isoformat() <= e["start"][:10] <= (date.today()+timedelta(days=DAYS)).isoformat()]
                out += keep; report.append((r[0], len(got), len(keep), "ok"))
            except Exception as x: report.append((r[0], 0, 0, f"FAILED {type(x).__name__}: {x}"[:90]))
    return out, report

if __name__ == "__main__":
    import sys; sys.stdout.reconfigure(encoding="utf-8")
    ev_, rep = fetch_org_feeds()
    for r in rep: print(*r)
    for e in sorted(ev_, key=lambda e: e["start"]): print(e["start"], "|", e["name"], "|", e["venue"], "|", e["address"], "|", e["city"], e["state"], "|", e["source"])
