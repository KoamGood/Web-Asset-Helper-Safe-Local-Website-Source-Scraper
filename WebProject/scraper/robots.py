
import ssl
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from scraper.security import validate_public_url, validate_redirect


def load_robots_for_url(
    client: httpx.Client,
    page_url: str,
    *,
    allow_http_fallback: bool = True,
) -> tuple[str, RobotFileParser, bool]:
    """Load robots.txt, choosing HTTP only if HTTPS cannot connect."""
    parts = urlsplit(page_url)
    original_scheme = parts.scheme
    schemes = [original_scheme]
    if original_scheme == "https" and allow_http_fallback:
        schemes.append("http")

    response: httpx.Response | None = None
    page_url_for_scheme = page_url
    robots_url = ""
    downgraded = False
    last_connection_error: httpx.HTTPError | None = None
    for scheme in schemes:
        page_url_for_scheme = page_url.replace(
            f"{original_scheme}://",
            f"{scheme}://",
            1,
        )
        page_url_for_scheme = validate_public_url(page_url_for_scheme)
        parts = urlsplit(page_url_for_scheme)
        robots_url = validate_public_url(
            f"{parts.scheme}://{parts.netloc}/robots.txt"
        )
        try:
            response = client.get(
                robots_url,
                timeout=15.0,
                follow_redirects=False,
            )
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError) as error:
            cause: BaseException | None = error
            seen_causes: set[int] = set()
            while cause is not None and id(cause) not in seen_causes:
                seen_causes.add(id(cause))
                if isinstance(cause, ssl.SSLError):
                    raise error
                cause = cause.__cause__ or cause.__context__
            last_connection_error = error
            continue
        downgraded = scheme != original_scheme
        break
    else:
        if last_connection_error:
            raise last_connection_error
        raise httpx.HTTPError("Could not load robots.txt.")

    if response is None:
        raise httpx.HTTPError("Could not load robots.txt.")

    for _ in range(5):
        if response.status_code not in {301, 302, 303, 307, 308}:
            break
        location = response.headers.get("location")
        if not location:
            raise httpx.HTTPError("robots.txt redirect has no Location header.")
        robots_url = validate_redirect(robots_url, location)
        response = client.get(robots_url, timeout=15.0, follow_redirects=False)
    if response.status_code in {301, 302, 303, 307, 308}:
        raise httpx.TooManyRedirects(
            "robots.txt exceeded the redirect limit.",
            request=response.request,
        )

    parser = RobotFileParser(robots_url)
    if response.status_code == 404:
        parser.parse([])
    else:
        response.raise_for_status()
        parser.parse(response.text.splitlines())

    return page_url_for_scheme, parser, downgraded


def load_robots(client: httpx.Client, page_url: str) -> RobotFileParser:
    """Backward-compatible robots.txt loader."""
    _, parser, _ = load_robots_for_url(client, page_url)
    return parser
