"""Tab Nhật Ký: lọc 'Sự kiện' (ẩn quét tốt), tự động cắt riêng log quét tốt, phân chia & xem theo ngày."""

import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Tuple

from app.gui.widgets import RoundedButton, RoundedCard
from app.monitor_server import MonitorController

MAX_HEARTBEAT_LINES = 300


class LogsTab(ttk.Frame):
    """Hiển thị nhật ký có lọc Sự kiện, giữ lại sự kiện quan trọng theo ngày và tự dọn log quét tốt."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent)
        self.controller = controller
        self.palette = palette
        self.auto_scroll_var = tk.BooleanVar(value=True)
        self.events_only_var = tk.BooleanVar(value=False)  # Nút tích "Sự kiện": lọc bỏ quét tốt
        self.date_filter_var = tk.StringVar(value="Hôm nay")

        # Lưu tạm heartbeat trong RAM (giới hạn MAX_HEARTBEAT_LINES — không bao giờ làm mất sự kiện DB)
        self._recent_heartbeats: List[Tuple[str, str, str]] = []  # (date, time, message)
        self._heartbeat_display_count = 0

        self._build_quick_actions()
        self._build_log_area()
        self.refresh_date_choices()
        self.reload_logs()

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
        card.pack(fill="x", pady=(2, 10))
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
            header, text="Nhật ký",
            bg=p["bg"], fg=p["fg"], font=("Segoe UI", 12, "bold"),
        ).pack(side="left", padx=(0, 12))

        tk.Label(
            header, text="Ngày:",
            bg=p["bg"], fg=p["fg_muted"], font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 4))

        self.cb_date = ttk.Combobox(
            header,
            textvariable=self.date_filter_var,
            values=["Hôm nay", "Tất cả ngày"],
            state="readonly",
            width=14,
        )
        self.cb_date.pack(side="left", padx=(0, 10))
        self.cb_date.bind("<<ComboboxSelected>>", lambda _e: self.reload_logs())

        RoundedButton(
            header, text="Reset", command=self.reset_console_logs,
            bg_color=p["danger"], hover_color=p["danger_dark"], fg_color="#ffffff",
            parent_bg=p["bg"], width=86, height=34, radius=10, font=("Segoe UI", 10, "bold"),
        ).pack(side="right", padx=(8, 0))

        RoundedButton(
            header, text="Làm mới", command=self._refresh_all,
            bg_color=p["surface"], hover_color=p["surface_alt"], fg_color=p["fg"],
            border_color=p["border"], border_width=1, parent_bg=p["bg"],
            width=92, height=34, radius=10, font=("Segoe UI", 10, "bold"),
        ).pack(side="right", padx=(8, 0))

        RoundedButton(
            header, text="Xóa quét tốt", command=self.clear_heartbeats,
            bg_color=p["surface"], hover_color=p["surface_alt"], fg_color=p["fg"],
            border_color=p["border"], border_width=1, parent_bg=p["bg"],
            width=112, height=34, radius=10, font=("Segoe UI", 10, "bold"),
        ).pack(side="right", padx=(8, 0))

        ttk.Checkbutton(
            header,
            text="Ẩn quét tốt",
            variable=self.events_only_var,
            style="Bg.TCheckbutton",
            command=self.reload_logs,
        ).pack(side="right", padx=8)

        ttk.Checkbutton(
            header,
            text="Tự cuộn",
            variable=self.auto_scroll_var,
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
        self.log_text.tag_configure("DATE_HDR", foreground=p["accent_text"], font=("Segoe UI", 11, "bold"))
        self.log_text.tag_configure("INFO", foreground=p["fg"])
        self.log_text.tag_configure("HEARTBEAT", foreground=p["fg_muted"])
        self.log_text.tag_configure("SUCCESS", foreground=p["success_text"])
        self.log_text.tag_configure("WARNING", foreground=p["warning_text"])
        self.log_text.tag_configure("ERROR", foreground=p["danger_text"])
        self.log_text.tag_configure("NEW_CASE", foreground=p["purple"], font=("Consolas", 11, "bold"))
        self.log_text.tag_configure("TELEGRAM", foreground=p["accent_text"])

    def refresh_date_choices(self) -> None:
        dates = self.controller.db.get_event_log_dates()
        values = ["Hôm nay", "Tất cả ngày"] + dates
        cur = self.date_filter_var.get()
        self.cb_date.configure(values=values)
        if cur not in values:
            self.date_filter_var.set("Hôm nay")

    def _get_selected_date_key(self) -> Tuple[str, bool]:
        """Trả về (log_date_filter, is_viewing_today)."""
        today_str = time.strftime("%Y-%m-%d")
        val = self.date_filter_var.get().strip()
        if val == "Hôm nay":
            return today_str, True
        if val == "Tất cả ngày":
            return "", True
        return val, (val == today_str)

    def _insert_line(self, ts_label: str, level: str, message: str) -> None:
        tag = level if level in ("INFO", "HEARTBEAT", "SUCCESS", "WARNING", "ERROR", "NEW_CASE", "TELEGRAM") else "INFO"
        self.log_text.insert("end", f"[{ts_label}] ", "TIME")
        self.log_text.insert("end", f"{message}\n", tag)

    def reload_logs(self) -> None:
        """Tải lại nhật ký theo bộ lọc Ngày và nút tích 'Sự kiện'."""
        date_key, includes_today = self._get_selected_date_key()
        events_only = bool(self.events_only_var.get())
        show_date_headers = (date_key == "")

        rows: List[Dict[str, Any]] = self.controller.db.get_event_logs(log_date=date_key, limit=2500)

        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self._heartbeat_display_count = 0

        last_date = ""
        if not rows and (events_only or not includes_today or not self._recent_heartbeats):
            self.log_text.insert("end", "Chưa có sự kiện nào trong ngày này.\n", "TIME")
        else:
            for r in rows:
                r_date = str(r.get("log_date", ""))
                created = str(r.get("created_at", ""))
                r_time = created[11:19] if len(created) >= 19 else created
                if show_date_headers and r_date != last_date:
                    self.log_text.insert("end", f"\n——— NGÀY {r_date} ———\n", "DATE_HDR")
                    last_date = r_date
                self._insert_line(r_time, str(r.get("level", "INFO")), str(r.get("message", "")))

            # Khi không tích "Sự kiện" và đang xem Hôm nay / Tất cả -> hiện kèm các dòng quét tốt gần nhất
            if not events_only and includes_today and self._recent_heartbeats:
                today_str = time.strftime("%Y-%m-%d")
                if show_date_headers and last_date != today_str:
                    self.log_text.insert("end", f"\n——— NGÀY {today_str} (Quét gần nhất) ———\n", "DATE_HDR")
                for _d, t_str, msg in self._recent_heartbeats:
                    self._insert_line(t_str, "HEARTBEAT", msg)
                    self._heartbeat_display_count += 1

        self.log_text.configure(state="disabled")
        if self.auto_scroll_var.get():
            self.log_text.see("end")

    def append_log(self, timestamp: str, level: str, message: str) -> None:
        lvl = str(level or "INFO").upper()
        today_str = time.strftime("%Y-%m-%d")

        if lvl == "HEARTBEAT":
            # Chỉ lưu tối đa MAX_HEARTBEAT_LINES dòng quét tốt trong RAM
            self._recent_heartbeats.append((today_str, timestamp, message))
            if len(self._recent_heartbeats) > MAX_HEARTBEAT_LINES:
                self._recent_heartbeats = self._recent_heartbeats[-MAX_HEARTBEAT_LINES:]
            # Nếu đang bật lọc "Sự kiện" -> bỏ qua không hiển thị
            if self.events_only_var.get():
                return
            _, includes_today = self._get_selected_date_key()
            if not includes_today:
                return
            # Tự động dọn màn hình nếu quá nhiều dòng heartbeat (giữ nguyên toàn bộ sự kiện quan trọng)
            self._heartbeat_display_count += 1
            if self._heartbeat_display_count > MAX_HEARTBEAT_LINES + 50:
                self.reload_logs()
                return
        else:
            # Sự kiện quan trọng: luôn hiển thị nếu đang xem hôm nay / tất cả
            _, includes_today = self._get_selected_date_key()
            if not includes_today:
                return

        self.log_text.configure(state="normal")
        self._insert_line(timestamp, lvl, message)
        self.log_text.configure(state="disabled")
        if self.auto_scroll_var.get():
            self.log_text.see("end")

    def clear_heartbeats(self) -> None:
        """Chỉ xóa các dòng quét tốt (HEARTBEAT) — toàn bộ sự kiện quan trọng vẫn được giữ nguyên trong DB."""
        self._recent_heartbeats.clear()
        self._heartbeat_display_count = 0
        self.reload_logs()

    def reset_console_logs(self) -> None:
        """Dọn sạch hoàn toàn console & xóa event_logs của ngày đang chọn (hoặc toàn bộ). Không xóa danh sách bệnh nhân."""
        date_key, includes_today = self._get_selected_date_key()
        label = self.date_filter_var.get().strip()
        if not messagebox.askyesno(
            "Xác nhận Reset nhật ký",
            f"Bạn có muốn dọn sạch toàn bộ nhật ký ({label}) không?\n"
            f"(Danh sách bệnh nhân trong cơ sở dữ liệu vẫn được giữ nguyên.)",
        ):
            return
        deleted = self.controller.db.clear_event_logs(log_date=date_key)
        if includes_today:
            self._recent_heartbeats.clear()
            self._heartbeat_display_count = 0
        self.refresh_date_choices()
        self.reload_logs()
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.insert("end", f"Đã dọn sạch nhật ký ({deleted} sự kiện đã xóa).\n", "TIME")
        self.log_text.configure(state="disabled")

    def clear_logs(self) -> None:
        self.clear_heartbeats()

    def _refresh_all(self) -> None:
        self.refresh_date_choices()
        self.reload_logs()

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
        # Chạy trên luồng nền để không bao giờ gây khựng giao diện khi bấm Thử ca mới
        threading.Thread(target=self.controller.simulate_new_patient, daemon=True).start()
