"""Extract only fictional catalog fields from authorized Books to Scrape HTML."""
from urllib.parse import urljoin, urlsplit

from scrapling import Selector


def catalog_url(base, location):
    if not location:
        return None
    result = urljoin(base, location)
    parsed = urlsplit(result)
    if (parsed.scheme == "https" and parsed.netloc == "books.toscrape.com"
            and parsed.path.startswith("/catalogue/") and not parsed.query and not parsed.fragment):
        return result
    return None


def extract_catalog(data, source_url):
    root = Selector(data.decode("utf-8-sig"), adaptive=False, huge_tree=False)
    books = []
    for item in root.css("article.product_pod")[:20]:
        link = item.css("h3 a").first
        name = link.attrib.get("title", "").strip() if link else ""
        detail = catalog_url(source_url, link.attrib.get("href")) if link else None
        if not name or not detail:
            continue
        availability = item.css(".availability").first
        books.append({
            "name": name[:300], "url": detail,
            "price": item.css(".price_color::text").get(default="").strip(),
            "availability": " ".join(availability.get_all_text(separator=" ", strip=True).split()) if availability else "",
        })
    next_link = root.css("li.next a").first
    next_url = catalog_url(source_url, next_link.attrib.get("href")) if next_link else None
    categories = []
    for link in root.css(".side_categories li a")[:64]:
        url = catalog_url(source_url, link.attrib.get("href"))
        label = link.get_all_text(separator=" ", strip=True)
        if url and label:
            categories.append({"name": label[:120], "url": url})
    return books, categories, next_url
