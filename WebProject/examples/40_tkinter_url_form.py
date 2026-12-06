import tkinter as tk
from urllib.parse import urlsplit


def is_http_url(value: str) -> bool:
    parts = urlsplit(value.strip())
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def build_url_form(root: tk.Tk) -> tk.Entry:
    url_entry = tk.Entry(root, width=60)
    url_entry.pack(padx=12, pady=8)

    def show_validation() -> None:
        status = "Looks like a web URL" if is_http_url(url_entry.get()) else "Enter a full http(s) URL"
        status_label.config(text=status)

    tk.Button(root, text="Check URL", command=show_validation).pack()
    status_label = tk.Label(root, text="")
    status_label.pack(pady=8)
    return url_entry
