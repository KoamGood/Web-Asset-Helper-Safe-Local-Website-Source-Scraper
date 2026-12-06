import typer
from rich.console import Console
from rich.progress import Progress
from rich.table import Table
import httpx
from pathlib import Path
from urllib.parse import urlsplit
import json

from scraper import diagnostics, fetching, formatting, indexing, parsing, robots, saving
from scraper.security import normalize_http_url, scan_sensitive_text, validate_public_url
from ui import terminal


app = typer.Typer(invoke_without_command=True, no_args_is_help=False)
console = Console()
PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = PROJECT_ROOT / "downloads"
__version__ = "1.0.0"


def record_debug_error(
    log_path: Path,
    stage: str,
    url: str,
    error: BaseException,
) -> None:
    try:
        diagnostics.append_debug_entry(log_path, stage, url, error)
    except OSError as log_error:
        console.print(
            f"[red]Could not write debug log {log_path}: {log_error}[/red]"
        )


def http_status_reason(error: httpx.HTTPError) -> str | None:
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        if status == 404:
            return "Resource not found (404)"
        if status == 410:
            return "Resource no longer available (410)"
        if status == 403:
            return "Blocked by the server (403)"
        if status == 401:
            return "Authentication required (401)"
    return None


def friendly_network_error(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.TimeoutException):
        return "The server did not respond before the timeout."
    if isinstance(error, httpx.ConnectError):
        return "The server could not be reached. Check the URL and internet connection."
    if isinstance(error, httpx.RemoteProtocolError):
        return "The server closed the connection unexpectedly."
    if isinstance(error, httpx.TooManyRedirects):
        return "The server created a redirect loop."
    return "A network request failed unexpectedly."


@app.callback()
def main(
    context: typer.Context,
    version: bool = typer.Option(False, "--version", "-V", help="Show the installed version."),
) -> None:
    """Show the interactive menu when no subcommand is provided."""
    if version:
        console.print(f"Web Asset Helper {__version__}")
        raise typer.Exit()
    if context.invoked_subcommand is None:
        menu()


@app.command()
def inspect(
    url: str,
    output: Path = typer.Option(DEFAULT_OUTPUT, "--output", "-o"),
    limit: int = typer.Option(20, "--limit", "-l", min=1, max=100),
) -> None:
    """Backward-compatible alias for the scrape command."""
    scrape(
        url=url,
        output=output,
        limit=limit,
        depth=1,
        timeout=15.0,
        max_bytes=2_000_000,
        delay=0.5,
        retries=2,
        dry_run=False,
        include_images=False,
        format_source=True,
    )


