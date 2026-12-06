from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup


def same_origin(first_url: str, second_url: str) -> bool:
    first = urlsplit(first_url)
    second = urlsplit(second_url)
    return (
        first.scheme == second.scheme
        and first.netloc.lower() == second.netloc.lower()
    )


def find_assets(html: str, page_url: str) -> tuple[list[str], list[str]]:
    """Find directly linked, same-site CSS and JavaScript URLs."""
    soup = BeautifulSoup(html, "lxml")

    css_urls = [
        urljoin(page_url, tag["href"])
        for tag in soup.select('link[rel~="stylesheet"][href]')
    ]
    js_urls = [
        urljoin(page_url, tag["src"])
        for tag in soup.select("script[src]")
    ]

    css_urls = [url for url in css_urls if same_origin(page_url, url)]
    js_urls = [url for url in js_urls if same_origin(page_url, url)]
    return css_urls, js_urls
