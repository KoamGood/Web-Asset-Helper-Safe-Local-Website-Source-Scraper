# Web Asset Helper

A Python tool for saving and searching HTML, CSS, JavaScript, Python, and image
assets from public websites you own or are authorized to inspect. Use the
terminal interface for crawling and the optional desktop window for a quick
page-and-assets download.

## Highlights

- Crawls same-origin pages and assets, observes `robots.txt`, and supports
  crawl-depth, request-size, retry, and delay limits.
- Rejects credential-bearing URLs and blocks private, loopback, and
  special-use IP addresses, including on redirects.
- Saves downloaded content locally and indexes it for offline search; nothing
  is uploaded by the app.
- Redacts query strings and likely credentials from diagnostics and manifests.
- Detects common secret patterns and reports labels without printing matches.
- Formats copied source for review; formatted HTML removes scripts, embedded
  documents, inline event handlers, and executable URL schemes.

Use this tool only on websites you own or have permission to access. Respect
copyright, terms of service, rate limits, and applicable law. Secret detection
is a best-effort warning, not a guarantee that files are safe to publish.

## Requirements

- Python 3.11 or newer
- Internet access

## Install

```powershell
py -m pip install --upgrade pip
py -m pip install -e .
```

The editable install provides the `webasset` command. Alternatively, run
`py Main.py`.

## Quick start

```powershell
webasset
webasset scrape https://example.com --depth 1 --limit 20
webasset search "login"
webasset status
```

Bare host names try HTTPS first and may fall back to HTTP only after a
connection failure. Explicit `https://` and `http://` URLs never switch
schemes. HTTP errors, certificate failures, and cross-origin redirects do not
trigger a downgrade.

Useful options:

```powershell
webasset scrape https://example.com --depth 3 --limit 200 --timeout 30 --max-bytes 5000000 --delay 1 --retries 3
webasset scrape https://example.com --dry-run --include-images --verbose
webasset search "fetch" --output downloads --category js
webasset --version
```

- `--dry-run` discovers URLs without saving downloaded content.
- `--include-images` downloads same-origin image assets.
- `--format-source` (default) formats copied HTML, CSS, and JavaScript;
  `--raw-source` preserves the received source.
- `--output` changes the local output folder; `--limit` and `--depth` cap the
  crawl.

## Desktop window

Start the optional Tkinter interface with:

```powershell
py -c "from ui.desktop import start_window; start_window()"
```

It saves the page and up to 20 same-origin CSS/JavaScript assets in the chosen
output folder.

## Local data and privacy

Downloaded sites and diagnostics are stored in `downloads/`, which is excluded
from version control by `.gitignore`. Review all files and staged changes
before publishing; the included secret scanner is not a substitute for that
review.

## Development

Run the tests before submitting changes:

```powershell
py -m unittest discover -s tests -v
```

The GitHub Actions workflow runs tests on Python 3.11, 3.12, and 3.13.
Contributions should preserve URL/network safety checks and must not execute
scraped code or bypass `robots.txt`.

## License

MIT License. See [LICENSE](LICENSE).
