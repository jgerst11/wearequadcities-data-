"""org_feeds.py (12/16/26): events straight from local organizations' own public feeds.
Facts only: name, date, time, venue, link to the organizer's page. No descriptions and no photos are copied.
Each source is recorded in the EVENT SOURCES tab (WAQC events sheet) with its terms and permission status.
    python org_feeds.py      # prints what each feed would add; writes nothing
"""
import base64, hashlib, json, re, urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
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
SKIP = re.compile(r"cancel+ed|commission|council|committee|\bboard\b|hearing|meeting|cacup|office closed|offices closed|holiday observed|collection", re.I)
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
    x = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)(\w+);", lambda m: unescape("&" + m.group(1) + ";"), get(u))   # HTML entities XML doesn't know
    x = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", x)
    for i in ET.fromstring(x).iter("item"):
        f = {c.tag.split("}")[-1]: (c.text or "") for c in i}
        m = re.search(r"([A-Z][a-z]+ \d{1,2}, \d{4})", f.get("EventDates", "") + " " + f.get("description", ""))
        if not m: continue
        d = datetime.strptime(m.group(1), "%B %d, %Y"); t = re.search(r"(\d{1,2}:\d{2}) ?([AP]M)", f.get("EventTimes", ""))
        s = d.strftime("%Y-%m-%d") + (("T" + datetime.strptime(" ".join(t.groups()), "%I:%M %p").strftime("%H:%M:%S")) if t else "")
        out.append(ev(src, clean(f["title"]), s, "", "", re.sub(r",? ?" + city + r",? IL.*$", "", clean(f.get("Location"))), city, st, cat, f.get("link", "")))
    return out

CT = ZoneInfo("America/Chicago")
# Permission by email 12/16/26: Bettendorf Library (Amanda Blanche), Skylark (Justin Farley), Spotlight Theatre (Brent Tubbs)
_BPL = base64.b64encode(json.dumps({"feedType": "ical", "filters": {"location": ["all"], "ages": ["all"], "types": ["all"], "tags": [], "term": "", "days": 1}}).encode()).decode()
ICAL = [    # source, feed, venue, address, city, state, category rule, link ({uid} = the event's id), public entries only?
    ("bettendorflibrary.com", "https://www.bettendorflibrary.com/feeds?data=" + _BPL, "Bettendorf Public Library", "2950 Learning Campus Dr", "Bettendorf", "IA",
     "library", "https://bettendorflibrary.libnet.info/event/{uid}", False),
    # Skylark's calendar is also its booking calendar: only entries with a public show description are used, never private events
    ("skylarkqc.com", "https://calendar.google.com/calendar/ical/skylarkbooking%40gmail.com/public/basic.ics", "Skylark", "4401 7th Ave", "Rock Island", "IL", "venue", "https://skylarkqc.com/", True),
]
# LibraryMarket library calendars (permission by email: Moline Library 12/16/26 Rebecca Bacon; East Moline 12/17/26 Bianca Sierra;
# Rock Island 12/17/26 Lisa Lockheart). Link = the library's own event page; address from LOCATION; events held elsewhere (outreach) left out.
LIBMKT = [   # source, feed, venue, city, state, {street address prefix: branch venue}
    ("molinelibrary.org", "https://molinelibrary.librarymarket.com/events/feed/ical", "Moline Public Library", "Moline", "IL", {"3210 41st": "Moline Public Library"}),
    ("eastmolinelibrary.org", "https://eastmoline.librarycalendar.com/events/feed/ical", "East Moline Public Library", "East Moline", "IL", {"745 16th": "East Moline Public Library"}),
    ("rockislandlibrary.org", "https://www.rockislandlibrary.org/events/feed/ical", "Rock Island Public Library", "Rock Island", "IL",
     {"401 19th": "Rock Island Public Library (Downtown)", "2715 30th": "Rock Island Public Library (30/31 Branch)", "9010 Ridgewood": "Rock Island Public Library (Southwest Branch)"}),
]
SIMPLETIX = [("thespotlighttheatreqc.com", "https://thespotlighttheatreqc.simpletix.com/", "The Spotlight Theatre", "1800 7th Ave", "Moline", "IL", "Theatre, Dance & Film")]
PRIVATE = re.compile(r"private|wedding|reception|rental|birthday|b-?day|party for|hold\b|booked|tentative|unavailable|closed|memorial|shower|rehearsal|staff", re.I)
ROUTINE = re.compile(r"trustees|committee|early closing|closing early|closes? early|outreach|school visits?|\bboard (?:of|meeting)|library board|open work hours|take home|\bclosed\b|cancel+ed", re.I)   # library entries that aren't events to go to
NOT_SHOWS = re.compile(r"registration|membership|season pass|giving circle|donat|gift card|\bclass\b|grades \d", re.I)

