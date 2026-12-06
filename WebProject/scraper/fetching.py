import time
from pathlib import Path

import httpx

from scraper.diagnostics import append_debug_entry
from scraper.security import validate_public_url, validate_redirect


def fetch_html(client: httpx.Client, url: str, timeout: float = 15.0) -> str:
    """Fetch HTML with redirect and private-network validation."""
    current_url = validate_public_url(url)
    for _ in range(6):
        response = client.get(
            current_url,
            timeout=timeout,
            follow_redirects=False,
        )
        if response.status_code in {301, 302, 303, 307, 308}:
            location = response.headers.get("location")
            if not location:
                raise httpx.HTTPError("Redirect response has no Location header.")
            current_url = validate_redirect(current_url, location)
            continue
        response.raise_for_status()
        return response.text
    raise httpx.TooManyRedirects(
        "Request exceeded the redirect limit.",
        request=response.request,
    )


def fetch_limited(
    client: httpx.Client,
    url: str,
    *,
    timeout: float = 15.0,
    max_bytes: int = 2_000_000,
    retries: int = 2,
    polite_delay: float = 0.0,
    debug_log: Path | None = None,
) -> httpx.Response:
    if max_bytes <= 0:
        raise ValueError("The response size limit must be greater than zero.")
    if retries < 0:
        raise ValueError("The retry count cannot be negative.")

    url = validate_public_url(url)
    last_error: Exception | None = None
    identity_fallback = False
    attempt = 0
    max_attempts = retries + 1

    while attempt < max_attempts:
        if polite_delay:
            time.sleep(polite_delay)
        try:
            current_url = url
            for _ in range(6):
                with client.stream(
                    "GET",
                    current_url,
                    timeout=timeout,
                    follow_redirects=False,
                    headers=(
                        {"Accept-Encoding": "identity"}
                        if identity_fallback
                        else None
                    ),
                ) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        location = response.headers.get("location")
                        if not location:
                            raise httpx.HTTPError("Redirect response has no Location header.")
                        current_url = validate_redirect(current_url, location)
                        continue

                    if not response.is_success:
                        raise httpx.HTTPStatusError(
                            f"Unexpected HTTP status {response.status_code}.",
                            request=response.request,
                            response=response,
                        )
                    response.raise_for_status()
                    content_length = response.headers.get("content-length")
                    if content_length:
                        try:
                            declared_size = int(content_length)
                        except ValueError as error:
                            raise ValueError("Server returned an invalid Content-Length.") from error
                        if declared_size < 0:
                            raise ValueError("Server returned an invalid Content-Length.")
                        if declared_size > max_bytes:
                            raise ValueError(
                                f"Response exceeds the {max_bytes}-byte limit."
                            )

                    chunks = []
                    received = 0
                    for chunk in response.iter_bytes():
                        received += len(chunk)
                        if received > max_bytes:
                            raise ValueError(
                                f"Response exceeds the {max_bytes}-byte limit."
                            )
                        chunks.append(chunk)

                    content = b"".join(chunks)
                    return httpx.Response(
                        response.status_code,
                        headers=response.headers,
                        content=content,
                        request=response.request,
                        extensions=response.extensions,
                    )
            raise httpx.TooManyRedirects(
                "Request exceeded the redirect limit.",
                request=None,
            )
        except httpx.DecodingError as error:
            last_error = error
            if not identity_fallback:
                identity_fallback = True
                max_attempts += 1
                if debug_log is not None:
                    append_debug_entry(
                        debug_log,
                        "compressed response decoding; retrying without compression",
                        url,
                        error,
                    )
        except httpx.HTTPStatusError as error:
            status_code = error.response.status_code
            if status_code < 500 and status_code not in {408, 429}:
                raise
            last_error = error
        except httpx.TransportError as error:
            last_error = error
        except httpx.HTTPError:
            raise
        except ValueError:
            raise
        if attempt < max_attempts - 1:
            time.sleep(min(2 ** attempt, 5))
        attempt += 1

    if last_error is None:
        raise httpx.HTTPError("Request failed without a reported network error.")
    raise last_error
