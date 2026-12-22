"""Tab 1: Trang Chính tối giản & thân thiện cho phòng trực (trạng thái dễ hiểu, số liệu & danh sách BN hôm nay)."""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List

from app.monitor_server import MonitorController


class DashboardTab(ttk.Frame):
    """Màn hình chính tối giản: báo rõ phần mềm đang hoạt động và danh sách bệnh nhân quét được."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent, padding=14)
        self.controller = controller
        self.palette = palette
        self._rows_cache: Dict[str, Dict[str, Any]] = {}

        self._build_status_banner()
        self._build_kpi_row()
        self._build_today_patients()
        self.refresh_patients()

    def _build_status_banner(self) -> None:
        p = self.palette
        self.banner = tk.Frame(
            self,
            bg=p["surface"],
            highlightbackground=p["success"],
            highlightthickness=2,
            padx=20,
            pady=16,
        )
        self.banner.pack(fill="x", pady=(0, 14))

        self.lbl_banner_title = tk.Label(
            self.banner,
            text="ĐANG CHỜ KẾT NỐI TRANG SIÊU ÂM...",
            bg=p["surface"],
            fg=p["warning"],
            font=("Segoe UI", 16, "bold"),
            anchor="w",
        )
        self.lbl_banner_title.pack(fill="x")

        self.lbl_banner_sub = tk.Label(
            self.banner,
            text="Hãy mở Google Chrome và đăng nhập vào trang phòng siêu âm 4D.",
            bg=p["surface"],
            fg=p["fg_muted"],
            font=("Segoe UI", 12),
            anchor="w",
        )
        self.lbl_banner_sub.pack(fill="x", pady=(4, 0))

    def _build_kpi_row(self) -> None:
        kpi_frame = ttk.Frame(self)
        kpi_frame.pack(fill="x", pady=(0, 14))
        for i in range(3):
            kpi_frame.columnconfigure(i, weight=1, uniform="kpi")

        self.lbl_waiting = self._make_kpi_card(kpi_frame, 0, "ĐANG CHỜ TRÊN MÁY", "-- ca")
        self.lbl_today = self._make_kpi_card(kpi_frame, 1, "BỆNH NHÂN HÔM NAY", "0 ca")
        self.lbl_scans = self._make_kpi_card(kpi_frame, 2, "SỐ LƯỢT ĐÃ QUÉT", "0")

    def _make_kpi_card(self, parent, col: int, title: str, value: str):
        card = tk.Frame(
            parent,
            bg=self.palette["surface"],
            highlightbackground=self.palette["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 10, 0))

        tk.Label(
            card,
            text=title,
            bg=self.palette["surface"],
            fg=self.palette["fg_muted"],
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill="x")

        val_lbl = tk.Label(
            card,
            text=value,
            bg=self.palette["surface"],
            fg=self.palette["accent"],
            font=("Segoe UI", 26, "bold"),
            anchor="w",
        )
        val_lbl.pack(fill="x", pady=(6, 0))
        return val_lbl

    def _build_today_patients(self) -> None:
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 6))

        ttk.Label(
            header,
            text="DANH SÁCH BỆNH NHÂN QUÉT ĐƯỢC HÔM NAY",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")

        self.lbl_list_note = ttk.Label(
            header,
            text="",
            font=("Segoe UI", 11),
            foreground=self.palette["fg_muted"],
        )
        self.lbl_list_note.pack(side="right")

        container = tk.Frame(
            self,
            bg=self.palette["surface"],
            highlightbackground=self.palette["border"],
            highlightthickness=1,
        )
        container.pack(fill="both", expand=True)

        cols = ("time", "name", "age", "indication")
        self.tree = ttk.Treeview(container, columns=cols, show="headings", selectmode="browse")

        self.tree.heading("time", text="Giờ nhận")
        self.tree.heading("name", text="Họ và tên")
        self.tree.heading("age", text="Tuổi")
        self.tree.heading("indication", text="Chỉ định siêu âm")

        self.tree.column("time", width=110, minwidth=80, anchor="center", stretch=False)
        self.tree.column("name", width=260, minwidth=150, anchor="w", stretch=False)
        self.tree.column("age", width=80, minwidth=60, anchor="center", stretch=False)
        self.tree.column("indication", width=480, minwidth=200, anchor="w", stretch=True)

        vsb = ttk.Scrollbar(container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.tag_configure("priority", foreground=self.palette["danger"])
        self.tree.bind("<Double-1>", lambda _e: self._show_detail())

    def refresh_patients(self) -> None:
        rows: List[Dict[str, Any]] = self.controller.db.get_patients(days=1, limit=200)
        self.tree.delete(*self.tree.get_children())
        self._rows_cache.clear()

        for idx, r in enumerate(rows):
            iid = f"d_{idx}"
            self._rows_cache[iid] = r
            created = str(r.get("created_at", ""))
            short_time = created[11:16] if len(created) >= 16 else created
            name_disp = r.get("name", "")
            tags = ()
            if r.get("priority"):
                name_disp = f"★ {name_disp}"
                tags = ("priority",)
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    short_time,
                    name_disp,
                    r.get("age", ""),
                    r.get("indication", ""),
                ),
                tags=tags,
            )

        if rows:
            self.lbl_list_note.configure(text=f"Nhấp đúp vào dòng để xem chi tiết ({len(rows)} ca)")
        else:
            self.lbl_list_note.configure(text="Chưa có ca mới hôm nay — phần mềm vẫn đang tự động theo dõi.")

    def _show_detail(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        p = self._rows_cache.get(sel[0])
        if not p:
            return
        detail = (
            f"Họ tên: {p.get('name', '')} ({p.get('age', '')} tuổi)\n"
            f"Giờ nhận: {p.get('created_at', '')}\n"
            f"Chỉ định: {p.get('indication', '')}\n"
            f"Chẩn đoán: {p.get('diagnosis', '')}\n"
            f"Bác sĩ chỉ định: {p.get('doctor', '')}"
        )
        messagebox.showinfo("Thông tin bệnh nhân", detail)

    def refresh_status(self, snapshot: Dict[str, Any], stats: Dict[str, int]) -> None:
        p = self.palette

        # 3 con số lớn, rõ ràng
        w = snapshot["waiting_count"]
        self.lbl_waiting.configure(text=f"{w} ca" if w >= 0 else "-- ca")
        self.lbl_today.configure(text=f"{stats['today_patients']} ca")
        self.lbl_scans.configure(text=f"{snapshot['total_scans']}")

        # Banner trạng thái thân thiện, dễ hiểu ngay cả nửa đêm
        if snapshot["is_alarm_playing"]:
            rem = snapshot["alarm_remaining_sec"]
            self.banner.configure(highlightbackground=p["danger"])
            self.lbl_banner_title.configure(
                text=f"CÓ BỆNH NHÂN MỚI — ĐANG PHÁT LOA ({rem}s)",
                fg=p["danger"],
            )
            self.lbl_banner_sub.configure(
                text="Bấm nút TẮT LOA NGAY ở góc phải trên (hoặc nhấn phím Space) để tắt chuông.",
            )
        elif not snapshot["is_bot_active"]:
            self.banner.configure(highlightbackground=p["warning"])
            self.lbl_banner_title.configure(
                text="PHẦN MỀM ĐANG TẠM TẮT (OFF)",
                fg=p["warning"],
            )
            self.lbl_banner_sub.configure(
                text="Hiện không báo loa và không gửi tin. Bấm nút ĐANG TẮT (OFF) để bật lại.",
            )
        elif snapshot["chrome_status"] == "waiting":
            self.banner.configure(highlightbackground=p["warning"])
            self.lbl_banner_title.configure(
                text="ĐANG CHỜ KẾT NỐI TRANG SIÊU ÂM...",
                fg=p["warning"],
            )
            self.lbl_banner_sub.configure(
                text="Hãy đảm bảo Chrome đang mở trang danh sách chờ siêu âm 4D.",
            )
        elif snapshot["chrome_status"] == "disconnected":
            self.banner.configure(highlightbackground=p["danger"])
            self.lbl_banner_title.configure(
                text=f"MẤT KẾT NỐI TRANG SIÊU ÂM ({snapshot['elapsed_sec']} giây)",
                fg=p["danger"],
            )
            self.lbl_banner_sub.configure(
                text="Vui lòng kiểm tra lại tab Chrome phòng siêu âm hoặc kết nối mạng.",
            )
        else:
            # Chrome đang kết nối tốt & bot đang bật
            if not snapshot.get("sound_enabled", True):
                self.banner.configure(highlightbackground=p["warning"])
                self.lbl_banner_title.configure(
                    text="ĐANG HOẠT ĐỘNG — LOA ĐANG TẮT TRONG CÀI ĐẶT",
                    fg=p["warning"],
                )
                self.lbl_banner_sub.configure(
                    text="Vẫn theo dõi bệnh nhân & gửi Telegram. Bật lại loa trong tab Âm Thanh nếu cần.",
                )
            elif snapshot["is_muted"]:
                self.banner.configure(highlightbackground=p["warning"])
                self.lbl_banner_title.configure(
                    text="ĐANG HOẠT ĐỘNG — ĐÃ TẠM TẮT TIẾNG LOA",
                    fg=p["warning"],
                )
                self.lbl_banner_sub.configure(
                    text="Vẫn quét bệnh nhân & gửi Telegram. Mở lại loa ở tab Nhật Ký.",
                )
            elif snapshot["snooze_remaining_sec"] > 0:
                s = snapshot["snooze_remaining_sec"]
                self.banner.configure(highlightbackground=p["warning"])
                self.lbl_banner_title.configure(
                    text=f"ĐANG HOẠT ĐỘNG — TẠM NGHỈ LOA ({s // 60}p{s % 60:02d}s)",
                    fg=p["warning"],
                )
                self.lbl_banner_sub.configure(
                    text="Hết thời gian nghỉ loa sẽ tự động bật lại bình thường.",
                )
            elif not snapshot.get("sound_allowed", True):
                self.banner.configure(highlightbackground=p["accent"])
                self.lbl_banner_title.configure(
                    text="ĐANG HOẠT ĐỘNG — CHƯA TỚI GIỜ PHÁT LOA",
                    fg=p["accent"],
                )
                self.lbl_banner_sub.configure(
                    text=f"{snapshot.get('sound_schedule_text', '')} • Phần mềm vẫn theo dõi & lưu danh sách.",
                )
            else:
                self.banner.configure(highlightbackground=p["success"])
                self.lbl_banner_title.configure(
                    text="PHẦN MỀM ĐANG HOẠT ĐỘNG TỐT",
                    fg=p["success"],
                )
                self.lbl_banner_sub.configure(
                    text=f"Sẽ tự động báo loa khi có bệnh nhân mới ({snapshot.get('sound_schedule_text', 'Sẵn sàng')}).",
                )
