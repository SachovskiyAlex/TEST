import ctypes
import os
import tkinter as tk
from tkinter import messagebox, ttk

from add_data import відкрити_вікно_додавання
from agro_window import AgroModulesView
from db import (
    init_database,
    отримати_історію,
    отримати_поля,
    отримати_препарати,
    отримати_форсунки,
    зберегти_в_історію,
    видалити_з_історії,
)


def показати_екранну_клавіатуру(event=None):
    path = r"C:\\PROGRA~1\\COMMON~1\\MICROS~1\\ink\\tabtip.exe"
    if os.path.exists(path):
        try:
            ctypes.windll.shell32.ShellExecuteW(None, "open", path, None, None, 1)
        except Exception as exc:
            print(f"Не вдалося запустити клавіатуру: {exc}")


class AgroCalcApp:
    def __init__(self):
        self._init_db()
        self.root = tk.Tk()
        self.root.title("AgroCalc")
        self.root.geometry("1450x900")
        self.root.minsize(1240, 780)
        self.root.configure(bg="#edf3f8")

        self.colors = {
            "bg": "#edf3f8",
            "panel": "#ffffff",
            "panel2": "#f5f8fb",
            "side": "#18384c",
            "side_active": "#245d7e",
            "text": "#173042",
            "muted": "#668196",
            "accent": "#2d8a67",
            "accent2": "#0f6cbd",
            "border": "#d8e1ea",
        }

        self.style = ttk.Style(self.root)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self.style.configure("Treeview", rowheight=32, font=("Segoe UI", 10))
        self.style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        self.style.configure("TCombobox", padding=6)

        self.field_data = []
        self.prep_data = []
        self.nozzle_data = []
        self.flow_rate = 0.0

        self.var_field = tk.StringVar(value="Не вказано поле")
        self.var_prep = tk.StringVar(value="Не вказано препарат")
        self.var_nozzle = tk.StringVar(value="Оберіть форсунку")
        self.var_pressure = tk.StringVar(value="")
        self.var_speed = tk.StringVar(value="")
        self.agro_screen_map = {
            "agro_refs": "refs",
            "agro_dirs": "dirs",
            "agro_norms": "norms",
            "agro_forecast": "forecast",
            "agro_finance": "finance",
        }

        self._build_ui()
        self._bind_events()
        self.refresh_reference_data()
        self.show_screen("dashboard")

    def _init_db(self):
        try:
            init_database()
        except Exception as exc:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Помилка підключення до БД", f"Не вдалося ініціалізувати базу даних.\n\n{exc}")
            raise

    def _build_ui(self):
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)

        self.sidebar = tk.Frame(self.root, bg=self.colors["side"], width=320)
        self.sidebar.grid(row=0, column=0, sticky="nsw")
        self.sidebar.grid_propagate(False)

        self.main = tk.Frame(self.root, bg=self.colors["bg"])
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.columnconfigure(0, weight=1)
        self.main.rowconfigure(1, weight=1)

        self.header = tk.Frame(self.main, bg=self.colors["bg"], padx=24, pady=20)
        self.header.grid(row=0, column=0, sticky="ew")
        tk.Label(self.header, text="AgroCalc", bg=self.colors["bg"], fg=self.colors["text"], font=("Segoe UI", 28, "bold")).pack(anchor="w")
        tk.Label(
            self.header,
            text="Зрозуміле головне меню для розрахунків, історії, довідників і агро-модулів.",
            bg=self.colors["bg"],
            fg=self.colors["muted"],
            font=("Segoe UI", 11),
        ).pack(anchor="w", pady=(6, 0))

        self.content = tk.Frame(self.main, bg=self.colors["bg"], padx=24, pady=0)
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_dashboard()
        self._build_calculator()
        self._build_history()
        self._build_agro_modules()

    def _build_sidebar(self):
        top = tk.Frame(self.sidebar, bg=self.colors["side"])
        top.pack(fill="x", padx=20, pady=(24, 28))
        tk.Label(top, text="Головне меню", bg=self.colors["side"], fg="white", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(
            top,
            text="Оберіть, з чим працювати",
            bg=self.colors["side"],
            fg="#b8d0df",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(6, 0))

        self.nav_buttons = {}
        nav_items = [
            ("dashboard", "Головна"),
            ("calculator", "Розрахунок витрати"),
            ("history", "Історія"),
            ("agro_refs", "Господарства і поля"),
            ("agro_dirs", "Культури і добрива"),
            ("agro_norms", "Норми добрив"),
            ("agro_forecast", "Прогноз урожайності"),
            ("agro_finance", "Фінансові показники"),
        ]
        for key, text in nav_items:
            button = tk.Button(
                self.sidebar,
                text=text,
                command=lambda value=key: self.show_screen(value),
                bg=self.colors["side"],
                fg="white",
                activebackground=self.colors["side_active"],
                activeforeground="white",
                relief="flat",
                bd=0,
                anchor="w",
                padx=20,
                pady=14,
                font=("Segoe UI", 12, "bold"),
                cursor="hand2",
            )
            button.pack(fill="x", padx=14, pady=4)
            self.nav_buttons[key] = button

        bottom = tk.Frame(self.sidebar, bg=self.colors["side"])
        bottom.pack(side="bottom", fill="x", padx=14, pady=16)
        self._side_action(bottom, "Додати дані", "#1d7f58", self.open_add_data).pack(fill="x", pady=4)
        self._side_action(bottom, "Господарства і поля", self.colors["accent2"], lambda: self.show_agro_section("refs")).pack(fill="x", pady=4)

    def _side_action(self, parent, text, bg, command):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg="white",
            activebackground=bg,
            activeforeground="white",
            relief="flat",
            bd=0,
            padx=18,
            pady=12,
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
        )

    def _panel(self, parent, bg=None, **grid):
        panel = tk.Frame(parent, bg=bg or self.colors["panel"], highlightthickness=1, highlightbackground=self.colors["border"], padx=22, pady=22)
        if grid:
            panel.grid(**grid)
        return panel

    def _card(self, parent, title, text, button_text, command, column):
        card = self._panel(parent)
        card.grid(row=1, column=column, sticky="nsew", padx=(0, 8) if column == 0 else (8, 0))
        tk.Label(card, text=title, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 18, "bold")).pack(anchor="w")
        tk.Label(card, text=text, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10), wraplength=420, justify="left").pack(anchor="w", pady=(8, 18))
        ttk.Button(card, text=button_text, command=command).pack(anchor="w")

    def _build_dashboard(self):
        self.dashboard = tk.Frame(self.content, bg=self.colors["bg"])
        self.dashboard.grid(row=0, column=0, sticky="nsew")
        self.dashboard.columnconfigure(0, weight=1)
        self.dashboard.columnconfigure(1, weight=1)

        hero = self._panel(self.dashboard, row=0, column=0, columnspan=2, sticky="ew", pady=(0, 16))
        tk.Label(hero, text="Працюйте через один зрозумілий екран", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 24, "bold")).pack(anchor="w")
        tk.Label(
            hero,
            text="Розрахунок витрати тепер винесений у головне меню разом з іншими розділами, щоб можна було швидко вибрати потрібний інструмент.",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 11),
            wraplength=980,
            justify="left",
        ).pack(anchor="w", pady=(8, 16))
        ttk.Button(hero, text="Перейти до розрахунку", command=lambda: self.show_screen("calculator")).pack(anchor="w")

        self._card(self.dashboard, "Розрахунок витрати", "Підбір витрати води, препарату і об'єму робочого розчину.", "Відкрити", lambda: self.show_screen("calculator"), 0)
        self._card(self.dashboard, "Історія", "Перегляд збережених розрахунків і видалення зайвих записів.", "Відкрити", lambda: self.show_screen("history"), 1)

        extra = tk.Frame(self.dashboard, bg=self.colors["bg"])
        extra.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        extra.columnconfigure(0, weight=1)
        extra.columnconfigure(1, weight=1)
        self._card(extra, "Додавання даних", "Швидке оновлення полів, препаратів і форсунок.", "Відкрити форму", self.open_add_data, 0)
        self._card(extra, "Агро-модулі", "Господарства, культури, добрива, прогнози та фінанси тепер відкриваються прямо з головного меню.", "Відкрити розділи", lambda: self.show_agro_section("refs"), 1)

    def _build_calculator(self):
        self.calculator = tk.Frame(self.content, bg=self.colors["bg"])
        self.calculator.grid(row=0, column=0, sticky="nsew")
        self.calculator.columnconfigure(0, weight=3)
        self.calculator.columnconfigure(1, weight=2)
        self.calculator.rowconfigure(0, weight=1)

        left = self._panel(self.calculator, row=0, column=0, sticky="nsew", padx=(0, 10))
        left.columnconfigure(1, weight=1)
        tk.Label(left, text="Розрахунок витрати", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 22, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(left, text="Послідовно оберіть параметри і отримайте підсумок праворуч.", bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10)).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 16))

        self.combo_field = self._combo(left, 2, "Поле", self.var_field)
        self.entry_area = self._entry(left, 3, "Площа, ар")
        self.combo_prep = self._combo(left, 4, "Препарат", self.var_prep)
        self.entry_rate = self._entry(left, 5, "Норма, л/га")
        self.combo_nozzle = self._combo(left, 6, "Форсунка", self.var_nozzle)
        self.combo_pressure = self._combo(left, 7, "Тиск, бар", self.var_pressure)
        self.combo_speed = self._combo(left, 8, "Швидкість", self.var_speed)
        self.entry_width = self._entry(left, 9, "Ширина, см", "50")

        buttons = tk.Frame(left, bg=self.colors["panel"])
        buttons.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(18, 0))
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)
        buttons.columnconfigure(2, weight=1)
        ttk.Button(buttons, text="Розрахувати", command=self.calculate).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(buttons, text="Зберегти", command=self.save_data).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(buttons, text="Очистити", command=self.reset_calculator).grid(row=0, column=2, sticky="ew", padx=(6, 0))

        right = tk.Frame(self.calculator, bg=self.colors["bg"])
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        top = self._panel(right, row=0, column=0, sticky="ew", pady=(0, 12))
        tk.Label(top, text="Поточна витрата води", bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10)).pack(anchor="w")
        self.summary_flow = tk.Label(top, text="0.00 л/га", bg=self.colors["panel"], fg=self.colors["accent"], font=("Segoe UI", 24, "bold"))
        self.summary_flow.pack(anchor="w", pady=(8, 0))

        bottom = self._panel(right, self.colors["panel2"], row=1, column=0, sticky="nsew")
        tk.Label(bottom, text="Результат", bg=self.colors["panel2"], fg=self.colors["text"], font=("Segoe UI", 18, "bold")).pack(anchor="w")
        self.result_label = tk.Label(
            bottom,
            text="Тут з'явиться підсумок розрахунку.\n\nОберіть параметри та натисніть «Розрахувати».",
            bg=self.colors["panel2"],
            fg=self.colors["text"],
            font=("Segoe UI", 13),
            justify="left",
            wraplength=420,
        )
        self.result_label.pack(anchor="w", pady=(12, 0))

    def _build_history(self):
        self.history = tk.Frame(self.content, bg=self.colors["bg"])
        self.history.grid(row=0, column=0, sticky="nsew")
        self.history.columnconfigure(0, weight=1)
        self.history.rowconfigure(1, weight=1)

        top = self._panel(self.history, row=0, column=0, sticky="ew", pady=(0, 14))
        top.columnconfigure(0, weight=1)
        tk.Label(top, text="Історія розрахунків", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 22, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(top, text="Перегляд попередніх збережень в одному місці.", bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Button(top, text="Оновити", command=self.refresh_history).grid(row=0, column=1, rowspan=2, sticky="e")

        body = self._panel(self.history, row=1, column=0, sticky="nsew", padx=0, pady=0)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)
        columns = ("id", "field", "area", "pesticide", "rate", "nozzle", "pressure", "speed", "flow", "pesticide_total", "water_total", "created_at")
        self.history_tree = ttk.Treeview(body, columns=columns, show="headings")
        headers = [
            ("id", "ID", 55), ("field", "Поле", 140), ("area", "Площа", 80), ("pesticide", "Препарат", 150),
            ("rate", "Норма", 80), ("nozzle", "Форсунка", 120), ("pressure", "Тиск", 70), ("speed", "Швидкість", 90),
            ("flow", "Вода", 90), ("pesticide_total", "Препарат, л", 110), ("water_total", "Розчин, л", 110), ("created_at", "Створено", 140),
        ]
        for key, title, width in headers:
            self.history_tree.heading(key, text=title)
            self.history_tree.column(key, width=width, anchor="center")
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=scroll.set)
        self.history_tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        buttons = tk.Frame(self.history, bg=self.colors["bg"])
        buttons.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)
        ttk.Button(buttons, text="Видалити вибране", command=self.delete_selected_history).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(buttons, text="Перейти до розрахунку", command=lambda: self.show_screen("calculator")).grid(row=0, column=1, sticky="ew", padx=(6, 0))

    def _build_agro_modules(self):
        self.agro = tk.Frame(self.content, bg=self.colors["bg"])
        self.agro.grid(row=0, column=0, sticky="nsew")
        self.agro.columnconfigure(0, weight=1)
        self.agro.rowconfigure(0, weight=1)

        self.agro_view = AgroModulesView(
            self.agro,
            on_close_callback=self.refresh_reference_data,
            show_sidebar=False,
            show_header=False,
            show_intro=False,
        )
        self.agro_view.grid(row=0, column=0, sticky="nsew")

    def _entry(self, parent, row, text, default=""):
        tk.Label(parent, text=text, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 11, "bold")).grid(row=row, column=0, sticky="w", pady=6, padx=(0, 12))
        entry = tk.Entry(parent, font=("Segoe UI", 12), relief="solid", bd=1, highlightthickness=1, highlightbackground=self.colors["border"])
        entry.grid(row=row, column=1, sticky="ew", pady=6)
        if default:
            entry.insert(0, default)
        entry.bind("<FocusIn>", показати_екранну_клавіатуру)
        return entry

    def _combo(self, parent, row, text, variable):
        tk.Label(parent, text=text, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 11, "bold")).grid(row=row, column=0, sticky="w", pady=6, padx=(0, 12))
        combo = ttk.Combobox(parent, textvariable=variable, state="readonly", font=("Segoe UI", 12))
        combo.grid(row=row, column=1, sticky="ew", pady=6)
        return combo

    def _bind_events(self):
        self.var_field.trace_add("write", self.update_area)
        self.var_prep.trace_add("write", self.update_rate)
        self.var_nozzle.trace_add("write", self.update_nozzle_params)
        self.var_pressure.trace_add("write", self.update_water_flow)
        self.var_speed.trace_add("write", self.update_water_flow)

    def refresh_reference_data(self):
        self.field_data = отримати_поля()
        self.prep_data = отримати_препарати()
        self.nozzle_data = отримати_форсунки()

        self.combo_field["values"] = ["Не вказано поле"] + [name for _, name, _ in self.field_data]
        self.combo_prep["values"] = ["Не вказано препарат"] + [name for _, name, _, _ in self.prep_data]
        self.combo_nozzle["values"] = ["Оберіть форсунку"] + sorted({name for _, name, _, _, _ in self.nozzle_data})
        self.refresh_history()

    def update_area(self, *args):
        value = self.var_field.get()
        self.entry_area.delete(0, tk.END)
        for _, name, area in self.field_data:
            if name == value:
                self.entry_area.insert(0, str(area))
                break

    def update_rate(self, *args):
        value = self.var_prep.get()
        self.entry_rate.delete(0, tk.END)
        for _, name, rate_min, _ in self.prep_data:
            if name == value:
                self.entry_rate.insert(0, str(rate_min))
                break

    def update_nozzle_params(self, *args):
        nozzle = self.var_nozzle.get()
        pressures = sorted({str(p) for _, name, p, _, _ in self.nozzle_data if name == nozzle}, key=float) if nozzle != "Оберіть форсунку" else []
        speeds = sorted({str(s) for _, name, _, s, _ in self.nozzle_data if name == nozzle}, key=float) if nozzle != "Оберіть форсунку" else []
        self.combo_pressure["values"] = pressures
        self.combo_speed["values"] = speeds
        self.var_pressure.set("")
        self.var_speed.set("")
        self.flow_rate = 0.0
        self.summary_flow.config(text="0.00 л/га")

    def update_water_flow(self, *args):
        nozzle = self.var_nozzle.get()
        pressure = self.var_pressure.get()
        speed = self.var_speed.get()
        self.flow_rate = 0.0
        for _, name, p, s, rate in self.nozzle_data:
            if name == nozzle and str(p) == pressure and str(s) == speed:
                self.flow_rate = float(rate)
                break
        self.summary_flow.config(text=f"{self.flow_rate:.2f} л/га" if self.flow_rate else "0.00 л/га")

    def calculate(self):
        try:
            area = float(self.entry_area.get())
            rate_min = float(self.entry_rate.get())
            water = self.flow_rate * (area / 100)
            rate_max = rate_min
            for _, name, _, r_max in self.prep_data:
                if name == self.var_prep.get():
                    rate_max = float(r_max)
                    break
            prep_min = area * (rate_min / 100)
            prep_max = area * (rate_max / 100)
            total = water + prep_min
            self.result_label.config(text=f"Витрата води: {water:.1f} л\nКількість препарату: {prep_min:.3f} - {prep_max:.3f} л\nЗагальна кількість робочого розчину: {total:.0f} л")
        except ValueError:
            messagebox.showerror("Помилка", "Перевірте правильність введення чисел у полях.")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Невідома помилка: {exc}")

    def save_data(self):
        try:
            area = float(self.entry_area.get())
            rate = float(self.entry_rate.get())
            pressure = float(self.var_pressure.get())
            speed = float(self.var_speed.get())
            water = self.flow_rate * (area / 100)
            prep_total = area * (rate / 100)
            total = water + prep_total
            зберегти_в_історію(self.var_field.get(), area, self.var_prep.get(), rate, self.var_nozzle.get(), pressure, speed, water, prep_total, total)
            self.refresh_history()
            messagebox.showinfo("Збережено", "Дані успішно збережено в історії.")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося зберегти: {exc}")

    def refresh_history(self):
        if not hasattr(self, "history_tree"):
            return
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        for row in отримати_історію():
            self.history_tree.insert("", "end", values=row)

    def delete_selected_history(self):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showwarning("Увага", "Оберіть запис для видалення.")
            return
        if not messagebox.askyesno("Підтвердження", "Ви впевнені, що хочете видалити запис?"):
            return
        for item in selected:
            record_id = self.history_tree.item(item)["values"][0]
            видалити_з_історії(record_id)
            self.history_tree.delete(item)

    def reset_calculator(self):
        self.var_field.set("Не вказано поле")
        self.var_prep.set("Не вказано препарат")
        self.var_nozzle.set("Оберіть форсунку")
        self.entry_area.delete(0, tk.END)
        self.entry_rate.delete(0, tk.END)
        self.entry_width.delete(0, tk.END)
        self.entry_width.insert(0, "50")
        self.flow_rate = 0.0
        self.summary_flow.config(text="0.00 л/га")
        self.result_label.config(text="Тут з'явиться підсумок розрахунку.\n\nОберіть параметри та натисніть «Розрахувати».")

    def open_add_data(self):
        відкрити_вікно_додавання(self.refresh_reference_data)

    def open_agro_modules(self):
        self.show_agro_section("refs")

    def show_agro_section(self, section_name):
        reverse_map = {value: key for key, value in self.agro_screen_map.items()}
        self.show_screen(reverse_map[section_name])

    def show_screen(self, name):
        for frame in (self.dashboard, self.calculator, self.history, self.agro):
            frame.grid_remove()
        if name in self.agro_screen_map:
            self.agro.grid()
            self.agro_view.refresh_all()
            self.agro_view.show_section(self.agro_screen_map[name])
        else:
            {"dashboard": self.dashboard, "calculator": self.calculator, "history": self.history}[name].grid()

        for key, button in self.nav_buttons.items():
            button.configure(bg=self.colors["side_active"] if key == name else self.colors["side"])
        if name == "history":
            self.refresh_history()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    AgroCalcApp().run()
