from __future__ import annotations

import calendar
import ctypes
import math
import os
import re
import tkinter as tk
import webbrowser
from datetime import datetime
from html import unescape
from tkinter import messagebox, ttk

import requests

try:
    from tkintermapview import TkinterMapView
except ImportError:
    TkinterMapView = None

try:
    import mapbox_vector_tile
except ImportError:
    mapbox_vector_tile = None

from config_loader import load_runtime_config

load_runtime_config()

from database import (
    authenticate_user,
    count_users,
    create_user,
    get_all_users,
    init_database,
    load_db_config,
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
    видалити_розрахунок_норми,
    видалити_прогноз_за_id,
    видалити_фінансовий_розрахунок,
    отримати_історію,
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
from security import validate_password


def показати_екранну_клавіатуру(event=None):
    path = r"C:\\PROGRA~1\\COMMON~1\\MICROS~1\\ink\\tabtip.exe"
    if os.path.exists(path):
        try:
            ctypes.windll.shell32.ShellExecuteW(None, "open", path, None, None, 1)
        except Exception as exc:
            print(f"Не вдалося запустити клавіатуру: {exc}")


from database import видалити_з_історії


def _safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _haversine_distance_m(point_a: tuple[float, float], point_b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, point_a)
    lat2, lon2 = map(math.radians, point_b)
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    sin_lat = math.sin(delta_lat / 2)
    sin_lon = math.sin(delta_lon / 2)
    arc = sin_lat ** 2 + math.cos(lat1) * math.cos(lat2) * sin_lon ** 2
    return 2 * 6371008.8 * math.asin(min(1.0, math.sqrt(arc)))


def _path_length_m(points: list[tuple[float, float]], closed: bool = False) -> float:
    if len(points) < 2:
        return 0.0
    segments = list(zip(points, points[1:]))
    if closed and len(points) > 2:
        segments.append((points[-1], points[0]))
    return sum(_haversine_distance_m(start, end) for start, end in segments)


def _polygon_area_m2(points: list[tuple[float, float]]) -> float:
    if len(points) < 3:
        return 0.0

    avg_lat_rad = math.radians(sum(lat for lat, _ in points) / len(points))
    projected = [
        (
            6371008.8 * math.radians(lon) * math.cos(avg_lat_rad),
            6371008.8 * math.radians(lat),
        )
        for lat, lon in points
    ]

    area = 0.0
    for index, (x1, y1) in enumerate(projected):
        x2, y2 = projected[(index + 1) % len(projected)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2


def _geocode_location(query: str) -> tuple[float, float] | None:
    url = "https://nominatim.openstreetmap.org/search"
    headers = {
        "User-Agent": "AgroCalcFieldArea/1.0 (desktop field measurement app)",
        "Accept-Language": "uk,en;q=0.9",
    }
    params_variants = [
        {
            "q": query,
            "format": "jsonv2",
            "limit": 1,
            "addressdetails": 1,
        }
    ]
    if "україна" not in query.lower() and "ukraine" not in query.lower():
        params_variants.append(
            {
                "q": f"{query}, Україна",
                "format": "jsonv2",
                "limit": 1,
                "addressdetails": 1,
            }
        )

    for params in params_variants:
        response = requests.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        payload = response.json()
        if payload:
            return float(payload[0]["lat"]), float(payload[0]["lon"])

    return None


def _lookup_cadastral_location(query: str) -> dict[str, str | float] | None:
    url = "https://kadastrova-karta.com/search"
    headers = {
        "User-Agent": "AgroCalcCadastre/1.0 (desktop cadastral lookup)",
        "Accept-Language": "uk,en;q=0.9",
    }
    response = requests.get(
        url,
        params={"q": query},
        headers=headers,
        timeout=12,
    )
    response.raise_for_status()

    payload = response.text
    coordinates_match = re.search(r'data-lat="([^"]+)"\s+data-lng="([^"]+)"', payload)
    if not coordinates_match:
        return None

    cadastral_match = re.search(r'<div class="mb-1 font-bold">([^<]+)</div>', payload)
    address_match = re.search(r'<span class="font-bold">[^<]*</span>\s*([^<]+)', payload)

    cadastral_number = unescape(cadastral_match.group(1).strip()) if cadastral_match else query
    address = unescape(address_match.group(1).strip()) if address_match else "Адреса відсутня"

    return {
        "cadastral_number": cadastral_number,
        "address": address,
        "latitude": float(coordinates_match.group(1)),
        "longitude": float(coordinates_match.group(2)),
    }


def _latlon_to_tile_xy(latitude: float, longitude: float, zoom: int) -> tuple[int, int]:
    zoom_factor = 2 ** zoom
    x_tile = int((longitude + 180.0) / 360.0 * zoom_factor)
    latitude_radians = math.radians(latitude)
    y_tile = int((1.0 - math.asinh(math.tan(latitude_radians)) / math.pi) / 2.0 * zoom_factor)
    return x_tile, y_tile


def _vector_tile_point_to_lonlat(tile_x: int, tile_y: int, zoom: int, point_x: float, point_y: float, extent: int = 4096):
    zoom_factor = 2 ** zoom
    lon = ((tile_x + point_x / extent) / zoom_factor) * 360.0 - 180.0
    mercator_y = (tile_y + point_y / extent) / zoom_factor
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * mercator_y))))
    return lon, lat


def _lookup_cadastral_polygon(
    cadastral_number: str,
    latitude: float,
    longitude: float,
    zoom: int = 16,
) -> list[tuple[float, float]] | None:
    if mapbox_vector_tile is None:
        return None

    tile_x, tile_y = _latlon_to_tile_xy(latitude, longitude, zoom)
    url = f"https://kadastrova-karta.com/tiles/maps/kadastr/land_polygons/{zoom}/{tile_x}/{tile_y}.pbf"
    response = requests.get(
        url,
        timeout=15,
        headers={
            "User-Agent": "AgroCalcCadastre/1.0 (desktop cadastral polygon lookup)",
            "Accept-Language": "uk,en;q=0.9",
        },
    )
    response.raise_for_status()

    decoded = mapbox_vector_tile.decode(
        response.content,
        default_options={
            "geojson": False,
            "y_coord_down": True,
        },
    )
    layer = decoded.get("land_polygons", {})
    for feature in layer.get("features", []):
        properties = feature.get("properties", {})
        if properties.get("cadnum") != cadastral_number:
            continue

        geometry = feature.get("geometry", {})
        geometry_type = geometry.get("type")
        coordinates = geometry.get("coordinates") or []
        if geometry_type == "Polygon":
            rings = coordinates
        elif geometry_type == "MultiPolygon":
            rings = coordinates[0] if coordinates else []
        else:
            return None

        if not rings:
            return None

        outer_ring = rings[0]
        polygon_points: list[tuple[float, float]] = []
        for point_x, point_y in outer_ring:
            lon, lat = _vector_tile_point_to_lonlat(tile_x, tile_y, zoom, point_x, point_y)
            polygon_points.append((lat, lon))
        return polygon_points

    return None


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


def _create_scrollable_content(parent, *, bg: str):
    parent.columnconfigure(0, weight=1)
    parent.rowconfigure(0, weight=1)

    host = tk.Frame(parent, bg=bg)
    host.grid(row=0, column=0, sticky="nsew")
    host.columnconfigure(0, weight=1)
    host.rowconfigure(0, weight=1)

    canvas = tk.Canvas(host, bg=bg, highlightthickness=0, bd=0)
    scrollbar = ttk.Scrollbar(host, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)

    content = tk.Frame(canvas, bg=bg)
    window_id = canvas.create_window((0, 0), window=content, anchor="nw")

    canvas.grid(row=0, column=0, sticky="nsew")
    scrollbar.grid(row=0, column=1, sticky="ns")

    def _sync_scrollregion(_event=None):
        canvas.configure(scrollregion=canvas.bbox("all"))

    def _sync_width(event):
        canvas.itemconfigure(window_id, width=event.width)

    def _on_mousewheel(event):
        delta = int(-event.delta / 120)
        if delta:
            canvas.yview_scroll(delta, "units")

    def _bind_mousewheel(_event):
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

    def _unbind_mousewheel(_event):
        canvas.unbind_all("<MouseWheel>")

    content.bind("<Configure>", _sync_scrollregion)
    canvas.bind("<Configure>", _sync_width)
    host.bind("<Enter>", _bind_mousewheel, add="+")
    host.bind("<Leave>", _unbind_mousewheel, add="+")

    return canvas, content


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


def _widget_exists(widget) -> bool:
    try:
        return widget is not None and bool(int(widget.winfo_exists()))
    except Exception:
        return False


THEME_PRESETS = {
    "light": {
        "app": {
            "bg": "#edf3f8",
            "panel": "#ffffff",
            "panel2": "#f5f8fb",
            "side": "#18384c",
            "side_active": "#245d7e",
            "side_hint": "#b8d0df",
            "text": "#173042",
            "muted": "#668196",
            "accent": "#2d8a67",
            "accent2": "#0f6cbd",
            "accent_warm": "#d97706",
            "danger": "#c55a11",
            "border": "#d8e1ea",
            "button_bg": "#ffffff",
            "button_hover": "#eef4f8",
            "button_pressed": "#e1ebf3",
            "button_disabled_text": "#8aa0b2",
            "primary_hover": "#247252",
            "primary_pressed": "#1d6246",
            "primary_disabled": "#99c0b0",
            "primary_disabled_text": "#eff7f4",
            "secondary_hover": "#0b5c9d",
            "secondary_pressed": "#084c82",
            "secondary_disabled": "#9db8d6",
            "secondary_disabled_text": "#f2f6fb",
            "danger_hover": "#a44a0d",
            "danger_pressed": "#8d3f09",
            "danger_disabled": "#d9b29a",
            "danger_disabled_text": "#fbf3ef",
            "chart_grid": "#edf3f8",
            "chart_track": "#edf3f8",
            "chart_ring": "#e8eff5",
            "calendar_today_bg": "#dff1ea",
        },
        "agro": {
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
            "sidebar_hint": "#b8d0df",
            "button_hover": "#247252",
            "button_pressed": "#1d6246",
            "button_disabled": "#99c0b0",
            "button_disabled_text": "#eff7f4",
            "tree_bg": "#ffffff",
            "tree_heading_bg": "#e9f0f6",
            "notebook_selected": "#ffffff",
        },
    },
    "dark": {
        "app": {
            "bg": "#111821",
            "panel": "#182430",
            "panel2": "#21313f",
            "side": "#0b1118",
            "side_active": "#173247",
            "side_hint": "#89a7ba",
            "text": "#edf4fa",
            "muted": "#a4b8c7",
            "accent": "#45b384",
            "accent2": "#58a9e8",
            "accent_warm": "#f0a444",
            "danger": "#db7a45",
            "border": "#324756",
            "button_bg": "#21313f",
            "button_hover": "#2a3c4d",
            "button_pressed": "#32495d",
            "button_disabled_text": "#6f8596",
            "primary_hover": "#36946b",
            "primary_pressed": "#2b7b59",
            "primary_disabled": "#4b6f61",
            "primary_disabled_text": "#d7efe6",
            "secondary_hover": "#4792c9",
            "secondary_pressed": "#397cab",
            "secondary_disabled": "#547a95",
            "secondary_disabled_text": "#e2eef7",
            "danger_hover": "#c56a39",
            "danger_pressed": "#ad5a2f",
            "danger_disabled": "#8f6b5c",
            "danger_disabled_text": "#f6e7e0",
            "chart_grid": "#243545",
            "chart_track": "#243545",
            "chart_ring": "#243545",
            "calendar_today_bg": "#1c4032",
        },
        "agro": {
            "bg": "#111821",
            "panel": "#182430",
            "panel_alt": "#21313f",
            "border": "#324756",
            "text": "#edf4fa",
            "muted": "#a4b8c7",
            "accent": "#45b384",
            "accent_alt": "#58a9e8",
            "danger": "#db7a45",
            "sidebar": "#0b1118",
            "sidebar_active": "#173247",
            "sidebar_hint": "#89a7ba",
            "button_hover": "#36946b",
            "button_pressed": "#2b7b59",
            "button_disabled": "#4b6f61",
            "button_disabled_text": "#d7efe6",
            "tree_bg": "#182430",
            "tree_heading_bg": "#243545",
            "notebook_selected": "#21313f",
        },
    },
}


def _theme_colors(theme_name: str, section: str) -> dict[str, str]:
    theme_key = theme_name if theme_name in THEME_PRESETS else "light"
    return dict(THEME_PRESETS[theme_key][section])


ROLE_LABELS = {
    "manager": "Керівник",
    "accountant": "Бухгалтер",
    "worker": "Працівник",
}

ROLE_OPTIONS = [
    ("manager", "Керівник"),
    ("accountant", "Бухгалтер"),
    ("worker", "Працівник"),
]

ROLE_SCREEN_ACCESS = {
    "manager": {
        "dashboard",
        "agro_refs",
        "agro_field_area",
        "calculator",
        "agro_dirs",
        "agro_norms",
        "agro_forecast",
        "agro_finance",
        "history",
        "settings",
    },
    "accountant": {
        "dashboard",
        "calculator",
        "agro_dirs",
        "agro_norms",
        "agro_forecast",
        "agro_finance",
        "history",
        "settings",
    },
    "worker": {
        "dashboard",
        "agro_refs",
        "agro_field_area",
        "calculator",
        "history",
        "settings",
    },
}


def _role_label(role: str | None) -> str:
    return ROLE_LABELS.get((role or "worker").strip().lower(), "Працівник")


