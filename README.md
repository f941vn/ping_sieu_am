# 🩺 Ping Siêu Âm 4D (v2.0 — Tkinter GUI)

Phần mềm giám sát danh sách chờ bệnh nhân siêu âm 4D (VRPACS-RIS), gửi thông báo tức thời qua **Telegram** và phát cảnh báo đa chế độ qua **loa máy tính**, giúp bác sĩ không cần trực liên tục tại phòng siêu âm.

## ✨ Tính năng nổi bật (v2.0)

- **Giao diện Python Tkinter hiện đại** (hỗ trợ Dark / Light mode, ghim cửa sổ luôn nổi).
- **Tổng quan trực quan & Nhật ký thời gian thực**: Thẻ KPI (đang chờ, ca mới hôm nay, lượt quét, trạng thái loa), nút **Tắt loa ngay** có đếm ngược & phím tắt `Space` / `Esc`, nút **Giả lập ca mới** để test nhanh.
- **Phòng Thu Âm Thanh tùy chỉnh sâu**:
  - 7 kiểu âm thanh: *Chuông bệnh viện êm dịu, Chuông đôi, Giai điệu 4 nốt, Radar Ping, Bíp chuẩn (tùy chỉnh Hz & nhịp ms), Còi khẩn cấp, và File âm thanh riêng (.mp3 / .wav / .ogg)*.
  - Cài đặt độc lập cho **Ca mới**, **Cảnh báo (Logout / Mất kết nối / Ca ưu tiên)** và **Test loa**.
  - **Giọng đọc tiếng Việt (TTS)**: Tự động đọc to tên, tuổi & chỉ định bệnh nhân qua loa.
  - **Âm lượng tăng dần**, **Tạm tắt loa nhanh (Snooze 15p/30p)**, và **Khung giờ im lặng (Quiet Hours)**.
- **Quản lý lịch sử bệnh nhân SQLite**: Tìm kiếm, lọc theo ngày, xem chi tiết, đọc lại tên qua loa, gửi lại Telegram và xuất file CSV mở trực tiếp trên Excel.
- **Từ khóa ca Ưu tiên / Cấp cứu**: Tự động gắn cờ 🔥 và phát còi khẩn cấp khi chỉ định/chẩn đoán khớp từ khóa.
- **Trang Chính tối giản, thân thiện cho phòng trực**: Hiển thị rõ trạng thái hoạt động, số bệnh nhân đang chờ, số ca hôm nay, số lượt quét và danh sách bệnh nhân quét được trong ngày. Nhật ký kỹ thuật và các công cụ test được tách riêng sang tab **Nhật Ký**.
- **Lịch phát loa theo khung giờ (phù hợp trực đêm)**: Chọn phát cả ngày (trừ giờ im lặng) hoặc **chỉ phát loa trong khung giờ chỉ định** (ví dụ `22:00 – 06:30`).
- **Phân quyền nhiều người nhận Telegram**: Hỗ trợ thêm nhiều Chat ID phụ với quyền **Chỉ nhận tin** hoặc **Nhận tin + xem `ds`/`p`/`tk`** — không có quyền tắt/bật bot, tắt loa hay chụp màn hình như Admin.
- **Lưu toàn bộ cài đặt vào SQLite (`database.db`)**: Mọi cấu hình hệ thống, Telegram, âm thanh và cả trạng thái **Bật/Tắt (`on`/`off`)** đều được lưu cục bộ trong `C:\Tools\ping_sieu_am\database.db`. Nếu đã chuyển sang `off`, khi mở lại phần mềm bot chỉ gửi 1 tin báo đã khởi động (đang ở chế độ OFF), không báo cáo thường xuyên nữa.
- **Điều khiển từ xa qua Telegram**: `ds` (xem danh sách bệnh nhân còn treo trên máy gồm tên, tuổi, chỉ định), `p`, `c`, `ok`, `loa`, `on`, `off`, `mute`, `unmute`, `snooze 15`, `tk`, `help`.

## 📁 Cấu trúc thư mục

```text
ping_sieu_am/
├── main.py                              # Điểm khởi chạy chính (Tkinter GUI)
├── Ping 4D v1.6 báo script khởi động.py # Launcher tương thích ngược với shortcut cũ
├── Script tampermonkey siêu âm.txt      # UserScript chạy trên Chrome (VRPACS-RIS)
└── app/
    ├── __init__.py
    ├── config_manager.py                # Quản lý cấu hình lưu trong SQLite (C:\Tools\ping_sieu_am\database.db)
    ├── database.py                      # Quản lý SQLite + thống kê + xuất CSV
    ├── sound_engine.py                  # Tổng hợp sóng âm WAV, phát MP3/WAV, TTS, Snooze
    ├── telegram_service.py              # Gửi tin, chụp màn hình, lắng nghe lệnh Telegram
    ├── monitor_server.py                # HTTP Server 127.0.0.1:8989 + Watchdog Chrome
    └── gui/
        ├── theme.py                     # Dark / Light Theme cho Tkinter & ttk
        ├── main_window.py               # Cửa sổ chính + Header + phím tắt
        ├── tab_dashboard.py             # Tab 1: Trang Chính tối giản & danh sách BN hôm nay
        ├── tab_patients.py              # Tab 2: Danh sách bệnh nhân & Xuất CSV
        ├── tab_logs.py                  # Tab 3: Nhật ký kỹ thuật & công cụ test nhanh
        ├── tab_sound.py                 # Tab 4: Âm thanh, lịch phát loa & giờ im lặng
        ├── tab_settings.py              # Tab 5: Cài đặt nâng cao & phân quyền Telegram
        └── tab_help.py                  # Tab 6: Hướng dẫn & Lệnh Telegram
```

## 🚀 Cách chạy

```powershell
python main.py
```
(Hoặc chạy trực tiếp file cũ `Ping 4D v1.6 báo script khởi động.py`).
