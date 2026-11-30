from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from xml.etree.ElementTree import Element, SubElement, ElementTree

URL = "https://services.gst.gov.in/services/advisory/advisoryandreleases"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(URL, wait_until="networkidle", timeout=60000)

    html = page.content()
    browser.close()

soup = BeautifulSoup(html, "html.parser")

rss = Element("rss")
rss.set("version", "2.0")

channel = SubElement(rss, "channel")
SubElement(channel, "title").text = "GST Advisories & Releases"
SubElement(channel, "link").text = URL
SubElement(channel, "description").text = "Auto-generated GST advisory feed"

count = 0

for a in soup.find_all("a"):
    href = a.get("href")
    title = a.get_text(strip=True)

    if href and "/read/" in href and title:
        item = SubElement(channel, "item")

        if href.startswith("/"):
            href = "https://services.gst.gov.in" + href

        SubElement(item, "title").text = title
        SubElement(item, "link").text = href
        SubElement(item, "guid").text = href
        SubElement(item, "description").text = title

        count += 1

print("Items found:", count)

ElementTree(rss).write(
    "feed.xml",
    encoding="utf-8",
    xml_declaration=True
)
