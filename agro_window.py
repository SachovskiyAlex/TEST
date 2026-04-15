from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from datetime import datetime

from db import (
    додати_господарство,
    додати_поле,
    додати_культуру,
    додати_добриво,
    видалити_господарство,
    видалити_поле_за_id,
    видалити_культуру,
    видалити_добриво,
    отримати_господарства,
    отримати_агро_поля,
    отримати_агро_поле_за_id,
    отримати_культури,
    отримати_культуру_за_id,
    отримати_добрива,
    отримати_добриво_за_id,
    зберегти_розрахунок_норми,
    отримати_історію_норм,
    зберегти_прогноз,
    отримати_прогнози_розширені,
    отримати_прогноз_за_id,
    зберегти_фінансовий_розрахунок,
    отримати_фінансові_розрахунки,
)

_ACTIVE_WINDOW: AgroModulesWindow | None = None


def _safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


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
        card = tk.Frame(
            parent,
            bg=bg or self.colors["panel"],
            highlightthickness=1,
            highlightbackground=self.colors["border"],
            padx=16,
            pady=16,
        )
        return card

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
        frame = ttk.Frame(parent)
        tree = ttk.Treeview(frame, columns=[name for name, _, _ in columns], show="headings")
        yscroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        xscroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        for name, title, width in columns:
            tree.heading(name, text=title)
            tree.column(name, width=width, anchor="center")

        tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return frame, tree

    def _set_tree_rows(self, tree: ttk.Treeview, rows):
        for item in tree.get_children():
            tree.delete(item)
        for row in rows:
            tree.insert("", "end", values=row)

    def _selected_first_value(self, tree: ttk.Treeview):
        selection = tree.selection()
        if not selection:
            return None
        values = tree.item(selection[0], "values")
        if not values:
            return None
        return values[0]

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

class AgroModulesWindow(tk.Toplevel):
    def __init__(self, master=None, on_close_callback=None):
        super().__init__(master)
        self.on_close_callback = on_close_callback
        self.title("Агро-модулі")
        self.geometry("1500x930")
        self.minsize(1280, 760)
        self.configure(bg="#eef3f8")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.view = AgroModulesView(self, on_close_callback=on_close_callback)
        self.view.pack(fill="both", expand=True)

    def _on_close(self):
        global _ACTIVE_WINDOW
        _ACTIVE_WINDOW = None
        if self.on_close_callback:
            self.on_close_callback()
        self.destroy()


def відкрити_агро_вікно(master=None, on_close_callback=None):
    global _ACTIVE_WINDOW
    if _ACTIVE_WINDOW is not None and _ACTIVE_WINDOW.winfo_exists():
        _ACTIVE_WINDOW.focus_force()
        return _ACTIVE_WINDOW
    _ACTIVE_WINDOW = AgroModulesWindow(master=master, on_close_callback=on_close_callback)
    return _ACTIVE_WINDOW
