"""Tab Hướng Dẫn sử dụng & danh sách lệnh Telegram."""

import tkinter as tk
from tkinter import ttk
from typing import Dict

from app.gui.widgets import RoundedCard

HELP_TEXT = """
HỆ THỐNG BÁO BỆNH NHÂN SIÊU ÂM 4D — HƯỚNG DẪN NHANH

1. DÀNH CHO NGƯỜI TRỰC PHÒNG SIÊU ÂM (TRANG CHÍNH)
   • Mở phần mềm lên và nhìn thẻ trạng thái màu xanh:
     "Phần mềm đang hoạt động tốt" → có bệnh nhân mới máy sẽ tự báo loa.
   • Tích / gạt công tắc "Gửi tin nhắn Telegram" để bật hoặc tắt nhận tin qua điện thoại.
   • Tích / gạt công tắc "Phát loa báo bệnh nhân trên máy tính" để bật hoặc tắt chuông loa.
   • Khi loa kêu: nhấn nút đỏ "TẮT LOA NGAY" ở góc phải trên (hoặc phím Space / Esc).

2. HẸN GIỜ BÁO LOA & QUẢN LÝ MÁY TÍNH
   • Vào mục Âm Thanh → chọn "Chỉ phát loa trong khung giờ" (vd: 22:00 – 06:30 trực đêm).
   • Vào mục Cài Đặt → khung "Quản lý máy tính & Tự động hóa":
       – Ngăn máy tính vào trạng thái ngủ (Sleep).
       – Ngăn tự động tắt màn hình.
       – Hẹn giờ tự thoát phần mềm hằng ngày (vd: 07:00 sáng).
       – Tự khởi động cùng Windows & khởi động thu nhỏ.

3. PHÂN QUYỀN TELEGRAM & NHÓM CHAT (TRONG MỤC CÀI ĐẶT)
   • Chat ID chính: hỗ trợ ID cá nhân hoặc ID nhóm (số âm, vd: -1001234567890).
   • Quyền "Nhận tin + xem ds/p/tk": nhận tin ca mới và chỉ xem ds, p, tk, help.
   • Quyền "Chỉ nhận tin": chỉ nhận thông báo ca mới, không gửi lệnh điều khiển được.
   • Nút "Dò Chat ID": tự tìm ID người/nhóm vừa nhắn cho bot (không cần tra thủ công).
   • Chạy trên nhiều máy: nên tạo Bot Token riêng qua @BotFather cho mỗi máy độc lập
     và tích "Giữ riêng tài khoản Telegram máy này khi đồng bộ GitHub".

4. CÁC LỆNH ĐIỀU KHIỂN QUA TELEGRAM
   • ds              : Danh sách ngắn gọn BN còn treo trên máy (tên, tuổi, chỉ định).
   • p  / ping       : Kiểm tra trạng thái máy, lượt quét & giờ phát loa.
   • tk / stats      : Thống kê tổng số ca hôm nay & 5 bệnh nhân gần nhất.
   • ok              : (Admin) Tắt loa cảnh báo ngay từ xa.
   • loa             : (Admin) Bật loa kêu thử để kiểm tra âm lượng.
   • test            : (Admin) Gửi 1 ca bệnh giả lập để test toàn hệ thống (loa + TTS + tin nhắn).
   • c  / camera     : (Admin) Chụp ảnh màn hình máy tính gửi về điện thoại.
   • off / on        : (Admin) Tạm tắt / bật lại thông báo (lưu trong database.db).
   • mute / unmute   : (Admin) Tắt / mở riêng loa PC (vẫn nhận tin Telegram).
   • snooze 15       : (Admin) Tạm tắt loa PC trong 15 phút.
   • help / ?        : Xem lại danh sách lệnh ngay trên Telegram.

5. LƯU TRỮ DỮ LIỆU & CÀI ĐẶT
   • Toàn bộ bệnh nhân, nhật ký và TẤT CẢ cài đặt (kể cả ON/OFF, lịch loa,
     phân quyền Telegram, quản lý máy tính) đều lưu trong database.db tại thư mục ping_sieu_am.
"""


class HelpTab(ttk.Frame):
    """Hiển thị hướng dẫn nhanh và danh sách lệnh Telegram."""

    def __init__(self, parent, palette: Dict[str, str]):
        super().__init__(parent)
        card = RoundedCard(
            self,
            fill_color=palette["surface"],
            border_color=palette["border"],
            border_width=1,
            outer_bg=palette["bg"],
            radius=16,
            pad_x=18,
            pad_y=14,
            height=400,
        )
        card.pack(fill="both", expand=True, pady=(2, 0))
        container = card.inner

        vsb = ttk.Scrollbar(container)
        vsb.pack(side="right", fill="y")

        txt = tk.Text(
            container,
            bg=palette["surface"],
            fg=palette["fg"],
            font=("Segoe UI", 11),
            wrap="word",
            relief="flat",
            padx=10,
            pady=8,
            spacing2=3,
            yscrollcommand=vsb.set,
        )
        txt.insert("1.0", HELP_TEXT.strip())
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True)
        vsb.config(command=txt.yview)