def _cat(rule, name, desc):
    s = name + " " + desc
    if rule == "venue": return "Comedy" if re.search(r"comed|stand-?up", s, re.I) else "Live Music"
    if re.search(r"concert|live music|band\b|\bsing", name, re.I): return "Live Music"
    if re.search(r"movie|film", name, re.I): return "Theatre, Dance & Film"
    if re.search(r"kid|story ?time|toddler|baby|babies|preschool|famil|teen|tween|lego|grades|children|ages \d", s, re.I): return "Family-Friendly"
    if re.search(r"yoga|tai chi|meditat|fitness|walk", name, re.I): return "Health & Wellness"
    return "Classes & Lectures"

def ical(src, u, venue, addr, city, st, rule, link, public_only):
    un = lambda s: clean(re.sub(r"\\([,;\\])", r"\1", s.replace("\\n", " ").replace("\\N", " ")))
    out = []; t = re.sub(r"\r?\n[ \t]", "", get(u))
    if "BEGIN:VCALENDAR" not in t: raise ValueError("not a calendar feed")
    for b in re.findall(r"(?s)BEGIN:VEVENT(.*?)END:VEVENT", t):
        f = {m[1]: m[2].strip() for m in re.finditer(r"(?m)^(SUMMARY|DTSTART|DTEND|STATUS|UID|DESCRIPTION|LOCATION|CLASS)[^:\r\n]*:(.*)$", b)}
        name, desc = un(f.get("SUMMARY", "")), un(f.get("DESCRIPTION", ""))
        if not name or f.get("STATUS") == "CANCELLED" or f.get("CLASS") in ("PRIVATE", "CONFIDENTIAL"): continue
        if public_only and (len(desc) < 10 or PRIVATE.search(name)): continue
        def when(x):
            if re.fullmatch(r"\d{8}", x): return f"{x[:4]}-{x[4:6]}-{x[6:]}"
            d = datetime.strptime(x.rstrip("Z"), "%Y%m%dT%H%M%S")
            return (d.replace(tzinfo=timezone.utc).astimezone(CT) if x.endswith("Z") else d).strftime("%Y-%m-%dT%H:%M:%S")
        out.append(ev(src, name, when(f["DTSTART"]), "", venue, addr, city, st, _cat(rule, name, desc), link.replace("{uid}", f.get("UID", ""))))
    return out

