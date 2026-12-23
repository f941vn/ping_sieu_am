"""Cửa sổ chính Tkinter cho ứng dụng Ping Siêu Âm 4D (giao diện sáng, nút bo tròn cân đối)."""

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List, Tuple

from app import __app_name__, __version__
from app.config_manager import ConfigManager
from app.gui.tab_dashboard import DashboardTab
from app.gui.tab_help import HelpTab
from app.gui.tab_logs import LogsTab
from app.gui.tab_patients import PatientsTab
from app.gui.tab_settings import SettingsTab
from app.gui.tab_sound import SoundTab
from app.gui.theme import apply_ttk_theme
from app.gui.widgets import BlinkingDot, RoundedButton, RoundedCard
from app.monitor_server import MonitorController


class MainWindow:
    """Cửa sổ chính quản lý Header bo tròn, thanh Tab đều nhau, các trang chức năng & hẹn tự thoát."""

    def __init__(self, config: ConfigManager, controller: MonitorController):
        self.config = config
        self.controller = controller
        self._flash_toggle = False
        self._is_closing = False
        self._active_tab_key = "dashboard"
        self._nav_buttons: Dict[str, RoundedButton] = {}
        self._tabs: Dict[str, ttk.Frame] = {}
        self._pending_logs: List[Tuple[str, str, str]] = []
        self._tab_warmup_queue: List[str] = []
        self.tab_dashboard = None
        self.tab_patients = None
        self.tab_logs = None
        self.tab_sound = None
        self.tab_settings = None
        self.tab_help = None

        self.root = tk.Tk()
        self._apply_window_title()
        self._apply_window_geometry()
        self.root.minsize(920, 660)
        self.root.attributes("-topmost", bool(self.config.get("always_on_top", False)))

        self.palette: Dict[str, str] = {}
        self.container = None

        self._build_interface(self.config.get("theme", "light"), defer_hidden_tabs=True)
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if bool(self.config.get("start_minimized", False)):
            self.root.iconify()

        self._refresh_header_and_kpis()

        # Vẽ xong Trang Chính ngay lập tức, sau đó mới khởi chạy dịch vụ nền & tạo dần các tab ẩn
        self.root.after(15, self._start_backend_async)
        self.root.after(40, self._warmup_next_hidden_tab)
        self.root.after(150, self._poll_events)
        self.root.after(1000, self._periodic_status_tick)

    def _start_backend_async(self) -> None:
        if self._is_closing:
            return
        self.controller.start(run_async=True)
        self._refresh_header_and_kpis()

    def _apply_window_title(self) -> None:
        custom_wt = str(self.config.get("window_title", "")).strip()
        if custom_wt:
            self.root.title(custom_wt)
        else:
            self.root.title(f"{__app_name__} v{__version__}")

    def _apply_window_geometry(self) -> None:
        scr_w = self.root.winfo_screenwidth()
        scr_h = self.root.winfo_screenheight()
        cfg_w = max(920, int(self.config.get("window_width", 1080)))
        cfg_h = max(660, int(self.config.get("window_height", 720)))
        win_w = min(cfg_w, max(920, scr_w - 40))
        win_h = min(cfg_h, max(660, scr_h - 60))
        pos_x = max(0, (scr_w - win_w) // 2)
        pos_y = max(0, (scr_h - win_h) // 2 - 10)
        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")

    def _build_interface(self, theme_name: str, defer_hidden_tabs: bool = False) -> None:
        self.palette = apply_ttk_theme(self.root, theme_name)
        p = self.palette

        if self.container is not None:
            self.container.destroy()

        self.tab_dashboard = None
        self.tab_patients = None
        self.tab_logs = None
        self.tab_sound = None
        self.tab_settings = None
        self.tab_help = None
        self._tabs = {}

        self.container = tk.Frame(self.root, bg=p["bg"])
        self.container.pack(fill="both", expand=True)

        self._build_top_header(self.container)
        self._build_nav_bar(self.container)

        self.content_area = tk.Frame(self.container, bg=p["bg"])
        self.content_area.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        self.tab_dashboard = DashboardTab(self.content_area, self.controller, p)
        self._tabs["dashboard"] = self.tab_dashboard

        if defer_hidden_tabs:
            self._tab_warmup_queue = ["logs", "patients", "help", "settings", "sound"]
        else:
            self._tab_warmup_queue = []
            for key in ("patients", "logs", "sound", "settings", "help"):
                self._ensure_tab(key)

        self._ensure_tab(self._active_tab_key)
        self._select_tab(self._active_tab_key)

    def _ensure_tab(self, tab_key: str) -> ttk.Frame:
        if tab_key in self._tabs and self._tabs[tab_key] is not None:
            return self._tabs[tab_key]
        p = self.palette
        if tab_key == "dashboard":
            self.tab_dashboard = DashboardTab(self.content_area, self.controller, p)
            self._tabs["dashboard"] = self.tab_dashboard
        elif tab_key == "patients":
            self.tab_patients = PatientsTab(self.content_area, self.controller, p)
            self._tabs["patients"] = self.tab_patients
        elif tab_key == "logs":
            self.tab_logs = LogsTab(self.content_area, self.controller, p)
            self._tabs["logs"] = self.tab_logs
            if self._pending_logs:
                for t_str, lvl, msg in self._pending_logs:
                    self.tab_logs.append_log(t_str, lvl, msg)
                self._pending_logs.clear()
        elif tab_key == "sound":
            self.tab_sound = SoundTab(self.content_area, self.controller, p)
            self._tabs["sound"] = self.tab_sound
        elif tab_key == "settings":
            self.tab_settings = SettingsTab(
                self.content_area,
                self.controller,
                p,
                on_theme_change=self._switch_theme,
                on_topmost_change=lambda top: self.root.attributes("-topmost", bool(top)),
                on_settings_saved=self._on_settings_saved,
            )
            self._tabs["settings"] = self.tab_settings
        elif tab_key == "help":
            self.tab_help = HelpTab(self.content_area, p)
            self._tabs["help"] = self.tab_help
        return self._tabs[tab_key]

    def _warmup_next_hidden_tab(self) -> None:
        if self._is_closing or not self._tab_warmup_queue:
            return
        next_key = self._tab_warmup_queue.pop(0)
        if next_key not in self._tabs:
            try:
                self._ensure_tab(next_key)
            except Exception:
                pass
        if self._tab_warmup_queue and not self._is_closing:
            self.root.after(25, self._warmup_next_hidden_tab)

    def _build_top_header(self, parent) -> None:
        p = self.palette
        header_card = RoundedCard(
            parent,
            fill_color=p["surface"],
            border_color=p["border"],
            border_width=1,
            outer_bg=p["bg"],
            radius=18,
            pad_x=20,
            pad_y=12,
            height=110,
        )
        header_card.pack(fill="x", padx=16, pady=(12, 10))
        header = header_card.inner

        # Trái: Chấm tròn đỏ sát cạnh trái, thẳng hàng ngang với chữ tiêu đề
        left = tk.Frame(header, bg=p["surface"])
        left.pack(side="left", fill="y", anchor="w")

        title_row = tk.Frame(left, bg=p["surface"])
        title_row.pack(anchor="w")

        self.blink_dot = BlinkingDot(
            title_row,
            color=str(self.config.get("blink_dot_color", "#ef4444")),
            size=int(self.config.get("blink_dot_size", 18)),
            freq_hz=float(self.config.get("blink_dot_freq_hz", 0.8)),
            style=str(self.config.get("blink_dot_style", "pulse")),
            parent_bg=p["surface"],
        )
        if bool(self.config.get("blink_dot_enabled", True)):
            self.blink_dot.pack(side="left", padx=(0, 12), anchor="center")

        self.lbl_app_title = tk.Label(
            title_row,
            text="BÁO BỆNH NHÂN SIÊU ÂM 4D",
            bg=p["surface"],
            fg=p["fg"],
            font=("Segoe UI", 20, "bold"),
            anchor="w",
        )
        self.lbl_app_title.pack(side="left", anchor="center")

        self.lbl_chrome_badge = tk.Label(
            left,
            text="● Đang chờ Chrome mở trang phòng trực...",
            bg=p["surface"],
            fg=p["warning_text"],
            font=("Segoe UI", 14, "bold"),
            anchor="w",
        )
        self.lbl_chrome_badge.pack(anchor="w", pady=(4, 0))

        # Phải: 2 nút bo tròn kích thước bằng hệt nhau, chữ to
        right = tk.Frame(header, bg=p["surface"])
        right.pack(side="right", pady=6)

        self.btn_bot_toggle = RoundedButton(
            right,
            text="ĐANG BẬT",
            command=self._toggle_bot_active,
            bg_color=p["success"],
            hover_color=p["success_hover"],
            fg_color="#ffffff",
            parent_bg=p["surface"],
            width=205,
            height=50,
            radius=15,
            font=("Segoe UI", 13, "bold"),
            icon="power",
        )
        self.btn_bot_toggle.pack(side="left", padx=(0, 12))

        self.btn_stop_alarm = RoundedButton(
            right,
            text="TẮT LOA NGAY",
            command=lambda: self.controller.stop_all_alarms(notify_chrome=True, source="Nút Tắt Loa"),
            bg_color=p["danger"],
            hover_color=p["danger_dark"],
            fg_color="#ffffff",
            parent_bg=p["surface"],
            width=205,
            height=50,
            radius=15,
            font=("Segoe UI", 13, "bold"),
            icon="speaker_off",
        )
        self.btn_stop_alarm.pack(side="left")

    def _build_nav_bar(self, parent) -> None:
        p = self.palette
        nav_card = RoundedCard(
            parent,
            fill_color=p["surface"],
            border_color=p["border"],
            border_width=1,
            outer_bg=p["bg"],
            radius=15,
            pad_x=8,
            pad_y=6,
            height=60,
        )
        nav_card.pack(fill="x", padx=16, pady=(0, 10))
        nav_inner = nav_card.inner

        items: List[Tuple[str, str]] = [
            ("dashboard", "Trang Chính"),
            ("patients", "Bệnh Nhân"),
            ("logs", "Nhật Ký"),
            ("sound", "Âm Thanh"),
            ("settings", "Cài Đặt"),
            ("help", "Hướng Dẫn"),
        ]
        self._nav_buttons.clear()
        for col, (key, label) in enumerate(items):
            nav_inner.columnconfigure(col, weight=1, uniform="nav_equal")
            btn = RoundedButton(
                nav_inner,
                text=label,
                command=lambda k=key: self._select_tab(k),
                bg_color=p["accent"] if key == self._active_tab_key else p["surface"],
                hover_color=p["accent_hover"] if key == self._active_tab_key else p["surface_alt"],
                fg_color="#ffffff" if key == self._active_tab_key else p["fg"],
                parent_bg=p["surface"],
                width=140,
                height=46,
                radius=12,
                font=("Segoe UI", 14, "bold"),
            )
            btn.grid(row=0, column=col, sticky="ew", padx=4)
            self._nav_buttons[key] = btn

    def _select_tab(self, tab_key: str) -> None:
        if tab_key not in ("dashboard", "patients", "logs", "sound", "settings", "help"):
            tab_key = "dashboard"
        prev_tab = self._active_tab_key
        # Tự động lưu mềm các chỉnh sửa trong tab Âm Thanh khi chuyển sang tab khác (không bao giờ mất cài đặt!)
        if prev_tab == "sound" and tab_key != "sound" and self.tab_sound is not None:
            try:
                self.tab_sound.save_to_config(silent=True)
            except Exception:
                pass

        self._ensure_tab(tab_key)
        self._active_tab_key = tab_key
        p = self.palette

        for key, frame in self._tabs.items():
            if key == tab_key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        for key, btn in self._nav_buttons.items():
            if key == tab_key:
                btn.set_style(bg_color=p["accent"], hover_color=p["accent_hover"], fg_color="#ffffff")
            else:
                btn.set_style(bg_color=p["surface"], hover_color=p["surface_alt"], fg_color=p["fg"])

        # KHÔNG gọi load_from_config() đè mất dữ liệu đang chỉnh khi chuyển tab!
        # Chỉ đồng bộ các cờ nhanh (sound_enabled / telegram_enabled) hoặc làm mới danh sách ngày log
        if tab_key == "dashboard" and self.tab_dashboard is not None:
            self.tab_dashboard.sync_toggles_from_config()
        elif tab_key == "logs" and self.tab_logs is not None:
            self.tab_logs.refresh_date_choices()
            self.tab_logs.reload_logs()
        elif tab_key == "sound" and self.tab_sound is not None:
            self.tab_sound.sync_quick_flags()
            self.root.after_idle(lambda: self.tab_sound.canvas.configure(scrollregion=self.tab_sound.canvas.bbox("all")))
        elif tab_key == "settings" and self.tab_settings is not None:
            self.tab_settings.sync_quick_flags()
            self.root.after_idle(lambda: self.tab_settings.canvas.configure(scrollregion=self.tab_settings.canvas.bbox("all")))

    def _on_settings_saved(self) -> None:
        self._apply_window_title()
        self._apply_window_geometry()
        snap = self.controller.get_status_snapshot()
        self.lbl_app_title.configure(text=snap["app_title_custom"])
        self._sync_blink_dot(snap)
        self.tab_dashboard.sync_toggles_from_config()
        self._refresh_header_and_kpis()

    def _sync_blink_dot(self, snap: Dict) -> None:
        enabled = bool(self.config.get("blink_dot_enabled", True))
        if enabled:
            if not self.blink_dot.winfo_ismapped():
                self.blink_dot.pack(side="left", padx=(0, 12), anchor="center", before=self.lbl_app_title)
            only_active = bool(self.config.get("blink_dot_only_active", True))
            should_blink = (
                snap["is_bot_active"] and snap["chrome_status"] == "connected" and not snap.get("is_logged_out", False)
            ) if only_active else True
            self.blink_dot.configure_dot(
                color=str(self.config.get("blink_dot_color", "#ef4444")),
                size=int(self.config.get("blink_dot_size", 18)),
                freq_hz=float(self.config.get("blink_dot_freq_hz", 0.8)),
                style=str(self.config.get("blink_dot_style", "pulse")),
                active=should_blink,
                parent_bg=self.palette["surface"],
            )
        else:
            if self.blink_dot.winfo_ismapped():
                self.blink_dot.pack_forget()

    def _bind_shortcuts(self) -> None:
        def _stop_shortcut(event):
            if event.keysym == "space" and isinstance(event.widget, (tk.Entry, ttk.Entry, tk.Text, ttk.Spinbox)):
                return
            self.controller.stop_all_alarms(notify_chrome=True, source="Phím tắt")

        self.root.bind("<Escape>", _stop_shortcut)
        self.root.bind("<space>", _stop_shortcut)

    def _toggle_bot_active(self) -> None:
        self.controller.toggle_power(source="Nút Nguồn")

    def _switch_theme(self, new_theme: str) -> None:
        self._build_interface(new_theme)
        self._refresh_header_and_kpis()

    def _poll_events(self) -> None:
        if self._is_closing:
            return
        need_state_refresh = False
        need_patients_refresh = False
        try:
            for _ in range(80):
                ev = self.controller.event_queue.get_nowait()
                ev_type = ev.get("type")
                if ev_type == "log":
                    if self.tab_logs is not None:
                        self.tab_logs.append_log(ev["time"], ev["level"], ev["message"])
                    else:
                        self._pending_logs.append((ev["time"], ev["level"], ev["message"]))
                        if len(self._pending_logs) > 200:
                            del self._pending_logs[:50]
                elif ev_type == "state":
                    need_state_refresh = True
                elif ev_type == "patients":
                    need_state_refresh = True
                    need_patients_refresh = True
        except queue.Empty:
            pass

        if need_state_refresh:
            self._refresh_header_and_kpis()
        if need_patients_refresh and self.tab_patients is not None:
            self.tab_patients.refresh_table()

        if not self._is_closing:
            self.root.after(150, self._poll_events)

    def _periodic_status_tick(self) -> None:
        if self._is_closing:
            return
        if self.controller.should_auto_exit_now():
            self._perform_auto_exit()
            return
        self._refresh_header_and_kpis()
        if not self._is_closing:
            self.root.after(1000, self._periodic_status_tick)

    def _perform_auto_exit(self) -> None:
        exit_time = str(self.config.get("auto_exit_time", "07:00")).strip()
        if bool(self.config.get("auto_exit_stop_alarm", True)):
            self.controller.sound.stop()
        self.controller.log(f"⏰ Đã đến giờ hẹn ({exit_time}) — tự động thoát phần mềm.", "INFO")
        if bool(self.config.get("auto_exit_notify", True)):
            threading.Thread(
                target=self.controller.telegram.send_message,
                kwargs={
                    "text": f"⏰ <b>PHẦN MỀM ĐÃ TỰ ĐỘNG THOÁT</b>\nTheo lịch hẹn hằng ngày lúc <b>{exit_time}</b>.",
                    "force": True,
                },
                daemon=True,
            ).start()
        self.root.after(600, self._force_close_now)

    def _force_close_now(self) -> None:
        self._is_closing = True
        try:
            # Lưu tự động mọi thay đổi âm thanh đang mở trước khi thoát
            if self.tab_sound is not None:
                self.tab_sound.save_to_config(silent=True)
        except Exception:
            pass
        try:
            self.controller.stop()
        except Exception:
            pass
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass

    def _refresh_header_and_kpis(self) -> None:
        snap = self.controller.get_status_snapshot()
        p = self.palette

        # Cập nhật tiêu đề thông minh (chỉ configure khi nội dung thực sự đổi)
        eff_title = snap["app_title_custom"]
        if self.lbl_app_title.cget("text") != eff_title:
            self.lbl_app_title.configure(text=eff_title)
        mon_summary = snap.get("monitoring_summary", "Chưa chọn máy theo dõi")

        if snap.get("is_logged_out", False):
            l_el = int(snap.get("logout_elapsed_sec", 0))
            l_gr = int(snap.get("logout_grace_sec", 60))
            if snap.get("logout_alert_sent", False):
                badge_txt = f"● Mất kết nối: Trang web bị đăng xuất ({l_el}s)"
                badge_fg = p["danger_text"]
            else:
                badge_txt = f"● Đang đăng xuất — chờ tự đăng nhập lại ({l_el}s/{l_gr}s)"
                badge_fg = p["warning_text"]
        elif snap["chrome_status"] == "connected":
            badge_txt = f"● Đang theo dõi: {mon_summary}  •  Quét cuối: {snap['elapsed_sec']}s trước"
            badge_fg = p["success_text"]
        elif snap["chrome_status"] == "waiting":
            badge_txt = f"● Chờ kết nối Chrome ({mon_summary})"
            badge_fg = p["warning_text"]
        else:
            badge_txt = f"● Mất kết nối ({snap['elapsed_sec']}s)  •  {mon_summary}"
            badge_fg = p["danger_text"]

        if self.lbl_chrome_badge.cget("text") != badge_txt or self.lbl_chrome_badge.cget("fg") != badge_fg:
            self.lbl_chrome_badge.configure(text=badge_txt, fg=badge_fg)

        # Nút nguồn rõ ràng: chỉ BẬT / TẮT (chế độ Liên tục / Theo lịch chỉnh ở công tắc iOS riêng!)
        if snap["is_bot_active"]:
            self.btn_bot_toggle.set_style(
                text="ĐANG BẬT",
                bg_color=p["ios_green"],
                hover_color=p["success_hover"],
                icon="power",
            )
        else:
            self.btn_bot_toggle.set_style(
                text="ĐANG TẮT",
                bg_color=p["surface_alt"],
                hover_color=p["border"],
                icon="power",
            )

        if snap["is_alarm_playing"]:
            rem = snap["alarm_remaining_sec"]
            self._flash_toggle = not self._flash_toggle
            bg_col = p["warning"] if self._flash_toggle else p["danger"]
            hv_col = p["warning_hover"] if self._flash_toggle else p["danger_dark"]
            self.btn_stop_alarm.set_style(
                text=f"TẮT LOA ({rem}s)",
                bg_color=bg_col,
                hover_color=hv_col,
                icon="speaker_ring",
            )
        else:
            self.btn_stop_alarm.set_style(
                text="TẮT LOA NGAY",
                bg_color=p["danger"],
                hover_color=p["danger_dark"],
                icon="speaker_off",
            )

        self._sync_blink_dot(snap)
        # Không truy vấn SQLite get_today_stats() mỗi giây trên luồng UI để giao diện luôn mượt 100%
        if self.tab_dashboard is not None:
            self.tab_dashboard.refresh_status(snap)
        if self.tab_logs is not None:
            self.tab_logs.refresh_status(snap)

    def _on_close(self) -> None:
        if self.config.get("confirm_on_close", True):
            if not messagebox.askyesno(
                "Xác nhận thoát",
                "Đóng phần mềm sẽ ngừng báo bệnh nhân siêu âm.\nBạn có chắc chắn muốn thoát không?",
            ):
                return
        self._force_close_now()

    def run(self) -> None:
        self.root.mainloop()
