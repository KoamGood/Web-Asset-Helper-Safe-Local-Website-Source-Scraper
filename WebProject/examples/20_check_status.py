import httpx


def fetch_with_status(client: httpx.Client, url: str) -> httpx.Response:
    response = client.get(url)
    if response.is_error:
        response.raise_for_status()
    return response