@app.command()
def scrape(
    url: str,
    output: Path = typer.Option(DEFAULT_OUTPUT, "--output", "-o"),
    limit: int = typer.Option(20, "--limit", "-l", min=1, max=500),
    depth: int = typer.Option(1, "--depth", "-d", min=0, max=5),
    timeout: float = typer.Option(15.0, "--timeout", min=1.0, max=120.0),
    max_bytes: int = typer.Option(2_000_000, "--max-bytes", min=1024, max=50_000_000),
    delay: float = typer.Option(0.5, "--delay", min=0.0, max=30.0),
    retries: int = typer.Option(2, "--retries", min=0, max=5),
    dry_run: bool = typer.Option(False, "--dry-run"),
    include_images: bool = typer.Option(False, "--include-images"),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
    format_source: bool = typer.Option(
        True,
        "--format-source/--raw-source",
        help="Format copied HTML, CSS, and JavaScript for readability.",
    ),
) -> None:
    """Crawl and scrape HTML, CSS, JavaScript, and Python source."""
    entered_url = url.strip()
    allow_http_fallback = not entered_url.lower().startswith(
        ("http://", "https://")
    )
    try:
        url = validate_public_url(normalize_http_url(url))
    except ValueError as error:
        record_debug_error(output / "debug.txt", "URL validation", url, error)
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(code=2) from error

    debug_log = output / "debug.txt"
    terminal.show_welcome(console)
    with httpx.Client(
        headers={
            "User-Agent": "WebAssetHelper/1.0",
            "Accept-Encoding": "identity",
        },
    ) as client:
        try:
            url, parser, used_http_fallback = robots.load_robots_for_url(
                client,
                url,
                allow_http_fallback=allow_http_fallback,
            )
            if used_http_fallback:
                console.print(
                    "[yellow]HTTPS was unavailable; using HTTP for this site. "
                    "Traffic will not be encrypted.[/yellow]"
                )
            if not parser.can_fetch("*", url):
                record_debug_error(
                    debug_log,
                    "robots.txt policy",
                    url,
                    PermissionError("robots.txt does not allow fetching this page."),
                )
                console.print("[red]robots.txt does not allow fetching this page.[/red]")
                raise typer.Exit(code=1)

            folders = saving.create_site_output_folder(output, url)
            downloaded: list[str] = []
            skipped: list[tuple[str, str]] = []
            failed: list[tuple[str, str]] = []
            sensitive_findings: set[str] = set()
            integrity_records: list[dict[str, object]] = []
            visited: set[str] = set()
            queue: list[tuple[str, int]] = [(url, 0)]
            page_number = 0

            with Progress() as progress:
                task = progress.add_task("Scraping source", total=None)
                while queue and len(visited) < limit:
                    page_url, current_depth = queue.pop(0)
                    page_url = page_url.strip().split("#")[0]
                    if page_url in visited:
                        continue
                    visited.add(page_url)
                    progress.update(task, description=f"Scraping {page_url}")

                    if not parser.can_fetch("*", page_url):
                        record_debug_error(
                            debug_log,
                            "robots.txt policy",
                            page_url,
                            PermissionError("robots.txt disallows this page."),
                        )
                        continue

                    try:
                        response = fetching.fetch_limited(
                            client,
                            page_url,
                            timeout=timeout,
                            max_bytes=max_bytes,
                            retries=retries,
                            polite_delay=delay,
                            debug_log=debug_log,
                        )
                    except ValueError as error:
                        skipped.append((page_url, str(error)))
                        record_debug_error(debug_log, "page fetch", page_url, error)
                        continue
                    except httpx.HTTPError as error:
                        status_reason = http_status_reason(error)
                        if status_reason:
                            skipped.append((page_url, status_reason))
                        else:
                            failed.append((page_url, str(error)))
                            record_debug_error(debug_log, "page fetch", page_url, error)
                        continue
                    content_type = response.headers.get("content-type", "").lower()
                    path = urlsplit(page_url).path.lower()

                    if "text/html" in content_type or path.endswith((".html", ".htm", "/")):
                        html = response.text
                        sensitive_findings.update(scan_sensitive_text(html))
                        page_number += 1
                        page_name = f"{page_number:03}.html"
                        page_path = folders["html"] / page_name
                        saved_html = formatting.format_html(html) if format_source else html
                        saving.atomic_write_text(page_path, saved_html)
                        integrity_records.append(
                            saving.integrity_record(
                                page_url,
                                "html",
                                saved_html.encode("utf-8"),
                            )
                        )
                        title = parsing.extract_title(html)
                        indexing.add_document(
                            folders["index"],
                            page_url,
                            title,
                            "html",
                            page_path,
                            parsing.extract_visible_text(html),
                        )
                        downloaded.append(page_url)

                        css_urls, js_urls = parsing.find_assets(html, page_url)
                        code_links = parsing.find_code_links(html, page_url)
                        asset_urls = parsing.unique_urls(css_urls + js_urls + code_links)
                        if include_images:
                            asset_urls = parsing.unique_urls(
                                asset_urls + parsing.find_image_sources(html, page_url)
                            )

                        for asset_url in asset_urls:
                            if len(downloaded) >= limit:
                                break
                            if not parser.can_fetch("*", asset_url):
                                skipped.append((asset_url, "Blocked by robots.txt"))
                                record_debug_error(
                                    debug_log,
                                    "robots.txt policy",
                                    asset_url,
                                    PermissionError("robots.txt disallows this asset."),
                                )
                                continue
                            asset_path = urlsplit(asset_url).path.lower()
                            if asset_path.endswith(".css"):
                                category, extension = "css", "css"
                            elif asset_path.endswith((".js", ".mjs")):
                                category, extension = "js", "js" if asset_path.endswith(".js") else "mjs"
                            elif asset_path.endswith((".py", ".pyw")):
                                category, extension = "python", "py"
                            elif include_images and asset_path.endswith(
                                (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico")
                            ):
                                category, extension = "images", "bin"
                            elif asset_path.endswith((".html", ".htm")):
                                if current_depth < depth:
                                    queue.append((asset_url, current_depth + 1))
                                continue
                            else:
                                continue

                            if dry_run:
                                downloaded.append(asset_url)
                                continue

                            try:
                                asset_response = fetching.fetch_limited(
                                    client,
                                    asset_url,
                                    timeout=timeout,
                                    max_bytes=max_bytes,
                                    retries=retries,
                                    polite_delay=delay,
                                    debug_log=debug_log,
                                )
                            except ValueError as error:
                                skipped.append((asset_url, str(error)))
                                record_debug_error(debug_log, "asset fetch", asset_url, error)
                                continue
                            except httpx.HTTPError as error:
                                status_reason = http_status_reason(error)
                                if status_reason:
                                    skipped.append((asset_url, status_reason))
                                else:
                                    failed.append((asset_url, str(error)))
                                    record_debug_error(debug_log, "asset fetch", asset_url, error)
                                continue

                            if category == "images":
                                if "image/" not in asset_response.headers.get("content-type", ""):
                                    skipped.append((asset_url, "Not an image response"))
                                    continue
                                suffix = asset_path.rsplit(".", 1)[-1]
                                extension = suffix if suffix in {"png", "jpg", "jpeg", "gif", "webp", "svg", "ico"} else "bin"
                            else:
                                sensitive_findings.update(
                                    scan_sensitive_text(asset_response.text)
                                )
                                if format_source:
                                    if category == "css":
                                        saved_asset = formatting.format_css(
                                            asset_response.text
                                        ).encode("utf-8")
                                    elif category == "js":
                                        saved_asset = formatting.format_javascript(
                                            asset_response.text
                                        ).encode("utf-8")
                                    else:
                                        saved_asset = asset_response.content
                                else:
                                    saved_asset = asset_response.content

                            if "images" not in folders:
                                folders["images"] = folders["index"].parent / "images"
                            if category == "images":
                                saved_asset = asset_response.content
                            asset_file = saving.save_asset(
                                folders[category],
                                category,
                                len(downloaded) + 1,
                                extension,
                                saved_asset,
                            )
                            integrity_records.append(
                                saving.integrity_record(
                                    asset_url,
                                    category,
                                    saved_asset,
                                )
                            )
                            indexing.add_document(
                                folders["index"],
                                asset_url,
                                asset_url,
                                category,
                                asset_file,
                                asset_response.text,
                            )
                            downloaded.append(asset_url)
                            if category == "css":
                                for reference_url in parsing.find_css_references(
                                    asset_response.text,
                                    asset_url,
                                ):
                                    if len(downloaded) >= limit:
                                        break
                                    if (
                                        not parsing.same_origin(asset_url, reference_url)
                                        or not parser.can_fetch("*", reference_url)
                                    ):
                                        skip_error = PermissionError(
                                            "CSS reference is outside this origin or "
                                            "blocked by robots.txt."
                                        )
                                        skipped.append(
                                            (reference_url, str(skip_error))
                                        )
                                        record_debug_error(
                                            debug_log,
                                            "CSS reference policy",
                                            reference_url,
                                            skip_error,
                                        )
                                        continue
                                    try:
                                        reference_response = fetching.fetch_limited(
                                            client,
                                            reference_url,
                                            timeout=timeout,
                                            max_bytes=max_bytes,
                                            retries=retries,
                                            polite_delay=delay,
                                            debug_log=debug_log,
                                        )
                                    except (httpx.HTTPError, ValueError) as error:
                                        if isinstance(error, httpx.HTTPError):
                                            status_reason = http_status_reason(error)
                                        else:
                                            status_reason = None
                                        if status_reason:
                                            skipped.append((reference_url, status_reason))
                                        else:
                                            failed.append((reference_url, str(error)))
                                            record_debug_error(
                                                debug_log,
                                                "CSS reference fetch",
                                                reference_url,
                                                error,
                                            )
                                        continue
                                    reference_path = urlsplit(reference_url).path.lower()
                                    if reference_path.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico")):
                                        if not include_images:
                                            continue
                                        content_type = reference_response.headers.get(
                                            "content-type", ""
                                        ).lower()
                                        if content_type and "image/" not in content_type:
                                            skipped.append(
                                                (reference_url, "Not an image response")
                                            )
                                            continue
                                        reference_category = "images"
                                        reference_extension = reference_path.rsplit(".", 1)[-1]
                                    else:
                                        continue
                                    reference_file = saving.save_asset(
                                        folders[reference_category],
                                        reference_category,
                                        len(downloaded) + 1,
                                        reference_extension,
                                        reference_response.content,
                                    )
                                    integrity_records.append(
                                        saving.integrity_record(
                                            reference_url,
                                            reference_category,
                                            reference_response.content,
                                        )
                                    )
                                    indexing.add_document(
                                        folders["index"],
                                        reference_url,
                                        reference_url,
                                        reference_category,
                                        reference_file,
                                        "<binary image>",
                                    )
                                    downloaded.append(reference_url)

                        if current_depth < depth:
                            for link in parsing.extract_links(html, page_url):
                                link_path = urlsplit(link).path.lower()
                                if link_path.endswith((".html", ".htm", "/")):
                                    queue.append((link, current_depth + 1))
                    elif path.endswith(".py"):
                        sensitive_findings.update(scan_sensitive_text(response.text))
                        page_name = f"{len(downloaded) + 1:03}.py"
                        page_path = folders["python"] / page_name
                        saving.atomic_write_text(page_path, response.text)
                        integrity_records.append(
                            saving.integrity_record(
                                page_url,
                                "python",
                                response.content,
                            )
                        )
                        indexing.add_document(
                            folders["index"], page_url, page_url, "python", page_path, response.text
                        )
                        downloaded.append(page_url)
        except httpx.HTTPStatusError as error:
            record_debug_error(debug_log, "robots.txt request", url, error)
            terminal.report_http_error(console, error)
        except httpx.HTTPError as error:
            record_debug_error(debug_log, "robots.txt request", url, error)
            console.print(f"[red]{friendly_network_error(error)}[/red]")
            raise typer.Exit(code=1) from error
        except ValueError as error:
            record_debug_error(debug_log, "scrape policy validation", url, error)
            console.print(f"[red]{error}[/red]")
            raise typer.Exit(code=2) from error
        except Exception as error:
            record_debug_error(debug_log, "unexpected scraper error", url, error)
            console.print(
                f"[red]Unexpected scraper error: {error}. "
                f"Details were written to {debug_log}.[/red]"
            )
            raise typer.Exit(code=1) from error

    try:
        saving.write_manifest(
            folders["index"] / "manifest.json",
            url,
            downloaded,
            sensitive_findings=sorted(sensitive_findings),
            records=integrity_records,
        )
    except OSError as error:
        record_debug_error(debug_log, "manifest write", url, error)
        console.print(f"[red]Could not write the scrape manifest: {error}[/red]")
        raise typer.Exit(code=1) from error
    terminal.show_asset_table(console, downloaded)

    summary = Table(title="Scrape summary")
    summary.add_column("Item")
    summary.add_column("Count", justify="right")
    summary.add_row("Saved / discovered", str(len(downloaded)))
    summary.add_row("Skipped", str(len(skipped)))
    summary.add_row("Failed", str(len(failed)))
    summary.add_row("Visited", str(len(visited)))
    summary.add_row("Source formatting", "on" if format_source else "off")
    summary.add_row(
        "Sensitive-content alerts",
        str(len(sensitive_findings)),
    )
    console.print(summary)
    if skipped:
        console.print(f"[yellow]Skipped {len(skipped)} item(s).[/yellow]")
        if verbose:
            for skipped_url, reason in skipped:
                console.print(f"  [yellow]- {skipped_url}: {reason}[/yellow]")
    if failed:
        console.print(f"[red]Failed {len(failed)} item(s):[/red]")
        for failed_url, reason in failed[:10]:
            console.print(f"  [red]- {failed_url}: {reason}[/red]")
    if sensitive_findings:
        labels = ", ".join(sorted(sensitive_findings))
        console.print(
            "[bold yellow]Potential sensitive content detected[/bold yellow]: "
            f"{labels}. Review files before publishing; values were not reproduced "
            "in the terminal or manifest."
        )
    console.print(f"[green]Saved authorized source items to {output}[/green]")
    if debug_log.exists():
        console.print(f"[yellow]Diagnostics were written to {debug_log}[/yellow]")


@app.command()
def search(
    query: str,
    output: Path = typer.Option(DEFAULT_OUTPUT, "--output", "-o"),
    category: str = typer.Option("", "--category", "-c", help="html, css, js, python, or images"),
) -> None:
    """Search scraped HTML, CSS, JavaScript, and Python source."""
    query = query.strip()
    if not query:
        console.print("[red]Enter a search phrase.[/red]")
        raise typer.Exit(code=2)
    category = category.strip().lower()
    allowed_categories = {"html", "css", "js", "python", "images"}
    if category and category not in allowed_categories:
        console.print(
            "[red]Category must be one of: html, css, js, python, images[/red]"
        )
        raise typer.Exit(code=2)
    index_folder = output
    matches = []
    if index_folder.exists():
        for candidate in index_folder.rglob("search-index.json"):
            matches.extend(indexing.search_documents(candidate.parent, query, limit=100))

    unique: dict[str, dict] = {}
    for match in matches:
        if category and str(match.get("category", "")).lower() != category.lower():
            continue
        unique[str(match.get("url", ""))] = match
    terminal.show_search_results(console, query, list(unique.values())[:20])
    if not unique:
        console.print(
            "[yellow]No results. Scrape a site first with: "
            f"{Path(__file__).name} scrape https://example.com[/yellow]"
        )


@app.command()
def menu() -> None:
    """Open an interactive terminal menu."""
    terminal.show_welcome(console)
    while True:
        try:
            action = terminal.ask_action()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[cyan]Goodbye![/cyan]")
            return
        if action == "quit":
            console.print("[cyan]Goodbye![/cyan]")
            return
        if action == "open-folder":
            console.print(str(DEFAULT_OUTPUT.resolve()))
            continue
        if action == "search":
            query = terminal.Prompt.ask("Search query")
            search(query=query, output=DEFAULT_OUTPUT, category="")
            continue
        url = terminal.Prompt.ask(
            "Website (for example example.com or https://example.com)"
        )
        try:
            scrape(
                url=url,
                output=DEFAULT_OUTPUT,
                limit=20,
                depth=1,
                timeout=15.0,
                max_bytes=2_000_000,
                delay=0.5,
                retries=2,
                dry_run=False,
                include_images=False,
                verbose=False,
            )
        except ValueError as error:
            console.print(f"[red]{error}[/red]")
        except typer.Exit as error:
            if error.exit_code:
                console.print(
                    "[yellow]That scrape did not complete. Check the message above "
                    "or downloads/debug.txt, then try another URL.[/yellow]"
                )


@app.command()
def status(
    output: Path = typer.Option(DEFAULT_OUTPUT, "--output", "-o"),
) -> None:
    """Show scraped-site storage and index status."""
    table = Table(title="Web scraper status")
    table.add_column("Item")
    table.add_column("Value")
    table.add_row("Output folder", str(output.resolve()))
    table.add_row("Folder exists", "yes" if output.exists() else "no")
    indexes = list(output.rglob("search-index.json")) if output.exists() else []
    document_count = 0
    category_counts: dict[str, int] = {}
    for index_path in indexes:
        try:
            documents = json.loads(index_path.read_text(encoding="utf-8"))
            if isinstance(documents, list):
                document_count += len(documents)
                for document in documents:
                    if not isinstance(document, dict):
                        continue
                    category = str(document.get("category", "unknown"))
                    category_counts[category] = category_counts.get(category, 0) + 1
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            continue
    table.add_row("Search indexes", str(len(indexes)))
    table.add_row("Indexed documents", str(document_count))
    for category, count in sorted(category_counts.items()):
        table.add_row(f"  {category}", str(count))
    console.print(table)


if __name__ == "__main__":
    app()

