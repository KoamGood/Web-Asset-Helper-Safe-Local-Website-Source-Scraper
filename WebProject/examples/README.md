# Learning examples

These numbered files are standalone learning snippets that show how individual
parts of a web scraper can be built. They are not the application entry point.
For the finished Web Asset Helper, see the [main README](../README.md); run it
with `py Main.py --help` or install it to use the `webasset` command.

## 1. Set up and start the terminal app

From the project folder in PowerShell, create a virtual environment and install the listed packages:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Main.py --help
```

The finished [`Main.py`](../Main.py) is the CLI entry point. The application
modules are grouped under [`scraper/`](../scraper/) and [`ui/`](../ui/). Begin
with [01_terminal_command.py](./01_terminal_command.py), then use
[26_main_entrypoint.py](./26_main_entrypoint.py) to compare a minimal entry
point with the finished app.

```powershell
.\.venv\Scripts\python.exe Main.py scrape https://example.com
```

## 2. Add the page-fetching steps in this order

For a quick first attempt, copy/adapt each function into `Main.py`. To keep the project organized, put fetching work in `scraper/fetching.py`, HTML work in `scraper/parsing.py`, robots checks in `scraper/robots.py`, and file output in `scraper/saving.py`. `Main.py` imports those modules and connects their functions. Each module imports the libraries it uses; you do not need to put every library import in `Main.py`. **Do not import files by their numbered names**; names such as `02_fetch_html.py` are teaching examples.

1. **Check the input URL:** [06_validate_url.py](./06_validate_url.py), then [07_normalize_url.py](./07_normalize_url.py).
2. **Prepare the client and check crawl permission:** use the shared `httpx.Client` pattern in [02_fetch_html.py](./02_fetch_html.py), then use [05_check_robots.py](./05_check_robots.py) to check permission before fetching the page.
3. **Fetch one page:** call the fetch function from [02_fetch_html.py](./02_fetch_html.py) with that same client.
4. **Check the response:** [20_check_status.py](./20_check_status.py), [13_check_content_type.py](./13_check_content_type.py), and [23_inspect_headers.py](./23_inspect_headers.py).
5. **Read useful page data:** [08_extract_title.py](./08_extract_title.py), [09_extract_page_text.py](./09_extract_page_text.py), and [10_extract_metadata.py](./10_extract_metadata.py).
6. **Find directly linked resources:** [03_find_assets.py](./03_find_assets.py) and [12_extract_image_sources.py](./12_extract_image_sources.py). [11_same_site_links.py](./11_same_site_links.py) is for listing page links, not recursively crawling them. Start with same-site CSS and JavaScript only.
7. **Prepare and save output:** [15_create_output_folders.py](./15_create_output_folders.py), [14_safe_asset_name.py](./14_safe_asset_name.py), [04_save_files.py](./04_save_files.py), and [16_download_limited_asset.py](./16_download_limited_asset.py).
8. **Keep the work bounded:** [18_deduplicate_urls.py](./18_deduplicate_urls.py), [22_limit_asset_count.py](./22_limit_asset_count.py), and [21_polite_pause.py](./21_polite_pause.py).
9. **Show the result:** [25_terminal_summary.py](./25_terminal_summary.py). When the steps work together, run `.\.venv\Scripts\python.exe Main.py https://example.com`.

The smallest useful version is steps 1-7. Add the remaining safeguards before processing more than one page. Only fetch pages and assets you are authorized to access; do not bypass site restrictions. A web page can expose HTML, CSS, and JavaScript sent to the browser, but not private server-side Python code.

## 3. Make the terminal interface friendlier

Add these after the basic one-URL flow works:

1. [27_typer_options.py](./27_typer_options.py) adds options such as output folder and an asset limit.
2. [29_terminal_menu.py](./29_terminal_menu.py) and [30_terminal_confirmation.py](./30_terminal_confirmation.py) add interactive choices.
3. [31_terminal_panel.py](./31_terminal_panel.py) and [32_terminal_table.py](./32_terminal_table.py) improve the display.
4. [33_terminal_progress.py](./33_terminal_progress.py) shows progress for a bounded list.
5. [34_terminal_errors.py](./34_terminal_errors.py) and [35_terminal_logging.py](./35_terminal_logging.py) help report problems.
6. When you need several command groups, study [28_typer_subcommands.py](./28_typer_subcommands.py).

## 4. Optional: make a desktop GUI

Tkinter is included with many Windows Python installations; test it with `py -m tkinter`. A GUI can reuse the same fetch/parse/save functions as the CLI, but should have separate input and display code. Build the GUI in this order:

1. Create a window: [39_tkinter_window.py](./39_tkinter_window.py).
2. Add a URL field and validation: [40_tkinter_url_form.py](./40_tkinter_url_form.py).
3. Add an output-folder chooser: [41_tkinter_folder_picker.py](./41_tkinter_folder_picker.py).
4. Organize controls and results: [45_tkinter_layout.py](./45_tkinter_layout.py).
5. Run network work off the UI thread: [42_tkinter_worker.py](./42_tkinter_worker.py).
6. Display its result safely: [43_tkinter_poll_results.py](./43_tkinter_poll_results.py); show input problems with [44_tkinter_error_dialog.py](./44_tkinter_error_dialog.py).

## 5. Extra examples for when you need them

- CSS references and responsive images: [19_parse_css_references.py](./19_parse_css_references.py), [24_parse_srcset.py](./24_parse_srcset.py).
- JSON settings and a saved manifest: [37_json_settings.py](./37_json_settings.py), [17_write_manifest.py](./17_write_manifest.py).
- Reusable paths and output folders: [36_app_paths.py](./36_app_paths.py), [38_output_directories.py](./38_output_directories.py).

Keep the first version to one page and its directly linked assets. If the project grows, move reusable functions into normal files such as `scraper/fetching.py`, `scraper/parsing.py`, and `scraper/saving.py`, then import those modules from `Main.py`.
