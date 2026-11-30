import requests
from bs4 import BeautifulSoup
from xml.etree.ElementTree import Element, SubElement, ElementTree

URL = "https://services.gst.gov.in/services/advisory/advisoryandreleases"

response = requests.get(URL, timeout=30)

print(response.url)
print(response.status_code)
print(response.text[:1000])

response.raise_for_status()

soup = BeautifulSoup(response.text, "html.parser")

rss = Element("rss")
rss.set("version", "2.0")

channel = SubElement(rss, "channel")

SubElement(channel, "title").text = "GST Advisories & Releases"
SubElement(channel, "link").text = URL
SubElement(channel, "description").text = "Auto-generated GST advisory feed"

count = 0

for link in soup.find_all("a"):
    href = link.get("href")
    title = link.get_text(strip=True)

    if href and title and "/read/" in href:
        item = SubElement(channel, "item")

        SubElement(item, "title").text = title

        if href.startswith("/"):
            href = "https://services.gst.gov.in" + href

        SubElement(item, "link").text = href
        SubElement(item, "guid").text = href
        SubElement(item, "description").text = title

        count += 1

        if count >= 20:
            break

ElementTree(rss).write(
    "feed.xml",
    encoding="utf-8",
    xml_declaration=True
)
print("Items found:", count)

with open("debug.html", "w", encoding="utf-8") as f:
    f.write(response.text)
print("Feed updated")
