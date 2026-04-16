from __future__ import annotations

import ctypes
import os
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from db import (
    init_database,
    додати_господарство,
    додати_поле,
    додати_препарат,
    додати_культуру,
    додати_добриво,
    видалити_господарство,
    видалити_поле_за_id,
    видалити_препарат,
    видалити_культуру,
    видалити_добриво,
    отримати_історію,
    отримати_поля,
    отримати_препарати,
    отримати_форсунки,
    отримати_господарства,
    отримати_агро_поля,
    отримати_агро_поле_за_id,
    отримати_культури,
    отримати_культуру_за_id,
    отримати_добрива,
    отримати_добриво_за_id,
    отримати_історію_норм,
    отримати_прогнози_розширені,
    отримати_прогноз_за_id,
    отримати_фінансові_розрахунки,
    зберегти_в_історію,
    зберегти_розрахунок_норми,
    зберегти_прогноз,
    зберегти_фінансовий_розрахунок,
)


def показати_екранну_клавіатуру(event=None):
    path = r"C:\\PROGRA~1\\COMMON~1\\MICROS~1\\ink\\tabtip.exe"
    if os.path.exists(path):
        try:
            ctypes.windll.shell32.ShellExecuteW(None, "open", path, None, None, 1)
        except Exception as exc:
            print(f"Не вдалося запустити клавіатуру: {exc}")


def _safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _create_panel(parent, *, bg: str, border: str, padding: tuple[int, int] = (16, 16), grid: dict | None = None):
    pad_x, pad_y = padding
    panel = tk.Frame(
        parent,
        bg=bg,
        highlightthickness=1,
        highlightbackground=border,
        padx=pad_x,
        pady=pad_y,
    )
    if grid:
        panel.grid(**grid)
    return panel


def _create_tree_widget(
    parent,
    columns: list[tuple[str, str, int]],
    *,
    frame_style: str | None = None,
    tree_style: str = "Treeview",
    anchor: str = "center",
):
    frame_kwargs = {"style": frame_style} if frame_style else {}
    frame = ttk.Frame(parent, **frame_kwargs)
    tree = ttk.Treeview(
        frame,
        columns=[name for name, _, _ in columns],
        show="headings",
        style=tree_style,
    )
    yscroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    xscroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

    for name, title, width in columns:
        tree.heading(name, text=title)
        tree.column(name, width=width, stretch=True, anchor=anchor)

    tree.grid(row=0, column=0, sticky="nsew")
    yscroll.grid(row=0, column=1, sticky="ns")
    xscroll.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, tree


def _set_tree_rows(tree: ttk.Treeview, rows):
    for item in tree.get_children():
        tree.delete(item)
    for row in rows:
        tree.insert("", "end", values=row)


def _selected_tree_values(tree: ttk.Treeview):
    selection = tree.selection()
    if not selection:
        return None
    values = tree.item(selection[0], "values")
    return values or None


def _selected_first_tree_value(tree: ttk.Treeview):
    values = _selected_tree_values(tree)
    return values[0] if values else None


def _clear_entries(*entries: tk.Entry):
    for entry in entries:
        entry.delete(0, tk.END)


