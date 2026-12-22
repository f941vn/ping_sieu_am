"""Tab 5: Hướng dẫn sử dụng & Danh sách lệnh điều khiển từ xa qua Telegram."""

import tkinter as tk
from tkinter import ttk
from typing import Dict


HELP_TEXT = """
HỆ THỐNG BÁO BỆNH NHÂN SIÊU ÂM 4D — HƯỚNG DẪN NHANH

1. DÀNH CHO NGƯỜI TRỰC PHÒNG SIÊU ÂM (TRANG CHÍNH)
   • Mở phần mềm lên và nhìn khung trạng thái lớn ở Trang Chính:
     "PHẦN MỀM ĐANG HOẠT ĐỘNG TỐT" → có bệnh nhân mới máy sẽ tự báo loa.
   • Khi loa kêu báo có bệnh nhân: nhấn nút đỏ "TẮT LOA NGAY" (hoặc phím Space / Esc).
   • Cần hẹn giờ chỉ báo loa vào ban đêm (vd 22:00 – 06:30): vào tab Âm Thanh →
     chọn "Chỉ phát loa trong khung giờ" rồi bấm Lưu.

2. PHÂN QUYỀN TELEGRAM (TRONG TAB CÀI ĐẶT NÂNG CAO)
   • Admin (Chat ID chính): toàn quyền gửi mọi lệnh bên dưới và chụp màn hình.
   • Quyền "Nhận tin + xem ds/p/tk": chỉ nhận tin ca mới và xem ds, p, tk, help.
   • Quyền "Chỉ nhận tin": chỉ nhận tin nhắn ca mới, không gửi lệnh được.

3. CÁC LỆNH ĐIỀU KHIỂN QUA TELEGRAM
   • ds              : Danh sách ngắn gọn BN còn treo trên máy (tên, tuổi, chỉ định).
   • p  / ping       : Kiểm tra trạng thái máy, lượt quét & giờ phát loa.
   • tk / stats      : Thống kê tổng số ca hôm nay & 5 bệnh nhân gần nhất.
   • ok              : (Admin) Tắt loa cảnh báo ngay từ xa.
   • loa             : (Admin) Bật loa kêu thử để kiểm tra âm lượng.
   • c  / camera     : (Admin) Chụp ảnh màn hình máy tính gửi về điện thoại.
   • off / on        : (Admin) Tạm tắt / bật lại thông báo (lưu vào database.db).
   • mute / unmute   : (Admin) Tắt / mở riêng loa PC (vẫn nhận tin Telegram).
   • snooze 15       : (Admin) Tạm tắt loa PC trong 15 phút.
   • help / ?        : Xem lại danh sách lệnh ngay trên Telegram.

4. LƯU TRỮ DỮ LIỆU & CÀI ĐẶT
   • Toàn bộ bệnh nhân, nhật ký và TẤT CẢ cài đặt (kể cả trạng thái ON/OFF, lịch loa,
     danh sách người nhận Telegram phụ) đều lưu trong database.db tại thư mục ping_sieu_am.
"""


class HelpTab(ttk.Frame):
    """Hiển thị hướng dẫn nhanh và danh sách lệnh Telegram."""

    def __init__(self, parent, palette: Dict[str, str]):
        super().__init__(parent, padding=12)
        container = tk.Frame(
            self,
            bg=palette["surface"],
            highlightbackground=palette["border"],
            highlightthickness=1,
        )
        container.pack(fill="both", expand=True)

        vsb = ttk.Scrollbar(container)
        vsb.pack(side="right", fill="y")

        txt = tk.Text(
            container,
            bg=palette["surface"],
            fg=palette["fg"],
            font=("Segoe UI", 12),
            wrap="word",
            relief="flat",
            padx=16,
            pady=12,
            yscrollcommand=vsb.set,
        )
        txt.insert("1.0", HELP_TEXT.strip())
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True)
        vsb.config(command=txt.yview)
