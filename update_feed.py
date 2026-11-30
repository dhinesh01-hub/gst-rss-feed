import sys, json
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from xml.etree.ElementTree import Element, SubElement, ElementTree

URL = "https://services.gst.gov.in/services/advisory/advisoryandreleases"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

json_responses = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(user_agent=UA, locale="en-IN")
    page = ctx.new_page()

    def on_response(r):
        ct = r.headers.get("content-type", "")
        if "json" in ct:
            print("JSON response:", r.status, r.url)
            try:
                json_responses.append((r.url, r.json()))
            except Exception:
                pass

    page.on("response", on_response)
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(8000)          # let the app render

    page.screenshot(path="debug.png", full_page=True)
    html = page.content()
    open("debug.html", "w", encoding="utf-8").write(html)
    print("Page title:", page.title())
    browser.close()

soup = BeautifulSoup(html, "html.parser")
links = soup.find_all("a", href=True)
print("Total <a> tags:", len(links))
for a in links[:30]:
    print("  ", a["href"], "|", a.get_text(strip=True)[:60])

items = []
for a in links:
    href, title = a["href"], a.get_text(strip=True)
    if "/read/" in href and title:
        if href.startswith("/"):
            href = "https://services.gst.gov.in" + href
        items.append((title, href))

print("Items found:", len(items))

if not items:
    print("ERROR: no items found, keeping the existing feed.xml")
    sys.exit(1)                          # fail the run, don't overwrite

rss = Element("rss", version="2.0")
ch = SubElement(rss, "channel")
SubElement(ch, "title").text = "GST Advisories & Releases"
SubElement(ch, "link").text = URL
SubElement(ch, "description").text = "Auto-generated GST advisory feed"
for title, href in items:
    it = SubElement(ch, "item")
    SubElement(it, "title").text = title
    SubElement(it, "link").text = href
    SubElement(it, "guid").text = href
    SubElement(it, "description").text = title
ElementTree(rss).write("feed.xml", encoding="utf-8", xml_declaration=True)
