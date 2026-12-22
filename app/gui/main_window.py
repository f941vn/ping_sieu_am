"""Cửa sổ chính Tkinter cho ứng dụng Ping Siêu Âm 4D."""

import queue
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict

from app import __app_name__, __version__
from app.config_manager import ConfigManager
from app.gui.tab_dashboard import DashboardTab
from app.gui.tab_help import HelpTab
from app.gui.tab_logs import LogsTab
from app.gui.tab_patients import PatientsTab
from app.gui.tab_settings import SettingsTab
from app.gui.tab_sound import SoundTab
from app.gui.theme import apply_ttk_theme
from app.monitor_server import MonitorController


class MainWindow:
    """Cửa sổ chính quản lý Header trạng thái, các Tab chức năng và vòng lặp cập nhật UI."""

    def __init__(self, config: ConfigManager, controller: MonitorController):
        self.config = config
        self.controller = controller
        self._flash_toggle = False
        self._last_state_refresh = 0

        self.root = tk.Tk()
        self.root.title(f"{__app_name__} v{__version__}")
        self.root.geometry("1160x760")
        self.root.minsize(940, 640)
        self.root.attributes("-topmost", bool(self.config.get("always_on_top", False)))

        self.palette: Dict[str, str] = {}
        self.container = None

        self._build_interface(self.config.get("theme", "dark"))
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Khởi động server, watchdog & Telegram listener
        self.controller.start()

        # Vòng lặp xử lý sự kiện từ các luồng nền
        self.root.after(150, self._poll_events)
        self.root.after(1000, self._periodic_status_tick)

    def _build_interface(self, theme_name: str) -> None:
        self.palette = apply_ttk_theme(self.root, theme_name)
        if self.container is not None:
            self.container.destroy()

        self.container = ttk.Frame(self.root)
        self.container.pack(fill="both", expand=True)

        self._build_top_header(self.container)

        self.notebook = ttk.Notebook(self.container)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.tab_dashboard = DashboardTab(self.notebook, self.controller, self.palette)
        self.tab_patients = PatientsTab(self.notebook, self.controller, self.palette)
        self.tab_logs = LogsTab(self.notebook, self.controller, self.palette)
        self.tab_sound = SoundTab(self.notebook, self.controller, self.palette)
        self.tab_settings = SettingsTab(
            self.notebook,
            self.controller,
            self.palette,
            on_theme_change=self._switch_theme,
            on_topmost_change=lambda top: self.root.attributes("-topmost", bool(top)),
        )
        self.tab_help = HelpTab(self.notebook, self.palette)

        self.notebook.add(self.tab_dashboard, text="Trang Chính")
        self.notebook.add(self.tab_patients, text="Bệnh Nhân")
        self.notebook.add(self.tab_logs, text="Nhật Ký")
        self.notebook.add(self.tab_sound, text="Âm Thanh")
        self.notebook.add(self.tab_settings, text="Cài Đặt Nâng Cao")
        self.notebook.add(self.tab_help, text="Hướng Dẫn")

    def _build_top_header(self, parent) -> None:
        p = self.palette
        header = tk.Frame(
            parent,
            bg=p["surface"],
            highlightbackground=p["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        header.pack(fill="x", padx=10, pady=10)

        # Trái: Tiêu đề & Badge kết nối Chrome
        left = tk.Frame(header, bg=p["surface"])
        left.pack(side="left", fill="y")

        tk.Label(
            left,
            text=f"PING SIÊU ÂM 4D  v{__version__}",
            bg=p["surface"],
            fg=p["accent"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w")

        self.lbl_chrome_badge = tk.Label(
            left,
            text="Đang chờ kết nối Chrome (cổng 8989)...",
            bg=p["surface"],
            fg=p["warning"],
            font=("Segoe UI", 11, "bold"),
        )
        self.lbl_chrome_badge.pack(anchor="w", pady=(4, 0))

        # Phải: Nút TẮT LOA nổi bật & Nút Bật/Tắt Bot
        right = tk.Frame(header, bg=p["surface"])
        right.pack(side="right")

        self.btn_stop_alarm = tk.Button(
            right,
            text="TẮT LOA NGAY (OK)",
            bg=p["danger"],
            fg="#ffffff",
            activebackground=p["danger_dark"],
            activeforeground="#ffffff",
            font=("Segoe UI", 12, "bold"),
            relief="flat",
            padx=20,
            pady=10,
            cursor="hand2",
            command=lambda: self.controller.stop_all_alarms(notify_chrome=True, source="Nút Tắt Loa"),
        )
        self.btn_stop_alarm.pack(side="right", padx=(12, 0))

        self.btn_bot_toggle = tk.Button(
            right,
            text="ĐANG BẬT (ON)",
            bg=p["success"],
            fg="#ffffff",
            activebackground="#15803d",
            activeforeground="#ffffff",
            font=("Segoe UI", 12, "bold"),
            relief="flat",
            padx=18,
            pady=10,
            cursor="hand2",
            command=self._toggle_bot_active,
        )
        self.btn_bot_toggle.pack(side="right")

    def _bind_shortcuts(self) -> None:
        def _stop_shortcut(event):
            # Không cướp phím Space khi đang gõ trong ô nhập liệu
            if event.keysym == "space" and isinstance(event.widget, (tk.Entry, ttk.Entry, tk.Text, ttk.Spinbox)):
                return
            self.controller.stop_all_alarms(notify_chrome=True, source="Phím tắt")

        self.root.bind("<Escape>", _stop_shortcut)
        self.root.bind("<space>", _stop_shortcut)

    def _toggle_bot_active(self) -> None:
        self.controller.set_bot_active(not self.controller.is_bot_active, source="GUI")

    def _switch_theme(self, new_theme: str) -> None:
        self._build_interface(new_theme)
        self._refresh_header_and_kpis()

    def _poll_events(self) -> None:
        need_state_refresh = False
        need_patients_refresh = False
        try:
            for _ in range(80):
                ev = self.controller.event_queue.get_nowait()
                ev_type = ev.get("type")
                if ev_type == "log":
                    self.tab_logs.append_log(ev["time"], ev["level"], ev["message"])
                elif ev_type == "state":
                    need_state_refresh = True
                elif ev_type == "patients":
                    need_state_refresh = True
                    need_patients_refresh = True
        except queue.Empty:
            pass

        if need_state_refresh:
            self._refresh_header_and_kpis()
        if need_patients_refresh:
            self.tab_dashboard.refresh_patients()
            self.tab_patients.refresh_table()

        self.root.after(150, self._poll_events)

    def _periodic_status_tick(self) -> None:
        self._refresh_header_and_kpis()
        self.root.after(1000, self._periodic_status_tick)

    def _refresh_header_and_kpis(self) -> None:
        snap = self.controller.get_status_snapshot()
        stats = self.controller.db.get_today_stats()
        p = self.palette

        # Cập nhật badge kết nối ngắn gọn, thân thiện
        if snap["chrome_status"] == "connected":
            self.lbl_chrome_badge.configure(
                text=f"● Đang theo dõi trang siêu âm  •  Quét cuối: {snap['elapsed_sec']}s trước",
                fg=p["success"],
            )
        elif snap["chrome_status"] == "waiting":
            self.lbl_chrome_badge.configure(
                text="● Đang chờ Chrome mở trang phòng siêu âm...",
                fg=p["warning"],
            )
        else:
            self.lbl_chrome_badge.configure(
                text=f"● Mất kết nối trang siêu âm ({snap['elapsed_sec']}s)",
                fg=p["danger"],
            )

        # Cập nhật nút ON/OFF
        if snap["is_bot_active"]:
            self.btn_bot_toggle.configure(text="ĐANG BẬT (ON)", bg=p["success"])
        else:
            self.btn_bot_toggle.configure(text="ĐANG TẮT (OFF)", bg=p["warning"])

        # Hiệu ứng nhấp nháy nút TẮT LOA khi chuông đang kêu
        if snap["is_alarm_playing"]:
            rem = snap["alarm_remaining_sec"]
            self._flash_toggle = not self._flash_toggle
            bg_col = p["warning"] if self._flash_toggle else p["danger"]
            self.btn_stop_alarm.configure(text=f"TẮT LOA NGAY ({rem}s)", bg=bg_col)
        else:
            self.btn_stop_alarm.configure(text="TẮT LOA NGAY (OK)", bg=p["danger"])

        self.tab_dashboard.refresh_status(snap, stats)
        self.tab_logs.refresh_status(snap)

    def _on_close(self) -> None:
        if self.config.get("confirm_on_close", True):
            if not messagebox.askyesno(
                "Xác nhận thoát",
                "Đóng phần mềm sẽ ngừng nhận thông báo bệnh nhân siêu âm.\nBạn có chắc chắn muốn thoát không?",
            ):
                return
        self.controller.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
