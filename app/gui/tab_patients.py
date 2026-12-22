"""Tab 2: Danh sách lịch sử bệnh nhân (tìm kiếm, lọc ngày, đọc loa, gửi lại Telegram, xuất CSV)."""

import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List

from app.gui.widgets import RoundedButton
from app.monitor_server import MonitorController


class PatientsTab(ttk.Frame):
    """Bảng quản lý và tra cứu danh sách bệnh nhân siêu âm đã ghi nhận."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent, padding=12)
        self.controller = controller
        self.palette = palette
        self._rows_cache: Dict[str, Dict[str, Any]] = {}

        self.filter_days_var = tk.StringVar(value="Hôm nay")
        self.search_var = tk.StringVar(value="")

        self._build_toolbar()
        self._build_table()
        self._build_footer()
        self.refresh_table()

    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))

        ttk.Label(bar, text="Khoảng thời gian:").pack(side="left", padx=(0, 6))
        cb = ttk.Combobox(
            bar,
            textvariable=self.filter_days_var,
            values=["Hôm nay", "3 ngày gần đây", "7 ngày gần đây", "Tất cả"],
            state="readonly",
            width=16,
        )
        cb.pack(side="left", padx=(0, 12))
        cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_table())

        ttk.Label(bar, text="Tìm kiếm:").pack(side="left", padx=(0, 6))
        search_entry = ttk.Entry(bar, textvariable=self.search_var, width=28)
        search_entry.pack(side="left", padx=(0, 8))
        search_entry.bind("<Return>", lambda _e: self.refresh_table())
        search_entry.bind("<KeyRelease>", lambda _e: self.refresh_table())

        RoundedButton(
            bar, text="Làm mới", command=self.refresh_table,
            bg_color=self.palette["surface"], hover_color=self.palette["surface_alt"], fg_color=self.palette["fg"],
            border_color=self.palette["border"], border_width=1, parent_bg=self.palette["bg"],
            width=130, height=38, radius=11, font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=4)
        RoundedButton(
            bar, text="Xuất Excel (CSV)", command=self._export_csv,
            bg_color=self.palette["accent"], hover_color=self.palette["accent_hover"], fg_color="#ffffff",
            parent_bg=self.palette["bg"], width=165, height=38, radius=11, font=("Segoe UI", 10, "bold"),
        ).pack(side="right")

    def _build_table(self) -> None:
        container = ttk.Frame(self)
        container.pack(fill="both", expand=True)

        cols = ("created_at", "patient_code", "name", "age", "indication", "diagnosis", "doctor")
        self.tree = ttk.Treeview(container, columns=cols, show="headings", selectmode="browse")

        headings = {
            "created_at": ("Thời gian nhận", 130),
            "patient_code": ("Mã BN", 90),
            "name": ("Họ và tên", 170),
            "age": ("Tuổi", 50),
            "indication": ("Chỉ định siêu âm", 240),
            "diagnosis": ("Chẩn đoán", 210),
            "doctor": ("Bác sĩ CĐ", 120),
        }
        for col, (title, width) in headings.items():
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, minwidth=45, anchor="w")

        vsb = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(container, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)

        self.tree.tag_configure("priority", foreground=self.palette["danger"])
        self.tree.bind("<Double-1>", lambda _e: self._show_selected_detail())

    def _build_footer(self) -> None:
        p = self.palette
        foot = ttk.Frame(self)
        foot.pack(fill="x", pady=(10, 0))

        self.lbl_count = ttk.Label(foot, text="Tổng: 0 bệnh nhân")
        self.lbl_count.pack(side="left")

        btns = tk.Frame(foot, bg=p["bg"])
        btns.pack(side="right")
        RoundedButton(
            btns, text="Đọc tên trên loa", command=self._speak_selected,
            bg_color=p["surface"], hover_color=p["surface_alt"], fg_color=p["fg"],
            border_color=p["border"], border_width=1, parent_bg=p["bg"],
            width=165, height=38, radius=11, font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 8))
        RoundedButton(
            btns, text="Gửi lại Telegram", command=self._resend_selected,
            bg_color=p["surface"], hover_color=p["surface_alt"], fg_color=p["fg"],
            border_color=p["border"], border_width=1, parent_bg=p["bg"],
            width=165, height=38, radius=11, font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 8))
        RoundedButton(
            btns, text="Xem chi tiết", command=self._show_selected_detail,
            bg_color=p["accent"], hover_color=p["accent_hover"], fg_color="#ffffff",
            parent_bg=p["bg"], width=165, height=38, radius=11, font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

    def _get_days_param(self):
        val = self.filter_days_var.get()
        if val == "Hôm nay":
            return 1
        if val == "3 ngày gần đây":
            return 3
        if val == "7 ngày gần đây":
            return 7
        return None

    def refresh_table(self) -> None:
        rows: List[Dict[str, Any]] = self.controller.db.get_patients(
            days=self._get_days_param(),
            search_text=self.search_var.get(),
            limit=500,
        )
        self.tree.delete(*self.tree.get_children())
        self._rows_cache.clear()

        for idx, r in enumerate(rows):
            iid = f"row_{idx}"
            self._rows_cache[iid] = r
            tags = ("priority",) if r.get("priority") else ()
            name_disp = f"🔥 {r.get('name', '')}" if r.get("priority") else r.get("name", "")
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    r.get("created_at", ""),
                    r.get("patient_code", ""),
                    name_disp,
                    r.get("age", ""),
                    r.get("indication", ""),
                    r.get("diagnosis", ""),
                    r.get("doctor", ""),
                ),
                tags=tags,
            )
        self.lbl_count.configure(text=f"Hiển thị: {len(rows)} bệnh nhân")

    def _get_selected_patient(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn bệnh nhân", "Vui lòng chọn 1 dòng bệnh nhân trong bảng.")
            return None
        return self._rows_cache.get(sel[0])

    def _show_selected_detail(self) -> None:
        p = self._get_selected_patient()
        if not p:
            return
        detail = (
            f"Họ tên: {p.get('name', '')} ({p.get('age', '')} tuổi)\n"
            f"Mã BN: {p.get('patient_code', '')}\n"
            f"Giờ chỉ định: {p.get('order_time', '')}\n"
            f"Giờ nhận hệ thống: {p.get('created_at', '')}\n"
            f"Chỉ định: {p.get('indication', '')}\n"
            f"Chẩn đoán: {p.get('diagnosis', '')}\n"
            f"Bác sĩ chỉ định: {p.get('doctor', '')}\n"
            f"Mức ưu tiên: {'🔥 ƯU TIÊN' if p.get('priority') else 'Bình thường'}"
        )
        messagebox.showinfo("Chi tiết bệnh nhân", detail)

    def _resend_selected(self) -> None:
        p = self._get_selected_patient()
        if not p:
            return
        msg = self.controller.format_patient_telegram_msg(p, is_priority=bool(p.get("priority")))

        def _job():
            ok = self.controller.telegram.send_message(msg, force=True)
            if ok:
                self.controller.log(f"📨 Đã gửi lại thông tin BN '{p.get('name')}' tới Telegram.", "SUCCESS")
            else:
                self.controller.log(f"❌ Gửi lại BN '{p.get('name')}' thất bại.", "ERROR")

        threading.Thread(target=_job, daemon=True).start()

    def _speak_selected(self) -> None:
        p = self._get_selected_patient()
        if not p:
            return
        text = self.controller._build_tts_text(p)
        self.controller.sound.speak_text(text, rate=int(self.controller.config.get("tts_rate", 165)))
        self.controller.log(f"🗣 Đang đọc tên BN: {p.get('name')}", "INFO")

    def _export_csv(self) -> None:
        filepath = filedialog.asksaveasfilename(
            title="Xuất danh sách bệnh nhân ra CSV",
            defaultextension=".csv",
            filetypes=[("CSV UTF-8 (Excel)", "*.csv"), ("Tất cả file", "*.*")],
            initialfile="danh_sach_sieu_am.csv",
        )
        if not filepath:
            return
        try:
            count = self.controller.db.export_patients_csv(filepath, days=self._get_days_param())
            messagebox.showinfo("Xuất CSV thành công", f"Đã xuất {count} bệnh nhân ra file:\n{filepath}")
            self.controller.log(f"📥 Đã xuất {count} bệnh nhân ra {filepath}", "SUCCESS")
        except Exception as e:
            messagebox.showerror("Lỗi xuất CSV", f"Không thể xuất file:\n{e}")
