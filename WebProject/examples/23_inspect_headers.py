import httpx


def useful_headers(response: httpx.Response) -> dict[str, str | None]:
    names = ("content-type", "content-length", "last-modified", "etag")
    return {name: response.headers.get(name) for name in names}
