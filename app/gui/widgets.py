"""Các widget bo tròn mượt (anti-aliased bằng Pillow) giúp giao diện sáng sạch, cân đối và thân thiện."""

import math
import time
import tkinter as tk
from typing import Callable, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageTk


def _render_rounded_rect(
    width: int,
    height: int,
    radius: int,
    fill: str,
    border: Optional[str] = None,
    border_width: int = 1,
    outer_bg: str = "#f3f6fa",
) -> ImageTk.PhotoImage:
    """Vẽ hình chữ nhật bo tròn mượt bằng supersampling 3x."""
    w = max(8, int(width))
    h = max(8, int(height))
    scale = 3
    img = Image.new("RGB", (w * scale, h * scale), outer_bg)
    draw = ImageDraw.Draw(img)

    inset = max(0, (border_width * scale) // 2) if border else 0
    r = max(2, min(radius * scale, (min(w, h) * scale) // 2 - inset))
    box = [inset, inset, w * scale - 1 - inset, h * scale - 1 - inset]

    draw.rounded_rectangle(
        box,
        radius=r,
        fill=fill,
        outline=border if border else fill,
        width=border_width * scale if border else 0,
    )
    img_final = img.resize((w, h), Image.Resampling.LANCZOS)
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
        self._cur_w = width
        self._cur_h = height
        self._hovered = False

        self._img_normal = None
        self._img_hover = None
        self._bg_item = None
        self._text_item = None

        self._redraw()
        self.bind("<Configure>", self._on_configure)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)

    def _redraw(self) -> None:
        w = max(20, int(self._cur_w))
        h = max(20, int(self._cur_h))
        self._img_normal = _render_rounded_rect(
            w, h, self._radius, self._bg_color, self._border_color, self._border_width, self._parent_bg
        )
        self._img_hover = _render_rounded_rect(
            w, h, self._radius, self._hover_color, self._border_color, self._border_width, self._parent_bg
        )
        img = self._img_hover if self._hovered else self._img_normal
        if self._bg_item is None:
            self._bg_item = self.create_image(0, 0, image=img, anchor="nw")
        else:
            self.itemconfigure(self._bg_item, image=img)

        if self._text_item is None:
            self._text_item = self.create_text(
                w // 2, h // 2, text=self._text, fill=self._fg_color, font=self._font
            )
        else:
            self.coords(self._text_item, w // 2, h // 2)
            self.itemconfigure(self._text_item, text=self._text, fill=self._fg_color, font=self._font)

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
        if changed:
            self._redraw()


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
