"""Hệ thống giao diện sáng sạch & thanh lịch (mặc định Light mode, có hỗ trợ Dark mode)."""

from tkinter import ttk
from typing import Dict, Tuple

from PIL import Image, ImageDraw, ImageTk


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    s = str(hex_color or "#ffffff").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _make_checkbox_img(
    size: int,
    bg_hex: str,
    fill_hex: str,
    border_hex: str,
    checked: bool,
    check_hex: str = "#ffffff",
) -> ImageTk.PhotoImage:
    scale = 3
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = 2 * scale
    r = 6 * scale
    draw.rounded_rectangle(
        [pad, pad, s - 1 - pad, s - 1 - pad],
        radius=r,
        fill=_hex_to_rgb(fill_hex) + (255,),
        outline=_hex_to_rgb(border_hex) + (255,),
        width=2 * scale,
    )
    if checked:
        # Dấu tích trắng mượt, rõ nét
        pts = [
            (s * 0.27, s * 0.52),
            (s * 0.44, s * 0.69),
            (s * 0.74, s * 0.34),
        ]
        draw.line(pts, fill=_hex_to_rgb(check_hex) + (255,), width=int(2.8 * scale), joint="curve")
    # Phủ lên nền bg để không bị viền răng cưa
    base = Image.new("RGB", (s, s), _hex_to_rgb(bg_hex))
    base.paste(img, (0, 0), img)
    return ImageTk.PhotoImage(base.resize((size, size), Image.Resampling.LANCZOS))


def _make_radio_img(
    size: int,
    bg_hex: str,
    ring_hex: str,
    fill_hex: str,
    selected: bool,
    dot_hex: str = "#ffffff",
) -> ImageTk.PhotoImage:
    scale = 3
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = 2 * scale
    if selected:
        draw.ellipse([pad, pad, s - 1 - pad, s - 1 - pad], fill=_hex_to_rgb(fill_hex) + (255,))
        d = s * 0.24
        draw.ellipse([s / 2 - d, s / 2 - d, s / 2 + d, s / 2 + d], fill=_hex_to_rgb(dot_hex) + (255,))
    else:
        draw.ellipse(
            [pad, pad, s - 1 - pad, s - 1 - pad],
            fill=_hex_to_rgb(bg_hex) + (255,),
            outline=_hex_to_rgb(ring_hex) + (255,),
            width=2 * scale,
        )
    base = Image.new("RGB", (s, s), _hex_to_rgb(bg_hex))
    base.paste(img, (0, 0), img)
    return ImageTk.PhotoImage(base.resize((size, size), Image.Resampling.LANCZOS))


def _install_rounded_indicators(root, style: ttk.Style, p: Dict[str, str]) -> None:
    """Thay toàn bộ ô vuông tích/radio nhỏ xíu mặc định bằng icon bo tròn lớn (22x22) mượt, dễ bấm."""
    cb_size = 22
    imgs = {
        "cb_off": _make_checkbox_img(cb_size, p["surface"], p["entry_bg"], p["border"], False),
        "cb_on": _make_checkbox_img(cb_size, p["surface"], p["accent"], p["accent"], True),
        "cb_hover": _make_checkbox_img(cb_size, p["surface"], p["accent_soft"], p["accent"], False),
        "cb_on_hover": _make_checkbox_img(cb_size, p["surface"], p["accent_hover"], p["accent_hover"], True),
        "rb_off": _make_radio_img(cb_size, p["surface"], p["border"], p["accent"], False),
        "rb_on": _make_radio_img(cb_size, p["surface"], p["accent"], p["accent"], True),
        "rb_hover": _make_radio_img(cb_size, p["surface"], p["accent"], p["accent_soft"], False),
        "bg_cb_off": _make_checkbox_img(cb_size, p["bg"], p["entry_bg"], p["border"], False),
        "bg_cb_on": _make_checkbox_img(cb_size, p["bg"], p["accent"], p["accent"], True),
        "bg_cb_hover": _make_checkbox_img(cb_size, p["bg"], p["accent_soft"], p["accent"], False),
        "bg_cb_on_hover": _make_checkbox_img(cb_size, p["bg"], p["accent_hover"], p["accent_hover"], True),
    }
    # Giữ tham chiếu mạnh trên root để tránh bị GC xóa mất ảnh
    root._theme_indicator_images = imgs

    # Dùng tên element gắn với đối tượng mới mỗi lần đổi theme để Light/Dark luôn đúng nền
    suffix = str(id(imgs))
    cb_el = f"RCb_{suffix}.indicator"
    bg_cb_el = f"RBgCb_{suffix}.indicator"
    rb_el = f"RRb_{suffix}.indicator"

    style.element_create(
        cb_el,
        "image",
        imgs["cb_off"],
        ("selected", "active", imgs["cb_on_hover"]),
        ("selected", imgs["cb_on"]),
        ("active", imgs["cb_hover"]),
        sticky="",
        padding=(0, 0, 8, 0),
    )
    style.element_create(
        bg_cb_el,
        "image",
        imgs["bg_cb_off"],
        ("selected", "active", imgs["bg_cb_on_hover"]),
        ("selected", imgs["bg_cb_on"]),
        ("active", imgs["bg_cb_hover"]),
        sticky="",
        padding=(0, 0, 8, 0),
    )
    style.element_create(
        rb_el,
        "image",
        imgs["rb_off"],
        ("selected", imgs["rb_on"]),
        ("active", imgs["rb_hover"]),
        sticky="",
        padding=(0, 0, 8, 0),
    )

    style.layout(
        "TCheckbutton",
        [
            ("Checkbutton.padding", {
                "sticky": "nswe",
                "children": [
                    (cb_el, {"side": "left", "sticky": ""}),
                    ("Checkbutton.focus", {
                        "side": "left",
                        "sticky": "w",
                        "children": [("Checkbutton.label", {"sticky": "nswe"})],
                    }),
                ],
            })
        ],
    )
    style.layout(
        "Bg.TCheckbutton",
        [
            ("Checkbutton.padding", {
                "sticky": "nswe",
                "children": [
                    (bg_cb_el, {"side": "left", "sticky": ""}),
                    ("Checkbutton.focus", {
                        "side": "left",
                        "sticky": "w",
                        "children": [("Checkbutton.label", {"sticky": "nswe"})],
                    }),
                ],
            })
        ],
    )
    style.layout(
        "TRadiobutton",
        [
            ("Radiobutton.padding", {
                "sticky": "nswe",
                "children": [
                    (rb_el, {"side": "left", "sticky": ""}),
                    ("Radiobutton.focus", {
                        "side": "left",
                        "sticky": "w",
                        "children": [("Radiobutton.label", {"sticky": "nswe"})],
                    }),
                ],
            })
        ],
    )