class AgroModulesView(tk.Frame):
    def __init__(
        self,
        master=None,
        on_close_callback=None,
        on_back_callback=None,
        show_sidebar: bool = True,
        show_header: bool = True,
        show_intro: bool = True,
    ):
        super().__init__(master)
        self.on_close_callback = on_close_callback
        self.on_back_callback = on_back_callback
        self.show_sidebar = show_sidebar
        self.show_header = show_header
        self.show_intro = show_intro
        self.configure(bg="#eef3f8")

        self.colors = {
            "bg": "#eef3f8",
            "panel": "#ffffff",
            "panel_alt": "#f5f8fb",
            "border": "#d7e1eb",
            "text": "#173042",
            "muted": "#688095",
            "accent": "#2d8a67",
            "accent_alt": "#0f6cbd",
            "danger": "#c55a11",
            "sidebar": "#18384c",
            "sidebar_active": "#245d7e",
        }

        self.farm_map: dict[str, int | None] = {}
        self.field_map: dict[str, int] = {}
        self.crop_map: dict[str, int] = {}
        self.fertilizer_map: dict[str, int] = {}
        self.forecast_map: dict[str, int] = {}

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self._configure_styles()

        self._build_ui()
        self.refresh_all()

    def _configure_styles(self):
        self.style.configure("App.TFrame", background=self.colors["bg"])
        self.style.configure("Panel.TFrame", background=self.colors["panel"])
        self.style.configure("PanelAlt.TFrame", background=self.colors["panel_alt"])
        self.style.configure(
            "HeroTitle.TLabel",
            background=self.colors["bg"],
            foreground=self.colors["text"],
            font=("Segoe UI", 24, "bold"),
        )
        self.style.configure(
            "HeroText.TLabel",
            background=self.colors["bg"],
            foreground=self.colors["muted"],
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "Section.TLabel",
            background=self.colors["panel"],
            foreground=self.colors["text"],
            font=("Segoe UI", 15, "bold"),
        )
        self.style.configure(
            "Hint.TLabel",
            background=self.colors["panel"],
            foreground=self.colors["muted"],
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "ResultTitle.TLabel",
            background=self.colors["panel_alt"],
            foreground=self.colors["text"],
            font=("Segoe UI", 15, "bold"),
        )
        self.style.configure(
            "ResultText.TLabel",
            background=self.colors["panel_alt"],
            foreground=self.colors["text"],
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "Modern.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 10),
            background=self.colors["accent"],
            foreground="white",
            borderwidth=0,
            focusthickness=0,
            focuscolor=self.colors["accent"],
        )
        self.style.map(
            "Modern.TButton",
            background=[("active", "#247252"), ("pressed", "#1d6246"), ("disabled", "#99c0b0")],
            foreground=[("disabled", "#eff7f4")],
        )
        self.style.configure(
            "Treeview",
            rowheight=30,
            font=("Segoe UI", 10),
            background="#ffffff",
            fieldbackground="#ffffff",
        )
        self.style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background="#e9f0f6",
            foreground=self.colors["text"],
        )
        self.style.configure("TNotebook", background=self.colors["bg"], borderwidth=0)
        self.style.configure("TNotebook.Tab", padding=(16, 10), font=("Segoe UI", 10, "bold"))
        self.style.map("TNotebook.Tab", background=[("selected", "#ffffff")], foreground=[("selected", self.colors["text"])])
        self.style.configure("TCombobox", padding=6)

    # ------------------------------------------------------------------
    # General UI helpers
    # ------------------------------------------------------------------
    def _build_ui(self):
        content_column = 1 if self.show_sidebar else 0
        self.columnconfigure(content_column, weight=1)
        self.rowconfigure(0, weight=1)

        if self.show_sidebar:
            sidebar = tk.Frame(self, bg=self.colors["sidebar"], width=260)
            sidebar.grid(row=0, column=0, sticky="nsw")
            sidebar.grid_propagate(False)
            self._build_sidebar(sidebar)
        else:
            self.section_buttons = {}

        shell = ttk.Frame(self, style="App.TFrame", padding=18)
        shell.grid(row=0, column=content_column, sticky="nsew")
        shell.columnconfigure(0, weight=1)
        content_row = 0

        if self.show_header:
            title_frame = ttk.Frame(shell, style="App.TFrame")
            title_frame.grid(row=content_row, column=0, sticky="ew", pady=(0, 14))
            ttk.Label(title_frame, text="Агро-модулі", style="HeroTitle.TLabel").pack(anchor="w")
            ttk.Label(
                title_frame,
                text="Керуйте господарствами, довідниками, нормами внесення, прогнозами урожайності та фінансовими показниками в межах однієї сторінки.",
                style="HeroText.TLabel",
            ).pack(anchor="w", pady=(6, 0))
            content_row += 1

        if self.show_intro:
            section_intro = tk.Frame(
                shell,
                bg=self.colors["panel_alt"],
                highlightthickness=1,
                highlightbackground=self.colors["border"],
                padx=18,
                pady=14,
            )
            section_intro.grid(row=content_row, column=0, sticky="ew", pady=(0, 14))
            tk.Label(
                section_intro,
                text="Оберіть розділ зліва і працюйте в одній безперервній робочій області." if self.show_sidebar else "Усі агро-розділи тепер доступні з головного меню AgroCalc.",
                bg=self.colors["panel_alt"],
                fg=self.colors["text"],
                font=("Segoe UI", 12, "bold"),
            ).pack(anchor="w")
            tk.Label(
                section_intro,
                text="Без окремих вкладок, без нового вікна, без вкладеного інтерфейсу." if self.show_sidebar else "Вибирайте потрібний розділ зліва у головній навігації й працюйте в цій області.",
                bg=self.colors["panel_alt"],
                fg=self.colors["muted"],
                font=("Segoe UI", 10),
            ).pack(anchor="w", pady=(4, 0))
            content_row += 1

        shell.rowconfigure(content_row, weight=1)

        self.content = ttk.Frame(shell, style="App.TFrame")
        self.content.grid(row=content_row, column=0, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        self.tab_refs = ttk.Frame(self.content, style="App.TFrame", padding=12)
        self.tab_dirs = ttk.Frame(self.content, style="App.TFrame", padding=12)
        self.tab_norms = ttk.Frame(self.content, style="App.TFrame", padding=12)
        self.tab_forecast = ttk.Frame(self.content, style="App.TFrame", padding=12)
        self.tab_finance = ttk.Frame(self.content, style="App.TFrame", padding=12)

        for frame in (self.tab_refs, self.tab_dirs, self.tab_norms, self.tab_forecast, self.tab_finance):
            frame.grid(row=0, column=0, sticky="nsew")

        self._build_farms_fields_tab()
        self._build_crops_fertilizers_tab()
        self._build_norms_tab()
        self._build_forecast_tab()
        self._build_finance_tab()
        self.show_section("refs")

    def _build_sidebar(self, parent):
        top = tk.Frame(parent, bg=self.colors["sidebar"])
        top.pack(fill="x", padx=18, pady=(24, 26))
        tk.Label(top, text="Агро-модулі", bg=self.colors["sidebar"], fg="white", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(top, text="Оберіть потрібний розділ", bg=self.colors["sidebar"], fg="#b8d0df", font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 0))

        self.section_buttons = {}
        for key, label in [
            ("refs", "Господарства і поля"),
            ("dirs", "Культури і добрива"),
            ("norms", "Норми добрив"),
            ("forecast", "Прогноз урожайності"),
            ("finance", "Фінансові показники"),
        ]:
            button = tk.Button(
                parent,
                text=label,
                command=lambda value=key: self.show_section(value),
                bg=self.colors["sidebar"],
                fg="white",
                activebackground=self.colors["sidebar_active"],
                activeforeground="white",
                relief="flat",
                bd=0,
                anchor="w",
                padx=18,
                pady=14,
                font=("Segoe UI", 11, "bold"),
                cursor="hand2",
            )
            button.pack(fill="x", padx=12, pady=4)
            self.section_buttons[key] = button

        if self.on_back_callback:
            bottom = tk.Frame(parent, bg=self.colors["sidebar"])
            bottom.pack(side="bottom", fill="x", padx=12, pady=16)
            tk.Button(
                bottom,
                text="Назад до AgroCalc",
                command=self.on_back_callback,
                bg=self.colors["accent_alt"],
                fg="white",
                activebackground=self.colors["sidebar_active"],
                activeforeground="white",
                relief="flat",
                bd=0,
                anchor="w",
                padx=18,
                pady=12,
                font=("Segoe UI", 11, "bold"),
                cursor="hand2",
            ).pack(fill="x")

    def _create_labeled_entry(self, parent, row: int, label: str, width: int = 28, default: str = ""):
        ttk.Label(parent, text=label, style="Hint.TLabel").grid(row=row, column=0, sticky="w", pady=4, padx=(0, 10))
        entry = ttk.Entry(parent, width=width)
        entry.grid(row=row, column=1, sticky="ew", pady=4)
        if default:
            entry.insert(0, default)
        return entry

    def _create_card(self, parent, bg: str | None = None):
        return _create_panel(
            parent,
            bg=bg or self.colors["panel"],
            border=self.colors["border"],
            padding=(16, 16),
        )

    def _add_card_header(self, card, title: str, subtitle: str | None = None, bg: str | None = None):
        background = bg or self.colors["panel"]
        tk.Label(
            card,
            text=title,
            bg=background,
            fg=self.colors["text"],
            font=("Segoe UI", 14, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        if subtitle:
            tk.Label(
                card,
                text=subtitle,
                bg=background,
                fg=self.colors["muted"],
                font=("Segoe UI", 10),
                justify="left",
                wraplength=520,
            ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 12))

    def _create_result_card(self, parent, title: str, variable: tk.StringVar, empty_text: str):
        card = self._create_card(parent, bg=self.colors["panel_alt"])
        self._add_card_header(card, title, bg=self.colors["panel_alt"])
        label = ttk.Label(card, textvariable=variable, style="ResultText.TLabel", justify="left", wraplength=1200)
        if not variable.get():
            variable.set(empty_text)
        label.grid(row=1, column=0, sticky="w")
        return card

    def _create_tree(self, parent, columns: list[tuple[str, str, int]]):
        return _create_tree_widget(parent, columns, anchor="center")

    def _set_tree_rows(self, tree: ttk.Treeview, rows):
        _set_tree_rows(tree, rows)

    def _selected_first_value(self, tree: ttk.Treeview):
        return _selected_first_tree_value(tree)

    def _field_label(self, field: dict) -> str:
        number = field.get("cadastral_number") or "без кадастру"
        return f"{field['name']} | {number} | {float(field['area_ha']):.2f} га | бонітет {int(field['bonitet'])}"

    def _forecast_label(self, forecast: dict) -> str:
        number = forecast.get("cadastral_number") or "без кадастру"
        return (
            f"{forecast['forecast_date']} | {forecast['field_name']} | {number} | "
            f"{forecast['crop_name']} | {float(forecast['yield_predicted']):.2f} ц/га"
        )

    def show_section(self, name: str):
        sections = {
            "refs": self.tab_refs,
            "dirs": self.tab_dirs,
            "norms": self.tab_norms,
            "forecast": self.tab_forecast,
            "finance": self.tab_finance,
        }
        sections[name].tkraise()
        for key, button in self.section_buttons.items():
            button.configure(bg=self.colors["sidebar_active"] if key == name else self.colors["sidebar"])

    # ------------------------------------------------------------------
    # Tab 1. Farms and fields
    # ------------------------------------------------------------------
    def _build_farms_fields_tab(self):
        intro = self._create_card(self.tab_refs)
        self._add_card_header(
            intro,
            "Господарства та поля",
            "Спочатку додайте господарство, далі прив'яжіть до нього поля. Нижче завжди доступні актуальні списки для перевірки.",
        )
        intro.pack(fill="x", pady=(0, 12))

        top = ttk.Frame(self.tab_refs, style="App.TFrame")
        top.pack(fill="x")
        top.columnconfigure(0, weight=1)
        top.columnconfigure(1, weight=1)

        farm_box = self._create_card(top)
        self._add_card_header(farm_box, "Додати господарство", "Назва, код ЄДРПОУ та загальна площа.")
        farm_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        farm_box.columnconfigure(1, weight=1)
        self.entry_farm_name = self._create_labeled_entry(farm_box, 2, "Назва")
        self.entry_farm_tax_id = self._create_labeled_entry(farm_box, 3, "ЄДРПОУ")
        self.entry_farm_area = self._create_labeled_entry(farm_box, 4, "Загальна площа, га", default="0")
        ttk.Button(farm_box, text="Додати господарство", style="Modern.TButton", command=self.add_farm).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        field_box = self._create_card(top)
        self._add_card_header(field_box, "Додати поле", "Оберіть господарство, введіть дані поля та вкажіть бонітет.")
        field_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        field_box.columnconfigure(1, weight=1)
        ttk.Label(field_box, text="Господарство", style="Hint.TLabel").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_field_farm = ttk.Combobox(field_box, state="readonly")
        self.combo_field_farm.grid(row=2, column=1, sticky="ew", pady=4)
        self.entry_field_name = self._create_labeled_entry(field_box, 3, "Назва поля")
        self.entry_field_cadastral = self._create_labeled_entry(field_box, 4, "Кадастровий номер")
        self.entry_field_area = self._create_labeled_entry(field_box, 5, "Площа, га")
        self.entry_field_bonitet = self._create_labeled_entry(field_box, 6, "Бонітет", default="100")
        ttk.Button(field_box, text="Додати поле", style="Modern.TButton", command=self.add_field).grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        bottom = ttk.Frame(self.tab_refs, style="App.TFrame")
        bottom.pack(fill="both", expand=True, pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, weight=2)
        bottom.rowconfigure(0, weight=1)

        farm_tree_box = self._create_card(bottom)
        self._add_card_header(farm_tree_box, "Список господарств")
        farm_tree_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        farm_tree_box.rowconfigure(1, weight=1)
        farm_tree_box.columnconfigure(0, weight=1)
        frame, self.farms_tree = self._create_tree(
            farm_tree_box,
            [
                ("farm_id", "ID", 60),
                ("name", "Назва", 220),
                ("tax_id", "ЄДРПОУ", 120),
                ("area_total", "Площа, га", 100),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")
        ttk.Button(farm_tree_box, text="Видалити вибране господарство", command=self.delete_selected_farm).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

        field_tree_box = self._create_card(bottom)
        self._add_card_header(field_tree_box, "Список полів")
        field_tree_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        field_tree_box.rowconfigure(1, weight=1)
        field_tree_box.columnconfigure(0, weight=1)
        frame, self.fields_tree = self._create_tree(
            field_tree_box,
            [
                ("field_id", "ID", 60),
                ("name", "Поле", 180),
                ("cadastral_number", "Кадастровий номер", 220),
                ("farm_name", "Господарство", 180),
                ("area_ha", "Площа, га", 90),
                ("bonitet", "Бонітет", 80),
                ("area_ares", "Площа, ар", 90),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")
        ttk.Button(field_tree_box, text="Видалити вибране поле", command=self.delete_selected_field).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

    def add_farm(self):
        try:
            name = self.entry_farm_name.get().strip()
            tax_id = self.entry_farm_tax_id.get().strip()
            area_total = float(self.entry_farm_area.get().strip() or 0)
            if not name:
                raise ValueError("Вкажіть назву господарства")
            додати_господарство(name, tax_id, area_total)
            self.entry_farm_name.delete(0, tk.END)
            self.entry_farm_tax_id.delete(0, tk.END)
            self.entry_farm_area.delete(0, tk.END)
            self.entry_farm_area.insert(0, "0")
            self.refresh_all()
            messagebox.showinfo("Успішно", "Господарство додано")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати господарство:\n{exc}")

    def add_field(self):
        try:
            farm_display = self.combo_field_farm.get().strip()
            farm_id = self.farm_map.get(farm_display)
            name = self.entry_field_name.get().strip()
            cadastral_number = self.entry_field_cadastral.get().strip() or None
            area_ha = float(self.entry_field_area.get().strip())
            bonitet = int(float(self.entry_field_bonitet.get().strip() or 100))
            if not name and not cadastral_number:
                raise ValueError("Вкажіть назву поля або кадастровий номер")
            if not 0 <= bonitet <= 100:
                raise ValueError("Бонітет має бути в діапазоні 0-100")
            if area_ha <= 0:
                raise ValueError("Площа має бути більшою за 0")
            if not name:
                name = cadastral_number
            додати_поле(
                name=name,
                area=area_ha,
                farm_id=farm_id,
                cadastral_number=cadastral_number,
                bonitet=bonitet,
                is_hectares=True,
            )
            self.entry_field_name.delete(0, tk.END)
            self.entry_field_cadastral.delete(0, tk.END)
            self.entry_field_area.delete(0, tk.END)
            self.entry_field_bonitet.delete(0, tk.END)
            self.entry_field_bonitet.insert(0, "100")
            self.refresh_all()
            messagebox.showinfo("Успішно", "Поле додано")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати поле:\n{exc}")

    def delete_selected_farm(self):
        value = self._selected_first_value(self.farms_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть господарство")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибране господарство?"):
            return
        try:
            видалити_господарство(int(value))
            self.refresh_all()
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити господарство:\n{exc}")

    def delete_selected_field(self):
        value = self._selected_first_value(self.fields_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть поле")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибране поле?"):
            return
        try:
            видалити_поле_за_id(int(value))
            self.refresh_all()
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити поле:\n{exc}")

    # ------------------------------------------------------------------
    # Tab 2. Crops and fertilizers
    # ------------------------------------------------------------------
    def _build_crops_fertilizers_tab(self):
        intro = self._create_card(self.tab_dirs)
        self._add_card_header(
            intro,
            "Культури та добрива",
            "Тут формується довідник культур і добрив, який потім використовується в нормах внесення та фінансових розрахунках.",
        )
        intro.pack(fill="x", pady=(0, 12))

        top = ttk.Frame(self.tab_dirs, style="App.TFrame")
        top.pack(fill="x")
        top.columnconfigure(0, weight=1)
        top.columnconfigure(1, weight=1)

        crop_box = self._create_card(top)
        self._add_card_header(crop_box, "Додати культуру", "Базова врожайність, винос елементів та ціна реалізації.")
        crop_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        crop_box.columnconfigure(1, weight=1)
        self.entry_crop_name = self._create_labeled_entry(crop_box, 2, "Назва")
        self.entry_crop_yield = self._create_labeled_entry(crop_box, 3, "Очікувана врожайність, ц/га", default="0")
        self.entry_crop_n = self._create_labeled_entry(crop_box, 4, "Винос N, кг/ц", default="0")
        self.entry_crop_p = self._create_labeled_entry(crop_box, 5, "Винос P, кг/ц", default="0")
        self.entry_crop_k = self._create_labeled_entry(crop_box, 6, "Винос K, кг/ц", default="0")
        self.entry_crop_price = self._create_labeled_entry(crop_box, 7, "Ціна за ц, грн", default="0")
        ttk.Button(crop_box, text="Додати культуру", style="Modern.TButton", command=self.add_crop).grid(
            row=8, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        fert_box = self._create_card(top)
        self._add_card_header(fert_box, "Додати добриво", "Склад NPK та ціна на 1 кг для подальших розрахунків.")
        fert_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        fert_box.columnconfigure(1, weight=1)
        self.entry_fert_name = self._create_labeled_entry(fert_box, 2, "Назва")
        self.entry_fert_n = self._create_labeled_entry(fert_box, 3, "N, %", default="0")
        self.entry_fert_p = self._create_labeled_entry(fert_box, 4, "P, %", default="0")
        self.entry_fert_k = self._create_labeled_entry(fert_box, 5, "K, %", default="0")
        self.entry_fert_price = self._create_labeled_entry(fert_box, 6, "Ціна за кг, грн", default="0")
        ttk.Button(fert_box, text="Додати добриво", style="Modern.TButton", command=self.add_fertilizer).grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        bottom = ttk.Frame(self.tab_dirs, style="App.TFrame")
        bottom.pack(fill="both", expand=True, pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, weight=1)
        bottom.rowconfigure(0, weight=1)

        crop_tree_box = self._create_card(bottom)
        self._add_card_header(crop_tree_box, "Список культур")
        crop_tree_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        crop_tree_box.rowconfigure(1, weight=1)
        crop_tree_box.columnconfigure(0, weight=1)
        frame, self.crops_tree = self._create_tree(
            crop_tree_box,
            [
                ("crop_id", "ID", 60),
                ("name", "Назва", 180),
                ("yield_expected", "Врожайність", 100),
                ("n_removal", "N", 80),
                ("p_removal", "P", 80),
                ("k_removal", "K", 80),
                ("price_per_centner", "Ціна, грн/ц", 100),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")
        ttk.Button(crop_tree_box, text="Видалити вибрану культуру", command=self.delete_selected_crop).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

        fert_tree_box = self._create_card(bottom)
        self._add_card_header(fert_tree_box, "Список добрив")
        fert_tree_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        fert_tree_box.rowconfigure(1, weight=1)
        fert_tree_box.columnconfigure(0, weight=1)
        frame, self.fertilizers_tree = self._create_tree(
            fert_tree_box,
            [
                ("fertilizer_id", "ID", 60),
                ("name", "Назва", 180),
                ("n_content", "N, %", 80),
                ("p_content", "P, %", 80),
                ("k_content", "K, %", 80),
                ("price_per_kg", "Ціна, грн/кг", 110),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")
        ttk.Button(fert_tree_box, text="Видалити вибране добриво", command=self.delete_selected_fertilizer).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

    def add_crop(self):
        try:
            name = self.entry_crop_name.get().strip()
            if not name:
                raise ValueError("Вкажіть назву культури")
            додати_культуру(
                name,
                float(self.entry_crop_yield.get().strip() or 0),
                float(self.entry_crop_n.get().strip() or 0),
                float(self.entry_crop_p.get().strip() or 0),
                float(self.entry_crop_k.get().strip() or 0),
                float(self.entry_crop_price.get().strip() or 0),
            )
            for entry, default in [
                (self.entry_crop_name, ""),
                (self.entry_crop_yield, "0"),
                (self.entry_crop_n, "0"),
                (self.entry_crop_p, "0"),
                (self.entry_crop_k, "0"),
                (self.entry_crop_price, "0"),
            ]:
                entry.delete(0, tk.END)
                if default:
                    entry.insert(0, default)
            self.refresh_all()
            messagebox.showinfo("Успішно", "Культуру додано")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати культуру:\n{exc}")

    def add_fertilizer(self):
        try:
            name = self.entry_fert_name.get().strip()
            if not name:
                raise ValueError("Вкажіть назву добрива")
            додати_добриво(
                name,
                float(self.entry_fert_n.get().strip() or 0),
                float(self.entry_fert_p.get().strip() or 0),
                float(self.entry_fert_k.get().strip() or 0),
                float(self.entry_fert_price.get().strip() or 0),
            )
            for entry, default in [
                (self.entry_fert_name, ""),
                (self.entry_fert_n, "0"),
                (self.entry_fert_p, "0"),
                (self.entry_fert_k, "0"),
                (self.entry_fert_price, "0"),
            ]:
                entry.delete(0, tk.END)
                if default:
                    entry.insert(0, default)
            self.refresh_all()
            messagebox.showinfo("Успішно", "Добриво додано")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати добриво:\n{exc}")

    def delete_selected_crop(self):
        value = self._selected_first_value(self.crops_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть культуру")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибрану культуру?"):
            return
        try:
            видалити_культуру(int(value))
            self.refresh_all()
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити культуру:\n{exc}")

    def delete_selected_fertilizer(self):
        value = self._selected_first_value(self.fertilizers_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть добриво")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибране добриво?"):
            return
        try:
            видалити_добриво(int(value))
            self.refresh_all()
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити добриво:\n{exc}")

    # ------------------------------------------------------------------
    # Tab 3. Fertilizer norms
    # ------------------------------------------------------------------
    def _build_norms_tab(self):
        intro = self._create_card(self.tab_norms)
        self._add_card_header(
            intro,
            "Норми внесення добрив",
            "Оберіть поле, культуру та добриво. Програма порахує орієнтовні норми N, P, K і собівартість на гектар.",
        )
        intro.pack(fill="x", pady=(0, 12))

        body = ttk.Frame(self.tab_norms, style="App.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(1, weight=1)

        top = self._create_card(body)
        self._add_card_header(top, "Параметри розрахунку", "Заповніть майстер і збережіть результат в історію.")
        top.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        for col in range(2):
            top.columnconfigure(col, weight=1)

        ttk.Label(top, text="Поле", style="Hint.TLabel").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_norm_field = ttk.Combobox(top, state="readonly")
        self.combo_norm_field.grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(top, text="Культура", style="Hint.TLabel").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_norm_crop = ttk.Combobox(top, state="readonly")
        self.combo_norm_crop.grid(row=3, column=1, sticky="ew", pady=4)
        ttk.Label(top, text="Добриво", style="Hint.TLabel").grid(row=4, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_norm_fertilizer = ttk.Combobox(top, state="readonly")
        self.combo_norm_fertilizer.grid(row=4, column=1, sticky="ew", pady=4)
        ttk.Button(top, text="Розрахувати і зберегти", style="Modern.TButton", command=self.calculate_norms).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        self.norm_result_var = tk.StringVar(value="Оберіть поле, культуру та добриво для розрахунку.")
        result_box = self._create_result_card(body, "Результат розрахунку", self.norm_result_var, "Оберіть поле, культуру та добриво для розрахунку.")
        result_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        history_box = self._create_card(body)
        self._add_card_header(history_box, "Історія розрахунків норм")
        history_box.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        history_box.rowconfigure(1, weight=1)
        history_box.columnconfigure(0, weight=1)
        frame, self.norms_tree = self._create_tree(
            history_box,
            [
                ("calc_date", "Дата", 95),
                ("field", "Поле", 180),
                ("crop", "Культура", 160),
                ("fertilizer", "Добриво", 150),
                ("n_dose", "N", 85),
                ("p_dose", "P", 85),
                ("k_dose", "K", 85),
                ("cost", "Собівартість/га", 120),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")

    def calculate_norms(self):
        try:
            field_id = self.field_map.get(self.combo_norm_field.get())
            crop_id = self.crop_map.get(self.combo_norm_crop.get())
            fertilizer_id = self.fertilizer_map.get(self.combo_norm_fertilizer.get())
            if not field_id or not crop_id or not fertilizer_id:
                raise ValueError("Потрібно обрати поле, культуру та добриво")

            field = отримати_агро_поле_за_id(field_id)
            crop = отримати_культуру_за_id(crop_id)
            fertilizer = отримати_добриво_за_id(fertilizer_id)
            if not field or not crop or not fertilizer:
                raise ValueError("Не вдалося отримати довідникові дані")

            bonitet_factor = _safe_float(field.get("bonitet"), 100) / 100
            yield_expected = _safe_float(crop.get("yield_expected"))
            n_dose = ( _safe_float(crop.get("n_removal")) * yield_expected * bonitet_factor ) / (_safe_float(fertilizer.get("n_content")) / 100) if _safe_float(fertilizer.get("n_content")) > 0 else 0
            p_dose = ( _safe_float(crop.get("p_removal")) * yield_expected * bonitet_factor ) / (_safe_float(fertilizer.get("p_content")) / 100) if _safe_float(fertilizer.get("p_content")) > 0 else 0
            k_dose = ( _safe_float(crop.get("k_removal")) * yield_expected * bonitet_factor ) / (_safe_float(fertilizer.get("k_content")) / 100) if _safe_float(fertilizer.get("k_content")) > 0 else 0
            estimated_cost_per_ha = (n_dose + p_dose + k_dose) * _safe_float(fertilizer.get("price_per_kg"))
            area_ha = _safe_float(field.get("area_ha"))
            total_cost = estimated_cost_per_ha * area_ha

            зберегти_розрахунок_норми(
                field_id=field_id,
                crop_id=crop_id,
                fertilizer_id=fertilizer_id,
                n_dose=round(n_dose, 2),
                p_dose=round(p_dose, 2),
                k_dose=round(k_dose, 2),
                estimated_cost_per_ha=round(estimated_cost_per_ha, 2),
                calc_date=datetime.now().date().isoformat(),
            )

            field_label = field.get("cadastral_number") or field.get("name")
            self.norm_result_var.set(
                f"Поле: {field['name']} ({field_label})\n"
                f"Площа: {area_ha:.2f} га, бонітет: {int(_safe_float(field.get('bonitet'), 100))}\n"
                f"Культура: {crop['name']} | Добриво: {fertilizer['name']}\n"
                f"N: {n_dose:.2f} кг/га | P: {p_dose:.2f} кг/га | K: {k_dose:.2f} кг/га\n"
                f"Орієнтовна вартість: {estimated_cost_per_ha:.2f} грн/га | На поле: {total_cost:.2f} грн"
            )
            self.refresh_histories()
            messagebox.showinfo("Успішно", "Розрахунок норми внесення збережено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося виконати розрахунок:\n{exc}")

    # ------------------------------------------------------------------
    # Tab 4. Yield forecast
    # ------------------------------------------------------------------
    def _build_forecast_tab(self):
        intro = self._create_card(self.tab_forecast)
        self._add_card_header(
            intro,
            "Прогноз урожайності",
            "Розрахунок базується на полі, культурі, ФАР, запасі вологи та бонітеті ґрунту.",
        )
        intro.pack(fill="x", pady=(0, 12))

        body = ttk.Frame(self.tab_forecast, style="App.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(1, weight=1)

        top = self._create_card(body)
        self._add_card_header(top, "Параметри прогнозу", "Заповніть вихідні значення й збережіть прогноз.")
        top.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        for col in range(2):
            top.columnconfigure(col, weight=1)

        ttk.Label(top, text="Поле", style="Hint.TLabel").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_forecast_field = ttk.Combobox(top, state="readonly")
        self.combo_forecast_field.grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(top, text="Культура", style="Hint.TLabel").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_forecast_crop = ttk.Combobox(top, state="readonly")
        self.combo_forecast_crop.grid(row=3, column=1, sticky="ew", pady=4)
        ttk.Label(top, text="ФАР, МДж/м²", style="Hint.TLabel").grid(row=4, column=0, sticky="w", pady=4, padx=(0, 10))
        self.entry_forecast_far = ttk.Entry(top)
        self.entry_forecast_far.insert(0, "800")
        self.entry_forecast_far.grid(row=4, column=1, sticky="ew", pady=4)
        ttk.Label(top, text="Запас вологи, мм", style="Hint.TLabel").grid(row=5, column=0, sticky="w", pady=4, padx=(0, 10))
        self.entry_forecast_moisture = ttk.Entry(top)
        self.entry_forecast_moisture.insert(0, "150")
        self.entry_forecast_moisture.grid(row=5, column=1, sticky="ew", pady=4)
        ttk.Button(top, text="Спрогнозувати і зберегти", style="Modern.TButton", command=self.calculate_forecast).grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        self.forecast_result_var = tk.StringVar(value="Оберіть поле і культуру для прогнозу.")
        result_box = self._create_result_card(body, "Результат прогнозу", self.forecast_result_var, "Оберіть поле і культуру для прогнозу.")
        result_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        history_box = self._create_card(body)
        self._add_card_header(history_box, "Історія прогнозів")
        history_box.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        history_box.rowconfigure(1, weight=1)
        history_box.columnconfigure(0, weight=1)
        frame, self.forecasts_tree = self._create_tree(
            history_box,
            [
                ("forecast_date", "Дата", 95),
                ("field", "Поле", 180),
                ("crop", "Культура", 160),
                ("yield_predicted", "Урожайність", 110),
                ("far", "ФАР", 90),
                ("moisture", "Волога", 90),
                ("method", "Метод", 200),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")

    def calculate_forecast(self):
        try:
            field_id = self.field_map.get(self.combo_forecast_field.get())
            crop_id = self.crop_map.get(self.combo_forecast_crop.get())
            if not field_id or not crop_id:
                raise ValueError("Потрібно обрати поле та культуру")

            field = отримати_агро_поле_за_id(field_id)
            crop = отримати_культуру_за_id(crop_id)
            if not field or not crop:
                raise ValueError("Не вдалося отримати довідникові дані")

            far = float(self.entry_forecast_far.get().strip())
            moisture = float(self.entry_forecast_moisture.get().strip())
            bonitet_factor = _safe_float(field.get("bonitet"), 100) / 100
            far_factor = min(1.0, far / 1000.0)
            moisture_factor = min(1.0, moisture / 200.0)
            predicted = _safe_float(crop.get("yield_expected")) * far_factor * moisture_factor * bonitet_factor
            total_harvest = predicted * _safe_float(field.get("area_ha"))

            зберегти_прогноз(
                field_id=field_id,
                crop_id=crop_id,
                yield_predicted=round(predicted, 2),
                far=far,
                moisture=moisture,
                method="ФАР + волога + бонітет",
                forecast_date=datetime.now().date().isoformat(),
            )

            field_label = field.get("cadastral_number") or field.get("name")
            self.forecast_result_var.set(
                f"Поле: {field['name']} ({field_label})\n"
                f"Культура: {crop['name']} | Очікувана база: {_safe_float(crop.get('yield_expected')):.2f} ц/га\n"
                f"Бонітет-фактор: {bonitet_factor:.2f} | ФАР-фактор: {far_factor:.2f} | Волога-фактор: {moisture_factor:.2f}\n"
                f"Прогнозована урожайність: {predicted:.2f} ц/га | Орієнтовний валовий збір: {total_harvest:.2f} ц"
            )
            self.refresh_histories()
            self.refresh_finance_sources()
            messagebox.showinfo("Успішно", "Прогноз урожайності збережено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося виконати прогноз:\n{exc}")

    # ------------------------------------------------------------------
    # Tab 5. Finance
    # ------------------------------------------------------------------
    def _build_finance_tab(self):
        intro = self._create_card(self.tab_finance)
        self._add_card_header(
            intro,
            "Фінансові показники",
            "Фінансовий блок використовує збережені прогнози урожайності та показує дохід, прибуток і ROI.",
        )
        intro.pack(fill="x", pady=(0, 12))

        body = ttk.Frame(self.tab_finance, style="App.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(1, weight=1)

        top = self._create_card(body)
        self._add_card_header(top, "Параметри фінансового розрахунку", "Оберіть прогноз і вкажіть витрати на гектар.")
        top.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        for col in range(2):
            top.columnconfigure(col, weight=1)

        ttk.Label(top, text="Прогноз", style="Hint.TLabel").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_finance_forecast = ttk.Combobox(top, state="readonly")
        self.combo_finance_forecast.grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(top, text="Витрати на 1 га, грн", style="Hint.TLabel").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 10))
        self.entry_finance_cost = ttk.Entry(top)
        self.entry_finance_cost.insert(0, "5000")
        self.entry_finance_cost.grid(row=3, column=1, sticky="ew", pady=4)
        ttk.Button(top, text="Розрахувати і зберегти", style="Modern.TButton", command=self.calculate_finance).grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )

        self.finance_result_var = tk.StringVar(value="Оберіть прогноз урожайності для фінансового розрахунку.")
        result_box = self._create_result_card(body, "Результат фінансового розрахунку", self.finance_result_var, "Оберіть прогноз урожайності для фінансового розрахунку.")
        result_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        history_box = self._create_card(body)
        self._add_card_header(history_box, "Історія фінансових розрахунків")
        history_box.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(12, 0))
        history_box.rowconfigure(1, weight=1)
        history_box.columnconfigure(0, weight=1)
        frame, self.financials_tree = self._create_tree(
            history_box,
            [
                ("period", "Рік", 70),
                ("field", "Поле", 160),
                ("crop", "Культура", 150),
                ("yield_predicted", "Урожайність", 110),
                ("cost", "Витрати/га", 100),
                ("revenue", "Дохід/га", 100),
                ("profit", "Прибуток/га", 110),
                ("roi", "ROI, %", 90),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")

    def calculate_finance(self):
        try:
            forecast_id = self.forecast_map.get(self.combo_finance_forecast.get())
            if not forecast_id:
                raise ValueError("Потрібно обрати прогноз")
            forecast = отримати_прогноз_за_id(forecast_id)
            if not forecast:
                raise ValueError("Не вдалося знайти прогноз")

            cost_per_ha = float(self.entry_finance_cost.get().strip())
            predicted_yield = _safe_float(forecast.get("yield_predicted"))
            price = _safe_float(forecast.get("price_per_centner"))
            revenue_per_ha = predicted_yield * price
            profit_per_ha = revenue_per_ha - cost_per_ha
            roi_percent = (profit_per_ha / cost_per_ha) * 100 if cost_per_ha > 0 else 0
            area_ha = _safe_float(forecast.get("area_ha"))
            total_revenue = revenue_per_ha * area_ha
            total_profit = profit_per_ha * area_ha

            зберегти_фінансовий_розрахунок(
                forecast_id=forecast_id,
                cost_per_ha=round(cost_per_ha, 2),
                revenue_per_ha=round(revenue_per_ha, 2),
                profit_per_ha=round(profit_per_ha, 2),
                roi_percent=round(roi_percent, 2),
                period=datetime.now().year,
            )

            field_label = forecast.get("cadastral_number") or forecast.get("field_name")
            self.finance_result_var.set(
                f"Поле: {forecast['field_name']} ({field_label})\n"
                f"Культура: {forecast['crop_name']} | Прогнозована урожайність: {predicted_yield:.2f} ц/га\n"
                f"Ціна реалізації: {price:.2f} грн/ц | Витрати: {cost_per_ha:.2f} грн/га\n"
                f"Дохід: {revenue_per_ha:.2f} грн/га | Прибуток: {profit_per_ha:.2f} грн/га | ROI: {roi_percent:.2f}%\n"
                f"На площу {area_ha:.2f} га: дохід {total_revenue:.2f} грн | прибуток {total_profit:.2f} грн"
            )
            self.refresh_histories()
            messagebox.showinfo("Успішно", "Фінансовий розрахунок збережено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося виконати фінансовий розрахунок:\n{exc}")

    # ------------------------------------------------------------------
    # Refreshers
    # ------------------------------------------------------------------
    def refresh_all(self):
        self.refresh_reference_sources()
        self.refresh_histories()
        self.refresh_finance_sources()

    def refresh_reference_sources(self):
        farms = отримати_господарства()
        fields = отримати_агро_поля()
        crops = отримати_культури()
        fertilizers = отримати_добрива()

        self.farm_map = {"Без господарства": None}
        for farm in farms:
            display = f"{farm['name']} | ЄДРПОУ: {farm.get('tax_id') or '-'} | {float(farm['area_total']):.2f} га"
            self.farm_map[display] = int(farm["farm_id"])
        self.combo_field_farm["values"] = list(self.farm_map.keys())
        if not self.combo_field_farm.get() and self.combo_field_farm["values"]:
            self.combo_field_farm.set("Без господарства")

        self.field_map = {}
        field_labels = []
        field_rows = []
        for field in fields:
            label = self._field_label(field)
            self.field_map[label] = int(field["field_id"])
            field_labels.append(label)
            field_rows.append(
                (
                    field["field_id"],
                    field["name"],
                    field.get("cadastral_number") or "-",
                    field.get("farm_name") or "-",
                    f"{float(field['area_ha']):.2f}",
                    int(_safe_float(field.get("bonitet"), 100)),
                    f"{float(field['area_ares']):.2f}",
                )
            )
        self.combo_norm_field["values"] = field_labels
        self.combo_forecast_field["values"] = field_labels
        self._set_tree_rows(self.fields_tree, field_rows)

        self.crop_map = {}
        crop_labels = []
        crop_rows = []
        for crop in crops:
            label = f"{crop['name']} | {_safe_float(crop['yield_expected']):.2f} ц/га"
            self.crop_map[label] = int(crop["crop_id"])
            crop_labels.append(label)
            crop_rows.append(
                (
                    crop["crop_id"],
                    crop["name"],
                    f"{_safe_float(crop['yield_expected']):.2f}",
                    f"{_safe_float(crop['n_removal']):.2f}",
                    f"{_safe_float(crop['p_removal']):.2f}",
                    f"{_safe_float(crop['k_removal']):.2f}",
                    f"{_safe_float(crop['price_per_centner']):.2f}",
                )
            )
        self.combo_norm_crop["values"] = crop_labels
        self.combo_forecast_crop["values"] = crop_labels
        self._set_tree_rows(self.crops_tree, crop_rows)

        self.fertilizer_map = {}
        fertilizer_labels = []
        fertilizer_rows = []
        for fertilizer in fertilizers:
            label = f"{fertilizer['name']} | NPK {_safe_float(fertilizer['n_content']):.1f}/{_safe_float(fertilizer['p_content']):.1f}/{_safe_float(fertilizer['k_content']):.1f}"
            self.fertilizer_map[label] = int(fertilizer["fertilizer_id"])
            fertilizer_labels.append(label)
            fertilizer_rows.append(
                (
                    fertilizer["fertilizer_id"],
                    fertilizer["name"],
                    f"{_safe_float(fertilizer['n_content']):.2f}",
                    f"{_safe_float(fertilizer['p_content']):.2f}",
                    f"{_safe_float(fertilizer['k_content']):.2f}",
                    f"{_safe_float(fertilizer['price_per_kg']):.2f}",
                )
            )
        self.combo_norm_fertilizer["values"] = fertilizer_labels
        self._set_tree_rows(self.fertilizers_tree, fertilizer_rows)

        farm_rows = [
            (
                farm["farm_id"],
                farm["name"],
                farm.get("tax_id") or "-",
                f"{_safe_float(farm['area_total']):.2f}",
            )
            for farm in farms
        ]
        self._set_tree_rows(self.farms_tree, farm_rows)

    def refresh_finance_sources(self):
        forecasts = отримати_прогнози_розширені()
        self.forecast_map = {}
        labels = []
        for forecast in forecasts:
            label = self._forecast_label(forecast)
            self.forecast_map[label] = int(forecast["forecast_id"])
            labels.append(label)
        self.combo_finance_forecast["values"] = labels

    def refresh_histories(self):
        norm_rows = []
        for row in отримати_історію_норм():
            field_display = row.get("cadastral_number") or row.get("field_name") or "-"
            norm_rows.append(
                (
                    row.get("calc_date") or "-",
                    field_display,
                    row.get("crop_name") or "-",
                    row.get("fertilizer_name") or "-",
                    f"{_safe_float(row.get('n_dose')):.2f}",
                    f"{_safe_float(row.get('p_dose')):.2f}",
                    f"{_safe_float(row.get('k_dose')):.2f}",
                    f"{_safe_float(row.get('estimated_cost_per_ha')):.2f}",
                )
            )
        self._set_tree_rows(self.norms_tree, norm_rows)

        forecast_rows = []
        forecast_source_rows = отримати_прогнози_розширені()
        for row in forecast_source_rows:
            field_display = row.get("cadastral_number") or row.get("field_name") or "-"
            forecast_rows.append(
                (
                    row.get("forecast_date") or "-",
                    field_display,
                    row.get("crop_name") or "-",
                    f"{_safe_float(row.get('yield_predicted')):.2f}",
                    f"{_safe_float(row.get('far')):.2f}",
                    f"{_safe_float(row.get('moisture')):.2f}",
                    row.get("method") or "-",
                )
            )
        self._set_tree_rows(self.forecasts_tree, forecast_rows)

        financial_rows = []
        for row in отримати_фінансові_розрахунки():
            field_display = row.get("cadastral_number") or row.get("field_name") or "-"
            financial_rows.append(
                (
                    row.get("period") or "-",
                    field_display,
                    row.get("crop_name") or "-",
                    f"{_safe_float(row.get('yield_predicted')):.2f}",
                    f"{_safe_float(row.get('cost_per_ha')):.2f}",
                    f"{_safe_float(row.get('revenue_per_ha')):.2f}",
                    f"{_safe_float(row.get('profit_per_ha')):.2f}",
                    f"{_safe_float(row.get('roi_percent')):.2f}",
                )
            )
        self._set_tree_rows(self.financials_tree, financial_rows)


class AddDataView(tk.Frame):
    def __init__(self, master=None, on_data_changed=None):
        super().__init__(master, bg="#edf3f8")
        self.on_data_changed = on_data_changed
        self.colors = {
            "bg": "#edf3f8",
            "panel": "#ffffff",
            "panel_alt": "#f5f8fb",
            "text": "#173042",
            "muted": "#668196",
            "border": "#d8e1ea",
            "accent": "#2d8a67",
            "accent2": "#0f6cbd",
            "danger": "#c55a11",
        }

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self._configure_styles()
        self._build_ui()
        self.refresh_all()

    def _configure_styles(self):
        self.style.configure("AddData.TFrame", background=self.colors["bg"])
        self.style.configure(
            "AddDataTitle.TLabel",
            background=self.colors["bg"],
            foreground=self.colors["text"],
            font=("Segoe UI", 24, "bold"),
        )
        self.style.configure(
            "AddDataText.TLabel",
            background=self.colors["bg"],
            foreground=self.colors["muted"],
            font=("Segoe UI", 10),
        )
        self.style.configure("AddData.Treeview", rowheight=30, font=("Segoe UI", 10), background="#ffffff", fieldbackground="#ffffff")
        self.style.configure(
            "AddData.Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background="#e9f0f6",
            foreground=self.colors["text"],
        )

    def _labeled_entry(self, parent, row, text, default=""):
        tk.Label(
            parent,
            text=text,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI", 11, "bold"),
        ).grid(row=row, column=0, sticky="w", pady=6, padx=(0, 12))
        entry = tk.Entry(
            parent,
            font=("Segoe UI", 12),
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground=self.colors["border"],
        )
        entry.grid(row=row, column=1, sticky="ew", pady=6)
        if default:
            entry.insert(0, default)
        entry.bind("<FocusIn>", показати_екранну_клавіатуру)
        return entry

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        hero = _create_panel(self, bg=self.colors["panel"], border=self.colors["border"], padding=(24, 20))
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        hero.columnconfigure(0, weight=1)
        ttk.Label(hero, text="Додати дані", style="AddDataTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            hero,
            text="Тепер усе працює всередині програми: додавайте поля та препарати без окремого спливаючого вікна.",
            style="AddDataText.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        body = tk.Frame(self, bg=self.colors["bg"])
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        field_card = _create_panel(body, bg=self.colors["panel"], border=self.colors["border"], padding=(22, 22))
        field_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        field_card.columnconfigure(0, weight=1)
        field_card.rowconfigure(2, weight=1)
        tk.Label(field_card, text="Поля для обприскування", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(
            field_card,
            text="Площа тут зберігається в арах для модуля розрахунку витрати. За потреби одразу можна вказати кадастровий номер.",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10),
            justify="left",
            wraplength=520,
        ).grid(row=1, column=0, sticky="w", pady=(6, 14))

        field_form = tk.Frame(field_card, bg=self.colors["panel"])
        field_form.grid(row=2, column=0, sticky="ew")
        field_form.columnconfigure(1, weight=1)
        self.entry_add_field_name = self._labeled_entry(field_form, 0, "Назва поля")
        self.entry_add_field_cadastral = self._labeled_entry(field_form, 1, "Кадастровий номер")
        self.entry_add_field_area = self._labeled_entry(field_form, 2, "Площа, ар")
        ttk.Button(field_form, text="Додати поле", style="Primary.TButton", command=self.add_field).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(10, 14)
        )

        field_table_box = tk.Frame(field_card, bg=self.colors["panel"])
        field_table_box.grid(row=3, column=0, sticky="nsew")
        field_table_box.columnconfigure(0, weight=1)
        field_table_box.rowconfigure(0, weight=1)
        frame, self.fields_tree = _create_tree_widget(
            field_table_box,
            [
                ("field_id", "ID", 55),
                ("name", "Поле", 180),
                ("cadastral_number", "Кадастровий номер", 200),
                ("area_ares", "Площа, ар", 90),
            ],
            frame_style="AddData.TFrame",
            tree_style="AddData.Treeview",
            anchor="w",
        )
        frame.grid(row=0, column=0, sticky="nsew")
        ttk.Button(field_card, text="Видалити вибране поле", style="Danger.TButton", command=self.delete_selected_field).grid(
            row=4, column=0, sticky="ew", pady=(14, 0)
        )

        chemical_card = _create_panel(body, bg=self.colors["panel"], border=self.colors["border"], padding=(22, 22))
        chemical_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        chemical_card.columnconfigure(0, weight=1)
        chemical_card.rowconfigure(2, weight=1)
        tk.Label(chemical_card, text="Препарати", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(
            chemical_card,
            text="Оновлюйте довідник препаратів поруч із полями, щоб дані одразу з'являлись у розрахунках.",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10),
            justify="left",
            wraplength=520,
        ).grid(row=1, column=0, sticky="w", pady=(6, 14))

        chemical_form = tk.Frame(chemical_card, bg=self.colors["panel"])
        chemical_form.grid(row=2, column=0, sticky="ew")
        chemical_form.columnconfigure(1, weight=1)
        self.entry_add_chemical_name = self._labeled_entry(chemical_form, 0, "Назва препарату")
        self.entry_add_chemical_min = self._labeled_entry(chemical_form, 1, "Норма мін, л/га")
        self.entry_add_chemical_max = self._labeled_entry(chemical_form, 2, "Норма макс, л/га")
        ttk.Button(chemical_form, text="Додати препарат", style="Primary.TButton", command=self.add_chemical).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(10, 14)
        )

        chemical_table_box = tk.Frame(chemical_card, bg=self.colors["panel"])
        chemical_table_box.grid(row=3, column=0, sticky="nsew")
        chemical_table_box.columnconfigure(0, weight=1)
        chemical_table_box.rowconfigure(0, weight=1)
        frame, self.chemicals_tree = _create_tree_widget(
            chemical_table_box,
            [
                ("id", "ID", 55),
                ("name", "Препарат", 180),
                ("rate_min", "Мін, л/га", 100),
                ("rate_max", "Макс, л/га", 100),
            ],
            frame_style="AddData.TFrame",
            tree_style="AddData.Treeview",
            anchor="w",
        )
        frame.grid(row=0, column=0, sticky="nsew")
        ttk.Button(
            chemical_card,
            text="Видалити вибраний препарат",
            style="Danger.TButton",
            command=self.delete_selected_chemical,
        ).grid(row=4, column=0, sticky="ew", pady=(14, 0))

    def refresh_fields(self):
        _set_tree_rows(
            self.fields_tree,
            [
                (
                    field["field_id"],
                    field["name"],
                    field.get("cadastral_number") or "",
                    f"{_safe_float(field.get('area_ares')):.2f}",
                )
                for field in отримати_агро_поля()
            ],
        )

    def refresh_chemicals(self):
        _set_tree_rows(
            self.chemicals_tree,
            [
                (chemical_id, name, f"{_safe_float(rate_min):.3f}", f"{_safe_float(rate_max):.3f}")
                for chemical_id, name, rate_min, rate_max in отримати_препарати()
            ],
        )

    def refresh_all(self):
        self.refresh_fields()
        self.refresh_chemicals()

    def _after_data_change(self):
        self.refresh_all()
        if self.on_data_changed:
            self.on_data_changed()

    def add_field(self):
        try:
            name = self.entry_add_field_name.get().strip()
            cadastral_number = self.entry_add_field_cadastral.get().strip() or None
            area = float(self.entry_add_field_area.get().strip())
            if not name and not cadastral_number:
                raise ValueError("Вкажіть назву поля або кадастровий номер")
            if area <= 0:
                raise ValueError("Площа має бути більшою за нуль")
            додати_поле(
                name=name or cadastral_number,
                area=area,
                cadastral_number=cadastral_number,
            )
            _clear_entries(
                self.entry_add_field_name,
                self.entry_add_field_cadastral,
                self.entry_add_field_area,
            )
            self._after_data_change()
            messagebox.showinfo("Успішно", "Поле додано")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати поле:\n{exc}")

    def delete_selected_field(self):
        field_id = _selected_first_tree_value(self.fields_tree)
        if field_id is None:
            messagebox.showwarning("Увага", "Оберіть поле")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибране поле?"):
            return
        видалити_поле_за_id(int(field_id))
        self._after_data_change()
        messagebox.showinfo("Успішно", "Поле видалено")

    def add_chemical(self):
        try:
            name = self.entry_add_chemical_name.get().strip()
            rate_min = float(self.entry_add_chemical_min.get().strip())
            rate_max = float(self.entry_add_chemical_max.get().strip())
            if not name:
                raise ValueError("Вкажіть назву препарату")
            додати_препарат(name, rate_min, rate_max)
            _clear_entries(
                self.entry_add_chemical_name,
                self.entry_add_chemical_min,
                self.entry_add_chemical_max,
            )
            self._after_data_change()
            messagebox.showinfo("Успішно", "Препарат додано")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати препарат:\n{exc}")

    def delete_selected_chemical(self):
        values = _selected_tree_values(self.chemicals_tree)
        if not values:
            messagebox.showwarning("Увага", "Оберіть препарат")
            return
        chemical_name = values[1]
        if not messagebox.askyesno("Підтвердження", "Видалити вибраний препарат?"):
            return
        видалити_препарат(chemical_name)
        self._after_data_change()
        messagebox.showinfo("Успішно", "Препарат видалено")


class AgroCalcApp:
    def __init__(self):
        self._init_db()
        self.root = tk.Tk()
        self.root.title("AgroCalc")
        self.root.geometry("1600x980")
        self.root.minsize(1380, 860)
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
        self.style.configure(
            "TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 10),
            background="#ffffff",
            foreground=self.colors["text"],
            borderwidth=0,
            focusthickness=0,
            focuscolor=self.colors["accent2"],
        )
        self.style.map(
            "TButton",
            background=[("active", "#eef4f8"), ("pressed", "#e1ebf3")],
            foreground=[("disabled", "#8aa0b2")],
        )
        self.style.configure(
            "Primary.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 10),
            background=self.colors["accent"],
            foreground="white",
            borderwidth=0,
            focusthickness=0,
            focuscolor=self.colors["accent"],
        )
        self.style.map(
            "Primary.TButton",
            background=[("active", "#247252"), ("pressed", "#1d6246"), ("disabled", "#99c0b0")],
            foreground=[("disabled", "#eff7f4")],
        )
        self.style.configure(
            "Secondary.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 10),
            background=self.colors["accent2"],
            foreground="white",
            borderwidth=0,
            focusthickness=0,
            focuscolor=self.colors["accent2"],
        )
        self.style.map(
            "Secondary.TButton",
            background=[("active", "#0b5c9d"), ("pressed", "#084c82"), ("disabled", "#9db8d6")],
            foreground=[("disabled", "#f2f6fb")],
        )
        self.style.configure(
            "Danger.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 10),
            background="#c55a11",
            foreground="white",
            borderwidth=0,
            focusthickness=0,
            focuscolor="#c55a11",
        )
        self.style.map(
            "Danger.TButton",
            background=[("active", "#a44a0d"), ("pressed", "#8d3f09"), ("disabled", "#d9b29a")],
            foreground=[("disabled", "#fbf3ef")],
        )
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

        self.sidebar = tk.Frame(self.root, bg=self.colors["side"], width=340)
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
        self._build_add_data()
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
            ("add_data", "Додати дані"),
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
        self._side_action(bottom, "Швидко до додавання", "#1d7f58", self.open_add_data).pack(fill="x", pady=4)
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
        return _create_panel(
            parent,
            bg=bg or self.colors["panel"],
            border=self.colors["border"],
            padding=(22, 22),
            grid=grid or None,
        )

    def _card(self, parent, title, text, button_text, command, row, column):
        card = self._panel(parent)
        card.grid(
            row=row,
            column=column,
            sticky="nsew",
            padx=(0, 8) if column == 0 else (8, 0),
            pady=(0, 16),
        )
        tk.Label(card, text=title, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 18, "bold")).pack(anchor="w")
        tk.Label(card, text=text, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10), wraplength=420, justify="left").pack(anchor="w", pady=(8, 18))
        ttk.Button(card, text=button_text, style="Secondary.TButton", command=command).pack(anchor="w")

    def _build_dashboard(self):
        self.dashboard = tk.Frame(self.content, bg=self.colors["bg"])
        self.dashboard.grid(row=0, column=0, sticky="nsew")
        self.dashboard.columnconfigure(0, weight=1)
        self.dashboard.columnconfigure(1, weight=1)
        for row in range(1, 5):
            self.dashboard.rowconfigure(row, weight=1)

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
        ttk.Button(hero, text="Перейти до розрахунку", style="Primary.TButton", command=lambda: self.show_screen("calculator")).pack(anchor="w")

        dashboard_cards = [
            ("Розрахунок витрати", "Підбір витрати води, препарату і об'єму робочого розчину.", "Відкрити", lambda: self.show_screen("calculator")),
            ("Історія", "Перегляд збережених розрахунків і видалення зайвих записів.", "Відкрити", lambda: self.show_screen("history")),
            ("Додавання даних", "Швидке оновлення полів і препаратів у межах поточної вкладки без нового вікна.", "Відкрити вкладку", self.open_add_data),
            ("Господарства і поля", "Керування господарствами, полями, кадастровими даними та бонітетом.", "Відкрити", lambda: self.show_screen("agro_refs")),
            ("Культури і добрива", "Довідники культур, добрив, норм виносу та базових цін.", "Відкрити", lambda: self.show_screen("agro_dirs")),
            ("Норми добрив", "Розрахунок норм внесення та орієнтовної собівартості на гектар.", "Відкрити", lambda: self.show_screen("agro_norms")),
            ("Прогноз урожайності", "Прогноз урожайності на основі культури, ФАР, вологи та бонітету.", "Відкрити", lambda: self.show_screen("agro_forecast")),
            ("Фінансові показники", "Дохід, прибуток і ROI на базі збережених прогнозів.", "Відкрити", lambda: self.show_screen("agro_finance")),
        ]
        for index, (title, text, button_text, command) in enumerate(dashboard_cards):
            row = 1 + index // 2
            column = index % 2
            self._card(self.dashboard, title, text, button_text, command, row, column)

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
        ttk.Button(buttons, text="Розрахувати", style="Primary.TButton", command=self.calculate).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(buttons, text="Зберегти", style="Secondary.TButton", command=self.save_data).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(buttons, text="Очистити", style="TButton", command=self.reset_calculator).grid(row=0, column=2, sticky="ew", padx=(6, 0))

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
        ttk.Button(top, text="Оновити", style="Secondary.TButton", command=self.refresh_history).grid(row=0, column=1, rowspan=2, sticky="e")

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
        ttk.Button(buttons, text="Видалити вибране", style="Danger.TButton", command=self.delete_selected_history).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(buttons, text="Перейти до розрахунку", style="Primary.TButton", command=lambda: self.show_screen("calculator")).grid(row=0, column=1, sticky="ew", padx=(6, 0))

    def _build_add_data(self):
        self.add_data = tk.Frame(self.content, bg=self.colors["bg"])
        self.add_data.grid(row=0, column=0, sticky="nsew")
        self.add_data.columnconfigure(0, weight=1)
        self.add_data.rowconfigure(0, weight=1)

        self.add_data_view = AddDataView(
            self.add_data,
            on_data_changed=self.refresh_reference_data,
        )
        self.add_data_view.grid(row=0, column=0, sticky="nsew")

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
        if hasattr(self, "add_data_view"):
            self.add_data_view.refresh_all()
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
        self.show_screen("add_data")

    def show_agro_section(self, section_name):
        reverse_map = {value: key for key, value in self.agro_screen_map.items()}
        self.show_screen(reverse_map[section_name])

    def show_screen(self, name):
        for frame in (self.dashboard, self.calculator, self.history, self.add_data, self.agro):
            frame.grid_remove()
        if name in self.agro_screen_map:
            self.agro.grid()
            self.agro_view.refresh_all()
            self.agro_view.show_section(self.agro_screen_map[name])
        else:
            {
                "dashboard": self.dashboard,
                "calculator": self.calculator,
                "history": self.history,
                "add_data": self.add_data,
            }[name].grid()

        for key, button in self.nav_buttons.items():
            button.configure(bg=self.colors["side_active"] if key == name else self.colors["side"])
        if name == "history":
            self.refresh_history()
        elif name == "add_data":
            self.add_data_view.refresh_all()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    AgroCalcApp().run()
