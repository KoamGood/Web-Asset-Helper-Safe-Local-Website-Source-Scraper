from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup


def find_same_site_images(html: str, page_url: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    page_origin = urlsplit(page_url)
    images = [
        urljoin(page_url, tag["src"])
        for tag in soup.select("img[src]")
    ]
    return [
        image
        for image in images
        if urlsplit(image).scheme == page_origin.scheme
        and urlsplit(image).netloc.lower() == page_origin.netloc.lower()
    ]
