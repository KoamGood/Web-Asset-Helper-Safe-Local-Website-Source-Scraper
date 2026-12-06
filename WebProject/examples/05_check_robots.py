from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx


def load_robots(
    client: httpx.Client,
    page_url: str,
) -> RobotFileParser:
    """Load robots.txt for the page's origin."""
    parts = urlsplit(page_url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    response = client.get(robots_url)

    parser = RobotFileParser(robots_url)
    if response.status_code == 404:
        parser.parse([])
    else:
        response.raise_for_status()
        parser.parse(response.text.splitlines())

    return parser


# Before fetching a URL, check:
# if not robots.can_fetch("MyLearningScraper/0.1", url):
#     raise PermissionError("robots.txt disallows this URL")
