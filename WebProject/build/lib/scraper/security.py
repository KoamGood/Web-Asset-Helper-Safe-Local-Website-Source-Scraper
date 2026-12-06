import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit, urlunsplit


SECRET_PATTERNS = {
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "aws_access_key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "github_token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    "bearer_token": re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~-]{12,}\b"),
    "credential_assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|password|passwd|secret|client_secret)\b\s*[=:]\s*[\"']?[A-Za-z0-9+/_.~=-]{8,}"
    ),
}


def scan_sensitive_text(text: str) -> list[str]:
    """Return labels for likely secrets without retaining or reproducing values."""
    if not text:
        return []
    findings = []
    for label, pattern in SECRET_PATTERNS.items():
        if pattern.search(text):
            findings.append(label)
    return findings


def normalize_http_url(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Enter a website host name or URL.")
    if len(value) > 2048:
        raise ValueError("The URL is too long.")

    if value.startswith("//"):
        value = "https:" + value
    elif re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", value):
        scheme = value.split(":", 1)[0].lower()
        if scheme not in {"http", "https"}:
            raise ValueError("Only http:// and https:// URLs are allowed.")
    elif value.lower().startswith(("http:", "https:")):
        raise ValueError("Include // after http: or https:, or enter a host name.")
    else:
        value = "https://" + value

    parts = urlsplit(value)
    if parts.scheme.lower() not in {"http", "https"}:
        raise ValueError("Only http:// and https:// URLs are allowed.")
    if not parts.hostname:
        raise ValueError("A complete host name is required.")
    if parts.username or parts.password:
        raise ValueError("URLs containing credentials are not allowed.")
    if any(character.isspace() for character in value):
        raise ValueError("The URL contains whitespace.")

    hostname = parts.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith(".localhost"):
        raise ValueError("Local hostnames are not allowed.")
    if len(hostname) > 253 or any(
        not (character.isalnum() or character in ".-:")
        for character in hostname
    ):
        raise ValueError("The host name contains invalid characters.")

    try:
        port = parts.port
    except ValueError as error:
        raise ValueError("The URL contains an invalid port.") from error
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("The URL contains an invalid port.")

    host_for_url = f"[{hostname}]" if ":" in hostname else hostname
    return urlunsplit(
        (parts.scheme.lower(), host_for_url + (f":{port}" if port else ""), parts.path or "/", parts.query, "")
    )


def validate_public_url(value: str) -> str:
    normalized = normalize_http_url(value)
    hostname = urlsplit(normalized).hostname
    if hostname is None:
        raise ValueError("A valid host name is required.")

    try:
        addresses = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except (socket.gaierror, socket.timeout, OSError) as error:
        raise ValueError(
            f"Could not resolve host '{hostname}'. Check the spelling and your "
            "internet/DNS connection; enter a registered domain such as example.com."
        ) from error

    if not addresses:
        raise ValueError(f"Host '{hostname}' has no IP address.")

    resolved = set()
    for address in addresses:
        ip_text = address[4][0].split("%", 1)[0]
        try:
            ip_address = ipaddress.ip_address(ip_text)
        except ValueError:
            continue
        resolved.add(ip_address)
        if (
            ip_address.is_private
            or ip_address.is_loopback
            or ip_address.is_link_local
            or ip_address.is_reserved
            or ip_address.is_unspecified
            or ip_address.is_multicast
        ):
            raise ValueError(
                f"Refusing to connect to private or special-use address {ip_address}."
            )
    if not resolved:
        raise ValueError(f"Host '{hostname}' did not resolve to a supported IP address.")
    return normalized


def validate_redirect(base_url: str, redirect_url: str) -> str:
    normalized = validate_public_url(urljoin(base_url, redirect_url))
    base = urlsplit(base_url)
    target = urlsplit(normalized)
    if base.scheme.lower() != target.scheme.lower():
        raise ValueError("Cross-origin redirects are not allowed.")

    base_hostname = (base.hostname or "").lower().removeprefix("www.")
    target_hostname = (target.hostname or "").lower().removeprefix("www.")
    if base_hostname != target_hostname:
        raise ValueError("Cross-origin redirects are not allowed.")

    def effective_port(parts) -> int | None:
        port = parts.port
        if port is not None:
            return port
        return 443 if parts.scheme.lower() == "https" else 80

    if effective_port(base) != effective_port(target):
        raise ValueError("Cross-origin redirects are not allowed.")
    return normalized
