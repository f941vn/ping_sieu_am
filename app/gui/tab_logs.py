"""Tab Nhật Ký kỹ thuật & công cụ kiểm tra nhanh (hàng nút bo tròn cân đối bằng nhau)."""

import threading
import tkinter as tk
from tkinter import ttk
from typing import Dict

from app.gui.widgets import RoundedButton, RoundedCard
from app.monitor_server import MonitorController


class LogsTab(ttk.Frame):
    """Hiển thị nhật ký kỹ thuật thời gian thực và các nút kiểm tra nhanh cho người quản trị."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent)
        self.controller = controller
        self.palette = palette
        self.auto_scroll_var = tk.BooleanVar(value=True)
        self.show_heartbeat_var = tk.BooleanVar(value=True)

        self._build_quick_actions()
        self._build_log_area()

    def _build_quick_actions(self) -> None:
        p = self.palette
        card = RoundedCard(
            self,
            fill_color=p["surface"],
            border_color=p["border"],
            border_width=1,
            outer_bg=p["bg"],
            radius=14,
            pad_x=14,
            pad_y=10,
            height=62,
        )
        card.pack(fill="x", pady=(2, 12))
        bar = card.inner

        for col in range(5):
            bar.columnconfigure(col, weight=1, uniform="log_act")

        self.btn_mute = RoundedButton(
            bar, text="Tắt loa", command=self._toggle_mute,
            bg_color=p["surface_alt"], hover_color=p["border"], fg_color=p["fg"],
            parent_bg=p["surface"], width=150, height=40, radius=11, font=("Segoe UI", 10, "bold"),
        )
        self.btn_mute.grid(row=0, column=0, sticky="ew", padx=4)

        RoundedButton(
            bar, text="Nghỉ 15 phút", command=lambda: self._snooze(15),
            bg_color=p["surface_alt"], hover_color=p["border"], fg_color=p["fg"],
            parent_bg=p["surface"], width=150, height=40, radius=11, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=1, sticky="ew", padx=4)

        RoundedButton(
            bar, text="Test loa", command=self._test_sound,
            bg_color=p["surface_alt"], hover_color=p["border"], fg_color=p["fg"],
            parent_bg=p["surface"], width=150, height=40, radius=11, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=2, sticky="ew", padx=4)

        RoundedButton(
            bar, text="Chụp màn hình", command=self._send_screenshot,
            bg_color=p["surface_alt"], hover_color=p["border"], fg_color=p["fg"],
            parent_bg=p["surface"], width=150, height=40, radius=11, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=3, sticky="ew", padx=4)

        RoundedButton(
            bar, text="Thử ca mới", command=self._simulate_case,
            bg_color=p["accent"], hover_color=p["accent_hover"], fg_color="#ffffff",
            parent_bg=p["surface"], width=150, height=40, radius=11, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=4, sticky="ew", padx=4)

    def _build_log_area(self) -> None:
        p = self.palette
        header = tk.Frame(self, bg=p["bg"])
        header.pack(fill="x", pady=(0, 6))

        tk.Label(
            header, text="Nhật ký kỹ thuật thời gian thực",
            bg=p["bg"], fg=p["fg"], font=("Segoe UI", 12, "bold"),
        ).pack(side="left")

        RoundedButton(
            header, text="Xóa log", command=self.clear_logs,
            bg_color=p["surface"], hover_color=p["surface_alt"], fg_color=p["fg"],
            border_color=p["border"], border_width=1, parent_bg=p["bg"],
            width=110, height=34, radius=10, font=("Segoe UI", 10, "bold"),
        ).pack(side="right", padx=(10, 0))

        ttk.Checkbutton(
            header, text="Hiện lượt quét", variable=self.show_heartbeat_var,
            style="Bg.TCheckbutton",
        ).pack(side="right", padx=10)

        ttk.Checkbutton(
            header, text="Tự cuộn", variable=self.auto_scroll_var,
            style="Bg.TCheckbutton",
        ).pack(side="right", padx=6)

        log_container = tk.Frame(
            self,
            bg=p["log_bg"],
            highlightbackground=p["border"],
            highlightthickness=1,
        )
        log_container.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(log_container)
        scrollbar.pack(side="right", fill="y")

        self.log_text = tk.Text(
            log_container,
            bg=p["log_bg"],
            fg=p["fg"],
            font=("Consolas", 11),
            wrap="word",
            state="disabled",
            relief="flat",
            padx=14,
            pady=12,
            yscrollcommand=scrollbar.set,
        )
        self.log_text.pack(fill="both", expand=True)
        scrollbar.config(command=self.log_text.yview)

        self.log_text.tag_configure("TIME", foreground=p["fg_muted"])
        self.log_text.tag_configure("INFO", foreground=p["fg"])
        self.log_text.tag_configure("HEARTBEAT", foreground=p["fg_muted"])
        self.log_text.tag_configure("SUCCESS", foreground=p["success_text"])
        self.log_text.tag_configure("WARNING", foreground=p["warning_text"])
        self.log_text.tag_configure("ERROR", foreground=p["danger_text"])
        self.log_text.tag_configure("NEW_CASE", foreground=p["purple"], font=("Consolas", 11, "bold"))
        self.log_text.tag_configure("TELEGRAM", foreground=p["accent_text"])

    def append_log(self, timestamp: str, level: str, message: str) -> None:
        if level == "HEARTBEAT" and not self.show_heartbeat_var.get():
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{timestamp}] ", "TIME")
        tag = level if level in ("INFO", "HEARTBEAT", "SUCCESS", "WARNING", "ERROR", "NEW_CASE", "TELEGRAM") else "INFO"
        self.log_text.insert("end", f"{message}\n", tag)

        line_count = int(self.log_text.index("end-1c").split(".")[0])
        if line_count > 1500:
            self.log_text.delete("1.0", f"{line_count - 1200}.0")

        self.log_text.configure(state="disabled")
        if self.auto_scroll_var.get():
            self.log_text.see("end")

    def clear_logs(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def refresh_status(self, snapshot: Dict) -> None:
        if snapshot["is_muted"] or snapshot["snooze_remaining_sec"] > 0:
            self.btn_mute.set_style(text="Mở lại loa")
        else:
            self.btn_mute.set_style(text="Tắt loa")

    def _toggle_mute(self) -> None:
        if self.controller.sound.is_manual_muted() or self.controller.sound.get_snooze_remaining_sec() > 0:
            self.controller.sound.set_manual_mute(False)
            self.controller.sound.cancel_snooze()
            self.controller.log("🔊 Đã mở lại loa PC.", "SUCCESS")
        else:
            self.controller.sound.set_manual_mute(True)
            self.controller.log("🔇 Đã tắt tiếng loa PC (Telegram vẫn hoạt động).", "WARNING")
        self.controller.notify_ui_refresh("state")

    def _snooze(self, mins: int) -> None:
        self.controller.sound.snooze(mins)
        self.controller.log(f"🌙 Đã tạm tắt loa PC trong {mins} phút (Snooze).", "WARNING")
        self.controller.notify_ui_refresh("state")

    def _test_sound(self) -> None:
        self.controller.trigger_sound_for_event("test", label="Kiểm tra loa", force=True)
        self.controller.log("🔊 Đang phát âm thanh kiểm tra loa...", "INFO")
        self.controller.notify_ui_refresh("state")

    def _send_screenshot(self) -> None:
        self.controller.log("📸 Đang chụp màn hình và gửi qua Telegram...", "TELEGRAM")

        def _job():
            ok = self.controller.telegram.send_screenshot(
                f"📸 Ảnh chụp màn hình thủ công lúc {self.controller.get_now_full()}",
                force=True,
            )
            if ok:
                self.controller.log("✔ Đã gửi ảnh chụp màn hình tới Telegram!", "SUCCESS")
            else:
                self.controller.log("✖ Gửi ảnh chụp màn hình thất bại!", "ERROR")

        threading.Thread(target=_job, daemon=True).start()

    def _simulate_case(self) -> None:
        self.controller.simulate_new_patient()
