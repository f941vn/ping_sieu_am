"""Tab Nhật Ký kỹ thuật & công cụ kiểm tra nhanh (được tách khỏi Trang Chính cho gọn mắt)."""

import threading
import tkinter as tk
from tkinter import ttk
from typing import Dict

from app.monitor_server import MonitorController


class LogsTab(ttk.Frame):
    """Hiển thị nhật ký kỹ thuật thời gian thực và các nút kiểm tra nhanh cho người quản trị."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent, padding=12)
        self.controller = controller
        self.palette = palette
        self.auto_scroll_var = tk.BooleanVar(value=True)
        self.show_heartbeat_var = tk.BooleanVar(value=True)

        self._build_quick_actions()
        self._build_log_area()

    def _build_quick_actions(self) -> None:
        bar = tk.Frame(
            self,
            bg=self.palette["surface"],
            highlightbackground=self.palette["border"],
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        bar.pack(fill="x", pady=(0, 12))

        self.btn_mute = ttk.Button(bar, text="Tắt loa", command=self._toggle_mute)
        self.btn_mute.pack(side="left", padx=(0, 8))

        ttk.Button(bar, text="Nghỉ 15p", command=lambda: self._snooze(15)).pack(side="left", padx=4)
        ttk.Button(bar, text="Test loa", command=self._test_sound).pack(side="left", padx=4)
        ttk.Button(bar, text="Chụp màn hình", command=self._send_screenshot).pack(side="left", padx=4)
        ttk.Button(bar, text="Thử ca mới", style="Accent.TButton", command=self._simulate_case).pack(side="right")

    def _build_log_area(self) -> None:
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 6))

        ttk.Label(header, text="NHẬT KÝ KỸ THUẬT THỜI GIAN THỰC", font=("Segoe UI", 12, "bold")).pack(side="left")

        ttk.Button(header, text="Xóa log", command=self.clear_logs).pack(side="right", padx=(8, 0))
        ttk.Checkbutton(header, text="Hiện lượt quét", variable=self.show_heartbeat_var).pack(side="right", padx=8)
        ttk.Checkbutton(header, text="Tự cuộn", variable=self.auto_scroll_var).pack(side="right", padx=8)

        log_container = tk.Frame(
            self,
            bg=self.palette["log_bg"],
            highlightbackground=self.palette["border"],
            highlightthickness=1,
        )
        log_container.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(log_container)
        scrollbar.pack(side="right", fill="y")

        self.log_text = tk.Text(
            log_container,
            bg=self.palette["log_bg"],
            fg=self.palette["fg"],
            font=("Consolas", 11),
            wrap="word",
            state="disabled",
            relief="flat",
            padx=12,
            pady=10,
            yscrollcommand=scrollbar.set,
        )
        self.log_text.pack(fill="both", expand=True)
        scrollbar.config(command=self.log_text.yview)

        self.log_text.tag_configure("TIME", foreground=self.palette["fg_muted"])
        self.log_text.tag_configure("INFO", foreground=self.palette["fg"])
        self.log_text.tag_configure("HEARTBEAT", foreground=self.palette["fg_muted"])
        self.log_text.tag_configure("SUCCESS", foreground=self.palette["success"])
        self.log_text.tag_configure("WARNING", foreground=self.palette["warning"])
        self.log_text.tag_configure("ERROR", foreground=self.palette["danger"])
        self.log_text.tag_configure("NEW_CASE", foreground=self.palette["purple"], font=("Consolas", 11, "bold"))
        self.log_text.tag_configure("TELEGRAM", foreground=self.palette["accent"])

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
            self.btn_mute.configure(text="Mở lại loa")
        else:
            self.btn_mute.configure(text="Tắt loa")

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
