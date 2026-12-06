from rich.progress import Progress


def process_urls(urls: list[str]) -> None:
    with Progress() as progress:
        task = progress.add_task("Saving assets", total=len(urls))
        for url in urls:
            # Replace this with one bounded fetch/save operation.
            print(f"Processing {url}")
            progress.advance(task)
