import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import queue
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from scraper import fetching, formatting, indexing, parsing, robots, saving
from scraper.security import normalize_http_url, validate_public_url


def is_http_url(value: str) -> bool:
    try:
        normalize_http_url(value)
        validate_public_url(normalize_http_url(value))
    except ValueError:
        return False
    return True


def start_window() -> None:
    root = tk.Tk()
    root.title("Web Asset Helper")
    root.geometry("640x360")
    root.resizable(False, False)

    tk.Label(root, text="Web Asset Helper", font=("Segoe UI", 18)).pack(pady=12)

    form = tk.Frame(root, padx=12)
    form.pack(fill="x")
    tk.Label(form, text="URL:").pack(side="left")
    url_entry = tk.Entry(form, width=50)
    url_entry.pack(side="left", padx=8)

    output_var = tk.StringVar(value=str(Path.cwd() / "downloads"))
    output_row = tk.Frame(root, padx=12, pady=8)
    output_row.pack(fill="x")
    tk.Label(output_row, text="Output:").pack(side="left")
    tk.Label(output_row, textvariable=output_var).pack(side="left", padx=8)

    status = tk.Label(root, text="Ready", anchor="w")
    status.pack(fill="x", padx=12, pady=8)
    result_queue: queue.Queue[tuple[str, str]] = queue.Queue()

    def choose_output() -> None:
        folder = filedialog.askdirectory(title="Choose an output folder")
        if folder:
            output_var.set(folder)

    def poll_results() -> None:
        try:
            kind, message = result_queue.get_nowait()
        except queue.Empty:
            root.after(100, poll_results)
            return
        status.config(text=message)
        if kind == "error":
            messagebox.showerror("Fetch failed", message)

    def worker(url: str, output_folder: Path) -> None:
        try:
            normalized = validate_public_url(normalize_http_url(url))
            with httpx.Client(
                timeout=15.0,
                headers={"User-Agent": "WebAssetHelper/1.0"},
            ) as client:
                normalized, parser, _ = robots.load_robots_for_url(
                    client,
                    normalized,
                    allow_http_fallback=not url.lower().startswith(
                        ("http://", "https://")
                    ),
                )
                if not parser.can_fetch("*", normalized):
                    raise ValueError("robots.txt does not allow fetching this page.")
                response = fetching.fetch_limited(client, normalized)
                html = response.text
                css_urls, js_urls = parsing.find_assets(html, normalized)
                folders = saving.create_site_output_folder(output_folder, normalized)
                safe_html = formatting.format_html(html)
                page_path = saving.save_page(folders["html"], safe_html)
                indexing.add_document(
                    folders["index"],
                    normalized,
                    parsing.extract_title(html),
                    "html",
                    page_path,
                    parsing.extract_visible_text(html),
                )
                saved_assets = [normalized]
                asset_count = 0
                for asset_url in parsing.unique_urls(css_urls + js_urls)[:20]:
                    if not parser.can_fetch("*", asset_url):
                        continue
                    asset_path = urlsplit(asset_url).path.lower()
                    if asset_path.endswith(".css"):
                        category, extension = "css", "css"
                    elif asset_path.endswith((".js", ".mjs")):
                        category, extension = "js", "js" if asset_path.endswith(".js") else "mjs"
                    else:
                        continue
                    asset_response = fetching.fetch_limited(client, asset_url)
                    text = asset_response.text
                    saved = (
                        formatting.format_css(text).encode("utf-8")
                        if category == "css"
                        else formatting.format_javascript(text).encode("utf-8")
                    )
                    asset_file = saving.save_asset(
                        folders[category],
                        category,
                        asset_count + 1,
                        extension,
                        saved,
                    )
                    indexing.add_document(
                        folders["index"],
                        asset_url,
                        asset_url,
                        category,
                        asset_file,
                        text,
                    )
                    asset_count += 1
                    saved_assets.append(asset_url)
            saving.write_manifest(
                folders["index"] / "manifest.json",
                normalized,
                saved_assets,
            )
            count = asset_count
            result_queue.put(("ok", f"Saved page and {count} same-site asset(s)."))
        except (httpx.HTTPError, OSError, ValueError) as error:
            result_queue.put(("error", str(error)))

    def start_fetch() -> None:
        url = url_entry.get()
        if not is_http_url(url):
            messagebox.showerror(
                "Invalid URL",
                "Enter a public http:// or https:// URL, or a public host name.",
            )
            return
        status.config(text="Fetching...")
        threading.Thread(
            target=worker,
            args=(url, Path(output_var.get())),
            daemon=True,
        ).start()

    tk.Button(output_row, text="Choose folder", command=choose_output).pack(side="right")
    tk.Button(root, text="Fetch page", command=start_fetch).pack(pady=8)
    root.after(100, poll_results)
    root.mainloop()