def libmkt(src, u, venue, city, st, branches):
    """LibraryMarket iCal: one entry per program. Only programs held at the library's own buildings; cancelled ones skipped."""
    un = lambda s: clean(re.sub(r"\\([,;\\])", r"\1", s.replace("\\n", " ").replace("\\N", " ")))
    out = []; t = re.sub(r"\r?\n[ \t]", "", get(u))
    if "BEGIN:VCALENDAR" not in t: raise ValueError("not a calendar feed")
    for b in re.findall(r"(?s)BEGIN:VEVENT(.*?)END:VEVENT", t):
        f = {m[1]: m[2].strip() for m in re.finditer(r"(?m)^(SUMMARY|DTSTART|STATUS|DESCRIPTION|LOCATION|URL)[^:\r\n]*:(.*)$", b)}
        name, desc, loc = un(f.get("SUMMARY", "")), un(f.get("DESCRIPTION", "")), un(f.get("LOCATION", ""))
        if not name or f.get("STATUS") == "CANCELLED" or "DTSTART" not in f: continue
        hit = next((k for k in branches if loc.lower().startswith(k.lower())), None)
        if not hit: continue
        x = f["DTSTART"]
        if re.fullmatch(r"\d{8}", x): s = f"{x[:4]}-{x[4:6]}-{x[6:]}"
        else:
            d = datetime.strptime(x.rstrip("Z"), "%Y%m%dT%H%M%S")
            s = (d.replace(tzinfo=timezone.utc).astimezone(CT) if x.endswith("Z") else d).strftime("%Y-%m-%dT%H:%M:%S")
        addr = re.sub(r",\s*" + re.escape(city) + r".*$", "", loc, flags=re.I)
        out.append(ev(src, name, s, "", branches[hit], addr, city, st, _cat("library", name, desc), f.get("URL", "") or u))
    return out

def simpletix(src, u, venue, addr, city, st, cat):
    """The theatre's own ticket page: one entry per performance. Class sign-ups, passes and donations are left out."""
    page = get(u); boxes = re.findall(r'(?s)<a title="([^"]+)" href="(https://www\.simpletix\.com/e/[^"]+)"(.*?)</a>', page); out = []
    if not boxes: raise ValueError("no shows found on the ticket page")
    for name, link, rest in boxes:
        name = clean(name); d = re.search(r"(\d{1,2}/\d{1,2}/\d{4})", rest)
        if not d or "Event is Over" in rest or NOT_SHOWS.search(name): continue
        first = datetime.strptime(d.group(1), "%m/%d/%Y").date()
        if not date.today() <= first <= date.today() + timedelta(days=DAYS): continue
        shows = [x for s in re.findall(r'(?s)<script type="application/ld[^"]*json">(.*?)</script>', get(link)) for x in _ld(s) if x.get("startDate")]
        for x in shows:
            s = datetime.fromisoformat(x["startDate"].replace("Z", "+00:00"))
            out.append(ev(src, name, (s.astimezone(CT) if s.tzinfo else s).strftime("%Y-%m-%dT%H:%M:%S"), "", venue, addr, city, st, cat, link))
    return out

def _ld(s):
    try: j = json.loads(s)
    except ValueError: return []
    return [x for x in (j if isinstance(j, list) else [j]) if isinstance(x, dict)]

# Venues' own event pages (permission by email 12/16-12/17/26: Crawford Brew Works, Chris Chance; Jennie's Boxcar, Crystal Reickard;
# The Black Box Theatre). Name, date, time and a link to their page only.
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
def _next_date(mon, day):
    """A month/day with no year: the next one on or after today (a page lists upcoming events only)."""
    t = date.today(); d = date(t.year, MONTHS[mon[:3].lower()], int(day))
    return d if d >= t - timedelta(days=1) else date(t.year + 1, d.month, d.day)
def _hm(s):
    m = re.search(r"(\d{1,2}):(\d{2}) ?([ap])\.?m", s or "", re.I)
    return "" if not m else datetime.strptime(f"{m[1]}:{m[2]} {m[3].upper()}M", "%I:%M %p").strftime("T%H:%M:%S")
VENUE_SKIP = re.compile(r"^closed\b|private|cancel+ed|postponed|special hours|holiday hours|^new years? day$|^comedy$", re.I)   # opening-hours notes, not events