THEMES: Dict[str, Dict[str, str]] = {
    "light": {
        "bg": "#f3f6fa",            # Nền xanh xám phấn rất dịu, sạch mắt
        "surface": "#ffffff",       # Card trắng tinh
        "surface_alt": "#e9eff6",   # Nền nút phụ / hover nhẹ
        "border": "#d8e2ee",        # Viền mảnh nhẹ nhàng
        "switch_off": "#cbd5e1",    # Rãnh công tắc tắt iOS Light rõ nét
        "fg": "#1e293b",            # Chữ xám đậm dễ đọc
        "fg_muted": "#64748b",      # Chữ phụ nhẹ nhàng
        "accent": "#0ea5e9",        # Xanh ngọc trời dịu (medical clean)
        "accent_hover": "#0284c7",
        "accent_soft": "#e0f2fe",
        "accent_text": "#0369a1",
        "success": "#10b981",       # Xanh mint tươi dịu
        "success_hover": "#059669",
        "success_soft": "#ecfdf5",
        "success_text": "#047857",
        "ios_green": "#34c759",     # Xanh lá iOS chuẩn cho công tắc switch
        "ios_green_text": "#1f8a3c",
        "warning": "#f59e0b",       # Vàng cam ấm
        "warning_hover": "#d97706",
        "warning_soft": "#fffbeb",
        "warning_text": "#b45309",
        "danger": "#f43f5e",        # Đỏ hồng thanh lịch (dịu hơn đỏ chói)
        "danger_dark": "#e11d48",
        "danger_soft": "#fff1f2",
        "danger_text": "#be123c",
        "purple": "#7c3aed",
        "log_bg": "#f8fafc",
        "entry_bg": "#ffffff",
        "select_bg": "#0ea5e9",
        "pill_bg": "#e6edf5",
    },
    "dark": {
        "bg": "#000000",            # Đen OLED sạch như iOS Dark Mode
        "surface": "#1c1c1e",       # Thẻ xám than Apple mịn sạch
        "surface_alt": "#2c2c2e",   # Nút phụ / hover iOS Tertiary
        "border": "#38383a",        # Đường viền mảnh iOS Separator
        "switch_off": "#48484a",    # Rãnh công tắc tắt iOS Dark nổi bật trên #1c1c1e
        "fg": "#f5f5f7",            # Trắng Apple rõ nét
        "fg_muted": "#8e8e93",      # Xám phụ iOS chuẩn
        "accent": "#0a84ff",        # Xanh iOS Dark Blue
        "accent_hover": "#409cff",
        "accent_soft": "#10263f",
        "accent_text": "#64d2ff",
        "success": "#30d158",       # Xanh lá iOS Dark Green
        "success_hover": "#28b84c",
        "success_soft": "#0d2614",
        "success_text": "#30d158",
        "ios_green": "#30d158",
        "ios_green_text": "#30d158",
        "warning": "#ff9f0a",       # Cam iOS Dark Orange
        "warning_hover": "#e08900",
        "warning_soft": "#2b1e08",
        "warning_text": "#ffd60a",
        "danger": "#ff453a",        # Đỏ iOS Dark Red
        "danger_dark": "#d9362c",
        "danger_soft": "#2d1010",
        "danger_text": "#ff6961",
        "purple": "#bf5af2",        # Tím iOS Dark Purple
        "log_bg": "#121214",
        "entry_bg": "#2c2c2e",
        "select_bg": "#0a84ff",
        "pill_bg": "#1c1c1e",
    },
}


