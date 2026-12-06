import httpx


def fetch_html(client: httpx.Client, url: str) -> str:
    """Fetch one page and return its decoded HTML."""
    response = client.get(url)
    response.raise_for_status()
    return response.text


# Example caller:
# with httpx.Client(timeout=15, follow_redirects=True) as client:
#     html = fetch_html(client, "https://example.com")
