import time


def pause_between_requests(seconds: float = 1.0) -> None:
    """Use between requests to avoid sending them back-to-back."""
    if seconds < 0:
        raise ValueError("Pause duration cannot be negative.")
    time.sleep(seconds)
