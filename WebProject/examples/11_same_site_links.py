from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup


def find_same_site_links(html: str, page_url: str) -> list[str]:
    page = urlsplit(page_url)
    found = []
    for tag in BeautifulSoup(html, "lxml").select("a[href]"):
        link = urlsplit(urljoin(page_url, tag["href"]))
        if link.scheme in {"http", "https"} and link.netloc.lower() == page.netloc.lower():
            found.append(link.geturl())
    return list(dict.fromkeys(found))
