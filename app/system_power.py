"""Quản lý năng lượng hệ thống Windows (chống ngủ, chống tắt màn hình) & tự khởi động cùng Windows."""

import os
import sys
from typing import Tuple

# Hằng số Windows API SetThreadExecutionState
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_APP_NAME = "PingSieuAm4D"


def apply_power_state(prevent_sleep: bool = False, prevent_screen_off: bool = False) -> Tuple[bool, str]:
    """Áp dụng trạng thái giữ máy thức / giữ sáng màn hình qua Windows API chính thức."""
    if os.name != "nt":
        return False, "Chỉ hỗ trợ trên Windows"
    try:
        import ctypes
        flags = ES_CONTINUOUS
        if prevent_sleep or prevent_screen_off:
            flags |= ES_SYSTEM_REQUIRED
        if prevent_screen_off:
            flags |= ES_DISPLAY_REQUIRED
        res = ctypes.windll.kernel32.SetThreadExecutionState(flags)
        if res == 0:
            return False, "Windows từ chối thay đổi trạng thái năng lượng"
        if prevent_screen_off:
            return True, "Đang giữ máy thức & giữ sáng màn hình"
        if prevent_sleep:
            return True, "Đang giữ máy luôn thức (cho phép tắt màn hình)"
        return True, "Chế độ tiết kiệm điện mặc định của Windows"
    except Exception as e:
        return False, f"Lỗi đặt trạng thái năng lượng: {e}"


def reset_power_state() -> None:
    """Trả lại chế độ ngủ / tắt màn hình bình thường khi thoát phần mềm."""
    apply_power_state(prevent_sleep=False, prevent_screen_off=False)


def _get_launch_command() -> str:
    """Trả về lệnh khởi chạy ứng dụng phù hợp (ưu tiên pythonw.exe để không hiện cửa sổ đen)."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    main_script = os.path.join(base_dir, "main.py")
    exe = sys.executable
    if os.name == "nt" and exe.lower().endswith("python.exe"):
        pythonw = exe[:-10] + "pythonw.exe"
        if os.path.exists(pythonw):
            exe = pythonw
    return f'"{exe}" "{main_script}"'


def set_windows_autostart(enabled: bool) -> Tuple[bool, str]:
    """Bật/tắt tự khởi động phần mềm cùng Windows (HKCU Run — không cần quyền Admin)."""
    if os.name != "nt":
        return False, "Chỉ hỗ trợ trên Windows"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, STARTUP_APP_NAME, 0, winreg.REG_SZ, _get_launch_command())
                return True, "Đã bật tự khởi động cùng Windows"
            try:
                winreg.DeleteValue(key, STARTUP_APP_NAME)
            except FileNotFoundError:
                pass
            return True, "Đã tắt tự khởi động cùng Windows"
    except Exception as e:
        return False, f"Không thể cập nhật khởi động cùng Windows: {e}"


def is_windows_autostart_enabled() -> bool:
    """Kiểm tra khóa tự khởi động trong Registry người dùng hiện tại."""
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, STARTUP_APP_NAME)
            return True
    except Exception:
        return False
