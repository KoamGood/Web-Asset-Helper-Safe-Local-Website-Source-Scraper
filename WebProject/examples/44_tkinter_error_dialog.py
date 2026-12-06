import tkinter as tk
from tkinter import messagebox


def show_input_error(parent: tk.Tk, message: str) -> None:
    messagebox.showerror("Check your input", message, parent=parent)
