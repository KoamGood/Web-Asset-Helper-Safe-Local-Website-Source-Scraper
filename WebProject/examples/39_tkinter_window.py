import tkinter as tk


def start_window() -> None:
    root = tk.Tk()
    root.title("Web Asset Helper")
    root.geometry("640x360")
    tk.Label(root, text="Web Asset Helper", font=("Segoe UI", 18)).pack(pady=24)
    root.mainloop()


if __name__ == "__main__":
    start_window()
