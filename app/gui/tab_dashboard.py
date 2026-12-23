"""Tab 1: Trang Chính tối giản, chữ to, 3 công tắc đồng màu (Telegram / Loa liên tục / Loa ngắn N giây + Đọc tên)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict

from app.gui.widgets import RoundedCard, RoundedCheckOption, ToggleSwitch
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
            pad_x=32,
            pad_y=20,
            height=196,
        )
        self.banner_card.pack(side="top", fill="both", expand=True, pady=(2, 12))
        inner = self.banner_card.inner

        left = tk.Frame(inner, bg=p["warning_soft"])
        left.pack(side="left", fill="x", expand=True, padx=(0, 26), anchor="center")
        self._banner_left = left

        self.lbl_banner_title = tk.Label(
            left,
            text="Đang chờ kết nối trang siêu âm...",
            bg=p["warning_soft"],
            fg=p["warning_text"],
            font=("Segoe UI", 26, "bold"),
            anchor="w",
        )
        self.lbl_banner_title.pack(fill="x", pady=(0, 10))

        self.lbl_banner_sub = tk.Label(
            left,
            text="Hãy mở Google Chrome và vào trang phòng siêu âm 4D.",
            bg=p["warning_soft"],
            fg=p["fg_muted"],
            font=("Segoe UI", 15),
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
            radius=18,
            pad_x=24,
            pad_y=12,
            height=138,
        )
        self.waiting_card.configure(width=224)
        self.waiting_card.pack(side="right", anchor="center")

        w_inner = self.waiting_card.inner
        tk.Label(
            w_inner,
            text="ĐANG CHỜ",
            bg=p["surface"],
            fg=p["fg_muted"],
            font=("Segoe UI", 13, "bold"),
            anchor="center",
        ).pack(fill="x", pady=(2, 2))

        self.lbl_waiting = tk.Label(
            w_inner,
            text="-- ca",
            bg=p["surface"],
            fg=p["accent"],
            font=("Segoe UI", 44, "bold"),
            anchor="center",
        )
        self.lbl_waiting.pack(fill="x")

    def _make_toggle_row(self, parent, grid_row: int, title_text: str, sub_text: str, var: tk.BooleanVar, on_toggle):
        """Tạo 1 hàng tùy chọn trong lưới 4 hàng đều hệt nhau, căn giữa dọc tuyệt đối."""
        p = self.palette
        slot = tk.Frame(parent, bg=p["surface"])
        slot.grid(row=grid_row, column=0, sticky="nsew")

        wrap = tk.Frame(slot, bg=p["surface"])
        wrap.pack(fill="x", expand=True, anchor="center", pady=2)

        # Pack right_col TRƯỚC để công tắc ToggleSwitch (62×32) KHÔNG BAO GIỜ bị cắt/ép dù chữ mô tả dài!
        right_col = tk.Frame(wrap, bg=p["surface"])
        right_col.pack(side="right", anchor="center", padx=(12, 0))

        lbl_state = tk.Label(
            right_col,
            text="Đang bật",
            bg=p["surface"],
            fg=p["ios_green_text"],
            font=("Segoe UI", 13, "bold"),
            width=8,
            anchor="e",
        )
        lbl_state.pack(side="left", padx=(0, 12))

        sw = ToggleSwitch(
            right_col,
            variable=var,
            command=on_toggle,
            on_color=p["ios_green"],
            off_color=p.get("switch_off", p["border"]),
            parent_bg=p["surface"],
            width=62,
            height=32,
        )
        sw.pack(side="left")

        text_col = tk.Frame(wrap, bg=p["surface"])
        text_col.pack(side="left", fill="x", expand=True)

        lbl_title = tk.Label(
            text_col,
            text=title_text,
            bg=p["surface"],
            fg=p["fg"],
            font=("Segoe UI", 15, "bold"),
            anchor="w",
            cursor="hand2",
        )
        lbl_title.pack(fill="x")

        lbl_sub = tk.Label(
            text_col,
            text=sub_text,
            bg=p["surface"],
            fg=p["fg_muted"],
            font=("Segoe UI", 13),
            anchor="w",
        )
        lbl_sub.pack(fill="x", pady=(1, 0))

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
            pad_x=28,
            pad_y=8,
            height=292,
        )
        self.toggle_card.pack(side="bottom", fill="x", pady=(0, 2), before=self.banner_card)
        inner = self.toggle_card.inner

        # Lưới 4 hàng ĐỀU NHAU, gọn gàng để nhường không gian cho khung hiển thị chính
        grid_wrap = tk.Frame(inner, bg=p["surface"])
        grid_wrap.pack(fill="both", expand=True)
        grid_wrap.columnconfigure(0, weight=1)
        for r in (0, 2, 4, 6):
            grid_wrap.rowconfigure(r, weight=1, uniform="opt_equal_row")

        # --- Hàng 1: Chế độ hoạt động (2 ô tích vuông chữ V: Liên tục / Theo lịch) ---
        r0 = tk.Frame(grid_wrap, bg=p["surface"])
        r0.grid(row=0, column=0, sticky="nsew")

        r0_wrap = tk.Frame(r0, bg=p["surface"])
        r0_wrap.pack(fill="x", expand=True, anchor="center", pady=2)

        # Pack r0_right TRƯỚC để 2 ô tích không bao giờ bị đẩy cắt khi thu nhỏ cửa sổ
        r0_right = tk.Frame(r0_wrap, bg=p["surface"])
        r0_right.pack(side="right", anchor="center", padx=(12, 0))

        r0_left = tk.Frame(r0_wrap, bg=p["surface"])
        r0_left.pack(side="left", fill="x", expand=True)

        self.lbl_mode_caption = tk.Label(
            r0_left,
            text="Chế độ hoạt động",
            bg=p["surface"],
            fg=p["fg"],
            font=("Segoe UI", 15, "bold"),
            anchor="w",
        )
        self.lbl_mode_caption.pack(fill="x")

        self.lbl_mode_sub = tk.Label(
            r0_left,
            text="Chọn báo mọi lúc 24/7 hoặc chỉ báo theo các khung giờ đã cài đặt.",
            bg=p["surface"],
            fg=p["fg_muted"],
            font=("Segoe UI", 13),
            anchor="w",
        )
        self.lbl_mode_sub.pack(fill="x", pady=(1, 0))

        init_active = self.controller.bot_mode if self.controller.bot_mode in ("on", "schedule") else getattr(self.controller, "_last_active_mode", "on")
        self.chk_mode_cont = RoundedCheckOption(
            r0_right,
            text="Liên tục",
            checked=(init_active == "on"),
            command=lambda: self._on_mode_switch("on"),
            parent_bg=p["surface"],
            box_bg=p["entry_bg"],
            border_color=p["border"],
            active_color=p["ios_green"],
            text_color=p["fg"],
            muted_color=p["fg_muted"],
            font=("Segoe UI", 14, "bold"),
            width=128,
            height=36,
        )
        self.chk_mode_cont.pack(side="left", padx=(0, 14))

        self.chk_mode_sched = RoundedCheckOption(
            r0_right,
            text="Theo lịch",
            checked=(init_active == "schedule"),
            command=lambda: self._on_mode_switch("schedule"),
            parent_bg=p["surface"],
            box_bg=p["entry_bg"],
            border_color=p["border"],
            active_color=p["accent"],
            text_color=p["fg"],
            muted_color=p["fg_muted"],
            font=("Segoe UI", 14, "bold"),
            width=134,
            height=36,
        )
        self.chk_mode_sched.pack(side="left")

        tk.Frame(grid_wrap, bg=p["border"], height=1).grid(row=1, column=0, sticky="ew")

        # --- Hàng 2: Gửi tin nhắn Telegram ---
        self.lbl_tg_title, self.lbl_tg_hint, self.lbl_tg_state, self.sw_telegram = self._make_toggle_row(
            grid_wrap, 2,
            "Gửi tin nhắn Telegram",
            "Nhận tin qua điện thoại khi có bệnh nhân mới.",
            self.tg_enabled_var,
            self._on_toggle_telegram,
        )

        tk.Frame(grid_wrap, bg=p["border"], height=1).grid(row=3, column=0, sticky="ew")

        # --- Hàng 3: Phát loa liên tục (+ Đọc tên nếu bật TTS) ---
        self.lbl_cont_title, self.lbl_cont_hint, self.lbl_cont_state, self.sw_cont = self._make_toggle_row(
            grid_wrap, 4,
            "Phát loa báo bệnh nhân liên tục trên máy tính",
            "Kêu liên tục cho tới khi bấm tắt hoặc ca rời danh sách chờ.",
            self.snd_cont_var,
            self._on_toggle_continuous,
        )

        tk.Frame(grid_wrap, bg=p["border"], height=1).grid(row=5, column=0, sticky="ew")

        # --- Hàng 4: Phát loa trong vòng N giây (+ Đọc tên nếu bật TTS) ---
        short_sec = max(1, int(self.controller.config.get("sound_short_duration_sec", 5)))
        self.lbl_short_title, self.lbl_short_hint, self.lbl_short_state, self.sw_short = self._make_toggle_row(
            grid_wrap, 6,
            f"Phát loa báo bệnh nhân trong vòng {short_sec} giây",
            f"Chỉ kêu nhẹ {short_sec} giây để không ồn phòng trực.",
            self.snd_short_var,
            self._on_toggle_short,
        )

    def _on_mode_switch(self, new_mode: str) -> None:
        if not self.controller.is_bot_active:
            return
        self.controller.set_bot_mode(new_mode, source="Công tắc Trang Chính")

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

        tg_sched_text = snapshot.get("telegram_schedule_text", "Gửi cả ngày")
        sched_text = snapshot.get("sound_schedule_text", "Sẵn sàng báo loa")
        bot_mode_val = snapshot.get("bot_mode", "on")
        short_tg_sched = "Gửi 24/7" if bot_mode_val == "on" else tg_sched_text
        short_snd_sched = "Bật 24/7" if bot_mode_val == "on" else sched_text
        tts_note = "  •  Đọc tên tiếng Việt" if tts_on else ""

        h_tg = f"Nhận tin qua điện thoại  •  {short_tg_sched}."
        h_cont = f"Kêu liên tục tới khi tắt / ca rời chờ  •  {short_snd_sched}{tts_note}."
        h_short = f"Chỉ kêu nhẹ {short_sec}s  •  {short_snd_sched}{tts_note}."
        hints_key = (h_tg, h_cont, h_short)
        if hints_key != self._last_hints:
            self._last_hints = hints_key
            self.lbl_tg_hint.configure(text=h_tg)
            self.lbl_cont_hint.configure(text=h_cont)
            self.lbl_short_hint.configure(text=h_short)

        # Cập nhật 2 ô tích vuông chữ V: Liên tục / Theo lịch (mờ & khóa khi nút nguồn ĐANG TẮT)
        bot_on = bool(snapshot.get("is_bot_active", True))
        disp_mode = snapshot.get("bot_mode", "on")
        if disp_mode not in ("on", "schedule"):
            disp_mode = snapshot.get("last_active_mode", "on")
        self.chk_mode_cont.set_state(checked=(disp_mode == "on"), enabled=bot_on)
        self.chk_mode_sched.set_state(checked=(disp_mode == "schedule"), enabled=bot_on)
        self.lbl_mode_caption.configure(
            fg=p["fg"] if bot_on else p["fg_muted"],
            text="Chế độ hoạt động" if bot_on else "Chế độ hoạt động (đang tắt nguồn)",
        )
        mode_sub_txt = (
            "Đang bật mọi lúc 24/7 — bỏ qua khung giờ loa & Telegram."
            if (bot_on and disp_mode == "on")
            else (
                "Đang chạy theo các khung giờ đã cài trong Âm Thanh & Cài Đặt."
                if (bot_on and disp_mode == "schedule")
                else "Bấm nút nguồn 'ĐANG TẮT' ở góc phải trên để mở lại chọn chế độ."
            )
        )
        if self.lbl_mode_sub.cget("text") != mode_sub_txt:
            self.lbl_mode_sub.configure(text=mode_sub_txt)

        if snapshot["is_alarm_playing"]:
            rem = snapshot["alarm_remaining_sec"]
            alarm_lbl = str(snapshot.get("alarm_label", "")).strip()
            lbl_low = alarm_lbl.lower()
            if "đăng xuất" in lbl_low or "ris" in lbl_low:
                self._set_banner(
                    p["danger_soft"], p["danger"],
                    f"Trang web bị đăng xuất — Đang kêu ({rem}s)",
                    p["danger_text"],
                    "Chưa tự đăng nhập lại được. Kiểm tra trình duyệt hoặc bấm TẮT LOA NGAY / Space.",
                    p["danger"],
                )
            elif "kết nối" in lbl_low or "chrome" in lbl_low:
                self._set_banner(
                    p["danger_soft"], p["danger"],
                    f"Mất kết nối trang trực — Đang kêu ({rem}s)",
                    p["danger_text"],
                    "Kiểm tra lại tab Google Chrome phòng trực hoặc bấm TẮT LOA NGAY / Space.",
                    p["danger"],
                )
            else:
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
                "Phần mềm đang tạm tắt",
                p["warning_text"],
                "Bấm nút nguồn 'ĐANG TẮT' ở góc phải trên để bật lại (công tắc Liên tục / Theo lịch đang khóa).",
                p["warning_text"],
            )
        elif snapshot.get("is_logged_out", False):
            l_el = int(snapshot.get("logout_elapsed_sec", 0))
            l_gr = int(snapshot.get("logout_grace_sec", 60))
            if snapshot.get("logout_alert_sent", False):
                self._set_banner(
                    p["danger_soft"], p["danger"],
                    f"Trang web bị đăng xuất ({l_el}s)",
                    p["danger_text"],
                    "Chưa tự đăng nhập lại được — vui lòng kiểm tra cửa sổ Chrome phòng trực.",
                    p["danger"],
                )
            else:
                rem_wait = max(0, l_gr - l_el)
                self._set_banner(
                    p["warning_soft"], p["warning"],
                    f"Đang kiểm chứng đăng xuất ({l_el}s/{l_gr}s)",
                    p["warning_text"],
                    f"Đang chờ trang web tự đăng nhập lại (còn {rem_wait}s trước khi báo động).",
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
                "Theo lịch — Chưa tới giờ báo loa",
                p["accent_text"],
                f"{sched_text}  •  Bấm nút 'THEO LỊCH' nếu muốn bật liên tục 24/7.",
                p["accent"],
            )
        else:
            mode_desc = f"kêu {short_sec} giây" if mode == "short" else "kêu liên tục"
            read_desc = " + đọc tên tiếng Việt" if tts_on else ""
            bot_mode = snapshot.get("bot_mode", "on")
            if bot_mode == "schedule":
                self._set_banner(
                    p["accent_soft"], p["accent"],
                    "Đang bật theo lịch — Trong giờ báo",
                    p["accent_text"],
                    f"{sched_text} ({mode_desc}{read_desc}).",
                    p["accent"],
                )
            else:
                self._set_banner(
                    p["success_soft"], p["success"],
                    "Phần mềm đang bật liên tục",
                    p["success_text"],
                    f"Báo mọi bệnh nhân mới 24/7 ({mode_desc}{read_desc}).",
                    p["success_text"],
                )
