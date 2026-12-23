"""Tab 4: Cài đặt hệ thống (Telegram, Watchdog Chrome, Từ khóa ưu tiên, Database, Giao diện)."""

import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
from typing import Any, Callable, Dict, List, Optional

from app.config_manager import DEFAULT_DATA_FOLDER
from app.gui.widgets import RoundedButton
from app.machines import (
    DEFAULT_MACHINE_NAME,
    MACHINE_CATALOG,
    format_monitoring_summary,
    get_effective_app_title,
)
from app.monitor_server import MonitorController
from app.system_power import is_windows_autostart_enabled, set_windows_autostart

ROLE_KEY_TO_LABEL = {
    "notify_only": "Chỉ nhận tin",
    "viewer": "Nhận tin + xem ds/p/tk",
}
ROLE_LABEL_TO_KEY = {v: k for k, v in ROLE_KEY_TO_LABEL.items()}

THEME_KEY_TO_LABEL = {
    "light": "Sáng (Ban ngày)",
    "dark": "Tối (Ban đêm — kiểu iOS)",
}
THEME_LABEL_TO_KEY = {v: k for k, v in THEME_KEY_TO_LABEL.items()}


class SettingsTab(ttk.Frame):
    """Màn hình tùy chỉnh mọi tham số của hệ thống."""

    def __init__(
        self,
        parent,
        controller: MonitorController,
        palette: Dict[str, str],
        on_theme_change: Optional[Callable[[str], None]] = None,
        on_topmost_change: Optional[Callable[[bool], None]] = None,
        on_settings_saved: Optional[Callable[[], None]] = None,
    ):
        super().__init__(parent)
        self.controller = controller
        self.palette = palette
        self.on_theme_change = on_theme_change
        self.on_topmost_change = on_topmost_change
        self.on_settings_saved = on_settings_saved

        self.canvas = tk.Canvas(self, bg=palette["bg"], highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, padding=12)
        self.inner_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")

        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.inner_id, width=e.width))
        self._bind_mousewheel(self.canvas)

        self._vars: Dict[str, Any] = {}
        self._viewers: List[Dict[str, Any]] = []
        self._machine_vars: Dict[str, tk.BooleanVar] = {}
        self._custom_machines: List[str] = []
        self._token_hidden = True
        self._build_ui()
        self.load_from_config()

    def _bind_mousewheel(self, _widget) -> None:
        def _is_descendant(w) -> bool:
            cur = w
            while cur is not None:
                if cur is self:
                    return True
                cur = getattr(cur, "master", None)
            return False

        def _on_wheel(event):
            if _is_descendant(event.widget):
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.canvas.bind_all("<MouseWheel>", _on_wheel, add="+")

    def _build_ui(self) -> None:
        # 0. Chọn phòng / máy VRPACS-RIS cần theo dõi (1 hoặc nhiều)
        mach_box = ttk.LabelFrame(self.inner, text="CHỌN PHÒNG / MÁY CẦN BÁO BỆNH NHÂN (VRPACS-RIS)", padding=12)
        mach_box.pack(fill="x", pady=(0, 10))

        m_top = ttk.Frame(mach_box, style="Card.TFrame")
        m_top.pack(fill="x", pady=(0, 6))
        self._vars["auto_select_machines_in_chrome"] = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            m_top,
            text="Tự động tích đúng các máy đã chọn trên Chrome (Tampermonkey)",
            variable=self._vars["auto_select_machines_in_chrome"],
        ).pack(side="left")

        # Nút chọn nhanh cân đối bằng nhau
        m_qbtns = tk.Frame(mach_box, bg=self.palette["surface"])
        m_qbtns.pack(fill="x", pady=(0, 8))
        for col in range(4):
            m_qbtns.columnconfigure(col, weight=1, uniform="m_qbtn")
        RoundedButton(
            m_qbtns, text="Chọn cả CĐHA", command=lambda: self._select_machine_group("CĐHA"),
            bg_color=self.palette["surface_alt"], hover_color=self.palette["border"], fg_color=self.palette["fg"],
            parent_bg=self.palette["surface"], width=130, height=34, radius=9, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        RoundedButton(
            m_qbtns, text="Chọn cả TDCN", command=lambda: self._select_machine_group("TDCN"),
            bg_color=self.palette["surface_alt"], hover_color=self.palette["border"], fg_color=self.palette["fg"],
            parent_bg=self.palette["surface"], width=130, height=34, radius=9, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=1, sticky="ew", padx=6)
        RoundedButton(
            m_qbtns, text="Chỉ Siêu âm 4D", command=self._select_only_4d,
            bg_color=self.palette["accent"], hover_color=self.palette["accent_hover"], fg_color="#ffffff",
            parent_bg=self.palette["surface"], width=130, height=34, radius=9, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=2, sticky="ew", padx=6)
        RoundedButton(
            m_qbtns, text="Bỏ chọn hết", command=self._clear_all_machines,
            bg_color=self.palette["surface_alt"], hover_color=self.palette["border"], fg_color=self.palette["fg"],
            parent_bg=self.palette["surface"], width=130, height=34, radius=9, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=3, sticky="ew", padx=(6, 0))

        # Lưới 2 cột: CĐHA (trái) và TDCN (phải)
        m_grid = tk.Frame(mach_box, bg=self.palette["surface"])
        m_grid.pack(fill="x", pady=(0, 6))
        m_grid.columnconfigure(0, weight=1, uniform="m_grp")
        m_grid.columnconfigure(1, weight=1, uniform="m_grp")

        for g_idx, group_name in enumerate(["CĐHA", "TDCN"]):
            g_frame = ttk.Frame(m_grid, style="Card.TFrame")
            g_frame.grid(row=0, column=g_idx, sticky="nsew", padx=(0 if g_idx == 0 else 14, 0))
            tk.Label(
                g_frame,
                text=f"KHỐI {group_name}",
                bg=self.palette["surface"],
                fg=self.palette["accent_text"],
                font=("Segoe UI", 11, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(0, 4))

            subgroups_seen: List[str] = []
            for item in MACHINE_CATALOG:
                if item["group"] != group_name:
                    continue
                if item["subgroup"] not in subgroups_seen:
                    subgroups_seen.append(item["subgroup"])
                    tk.Label(
                        g_frame,
                        text=f"  ▸ {item['subgroup']}",
                        bg=self.palette["surface"],
                        fg=self.palette["fg_muted"],
                        font=("Segoe UI", 10, "bold"),
                        anchor="w",
                    ).pack(fill="x", pady=(3, 1))
                fname = item["full_name"]
                var = tk.BooleanVar(value=False)
                var.trace_add("write", lambda *_: self._refresh_machine_preview())
                self._machine_vars[fname] = var
                ttk.Checkbutton(
                    g_frame,
                    text=f"{item['short_name']}  —  {fname}",
                    variable=var,
                ).pack(anchor="w", padx=(18, 0), pady=1)

        # Khung thêm máy tùy chỉnh (nếu bệnh viện có máy mới)
        self._custom_machines_frame = ttk.Frame(mach_box, style="Card.TFrame")
        self._custom_machines_frame.pack(fill="x", pady=(4, 2))

        add_row = ttk.Frame(mach_box, style="Card.TFrame")
        add_row.pack(fill="x", pady=(4, 4))
        ttk.Label(add_row, text="Thêm máy khác:", style="Card.TLabel").pack(side="left", padx=(0, 6))
        self._custom_machine_entry_var = tk.StringVar()
        ttk.Entry(add_row, textvariable=self._custom_machine_entry_var, width=32).pack(side="left", padx=(0, 8))
        RoundedButton(
            add_row, text="Thêm máy", command=self._add_custom_machine,
            bg_color=self.palette["success"], hover_color=self.palette["success_hover"], fg_color="#ffffff",
            parent_bg=self.palette["surface"], width=120, height=34, radius=9, font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        self.lbl_machine_preview = tk.Label(
            mach_box,
            text="",
            bg=self.palette["accent_soft"],
            fg=self.palette["accent_text"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
            padx=10,
            pady=6,
        )
        self.lbl_machine_preview.pack(fill="x", pady=(6, 0))

        # 1. Cấu hình Telegram
        tg_box = ttk.LabelFrame(self.inner, text="📨 CẤU HÌNH TELEGRAM BOT", padding=12)
        tg_box.pack(fill="x", pady=(0, 10))

        r = ttk.Frame(tg_box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        self._vars["telegram_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(r, text="Bật gửi thông báo qua Telegram", variable=self._vars["telegram_enabled"]).pack(side="left")
        ttk.Button(r, text="📨 Gửi tin nhắn Test", style="Success.TButton", command=self._test_telegram).pack(side="right")
        ttk.Button(r, text="🔍 Dò Chat ID", command=self._open_discover_chats).pack(side="right", padx=(0, 8))

        r = ttk.Frame(tg_box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="Bot Token:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["telegram_bot_token"] = tk.StringVar()
        self.entry_token = ttk.Entry(r, textvariable=self._vars["telegram_bot_token"], show="*")
        self.entry_token.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.btn_show_token = ttk.Button(r, text="👁 Hiện", width=8, command=self._toggle_token_visibility)
        self.btn_show_token.pack(side="right")

        r = ttk.Frame(tg_box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="Chat ID chính:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["telegram_chat_id"] = tk.StringVar()
        ttk.Entry(r, textvariable=self._vars["telegram_chat_id"], width=20).pack(side="left", padx=(0, 12))

        ttk.Label(r, text="Giãn cách gửi (giây):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["telegram_send_delay_sec"] = tk.DoubleVar(value=3.0)
        ttk.Spinbox(r, from_=0.5, to=30.0, increment=0.5, textvariable=self._vars["telegram_send_delay_sec"], width=6).pack(side="left", padx=(0, 14))

        ttk.Label(r, text="Tối đa ca/đợt:", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["telegram_max_batch"] = tk.IntVar(value=5)
        ttk.Spinbox(r, from_=1, to=20, textvariable=self._vars["telegram_max_batch"], width=5).pack(side="left", padx=(0, 14))

        ttk.Label(r, text="Chất lượng ảnh (%):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["screenshot_quality"] = tk.IntVar(value=45)
        ttk.Spinbox(r, from_=10, to=95, increment=5, textvariable=self._vars["screenshot_quality"], width=5).pack(side="left")

        # Tùy chọn nội dung & sự kiện Telegram
        r_ev = ttk.Frame(tg_box, style="Card.TFrame")
        r_ev.pack(fill="x", pady=(6, 2))
        self._vars["notify_on_startup"] = tk.BooleanVar()
        self._vars["notify_on_disconnect"] = tk.BooleanVar()
        self._vars["notify_on_logout"] = tk.BooleanVar()
        self._vars["notify_on_autologin"] = tk.BooleanVar()
        ttk.Checkbutton(r_ev, text="Báo khởi động", variable=self._vars["notify_on_startup"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(r_ev, text="Báo mất kết nối Chrome", variable=self._vars["notify_on_disconnect"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(r_ev, text="Báo bị đăng xuất RIS", variable=self._vars["notify_on_logout"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(r_ev, text="Báo tự đăng nhập lại", variable=self._vars["notify_on_autologin"]).pack(side="left")

        r_msg = ttk.Frame(tg_box, style="Card.TFrame")
        r_msg.pack(fill="x", pady=(2, 4))
        ttk.Label(r_msg, text="Nội dung tin bệnh nhân:", style="Card.TLabel").pack(side="left", padx=(0, 10))
        self._vars["msg_show_code"] = tk.BooleanVar()
        self._vars["msg_show_diagnosis"] = tk.BooleanVar()
        self._vars["msg_show_doctor"] = tk.BooleanVar()
        ttk.Checkbutton(r_msg, text="Hiện Mã BN", variable=self._vars["msg_show_code"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(r_msg, text="Hiện Chẩn đoán", variable=self._vars["msg_show_diagnosis"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(r_msg, text="Hiện Bác sĩ CĐ", variable=self._vars["msg_show_doctor"]).pack(side="left")

        r_pfx = ttk.Frame(tg_box, style="Card.TFrame")
        r_pfx.pack(fill="x", pady=(2, 0))
        ttk.Label(r_pfx, text="Tiền tố tin nhắn:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["msg_prefix"] = tk.StringVar()
        ttk.Entry(r_pfx, textvariable=self._vars["msg_prefix"], width=28).pack(side="left", padx=(0, 10))
        ttk.Label(r_pfx, text="(vd: Phòng siêu âm 4D — để trống nếu không cần)", style="Muted.TLabel").pack(side="left")

        r_sync = ttk.Frame(tg_box, style="Card.TFrame")
        r_sync.pack(fill="x", pady=(6, 0))
        self._vars["telegram_keep_local_on_sync"] = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            r_sync,
            text="Giữ riêng tài khoản Telegram máy này khi đồng bộ GitHub (sync_pull.py)",
            variable=self._vars["telegram_keep_local_on_sync"],
        ).pack(side="left")
        ttk.Label(
            r_sync,
            text="  •  Mỗi máy độc lập nên tạo Bot Token riêng qua @BotFather.",
            style="Muted.TLabel",
        ).pack(side="left")

        # 1a. Lịch gửi tin nhắn Telegram (3 khung giờ linh hoạt)
        tg_sched = ttk.LabelFrame(self.inner, text="LỊCH GỬI TIN NHẮN TELEGRAM (HỖ TRỢ 3 KHUNG GIỜ LINH HOẠT)", padding=12)
        tg_sched.pack(fill="x", pady=(0, 10))

        self._vars["telegram_schedule_mode"] = tk.StringVar(value="always")
        self._tg_win_vars = []

        ts1 = ttk.Frame(tg_sched, style="Card.TFrame")
        ts1.pack(fill="x", pady=(0, 4))
        ttk.Radiobutton(
            ts1, text="Gửi tin nhắn Telegram cả ngày",
            variable=self._vars["telegram_schedule_mode"], value="always",
        ).pack(side="left")

        ts2 = ttk.Frame(tg_sched, style="Card.TFrame")
        ts2.pack(fill="x", pady=(2, 4))
        ttk.Radiobutton(
            ts2, text="Chỉ gửi tin nhắn Telegram trong các khung giờ đã tích chọn:",
            variable=self._vars["telegram_schedule_mode"], value="active_windows",
        ).pack(side="left")

        tg_win_labels = ["Khung 1 (vd: Trưa):", "Khung 2 (vd: Tối/Đêm):", "Khung 3 (Tùy chọn):"]
        for i in range(3):
            tr = ttk.Frame(tg_sched, style="Card.TFrame")
            tr.pack(fill="x", pady=2, padx=(22, 0))
            en_v = tk.BooleanVar(value=(i < 2))
            st_v = tk.StringVar(value="11:30" if i == 0 else ("17:30" if i == 1 else "00:00"))
            ed_v = tk.StringVar(value="13:30" if i == 0 else ("07:00" if i == 1 else "00:00"))
            self._tg_win_vars.append((en_v, st_v, ed_v))
            ttk.Checkbutton(tr, text=tg_win_labels[i], variable=en_v, width=22).pack(side="left")
            ttk.Label(tr, text="Từ:", style="Card.TLabel").pack(side="left", padx=(6, 4))
            ttk.Entry(tr, textvariable=st_v, width=8).pack(side="left", padx=(0, 14))
            ttk.Label(tr, text="Đến:", style="Card.TLabel").pack(side="left", padx=(0, 4))
            ttk.Entry(tr, textvariable=ed_v, width=8).pack(side="left")

        ttk.Label(
            tg_sched,
            text="Lưu ý: Lệnh điều khiển từ Admin (như ds, p, on, off, c) vẫn hoạt động bất kể khung giờ.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        # 1b. Phân quyền nhiều người nhận Telegram phụ
        vw_box = ttk.LabelFrame(self.inner, text="NGƯỜI NHẬN TELEGRAM PHỤ (PHÂN QUYỀN THẤP HƠN ADMIN)", padding=12)
        vw_box.pack(fill="x", pady=(0, 10))

        ttk.Label(
            vw_box,
            text=(
                "Chat ID ở khung trên là Admin (hỗ trợ cá nhân hoặc ID nhóm âm -100...). "
                "Danh sách bên dưới cho phép thêm NHIỀU tài khoản cá nhân hoặc nhóm chat khác với quyền thấp hơn. "
                "Trong nhóm chat chỉ nhận tin, Admin chính vẫn gửi lệnh điều khiển được."
            ),
            style="Muted.TLabel",
            wraplength=980,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

        table_wrap = ttk.Frame(vw_box, style="Card.TFrame")
        table_wrap.pack(fill="x", pady=(0, 8))

        v_cols = ("name", "chat_id", "role", "enabled")
        self.viewer_tree = ttk.Treeview(table_wrap, columns=v_cols, show="headings", height=4, selectmode="browse")
        self.viewer_tree.heading("name", text="Tên gợi nhớ")
        self.viewer_tree.heading("chat_id", text="Chat ID")
        self.viewer_tree.heading("role", text="Quyền hạn")
        self.viewer_tree.heading("enabled", text="Trạng thái")

        self.viewer_tree.column("name", width=230, anchor="w")
        self.viewer_tree.column("chat_id", width=160, anchor="center")
        self.viewer_tree.column("role", width=220, anchor="center")
        self.viewer_tree.column("enabled", width=120, anchor="center")

        v_vsb = ttk.Scrollbar(table_wrap, orient="vertical", command=self.viewer_tree.yview)
        self.viewer_tree.configure(yscrollcommand=v_vsb.set)
        self.viewer_tree.pack(side="left", fill="x", expand=True)
        v_vsb.pack(side="right", fill="y")
        self.viewer_tree.bind("<<TreeviewSelect>>", self._on_viewer_select)

        v_form = ttk.Frame(vw_box, style="Card.TFrame")
        v_form.pack(fill="x", pady=(0, 6))

        self._viewer_name_var = tk.StringVar()
        self._viewer_chat_id_var = tk.StringVar()
        self._viewer_role_var = tk.StringVar(value=ROLE_KEY_TO_LABEL["viewer"])

        ttk.Label(v_form, text="Tên:", style="Card.TLabel").pack(side="left", padx=(0, 4))
        ttk.Entry(v_form, textvariable=self._viewer_name_var, width=20).pack(side="left", padx=(0, 12))

        ttk.Label(v_form, text="Chat ID:", style="Card.TLabel").pack(side="left", padx=(0, 4))
        ttk.Entry(v_form, textvariable=self._viewer_chat_id_var, width=16).pack(side="left", padx=(0, 12))

        ttk.Label(v_form, text="Quyền:", style="Card.TLabel").pack(side="left", padx=(0, 4))
        ttk.Combobox(
            v_form,
            textvariable=self._viewer_role_var,
            values=list(ROLE_KEY_TO_LABEL.values()),
            state="readonly",
            width=22,
        ).pack(side="left")

        p = self.palette
        v_btns = tk.Frame(vw_box, bg=p["surface"])
        v_btns.pack(fill="x", pady=(4, 0))
        for col in range(4):
            v_btns.columnconfigure(col, weight=1, uniform="vw_btn")
        RoundedButton(
            v_btns, text="Thêm / Cập nhật", command=self._add_or_update_viewer,
            bg_color=p["success"], hover_color=p["success_hover"], fg_color="#ffffff",
            parent_bg=p["surface"], width=150, height=38, radius=10, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        RoundedButton(
            v_btns, text="Bật / Tắt", command=self._toggle_viewer_enabled,
            bg_color=p["surface_alt"], hover_color=p["border"], fg_color=p["fg"],
            parent_bg=p["surface"], width=150, height=38, radius=10, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=1, sticky="ew", padx=6)
        RoundedButton(
            v_btns, text="Gửi tin thử", command=self._test_selected_viewer,
            bg_color=p["accent"], hover_color=p["accent_hover"], fg_color="#ffffff",
            parent_bg=p["surface"], width=150, height=38, radius=10, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=2, sticky="ew", padx=6)
        RoundedButton(
            v_btns, text="Xóa người nhận", command=self._remove_viewer,
            bg_color=p["danger"], hover_color=p["danger_dark"], fg_color="#ffffff",
            parent_bg=p["surface"], width=150, height=38, radius=10, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=3, sticky="ew", padx=(6, 0))

        # 1c. Quản lý máy tính & Tự động hóa
        sys_box = ttk.LabelFrame(self.inner, text="QUẢN LÝ MÁY TÍNH & TỰ ĐỘNG HÓA", padding=12)
        sys_box.pack(fill="x", pady=(0, 10))

        sp1 = ttk.Frame(sys_box, style="Card.TFrame")
        sp1.pack(fill="x", pady=3)
        self._vars["prevent_sleep"] = tk.BooleanVar()
        self._vars["prevent_screen_off"] = tk.BooleanVar()
        ttk.Checkbutton(
            sp1,
            text="Ngăn máy tính vào trạng thái ngủ (Sleep)",
            variable=self._vars["prevent_sleep"],
        ).pack(side="left", padx=(0, 24))
        ttk.Checkbutton(
            sp1,
            text="Ngăn tự động tắt màn hình",
            variable=self._vars["prevent_screen_off"],
        ).pack(side="left")

        sp2 = ttk.Frame(sys_box, style="Card.TFrame")
        sp2.pack(fill="x", pady=(6, 3))
        self._vars["auto_exit_enabled"] = tk.BooleanVar()
        self._vars["auto_exit_time"] = tk.StringVar(value="07:00")
        self._vars["auto_exit_notify"] = tk.BooleanVar()
        self._vars["auto_exit_stop_alarm"] = tk.BooleanVar()
        ttk.Checkbutton(
            sp2,
            text="Hẹn giờ tự thoát phần mềm mỗi ngày lúc:",
            variable=self._vars["auto_exit_enabled"],
        ).pack(side="left", padx=(0, 8))
        ttk.Entry(sp2, textvariable=self._vars["auto_exit_time"], width=8).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(sp2, text="Báo Telegram khi thoát", variable=self._vars["auto_exit_notify"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(sp2, text="Tắt loa trước khi thoát", variable=self._vars["auto_exit_stop_alarm"]).pack(side="left")

        sp3 = ttk.Frame(sys_box, style="Card.TFrame")
        sp3.pack(fill="x", pady=(6, 2))
        self._vars["auto_start_windows"] = tk.BooleanVar()
        self._vars["start_minimized"] = tk.BooleanVar()
        ttk.Checkbutton(
            sp3,
            text="Tự khởi động phần mềm cùng Windows",
            variable=self._vars["auto_start_windows"],
        ).pack(side="left", padx=(0, 24))
        ttk.Checkbutton(
            sp3,
            text="Khởi động thu nhỏ xuống thanh tác vụ",
            variable=self._vars["start_minimized"],
        ).pack(side="left")

        ttk.Label(
            sys_box,
            text="Mẹo: Khi thoát phần mềm, trạng thái nguồn điện Windows sẽ tự động trả về mặc định. Giờ hẹn thoát dùng hệ 24 giờ (vd: 07:00 sáng).",
            style="Muted.TLabel",
            wraplength=980,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        # 2. Giám sát & Watchdog
        wd_box = ttk.LabelFrame(self.inner, text="🛰️ GIÁM SÁT CHROME, SERVER & TỪ KHÓA ƯU TIÊN", padding=12)
        wd_box.pack(fill="x", pady=(0, 10))

        r1 = ttk.Frame(wd_box, style="Card.TFrame")
        r1.pack(fill="x", pady=3)
        ttk.Label(r1, text="Cổng Server nội bộ:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["server_port"] = tk.IntVar(value=8989)
        ttk.Spinbox(r1, from_=1024, to=65535, textvariable=self._vars["server_port"], width=8).pack(side="left", padx=(0, 16))

        ttk.Label(r1, text="Timeout khởi động Chrome (s):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["chrome_startup_timeout_sec"] = tk.IntVar(value=60)
        ttk.Spinbox(r1, from_=15, to=600, increment=5, textvariable=self._vars["chrome_startup_timeout_sec"], width=7).pack(side="left", padx=(0, 16))

        ttk.Label(r1, text="Timeout mất tín hiệu (s):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["chrome_disconnect_timeout_sec"] = tk.IntVar(value=40)
        ttk.Spinbox(r1, from_=15, to=300, increment=5, textvariable=self._vars["chrome_disconnect_timeout_sec"], width=7).pack(side="left")

        r1b = ttk.Frame(wd_box, style="Card.TFrame")
        r1b.pack(fill="x", pady=(4, 2))
        ttk.Label(r1b, text="Chờ kiểm chứng đăng xuất:", style="Card.TLabel", width=24).pack(side="left")
        self._vars["logout_grace_sec"] = tk.IntVar(value=60)
        ttk.Spinbox(r1b, from_=0, to=600, increment=5, textvariable=self._vars["logout_grace_sec"], width=7).pack(side="left", padx=(0, 8))
        ttk.Label(r1b, text="giây  (vd: 60 = chờ 1 phút cho tự đăng nhập lại rồi mới báo động)", style="Muted.TLabel").pack(side="left")

        r2 = ttk.Frame(wd_box, style="Card.TFrame")
        r2.pack(fill="x", pady=4)
        self._vars["alarm_on_startup_fail"] = tk.BooleanVar()
        self._vars["alarm_on_disconnect"] = tk.BooleanVar()
        ttk.Checkbutton(r2, text="Bật loa khi khởi động lỗi không thấy Chrome", variable=self._vars["alarm_on_startup_fail"]).pack(side="left", padx=(0, 16))
        ttk.Checkbutton(r2, text="Bật loa khi đang chạy bị mất kết nối Chrome", variable=self._vars["alarm_on_disconnect"]).pack(side="left")

        r3 = ttk.Frame(wd_box, style="Card.TFrame")
        r3.pack(fill="x", pady=3)
        ttk.Label(r3, text="Từ khóa ca ƯU TIÊN:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["priority_keywords"] = tk.StringVar()
        ttk.Entry(r3, textvariable=self._vars["priority_keywords"]).pack(side="left", fill="x", expand=True)

        ttk.Label(
            wd_box,
            text="Mẹo: Nhập các từ khóa cách nhau bằng dấu phẩy (vd: cấp cứu, thai, 4d). Ca trùng từ khóa sẽ nổi bật màu đỏ và phát còi khẩn cấp!",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        # 3. Database & Giao diện
        db_box = ttk.LabelFrame(self.inner, text="💾 CƠ SỞ DỮ LIỆU & GIAO DIỆN (Tất cả cài đặt lưu trong database.db)", padding=12)
        db_box.pack(fill="x", pady=(0, 10))

        r1 = ttk.Frame(db_box, style="Card.TFrame")
        r1.pack(fill="x", pady=3)
        ttk.Label(r1, text="Thư mục lưu DB:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["data_folder"] = tk.StringVar()
        ttk.Entry(r1, textvariable=self._vars["data_folder"]).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(r1, text="📂 Chọn", width=8, command=self._browse_folder).pack(side="right")

        r2 = ttk.Frame(db_box, style="Card.TFrame")
        r2.pack(fill="x", pady=4)
        ttk.Label(r2, text="Lưu giữ dữ liệu (ngày):", style="Card.TLabel", width=18).pack(side="left")
        self._vars["db_retention_days"] = tk.IntVar(value=7)
        ttk.Spinbox(r2, from_=1, to=365, textvariable=self._vars["db_retention_days"], width=7).pack(side="left", padx=(0, 12))
        ttk.Button(r2, text="🧹 Dọn DB cũ ngay", command=self._cleanup_now).pack(side="left", padx=(0, 20))

        ttk.Label(r2, text="Giao diện:", style="Card.TLabel").pack(side="left", padx=(0, 6))
        self._vars["theme"] = tk.StringVar(value=THEME_KEY_TO_LABEL["light"])
        ttk.Combobox(
            r2,
            textvariable=self._vars["theme"],
            values=list(THEME_KEY_TO_LABEL.values()),
            state="readonly",
            width=24,
        ).pack(side="left")

        r2b = ttk.Frame(db_box, style="Card.TFrame")
        r2b.pack(fill="x", pady=3)
        ttk.Label(r2b, text="Tiêu đề cửa sổ:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["window_title"] = tk.StringVar()
        ttk.Entry(r2b, textvariable=self._vars["window_title"]).pack(side="left", fill="x", expand=True)
        ttk.Label(r2b, text="  (tên trên thanh tiêu đề & taskbar)", style="Muted.TLabel").pack(side="left")

        r3 = ttk.Frame(db_box, style="Card.TFrame")
        r3.pack(fill="x", pady=3)
        ttk.Label(r3, text="Tên hiển thị:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["app_title_custom"] = tk.StringVar()
        ttk.Entry(r3, textvariable=self._vars["app_title_custom"]).pack(side="left", fill="x", expand=True)
        ttk.Label(r3, text="  (để trống = tự đổi theo máy chọn)", style="Muted.TLabel").pack(side="left")

        r3b = ttk.Frame(db_box, style="Card.TFrame")
        r3b.pack(fill="x", pady=4)
        ttk.Label(r3b, text="Kích thước cửa sổ:", style="Card.TLabel", width=18).pack(side="left")
        ttk.Label(r3b, text="Rộng (px):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["window_width"] = tk.IntVar(value=1080)
        ttk.Spinbox(r3b, from_=920, to=2560, increment=20, textvariable=self._vars["window_width"], width=7).pack(side="left", padx=(0, 14))
        ttk.Label(r3b, text="Cao (px):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["window_height"] = tk.IntVar(value=720)
        ttk.Spinbox(r3b, from_=660, to=1600, increment=20, textvariable=self._vars["window_height"], width=7).pack(side="left")

        r4 = ttk.Frame(db_box, style="Card.TFrame")
        r4.pack(fill="x", pady=4)
        self._vars["always_on_top"] = tk.BooleanVar()
        self._vars["confirm_on_close"] = tk.BooleanVar()
        ttk.Checkbutton(r4, text="Ghim cửa sổ luôn nổi trên cùng", variable=self._vars["always_on_top"]).pack(side="left", padx=(0, 20))
        ttk.Checkbutton(r4, text="Hỏi xác nhận trước khi đóng phần mềm", variable=self._vars["confirm_on_close"]).pack(side="left")

        # 3b. Chấm tròn nhấp nháy báo đang hoạt động (trên Header)
        dot_box = ttk.LabelFrame(self.inner, text="CHẤM TRÒN NHẤP NHÁY BÁO HOẠT ĐỘNG (TRÊN TIÊU ĐỀ)", padding=12)
        dot_box.pack(fill="x", pady=(0, 10))

        d1 = ttk.Frame(dot_box, style="Card.TFrame")
        d1.pack(fill="x", pady=3)
        self._vars["blink_dot_enabled"] = tk.BooleanVar()
        self._vars["blink_dot_only_active"] = tk.BooleanVar()
        ttk.Checkbutton(d1, text="Hiển thị chấm tròn nhấp nháy", variable=self._vars["blink_dot_enabled"]).pack(side="left", padx=(0, 24))
        ttk.Checkbutton(d1, text="Chỉ nhấp nháy khi đang BẬT & kết nối tốt", variable=self._vars["blink_dot_only_active"]).pack(side="left")

        d2 = ttk.Frame(dot_box, style="Card.TFrame")
        d2.pack(fill="x", pady=(6, 3))
        ttk.Label(d2, text="Kích thước (px):", style="Card.TLabel").pack(side="left", padx=(0, 6))
        self._vars["blink_dot_size"] = tk.IntVar(value=18)
        ttk.Spinbox(d2, from_=8, to=40, increment=2, textvariable=self._vars["blink_dot_size"], width=6).pack(side="left", padx=(0, 18))

        ttk.Label(d2, text="Tần số (nhịp/giây):", style="Card.TLabel").pack(side="left", padx=(0, 6))
        self._vars["blink_dot_freq_hz"] = tk.DoubleVar(value=0.8)
        ttk.Spinbox(d2, from_=0.2, to=3.0, increment=0.1, textvariable=self._vars["blink_dot_freq_hz"], width=6).pack(side="left", padx=(0, 18))

        ttk.Label(d2, text="Kiểu:", style="Card.TLabel").pack(side="left", padx=(0, 6))
        self._vars["blink_dot_style"] = tk.StringVar(value="pulse")
        ttk.Combobox(
            d2,
            textvariable=self._vars["blink_dot_style"],
            values=["pulse", "blink"],
            state="readonly",
            width=10,
        ).pack(side="left")

        d3 = ttk.Frame(dot_box, style="Card.TFrame")
        d3.pack(fill="x", pady=(6, 2))
        ttk.Label(d3, text="Màu sắc:", style="Card.TLabel").pack(side="left", padx=(0, 6))
        self._vars["blink_dot_color"] = tk.StringVar(value="#ef4444")
        ttk.Entry(d3, textvariable=self._vars["blink_dot_color"], width=11).pack(side="left", padx=(0, 8))

        self.dot_color_preview = tk.Label(d3, text="   ", bg="#ef4444", relief="solid", bd=1)
        self.dot_color_preview.pack(side="left", padx=(0, 10))
        self._vars["blink_dot_color"].trace_add("write", lambda *_: self._refresh_dot_preview())

        RoundedButton(
            d3, text="Chọn màu...", command=self._pick_dot_color,
            bg_color=self.palette["surface_alt"], hover_color=self.palette["border"], fg_color=self.palette["fg"],
            parent_bg=self.palette["surface"], width=120, height=34, radius=9, font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 12))

        for cname, chex in [("Đỏ", "#ef4444"), ("Xanh lá", "#10b981"), ("Xanh dương", "#0ea5e9"), ("Cam", "#f59e0b"), ("Hồng", "#ec4899")]:
            tk.Button(
                d3,
                text=cname,
                bg=chex,
                fg="#ffffff",
                relief="flat",
                padx=8,
                pady=2,
                cursor="hand2",
                font=("Segoe UI", 9, "bold"),
                command=lambda hx=chex: self._vars["blink_dot_color"].set(hx),
            ).pack(side="left", padx=2)

        ttk.Label(
            dot_box,
            text="Gợi ý: Kiểu 'pulse' sáng-mờ dịu mắt hơn 'blink'. Tần số 0.6 – 1.0 Hz rất êm cho mắt khi nhìn lâu.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        # Nút hành động cuối trang cân đối bằng nhau
        btn_row = tk.Frame(self.inner, bg=self.palette["bg"])
        btn_row.pack(fill="x", pady=(10, 14))
        btn_row.columnconfigure(0, weight=1, uniform="set_btn")
        btn_row.columnconfigure(1, weight=1, uniform="set_btn")
        RoundedButton(
            btn_row, text="Lưu tất cả cài đặt", command=self.save_to_config,
            bg_color=self.palette["accent"], hover_color=self.palette["accent_hover"], fg_color="#ffffff",
            parent_bg=self.palette["bg"], width=220, height=44, radius=12, font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        RoundedButton(
            btn_row, text="Khôi phục mặc định", command=self._reset_defaults,
            bg_color=self.palette["surface"], hover_color=self.palette["surface_alt"], fg_color=self.palette["fg"],
            border_color=self.palette["border"], border_width=1,
            parent_bg=self.palette["bg"], width=220, height=44, radius=12, font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=1, sticky="ew", padx=(8, 0))

    def _get_selected_machines_from_ui(self) -> List[str]:
        return [name for name, var in self._machine_vars.items() if var.get()]

    def _refresh_machine_preview(self) -> None:
        if not hasattr(self, "lbl_machine_preview"):
            return
        selected = self._get_selected_machines_from_ui()
        custom_t = self._vars.get("app_title_custom").get() if "app_title_custom" in self._vars else ""
        title = get_effective_app_title(selected, custom_t)
        summary = format_monitoring_summary(selected)
        self.lbl_machine_preview.configure(
            text=f"Xem trước Trang Chính:  {title}   |   Đang theo dõi: {summary}"
        )

    def _select_machine_group(self, group_name: str) -> None:
        for item in MACHINE_CATALOG:
            if item["group"] == group_name and item["full_name"] in self._machine_vars:
                self._machine_vars[item["full_name"]].set(True)
        self._refresh_machine_preview()

    def _select_only_4d(self) -> None:
        for name, var in self._machine_vars.items():
            var.set(name == DEFAULT_MACHINE_NAME)
        self._refresh_machine_preview()

    def _clear_all_machines(self) -> None:
        for var in self._machine_vars.values():
            var.set(False)
        self._refresh_machine_preview()

    def _rebuild_custom_machine_checks(self) -> None:
        for w in self._custom_machines_frame.winfo_children():
            w.destroy()
        if not self._custom_machines:
            return
        tk.Label(
            self._custom_machines_frame,
            text="MÁY TÙY CHỈNH:",
            bg=self.palette["surface"],
            fg=self.palette["accent_text"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(anchor="w", pady=(2, 2))
        for cname in list(self._custom_machines):
            row = ttk.Frame(self._custom_machines_frame, style="Card.TFrame")
            row.pack(fill="x", pady=1)
            if cname not in self._machine_vars:
                v = tk.BooleanVar(value=True)
                v.trace_add("write", lambda *_: self._refresh_machine_preview())
                self._machine_vars[cname] = v
            ttk.Checkbutton(row, text=cname, variable=self._machine_vars[cname]).pack(side="left", padx=(12, 8))
            ttk.Button(row, text="Xóa", width=6, command=lambda n=cname: self._remove_custom_machine(n)).pack(side="left")

    def _add_custom_machine(self) -> None:
        name = self._custom_machine_entry_var.get().strip()
        if not name:
            return
        if name not in self._machine_vars:
            self._custom_machines.append(name)
            v = tk.BooleanVar(value=True)
            v.trace_add("write", lambda *_: self._refresh_machine_preview())
            self._machine_vars[name] = v
            self._rebuild_custom_machine_checks()
        else:
            self._machine_vars[name].set(True)
        self._custom_machine_entry_var.set("")
        self._refresh_machine_preview()

    def _remove_custom_machine(self, name: str) -> None:
        if name in self._custom_machines:
            self._custom_machines.remove(name)
        self._machine_vars.pop(name, None)
        self._rebuild_custom_machine_checks()
        self._refresh_machine_preview()

    def _pick_dot_color(self) -> None:
        current = self._vars["blink_dot_color"].get().strip() or "#ef4444"
        chosen = colorchooser.askcolor(color=current, title="Chọn màu chấm tròn nhấp nháy")
        if chosen and chosen[1]:
            self._vars["blink_dot_color"].set(chosen[1])

    def _refresh_dot_preview(self) -> None:
        col = self._vars["blink_dot_color"].get().strip()
        try:
            self.dot_color_preview.configure(bg=col)
        except Exception:
            pass

    def _toggle_token_visibility(self) -> None:
        self._token_hidden = not self._token_hidden
        self.entry_token.configure(show="*" if self._token_hidden else "")
        self.btn_show_token.configure(text="👁 Hiện" if self._token_hidden else "🙈 Ẩn")

    def _browse_folder(self) -> None:
        folder = filedialog.askdirectory(title="Chọn thư mục lưu cơ sở dữ liệu & cấu hình")
        if folder:
            self._vars["data_folder"].set(folder)

    def _cleanup_now(self) -> None:
        days = max(1, int(self._vars["db_retention_days"].get()))
        p, a, s = self.controller.db.cleanup_old_records(days)
        messagebox.showinfo("Dọn dẹp hoàn tất", f"Đã xóa dữ liệu quá {days} ngày:\n• {p} bệnh nhân\n• {a} log hoạt động\n• {s} log gửi tin")
        self.controller.notify_ui_refresh("patients")

    def _test_telegram(self) -> None:
        # Tạm cập nhật token & chat_id để test ngay cả trước khi bấm Lưu
        self.controller.config.update({
            "telegram_bot_token": self._vars["telegram_bot_token"].get().strip(),
            "telegram_chat_id": self._vars["telegram_chat_id"].get().strip(),
        }, save_now=False)

        def _job():
            ok = self.controller.telegram.send_message(
                f"✅ <b>KẾT NỐI TELEGRAM THÀNH CÔNG!</b>\n"
                f"🖥 Phần mềm <b>Ping Siêu Âm 4D v2.0</b> đang hoạt động tốt.\n"
                f"⏰ Giờ PC: {self.controller.get_now_full()}",
                force=True,
            )
            if ok:
                self.controller.log("✔ Đã gửi tin nhắn Test Telegram thành công!", "SUCCESS")
            else:
                self.controller.log("✖ Gửi tin nhắn Test Telegram thất bại! Kiểm tra lại Token / Chat ID / mạng.", "ERROR")

        threading.Thread(target=_job, daemon=True).start()

    def _open_discover_chats(self) -> None:
        token = self._vars["telegram_bot_token"].get().strip()
        if not token:
            messagebox.showwarning("Thiếu Bot Token", "Hãy nhập Bot Token trước rồi bấm 'Dò Chat ID'.")
            return

        def _fetch():
            ok, chats, err = self.controller.telegram.discover_recent_chats(token_override=token)
            self.after(0, lambda: self._show_discovered_chats_dialog(ok, chats, err))

        threading.Thread(target=_fetch, daemon=True).start()

    def _show_discovered_chats_dialog(self, ok: bool, chats: List[Dict[str, str]], err: str) -> None:
        if not ok:
            messagebox.showerror("Không dò được Chat ID", f"Lỗi: {err}\n\nMẹo: hãy nhắn '/start' vào bot (hoặc thêm bot vào nhóm rồi nhắn 1 tin bất kỳ) rồi thử lại.")
            return
        if not chats:
            messagebox.showinfo(
                "Chưa thấy tin nhắn mới",
                "Chưa tìm thấy người dùng hoặc nhóm nào nhắn cho bot.\n\n"
                "Hãy mở Telegram, nhắn bất kỳ tin gì cho bot (hoặc thêm bot vào nhóm chat rồi nhắn 1 tin), sau đó bấm 'Dò Chat ID' lại.",
            )
            return

        dlg = tk.Toplevel(self)
        dlg.title("Chọn Chat ID cá nhân / nhóm từ Telegram")
        dlg.geometry("620x340")
        dlg.configure(bg=self.palette["bg"])
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        ttk.Label(
            dlg,
            text="Chọn 1 dòng bên dưới rồi bấm nút để điền tự động (nhóm chat có Chat ID âm như -100...):",
            wraplength=580,
        ).pack(anchor="w", padx=12, pady=(12, 8))

        cols = ("title", "type", "chat_id")
        tree = ttk.Treeview(dlg, columns=cols, show="headings", height=8, selectmode="browse")
        tree.heading("title", text="Tên người / Tên nhóm")
        tree.heading("type", text="Loại")
        tree.heading("chat_id", text="Chat ID")
        tree.column("title", width=260, anchor="w")
        tree.column("type", width=120, anchor="center")
        tree.column("chat_id", width=180, anchor="center")
        tree.pack(fill="both", expand=True, padx=12)

        type_map = {"private": "Cá nhân", "group": "Nhóm", "supergroup": "Siêu nhóm", "channel": "Kênh"}
        for idx, c in enumerate(chats):
            tree.insert("", "end", iid=str(idx), values=(c["title"], type_map.get(c["type"], c["type"]), c["chat_id"]))
        if chats:
            tree.selection_set("0")

        btns = tk.Frame(dlg, bg=self.palette["bg"])
        btns.pack(fill="x", padx=12, pady=12)

        def _fill_admin():
            sel = tree.selection()
            if sel:
                c = chats[int(sel[0])]
                self._vars["telegram_chat_id"].set(c["chat_id"])
                dlg.destroy()

        def _fill_viewer():
            sel = tree.selection()
            if sel:
                c = chats[int(sel[0])]
                self._viewer_name_var.set(c["title"])
                self._viewer_chat_id_var.set(c["chat_id"])
                dlg.destroy()

        ttk.Button(btns, text="Điền vào Chat ID chính (Admin)", style="Success.TButton", command=_fill_admin).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Điền vào ô Người nhận phụ / Nhóm", command=_fill_viewer).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Đóng", command=dlg.destroy).pack(side="right")

    def _refresh_viewers_tree(self) -> None:
        self.viewer_tree.delete(*self.viewer_tree.get_children())
        for idx, v in enumerate(self._viewers):
            role_key = str(v.get("role", "notify_only"))
            role_label = ROLE_KEY_TO_LABEL.get(role_key, ROLE_KEY_TO_LABEL["notify_only"])
            status_label = "Đang bật" if v.get("enabled", True) else "Đang tắt"
            self.viewer_tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(v.get("name", ""), v.get("chat_id", ""), role_label, status_label),
            )

    def _on_viewer_select(self, _event=None) -> None:
        sel = self.viewer_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._viewers):
            v = self._viewers[idx]
            self._viewer_name_var.set(str(v.get("name", "")))
            self._viewer_chat_id_var.set(str(v.get("chat_id", "")))
            role_key = str(v.get("role", "notify_only"))
            self._viewer_role_var.set(ROLE_KEY_TO_LABEL.get(role_key, ROLE_KEY_TO_LABEL["notify_only"]))

    def _add_or_update_viewer(self) -> None:
        chat_id = self._viewer_chat_id_var.get().strip()
        if not chat_id:
            messagebox.showwarning("Thiếu Chat ID", "Vui lòng nhập Chat ID Telegram của người nhận.")
            return
        admin_id = self._vars["telegram_chat_id"].get().strip()
        if admin_id and chat_id == admin_id:
            messagebox.showinfo("Trùng Admin", "Chat ID này đã là tài khoản Admin (toàn quyền) ở trên.")
            return
        name = self._viewer_name_var.get().strip() or chat_id
        role_key = ROLE_LABEL_TO_KEY.get(self._viewer_role_var.get(), "notify_only")

        for v in self._viewers:
            if str(v.get("chat_id", "")).strip() == chat_id:
                v["name"] = name
                v["role"] = role_key
                self._refresh_viewers_tree()
                self._viewer_name_var.set("")
                self._viewer_chat_id_var.set("")
                return

        self._viewers.append({
            "name": name,
            "chat_id": chat_id,
            "role": role_key,
            "enabled": True,
        })
        self._refresh_viewers_tree()
        self._viewer_name_var.set("")
        self._viewer_chat_id_var.set("")

    def _toggle_viewer_enabled(self) -> None:
        sel = self.viewer_tree.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn", "Hãy chọn 1 dòng người nhận trong bảng.")
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._viewers):
            self._viewers[idx]["enabled"] = not bool(self._viewers[idx].get("enabled", True))
            self._refresh_viewers_tree()
            self.viewer_tree.selection_set(str(idx))

    def _remove_viewer(self) -> None:
        sel = self.viewer_tree.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn", "Hãy chọn 1 dòng người nhận để xóa.")
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._viewers):
            self._viewers.pop(idx)
            self._refresh_viewers_tree()

    def _test_selected_viewer(self) -> None:
        sel = self.viewer_tree.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn", "Hãy chọn 1 người nhận trong bảng để gửi tin thử.")
            return
        idx = int(sel[0])
        if not (0 <= idx < len(self._viewers)):
            return
        viewer = dict(self._viewers[idx])
        chat_id = str(viewer.get("chat_id", "")).strip()
        role_label = ROLE_KEY_TO_LABEL.get(str(viewer.get("role", "notify_only")), "Chỉ nhận tin")
        self.controller.config.update({
            "telegram_bot_token": self._vars["telegram_bot_token"].get().strip(),
        }, save_now=False)

        def _job():
            ok = self.controller.telegram.send_message(
                f"✅ <b>KẾT NỐI THÀNH CÔNG!</b>\n"
                f"Bạn đã được thêm vào danh sách nhận thông báo <b>Ping Siêu Âm 4D</b>.\n"
                f"🔐 Quyền hạn: <b>{role_label}</b>",
                force=True,
                recipient_chat_id=chat_id,
            )
            if ok:
                self.controller.log(f"✔ Đã gửi tin thử tới {viewer.get('name')} ({chat_id}).", "SUCCESS")
            else:
                self.controller.log(f"✖ Gửi tin thử thất bại tới {viewer.get('name')} ({chat_id}).", "ERROR")

        threading.Thread(target=_job, daemon=True).start()

    def sync_quick_flags(self) -> None:
        """Chỉ đồng bộ cờ bật/tắt Telegram từ Trang Chính mà không ghi đè các ô người dùng đang chỉnh."""
        if "telegram_enabled" in self._vars:
            self._vars["telegram_enabled"].set(bool(self.controller.config.get("telegram_enabled", True)))

    def load_from_config(self) -> None:
        cfg = self.controller.config.get_all()
        for key, var in self._vars.items():
            if key == "theme":
                t_key = str(cfg.get("theme", "light"))
                var.set(THEME_KEY_TO_LABEL.get(t_key, THEME_KEY_TO_LABEL["light"]))
            elif key in cfg:
                var.set(cfg[key])
        self._vars["auto_start_windows"].set(is_windows_autostart_enabled())
        tg_mode = str(cfg.get("telegram_schedule_mode", "always"))
        self._vars["telegram_schedule_mode"].set("active_windows" if tg_mode in ("active_window", "active_windows") else "always")
        t_wins = self.controller.config._normalize_windows(cfg.get("telegram_active_windows"), "11:30", "13:30", 3)
        for i, (en_v, st_v, ed_v) in enumerate(self._tg_win_vars):
            en_v.set(bool(t_wins[i].get("enabled", False)))
            st_v.set(str(t_wins[i].get("start", "00:00")))
            ed_v.set(str(t_wins[i].get("end", "00:00")))
        self._custom_machines = [
            str(x).strip() for x in cfg.get("custom_machines", []) if str(x).strip()
        ]
        # Nếu có máy trong selected_machines chưa nằm trong catalog -> thêm vào custom
        known = {m["full_name"] for m in MACHINE_CATALOG}
        selected = cfg.get("selected_machines", [DEFAULT_MACHINE_NAME])
        if not isinstance(selected, list):
            selected = [DEFAULT_MACHINE_NAME]
        for s in selected:
            ss = str(s).strip()
            if ss and ss not in known and ss not in self._custom_machines:
                self._custom_machines.append(ss)
        self._rebuild_custom_machine_checks()
        sel_low = {str(x).strip().lower() for x in selected}
        for name, var in self._machine_vars.items():
            var.set(name.strip().lower() in sel_low)
        self._refresh_machine_preview()

        raw_viewers = cfg.get("telegram_viewers", [])
        self._viewers = [dict(v) for v in raw_viewers] if isinstance(raw_viewers, list) else []
        self._refresh_viewers_tree()

    def save_to_config(self) -> None:
        try:
            old_theme = self.controller.config.get("theme", "dark")
            tg_wins = [
                {"enabled": bool(en.get()), "start": st.get().strip() or "00:00", "end": ed.get().strip() or "00:00"}
                for en, st, ed in self._tg_win_vars
            ]
            updates = {
                "telegram_enabled": bool(self._vars["telegram_enabled"].get()),
                "telegram_schedule_mode": str(self._vars["telegram_schedule_mode"].get()),
                "telegram_active_windows": tg_wins,
                "telegram_bot_token": self._vars["telegram_bot_token"].get().strip(),
                "telegram_chat_id": self._vars["telegram_chat_id"].get().strip(),
                "telegram_viewers": list(self._viewers),
                "telegram_keep_local_on_sync": bool(self._vars["telegram_keep_local_on_sync"].get()),
                "telegram_send_delay_sec": max(0.5, float(self._vars["telegram_send_delay_sec"].get())),
                "telegram_max_batch": max(1, int(self._vars["telegram_max_batch"].get())),
                "screenshot_quality": max(10, min(95, int(self._vars["screenshot_quality"].get()))),
                "notify_on_startup": bool(self._vars["notify_on_startup"].get()),
                "notify_on_disconnect": bool(self._vars["notify_on_disconnect"].get()),
                "notify_on_logout": bool(self._vars["notify_on_logout"].get()),
                "notify_on_autologin": bool(self._vars["notify_on_autologin"].get()),
                "msg_show_code": bool(self._vars["msg_show_code"].get()),
                "msg_show_diagnosis": bool(self._vars["msg_show_diagnosis"].get()),
                "msg_show_doctor": bool(self._vars["msg_show_doctor"].get()),
                "msg_prefix": self._vars["msg_prefix"].get().strip(),
                "prevent_sleep": bool(self._vars["prevent_sleep"].get()),
                "prevent_screen_off": bool(self._vars["prevent_screen_off"].get()),
                "auto_exit_enabled": bool(self._vars["auto_exit_enabled"].get()),
                "auto_exit_time": self._vars["auto_exit_time"].get().strip() or "07:00",
                "auto_exit_notify": bool(self._vars["auto_exit_notify"].get()),
                "auto_exit_stop_alarm": bool(self._vars["auto_exit_stop_alarm"].get()),
                "auto_start_windows": bool(self._vars["auto_start_windows"].get()),
                "start_minimized": bool(self._vars["start_minimized"].get()),
                "app_title_custom": self._vars["app_title_custom"].get().strip(),
                "window_title": self._vars["window_title"].get().strip(),
                "window_width": max(920, min(2560, int(self._vars["window_width"].get()))),
                "window_height": max(660, min(1600, int(self._vars["window_height"].get()))),
                "selected_machines": self._get_selected_machines_from_ui(),
                "custom_machines": list(self._custom_machines),
                "auto_select_machines_in_chrome": bool(self._vars["auto_select_machines_in_chrome"].get()),
                "server_port": max(1024, min(65535, int(self._vars["server_port"].get()))),
                "chrome_startup_timeout_sec": max(15, int(self._vars["chrome_startup_timeout_sec"].get())),
                "chrome_disconnect_timeout_sec": max(15, int(self._vars["chrome_disconnect_timeout_sec"].get())),
                "logout_grace_sec": max(0, min(600, int(self._vars["logout_grace_sec"].get()))),
                "alarm_on_startup_fail": bool(self._vars["alarm_on_startup_fail"].get()),
                "alarm_on_disconnect": bool(self._vars["alarm_on_disconnect"].get()),
                "priority_keywords": self._vars["priority_keywords"].get().strip(),
                "data_folder": self._vars["data_folder"].get().strip() or DEFAULT_DATA_FOLDER,
                "db_retention_days": max(1, int(self._vars["db_retention_days"].get())),
                "theme": THEME_LABEL_TO_KEY.get(self._vars["theme"].get(), self._vars["theme"].get() if self._vars["theme"].get() in ("light", "dark") else "light"),
                "always_on_top": bool(self._vars["always_on_top"].get()),
                "confirm_on_close": bool(self._vars["confirm_on_close"].get()),
                "blink_dot_enabled": bool(self._vars["blink_dot_enabled"].get()),
                "blink_dot_only_active": bool(self._vars["blink_dot_only_active"].get()),
                "blink_dot_size": max(8, min(40, int(self._vars["blink_dot_size"].get()))),
                "blink_dot_freq_hz": max(0.2, min(3.0, float(self._vars["blink_dot_freq_hz"].get()))),
                "blink_dot_style": self._vars["blink_dot_style"].get() if self._vars["blink_dot_style"].get() in ("pulse", "blink") else "pulse",
                "blink_dot_color": self._vars["blink_dot_color"].get().strip() or "#ef4444",
            }
            self.controller.config.update(updates, save_now=True)
            self.controller.db.set_db_path(self.controller.config.get_db_path())
            self.controller.restart_server_if_needed()
            self.controller.apply_system_power_settings()

            autostart_ok, autostart_msg = set_windows_autostart(updates["auto_start_windows"])
            if not autostart_ok:
                self.controller.log(f"⚠️ {autostart_msg}", "WARNING")

            if self.on_topmost_change:
                self.on_topmost_change(updates["always_on_top"])
            if self.on_theme_change and updates["theme"] != old_theme:
                self.on_theme_change(updates["theme"])
            if self.on_settings_saved:
                self.on_settings_saved()

            self.controller.log("💾 Đã lưu cài đặt hệ thống & Telegram vào database.db!", "SUCCESS")
            messagebox.showinfo("Đã lưu", "Tất cả cài đặt đã được lưu vào database.db thành công!")
        except Exception as e:
            messagebox.showerror("Lỗi lưu cài đặt", f"Vui lòng kiểm tra lại giá trị nhập:\n{e}")

    def _reset_defaults(self) -> None:
        if not messagebox.askyesno("Khôi phục mặc định", "Bạn có chắc muốn đặt lại toàn bộ cấu hình về mặc định không?"):
            return
        self.controller.config.reset_defaults()
        self.load_from_config()
        self.controller.log("↺ Đã khôi phục toàn bộ cấu hình về mặc định.", "WARNING")
        messagebox.showinfo("Hoàn tất", "Đã khôi phục cấu hình mặc định!")
