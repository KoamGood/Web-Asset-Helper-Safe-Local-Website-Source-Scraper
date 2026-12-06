from bs4 import BeautifulSoup


def extract_description(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for attributes in (
        {"name": "description"},
        {"property": "og:description"},
    ):
        tag = soup.find("meta", attrs=attributes)
        if tag and tag.get("content"):
            return tag["content"].strip()
    return ""
