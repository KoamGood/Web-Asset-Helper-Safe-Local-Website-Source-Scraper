import queue
import tkinter as tk


def poll_result_queue(
    root: tk.Tk,
    result_queue: queue.Queue[tuple[str, str]],
    status_label: tk.Label,
) -> None:
    try:
        status, message = result_queue.get_nowait()
    except queue.Empty:
        root.after(100, poll_result_queue, root, result_queue, status_label)
        return

    status_label.config(text=f"{status}: {message[:120]}")
