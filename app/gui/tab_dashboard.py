"""Tab 1: Tổng quan (KPI Cards, điều khiển nhanh & Nhật ký thời gian thực)."""

import threading
import tkinter as tk
from tkinter import ttk
from typing import Dict

from app.monitor_server import MonitorController


class DashboardTab(ttk.Frame):
    """Màn hình giám sát tổng quan & nhật ký hoạt động."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent, padding=12)
        self.controller = controller
        self.palette = palette
        self.auto_scroll_var = tk.BooleanVar(value=True)
        self.show_heartbeat_var = tk.BooleanVar(value=True)

        self._build_kpi_row()
        self._build_quick_actions()
        self._build_log_area()

    def _build_kpi_row(self) -> None:
        kpi_frame = ttk.Frame(self)
        kpi_frame.pack(fill="x", pady=(0, 12))
        for i in range(4):
            kpi_frame.columnconfigure(i, weight=1, uniform="kpi")

        self.lbl_waiting = self._make_kpi_card(kpi_frame, 0, "ĐANG CHỜ", "-- ca", "Chưa có tín hiệu")
        self.lbl_today = self._make_kpi_card(kpi_frame, 1, "HÔM NAY", "0 ca", "Telegram: 0 OK")
        self.lbl_scans = self._make_kpi_card(kpi_frame, 2, "LƯỢT QUÉT", "#0000", "Chưa quét")
        self.lbl_sound = self._make_kpi_card(kpi_frame, 3, "LOA PC", "Sẵn sàng", "Space / Esc tắt nhanh")

    def _make_kpi_card(self, parent, col: int, title: str, value: str, sub: str):
        card = tk.Frame(
            parent,
            bg=self.palette["surface"],
            highlightbackground=self.palette["border"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))

        tk.Label(
            card, text=title, bg=self.palette["surface"], fg=self.palette["fg_muted"],
            font=("Segoe UI", 11, "bold"), anchor="w",
        ).pack(fill="x")

        val_lbl = tk.Label(
            card, text=value, bg=self.palette["surface"], fg=self.palette["accent"],
            font=("Segoe UI", 24, "bold"), anchor="w",
        )
        val_lbl.pack(fill="x", pady=(6, 4))

        sub_lbl = tk.Label(
            card, text=sub, bg=self.palette["surface"], fg=self.palette["fg_muted"],
            font=("Segoe UI", 10), anchor="w",
        )
        sub_lbl.pack(fill="x")
        return val_lbl, sub_lbl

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

        ttk.Label(header, text="NHẬT KÝ HOẠT ĐỘNG", font=("Segoe UI", 12, "bold")).pack(side="left")

        ttk.Button(header, text="Xóa log", command=self.clear_logs).pack(side="right", padx=(8, 0))
        ttk.Checkbutton(header, text="Hiện quét", variable=self.show_heartbeat_var).pack(side="right", padx=8)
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
        self.log_text.insert("end", f"{message}\n", level if level in ("INFO", "HEARTBEAT", "SUCCESS", "WARNING", "ERROR", "NEW_CASE", "TELEGRAM") else "INFO")

        # Giới hạn tối đa 1500 dòng để giao diện luôn nhẹ mượt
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

    def refresh_kpis(self, snapshot: Dict, stats: Dict) -> None:
        w = snapshot["waiting_count"]
        self.lbl_waiting[0].configure(text=f"{w} ca" if w >= 0 else "-- ca")
        if snapshot["chrome_status"] == "connected":
            self.lbl_waiting[1].configure(text="Chrome đang quét ổn định")
        elif snapshot["chrome_status"] == "waiting":
            self.lbl_waiting[1].configure(text="Đang chờ tín hiệu từ Chrome...")
        else:
            self.lbl_waiting[1].configure(text=f"Mất kết nối ({snapshot['elapsed_sec']}s)")

        self.lbl_today[0].configure(text=f"{stats['today_patients']} ca")
        self.lbl_today[1].configure(text=f"Telegram: ✅ {stats['sent_ok']} | ❌ {stats['sent_fail']}")

        self.lbl_scans[0].configure(text=f"#{snapshot['total_scans']:04d}")
        self.lbl_scans[1].configure(text=f"Tín hiệu cuối: {snapshot['elapsed_sec']}s trước")

        if snapshot["is_alarm_playing"]:
            rem = snapshot["alarm_remaining_sec"]
            self.lbl_sound[0].configure(text=f"🔔 ĐANG KÊU ({rem}s)", fg=self.palette["danger"])
            self.lbl_sound[1].configure(text=snapshot["alarm_label"] or "Nhấn TẮT LOA hoặc Space")
        elif snapshot["is_muted"]:
            self.lbl_sound[0].configure(text="🔇 ĐÃ TẮT TIẾNG", fg=self.palette["warning"])
            self.lbl_sound[1].configure(text="Chỉ gửi tin nhắn Telegram")
        elif snapshot["snooze_remaining_sec"] > 0:
            s = snapshot["snooze_remaining_sec"]
            self.lbl_sound[0].configure(text=f"🌙 SNOOZE {s // 60}:{s % 60:02d}", fg=self.palette["warning"])
            self.lbl_sound[1].configure(text="Đang tạm tắt loa PC")
        elif snapshot["in_quiet_hours"]:
            self.lbl_sound[0].configure(text="🌙 GIỜ IM LẶNG", fg=self.palette["fg_muted"])
            self.lbl_sound[1].configure(text="Trong khung giờ nghỉ đã cài")
        else:
            self.lbl_sound[0].configure(text="🔊 Sẵn sàng", fg=self.palette["success"])
            self.lbl_sound[1].configure(text="Nhấn Space / Esc để tắt nhanh")

        if snapshot["is_muted"] or snapshot["snooze_remaining_sec"] > 0:
            self.btn_mute.configure(text="Mở lại loa")
        else:
            self.btn_mute.configure(text="Tắt loa")

    # ---------- Handlers ----------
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
