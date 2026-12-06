import tkinter as tk


def build_layout(root: tk.Tk) -> None:
    toolbar = tk.Frame(root, padx=12, pady=12)
    toolbar.pack(fill="x")
    content = tk.Frame(root, padx=12, pady=8)
    content.pack(fill="both", expand=True)
    footer = tk.Frame(root, padx=12, pady=8)
    footer.pack(fill="x")

    tk.Label(toolbar, text="URL:").pack(side="left")
    tk.Label(content, text="Results appear here").pack(anchor="nw")
    tk.Label(footer, text="Ready").pack(side="left")