def get_palette(theme_name: str = "light") -> Dict[str, str]:
    return THEMES.get(theme_name, THEMES["light"])


def apply_ttk_theme(root, theme_name: str = "light") -> Dict[str, str]:
    """Áp dụng màu sắc đồng bộ, sáng sạch và chữ to dễ đọc cho toàn bộ widget ttk."""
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
    style.configure("Title.TLabel", background=p["surface"], foreground=p["accent_text"], font=("Segoe UI", 13, "bold"))

    style.configure(
        "TLabelframe",
        background=p["surface"],
        foreground=p["accent_text"],
        bordercolor=p["border"],
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "TLabelframe.Label",
        background=p["surface"],
        foreground=p["accent_text"],
        font=("Segoe UI", 11, "bold"),
    )

    style.configure(
        "TButton",
        background=p["surface_alt"],
        foreground=p["fg"],
        bordercolor=p["border"],
        padding=(14, 8),
        font=("Segoe UI", 10, "bold"),
        width=14,
    )
    style.map(
        "TButton",
        background=[("active", p["accent"]), ("pressed", p["accent_hover"])],
        foreground=[("active", "#ffffff")],
        bordercolor=[("active", p["accent"])],
    )

    style.configure(
        "Accent.TButton",
        background=p["accent"],
        foreground="#ffffff",
        bordercolor=p["accent"],
        padding=(14, 8),
        font=("Segoe UI", 10, "bold"),
        width=16,
    )
    style.map(
        "Accent.TButton",
        background=[("active", p["accent_hover"]), ("pressed", p["accent_hover"])],
    )

    style.configure(
        "Success.TButton",
        background=p["success"],
        foreground="#ffffff",
        bordercolor=p["success"],
        padding=(14, 8),
        font=("Segoe UI", 10, "bold"),
        width=14,
    )
    style.map("Success.TButton", background=[("active", p["success_hover"])])

    style.configure(
        "Danger.TButton",
        background=p["danger"],
        foreground="#ffffff",
        bordercolor=p["danger"],
        padding=(14, 8),
        font=("Segoe UI", 10, "bold"),
        width=14,
    )
    style.map("Danger.TButton", background=[("active", p["danger_dark"])])

    style.configure(
        "TCheckbutton",
        background=p["surface"],
        foreground=p["fg"],
        font=("Segoe UI", 11),
        padding=(4, 5),
    )
    style.map("TCheckbutton", background=[("active", p["surface"])])

    style.configure(
        "Bg.TCheckbutton",
        background=p["bg"],
        foreground=p["fg"],
        font=("Segoe UI", 11),
        padding=(4, 5),
    )
    style.map("Bg.TCheckbutton", background=[("active", p["bg"])])

    style.configure(
        "TRadiobutton",
        background=p["surface"],
        foreground=p["fg"],
        font=("Segoe UI", 11),
        padding=(4, 5),
    )
    style.map("TRadiobutton", background=[("active", p["surface"])])

    _install_rounded_indicators(root, style, p)

    style.configure(
        "TEntry",
        fieldbackground=p["entry_bg"],
        foreground=p["fg"],
        insertcolor=p["fg"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["border"],
        padding=6,
        font=("Segoe UI", 11),
    )
    style.configure(
        "TSpinbox",
        fieldbackground=p["entry_bg"],
        foreground=p["fg"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["border"],
        padding=6,
        font=("Segoe UI", 11),
    )
    style.configure(
        "TCombobox",
        fieldbackground=p["entry_bg"],
        background=p["surface_alt"],
        foreground=p["fg"],
        arrowcolor=p["fg_muted"],
        bordercolor=p["border"],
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
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", p["accent_soft"])],
        foreground=[("selected", p["accent_text"])],
    )

    style.configure(
        "Horizontal.TScale",
        background=p["surface"],
        troughcolor=p["border"],
    )
    style.configure(
        "Vertical.TScrollbar",
        background=p["surface_alt"],
        troughcolor=p["bg"],
        bordercolor=p["bg"],
        arrowcolor=p["fg_muted"],
    )
    return p
