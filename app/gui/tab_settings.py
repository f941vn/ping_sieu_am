"""Tab 4: Cài đặt hệ thống (Telegram, Watchdog Chrome, Từ khóa ưu tiên, Database, Giao diện)."""

import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable, Dict, List, Optional

from app.config_manager import DEFAULT_DATA_FOLDER
from app.monitor_server import MonitorController

ROLE_KEY_TO_LABEL = {
    "notify_only": "Chỉ nhận tin",
    "viewer": "Nhận tin + xem ds/p/tk",
}
ROLE_LABEL_TO_KEY = {v: k for k, v in ROLE_KEY_TO_LABEL.items()}


class SettingsTab(ttk.Frame):
    """Màn hình tùy chỉnh mọi tham số của hệ thống."""

    def __init__(
        self,
        parent,
        controller: MonitorController,
        palette: Dict[str, str],
        on_theme_change: Optional[Callable[[str], None]] = None,
        on_topmost_change: Optional[Callable[[bool], None]] = None,
    ):
        super().__init__(parent)
        self.controller = controller
        self.palette = palette
        self.on_theme_change = on_theme_change
        self.on_topmost_change = on_topmost_change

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
        self._token_hidden = True
        self._build_ui()
        self.load_from_config()

    def _bind_mousewheel(self, widget) -> None:
        def _on_wheel(event):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        widget.bind("<Enter>", lambda _e: self.canvas.bind_all("<MouseWheel>", _on_wheel))
        widget.bind("<Leave>", lambda _e: self.canvas.unbind_all("<MouseWheel>"))

    def _build_ui(self) -> None:
        # 1. Cấu hình Telegram
        tg_box = ttk.LabelFrame(self.inner, text="📨 CẤU HÌNH TELEGRAM BOT", padding=12)
        tg_box.pack(fill="x", pady=(0, 10))

        r = ttk.Frame(tg_box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        self._vars["telegram_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(r, text="Bật gửi thông báo qua Telegram", variable=self._vars["telegram_enabled"]).pack(side="left")
        ttk.Button(r, text="📨 Gửi tin nhắn Test", style="Success.TButton", command=self._test_telegram).pack(side="right")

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
        ttk.Label(r, text="Chat ID:", style="Card.TLabel", width=18).pack(side="left")
        self._vars["telegram_chat_id"] = tk.StringVar()
        ttk.Entry(r, textvariable=self._vars["telegram_chat_id"], width=24).pack(side="left", padx=(0, 16))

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
        r_msg.pack(fill="x", pady=(2, 0))
        ttk.Label(r_msg, text="Nội dung tin bệnh nhân:", style="Card.TLabel").pack(side="left", padx=(0, 10))
        self._vars["msg_show_code"] = tk.BooleanVar()
        self._vars["msg_show_diagnosis"] = tk.BooleanVar()
        self._vars["msg_show_doctor"] = tk.BooleanVar()
        ttk.Checkbutton(r_msg, text="Hiện Mã BN", variable=self._vars["msg_show_code"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(r_msg, text="Hiện Chẩn đoán", variable=self._vars["msg_show_diagnosis"]).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(r_msg, text="Hiện Bác sĩ CĐ", variable=self._vars["msg_show_doctor"]).pack(side="left")

        # 1b. Phân quyền nhiều người nhận Telegram phụ
        vw_box = ttk.LabelFrame(self.inner, text="NGƯỜI NHẬN TELEGRAM PHỤ (PHÂN QUYỀN THẤP HƠN ADMIN)", padding=12)
        vw_box.pack(fill="x", pady=(0, 10))

        ttk.Label(
            vw_box,
            text="Chat ID ở khung trên là Admin (toàn quyền). Những người thêm bên dưới chỉ nhận tin hoặc chỉ xem danh sách, không thể tắt/bật bot hay chụp màn hình.",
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

        v_btns = ttk.Frame(vw_box, style="Card.TFrame")
        v_btns.pack(fill="x")
        ttk.Button(v_btns, text="Thêm / Cập nhật", style="Success.TButton", command=self._add_or_update_viewer).pack(side="left", padx=(0, 8))
        ttk.Button(v_btns, text="Bật / Tắt", command=self._toggle_viewer_enabled).pack(side="left", padx=(0, 8))
        ttk.Button(v_btns, text="Gửi tin thử", command=self._test_selected_viewer).pack(side="left", padx=(0, 8))
        ttk.Button(v_btns, text="Xóa", style="Danger.TButton", command=self._remove_viewer).pack(side="right")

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
        self._vars["theme"] = tk.StringVar(value="dark")
        ttk.Combobox(r2, textvariable=self._vars["theme"], values=["dark", "light"], state="readonly", width=10).pack(side="left")

        r3 = ttk.Frame(db_box, style="Card.TFrame")
        r3.pack(fill="x", pady=3)
        self._vars["always_on_top"] = tk.BooleanVar()
        self._vars["confirm_on_close"] = tk.BooleanVar()
        ttk.Checkbutton(r3, text="📌 Ghim cửa sổ luôn nổi trên cùng (Always on Top)", variable=self._vars["always_on_top"]).pack(side="left", padx=(0, 16))
        ttk.Checkbutton(r3, text="Hỏi xác nhận trước khi đóng phần mềm", variable=self._vars["confirm_on_close"]).pack(side="left")

        # Nút hành động cuối trang
        btn_row = ttk.Frame(self.inner)
        btn_row.pack(fill="x", pady=(6, 10))
        ttk.Button(btn_row, text="💾 Lưu Tất Cả Cài Đặt", style="Accent.TButton", command=self.save_to_config).pack(side="left", padx=(0, 10))
        ttk.Button(btn_row, text="↺ Khôi Phục Mặc Định", command=self._reset_defaults).pack(side="left")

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

    def load_from_config(self) -> None:
        cfg = self.controller.config.get_all()
        for key, var in self._vars.items():
            if key in cfg:
                var.set(cfg[key])
        raw_viewers = cfg.get("telegram_viewers", [])
        self._viewers = [dict(v) for v in raw_viewers] if isinstance(raw_viewers, list) else []
        self._refresh_viewers_tree()

    def save_to_config(self) -> None:
        try:
            old_theme = self.controller.config.get("theme", "dark")
            updates = {
                "telegram_enabled": bool(self._vars["telegram_enabled"].get()),
                "telegram_bot_token": self._vars["telegram_bot_token"].get().strip(),
                "telegram_chat_id": self._vars["telegram_chat_id"].get().strip(),
                "telegram_viewers": list(self._viewers),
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
                "server_port": max(1024, min(65535, int(self._vars["server_port"].get()))),
                "chrome_startup_timeout_sec": max(15, int(self._vars["chrome_startup_timeout_sec"].get())),
                "chrome_disconnect_timeout_sec": max(15, int(self._vars["chrome_disconnect_timeout_sec"].get())),
                "alarm_on_startup_fail": bool(self._vars["alarm_on_startup_fail"].get()),
                "alarm_on_disconnect": bool(self._vars["alarm_on_disconnect"].get()),
                "priority_keywords": self._vars["priority_keywords"].get().strip(),
                "data_folder": self._vars["data_folder"].get().strip() or DEFAULT_DATA_FOLDER,
                "db_retention_days": max(1, int(self._vars["db_retention_days"].get())),
                "theme": self._vars["theme"].get(),
                "always_on_top": bool(self._vars["always_on_top"].get()),
                "confirm_on_close": bool(self._vars["confirm_on_close"].get()),
            }
            self.controller.config.update(updates, save_now=True)
            self.controller.db.set_db_path(self.controller.config.get_db_path())
            self.controller.restart_server_if_needed()

            if self.on_topmost_change:
                self.on_topmost_change(updates["always_on_top"])
            if self.on_theme_change and updates["theme"] != old_theme:
                self.on_theme_change(updates["theme"])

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
