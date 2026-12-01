import sys, json
from datetime import datetime, timezone
from email.utils import format_datetime
from xml.etree.ElementTree import Element, SubElement, ElementTree
from playwright.sync_api import sync_playwright

BASE = "https://services.gst.gov.in"
PAGE = BASE + "/services/advisory/advisoryandreleases"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

captured = {}   # url -> parsed JSON

def on_response(r):
    if "json" in r.headers.get("content-type", "") and r.url.startswith(BASE + "/master/"):
        try:
            captured[r.url] = r.json()
        except Exception:
            pass

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(user_agent=UA, locale="en-IN")
    page = ctx.new_page()
    page.on("response", on_response)
    page.goto(PAGE, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(8000)
    # The page may have separate tabs (e.g. Advisories / Releases / News); open each
    for label in ["Advisories", "Releases", "News"]:
        try:
            loc = page.get_by_text(label, exact=True)
            if loc.count():
                loc.first.click(timeout=3000)
                page.wait_for_timeout(4000)
        except Exception:
            pass
    browser.close()

print("Data responses captured:", len(captured))
for url, data in captured.items():
    print("URL:", url)
    print("  Sample:", json.dumps(data, ensure_ascii=False)[:600])

TITLE_KEYS = ("title", "subject", "name", "heading", "advisorytitle")
DATE_KEYS  = ("date", "pubdate", "updateddate", "releasedate", "advisorydate", "createddate")
LINK_KEYS = ("linkurl", "url", "link", "path", "href", "pdfurl", "filepath")
DESC_KEYS  = ("description", "desc", "content", "summary", "details")
ID_KEYS    = ("id", "advisoryid", "code", "newsid")

def find_lists(data):
    out = []
    if isinstance(data, list):
        if data and all(isinstance(x, dict) for x in data):
            out.append(data)
        for x in data:
            out += find_lists(x)
    elif isinstance(data, dict):
        for v in data.values():
            out += find_lists(v)
    return out

def pick(rec, keys):
    low = {k.lower(): v for k, v in rec.items()}
    for k in keys:
        if low.get(k) not in (None, ""):
            return str(low[k])
    return ""

def parse_date(s):
    if not s:
        return None
    if s.isdigit() and len(s) >= 12:                      # epoch milliseconds
        return datetime.fromtimestamp(int(s) / 1000, tz=timezone.utc)
    for f in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
             "%m/%d/%Y", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d-%b-%Y", "%b %d, %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s.strip(), f).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None

items, seen = [], set()
for data in captured.values():
    for lst in find_lists(data):
        for rec in lst:
            title = pick(rec, TITLE_KEYS)
            if not title:
                continue
            link = pick(rec, LINK_KEYS)
            if link.startswith("/"):
                link = BASE + link
            rec_id = pick(rec, ID_KEYS)
            if not link and rec_id.isdigit():
                link = "https://www.gst.gov.in/newsandupdates/read/" + rec_id
            link = link or PAGE
            guid = rec_id or (link + "#" + title)
            if guid in seen:
                continue
            seen.add(guid)
            items.append({
                "title": title, "link": link, "guid": guid,
                "desc": pick(rec, DESC_KEYS) or title,
                "date": parse_date(pick(rec, DATE_KEYS)),
            })

items.sort(key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

for data in captured.values():
    for lst in find_lists(data):
        print("Fields:", list(lst[0].keys()))
        print("First record:", {k: v for k, v in lst[0].items() if k != "content"})

print("Items found:", len(items))
if not items:
    print("ERROR: no items found, keeping the existing feed.xml")
    sys.exit(1)

rss = Element("rss", version="2.0")
ch = SubElement(rss, "channel")
SubElement(ch, "title").text = "GST Advisories & Releases"
SubElement(ch, "link").text = PAGE
SubElement(ch, "description").text = "Auto-generated GST advisories, releases and news"
for it in items:
    e = SubElement(ch, "item")
    SubElement(e, "title").text = it["title"]
    SubElement(e, "link").text = it["link"]
    SubElement(e, "guid").text = it["guid"]
    SubElement(e, "description").text = it["desc"]
    if it["date"]:
        SubElement(e, "pubDate").text = format_datetime(it["date"])
ElementTree(rss).write("feed.xml", encoding="utf-8", xml_declaration=True)
print("Wrote feed.xml")