def crawford(src, u, venue, addr, city, st, cat):
    page = get(u); out = []
    rows = re.findall(r'(?s)<div class="events__event">\s*<div class="events__date">\s*([A-Za-z]{3,9})\.? (\d{1,2})\s*</div>\s*<div class="events__title">(.*?)</div>\s*<div class="events__time">(.*?)</div>', page)
    if "events__group" not in page: raise ValueError("event list not found on the page")
    for mon, day, name, tm in rows:
        out.append(ev(src, clean(name), _next_date(mon, day).isoformat() + _hm(tm), "", venue, addr, city, st, cat, u))
    return out

def spothopper(src, u, venue, addr, city, st, cat):
    """SpotHopper event pages (Jennie's Boxcar): title, weekday + month + day, time range."""
    page = get(u); out = []
    blocks = re.findall(r'(?s)class="row event-content">(.*?)class="event-add-to-calendar"', page)
    if not blocks: raise ValueError("event list not found on the page")
    for b in blocks:
        n = re.search(r"<h2>(.*?)</h2>", b); d = re.search(r"<h3>\s*\w+day,? ([A-Za-z]+) (\d{1,2})", b); tm = re.search(r'class="event-time">(.*?)</h3>', b)
        if not n or not d: continue
        out.append(ev(src, clean(n.group(1)), _next_date(d.group(1), d.group(2)).isoformat() + _hm(tm.group(1) if tm else ""), "", venue, addr, city, st, cat, u))
    return out

def littlebox(src, u, venue, addr, city, st, cat):
    """LittleBoxOffice (Nutickets) shop page: the event list is in the page's data."""
    m = re.search(r'data-page="([^"]+)"', get(u))
    if not m: raise ValueError("event data not found on the page")
    j = json.loads(unescape(m.group(1))); out = []
    for e in j["props"]["events"]["data"]:
        if e.get("status_slug") != "published": continue
        out.append(ev(src, clean(e["name"]), e["start_datetime"].replace(" ", "T"), "", venue, addr, city, st, cat, f"{u.rsplit('/', 1)[0]}/events/{e['id']}"))
    return out

PAGES = [   # function, source, page, venue, address, city, state, category
    (crawford, "crawfordbrewworks.com", "https://www.crawfordbrewworks.com/events", "Crawford Brew Works", "3659 Devils Glen Road", "Bettendorf", "IA", "Live Music"),
    (spothopper, "jenniesboxcar.com", "https://jenniesboxcar.com/east-moline-jennies-boxcar-events", "Jennie's Boxcar", "545 12th Avenue", "East Moline", "IL", "Live Music"),
    (littlebox, "blackboxtheatre.littleboxoffice.com", "https://blackboxtheatre.littleboxoffice.com/browse", "The Black Box Theatre", "1623 5th Avenue", "Moline", "IL", "Theatre, Dance & Film"),
]

def fetch_org_feeds():
    out, report = [], []
    pages = [(r[0], r[1:]) for r in PAGES]
    for fn, rows in ((tribe, TRIBE), (civic, CIVIC), (ical, ICAL), (libmkt, LIBMKT), (simpletix, SIMPLETIX)) + tuple((f, [r]) for f, r in pages):
        for r in rows:
            try:
                got = fn(*r)
                bad = ROUTINE if fn in (ical, libmkt) else VENUE_SKIP if fn in (crawford, spothopper, littlebox) else SKIP
                keep = [e for e in got if not bad.search(e["name"]) and date.today().isoformat() <= e["start"][:10] <= (date.today()+timedelta(days=DAYS)).isoformat()]
                out += keep; report.append((r[0], len(got), len(keep), "ok"))
            except Exception as x: report.append((r[0], 0, 0, f"FAILED {type(x).__name__}: {x}"[:90]))
    return out, report

if __name__ == "__main__":
    import sys; sys.stdout.reconfigure(encoding="utf-8")
    ev_, rep = fetch_org_feeds()
    for r in rep: print(*r)
    for e in sorted(ev_, key=lambda e: e["start"]): print(e["start"], "|", e["name"], "|", e["venue"], "|", e["address"], "|", e["city"], e["state"], "|", e["source"])
