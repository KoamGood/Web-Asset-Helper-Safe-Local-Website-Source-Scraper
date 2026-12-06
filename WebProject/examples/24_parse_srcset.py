from urllib.parse import urljoin

from bs4 import BeautifulSoup


def find_srcset_candidates(html: str, page_url: str) -> list[str]:
    """Read basic comma-separated image candidates from srcset attributes."""
    candidates = []
    for tag in BeautifulSoup(html, "lxml").select("img[srcset]"):
        for item in tag["srcset"].split(","):
            parts = item.strip().split()
            if parts:
                candidates.append(urljoin(page_url, parts[0]))
    return candidates
