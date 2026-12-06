import queue
import threading

import httpx


def start_background_fetch(
    url: str,
    result_queue: queue.Queue[tuple[str, str]],
) -> None:
    def worker() -> None:
        try:
            response = httpx.get(url, timeout=15, follow_redirects=True)
            response.raise_for_status()
        except httpx.HTTPError as error:
            result_queue.put(("error", str(error)))
        else:
            result_queue.put(("ok", response.text))

    threading.Thread(target=worker, daemon=True).start()
