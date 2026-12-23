"""Các widget bo tròn mượt (anti-aliased bằng Pillow) giúp giao diện sáng sạch, cân đối và thân thiện."""

import math
import time
import tkinter as tk
from typing import Callable, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageTk


def _draw_icon_on_rgba(draw: ImageDraw.ImageDraw, icon: str, cx: int, cy: int, size: int, color_rgba: Tuple[int, int, int, int]) -> None:
    """Vẽ icon vector mượt bằng Pillow (ở độ phân giải 3x) để hiển thị sắc nét chuẩn iOS."""
    s = size
    lw = max(2, int(round(s * 0.115)))
    if icon == "power":
        # Biểu tượng nút nguồn ⏻ chuẩn: vòng tròn hở phía trên + vạch đứng
        r = s * 0.40
        box = [cx - r, cy - r + s * 0.05, cx + r, cy + r + s * 0.05]
        draw.arc(box, start=-50, end=230, fill=color_rgba, width=lw)
        draw.line([cx, cy - r - s * 0.04, cx, cy + s * 0.02], fill=color_rgba, width=lw)
    elif icon == "speaker_off":
        # Biểu tượng loa chuẩn + dấu gạch chéo rõ nét
        # Thân loa (hình chữ nhật nhỏ bên trái)
        draw.rectangle([cx - s * 0.44, cy - s * 0.16, cx - s * 0.20, cy + s * 0.16], fill=color_rgba)
        # Miệng loa (hình thang mở rộng sang phải)
        cone = [
            (cx - s * 0.22, cy - s * 0.16),
            (cx + s * 0.08, cy - s * 0.40),
            (cx + s * 0.08, cy + s * 0.40),
            (cx - s * 0.22, cy + s * 0.16),
        ]
        draw.polygon(cone, fill=color_rgba)
        # Dấu X nhỏ sắc nét bên phải loa
        x0, x1 = cx + s * 0.20, cx + s * 0.46
        y0, y1 = cy - s * 0.13, cy + s * 0.13
        draw.line([x0, y0, x1, y1], fill=color_rgba, width=lw)
        draw.line([x0, y1, x1, y0], fill=color_rgba, width=lw)
    elif icon == "speaker_ring":
        # Loa đang kêu + 2 sóng âm rõ ràng
        draw.rectangle([cx - s * 0.44, cy - s * 0.16, cx - s * 0.20, cy + s * 0.16], fill=color_rgba)
        cone = [
            (cx - s * 0.22, cy - s * 0.16),
            (cx + s * 0.06, cy - s * 0.40),
            (cx + s * 0.06, cy + s * 0.40),
            (cx - s * 0.22, cy + s * 0.16),
        ]
        draw.polygon(cone, fill=color_rgba)
        draw.arc([cx - s * 0.02, cy - s * 0.24, cx + s * 0.28, cy + s * 0.24], start=-55, end=55, fill=color_rgba, width=max(2, lw - 1))
        draw.arc([cx + s * 0.06, cy - s * 0.40, cx + s * 0.48, cy + s * 0.40], start=-55, end=55, fill=color_rgba, width=max(2, lw - 1))
    elif icon == "dot":
        r = s * 0.28
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color_rgba)
    elif icon == "clock":
        r = s * 0.38
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color_rgba, width=lw)
        draw.line([cx, cy - r * 0.55, cx, cy], fill=color_rgba, width=lw)
        draw.line([cx, cy, cx + r * 0.45, cy + r * 0.25], fill=color_rgba, width=lw)
    elif icon == "pause":
        w_bar = max(3, int(s * 0.16))
        draw.rounded_rectangle([cx - s * 0.26, cy - s * 0.34, cx - s * 0.26 + w_bar, cy + s * 0.34], radius=w_bar // 2, fill=color_rgba)
        draw.rounded_rectangle([cx + s * 0.26 - w_bar, cy - s * 0.34, cx + s * 0.26, cy + s * 0.34], radius=w_bar // 2, fill=color_rgba)


def _render_rounded_rect(
    width: int,
    height: int,
    radius: int,
    fill: str,
    border: Optional[str] = None,
    border_width: int = 1,
    outer_bg: str = "#f3f6fa",
    icon: str = "",
    icon_color: str = "#ffffff",
    icon_center_x: Optional[int] = None,
    icon_size: int = 20,
) -> ImageTk.PhotoImage:
    """Vẽ hình chữ nhật bo tròn mượt (kèm icon vector sắc nét nếu có) bằng supersampling 3x."""
    w = max(8, int(width))
    h = max(8, int(height))
    scale = 3
    img = Image.new("RGBA", (w * scale, h * scale), _hex_to_rgb(outer_bg) + (255,))
    draw = ImageDraw.Draw(img)

    inset = max(0, (border_width * scale) // 2) if border else 0
    r = max(2, min(radius * scale, (min(w, h) * scale) // 2 - inset))
    box = [inset, inset, w * scale - 1 - inset, h * scale - 1 - inset]

    draw.rounded_rectangle(
        box,
        radius=r,
        fill=_hex_to_rgb(fill) + (255,),
        outline=_hex_to_rgb(border if border else fill) + (255,),
        width=border_width * scale if border else 0,
    )
    if icon:
        icx = int((icon_center_x if icon_center_x is not None else 28) * scale)
        icy = (h * scale) // 2
        _draw_icon_on_rgba(draw, icon, icx, icy, int(icon_size * scale), _hex_to_rgb(icon_color) + (255,))

    img_final = img.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(img_final)


class RoundedButton(tk.Canvas):
    """Nút bấm bo tròn mượt, hỗ trợ kích thước cố định cân đối hoặc tự giãn theo cột grid."""

    def __init__(
        self,
        parent,
        text: str = "",
        command: Optional[Callable[[], None]] = None,
        bg_color: str = "#0ea5e9",
        hover_color: str = "#0284c7",
        fg_color: str = "#ffffff",
        border_color: Optional[str] = None,
        border_width: int = 0,
        parent_bg: str = "#f3f6fa",
        width: int = 160,
        height: int = 44,
        radius: int = 12,
        font=("Segoe UI", 11, "bold"),
        cursor: str = "hand2",
        icon: str = "",
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor=cursor,
        )
        self._text = text
        self._command = command
        self._bg_color = bg_color
        self._hover_color = hover_color
        self._fg_color = fg_color
        self._border_color = border_color
        self._border_width = border_width
        self._parent_bg = parent_bg
        self._radius = radius
        self._font = font
        self._icon = icon
        self._cur_w = width
        self._cur_h = height
        self._hovered = False

        self._img_normal = None
        self._img_hover = None
        self._bg_item = None
        self._icon_items: List[int] = []
        self._text_item = None

        self._redraw()
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)

    def _redraw(self) -> None:
        w = max(20, int(self._cur_w))
        h = max(20, int(self._cur_h))

        # Xóa icon canvas cũ nếu còn
        for item_id in self._icon_items:
            self.delete(item_id)
        self._icon_items.clear()

        text_x = w // 2 + (14 if self._icon else 0)
        if self._text_item is None:
            self._text_item = self.create_text(
                text_x, h // 2, text=self._text, fill=self._fg_color, font=self._font
            )
        else:
            self.coords(self._text_item, text_x, h // 2)
            self.itemconfigure(self._text_item, text=self._text, fill=self._fg_color, font=self._font)

        icon_cx = None
        if self._icon:
            bbox = self.bbox(self._text_item)
            icon_cx = max(20, int(bbox[0] - 18)) if bbox else (w // 2 - 52)

        icon_sz = 23 if self._icon in ("speaker_off", "speaker_ring") else 21
        self._img_normal = _render_rounded_rect(
            w, h, self._radius, self._bg_color, self._border_color, self._border_width, self._parent_bg,
            icon=self._icon, icon_color=self._fg_color, icon_center_x=icon_cx, icon_size=icon_sz,
        )
        self._img_hover = _render_rounded_rect(
            w, h, self._radius, self._hover_color, self._border_color, self._border_width, self._parent_bg,
            icon=self._icon, icon_color=self._fg_color, icon_center_x=icon_cx, icon_size=icon_sz,
        )
        img = self._img_hover if self._hovered else self._img_normal
        if self._bg_item is None:
            self._bg_item = self.create_image(0, 0, image=img, anchor="nw")
            self.tag_lower(self._bg_item)
        else:
            self.itemconfigure(self._bg_item, image=img)
            self.tag_lower(self._bg_item)

    def _on_configure(self, event) -> None:
        if abs(event.width - self._cur_w) > 1 or abs(event.height - self._cur_h) > 1:
            self._cur_w = event.width
            self._cur_h = event.height
            self._redraw()

    def _on_enter(self, _event) -> None:
        self._hovered = True
        if self._img_hover:
            self.itemconfigure(self._bg_item, image=self._img_hover)

    def _on_leave(self, _event) -> None:
        self._hovered = False
        if self._img_normal:
            self.itemconfigure(self._bg_item, image=self._img_normal)

    def _on_click(self, _event) -> None:
        if self._command:
            self._command()

    def set_style(
        self,
        text: Optional[str] = None,
        bg_color: Optional[str] = None,
        hover_color: Optional[str] = None,
        fg_color: Optional[str] = None,
        border_color: Optional[str] = None,
        border_width: Optional[int] = None,
        icon: Optional[str] = None,
    ) -> None:
        changed = False
        if text is not None and text != self._text:
            self._text = text
            changed = True
        if bg_color is not None and bg_color != self._bg_color:
            self._bg_color = bg_color
            changed = True
        if hover_color is not None and hover_color != self._hover_color:
            self._hover_color = hover_color
            changed = True
        if fg_color is not None and fg_color != self._fg_color:
            self._fg_color = fg_color
            changed = True
        if border_color is not None and border_color != self._border_color:
            self._border_color = border_color
            changed = True
        if border_width is not None and border_width != self._border_width:
            self._border_width = border_width
            changed = True
        if icon is not None and icon != self._icon:
            self._icon = icon
            changed = True
        if changed:
            self._redraw()


class RoundedCheckOption(tk.Canvas):
    """Ô tích vuông bo tròn đẹp (dấu tích chữ V trắng sắc nét), có hỗ trợ trạng thái mờ khi khóa."""

    def __init__(
        self,
        parent,
        text: str = "",
        checked: bool = False,
        command: Optional[Callable[[], None]] = None,
        parent_bg: str = "#1c1c1e",
        box_bg: str = "#2c2c2e",
        border_color: str = "#48484a",
        active_color: str = "#30d158",
        text_color: str = "#f5f5f7",
        muted_color: str = "#636366",
        box_size: int = 24,
        font=("Segoe UI", 13, "bold"),
        width: int = 128,
        height: int = 38,
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._text = text
        self._checked = bool(checked)
        self._enabled = True
        self._command = command
        self._parent_bg = parent_bg
        self._box_bg = box_bg
        self._border = border_color
        self._active = active_color
        self._fg = text_color
        self._muted = muted_color
        self._box_sz = box_size
        self._font = font
        self._cw = width
        self._ch = height
        self._img_box = None
        self._img_item = None
        self._txt_item = None

        self._redraw()
        self.bind("<ButtonRelease-1>", self._on_click)

    def _make_box_img(self) -> ImageTk.PhotoImage:
        scale = 3
        s = self._box_sz * scale
        img = Image.new("RGBA", (s, s), _hex_to_rgb(self._parent_bg) + (255,))
        draw = ImageDraw.Draw(img)
        pad = 2 * scale
        r = 6 * scale

        if self._enabled:
            if self._checked:
                fill = _hex_to_rgb(self._active) + (255,)
                outline = fill
                check_col = (255, 255, 255, 255)
            else:
                fill = _hex_to_rgb(self._box_bg) + (255,)
                outline = _hex_to_rgb(self._border) + (255,)
                check_col = None
        else:
            dim_fill = _blend_rgb(_hex_to_rgb(self._parent_bg), _hex_to_rgb(self._box_bg), 0.65)
            dim_border = _blend_rgb(_hex_to_rgb(self._parent_bg), _hex_to_rgb(self._border), 0.65)
            fill = dim_fill + (255,)
            outline = dim_border + (255,)
            check_col = _hex_to_rgb(self._muted) + (255,) if self._checked else None

        draw.rounded_rectangle([pad, pad, s - 1 - pad, s - 1 - pad], radius=r, fill=fill, outline=outline, width=2 * scale)
        if check_col is not None:
            pts = [
                (s * 0.25, s * 0.52),
                (s * 0.43, s * 0.70),
                (s * 0.76, s * 0.32),
            ]
            draw.line(pts, fill=check_col, width=int(2.9 * scale), joint="curve")

        return ImageTk.PhotoImage(img.convert("RGB").resize((self._box_sz, self._box_sz), Image.Resampling.LANCZOS))

    def _redraw(self) -> None:
        self._img_box = self._make_box_img()
        cy = self._ch // 2
        bx = 4
        if self._img_item is None:
            self._img_item = self.create_image(bx, cy - self._box_sz // 2, image=self._img_box, anchor="nw")
        else:
            self.itemconfigure(self._img_item, image=self._img_box)

        txt_fg = self._fg if self._enabled else self._muted
        tx = bx + self._box_sz + 10
        if self._txt_item is None:
            self._txt_item = self.create_text(tx, cy, text=self._text, fill=txt_fg, font=self._font, anchor="w")
        else:
            self.itemconfigure(self._txt_item, text=self._text, fill=txt_fg)

        self.configure(cursor="hand2" if self._enabled else "arrow")

    def set_state(self, checked: bool, enabled: bool = True) -> None:
        nc, ne = bool(checked), bool(enabled)
        if nc != self._checked or ne != self._enabled:
            self._checked = nc
            self._enabled = ne
            self._redraw()

    def _on_click(self, _event=None) -> None:
        if self._enabled and self._command:
            self._command()


class SegmentedSwitch(tk.Canvas):
    """Công tắc 2 chế độ kiểu iOS (vd: Liên tục | Theo lịch), hỗ trợ làm mờ khi nút nguồn TẮT."""

    def __init__(
        self,
        parent,
        left_label: str = "Liên tục",
        right_label: str = "Theo lịch",
        left_value: str = "on",
        right_value: str = "schedule",
        selected_value: str = "on",
        command: Optional[Callable[[str], None]] = None,
        track_color: str = "#e5e7eb",
        active_left_color: str = "#34c759",
        active_right_color: str = "#0a84ff",
        text_color: str = "#1e293b",
        active_text_color: str = "#ffffff",
        muted_text_color: str = "#8e8e93",
        parent_bg: str = "#ffffff",
        width: int = 236,
        height: int = 38,
        font=("Segoe UI", 11, "bold"),
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._left_label = left_label
        self._right_label = right_label
        self._left_val = left_value
        self._right_val = right_value
        self._selected = selected_value if selected_value in (left_value, right_value) else left_value
        self._command = command
        self._track = track_color
        self._act_left = active_left_color
        self._act_right = active_right_color
        self._fg = text_color
        self._act_fg = active_text_color
        self._muted_fg = muted_text_color
        self._parent_bg = parent_bg
        self._sw_w = width
        self._sw_h = height
        self._font = font
        self._enabled = True

        self._img = None
        self._bg_item = None
        self._t_left = None
        self._t_right = None

        self._redraw()
        self.bind("<ButtonRelease-1>", self._on_click)

    def _redraw(self) -> None:
        scale = 3
        w, h = self._sw_w * scale, self._sw_h * scale
        pad = 3 * scale
        img = Image.new("RGB", (w, h), _hex_to_rgb(self._parent_bg))
        draw = ImageDraw.Draw(img)

        # Nền track bo tròn
        draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=_hex_to_rgb(self._track))

        half = w // 2
        is_left = (self._selected == self._left_val)
        if self._enabled:
            pill_color = self._act_left if is_left else self._act_right
        else:
            # Làm mờ nhẹ nhàng khi nút nguồn TẮT
            pill_color = _hex_to_rgb(self._track)
            bg_rgb = _hex_to_rgb(self._parent_bg)
            pill_color = "#{:02x}{:02x}{:02x}".format(*_blend_rgb(bg_rgb, pill_color, 0.55))

        if is_left:
            box = [pad, pad, half - pad // 2, h - 1 - pad]
        else:
            box = [half + pad // 2, pad, w - 1 - pad, h - 1 - pad]

        draw.rounded_rectangle(box, radius=(h - 2 * pad) // 2, fill=_hex_to_rgb(pill_color))
        self._img = ImageTk.PhotoImage(img.resize((self._sw_w, self._sw_h), Image.Resampling.LANCZOS))

        if self._bg_item is None:
            self._bg_item = self.create_image(0, 0, image=self._img, anchor="nw")
        else:
            self.itemconfigure(self._bg_item, image=self._img)

        if self._enabled:
            l_fg = self._act_fg if is_left else self._fg
            r_fg = self._act_fg if not is_left else self._fg
        else:
            l_fg = self._muted_fg
            r_fg = self._muted_fg

        cx_l = self._sw_w // 4
        cx_r = (self._sw_w * 3) // 4
        cy = self._sw_h // 2

        if self._t_left is None:
            self._t_left = self.create_text(cx_l, cy, text=self._left_label, fill=l_fg, font=self._font)
            self._t_right = self.create_text(cx_r, cy, text=self._right_label, fill=r_fg, font=self._font)
        else:
            self.itemconfigure(self._t_left, fill=l_fg)
            self.itemconfigure(self._t_right, fill=r_fg)

        self.configure(cursor="hand2" if self._enabled else "arrow")

    def set_state(self, selected_value: str, enabled: bool = True) -> None:
        new_sel = selected_value if selected_value in (self._left_val, self._right_val) else self._selected
        new_en = bool(enabled)
        if new_sel != self._selected or new_en != self._enabled:
            self._selected = new_sel
            self._enabled = new_en
            self._redraw()

    def _on_click(self, event) -> None:
        if not self._enabled:
            return
        clicked_val = self._left_val if event.x < (self._sw_w / 2) else self._right_val
        if clicked_val != self._selected:
            self._selected = clicked_val
            self._redraw()
            if self._command:
                self._command(clicked_val)


class RoundedCard(tk.Canvas):
    """Khung thẻ bo tròn mượt để bọc nội dung (KPI, status banner, card cài đặt)."""

    def __init__(
        self,
        parent,
        fill_color: str = "#ffffff",
        border_color: str = "#d8e2ee",
        border_width: int = 1,
        outer_bg: str = "#f3f6fa",
        radius: int = 16,
        pad_x: int = 20,
        pad_y: int = 16,
        height: int = 100,
    ):
        super().__init__(
            parent,
            height=height,
            bg=outer_bg,
            highlightthickness=0,
            bd=0,
        )
        self._fill = fill_color
        self._border = border_color
        self._bw = border_width
        self._outer = outer_bg
        self._radius = radius
        self._pad_x = pad_x
        self._pad_y = pad_y
        self._cur_w = 0
        self._cur_h = 0
        self._bg_img = None
        self._bg_item = None

        self.inner = tk.Frame(self, bg=fill_color)
        self._win_item = self.create_window(pad_x, pad_y, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._on_configure)

    def _redraw(self) -> None:
        w = max(40, int(self._cur_w))
        h = max(30, int(self._cur_h))
        self._bg_img = _render_rounded_rect(w, h, self._radius, self._fill, self._border, self._bw, self._outer)
        if self._bg_item is None:
            self._bg_item = self.create_image(0, 0, image=self._bg_img, anchor="nw")
            self.tag_lower(self._bg_item)
        else:
            self.itemconfigure(self._bg_item, image=self._bg_img)
        self.coords(self._win_item, self._pad_x, self._pad_y)
        self.itemconfigure(
            self._win_item,
            width=max(10, w - 2 * self._pad_x),
            height=max(10, h - 2 * self._pad_y),
        )

    def _on_configure(self, event) -> None:
        if abs(event.width - self._cur_w) > 1 or abs(event.height - self._cur_h) > 1:
            self._cur_w = event.width
            self._cur_h = event.height
            self._redraw()

    def set_colors(self, fill_color: str, border_color: str, outer_color: Optional[str] = None) -> None:
        new_outer = outer_color if outer_color is not None else self._outer
        if fill_color == self._fill and border_color == self._border and new_outer == self._outer:
            return
        self._fill = fill_color
        self._border = border_color
        if new_outer != self._outer:
            self._outer = new_outer
            self.configure(bg=new_outer)
        self.inner.configure(bg=fill_color)
        if self._cur_w > 0 and self._cur_h > 0:
            self._redraw()


class ToggleSwitch(tk.Canvas):
    """Công tắc gạt bo tròn hiện đại (rất dễ nhìn và thân thiện cho người không chuyên)."""

    def __init__(
        self,
        parent,
        variable: tk.BooleanVar,
        command: Optional[Callable[[bool], None]] = None,
        on_color: str = "#10b981",
        off_color: str = "#cbd5e1",
        knob_color: str = "#ffffff",
        parent_bg: str = "#ffffff",
        width: int = 58,
        height: int = 30,
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._var = variable
        self._command = command
        self._on_color = on_color
        self._off_color = off_color
        self._knob_color = knob_color
        self._parent_bg = parent_bg
        self._sw_w = width
        self._sw_h = height
        self._img_on = self._make_switch_img(True)
        self._img_off = self._make_switch_img(False)
        self._item = self.create_image(0, 0, image=self._img_on if variable.get() else self._img_off, anchor="nw")
        self.bind("<ButtonRelease-1>", self._toggle)
        self._var.trace_add("write", lambda *_: self.sync())

    def _make_switch_img(self, is_on: bool) -> ImageTk.PhotoImage:
        scale = 3
        w, h = self._sw_w * scale, self._sw_h * scale
        img = Image.new("RGB", (w, h), self._parent_bg)
        draw = ImageDraw.Draw(img)
        track = self._on_color if is_on else self._off_color
        draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=track)
        pad = 3 * scale
        d = h - 2 * pad
        x0 = (w - pad - d) if is_on else pad
        draw.ellipse([x0, pad, x0 + d, pad + d], fill=self._knob_color)
        return ImageTk.PhotoImage(img.resize((self._sw_w, self._sw_h), Image.Resampling.LANCZOS))

    def _toggle(self, _event=None) -> None:
        new_val = not bool(self._var.get())
        self._var.set(new_val)
        if self._command:
            self._command(new_val)

    def sync(self) -> None:
        self.itemconfigure(self._item, image=self._img_on if self._var.get() else self._img_off)


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    s = str(hex_color or "#ef4444").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    try:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except Exception:
        return 239, 68, 68


def _blend_rgb(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


class BlinkingDot(tk.Canvas):
    """Chấm tròn nhấp nháy mượt dịu mắt (pulse hoặc blink), dùng frame cache cực nhẹ CPU."""

    def __init__(
        self,
        parent,
        color: str = "#ef4444",
        size: int = 18,
        freq_hz: float = 0.8,
        style: str = "pulse",
        parent_bg: str = "#ffffff",
    ):
        pad = 4
        self._size = max(8, min(40, int(size)))
        self._canvas_sz = self._size + pad * 2
        super().__init__(
            parent,
            width=self._canvas_sz,
            height=self._canvas_sz,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
        )
        self._color = color
        self._freq_hz = max(0.2, min(3.0, float(freq_hz)))
        self._style = style if style in ("pulse", "blink") else "pulse"
        self._parent_bg = parent_bg
        self._active = True
        self._phase = 0.0
        self._last_tick_mono = time.monotonic()
        self._after_id: Optional[str] = None
        self._frames: List[ImageTk.PhotoImage] = []
        self._img_dim: Optional[ImageTk.PhotoImage] = None
        self._item = None

        self._rebuild_frames()
        self._tick()

    def _make_circle(self, rgb: Tuple[int, int, int], halo_rgb: Optional[Tuple[int, int, int]] = None) -> ImageTk.PhotoImage:
        scale = 3
        cs = self._canvas_sz * scale
        img = Image.new("RGB", (cs, cs), _hex_to_rgb(self._parent_bg))
        draw = ImageDraw.Draw(img)
        if halo_rgb is not None:
            draw.ellipse([1, 1, cs - 2, cs - 2], fill=halo_rgb)
        margin = (cs - self._size * scale) // 2
        draw.ellipse([margin, margin, cs - margin - 1, cs - margin - 1], fill=rgb)
        return ImageTk.PhotoImage(img.resize((self._canvas_sz, self._canvas_sz), Image.Resampling.LANCZOS))

    def _rebuild_frames(self) -> None:
        base_rgb = _hex_to_rgb(self._color)
        bg_rgb = _hex_to_rgb(self._parent_bg)
        self._frames = []
        steps = 12
        for i in range(steps):
            t = i / (steps - 1)  # 0 (mờ) -> 1 (sáng rõ)
            fill_rgb = _blend_rgb(bg_rgb, base_rgb, 0.22 + 0.78 * t)
            halo_rgb = _blend_rgb(bg_rgb, base_rgb, 0.16 * t) if t > 0.35 else None
            self._frames.append(self._make_circle(fill_rgb, halo_rgb))
        self._img_dim = self._make_circle(_blend_rgb(bg_rgb, base_rgb, 0.28), None)

        if self._item is None:
            self._item = self.create_image(0, 0, image=self._frames[-1], anchor="nw")
        else:
            self.itemconfigure(self._item, image=self._frames[-1])

    def configure_dot(
        self,
        color: Optional[str] = None,
        size: Optional[int] = None,
        freq_hz: Optional[float] = None,
        style: Optional[str] = None,
        active: Optional[bool] = None,
        parent_bg: Optional[str] = None,
    ) -> None:
        rebuild = False
        if color is not None and color != self._color:
            self._color = color
            rebuild = True
        if size is not None:
            new_sz = max(8, min(40, int(size)))
            if new_sz != self._size:
                self._size = new_sz
                self._canvas_sz = self._size + 8
                self.configure(width=self._canvas_sz, height=self._canvas_sz)
                rebuild = True
        if parent_bg is not None and parent_bg != self._parent_bg:
            self._parent_bg = parent_bg
            self.configure(bg=parent_bg)
            rebuild = True
        if freq_hz is not None:
            self._freq_hz = max(0.2, min(3.0, float(freq_hz)))
        if style is not None and style in ("pulse", "blink"):
            self._style = style
        if active is not None:
            self._active = bool(active)
        if rebuild:
            self._rebuild_frames()

    def _tick(self) -> None:
        try:
            if not self.winfo_exists():
                return
            now_mono = time.monotonic()
            dt = max(0.0, min(0.5, now_mono - self._last_tick_mono))
            self._last_tick_mono = now_mono

            if not self._active:
                if self._img_dim and self._item is not None:
                    self.itemconfigure(self._item, image=self._img_dim)
                self._after_id = self.after(180, self._tick)
                return

            self._phase = (self._phase + dt * self._freq_hz) % 1.0
            if self._style == "blink":
                idx = len(self._frames) - 1 if self._phase < 0.5 else 0
            else:
                # Sóng sin mượt 0 -> 1 -> 0 dịu mắt
                wave = (math.sin(self._phase * 2.0 * math.pi - math.pi / 2.0) + 1.0) / 2.0
                idx = int(round(wave * (len(self._frames) - 1)))
            if self._item is not None and self._frames:
                self.itemconfigure(self._item, image=self._frames[idx])
            self._after_id = self.after(55, self._tick)
        except Exception:
            try:
                self._after_id = self.after(200, self._tick)
            except Exception:
                pass

    def destroy(self) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        super().destroy()
