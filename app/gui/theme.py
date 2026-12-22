"""Hệ thống giao diện (Dark / Light Theme) cho Tkinter & ttk."""

from tkinter import ttk
from typing import Dict

THEMES: Dict[str, Dict[str, str]] = {
    "dark": {
        "bg": "#0f172a",           # Slate 900
        "surface": "#1e293b",      # Slate 800
        "surface_alt": "#273449",  # Card hover / header
        "border": "#334155",       # Slate 700
        "fg": "#f1f5f9",           # Slate 100
        "fg_muted": "#94a3b8",     # Slate 400
        "accent": "#38bdf8",       # Sky 400
        "accent_hover": "#0ea5e9",
        "success": "#22c55e",      # Green 500
        "warning": "#f59e0b",      # Amber 500
        "danger": "#ef4444",       # Red 500
        "danger_dark": "#b91c1c",
        "purple": "#c084fc",
        "log_bg": "#0b1120",
        "entry_bg": "#0f172a",
        "select_bg": "#1d4ed8",
    },
    "light": {
        "bg": "#f1f5f9",           # Slate 100
        "surface": "#ffffff",      # White
        "surface_alt": "#e2e8f0",  # Slate 200
        "border": "#cbd5e1",       # Slate 300
        "fg": "#0f172a",           # Slate 900
        "fg_muted": "#475569",     # Slate 600
        "accent": "#0284c7",       # Sky 600
        "accent_hover": "#0369a1",
        "success": "#16a34a",      # Green 600
        "warning": "#d97706",      # Amber 600
        "danger": "#dc2626",       # Red 600
        "danger_dark": "#991b1b",
        "purple": "#9333ea",
        "log_bg": "#ffffff",
        "entry_bg": "#ffffff",
        "select_bg": "#0284c7",
    },
}


def get_palette(theme_name: str = "dark") -> Dict[str, str]:
    return THEMES.get(theme_name, THEMES["dark"])


def apply_ttk_theme(root, theme_name: str = "dark") -> Dict[str, str]:
    """Áp dụng màu sắc đồng bộ cho toàn bộ widget ttk."""
    p = get_palette(theme_name)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    root.configure(bg=p["bg"])

    style.configure(".", background=p["bg"], foreground=p["fg"], font=("Segoe UI", 11))
    style.configure("TFrame", background=p["bg"])
    style.configure("Card.TFrame", background=p["surface"], relief="flat")
    style.configure("TLabel", background=p["bg"], foreground=p["fg"], font=("Segoe UI", 11))
    style.configure("Card.TLabel", background=p["surface"], foreground=p["fg"], font=("Segoe UI", 11))
    style.configure("Muted.TLabel", background=p["surface"], foreground=p["fg_muted"], font=("Segoe UI", 10))
    style.configure("Title.TLabel", background=p["surface"], foreground=p["accent"], font=("Segoe UI", 13, "bold"))
    style.configure("KPIValue.TLabel", background=p["surface"], foreground=p["fg"], font=("Segoe UI", 24, "bold"))
    style.configure("KPILabel.TLabel", background=p["surface"], foreground=p["fg_muted"], font=("Segoe UI", 10, "bold"))

    style.configure(
        "TLabelframe",
        background=p["surface"],
        foreground=p["accent"],
        bordercolor=p["border"],
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "TLabelframe.Label",
        background=p["surface"],
        foreground=p["accent"],
        font=("Segoe UI", 12, "bold"),
    )

    style.configure(
        "TNotebook",
        background=p["bg"],
        borderwidth=0,
    )
    style.configure(
        "TNotebook.Tab",
        background=p["surface"],
        foreground=p["fg_muted"],
        padding=(18, 10),
        font=("Segoe UI", 11, "bold"),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", p["accent"]), ("active", p["surface_alt"])],
        foreground=[("selected", "#ffffff"), ("active", p["fg"])],
    )

    style.configure(
        "TButton",
        background=p["surface_alt"],
        foreground=p["fg"],
        bordercolor=p["border"],
        padding=(14, 8),
        font=("Segoe UI", 11, "bold"),
    )
    style.map(
        "TButton",
        background=[("active", p["accent"]), ("pressed", p["accent_hover"])],
        foreground=[("active", "#ffffff")],
    )

    style.configure(
        "Accent.TButton",
        background=p["accent"],
        foreground="#ffffff",
        padding=(16, 9),
        font=("Segoe UI", 11, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[("active", p["accent_hover"])],
    )

    style.configure(
        "Success.TButton",
        background=p["success"],
        foreground="#ffffff",
        padding=(14, 8),
        font=("Segoe UI", 11, "bold"),
    )
    style.map("Success.TButton", background=[("active", "#15803d")])

    style.configure(
        "Danger.TButton",
        background=p["danger"],
        foreground="#ffffff",
        padding=(16, 9),
        font=("Segoe UI", 11, "bold"),
    )
    style.map("Danger.TButton", background=[("active", p["danger_dark"])])

    style.configure(
        "TCheckbutton",
        background=p["surface"],
        foreground=p["fg"],
        font=("Segoe UI", 11),
        padding=(4, 4),
    )
    style.map("TCheckbutton", background=[("active", p["surface"])])

    style.configure(
        "TRadiobutton",
        background=p["surface"],
        foreground=p["fg"],
        font=("Segoe UI", 11),
        padding=(4, 4),
    )
    style.map("TRadiobutton", background=[("active", p["surface"])])

    style.configure(
        "TEntry",
        fieldbackground=p["entry_bg"],
        foreground=p["fg"],
        insertcolor=p["fg"],
        bordercolor=p["border"],
        padding=6,
        font=("Segoe UI", 11),
    )
    style.configure(
        "TSpinbox",
        fieldbackground=p["entry_bg"],
        foreground=p["fg"],
        bordercolor=p["border"],
        padding=6,
        font=("Segoe UI", 11),
    )
    style.configure(
        "TCombobox",
        fieldbackground=p["entry_bg"],
        background=p["surface_alt"],
        foreground=p["fg"],
        arrowcolor=p["fg"],
        padding=6,
        font=("Segoe UI", 11),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", p["entry_bg"])],
        foreground=[("readonly", p["fg"])],
    )

    style.configure(
        "Treeview",
        background=p["surface"],
        fieldbackground=p["surface"],
        foreground=p["fg"],
        rowheight=36,
        bordercolor=p["border"],
        font=("Segoe UI", 11),
    )
    style.configure(
        "Treeview.Heading",
        background=p["surface_alt"],
        foreground=p["fg"],
        font=("Segoe UI", 11, "bold"),
        padding=(8, 8),
    )
    style.map(
        "Treeview",
        background=[("selected", p["select_bg"])],
        foreground=[("selected", "#ffffff")],
    )

    style.configure("Horizontal.TScale", background=p["surface"], troughcolor=p["border"])
    return p
