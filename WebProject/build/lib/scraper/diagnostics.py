import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def _safe_url(value: str) -> str:
    try:
        parts = urlsplit(value)
        hostname = parts.hostname
        if not parts.scheme or not hostname:
            return value.split("?", 1)[0].split("#", 1)[0]
        host = f"[{hostname}]" if ":" in hostname else hostname
        try:
            port = parts.port
        except ValueError:
            port = None
        netloc = host + (f":{port}" if port else "")
        return urlunsplit((parts.scheme, netloc, parts.path, "", ""))
    except ValueError:
        return value.split("?", 1)[0].split("#", 1)[0]


def _redact_urls(value: str) -> str:
    return re.sub(
        r"https?://[^\s'\"<>]+",
        lambda match: _safe_url(match.group(0)),
        value,
        flags=re.IGNORECASE,
    )


def _sanitize_message(value: str) -> str:
    value = _redact_urls(value)
    value = re.sub(
        r"(?i)\b(authorization|api[_-]?key|token|password|secret)\b\s*[=:]\s*[^\s,&]+",
        r"\1=<redacted>",
        value,
    )
    value = re.sub(
        r"(?i)\b[A-Z]:\\[^\\\r\n]+",
        "[local path]",
        value,
    )
    value = re.sub(
        r"(?i)(?:/Users/|/home/)[^\s]+",
        "[local path]",
        value,
    )
    return value[:2000]


def append_debug_entry(
    log_path: Path,
    stage: str,
    url: str,
    error: BaseException,
) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    message = _sanitize_message(str(error))
    entry = (
        f"[{timestamp}] {type(error).__name__} during {stage}\n"
        f"URL: {_safe_url(url)}\n"
        f"Message: {message or '(no detail)'}\n\n"
    )
    if log_path.exists() and log_path.stat().st_size > 5_000_000:
        log_path.write_text(
            "[Previous debug log truncated after reaching 5 MB.]\n",
            encoding="utf-8",
        )
    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write(entry)
