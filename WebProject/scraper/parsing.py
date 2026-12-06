import re
from urllib.parse import urljoin, urldefrag, urlsplit

from bs4 import BeautifulSoup


def same_origin(first_url: str, second_url: str) -> bool:
    first = urlsplit(first_url)
    second = urlsplit(second_url)
    def effective_port(parts) -> int:
        try:
            if parts.port is not None:
                return parts.port
        except ValueError:
            return -1
        return 443 if parts.scheme.lower() == "https" else 80

    return (
        first.scheme.lower() == second.scheme.lower()
        and (first.hostname or "").lower() == (second.hostname or "").lower()
        and effective_port(first) == effective_port(second)
    )


def validate_http_url(value: str) -> str:
    value = value.strip()
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("Expected a complete http:// or https:// URL.")
    return value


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


def unique_urls(urls: list[str]) -> list[str]:
    return list(dict.fromkeys(urldefrag(url)[0] for url in urls))


def extract_title(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    return title or "Untitled page"


def extract_metadata(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "lxml")
    metadata: dict[str, str] = {}
    for tag in soup.select("meta[name], meta[property]"):
        key = tag.get("name") or tag.get("property")
        value = tag.get("content")
        if key and value:
            metadata[str(key).lower()] = str(value).strip()
    return metadata


def extract_visible_text(html: str, limit: int = 50_000) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.select("script, style, noscript, template"):
        tag.decompose()
    text = " ".join(soup.stripped_strings)
    return text[:limit]


def find_image_sources(html: str, page_url: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    sources: list[str] = []
    for tag in soup.select("img[src], source[srcset], img[srcset]"):
        value = tag.get("src")
        if value:
            sources.append(urljoin(page_url, str(value)))
        srcset = tag.get("srcset")
        if srcset:
            for candidate in str(srcset).split(","):
                candidate_url = candidate.strip().split()[0] if candidate.strip() else ""
                if candidate_url:
                    sources.append(urljoin(page_url, candidate_url))
    return unique_urls([url for url in sources if same_origin(page_url, url)])


def extract_links(html: str, page_url: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    links = []
    for tag in soup.select("a[href], iframe[src], link[href], script[src]"):
        value = tag.get("href") or tag.get("src")
        if value:
            links.append(urljoin(page_url, str(value)))
    return unique_urls(
        [url for url in links if same_origin(page_url, url)]
    )


def find_code_links(html: str, page_url: str) -> list[str]:
    """Find Python and generic source-file links."""
    return [
        url
        for url in extract_links(html, page_url)
        if urlsplit(url).path.lower().endswith(
            (".py", ".pyw", ".html", ".htm", ".css", ".js", ".mjs")
        )
    ]


CSS_URL = re.compile(r"""url\(\s*(['"]?)(.*?)\1\s*\)""", re.IGNORECASE)
CSS_IMPORT = re.compile(
    r"""@import\s+(?:url\(\s*)?(['"]?)([^'")\s]+)\1""",
    re.IGNORECASE,
)


def find_css_references(css_text: str, stylesheet_url: str) -> list[str]:
    references = []
    for match in CSS_URL.finditer(css_text):
        value = match.group(2).strip()
        if value and not value.startswith(("data:", "#")):
            references.append(urljoin(stylesheet_url, value))
    for match in CSS_IMPORT.finditer(css_text):
        value = match.group(2).strip()
        if value and not value.startswith(("data:", "#")):
            references.append(urljoin(stylesheet_url, value))
    return unique_urls(references)
