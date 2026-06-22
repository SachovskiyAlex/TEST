import tkinter as tk

from config_loader import load_runtime_config
from database import init_database


class AgroCalcApp:
    def __init__(self):
        load_runtime_config()
        init_database()

        self.root = tk.Tk()
        self.root.title("AgroCalc")
        self.setup_ui()

    def setup_ui(self):
        pass

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    AgroCalcApp().run()
