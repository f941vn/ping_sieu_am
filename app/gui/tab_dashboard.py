"""Tab 1: Trang Chính tối giản, chữ to, 3 công tắc đồng màu (Telegram / Loa liên tục / Loa ngắn N giây + Đọc tên)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict

from app.gui.widgets import RoundedCard, ToggleSwitch
from app.monitor_server import MonitorController


class DashboardTab(ttk.Frame):
    """Màn hình chính siêu gọn, thống nhất màu sắc công tắc và hiển thị rõ trạng thái đọc tên tiếng Việt."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent)
        self.controller = controller
        self.palette = palette

        self.tg_enabled_var = tk.BooleanVar(value=bool(self.controller.config.get("telegram_enabled", True)))
        snd_on = bool(self.controller.config.get("sound_enabled", True))
        mode = str(self.controller.config.get("sound_alert_mode", "continuous")).strip()
        self.snd_cont_var = tk.BooleanVar(value=(snd_on and mode != "short"))
        self.snd_short_var = tk.BooleanVar(value=(snd_on and mode == "short"))

        self._last_banner_key = None
        self._last_hints = (None, None, None, None)

        self._build_status_banner()
        self._build_simple_toggles()
        self.sync_toggles_from_config()

    def _build_status_banner(self) -> None:
        p = self.palette
        self.banner_card = RoundedCard(
            self,
            fill_color=p["warning_soft"],
            border_color=p["warning"],
            border_width=2,
            outer_bg=p["bg"],
            radius=20,
            pad_x=28,
            pad_y=14,
            height=150,
        )
        self.banner_card.pack(fill="both", expand=True, pady=(2, 12))
        inner = self.banner_card.inner

        left = tk.Frame(inner, bg=p["warning_soft"])
        left.pack(side="left", fill="x", expand=True, padx=(0, 22), anchor="center")
        self._banner_left = left

        self.lbl_banner_title = tk.Label(
            left,
            text="Đang chờ kết nối trang siêu âm...",
            bg=p["warning_soft"],
            fg=p["warning_text"],
            font=("Segoe UI", 22, "bold"),
            anchor="w",
        )
        self.lbl_banner_title.pack(fill="x", pady=(0, 8))

        self.lbl_banner_sub = tk.Label(
            left,
            text="Hãy mở Google Chrome và vào trang phòng siêu âm 4D.",
            bg=p["warning_soft"],
            fg=p["fg_muted"],
            font=("Segoe UI", 13),
            anchor="w",
            wraplength=680,
            justify="left",
        )
        self.lbl_banner_sub.pack(fill="x")

        self.waiting_card = RoundedCard(
            inner,
            fill_color=p["surface"],
            border_color=p["warning"],
            border_width=2,
            outer_bg=p["warning_soft"],
            radius=16,
            pad_x=22,
            pad_y=12,
            height=118,
        )
        self.waiting_card.configure(width=198)
        self.waiting_card.pack(side="right", anchor="center")

        w_inner = self.waiting_card.inner
        tk.Label(
            w_inner,
            text="ĐANG CHỜ",
            bg=p["surface"],
            fg=p["fg_muted"],
            font=("Segoe UI", 12, "bold"),
            anchor="center",
        ).pack(fill="x", pady=(0, 2))

        self.lbl_waiting = tk.Label(
            w_inner,
            text="-- ca",
            bg=p["surface"],
            fg=p["accent"],
            font=("Segoe UI", 34, "bold"),
            anchor="center",
        )
        self.lbl_waiting.pack(fill="x")

    def _make_toggle_row(self, parent, title_text: str, sub_text: str, var: tk.BooleanVar, on_toggle):
        """Tạo 1 hàng tùy chọn gọn đẹp: nhãn chữ to bấm được + trạng thái + ToggleSwitch đồng màu."""
        p = self.palette
        wrap = tk.Frame(parent, bg=p["surface"])
        wrap.pack(fill="x")

        top = tk.Frame(wrap, bg=p["surface"])
        top.pack(fill="x", pady=(0, 4))

        lbl_title = tk.Label(
            top,
            text=title_text,
            bg=p["surface"],
            fg=p["fg"],
            font=("Segoe UI", 15, "bold"),
            anchor="w",
            cursor="hand2",
        )
        lbl_title.pack(side="left")

        sw = ToggleSwitch(
            top,
            variable=var,
            command=on_toggle,
            on_color=p["ios_green"],   # Xanh lá iOS chuẩn cho cả 3 công tắc
            off_color=p["border"],
            parent_bg=p["surface"],
            width=64,
            height=32,
        )
        sw.pack(side="right", padx=(14, 0))

        lbl_state = tk.Label(
            top,
            text="Đang bật",
            bg=p["surface"],
            fg=p["ios_green_text"],
            font=("Segoe UI", 13, "bold"),
        )
        lbl_state.pack(side="right")

        lbl_sub = tk.Label(
            wrap,
            text=sub_text,
            bg=p["surface"],
            fg=p["fg_muted"],
            font=("Segoe UI", 12),
            anchor="w",
        )
        lbl_sub.pack(fill="x")

        def _click_label(_event=None):
            new_val = not bool(var.get())
            var.set(new_val)
            on_toggle(new_val)

        lbl_title.bind("<Button-1>", _click_label)
        return lbl_title, lbl_sub, lbl_state, sw

    def _build_simple_toggles(self) -> None:
        p = self.palette
        self.toggle_card = RoundedCard(
            self,
            fill_color=p["surface"],
            border_color=p["border"],
            border_width=1,
            outer_bg=p["bg"],
            radius=20,
            pad_x=30,
            pad_y=14,
            height=312,
        )
        self.toggle_card.pack(fill="both", expand=True, pady=(0, 2))
        inner = self.toggle_card.inner

        content = tk.Frame(inner, bg=p["surface"])
        content.pack(fill="x", expand=True, anchor="center")

        tk.Label(
            content,
            text="Tùy chọn nhận thông báo",
            bg=p["surface"],
            fg=p["fg"],
            font=("Segoe UI", 17, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        # 1. Gửi tin nhắn Telegram
        self.lbl_tg_title, self.lbl_tg_hint, self.lbl_tg_state, self.sw_telegram = self._make_toggle_row(
            content,
            "Gửi tin nhắn Telegram",
            "Nhận tin qua điện thoại khi có bệnh nhân mới.",
            self.tg_enabled_var,
            self._on_toggle_telegram,
        )

        tk.Frame(content, bg=p["border"], height=1).pack(fill="x", pady=10)

        # 2. Phát loa liên tục (+ Đọc tên nếu bật TTS)
        self.lbl_cont_title, self.lbl_cont_hint, self.lbl_cont_state, self.sw_cont = self._make_toggle_row(
            content,
            "Phát loa báo bệnh nhân liên tục trên máy tính",
            "Kêu liên tục cho tới khi bấm tắt hoặc ca rời danh sách chờ.",
            self.snd_cont_var,
            self._on_toggle_continuous,
        )

        tk.Frame(content, bg=p["border"], height=1).pack(fill="x", pady=10)

        # 3. Phát loa trong vòng N giây (+ Đọc tên nếu bật TTS)
        short_sec = max(1, int(self.controller.config.get("sound_short_duration_sec", 5)))
        self.lbl_short_title, self.lbl_short_hint, self.lbl_short_state, self.sw_short = self._make_toggle_row(
            content,
            f"Phát loa báo bệnh nhân trong vòng {short_sec} giây",
            f"Chỉ kêu nhẹ {short_sec} giây để không ồn phòng trực.",
            self.snd_short_var,
            self._on_toggle_short,
        )

    # ---------- Xử lý bật/tắt (lưu thẳng vào database.db) ----------
    def _on_toggle_telegram(self, enabled: bool) -> None:
        val = bool(enabled)
        self.controller.config.update({"telegram_enabled": val}, save_now=True)
        self.controller.log(
            "📨 Đã BẬT gửi tin nhắn Telegram (từ Trang Chính)." if val else "🔕 Đã TẮT gửi tin nhắn Telegram (từ Trang Chính).",
            "SUCCESS" if val else "WARNING",
        )
        self._refresh_toggle_texts()
        self.controller.notify_ui_refresh("state")

    def _on_toggle_continuous(self, enabled: bool) -> None:
        if enabled:
            self.snd_short_var.set(False)
            self.controller.config.update({"sound_enabled": True, "sound_alert_mode": "continuous"}, save_now=True)
            self.controller.log("🔊 Đã chọn chế độ: Phát loa báo bệnh nhân LIÊN TỤC.", "SUCCESS")
        else:
            if not self.snd_short_var.get():
                self.controller.config.update({"sound_enabled": False}, save_now=True)
                self.controller.sound.stop()
                self.controller.log("🔇 Đã TẮT phát loa báo bệnh nhân.", "WARNING")
        self._refresh_toggle_texts()
        self.controller.notify_ui_refresh("state")

    def _on_toggle_short(self, enabled: bool) -> None:
        short_sec = max(1, int(self.controller.config.get("sound_short_duration_sec", 5)))
        if enabled:
            self.snd_cont_var.set(False)
            self.controller.config.update({"sound_enabled": True, "sound_alert_mode": "short"}, save_now=True)
            self.controller.log(f"🔔 Đã chọn chế độ: Phát loa báo bệnh nhân trong vòng {short_sec} giây.", "SUCCESS")
        else:
            if not self.snd_cont_var.get():
                self.controller.config.update({"sound_enabled": False}, save_now=True)
                self.controller.sound.stop()
                self.controller.log("🔇 Đã TẮT phát loa báo bệnh nhân.", "WARNING")
        self._refresh_toggle_texts()
        self.controller.notify_ui_refresh("state")

    def _refresh_toggle_texts(self) -> None:
        p = self.palette
        tts_on = bool(self.controller.config.get("tts_enabled", False))
        short_sec = max(1, int(self.controller.config.get("sound_short_duration_sec", 5)))

        if tts_on:
            self.lbl_cont_title.configure(text="Phát loa báo bệnh nhân liên tục + Đọc tên")
            self.lbl_short_title.configure(text=f"Phát loa báo bệnh nhân trong vòng {short_sec} giây + Đọc tên")
        else:
            self.lbl_cont_title.configure(text="Phát loa báo bệnh nhân liên tục trên máy tính")
            self.lbl_short_title.configure(text=f"Phát loa báo bệnh nhân trong vòng {short_sec} giây")

        for var, lbl in [
            (self.tg_enabled_var, self.lbl_tg_state),
            (self.snd_cont_var, self.lbl_cont_state),
            (self.snd_short_var, self.lbl_short_state),
        ]:
            if var.get():
                lbl.configure(text="Đang bật", fg=p["ios_green_text"])
            else:
                lbl.configure(text="Đang tắt", fg=p["fg_muted"])

    def sync_toggles_from_config(self) -> None:
        tg_on = bool(self.controller.config.get("telegram_enabled", True))
        snd_on = bool(self.controller.config.get("sound_enabled", True))
        mode = str(self.controller.config.get("sound_alert_mode", "continuous")).strip()
        self.tg_enabled_var.set(tg_on)
        self.snd_cont_var.set(snd_on and mode != "short")
        self.snd_short_var.set(snd_on and mode == "short")
        self._refresh_toggle_texts()

    def _set_banner(self, fill: str, border: str, title: str, title_fg: str, sub: str, num_fg: str) -> None:
        key = (fill, border, title, title_fg, sub, num_fg)
        if key == self._last_banner_key:
            return
        self._last_banner_key = key

        self.banner_card.set_colors(fill, border)
        self._banner_left.configure(bg=fill)
        self.lbl_banner_title.configure(text=title, bg=fill, fg=title_fg)
        self.lbl_banner_sub.configure(text=sub, bg=fill)
        self.waiting_card.set_colors(self.palette["surface"], border, outer_color=fill)
        self.lbl_waiting.configure(fg=num_fg)

    def refresh_status(self, snapshot: Dict[str, Any], _stats: Dict[str, int] = None) -> None:
        p = self.palette

        w = snapshot["waiting_count"]
        w_text = f"{w} ca" if w >= 0 else "-- ca"
        if self.lbl_waiting.cget("text") != w_text:
            self.lbl_waiting.configure(text=w_text)

        tg_on = bool(snapshot.get("telegram_enabled", True))
        snd_on = bool(snapshot.get("sound_enabled", True))
        mode = str(snapshot.get("sound_alert_mode", "continuous")).strip()
        tts_on = bool(snapshot.get("tts_enabled", False))
        short_sec = max(1, int(snapshot.get("sound_short_duration_sec", 5)))

        if self.tg_enabled_var.get() != tg_on:
            self.tg_enabled_var.set(tg_on)
        if self.snd_cont_var.get() != (snd_on and mode != "short"):
            self.snd_cont_var.set(snd_on and mode != "short")
        if self.snd_short_var.get() != (snd_on and mode == "short"):
            self.snd_short_var.set(snd_on and mode == "short")
        self._refresh_toggle_texts()

        tg_sched_text = snapshot.get("telegram_schedule_text", "Gửi Telegram cả ngày")
        sched_text = snapshot.get("sound_schedule_text", "Sẵn sàng báo loa")
        tts_note = "  •  Có đọc tên tiếng Việt" if tts_on else ""

        h_tg = f"Nhận tin qua điện thoại  •  {tg_sched_text}."
        h_cont = f"Kêu liên tục tới khi tắt hoặc ca rời danh sách  •  {sched_text}{tts_note}."
        h_short = f"Chỉ kêu nhẹ {short_sec} giây{tts_note}  •  {sched_text}."
        hints_key = (h_tg, h_cont, h_short)
        if hints_key != self._last_hints:
            self._last_hints = hints_key
            self.lbl_tg_hint.configure(text=h_tg)
            self.lbl_cont_hint.configure(text=h_cont)
            self.lbl_short_hint.configure(text=h_short)

        if snapshot["is_alarm_playing"]:
            rem = snapshot["alarm_remaining_sec"]
            self._set_banner(
                p["danger_soft"], p["danger"],
                f"Có bệnh nhân mới — Đang kêu ({rem}s)",
                p["danger_text"],
                "Nhấn nút TẮT LOA NGAY ở góc phải trên hoặc phím Space để tắt chuông.",
                p["danger"],
            )
        elif not snapshot["is_bot_active"]:
            self._set_banner(
                p["warning_soft"], p["warning"],
                "Phần mềm đang tạm tắt (OFF)",
                p["warning_text"],
                "Hiện không báo loa và không gửi tin. Bấm nút ĐANG TẮT (OFF) để bật lại.",
                p["warning_text"],
            )
        elif snapshot["chrome_status"] == "waiting":
            self._set_banner(
                p["warning_soft"], p["warning"],
                "Đang chờ kết nối trang siêu âm...",
                p["warning_text"],
                "Hãy mở Google Chrome và vào trang danh sách chờ siêu âm 4D.",
                p["warning_text"],
            )
        elif snapshot["chrome_status"] == "disconnected":
            self._set_banner(
                p["danger_soft"], p["danger"],
                f"Mất kết nối trang siêu âm ({snapshot['elapsed_sec']}s)",
                p["danger_text"],
                "Vui lòng kiểm tra lại tab Chrome phòng siêu âm hoặc mạng internet.",
                p["danger"],
            )
        elif not snd_on:
            self._set_banner(
                p["accent_soft"], p["accent"],
                "Đang hoạt động — Loa đang tắt",
                p["accent_text"],
                "Bật lại một trong hai chế độ loa bên dưới nếu cần nghe chuông báo.",
                p["accent"],
            )
        elif snapshot["is_muted"]:
            self._set_banner(
                p["warning_soft"], p["warning"],
                "Đang hoạt động — Đã tắt tiếng loa",
                p["warning_text"],
                "Mở lại loa trong mục Nhật Ký khi cần.",
                p["warning_text"],
            )
        elif snapshot["snooze_remaining_sec"] > 0:
            s = snapshot["snooze_remaining_sec"]
            self._set_banner(
                p["warning_soft"], p["warning"],
                f"Tạm nghỉ loa ({s // 60}p{s % 60:02d}s)",
                p["warning_text"],
                "Hết thời gian tạm nghỉ loa sẽ tự động bật lại.",
                p["warning_text"],
            )
        elif not snapshot.get("sound_allowed", True):
            self._set_banner(
                p["accent_soft"], p["accent"],
                "Đang hoạt động — Chưa tới giờ báo loa",
                p["accent_text"],
                f"{sched_text}.",
                p["accent"],
            )
        else:
            mode_desc = f"chế độ kêu {short_sec} giây" if mode == "short" else "chế độ kêu liên tục"
            read_desc = " + đọc tên tiếng Việt" if tts_on else ""
            self._set_banner(
                p["success_soft"], p["success"],
                "Phần mềm đang hoạt động tốt",
                p["success_text"],
                f"Sẵn sàng báo bệnh nhân mới ({mode_desc}{read_desc}).",
                p["success_text"],
            )
