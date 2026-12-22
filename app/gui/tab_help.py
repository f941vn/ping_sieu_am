"""Tab 5: Hướng dẫn sử dụng & Danh sách lệnh điều khiển từ xa qua Telegram."""

import tkinter as tk
from tkinter import ttk
from typing import Dict


HELP_TEXT = """
HỆ THỐNG BÁO BỆNH NHÂN SIÊU ÂM 4D — HƯỚNG DẪN NHANH

1. PHÍM TẮT TRÊN CỬA SỔ PHẦN MỀM
   • Space hoặc Esc  : Tắt loa cảnh báo ngay lập tức.
   • Double-click BN : Xem chi tiết bệnh nhân trong tab Bệnh Nhân.

2. CÁC LỆNH ĐIỀU KHIỂN QUA TELEGRAM
   • ds              : Xem danh sách ngắn gọn BN còn treo trên máy (tên, tuổi, chỉ định).
   • p  / ping       : Kiểm tra kết nối Chrome, số ca đang chờ, số ca hôm nay & trạng thái loa.
   • c  / camera     : Chụp ảnh màn hình máy tính gửi về điện thoại.
   • ok              : Tắt loa cảnh báo ngay lập tức từ xa.
   • loa             : Bật loa kêu thử để kiểm tra âm lượng.
   • off             : Tạm dừng báo cáo thường xuyên (được lưu vào database.db).
                       Khi khởi động lại ở trạng thái OFF, bot chỉ nhắn 1 tin báo đã chạy.
   • on              : Bật lại thông báo (được lưu vào database.db).
   • mute / unmute   : Tắt / mở riêng loa PC (vẫn nhận tin Telegram).
   • snooze 15       : Tạm tắt loa PC trong 15 phút (có thể đổi số phút tùy ý).
   • tk / stats      : Thống kê tổng số ca hôm nay & 5 bệnh nhân gần nhất.
   • help / ?        : Bot gửi lại danh sách lệnh ngay trên Telegram.

3. LƯU TRỮ DỮ LIỆU & CÀI ĐẶT
   • Toàn bộ dữ liệu bệnh nhân, nhật ký và TẤT CẢ cài đặt (bao gồm trạng thái ON/OFF)
     đều được lưu cục bộ trong database.db tại thư mục ping_sieu_am.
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
