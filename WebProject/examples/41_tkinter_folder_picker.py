import tkinter as tk
from tkinter import filedialog


def choose_output_folder(output_label: tk.Label) -> None:
    folder = filedialog.askdirectory(title="Choose an output folder")
    if folder:
        output_label.config(text=folder)