class CredentialsDialog(tk.Toplevel):
    def __init__(
        self,
        parent,
        *,
        colors: dict[str, str],
        title: str,
        subtitle: str,
        submit_text: str,
        include_full_name: bool = False,
        include_confirm_password: bool = False,
        include_role: bool = False,
    ):
        super().__init__(parent)
        self.result = None
        self.colors = colors
        self.include_full_name = include_full_name
        self.include_confirm_password = include_confirm_password
        self.include_role = include_role

        self.title(title)
        self.resizable(False, False)
        self.configure(bg="#0f1e2a")
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.transient(parent)

        dialog_width = 980
        dialog_height = 500 if not include_full_name else 540
        if include_role:
            dialog_height += 72
        self.geometry(f"{dialog_width}x{dialog_height}")

        shell = tk.Frame(
            self,
            bg="#f6f8fb",
            bd=0,
            relief="flat",
            highlightthickness=0,
        )
        shell.pack(fill="both", expand=True, padx=22, pady=22)
        shell.columnconfigure(0, weight=1, minsize=380)
        shell.columnconfigure(1, weight=1, minsize=420)
        shell.rowconfigure(0, weight=1)

        hero = tk.Frame(shell, bg="#123043", padx=34, pady=34)
        hero.grid(row=0, column=0, sticky="nsew")
        hero.grid_propagate(False)
        hero.columnconfigure(0, weight=1)
        hero.rowconfigure(4, weight=1)

        hero_canvas = tk.Canvas(hero, bg="#123043", highlightthickness=0, bd=0)
        hero_canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        hero_canvas.create_oval(180, -40, 470, 220, fill="#1d4f6b", outline="")
        hero_canvas.create_oval(-120, 280, 180, 560, fill="#0d2433", outline="")
        hero_canvas.create_oval(150, 330, 420, 600, fill="#1f6b55", outline="")

        badge = tk.Label(
            hero,
            text="AGROCALC",
            bg="#1f6b55",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=6,
        )
        badge.grid(row=0, column=0, sticky="w")

        hero_title = "Вхід до\nAgroCalc"
        if include_full_name:
            hero_title = "Перший\nадміністратор"
        tk.Label(
            hero,
            text=hero_title,
            bg="#123043",
            fg="white",
            font=("Segoe UI", 29, "bold"),
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(18, 12))

        hero_subtitle = (
            "Увійдіть у свій обліковий запис, щоб працювати\n"
            "зі спільною онлайн-базою AgroCalc."
        )
        if include_full_name:
            hero_subtitle = (
                "Створіть перший обліковий запис адміністратора,\n"
                "щоб відкрити доступ до системи."
            )
        tk.Label(
            hero,
            text=hero_subtitle,
            bg="#123043",
            fg="#bfd4e1",
            font=("Segoe UI", 11),
            justify="left",
        ).grid(row=2, column=0, sticky="w")

        info = tk.Frame(hero, bg="#123043")
        info.grid(row=3, column=0, sticky="ew", pady=(28, 0))
        info.columnconfigure(0, weight=1)
        info_lines = [
            "Один вхід для всієї вашої онлайн-бази.",
            "Спільні дані для роботи з будь-якого пристрою.",
            "Швидкий доступ до полів, розрахунків і довідників.",
        ]
        if include_full_name:
            info_lines = [
                "Перший адміністратор відкриває доступ до системи.",
                "Після створення можна відразу увійти в AgroCalc.",
                "Усі дані зберігатимуться в єдиній онлайн-базі.",
            ]
        for idx, line in enumerate(info_lines):
            tk.Label(
                info,
                text=f"• {line}",
                bg="#123043",
                fg="white",
                font=("Segoe UI", 10),
                justify="left",
                anchor="w",
            ).grid(row=idx, column=0, sticky="w", pady=(0, 10))

        form_card = tk.Frame(shell, bg="#f6f8fb", padx=42, pady=36)
        form_card.grid(row=0, column=1, sticky="nsew")
        form_card.columnconfigure(0, weight=1)

        tk.Label(
            form_card,
            text=title,
            bg="#f6f8fb",
            fg=self.colors["text"],
            font=("Segoe UI", 23, "bold"),
            justify="left",
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            form_card,
            text=subtitle,
            bg="#f6f8fb",
            fg=self.colors["muted"],
            font=("Segoe UI", 10),
            justify="left",
            wraplength=360,
        ).grid(row=1, column=0, sticky="w", pady=(10, 24))

        row = 2
        self.entry_full_name = None
        if include_full_name:
            tk.Label(form_card, text="Ім'я", bg="#f6f8fb", fg=self.colors["text"], font=("Segoe UI", 10, "bold")).grid(row=row, column=0, sticky="w")
            self.entry_full_name = ttk.Entry(form_card, width=34)
            self.entry_full_name.grid(row=row + 1, column=0, sticky="ew", pady=(8, 14), ipady=6)
            row += 1

        row += 1
        self.role_var = tk.StringVar(value=ROLE_OPTIONS[-1][1])
        self.role_value_by_label = {label: value for value, label in ROLE_OPTIONS}
        if include_role:
            tk.Label(form_card, text="Роль", bg="#f6f8fb", fg=self.colors["text"], font=("Segoe UI", 10, "bold")).grid(row=row, column=0, sticky="w")
            self.combo_role = ttk.Combobox(
                form_card,
                textvariable=self.role_var,
                values=[label for _, label in ROLE_OPTIONS],
                state="readonly",
                width=34,
            )
            self.combo_role.grid(row=row + 1, column=0, sticky="ew", pady=(8, 14), ipady=6)
            row += 2

        tk.Label(form_card, text="Логін", bg="#f6f8fb", fg=self.colors["text"], font=("Segoe UI", 10, "bold")).grid(row=row, column=0, sticky="w")
        self.entry_username = ttk.Entry(form_card, width=34)
        self.entry_username.grid(row=row + 1, column=0, sticky="ew", pady=(8, 14), ipady=6)
        row += 2

        tk.Label(form_card, text="Пароль", bg="#f6f8fb", fg=self.colors["text"], font=("Segoe UI", 10, "bold")).grid(row=row, column=0, sticky="w")
        self.entry_password = ttk.Entry(form_card, width=34, show="*")
        self.entry_password.grid(row=row + 1, column=0, sticky="ew", pady=(8, 14), ipady=6)
        row += 2

        self.entry_password_confirm = None
        if include_confirm_password:
            tk.Label(form_card, text="Повторіть пароль", bg="#f6f8fb", fg=self.colors["text"], font=("Segoe UI", 10, "bold")).grid(row=row, column=0, sticky="w")
            self.entry_password_confirm = ttk.Entry(form_card, width=34, show="*")
            self.entry_password_confirm.grid(row=row + 1, column=0, sticky="ew", pady=(8, 14), ipady=6)
            row += 2

        note_text = "Увійдіть під своїм обліковим записом, щоб працювати з онлайн-даними."
        if include_full_name:
            note_text = "Після створення адміністратора ви одразу зможете увійти в систему."
        tk.Label(
            form_card,
            text=note_text,
            bg="#f6f8fb",
            fg=self.colors["muted"],
            font=("Segoe UI", 9),
            justify="left",
            wraplength=360,
        ).grid(row=row, column=0, sticky="w", pady=(2, 18))
        row += 1

        buttons = tk.Frame(form_card, bg="#f6f8fb")
        buttons.grid(row=row, column=0, sticky="ew")
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)
        ttk.Button(buttons, text=submit_text, style="Primary.TButton", command=self._submit).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(buttons, text="Скасувати", style="Secondary.TButton", command=self._cancel).grid(row=0, column=1, sticky="ew", padx=(6, 0))

        for widget in (self.entry_full_name, self.entry_username, self.entry_password, self.entry_password_confirm):
            if widget is not None:
                widget.bind("<Return>", self._submit)

        self.update_idletasks()
        width = max(dialog_width, self.winfo_reqwidth())
        height = max(dialog_height, self.winfo_reqheight())
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        pos_x = max((screen_width - width) // 2, 0)
        pos_y = max((screen_height - height) // 2, 0)
        self.geometry(f"{width}x{height}+{pos_x}+{pos_y}")
        self.lift()
        self.attributes("-topmost", True)
        self.after(200, lambda: self.attributes("-topmost", False))
        self.grab_set()

        if self.entry_full_name is not None:
            self.entry_full_name.focus_set()
        else:
            self.entry_username.focus_set()

    def _submit(self, event=None):
        username = self.entry_username.get().strip()
        password = self.entry_password.get()
        full_name = self.entry_full_name.get().strip() if self.entry_full_name is not None else ""

        if not username:
            messagebox.showwarning("Увага", "Вкажіть логін.", parent=self)
            return
        if not password:
            messagebox.showwarning("Увага", "Вкажіть пароль.", parent=self)
            return
        if self.entry_password_confirm is not None:
            password_confirm = self.entry_password_confirm.get()
            if password != password_confirm:
                messagebox.showwarning("Увага", "Паролі не співпадають.", parent=self)
                return
            try:
                validate_password(password)
            except ValueError as exc:
                messagebox.showwarning("Увага", str(exc), parent=self)
                return

        self.result = {
            "username": username,
            "password": password,
            "full_name": full_name,
            "role": self.role_value_by_label.get(self.role_var.get(), "worker"),
        }
        self.destroy()

    def _cancel(self):
        self.result = None
        self.destroy()

    def show(self):
        self.wait_window()
        return self.result


class AgroModulesView(tk.Frame):
    def __init__(
        self,
        master=None,
        on_close_callback=None,
        on_back_callback=None,
        show_sidebar: bool = True,
        show_header: bool = True,
        show_intro: bool = True,
        colors: dict[str, str] | None = None,
    ):
        super().__init__(master)
        self.on_close_callback = on_close_callback
        self.on_back_callback = on_back_callback
        self.show_sidebar = show_sidebar
        self.show_header = show_header
        self.show_intro = show_intro
        self.colors = dict(colors or _theme_colors("light", "agro"))
        self.configure(bg=self.colors["bg"])

        self.farm_map: dict[str, int | None] = {}
        self.field_map: dict[str, int] = {}
        self.crop_map: dict[str, int] = {}
        self.fertilizer_map: dict[str, int] = {}
        self.forecast_map: dict[str, int] = {}
        self.measure_points: list[tuple[float, float]] = []
        self.measure_markers: list[object] = []
        self.measure_path = None
        self.measure_polygon = None
        self.cadastral_marker = None
        self.cadastral_points: list[tuple[float, float]] = []
        self.cadastral_outline_markers: list[object] = []
        self.cadastral_path = None
        self.cadastral_polygon = None
        self.active_area_points: list[tuple[float, float]] = []
        self.measure_area_var = tk.StringVar(value="Площа: 0.00 га")
        self.measure_perimeter_var = tk.StringVar(value="Периметр: 0 м")
        self.measure_points_var = tk.StringVar(value="Точки: 0")
        self.measure_hint_var = tk.StringVar(
            value="Лівою кнопкою миші додайте точки контуру поля на карті."
        )
        self.geocode_cache: dict[str, tuple[float, float]] = {}
        self.cadastral_cache: dict[str, dict[str, str | float]] = {}
        self.cadastral_polygon_cache: dict[str, list[tuple[float, float]]] = {}

        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self._responsive_mode = None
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
            background=[
                ("active", self.colors["button_hover"]),
                ("pressed", self.colors["button_pressed"]),
                ("disabled", self.colors["button_disabled"]),
            ],
            foreground=[("disabled", self.colors["button_disabled_text"])],
        )
        self.style.configure(
            "Treeview",
            rowheight=30,
            font=("Segoe UI", 10),
            background=self.colors["tree_bg"],
            fieldbackground=self.colors["tree_bg"],
            foreground=self.colors["text"],
        )
        self.style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background=self.colors["tree_heading_bg"],
            foreground=self.colors["text"],
        )
        self.style.configure("TNotebook", background=self.colors["bg"], borderwidth=0)
        self.style.configure("TNotebook.Tab", padding=(16, 10), font=("Segoe UI", 10, "bold"))
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", self.colors["notebook_selected"])],
            foreground=[("selected", self.colors["text"])],
        )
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
        self.tab_field_area = ttk.Frame(self.content, style="App.TFrame", padding=12)

        for frame in (
            self.tab_refs,
            self.tab_dirs,
            self.tab_norms,
            self.tab_forecast,
            self.tab_finance,
            self.tab_field_area,
        ):
            frame.grid(row=0, column=0, sticky="nsew")

        self._build_farms_fields_tab()
        self._build_field_area_tab()
        self._build_crops_fertilizers_tab()
        self._build_norms_tab()
        self._build_forecast_tab()
        self._build_finance_tab()
        self._section_frames = {
            "refs": self.tab_refs,
            "field_area": self.tab_field_area,
            "dirs": self.tab_dirs,
            "norms": self.tab_norms,
            "forecast": self.tab_forecast,
            "finance": self.tab_finance,
        }
        self.show_section("refs")

    def _build_sidebar(self, parent):
        top = tk.Frame(parent, bg=self.colors["sidebar"])
        top.pack(fill="x", padx=18, pady=(24, 26))
        tk.Label(top, text="Агро-модулі", bg=self.colors["sidebar"], fg="white", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(
            top,
            text="Оберіть потрібний розділ",
            bg=self.colors["sidebar"],
            fg=self.colors["sidebar_hint"],
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(6, 0))

        self.section_buttons = {}
        for key, label in [
            ("refs", "Господарства і поля"),
            ("field_area", "Площа поля"),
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
        for frame in self._section_frames.values():
            if _widget_exists(frame):
                frame.grid_remove()

        active_frame = self._section_frames[name]
        active_frame.grid(row=0, column=0, sticky="nsew")
        active_frame.tkraise()
        for key, button in self.section_buttons.items():
            button.configure(bg=self.colors["sidebar_active"] if key == name else self.colors["sidebar"])

    def apply_responsive_layout(self, available_width: int):
        mode = "wide" if available_width >= 1320 else "compact"
        if mode == self._responsive_mode:
            return
        self._responsive_mode = mode
        self._apply_refs_layout(mode)
        self._apply_field_area_layout(mode)

    def _apply_refs_layout(self, mode: str):
        required_widgets = [
            getattr(self, "refs_top", None),
            getattr(self, "refs_bottom", None),
            getattr(self, "refs_farm_box", None),
            getattr(self, "refs_field_box", None),
            getattr(self, "refs_farm_tree_box", None),
            getattr(self, "refs_field_tree_box", None),
        ]
        if not all(_widget_exists(widget) for widget in required_widgets):
            return

        if mode == "wide":
            self.refs_top.columnconfigure(0, weight=1)
            self.refs_top.columnconfigure(1, weight=1)
            self.refs_top.rowconfigure(0, weight=1)
            self.refs_top.rowconfigure(1, weight=0)
            self.refs_farm_box.grid_configure(row=0, column=0, padx=(0, 8), pady=0)
            self.refs_field_box.grid_configure(row=0, column=1, padx=(8, 0), pady=0)

            self.refs_bottom.columnconfigure(0, weight=1)
            self.refs_bottom.columnconfigure(1, weight=2)
            self.refs_bottom.rowconfigure(0, weight=1)
            self.refs_bottom.rowconfigure(1, weight=0)
            self.refs_farm_tree_box.grid_configure(row=0, column=0, padx=(0, 8), pady=0)
            self.refs_field_tree_box.grid_configure(row=0, column=1, padx=(8, 0), pady=0)
            return

        self.refs_top.columnconfigure(0, weight=1)
        self.refs_top.columnconfigure(1, weight=0)
        self.refs_top.rowconfigure(0, weight=1)
        self.refs_top.rowconfigure(1, weight=1)
        self.refs_farm_box.grid_configure(row=0, column=0, padx=0, pady=(0, 10))
        self.refs_field_box.grid_configure(row=1, column=0, padx=0, pady=0)

        self.refs_bottom.columnconfigure(0, weight=1)
        self.refs_bottom.columnconfigure(1, weight=0)
        self.refs_bottom.rowconfigure(0, weight=1)
        self.refs_bottom.rowconfigure(1, weight=1)
        self.refs_farm_tree_box.grid_configure(row=0, column=0, padx=0, pady=(0, 10))
        self.refs_field_tree_box.grid_configure(row=1, column=0, padx=0, pady=0)

    def _apply_field_area_layout(self, mode: str):
        if not hasattr(self, "field_area_body"):
            return

        controls_pad = (0, 10) if mode == "wide" else (0, 0)
        map_pad = (10, 0) if mode == "wide" else (0, 0)

        if mode == "wide":
            self.field_area_body.columnconfigure(0, weight=0)
            self.field_area_body.columnconfigure(1, weight=1)
            self.field_area_body.rowconfigure(0, weight=1)
            self.field_area_controls.grid_configure(row=0, column=0, sticky="ns", padx=controls_pad, pady=0)
            self.field_area_map_box.grid_configure(row=0, column=1, sticky="nsew", padx=map_pad, pady=0)
        else:
            self.field_area_body.columnconfigure(0, weight=1)
            self.field_area_body.columnconfigure(1, weight=0)
            self.field_area_body.rowconfigure(0, weight=0)
            self.field_area_body.rowconfigure(1, weight=1)
            self.field_area_controls.grid_configure(row=0, column=0, sticky="ew", padx=0, pady=(0, 10))
            self.field_area_map_box.grid_configure(row=1, column=0, sticky="nsew", padx=0, pady=0)

    def _notify_host_data_changed(self):
        if callable(self.on_close_callback):
            self.on_close_callback()

    def _refresh_after_db_change(self):
        self.refresh_all()
        self._notify_host_data_changed()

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
        top.rowconfigure(0, weight=1)

        farm_box = self._create_card(top)
        self._add_card_header(farm_box, "Додати господарство", "Назва, код ЄДРПОУ та загальна площа.")
        farm_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        farm_box.columnconfigure(1, weight=1)
        farm_box.rowconfigure(8, weight=1)
        self.entry_farm_name = self._create_labeled_entry(farm_box, 2, "Назва")
        self.entry_farm_tax_id = self._create_labeled_entry(farm_box, 3, "ЄДРПОУ")
        self.entry_farm_area = self._create_labeled_entry(farm_box, 4, "Загальна площа, га", default="0")
        ttk.Button(farm_box, text="Додати господарство", style="Modern.TButton", command=self.add_farm).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        field_box = self._create_card(top)
        self._add_card_header(field_box, "Додати поле", "Оберіть господарство, введіть дані поля та вкажіть бонітет.")
        field_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        field_box.columnconfigure(1, weight=1)
        field_box.rowconfigure(10, weight=1)
        ttk.Label(field_box, text="Господарство", style="Hint.TLabel").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_field_farm = ttk.Combobox(field_box, state="readonly")
        self.combo_field_farm.grid(row=2, column=1, sticky="ew", pady=4)
        self.entry_field_name = self._create_labeled_entry(field_box, 3, "Назва поля")
        self.entry_field_cadastral = self._create_labeled_entry(field_box, 4, "Кадастровий номер")
        self.entry_field_area = self._create_labeled_entry(field_box, 5, "Площа, га")
        self.entry_field_bonitet = self._create_labeled_entry(field_box, 6, "Бонітет", default="100")
        field_actions = ttk.Frame(field_box, style="Panel.TFrame")
        field_actions.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        field_actions.columnconfigure(0, weight=1)
        field_actions.columnconfigure(1, weight=1)
        ttk.Button(
            field_actions,
            text="Знайти на кадастровій карті",
            style="Modern.TButton",
            command=self.show_field_form_cadastral_on_map,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(
            field_actions,
            text="Відкрити публічну кадастрову карту",
            style="Modern.TButton",
            command=self.open_public_cadastral_map,
        ).grid(row=0, column=1, sticky="ew", padx=(6, 0))
        ttk.Button(field_box, text="Додати поле", style="Modern.TButton", command=self.add_field).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(12, 0)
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
        ttk.Button(farm_tree_box, text="Видалити вибране господарство",style="Danger.TButton", command=self.delete_selected_farm).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

        field_tree_box = self._create_card(bottom)
        self._add_card_header(field_tree_box, "Список полів", "Подвійний клік по полю відкриває вкладку карти та показує місце розташування.")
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
        self.fields_tree.bind("<Double-1>", self.open_selected_field_from_list)
        self.fields_tree.bind("<Return>", self.open_selected_field_from_list)
        field_tree_actions = ttk.Frame(field_tree_box, style="Panel.TFrame")
        field_tree_actions.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        field_tree_actions.columnconfigure(0, weight=1)
        field_tree_actions.columnconfigure(1, weight=1)
        ttk.Button(
            field_tree_actions,
            text="Показати вибране поле на карті",
            style="Modern.TButton",
            command=self.show_selected_field_on_cadastral_map,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(field_tree_actions, text="Видалити вибране поле",style="Danger.TButton", command=self.delete_selected_field).grid(
            row=0, column=1, sticky="ew", padx=(6, 0)
        )

    def _build_field_area_tab(self):
        self.tab_field_area.columnconfigure(0, weight=1)
        self.tab_field_area.rowconfigure(0, weight=1)
        _, field_area_page = _create_scrollable_content(self.tab_field_area, bg=self.colors["bg"])

        intro = self._create_card(field_area_page)
        self._add_card_header(
            intro,
            "Площа поля",
            "Вимірюйте площу прямо на карті: ставте точки по контуру поля, а програма автоматично порахує гектари й периметр.",
        )
        intro.pack(fill="x", pady=(0, 12))

        body = ttk.Frame(field_area_page, style="App.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=0)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        self.field_area_body = body

        controls = self._create_card(body)
        controls.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        controls.columnconfigure(1, weight=1)
        self.field_area_controls = controls
        self._add_card_header(
            controls,
            "Керування",
            "Знайдіть потрібну місцевість, наблизьте карту та позначте точки межі поля лівими кліками.",
        )

        self.entry_map_search = self._create_labeled_entry(controls, 2, "Пошук місця")
        search_actions = ttk.Frame(controls, style="Panel.TFrame")
        search_actions.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 10))
        search_actions.columnconfigure(0, weight=1)
        search_actions.columnconfigure(1, weight=1)
        ttk.Button(search_actions, text="Знайти", style="Modern.TButton", command=self.search_field_area_location).grid(
            row=0, column=0, sticky="ew", padx=(0, 6)
        )
        ttk.Button(search_actions, text="Центр України", style="Modern.TButton", command=self.center_field_area_map).grid(
            row=0, column=1, sticky="ew", padx=(6, 0)
        )

        self.entry_cadastral_search = self._create_labeled_entry(controls, 4, "Кадастровий номер")
        cadastral_actions = ttk.Frame(controls, style="Panel.TFrame")
        cadastral_actions.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(2, 10))
        cadastral_actions.columnconfigure(0, weight=1)
        cadastral_actions.columnconfigure(1, weight=1)
        ttk.Button(
            cadastral_actions,
            text="Знайти ділянку",
            style="Modern.TButton",
            command=self.search_cadastral_number_on_map,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(
            cadastral_actions,
            text="Відкрити кадастрову карту",
            style="Modern.TButton",
            command=self.open_public_cadastral_map,
        ).grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.entry_map_lat = self._create_labeled_entry(controls, 6, "Широта", default="49.0000")
        self.entry_map_lon = self._create_labeled_entry(controls, 7, "Довгота", default="31.0000")
        self.entry_map_zoom = self._create_labeled_entry(controls, 8, "Масштаб", default="15")
        ttk.Button(
            controls,
            text="Перейти до координат",
            style="Modern.TButton",
            command=self.go_to_field_area_coordinates,
        ).grid(row=9, column=0, columnspan=2, sticky="ew", pady=(10, 12))

        ttk.Label(controls, text="Шар карти", style="Hint.TLabel").grid(row=10, column=0, sticky="w", pady=4, padx=(0, 10))
        self.combo_map_style = ttk.Combobox(controls, state="readonly", values=("Карта", "Супутник"))
        self.combo_map_style.grid(row=10, column=1, sticky="ew", pady=4)
        self.combo_map_style.set("Карта")
        self.combo_map_style.bind("<<ComboboxSelected>>", self.change_field_area_map_style)

        summary = self._create_card(controls, bg=self.colors["panel_alt"])
        summary.grid(row=11, column=0, columnspan=2, sticky="ew", pady=(14, 10))
        summary.columnconfigure(0, weight=1)
        self._add_card_header(summary, "Результат", bg=self.colors["panel_alt"])
        ttk.Label(summary, textvariable=self.measure_area_var, style="ResultText.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(summary, textvariable=self.measure_perimeter_var, style="ResultText.TLabel").grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Label(summary, textvariable=self.measure_points_var, style="ResultText.TLabel").grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Label(summary, textvariable=self.measure_hint_var, style="ResultText.TLabel", justify="left", wraplength=320).grid(
            row=4, column=0, sticky="w", pady=(10, 0)
        )

        ttk.Label(controls, text="Координати точок", style="Hint.TLabel").grid(row=12, column=0, columnspan=2, sticky="w", pady=(6, 4))
        self.measure_points_list = tk.Listbox(
            controls,
            height=8,
            bd=1,
            relief="solid",
            font=("Segoe UI", 10),
            activestyle="none",
        )
        self.measure_points_list.grid(row=13, column=0, columnspan=2, sticky="ew")

        actions = ttk.Frame(controls, style="Panel.TFrame")
        actions.grid(row=14, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)
        ttk.Button(actions, text="Скасувати точку", style="Modern.TButton", command=self.undo_field_area_point).grid(
            row=0, column=0, sticky="ew", padx=(0, 6)
        )
        ttk.Button(actions, text="Очистити контур", style="Danger.TButton", command=self.clear_field_area_points).grid(
            row=0, column=1, sticky="ew", padx=(6, 0)
        )
        ttk.Button(
            controls,
            text="Підставити площу в поле",
            style="Modern.TButton",
            command=self.apply_measured_area_to_field,
        ).grid(row=15, column=0, columnspan=2, sticky="ew", pady=(12, 0))

        map_box = self._create_card(body)
        map_box.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        map_box.columnconfigure(0, weight=1)
        map_box.rowconfigure(1, weight=1)
        self.field_area_map_box = map_box
        self._add_card_header(
            map_box,
            "Карта поля",
            "Лівий клік додає вершину полігону. Для підвантаження тайлів карти потрібен доступ до інтернету.",
        )

        if TkinterMapView is None:
            warning = tk.Label(
                map_box,
                text="Модуль карти ще не встановлений.\nВстановіть пакет tkintermapview, і вкладка одразу запрацює без додаткових змін у коді.",
                bg=self.colors["panel"],
                fg=self.colors["text"],
                font=("Segoe UI", 12),
                justify="left",
            )
            warning.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
            self.measure_hint_var.set("Для інтерактивної карти потрібен пакет tkintermapview.")
            return

        self.field_area_map = TkinterMapView(map_box, width=960, height=620, corner_radius=0)
        self.field_area_map.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.change_field_area_map_style()
        self.field_area_map.set_position(49.0, 31.0)
        self.field_area_map.set_zoom(6)
        self.field_area_map.add_left_click_map_command(self.add_field_area_point)
        self.field_area_map.add_right_click_menu_command(
            label="Додати точку поля",
            command=self.add_field_area_point,
            pass_coords=True,
        )

        self.apply_responsive_layout(self.winfo_width() or 1600)

    def change_field_area_map_style(self, event=None):
        if TkinterMapView is None or not hasattr(self, "field_area_map"):
            return

        if self.combo_map_style.get() == "Супутник":
            self.field_area_map.set_tile_server(
                "https://mt0.google.com/vt/lyrs=s&hl=en&x={x}&y={y}&z={z}&s=Ga",
                max_zoom=22,
            )
            return

        self.field_area_map.set_tile_server("https://a.tile.openstreetmap.org/{z}/{x}/{y}.png")

    def search_field_area_location(self):
        if TkinterMapView is None or not hasattr(self, "field_area_map"):
            messagebox.showwarning("Увага", "Карта недоступна, поки не встановлено tkintermapview.")
            return

        query = self.entry_map_search.get().strip()
        if not query:
            messagebox.showwarning("Увага", "Введіть адресу, село або громаду для пошуку.")
            return

        try:
            cache_key = query.casefold()
            coordinates = self.geocode_cache.get(cache_key)
            if coordinates is None:
                coordinates = _geocode_location(query)
                if coordinates is not None:
                    self.geocode_cache[cache_key] = coordinates
            if not coordinates:
                raise ValueError("Локацію не знайдено")
            self._clear_cadastral_marker()
            self._clear_cadastral_outline()
            self._set_field_area_view(coordinates[0], coordinates[1], 15, f"Карта переміщена до: {query}")
            if not self.measure_points:
                self._update_area_summary([], f"Карта переміщена до: {query}")
        except requests.HTTPError as exc:
            messagebox.showerror("Помилка", f"Сервіс пошуку адрес тимчасово недоступний:\n{exc}")
        except requests.RequestException as exc:
            messagebox.showerror("Помилка", f"Не вдалося звернутися до сервісу пошуку:\n{exc}")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося знайти місце:\n{exc}")

    def _set_field_area_view(self, latitude: float, longitude: float, zoom: int, hint: str | None = None):
        self.field_area_map.set_position(latitude, longitude)
        self.field_area_map.set_zoom(max(1, min(19, zoom)))
        self.entry_map_lat.delete(0, tk.END)
        self.entry_map_lat.insert(0, f"{latitude:.6f}")
        self.entry_map_lon.delete(0, tk.END)
        self.entry_map_lon.insert(0, f"{longitude:.6f}")
        self.entry_map_zoom.delete(0, tk.END)
        self.entry_map_zoom.insert(0, str(max(1, min(19, zoom))))
        if hint:
            self.measure_hint_var.set(hint)

    def _clear_cadastral_marker(self):
        if self.cadastral_marker is not None:
            self.cadastral_marker.delete()
            self.cadastral_marker = None

    def _clear_cadastral_outline(self):
        for marker in self.cadastral_outline_markers:
            if marker is not None:
                marker.delete()
        self.cadastral_outline_markers.clear()
        self.cadastral_points.clear()

        if self.cadastral_path is not None:
            self.cadastral_path.delete()
            self.cadastral_path = None
        if self.cadastral_polygon is not None:
            self.cadastral_polygon.delete()
            self.cadastral_polygon = None

    def _normalized_outline_points(self, points: list[tuple[float, float]]) -> list[tuple[float, float]]:
        normalized = list(points)
        if len(normalized) > 1 and normalized[0] == normalized[-1]:
            normalized.pop()
        return normalized

    def _update_area_summary(self, points: list[tuple[float, float]], hint: str | None = None):
        normalized_points = self._normalized_outline_points(points)
        self.active_area_points = list(normalized_points)

        area_ha = _polygon_area_m2(normalized_points) / 10000
        perimeter_m = _path_length_m(normalized_points, closed=len(normalized_points) >= 3)
        self.measure_area_var.set(f"Площа: {area_ha:.3f} га")
        self.measure_perimeter_var.set(f"Периметр: {perimeter_m:.1f} м")
        self.measure_points_var.set(f"Точки: {len(normalized_points)}")

        self.measure_points_list.delete(0, tk.END)
        for index, (latitude, longitude) in enumerate(normalized_points, start=1):
            self.measure_points_list.insert(tk.END, f"{index}. {latitude:.6f}, {longitude:.6f}")

        if hint is not None:
            self.measure_hint_var.set(hint)
        elif not normalized_points:
            self.measure_hint_var.set("Лівою кнопкою миші додайте точки контуру поля на карті.")
        elif len(normalized_points) < 3:
            remaining = 3 - len(normalized_points)
            point_word = "точку" if remaining == 1 else "точки"
            self.measure_hint_var.set(f"Додайте ще {remaining} {point_word}. Після третьої точки з'явиться площа полігону.")
        else:
            self.measure_hint_var.set("Полігон побудовано. Можна додавати нові точки, скасовувати останню або переносити площу у вкладку поля.")

    def _set_cadastral_marker(self, latitude: float, longitude: float, label: str):
        self._clear_cadastral_marker()
        self.cadastral_marker = self.field_area_map.set_marker(latitude, longitude, text=label)

    def _draw_cadastral_outline(self, points: list[tuple[float, float]], cadastral_number: str):
        self._clear_cadastral_outline()
        normalized_points = self._normalized_outline_points(points)
        if not normalized_points:
            return

        self.cadastral_points = list(normalized_points)
        if len(normalized_points) >= 2:
            self.cadastral_path = self.field_area_map.set_path(
                normalized_points + [normalized_points[0]] if len(normalized_points) >= 3 else normalized_points,
                color="#ef6c00",
                width=4,
            )
        if len(normalized_points) >= 3:
            self.cadastral_polygon = self.field_area_map.set_polygon(
                normalized_points,
                fill_color="#f6c28b",
                outline_color="#ef6c00",
                border_width=3,
                name=f"cadastre_{cadastral_number}",
            )

        use_numbers = len(normalized_points) <= 12
        for index, (latitude, longitude) in enumerate(normalized_points, start=1):
            marker = self.field_area_map.set_marker(
                latitude,
                longitude,
                text=str(index) if use_numbers else "",
            )
            self.cadastral_outline_markers.append(marker)

    def search_cadastral_number_on_map(self, query: str | None = None):
        if TkinterMapView is None or not hasattr(self, "field_area_map"):
            messagebox.showwarning("Увага", "Карта недоступна, поки не встановлено tkintermapview.")
            return

        search_query = (query or self.entry_cadastral_search.get()).strip()
        if not search_query:
            messagebox.showwarning("Увага", "Введіть кадастровий номер для пошуку ділянки.")
            return

        try:
            cache_key = search_query.casefold()
            result = self.cadastral_cache.get(cache_key)
            if result is None:
                result = _lookup_cadastral_location(search_query)
                if result is not None:
                    self.cadastral_cache[cache_key] = result
            if not result:
                raise ValueError("Кадастровий номер не знайдено")

            latitude = float(result["latitude"])
            longitude = float(result["longitude"])
            cadastral_number = str(result["cadastral_number"])
            address = str(result["address"])
            polygon_points = self.cadastral_polygon_cache.get(cache_key)
            if polygon_points is None:
                polygon_points = _lookup_cadastral_polygon(cadastral_number, latitude, longitude)
                if polygon_points:
                    self.cadastral_polygon_cache[cache_key] = polygon_points

            self.entry_cadastral_search.delete(0, tk.END)
            self.entry_cadastral_search.insert(0, cadastral_number)
            self._set_field_area_view(
                latitude,
                longitude,
                17,
                f"Кадастрову ділянку {cadastral_number} знайдено. {address}",
            )
            if self.measure_markers or self.measure_points or self.measure_path is not None or self.measure_polygon is not None:
                self.clear_field_area_points()
            self._clear_cadastral_marker()
            if polygon_points and len(polygon_points) >= 3:
                self._draw_cadastral_outline(polygon_points, cadastral_number)
                self._update_area_summary(
                    polygon_points,
                    f"Кадастрову ділянку {cadastral_number} знайдено. Площу і периметр пораховано за точками контуру. {address}",
                )
            else:
                self._clear_cadastral_outline()
                self._set_cadastral_marker(latitude, longitude, cadastral_number[-6:])
                self._update_area_summary([], f"Кадастрову ділянку {cadastral_number} знайдено лише за центром. Контур недоступний. {address}")
        except requests.HTTPError as exc:
            messagebox.showerror("Помилка", f"Сервіс кадастрового пошуку тимчасово недоступний:\n{exc}")
        except requests.RequestException as exc:
            messagebox.showerror("Помилка", f"Не вдалося звернутися до кадастрової карти:\n{exc}")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося знайти кадастровий номер:\n{exc}")

    def open_public_cadastral_map(self):
        url = "https://kadastrova-karta.com/"

        def _open():
            try:
                if os.name == "nt" and hasattr(os, "startfile"):
                    os.startfile(url)
                else:
                    webbrowser.open(url, new=2)
            except Exception as exc:
                messagebox.showerror("Помилка", f"Не вдалося відкрити кадастрову карту у браузері:\n{exc}")

        self.after(10, _open)

    def show_field_form_cadastral_on_map(self):
        cadastral_number = self.entry_field_cadastral.get().strip()
        if not cadastral_number:
            messagebox.showwarning("Увага", "Спочатку введіть кадастровий номер у формі поля.")
            return

        self.show_section("field_area")
        self.entry_cadastral_search.delete(0, tk.END)
        self.entry_cadastral_search.insert(0, cadastral_number)
        self.search_cadastral_number_on_map(cadastral_number)

    def open_selected_field_from_list(self, event=None):
        if event is not None:
            row_id = self.fields_tree.identify_row(event.y)
            if row_id:
                self.fields_tree.selection_set(row_id)
                self.fields_tree.focus(row_id)
            elif getattr(event, "keysym", "") != "Return":
                return

        self.show_selected_field_on_cadastral_map()

    def show_selected_field_on_cadastral_map(self):
        values = _selected_tree_values(self.fields_tree)
        if not values:
            messagebox.showwarning("Увага", "Оберіть поле у списку.")
            return

        cadastral_number = str(values[2]).strip()
        if not cadastral_number or cadastral_number.lower() in {"none", "-"}:
            messagebox.showwarning("Увага", "Для вибраного поля не вказано кадастровий номер.")
            return

        self.show_section("field_area")
        self.entry_cadastral_search.delete(0, tk.END)
        self.entry_cadastral_search.insert(0, cadastral_number)
        self.search_cadastral_number_on_map(cadastral_number)

    def center_field_area_map(self):
        if TkinterMapView is None or not hasattr(self, "field_area_map"):
            return

        self._clear_cadastral_marker()
        self._clear_cadastral_outline()
        self._set_field_area_view(49.0, 31.0, 6, "Карту повернуто до огляду України. Далі наблизьте потрібне поле.")
        if not self.measure_points:
            self._update_area_summary([], "Карту повернуто до огляду України. Далі наблизьте потрібне поле.")

    def go_to_field_area_coordinates(self):
        if TkinterMapView is None or not hasattr(self, "field_area_map"):
            messagebox.showwarning("Увага", "Карта недоступна, поки не встановлено tkintermapview.")
            return

        try:
            latitude = float(self.entry_map_lat.get().strip().replace(",", "."))
            longitude = float(self.entry_map_lon.get().strip().replace(",", "."))
            zoom = int(float(self.entry_map_zoom.get().strip().replace(",", ".")))
        except ValueError:
            messagebox.showerror("Помилка", "Перевірте широту, довготу та масштаб.")
            return

        self._clear_cadastral_marker()
        self._clear_cadastral_outline()
        self._set_field_area_view(latitude, longitude, zoom, f"Карта переміщена до координат {latitude:.5f}, {longitude:.5f}.")
        if not self.measure_points:
            self._update_area_summary([], f"Карта переміщена до координат {latitude:.5f}, {longitude:.5f}.")

    def add_field_area_point(self, coordinates_tuple):
        if TkinterMapView is None or not hasattr(self, "field_area_map"):
            return

        latitude, longitude = coordinates_tuple
        self.measure_points.append((float(latitude), float(longitude)))
        marker = self.field_area_map.set_marker(latitude, longitude, text=str(len(self.measure_points)))
        self.measure_markers.append(marker)
        self._refresh_field_area_overlay()

    def undo_field_area_point(self):
        if not self.measure_points:
            messagebox.showwarning("Увага", "Поки що немає точок для скасування.")
            return

        self.measure_points.pop()
        marker = self.measure_markers.pop()
        if marker is not None:
            marker.delete()
        self._refresh_field_area_overlay()

    def clear_field_area_points(self):
        for marker in self.measure_markers:
            if marker is not None:
                marker.delete()
        self.measure_markers.clear()
        self.measure_points.clear()
        if self.measure_path is not None:
            self.measure_path.delete()
            self.measure_path = None
        if self.measure_polygon is not None:
            self.measure_polygon.delete()
            self.measure_polygon = None
        self._refresh_field_area_overlay()

    def _refresh_field_area_overlay(self):
        if self.measure_path is not None:
            self.measure_path.delete()
            self.measure_path = None
        if self.measure_polygon is not None:
            self.measure_polygon.delete()
            self.measure_polygon = None

        if TkinterMapView is not None and hasattr(self, "field_area_map"):
            if len(self.measure_points) >= 2:
                self.measure_path = self.field_area_map.set_path(
                    self.measure_points,
                    color=self.colors["accent_alt"],
                    width=3,
                )
            if len(self.measure_points) >= 3:
                self.measure_polygon = self.field_area_map.set_polygon(
                    self.measure_points,
                    fill_color="#7ec8ad",
                    outline_color=self.colors["accent"],
                    border_width=3,
                    name="field_area_polygon",
                )

        self._update_area_summary(self.measure_points)

    def apply_measured_area_to_field(self):
        area_ha = _polygon_area_m2(self.active_area_points) / 10000
        if area_ha <= 0:
            messagebox.showwarning("Увага", "Спочатку побудуйте контур щонайменше з трьох точок.")
            return

        self.entry_field_area.delete(0, tk.END)
        self.entry_field_area.insert(0, f"{area_ha:.3f}")
        self.show_section("refs")
        self.measure_hint_var.set("Площу перенесено у форму додавання поля.")
        messagebox.showinfo("Успішно", f"Площу {area_ha:.3f} га підставлено у картку поля.")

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
            self._refresh_after_db_change()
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
            self._refresh_after_db_change()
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
            self._refresh_after_db_change()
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
            self._refresh_after_db_change()
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити поле:\n{exc}")

    # ------------------------------------------------------------------
    # Tab 2. Crops and fertilizers
    # ------------------------------------------------------------------
    def _build_crops_fertilizers_tab(self):
        intro = self._create_card(self.tab_dirs)
        self._add_card_header(
            intro,
            "Культури, добрива і препарати",
            "Тут формується довідник культур, добрив і препаратів, який потім використовується в нормах внесення, обприскуванні та фінансових розрахунках.",
        )
        intro.pack(fill="x", pady=(0, 12))

        top = ttk.Frame(self.tab_dirs, style="App.TFrame")
        top.pack(fill="x")
        top.columnconfigure(0, weight=1)
        top.columnconfigure(1, weight=1)
        top.columnconfigure(2, weight=1)
        top.rowconfigure(0, weight=1)

        crop_box = self._create_card(top)
        self._add_card_header(crop_box, "Додати культуру", "Базова врожайність, винос елементів та ціна реалізації.")
        crop_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        crop_box.columnconfigure(1, weight=1)
        crop_box.rowconfigure(8, weight=1)
        self.entry_crop_name = self._create_labeled_entry(crop_box, 2, "Назва")
        self.entry_crop_yield = self._create_labeled_entry(crop_box, 3, "Очікувана врожайність, ц/га", default="0")
        self.entry_crop_n = self._create_labeled_entry(crop_box, 4, "Винос N, кг/ц", default="0")
        self.entry_crop_p = self._create_labeled_entry(crop_box, 5, "Винос P, кг/ц", default="0")
        self.entry_crop_k = self._create_labeled_entry(crop_box, 6, "Винос K, кг/ц", default="0")
        self.entry_crop_price = self._create_labeled_entry(crop_box, 7, "Ціна за ц, грн", default="0")
        ttk.Button(crop_box, text="Додати культуру", style="Modern.TButton", command=self.add_crop).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        fert_box = self._create_card(top)
        self._add_card_header(fert_box, "Додати добриво", "Склад NPK та ціна на 1 кг для подальших розрахунків.")
        fert_box.grid(row=0, column=1, sticky="nsew", padx=8)
        fert_box.columnconfigure(1, weight=1)
        fert_box.rowconfigure(8, weight=1)
        self.entry_fert_name = self._create_labeled_entry(fert_box, 2, "Назва")
        self.entry_fert_n = self._create_labeled_entry(fert_box, 3, "N, %", default="0")
        self.entry_fert_p = self._create_labeled_entry(fert_box, 4, "P, %", default="0")
        self.entry_fert_k = self._create_labeled_entry(fert_box, 5, "K, %", default="0")
        self.entry_fert_price = self._create_labeled_entry(fert_box, 6, "Ціна за кг, грн", default="0")
        ttk.Button(fert_box, text="Додати добриво", style="Modern.TButton", command=self.add_fertilizer).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        chemical_box = self._create_card(top)
        self._add_card_header(chemical_box, "Додати препарат", "Довідник препаратів для модуля обприскування.")
        chemical_box.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        chemical_box.columnconfigure(1, weight=1)
        chemical_box.rowconfigure(8, weight=1)
        self.entry_chemical_name = self._create_labeled_entry(chemical_box, 2, "Назва")
        self.entry_chemical_min = self._create_labeled_entry(chemical_box, 3, "Норма мін, л/га")
        self.entry_chemical_max = self._create_labeled_entry(chemical_box, 4, "Норма макс, л/га")
        ttk.Button(chemical_box, text="Додати препарат", style="Modern.TButton", command=self.add_chemical).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        bottom = ttk.Frame(self.tab_dirs, style="App.TFrame")
        bottom.pack(fill="both", expand=True, pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, weight=1)
        bottom.columnconfigure(2, weight=1)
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
        ttk.Button(crop_tree_box, text="Видалити вибрану культуру", style="Danger.TButton", command=self.delete_selected_crop).grid(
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
        ttk.Button(fert_tree_box, text="Видалити вибране добриво",style="Danger.TButton", command=self.delete_selected_fertilizer).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

        chemical_tree_box = self._create_card(bottom)
        self._add_card_header(chemical_tree_box, "Список препаратів")
        chemical_tree_box.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        chemical_tree_box.rowconfigure(1, weight=1)
        chemical_tree_box.columnconfigure(0, weight=1)
        frame, self.chemicals_tree = self._create_tree(
            chemical_tree_box,
            [
                ("chemical_id", "ID", 60),
                ("name", "Назва", 180),
                ("rate_min", "Мін, л/га", 100),
                ("rate_max", "Макс, л/га", 100),
            ],
        )
        frame.grid(row=1, column=0, sticky="nsew")
        ttk.Button(chemical_tree_box, text="Видалити вибраний препарат",style="Danger.TButton", command=self.delete_selected_chemical).grid(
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
            self._refresh_after_db_change()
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
            self._refresh_after_db_change()
            messagebox.showinfo("Успішно", "Добриво додано")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати добриво:\n{exc}")

    def add_chemical(self):
        try:
            name = self.entry_chemical_name.get().strip()
            rate_min = float(self.entry_chemical_min.get().strip())
            rate_max = float(self.entry_chemical_max.get().strip())
            if not name:
                raise ValueError("Вкажіть назву препарату")
            додати_препарат(name, rate_min, rate_max)
            for entry in (self.entry_chemical_name, self.entry_chemical_min, self.entry_chemical_max):
                entry.delete(0, tk.END)
            self._refresh_after_db_change()
            messagebox.showinfo("Успішно", "Препарат додано")
            return
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося додати препарат:\n{exc}")
            return
        """
        try:
            name = self.entry_chemical_name.get().strip()
            rate_min = float(self.entry_chemical_min.get().strip())
            rate_max = float(self.entry_chemical_max.get().strip())
            if not name:
                raise ValueError("Р’РєР°Р¶С–С‚СЊ РЅР°Р·РІСѓ РїСЂРµРїР°СЂР°С‚Сѓ")
            РґРѕРґР°С‚Рё_РїСЂРµРїР°СЂР°С‚(name, rate_min, rate_max)
            for entry in (self.entry_chemical_name, self.entry_chemical_min, self.entry_chemical_max):
                entry.delete(0, tk.END)
            self._refresh_after_db_change()
            messagebox.showinfo("РЈСЃРїС–С€РЅРѕ", "РџСЂРµРїР°СЂР°С‚ РґРѕРґР°РЅРѕ")
        except Exception as exc:
            messagebox.showerror("РџРѕРјРёР»РєР°", f"РќРµ РІРґР°Р»РѕСЃСЏ РґРѕРґР°С‚Рё РїСЂРµРїР°СЂР°С‚:\n{exc}")

        """

    def delete_selected_crop(self):
        value = self._selected_first_value(self.crops_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть культуру")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибрану культуру?"):
            return
        try:
            видалити_культуру(int(value))
            self._refresh_after_db_change()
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
            self._refresh_after_db_change()
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити добриво:\n{exc}")

    def delete_selected_chemical(self):
        value = self._selected_first_value(self.chemicals_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть препарат")
            return
        chemical_name = self.chemicals_tree.item(self.chemicals_tree.selection()[0])["values"][1]
        if not messagebox.askyesno("Підтвердження", "Видалити вибраний препарат?"):
            return
        try:
            видалити_препарат(chemical_name)
            self._refresh_after_db_change()
            return
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити препарат:\n{exc}")
            return
        """
        value = self._selected_first_value(self.chemicals_tree)
        if value is None:
            messagebox.showwarning("РЈРІР°РіР°", "РћР±РµСЂС–С‚СЊ РїСЂРµРїР°СЂР°С‚")
            return
        chemical_name = self.chemicals_tree.item(self.chemicals_tree.selection()[0])["values"][1]
        if not messagebox.askyesno("РџС–РґС‚РІРµСЂРґР¶РµРЅРЅСЏ", "Р’РёРґР°Р»РёС‚Рё РІРёР±СЂР°РЅРёР№ РїСЂРµРїР°СЂР°С‚?"):
            return
        try:
            РІРёРґР°Р»РёС‚Рё_РїСЂРµРїР°СЂР°С‚(chemical_name)
            self._refresh_after_db_change()
        except Exception as exc:
            messagebox.showerror("РџРѕРјРёР»РєР°", f"РќРµ РІРґР°Р»РѕСЃСЏ РІРёРґР°Р»РёС‚Рё РїСЂРµРїР°СЂР°С‚:\n{exc}")

        """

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
                ("calc_id", "ID", 60),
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
        ttk.Button(history_box, text="Видалити вибраний розрахунок", style="Danger.TButton", command=self.delete_selected_norm).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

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
            self._notify_host_data_changed()
            messagebox.showinfo("Успішно", "Розрахунок норми внесення збережено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося виконати розрахунок:\n{exc}")

    def delete_selected_norm(self):
        value = self._selected_first_value(self.norms_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть розрахунок норми")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибраний розрахунок норми?"):
            return
        try:
            видалити_розрахунок_норми(int(value))
            self.refresh_histories()
            self._notify_host_data_changed()
            messagebox.showinfo("Успішно", "Розрахунок норми видалено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити розрахунок норми:\n{exc}")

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
                ("forecast_id", "ID", 60),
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
        ttk.Button(history_box, text="Видалити вибраний прогноз", style="Danger.TButton", command=self.delete_selected_forecast).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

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
            self._notify_host_data_changed()
            messagebox.showinfo("Успішно", "Прогноз урожайності збережено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося виконати прогноз:\n{exc}")

    def delete_selected_forecast(self):
        value = self._selected_first_value(self.forecasts_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть прогноз")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибраний прогноз? Пов'язані фінансові розрахунки теж буде видалено."):
            return
        try:
            видалити_прогноз_за_id(int(value))
            self.refresh_histories()
            self.refresh_finance_sources()
            self._notify_host_data_changed()
            messagebox.showinfo("Успішно", "Прогноз видалено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити прогноз:\n{exc}")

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
                ("fin_id", "ID", 60),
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
        ttk.Button(history_box, text="Видалити вибраний фінансовий розрахунок", style="Danger.TButton", command=self.delete_selected_finance).grid(
            row=2, column=0, sticky="ew", pady=(8, 0)
        )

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
            self._notify_host_data_changed()
            messagebox.showinfo("Успішно", "Фінансовий розрахунок збережено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося виконати фінансовий розрахунок:\n{exc}")

    def delete_selected_finance(self):
        value = self._selected_first_value(self.financials_tree)
        if value is None:
            messagebox.showwarning("Увага", "Оберіть фінансовий розрахунок")
            return
        if not messagebox.askyesno("Підтвердження", "Видалити вибраний фінансовий розрахунок?"):
            return
        try:
            видалити_фінансовий_розрахунок(int(value))
            self.refresh_histories()
            self._notify_host_data_changed()
            messagebox.showinfo("Успішно", "Фінансовий розрахунок видалено")
        except Exception as exc:
            messagebox.showerror("Помилка", f"Не вдалося видалити фінансовий розрахунок:\n{exc}")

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
        chemicals = отримати_препарати()
        """
        if not self.combo_field_farm.get() and self.combo_field_farm["values"]:
            self.combo_field_farm.set("Без господарства")

        chemicals = РѕС‚СЂРёРјР°С‚Рё_РїСЂРµРїР°СЂР°С‚Рё()

        """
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
        self._set_tree_rows(
            self.chemicals_tree,
            [
                (
                    chemical_id,
                    name,
                    f"{_safe_float(rate_min):.3f}",
                    f"{_safe_float(rate_max):.3f}",
                )
                for chemical_id, name, rate_min, rate_max in chemicals
            ],
        )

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
                    row.get("calc_id") or "-",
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
                    row.get("forecast_id") or "-",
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
                    row.get("fin_id") or "-",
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


class AgroCalcApp:
    def __init__(self):
        self._init_db()
        self.root = tk.Tk()
        self.root.title("AgroCalc")
        self.theme_name = "light"
        self.current_screen = "dashboard"
        self._resize_after_id = None
        self._load_theme_palette(self.theme_name)
        self._configure_window()
        self.root.configure(bg="#112634")

        self.style = ttk.Style(self.root)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self._configure_styles()
        self.db_config = load_db_config()
        self.current_user = None
        self._build_auth_backdrop()
        if not self._ensure_authenticated_session():
            self.root.destroy()
            raise SystemExit
        self._clear_auth_backdrop()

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
            "agro_field_area": "field_area",
            "agro_dirs": "dirs",
            "agro_norms": "norms",
            "agro_forecast": "forecast",
            "agro_finance": "finance",
        }
        self.user_status_var = tk.StringVar(value=self._build_user_status())
        self.db_status_var = tk.StringVar(value=self._build_db_status())

        self._build_ui()
        self._bind_events()
        self.refresh_reference_data()
        self.show_screen("dashboard")

    def _build_auth_backdrop(self):
        self.auth_backdrop = tk.Frame(self.root, bg="#112634")
        self.auth_backdrop.place(relx=0, rely=0, relwidth=1, relheight=1)

        canvas = tk.Canvas(self.auth_backdrop, bg="#112634", highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        width = self.root.winfo_width() or 1600
        height = self.root.winfo_height() or 900
        canvas.create_oval(-180, -120, 420, 420, fill="#1e4d68", outline="")
        canvas.create_oval(width - 520, -160, width + 120, 320, fill="#183d53", outline="")
        canvas.create_oval(width - 420, height - 260, width + 80, height + 120, fill="#1f6b55", outline="")

    def _clear_auth_backdrop(self):
        backdrop = getattr(self, "auth_backdrop", None)
        if backdrop is not None and _widget_exists(backdrop):
            backdrop.destroy()
        self.root.configure(bg=self.colors["bg"])

    def _ensure_authenticated_session(self) -> bool:
        try:
            if count_users() == 0 and not self._run_first_user_setup():
                return False
        except Exception as exc:
            messagebox.showerror(
                "Помилка авторизації",
                f"Не вдалося підготувати користувачів у базі даних.\n\n{exc}",
                parent=self.root,
            )
            return False

        while True:
            credentials = CredentialsDialog(
                self.root,
                colors=self.colors,
                title="Вхід до AgroCalc",
                subtitle="Увійдіть, щоб працювати зі спільною онлайн-базою AgroCalc.",
                submit_text="Увійти",
            ).show()
            if credentials is None:
                return False

            try:
                user = authenticate_user(credentials["username"], credentials["password"])
            except Exception as exc:
                messagebox.showerror(
                    "Помилка входу",
                    f"Не вдалося перевірити логін і пароль у базі даних.\n\n{exc}",
                    parent=self.root,
                )
                return False

            if user:
                self.current_user = user
                return True

            messagebox.showerror(
                "Помилка входу",
                "Невірний логін або пароль.",
                parent=self.root,
            )

    def _run_first_user_setup(self) -> bool:
        while True:
            credentials = CredentialsDialog(
                self.root,
                colors=self.colors,
                title="Створення першого адміністратора",
                subtitle="У базі ще немає користувачів. Створіть першого адміністратора для запуску системи.",
                submit_text="Створити",
                include_full_name=True,
                include_confirm_password=True,
            ).show()
            if credentials is None:
                return False

            try:
                create_user(
                    credentials["username"],
                    credentials["password"],
                    full_name=credentials["full_name"],
                    is_active=True,
                    role="manager",
                )
            except Exception as exc:
                messagebox.showerror(
                    "Помилка створення користувача",
                    f"Не вдалося створити першого адміністратора.\n\n{exc}",
                    parent=self.root,
                )
                continue

            messagebox.showinfo(
                "Готово",
                "Першого адміністратора створено. Тепер увійдіть під цими даними.",
                parent=self.root,
            )
            return True

    def _build_user_status(self) -> str:
        if not self.current_user:
            return "Користувач: не авторизовано"
        full_name = (self.current_user.get("full_name") or "").strip()
        username = self.current_user.get("username") or "-"
        role_label = _role_label(self.current_user.get("role"))
        if full_name:
            return f"Користувач: {full_name} ({username}) | Роль: {role_label}"
        return f"Користувач: {username} | Роль: {role_label}"

    def _build_db_status(self) -> str:
        host = self.db_config.get("host", "-")
        database_name = self.db_config.get("database", "-")
        if self.db_config.get("ssl_ca"):
            transport = "TLS увімкнено"
        elif self.db_config.get("ssl_disabled"):
            transport = "TLS вимкнено"
        else:
            transport = "TLS не задано"
        return f"MySQL: {host} / {database_name} / {transport}"

    def _current_role(self) -> str:
        role = (self.current_user or {}).get("role") or "worker"
        return role if role in ROLE_SCREEN_ACCESS else "worker"

    def _allowed_screens(self) -> set[str]:
        return ROLE_SCREEN_ACCESS[self._current_role()]

    def _can_access_screen(self, screen_name: str) -> bool:
        return screen_name in self._allowed_screens()

    def _first_allowed_screen(self) -> str:
        for screen_name in (
            "dashboard",
            "agro_refs",
            "agro_field_area",
            "calculator",
            "agro_dirs",
            "agro_norms",
            "agro_forecast",
            "agro_finance",
            "history",
            "settings",
        ):
            if self._can_access_screen(screen_name):
                return screen_name
        return "settings"

    def _load_theme_palette(self, theme_name: str):
        self.theme_name = theme_name if theme_name in THEME_PRESETS else "light"
        self.colors = _theme_colors(self.theme_name, "app")
        self.agro_colors = _theme_colors(self.theme_name, "agro")

    def _configure_window(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        target_width = min(max(int(screen_width * 0.9), 1100), 1720)
        target_height = min(max(int(screen_height * 0.9), 720), 1040)
        min_width = min(target_width, max(980, int(screen_width * 0.68)))
        min_height = min(target_height, max(680, int(screen_height * 0.68)))
        offset_x = max((screen_width - target_width) // 2, 0)
        offset_y = max((screen_height - target_height) // 2, 0)

        self.root.geometry(f"{target_width}x{target_height}+{offset_x}+{offset_y}")
        self.root.minsize(min_width, min_height)

    def _configure_styles(self):
        self.style.configure(
            "TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 10),
            background=self.colors["button_bg"],
            foreground=self.colors["text"],
            borderwidth=0,
            focusthickness=0,
            focuscolor=self.colors["accent2"],
        )
        self.style.map(
            "TButton",
            background=[("active", self.colors["button_hover"]), ("pressed", self.colors["button_pressed"])],
            foreground=[("disabled", self.colors["button_disabled_text"])],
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
            background=[
                ("active", self.colors["primary_hover"]),
                ("pressed", self.colors["primary_pressed"]),
                ("disabled", self.colors["primary_disabled"]),
            ],
            foreground=[("disabled", self.colors["primary_disabled_text"])],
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
            background=[
                ("active", self.colors["secondary_hover"]),
                ("pressed", self.colors["secondary_pressed"]),
                ("disabled", self.colors["secondary_disabled"]),
            ],
            foreground=[("disabled", self.colors["secondary_disabled_text"])],
        )
        self.style.configure(
            "Danger.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 10),
            background=self.colors["danger"],
            foreground="white",
            borderwidth=0,
            focusthickness=0,
            focuscolor=self.colors["danger"],
        )
        self.style.map(
            "Danger.TButton",
            background=[
                ("active", self.colors["danger_hover"]),
                ("pressed", self.colors["danger_pressed"]),
                ("disabled", self.colors["danger_disabled"]),
            ],
            foreground=[("disabled", self.colors["danger_disabled_text"])],
        )
        self.style.configure(
            "Treeview",
            rowheight=32,
            font=("Segoe UI", 10),
            background=self.colors["panel"],
            fieldbackground=self.colors["panel"],
            foreground=self.colors["text"],
        )
        self.style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background=self.colors["panel2"],
            foreground=self.colors["text"],
        )
        self.style.configure("TCombobox", padding=6)

    def _init_db(self):
        try:
            init_database()
        except Exception as exc:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Помилка підключення до БД", f"Не вдалося ініціалізувати базу даних.\n\n{exc}")
            raise

    def _build_ui(self):
        self.root.configure(bg=self.colors["bg"])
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
        self.header.columnconfigure(0, weight=1)
        title_box = tk.Frame(self.header, bg=self.colors["bg"])
        title_box.grid(row=0, column=0, sticky="w")
        tk.Label(title_box, text="AgroCalc", bg=self.colors["bg"], fg=self.colors["text"], font=("Segoe UI", 28, "bold")).pack(anchor="w")
        tk.Label(
            title_box,
            text="Зрозуміле головне меню для розрахунків, історії, довідників і агро-модулів.",
            bg=self.colors["bg"],
            fg=self.colors["muted"],
            font=("Segoe UI", 11),
        ).pack(anchor="w", pady=(6, 0))

        status_box = tk.Frame(
            self.header,
            bg=self.colors["panel"],
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=self.colors["border"],
            padx=16,
            pady=12,
        )
        status_box.grid(row=0, column=1, sticky="e")
        tk.Label(status_box, textvariable=self.user_status_var, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 10, "bold")).pack(anchor="e")
        tk.Label(status_box, textvariable=self.db_status_var, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 9)).pack(anchor="e", pady=(6, 0))

        self.content = tk.Frame(self.main, bg=self.colors["bg"], padx=24, pady=0)
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_dashboard()
        self._build_calculator()
        self._build_history()
        self._build_agro_modules()
        self._build_settings()
        self._apply_responsive_layout(self.root.winfo_width() or self.root.winfo_screenwidth())

    def _build_sidebar(self):
        top = tk.Frame(self.sidebar, bg=self.colors["side"])
        top.pack(fill="x", padx=20, pady=(24, 28))
        tk.Label(top, text="Головне меню", bg=self.colors["side"], fg="white", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(
            top,
            text="Оберіть, з чим працювати",
            bg=self.colors["side"],
            fg=self.colors["side_hint"],
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(6, 0))

        self.nav_buttons = {}
        nav_items = [
            ("dashboard", "Головна"),
            ("agro_refs", "Господарства і поля"),
            ("agro_field_area", "Площа поля"),
            ("calculator", "Розрахунок витрати"),
            ("agro_dirs", "Культури і добрива"),
            ("agro_norms", "Норми добрив"),
            ("agro_forecast", "Прогноз урожайності"),
            ("agro_finance", "Фінансові показники"),
            ("history", "Історія"),
        ]
        for key, text in nav_items:
            if not self._can_access_screen(key):
                continue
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
        self.settings_button = self._side_action(bottom, "Налаштування", self.colors["accent2"], lambda: self.show_screen("settings"))
        self.settings_button.pack(fill="x", pady=4)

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

    def _metric_card(self, parent, title, value_var, note_var, accent, row, column):
        card = self._panel(parent)
        if column == 0:
            padx = (0, 8)
        elif column == 3:
            padx = (8, 0)
        else:
            padx = 8
        card.grid(row=row, column=column, sticky="nsew", padx=padx, pady=(0, 16))
        title_options = {"textvariable": title} if isinstance(title, tk.StringVar) else {"text": title}
        tk.Label(card, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10, "bold"), **title_options).pack(anchor="w")
        tk.Label(card, textvariable=value_var, bg=self.colors["panel"], fg=accent, font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(14, 8))
        tk.Label(card, textvariable=note_var, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 10), justify="left", wraplength=220).pack(anchor="w")
        return card

    def _draw_empty_chart(self, canvas, title):
        width = int(canvas["width"])
        height = int(canvas["height"])
        canvas.delete("all")
        canvas.create_text(width / 2, height / 2 - 10, text=title, fill=self.colors["text"], font=("Segoe UI", 14, "bold"))
        canvas.create_text(
            width / 2,
            height / 2 + 16,
            text="Дані з'являться після збереження записів у відповідному модулі.",
            fill=self.colors["muted"],
            font=("Segoe UI", 10),
        )

    def _draw_dashboard_area_chart(self, fields):
        canvas = self.dashboard_area_canvas
        canvas.delete("all")
        if not fields:
            self._draw_empty_chart(canvas, "Поки що немає полів для аналізу")
            return

        top_fields = sorted(fields, key=lambda row: _safe_float(row.get("area_ha")), reverse=True)[:5]
        width = int(canvas["width"])
        height = int(canvas["height"])
        margin_left = 48
        margin_right = 22
        margin_top = 24
        margin_bottom = 58
        plot_width = width - margin_left - margin_right
        plot_height = height - margin_top - margin_bottom
        max_value = max(_safe_float(row.get("area_ha")) for row in top_fields) or 1.0
        bar_width = max(42, int(plot_width / max(len(top_fields) * 1.7, 1)))
        gap = (plot_width - bar_width * len(top_fields)) / max(len(top_fields) + 1, 1)

        canvas.create_line(margin_left, height - margin_bottom, width - margin_right, height - margin_bottom, fill=self.colors["border"], width=2)
        for step in range(1, 5):
            y = margin_top + plot_height * step / 4
            canvas.create_line(margin_left, y, width - margin_right, y, fill=self.colors["chart_grid"])

        for index, row in enumerate(top_fields):
            value = _safe_float(row.get("area_ha"))
            x0 = margin_left + gap + index * (bar_width + gap)
            x1 = x0 + bar_width
            y1 = height - margin_bottom
            bar_height = (value / max_value) * plot_height
            y0 = y1 - bar_height
            canvas.create_rectangle(x0, y0, x1, y1, fill=self.colors["accent2"], outline="")
            canvas.create_text((x0 + x1) / 2, y0 - 12, text=f"{value:.1f}", fill=self.colors["text"], font=("Segoe UI", 9, "bold"))
            canvas.create_text((x0 + x1) / 2, y1 + 18, text=(row.get("name") or "Поле")[:16], fill=self.colors["muted"], font=("Segoe UI", 9))

    def _draw_dashboard_finance_chart(self, financials):
        canvas = self.dashboard_mix_canvas
        canvas.delete("all")
        if not financials:
            self._draw_empty_chart(canvas, "Ще немає фінансових розрахунків")
            return

        metrics = [
            ("Витрати", sum(_safe_float(row.get("cost_per_ha")) for row in financials) / len(financials), self.colors["accent_warm"]),
            ("Дохід", sum(_safe_float(row.get("revenue_per_ha")) for row in financials) / len(financials), self.colors["accent"]),
            ("Прибуток", sum(_safe_float(row.get("profit_per_ha")) for row in financials) / len(financials), self.colors["accent2"]),
        ]
        width = int(canvas["width"])
        height = int(canvas["height"])
        margin_left = 58
        margin_right = 28
        margin_top = 22
        margin_bottom = 46
        plot_width = width - margin_left - margin_right
        plot_height = height - margin_top - margin_bottom
        max_value = max(value for _, value, _ in metrics) or 1.0
        bar_width = max(54, int(plot_width / 5))
        gap = (plot_width - bar_width * len(metrics)) / max(len(metrics) + 1, 1)

        canvas.create_line(margin_left, height - margin_bottom, width - margin_right, height - margin_bottom, fill=self.colors["border"], width=2)
        for step in range(5):
            label_value = max_value * (4 - step) / 4
            y = margin_top + plot_height * step / 4
            canvas.create_text(margin_left - 10, y, text=f"{label_value:.0f}", fill=self.colors["muted"], font=("Segoe UI", 8), anchor="e")
            canvas.create_line(margin_left, y, width - margin_right, y, fill=self.colors["chart_grid"])

        for index, (label, value, color) in enumerate(metrics):
            x0 = margin_left + gap + index * (bar_width + gap)
            x1 = x0 + bar_width
            y1 = height - margin_bottom
            bar_height = (value / max_value) * plot_height
            y0 = y1 - bar_height
            canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
            canvas.create_text((x0 + x1) / 2, y0 - 12, text=f"{value:.0f}", fill=self.colors["text"], font=("Segoe UI", 9, "bold"))
            canvas.create_text((x0 + x1) / 2, y1 + 18, text=label, fill=self.colors["muted"], font=("Segoe UI", 9))

    def _draw_dashboard_activity_chart(self, history_rows, norm_rows, forecasts, financials, include_finance: bool = True):
        canvas = self.dashboard_mix_canvas
        canvas.delete("all")
        items = [
            ("Обприскування", len(history_rows), self.colors["accent2"]),
            ("Норми", len(norm_rows), self.colors["accent"]),
            ("Прогнози", len(forecasts), self.colors["accent_warm"]),
        ]
        if include_finance:
            items.append(("Фінанси", len(financials), self.colors["danger"]))
        if not any(value for _, value, _ in items):
            self._draw_empty_chart(canvas, "Поки що немає збережених записів")
            return

        width = int(canvas["width"])
        bar_left = 150
        bar_right = width - 60
        bar_width = bar_right - bar_left
        max_value = max(value for _, value, _ in items) or 1
        top = 36
        gap = 46

        for index, (label, value, color) in enumerate(items):
            y = top + index * gap
            canvas.create_text(24, y + 10, text=label, fill=self.colors["text"], font=("Segoe UI", 10, "bold"), anchor="w")
            canvas.create_rectangle(bar_left, y, bar_right, y + 18, fill=self.colors["chart_track"], outline="")
            fill_width = bar_width * value / max_value if max_value else 0
            canvas.create_rectangle(bar_left, y, bar_left + fill_width, y + 18, fill=color, outline="")
            canvas.create_text(bar_right + 8, y + 9, text=str(value), fill=self.colors["muted"], font=("Segoe UI", 10, "bold"), anchor="w")

    def _draw_dashboard_donut(self, completed, total, center_label: str = "готово", footer_text: str | None = None):
        if not hasattr(self, "dashboard_donut_canvas"):
            return

        canvas = self.dashboard_donut_canvas
        canvas.delete("all")
        width = int(canvas["width"])
        height = int(canvas["height"])
        center_x = width / 2
        center_y = height / 2 - 8
        radius = 74
        percent = (completed / total * 100) if total else 0.0

        canvas.create_oval(
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius,
            outline=self.colors["chart_ring"],
            width=18,
        )
        if percent > 0:
            canvas.create_arc(
                center_x - radius,
                center_y - radius,
                center_x + radius,
                center_y + radius,
                start=90,
                extent=-(360 * percent / 100),
                style="arc",
                outline=self.colors["accent"],
                width=18,
            )

        canvas.create_text(center_x, center_y - 8, text=f"{percent:.0f}%", fill=self.colors["text"], font=("Segoe UI", 24, "bold"))
        canvas.create_text(center_x, center_y + 18, text=center_label, fill=self.colors["muted"], font=("Segoe UI", 10, "bold"))
        canvas.create_text(
            center_x,
            height - 18,
            text=footer_text or (f"{completed} з {total} прогнозів мають фінансовий розрахунок" if total else "Ще немає прогнозів для розрахунку"),
            fill=self.colors["muted"],
            font=("Segoe UI", 9),
        )

    def _render_dashboard_calendar(self):
        if not hasattr(self, "dashboard_calendar_grid"):
            return

        now = datetime.now()
        weekday_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]
        month_names = [
            "січень", "лютий", "березень", "квітень", "травень", "червень",
            "липень", "серпень", "вересень", "жовтень", "листопад", "грудень",
        ]
        self.dashboard_clock_title_var.set(f"{month_names[now.month - 1].capitalize()} {now.year}")

        for widget in self.dashboard_calendar_grid.winfo_children():
            widget.destroy()

        for column, day_name in enumerate(weekday_names):
            tk.Label(
                self.dashboard_calendar_grid,
                text=day_name,
                bg=self.colors["panel"],
                fg=self.colors["muted"],
                font=("Segoe UI", 10, "bold"),
                width=4,
            ).grid(row=0, column=column, padx=2, pady=(0, 8))

        month_matrix = calendar.Calendar(firstweekday=0).monthdayscalendar(now.year, now.month)
        for row_index, week in enumerate(month_matrix, start=1):
            for column, day in enumerate(week):
                is_today = day == now.day
                bg = self.colors["calendar_today_bg"] if is_today else self.colors["panel2"]
                fg = self.colors["accent"] if is_today else self.colors["text"]
                text = str(day) if day else ""
                tk.Label(
                    self.dashboard_calendar_grid,
                    text=text,
                    bg=bg,
                    fg=fg,
                    font=("Segoe UI", 10, "bold" if is_today else "normal"),
                    width=4,
                    pady=6,
                ).grid(row=row_index, column=column, padx=2, pady=2, sticky="nsew")

    def _update_dashboard_clock(self):
        if not hasattr(self, "dashboard_time_var"):
            return

        now = datetime.now()
        weekday_names = [
            "понеділок", "вівторок", "середа", "четвер", "п'ятниця", "субота", "неділя",
        ]
        self.dashboard_time_var.set(now.strftime("%H:%M:%S"))
        self.dashboard_date_var.set(f"{weekday_names[now.weekday()]}, {now.strftime('%d.%m.%Y')}")
        self._render_dashboard_calendar()
        self.root.after(1000, self._update_dashboard_clock)

    def refresh_dashboard(self):
        if not hasattr(self, "dashboard"):
            return
        try:
            farms = отримати_господарства()
            fields = отримати_агро_поля()
            forecasts = отримати_прогнози_розширені()
            financials = отримати_фінансові_розрахунки()
            history_rows = отримати_історію()
            norm_rows = отримати_історію_норм()
        except Exception as exc:
            if hasattr(self, "dashboard_status_var"):
                self.dashboard_status_var.set(f"Не вдалося завантажити статистику: {exc}")
            return

        can_view_finances = self._can_access_screen("agro_finance")
        if not can_view_finances:
            financials = []
        visible_norm_rows = norm_rows if self._can_access_screen("agro_norms") else []
        visible_forecasts = forecasts if self._can_access_screen("agro_forecast") else []

        total_area = sum(_safe_float(row.get("area_ha")) for row in fields)
        avg_yield = sum(_safe_float(row.get("yield_predicted")) for row in forecasts) / len(forecasts) if forecasts else 0.0
        avg_roi = sum(_safe_float(row.get("roi_percent")) for row in financials) / len(financials) if financials else 0.0
        total_profit = sum(_safe_float(row.get("profit_per_ha")) * _safe_float(row.get("area_ha")) for row in financials)
        finance_coverage = len({row.get("forecast_id") for row in financials if row.get("forecast_id") is not None})

        self.dashboard_metric_values["farms"].set(str(len(farms)))
        self.dashboard_metric_notes["farms"].set(f"Зареєстровано полів: {len(fields)}")
        self.dashboard_metric_values["fields"].set(str(len(fields)))
        self.dashboard_metric_notes["fields"].set(f"Сумарна площа: {total_area:.1f} га")
        self.dashboard_metric_values["forecast"].set(str(len(forecasts)))
        self.dashboard_metric_notes["forecast"].set(
            f"Середній прогноз: {avg_yield:.1f} ц/га" if forecasts else "Додайте прогноз, щоб побачити динаміку урожайності"
        )
        if can_view_finances:
            self.dashboard_metric_titles["forecast"].set("Прогнози")
            self.dashboard_metric_titles["roi"].set("Середній ROI")
            self.dashboard_metric_values["roi"].set(f"{avg_roi:.1f}%")
            self.dashboard_metric_notes["roi"].set(
                f"Потенційний прибуток: {total_profit:,.0f} грн".replace(",", " ") if financials else "Фінансові розрахунки ще не збережені"
            )
        else:
            self.dashboard_metric_titles["forecast"].set("Обробки")
            self.dashboard_metric_titles["roi"].set("Записи історії")
            self.dashboard_metric_values["forecast"].set(str(len(history_rows)))
            self.dashboard_metric_notes["forecast"].set("Збережені робочі обробки")
            self.dashboard_metric_values["roi"].set(str(len(history_rows)))
            self.dashboard_metric_notes["roi"].set("Збережених робочих записів")

        self._draw_dashboard_area_chart(fields)
        if can_view_finances and financials:
            self.dashboard_mix_title_var.set("Середні фінансові показники на гектар")
            self.dashboard_mix_note_var.set("Порівняння середніх витрат, доходу та прибутку зі збережених фінрозрахунків")
            self._draw_dashboard_finance_chart(financials)
        else:
            self.dashboard_mix_title_var.set("Активність по модулях")
            self.dashboard_mix_note_var.set("Кількість збережених записів у доступних робочих розділах")
            self._draw_dashboard_activity_chart(history_rows, visible_norm_rows, visible_forecasts, financials, include_finance=can_view_finances)

        insights = []
        if fields:
            largest_field = max(fields, key=lambda row: _safe_float(row.get("area_ha")))
            insights.append(f"Найбільше поле: {largest_field.get('name') or 'Без назви'} ({_safe_float(largest_field.get('area_ha')):.1f} га)")
        if can_view_finances and financials:
            best_finance = max(financials, key=lambda row: _safe_float(row.get("roi_percent")))
            insights.append(f"Найкращий ROI: {_safe_float(best_finance.get('roi_percent')):.1f}% для {best_finance.get('crop_name') or 'культури'}")
        elif visible_forecasts:
            best_forecast = max(visible_forecasts, key=lambda row: _safe_float(row.get("yield_predicted")))
            insights.append(
                f"Найвищий прогноз: {_safe_float(best_forecast.get('yield_predicted')):.1f} ц/га на полі {best_forecast.get('field_name') or 'без назви'}"
            )
        if not insights:
            insights.append("Почніть з додавання полів або робочих записів, і тут з'явиться короткий зріз господарства.")
        self.dashboard_status_var.set("  •  ".join(insights))
        if can_view_finances:
            self.dashboard_donut_title_var.set("Фінансове покриття прогнозів")
            self.dashboard_donut_note_var.set(
                "Показує, яка частка збережених прогнозів уже доведена до фінансового аналізу."
                if forecasts
                else "Додайте прогноз урожайності, щоб тут з'явився індикатор готовності."
            )
            self._draw_dashboard_donut(finance_coverage, len(forecasts))
        else:
            fields_with_area = sum(1 for row in fields if _safe_float(row.get("area_ha")) > 0)
            self.dashboard_donut_title_var.set("Заповнення полів")
            self.dashboard_donut_note_var.set("Показує, скільки полів мають внесену площу для робочих розрахунків.")
            self._draw_dashboard_donut(
                fields_with_area,
                len(fields),
                center_label="заповнено",
                footer_text=f"{fields_with_area} з {len(fields)} полів мають площу" if fields else "Ще немає доданих полів",
            )

    def _build_dashboard(self):
        self.dashboard = tk.Frame(self.content, bg=self.colors["bg"])
        self.dashboard.grid(row=0, column=0, sticky="nsew")
        self.dashboard.columnconfigure(0, weight=1)
        self.dashboard.rowconfigure(0, weight=1)
        _, self.dashboard_content = _create_scrollable_content(self.dashboard, bg=self.colors["bg"])
        for column in range(4):
            self.dashboard_content.columnconfigure(column, weight=1)
        for row in range(4):
            self.dashboard_content.rowconfigure(row, weight=1)

        hero = self._panel(self.dashboard_content, row=0, column=0, columnspan=4, sticky="ew", pady=(0, 16))
        hero.columnconfigure(0, weight=1)
        self.dashboard_hero = hero
        tk.Label(hero, text="Огляд господарства", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 24, "bold")).grid(row=0, column=0, sticky="w")
        self.dashboard_hero_note = tk.Label(
            hero,
            text="Тут зібрані ключові показники, графіки й короткі висновки по ваших даних без зайвих великих плиток.",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 11),
            wraplength=1040,
            justify="left",
        )
        self.dashboard_hero_note.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Button(hero, text="Оновити зріз", style="Secondary.TButton", command=self.refresh_dashboard).grid(row=0, column=1, rowspan=2, sticky="e")

        self.dashboard_metric_values = {
            "farms": tk.StringVar(value="0"),
            "fields": tk.StringVar(value="0"),
            "forecast": tk.StringVar(value="0"),
            "roi": tk.StringVar(value="0.0%"),
        }
        self.dashboard_metric_titles = {
            "farms": tk.StringVar(value="Господарства"),
            "fields": tk.StringVar(value="Поля"),
            "forecast": tk.StringVar(value="Прогнози"),
            "roi": tk.StringVar(value="Середній ROI"),
        }
        self.dashboard_metric_notes = {
            "farms": tk.StringVar(value=""),
            "fields": tk.StringVar(value=""),
            "forecast": tk.StringVar(value=""),
            "roi": tk.StringVar(value=""),
        }

        self.dashboard_metric_cards = [
            self._metric_card(self.dashboard_content, self.dashboard_metric_titles["farms"], self.dashboard_metric_values["farms"], self.dashboard_metric_notes["farms"], self.colors["accent"], 1, 0),
            self._metric_card(self.dashboard_content, self.dashboard_metric_titles["fields"], self.dashboard_metric_values["fields"], self.dashboard_metric_notes["fields"], self.colors["accent2"], 1, 1),
            self._metric_card(self.dashboard_content, self.dashboard_metric_titles["forecast"], self.dashboard_metric_values["forecast"], self.dashboard_metric_notes["forecast"], self.colors["accent_warm"], 1, 2),
            self._metric_card(self.dashboard_content, self.dashboard_metric_titles["roi"], self.dashboard_metric_values["roi"], self.dashboard_metric_notes["roi"], self.colors["danger"], 1, 3),
        ]

        area_panel = self._panel(self.dashboard_content, row=2, column=0, columnspan=2, sticky="nsew", pady=(0, 16), padx=(0, 8))
        self.dashboard_area_panel = area_panel
        tk.Label(area_panel, text="Найбільші поля за площею", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 17, "bold")).pack(anchor="w")
        tk.Label(area_panel, text="П'ять полів із найбільшою площею в гектарах.", bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 14))
        self.dashboard_area_canvas = tk.Canvas(area_panel, width=560, height=250, bg=self.colors["panel"], highlightthickness=0)
        self.dashboard_area_canvas.pack(fill="both", expand=True)

        mix_panel = self._panel(self.dashboard_content, row=2, column=2, columnspan=2, sticky="nsew", pady=(0, 16), padx=(8, 0))
        self.dashboard_mix_panel = mix_panel
        self.dashboard_mix_title_var = tk.StringVar(value="Активність по модулях")
        self.dashboard_mix_note_var = tk.StringVar(value="")
        tk.Label(mix_panel, textvariable=self.dashboard_mix_title_var, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 17, "bold")).pack(anchor="w")
        self.dashboard_mix_note_label = tk.Label(mix_panel, textvariable=self.dashboard_mix_note_var, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10), wraplength=520, justify="left")
        self.dashboard_mix_note_label.pack(anchor="w", pady=(6, 14))
        self.dashboard_mix_canvas = tk.Canvas(mix_panel, width=560, height=250, bg=self.colors["panel"], highlightthickness=0)
        self.dashboard_mix_canvas.pack(fill="both", expand=True)

        status_panel = self._panel(self.dashboard_content, row=3, column=0, columnspan=2, sticky="nsew", padx=(0, 8))
        self.dashboard_status_panel = status_panel
        tk.Label(status_panel, text="Що привертає увагу", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 17, "bold")).pack(anchor="w")
        self.dashboard_status_var = tk.StringVar(value="Статистика оновиться автоматично після завантаження даних.")
        self.dashboard_status_label = tk.Label(status_panel, textvariable=self.dashboard_status_var, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 11), wraplength=540, justify="left")
        self.dashboard_status_label.pack(anchor="w", pady=(10, 0))

        donut_panel = self._panel(self.dashboard_content, row=3, column=2, sticky="nsew", padx=8)
        self.dashboard_donut_panel = donut_panel
        donut_panel.columnconfigure(0, weight=1)
        self.dashboard_donut_title_var = tk.StringVar(value="Фінансове покриття прогнозів")
        self.dashboard_donut_note_var = tk.StringVar(value="")
        tk.Label(donut_panel, textvariable=self.dashboard_donut_title_var, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 17, "bold")).grid(row=0, column=0, sticky="w")
        self.dashboard_donut_note_label = tk.Label(donut_panel, textvariable=self.dashboard_donut_note_var, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10), wraplength=230, justify="left")
        self.dashboard_donut_note_label.grid(row=1, column=0, sticky="w", pady=(6, 12))
        self.dashboard_donut_canvas = tk.Canvas(donut_panel, width=250, height=230, bg=self.colors["panel"], highlightthickness=0)
        self.dashboard_donut_canvas.grid(row=2, column=0, sticky="nsew")

        clock_panel = self._panel(self.dashboard_content, row=3, column=3, sticky="nsew", padx=(8, 0))
        self.dashboard_clock_panel = clock_panel
        clock_panel.columnconfigure(0, weight=1)
        tk.Label(clock_panel, text="Календар і час", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 17, "bold")).grid(row=0, column=0, sticky="w")
        self.dashboard_clock_note = tk.Label(clock_panel, text="Поточна дата, живий годинник і календар поточного місяця.", bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10), wraplength=240, justify="left")
        self.dashboard_clock_note.grid(row=1, column=0, sticky="w", pady=(6, 14))

        self.dashboard_time_var = tk.StringVar(value="--:--:--")
        self.dashboard_date_var = tk.StringVar(value="")
        self.dashboard_clock_title_var = tk.StringVar(value="")

        tk.Label(clock_panel, textvariable=self.dashboard_time_var, bg=self.colors["panel"], fg=self.colors["accent2"], font=("Segoe UI", 28, "bold")).grid(row=2, column=0, sticky="w")
        tk.Label(clock_panel, textvariable=self.dashboard_date_var, bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 11)).grid(row=3, column=0, sticky="w", pady=(4, 12))
        tk.Label(clock_panel, textvariable=self.dashboard_clock_title_var, bg=self.colors["panel"], fg=self.colors["muted"], font=("Segoe UI", 10, "bold")).grid(row=4, column=0, sticky="w", pady=(0, 8))

        self.dashboard_calendar_grid = tk.Frame(clock_panel, bg=self.colors["panel"])
        self.dashboard_calendar_grid.grid(row=5, column=0, sticky="nw")

        self.refresh_dashboard()
        self._update_dashboard_clock()

    def _build_calculator(self):
        self.calculator = tk.Frame(self.content, bg=self.colors["bg"])
        self.calculator.grid(row=0, column=0, sticky="nsew")
        self.calculator.columnconfigure(0, weight=3)
        self.calculator.columnconfigure(1, weight=2)
        self.calculator.rowconfigure(0, weight=1)

        left = self._panel(self.calculator, row=0, column=0, sticky="nsew", padx=(0, 10))
        self.calculator_left_panel = left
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
        ttk.Button(buttons, text="Очистити", style="Danger.TButton", command=self.reset_calculator).grid(row=0, column=2, sticky="ew", padx=(6, 0))

        right = tk.Frame(self.calculator, bg=self.colors["bg"])
        self.calculator_right_panel = right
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
            colors=self.agro_colors,
        )
        self.agro_view.grid(row=0, column=0, sticky="nsew")

    def _build_settings(self):
        self.settings = tk.Frame(self.content, bg=self.colors["bg"])
        self.settings.grid(row=0, column=0, sticky="nsew")
        self.settings.columnconfigure(0, weight=1)

        hero = self._panel(self.settings, row=0, column=0, sticky="ew", pady=(0, 14))
        tk.Label(hero, text="Налаштування", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 24, "bold")).pack(anchor="w")
        tk.Label(
            hero,
            text="Тут можна швидко перемикати тему інтерфейсу між світлою та темною.",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 11),
            justify="left",
            wraplength=760,
        ).pack(anchor="w", pady=(8, 0))

        body = self._panel(self.settings, row=1, column=0, sticky="nw")
        body.columnconfigure(0, weight=1)
        tk.Label(body, text="Тема оформлення", bg=self.colors["panel"], fg=self.colors["text"], font=("Segoe UI", 16, "bold")).grid(row=0, column=0, sticky="w")

        theme_name = "Світла" if self.theme_name == "light" else "Темна"
        self.theme_status_var = tk.StringVar(value=f"Зараз активна тема: {theme_name}")
        tk.Label(
            body,
            textvariable=self.theme_status_var,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 11),
        ).grid(row=1, column=0, sticky="w", pady=(8, 18))

        buttons = tk.Frame(body, bg=self.colors["panel"])
        buttons.grid(row=2, column=0, sticky="w")
        self.settings_buttons = buttons
        ttk.Button(buttons, text="Світла тема", style="Secondary.TButton", command=lambda: self.apply_theme("light")).grid(row=0, column=0, padx=(0, 8), pady=(0, 8))
        ttk.Button(buttons, text="Темна тема", style="Primary.TButton", command=lambda: self.apply_theme("dark")).grid(row=0, column=1, pady=(0, 8))

        auth_panel = tk.Frame(
            body,
            bg=self.colors["panel2"],
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=self.colors["border"],
            padx=16,
            pady=14,
        )
        auth_panel.grid(row=3, column=0, sticky="ew", pady=(18, 0))
        tk.Label(auth_panel, text="Авторизація та онлайн-БД", bg=self.colors["panel2"], fg=self.colors["text"], font=("Segoe UI", 15, "bold")).pack(anchor="w")
        tk.Label(auth_panel, textvariable=self.user_status_var, bg=self.colors["panel2"], fg=self.colors["text"], font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        tk.Label(auth_panel, textvariable=self.db_status_var, bg=self.colors["panel2"], fg=self.colors["muted"], font=("Segoe UI", 10), justify="left", wraplength=760).pack(anchor="w", pady=(6, 0))
        tk.Label(
            auth_panel,
            text="Паролі не зберігаються у відкритому вигляді: застосунок надсилає пароль лише для перевірки.",
            bg=self.colors["panel2"],
            fg=self.colors["muted"],
            font=("Segoe UI", 10),
            justify="left",
            wraplength=760,
        ).pack(anchor="w", pady=(10, 0))

        if self._current_role() == "manager":
            users_panel = tk.Frame(
                body,
                bg=self.colors["panel2"],
                bd=1,
                relief="solid",
                highlightthickness=1,
                highlightbackground=self.colors["border"],
                padx=16,
                pady=14,
            )
            users_panel.grid(row=4, column=0, sticky="ew", pady=(18, 0))
            tk.Label(users_panel, text="Користувачі та ролі", bg=self.colors["panel2"], fg=self.colors["text"], font=("Segoe UI", 15, "bold")).pack(anchor="w")
            tk.Label(
                users_panel,
                text="Керівник бачить усі модулі, бухгалтер працює з фінансовими розрахунками, працівник має робочі модулі без фінансів.",
                bg=self.colors["panel2"],
                fg=self.colors["muted"],
                font=("Segoe UI", 10),
                justify="left",
                wraplength=760,
            ).pack(anchor="w", pady=(8, 10))
            ttk.Button(users_panel, text="Додати користувача", style="Primary.TButton", command=self.create_user_from_settings).pack(anchor="w")
            self.users_list_var = tk.StringVar(value="")
            tk.Label(
                users_panel,
                textvariable=self.users_list_var,
                bg=self.colors["panel2"],
                fg=self.colors["text"],
                font=("Segoe UI", 10),
                justify="left",
                wraplength=760,
            ).pack(anchor="w", pady=(12, 0))
            self.refresh_users_list()

    def refresh_users_list(self):
        if not hasattr(self, "users_list_var"):
            return
        try:
            users = get_all_users()
        except Exception as exc:
            self.users_list_var.set(f"Не вдалося завантажити користувачів: {exc}")
            return

        lines = []
        for user in users:
            status = "активний" if user.get("is_active") else "вимкнений"
            full_name = (user.get("full_name") or "").strip()
            label = f"{user.get('username')} - {_role_label(user.get('role'))} - {status}"
            if full_name:
                label = f"{full_name} ({label})"
            lines.append(label)
        self.users_list_var.set("\n".join(lines) if lines else "Користувачів ще немає.")

    def create_user_from_settings(self):
        if self._current_role() != "manager":
            messagebox.showwarning("Доступ обмежено", "Створювати користувачів може тільки керівник.", parent=self.root)
            return

        credentials = CredentialsDialog(
            self.root,
            colors=self.colors,
            title="Новий користувач",
            subtitle="Створіть обліковий запис і виберіть роль для доступу до потрібних модулів.",
            submit_text="Створити",
            include_full_name=True,
            include_confirm_password=True,
            include_role=True,
        ).show()
        if credentials is None:
            return

        try:
            create_user(
                credentials["username"],
                credentials["password"],
                full_name=credentials["full_name"],
                is_active=True,
                role=credentials["role"],
            )
        except Exception as exc:
            messagebox.showerror("Помилка створення користувача", f"Не вдалося створити користувача.\n\n{exc}", parent=self.root)
            return

        self.refresh_users_list()
        messagebox.showinfo("Готово", "Користувача створено.", parent=self.root)

    def _on_root_configure(self, event):
        if event.widget is not self.root:
            return
        if self._resize_after_id is not None:
            self.root.after_cancel(self._resize_after_id)
        self._resize_after_id = self.root.after(80, lambda: self._apply_responsive_layout(self.root.winfo_width()))

    def _apply_responsive_layout(self, width: int):
        mode = "wide" if width >= 1500 else "compact" if width >= 1220 else "narrow"
        sidebar_width = 340 if width >= 1500 else 290 if width >= 1220 else 240
        header_pad_x = 24 if width >= 1220 else 18
        content_pad_x = 24 if width >= 1220 else 16

        if _widget_exists(getattr(self, "sidebar", None)):
            self.sidebar.configure(width=sidebar_width)
        if _widget_exists(getattr(self, "header", None)):
            self.header.configure(padx=header_pad_x)
        if _widget_exists(getattr(self, "content", None)):
            self.content.configure(padx=content_pad_x)

        if _widget_exists(getattr(self, "dashboard", None)):
            self._apply_dashboard_layout(mode)
        if _widget_exists(getattr(self, "calculator", None)):
            self._apply_calculator_layout(mode)
        if _widget_exists(getattr(self, "settings_buttons", None)):
            self._apply_settings_layout(mode)
        if _widget_exists(getattr(self, "agro_view", None)):
            available_width = max(width - sidebar_width - content_pad_x * 2, 760)
            self.agro_view.apply_responsive_layout(available_width)

    def _apply_dashboard_layout(self, mode: str):
        required_widgets = [
            self.dashboard_content,
            self.dashboard_hero,
            self.dashboard_area_panel,
            self.dashboard_mix_panel,
            self.dashboard_status_panel,
            self.dashboard_donut_panel,
            self.dashboard_clock_panel,
            self.dashboard_hero_note,
            self.dashboard_mix_note_label,
            self.dashboard_status_label,
            self.dashboard_donut_note_label,
            self.dashboard_clock_note,
        ]
        if not all(_widget_exists(widget) for widget in required_widgets):
            return

        if mode == "wide":
            column_weights = [1, 1, 1, 1]
        elif mode == "compact":
            column_weights = [1, 1, 0, 0]
        else:
            column_weights = [1, 0, 0, 0]

        for index, weight in enumerate(column_weights):
            self.dashboard_content.columnconfigure(index, weight=weight)

        if mode == "wide":
            metric_positions = [(1, 0), (1, 1), (1, 2), (1, 3)]
            self.dashboard_hero.grid_configure(columnspan=4)
            self.dashboard_area_panel.grid_configure(row=2, column=0, columnspan=2, padx=(0, 8), pady=(0, 16))
            self.dashboard_mix_panel.grid_configure(row=2, column=2, columnspan=2, padx=(8, 0), pady=(0, 16))
            self.dashboard_status_panel.grid_configure(row=3, column=0, columnspan=2, padx=(0, 8), pady=0)
            self.dashboard_donut_panel.grid_configure(row=3, column=2, columnspan=1, padx=8, pady=0)
            self.dashboard_clock_panel.grid_configure(row=3, column=3, columnspan=1, padx=(8, 0), pady=0)
            self.dashboard_hero_note.configure(wraplength=1040)
            self.dashboard_mix_note_label.configure(wraplength=520)
            self.dashboard_status_label.configure(wraplength=540)
            self.dashboard_donut_note_label.configure(wraplength=230)
            self.dashboard_clock_note.configure(wraplength=240)
        elif mode == "compact":
            metric_positions = [(1, 0), (1, 1), (2, 0), (2, 1)]
            self.dashboard_hero.grid_configure(columnspan=2)
            self.dashboard_area_panel.grid_configure(row=3, column=0, columnspan=2, padx=0, pady=(0, 16))
            self.dashboard_mix_panel.grid_configure(row=4, column=0, columnspan=2, padx=0, pady=(0, 16))
            self.dashboard_status_panel.grid_configure(row=5, column=0, columnspan=2, padx=0, pady=(0, 16))
            self.dashboard_donut_panel.grid_configure(row=6, column=0, columnspan=1, padx=(0, 8), pady=0)
            self.dashboard_clock_panel.grid_configure(row=6, column=1, columnspan=1, padx=(8, 0), pady=0)
            self.dashboard_hero_note.configure(wraplength=760)
            self.dashboard_mix_note_label.configure(wraplength=720)
            self.dashboard_status_label.configure(wraplength=760)
            self.dashboard_donut_note_label.configure(wraplength=300)
            self.dashboard_clock_note.configure(wraplength=300)
        else:
            metric_positions = [(1, 0), (2, 0), (3, 0), (4, 0)]
            self.dashboard_hero.grid_configure(columnspan=1)
            self.dashboard_area_panel.grid_configure(row=5, column=0, columnspan=1, padx=0, pady=(0, 16))
            self.dashboard_mix_panel.grid_configure(row=6, column=0, columnspan=1, padx=0, pady=(0, 16))
            self.dashboard_status_panel.grid_configure(row=7, column=0, columnspan=1, padx=0, pady=(0, 16))
            self.dashboard_donut_panel.grid_configure(row=8, column=0, columnspan=1, padx=0, pady=(0, 16))
            self.dashboard_clock_panel.grid_configure(row=9, column=0, columnspan=1, padx=0, pady=0)
            self.dashboard_hero_note.configure(wraplength=520)
            self.dashboard_mix_note_label.configure(wraplength=500)
            self.dashboard_status_label.configure(wraplength=520)
            self.dashboard_donut_note_label.configure(wraplength=420)
            self.dashboard_clock_note.configure(wraplength=420)

        if mode == "wide":
            metric_padx = [(0, 8), 8, 8, (8, 0)]
        elif mode == "compact":
            metric_padx = [(0, 8), (8, 0), (0, 8), (8, 0)]
        else:
            metric_padx = [0, 0, 0, 0]

        for card, (row, column), padx in zip(self.dashboard_metric_cards, metric_positions, metric_padx):
            card.grid_configure(row=row, column=column, columnspan=1, padx=padx)

    def _apply_calculator_layout(self, mode: str):
        required_widgets = [
            self.calculator,
            self.calculator_left_panel,
            self.calculator_right_panel,
            self.result_label,
        ]
        if not all(_widget_exists(widget) for widget in required_widgets):
            return

        if mode == "narrow":
            self.calculator.columnconfigure(0, weight=1)
            self.calculator.columnconfigure(1, weight=0)
            self.calculator_left_panel.grid_configure(row=0, column=0, padx=0, pady=(0, 12))
            self.calculator_right_panel.grid_configure(row=1, column=0, padx=0, pady=0)
            self.result_label.configure(wraplength=520)
        else:
            self.calculator.columnconfigure(0, weight=3)
            self.calculator.columnconfigure(1, weight=2)
            self.calculator_left_panel.grid_configure(row=0, column=0, padx=(0, 10), pady=0)
            self.calculator_right_panel.grid_configure(row=0, column=1, padx=(10, 0), pady=0)
            self.result_label.configure(wraplength=420 if mode == "wide" else 520)

    def _apply_settings_layout(self, mode: str):
        if not _widget_exists(getattr(self, "settings_buttons", None)):
            return
        if mode == "narrow":
            self.settings_buttons.grid_configure(sticky="ew")
        else:
            self.settings_buttons.grid_configure(sticky="w")

    def apply_theme(self, theme_name: str):
        if theme_name not in THEME_PRESETS:
            return
        if theme_name == self.theme_name:
            return

        active_screen = getattr(self, "current_screen", "dashboard")
        self._load_theme_palette(theme_name)
        self._configure_styles()
        for child in self.root.winfo_children():
            child.destroy()
        self._build_ui()
        self.refresh_reference_data()
        self._apply_responsive_layout(self.root.winfo_width() or 1600)
        self.show_screen(active_screen)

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

    def _handle_paste_shortcut(self, event):
        widget = event.widget
        if widget is None:
            return None
        if widget.winfo_class() not in {"Entry", "TEntry", "Text", "Spinbox", "TCombobox"}:
            return None
        try:
            widget.event_generate("<<Paste>>")
            return "break"
        except tk.TclError:
            return None

    def _bind_events(self):
        self.var_field.trace_add("write", self.update_area)
        self.var_prep.trace_add("write", self.update_rate)
        self.var_nozzle.trace_add("write", self.update_nozzle_params)
        self.var_pressure.trace_add("write", self.update_water_flow)
        self.var_speed.trace_add("write", self.update_water_flow)
        self.root.bind("<Configure>", self._on_root_configure)
        self.root.bind_all("<Control-v>", self._handle_paste_shortcut, add="+")
        self.root.bind_all("<Control-V>", self._handle_paste_shortcut, add="+")
        self.root.bind_all("<Shift-Insert>", self._handle_paste_shortcut, add="+")

    def refresh_reference_data(self):
        self.field_data = отримати_агро_поля()
        self.prep_data = отримати_препарати()
        self.nozzle_data = отримати_форсунки()

        self.combo_field["values"] = ["Не вказано поле"] + [field["name"] for field in self.field_data]
        self.combo_prep["values"] = ["Не вказано препарат"] + [name for _, name, _, _ in self.prep_data]
        self.combo_nozzle["values"] = ["Оберіть форсунку"] + sorted({name for _, name, _, _, _ in self.nozzle_data})
        self.refresh_history()
        self.refresh_dashboard()

    def update_area(self, *args):
        value = self.var_field.get()
        self.entry_area.delete(0, tk.END)
        for field in self.field_data:
            if field["name"] == value:
                self.entry_area.insert(0, str(field["area_ares"]))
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
        self.refresh_dashboard()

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
        self.refresh_dashboard()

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

    def show_agro_section(self, section_name):
        reverse_map = {value: key for key, value in self.agro_screen_map.items()}
        self.show_screen(reverse_map[section_name])

    def show_screen(self, name):
        if not self._can_access_screen(name):
            messagebox.showwarning(
                "Доступ обмежено",
                "Вашій ролі не надано доступ до цього модуля.",
                parent=self.root,
            )
            name = self._first_allowed_screen()
        self.current_screen = name
        for frame in (self.dashboard, self.calculator, self.history, self.agro, self.settings):
            if _widget_exists(frame):
                frame.grid_remove()
        if name in self.agro_screen_map:
            self.agro.grid()
            self.agro_view.refresh_all()
            self.agro_view.show_section(self.agro_screen_map[name])
        else:
            screen_frames = {
                "dashboard": self.dashboard,
                "calculator": self.calculator,
                "history": self.history,
                "settings": self.settings,
            }
            screen_frames[name].grid()

        for key, button in self.nav_buttons.items():
            button.configure(bg=self.colors["side_active"] if key == name else self.colors["side"])
        if hasattr(self, "settings_button"):
            is_settings = name == "settings"
            self.settings_button.configure(
                bg=self.colors["side_active"] if is_settings else self.colors["accent2"],
                activebackground=self.colors["side_active"] if is_settings else self.colors["accent2"],
            )
        if name == "dashboard":
            self.refresh_dashboard()
        if name == "history":
            self.refresh_history()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    AgroCalcApp().run()
