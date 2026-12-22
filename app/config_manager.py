"""Quản lý cấu hình hệ thống (lưu toàn bộ vào SQLite database.db an toàn đa luồng)."""

import copy
import json
import os
import threading
from typing import Any, Dict, List, Optional, Tuple

from app.database import DatabaseManager
from app.machines import DEFAULT_MACHINE_NAME

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA_FOLDER = APP_DIR

DEFAULT_CONFIG: Dict[str, Any] = {
    # --- Cài đặt chung & Lưu trữ ---
    "data_folder": DEFAULT_DATA_FOLDER,
    "db_retention_days": 7,
    "server_host": "127.0.0.1",
    "server_port": 8989,
    "theme": "light",  # "light" (mặc định sáng sạch) hoặc "dark"
    "window_width": 1080,
    "window_height": 720,
    "window_title": "",      # Tiêu đề thanh cửa sổ (Windows title bar / taskbar). Để trống = mặc định theo app
    "app_title_custom": "",  # Để trống = tự động đổi giữa "BÁO BỆNH NHÂN SIÊU ÂM 4D" và "BÁO BỆNH NHÂN PHÒNG TRỰC"
    "confirm_on_close": True,
    "always_on_top": False,
    "start_minimized": False,

    # --- Danh sách phòng / máy theo dõi (VRPACS-RIS) ---
    "selected_machines": [DEFAULT_MACHINE_NAME],
    "custom_machines": [],
    "auto_select_machines_in_chrome": True,

    # --- Chấm tròn nhấp nháy báo đang hoạt động (trên Header) ---
    "blink_dot_enabled": True,
    "blink_dot_color": "#ef4444",    # Màu đỏ dịu mắt
    "blink_dot_size": 18,            # Đường kính (px): 8 - 40
    "blink_dot_freq_hz": 0.8,        # Tần số (Hz - số nhịp/giây): 0.2 - 3.0
    "blink_dot_style": "pulse",      # "pulse" (sáng mờ dịu) hoặc "blink" (bật tắt rõ)
    "blink_dot_only_active": True,   # Chỉ nhấp nháy khi đang ON & kết nối tốt

    # --- Quản lý máy tính & Tự động hóa ---
    "prevent_sleep": True,          # Ngăn máy tính vào trạng thái ngủ (Sleep)
    "prevent_screen_off": False,    # Ngăn tự động tắt màn hình
    "auto_exit_enabled": False,     # Hẹn giờ tự thoát phần mềm hằng ngày
    "auto_exit_time": "07:00",      # Giờ tự thoát (HH:MM)
    "auto_exit_notify": True,       # Gửi tin Telegram trước khi tự thoát
    "auto_exit_stop_alarm": True,   # Tắt loa trước khi tự thoát
    "auto_start_windows": False,    # Tự khởi động cùng Windows

    # --- Trạng thái hoạt động (ON / OFF) ---
    "bot_active": True,

    # --- Telegram ---
    "telegram_enabled": True,
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "telegram_viewers": [],  # Danh sách người nhận phân quyền thấp hơn: [{"name": "...", "chat_id": "...", "role": "notify_only"|"viewer", "enabled": true}]
    "telegram_send_delay_sec": 3.0,
    "telegram_max_batch": 5,
    "screenshot_quality": 45,
    "msg_prefix": "",               # Tiền tố tùy chỉnh (vd: "[Phòng 4D]")
    "notify_on_startup": True,
    "notify_on_disconnect": True,
    "notify_on_logout": True,
    "notify_on_autologin": True,
    "msg_show_code": False,
    "msg_show_diagnosis": True,
    "msg_show_doctor": True,

    # --- Watchdog & Chrome ---
    "chrome_startup_timeout_sec": 60,
    "chrome_disconnect_timeout_sec": 40,
    "alarm_on_disconnect": False,
    "alarm_on_startup_fail": True,
    "priority_keywords": "cấp cứu, cap cuu, thai, 4d, đau bụng cấp",

    # --- Âm thanh tổng ---
    "sound_enabled": True,
    "sound_alert_mode": "continuous",  # "continuous" (liên tục) hoặc "short" (chỉ kêu vài giây)
    "sound_short_duration_sec": 5,     # Số giây kêu khi chọn chế độ ngắn hạn trên Trang Chính
    "escalating_volume": False,
    "tts_enabled": False,
    "tts_template": "Có bệnh nhân mới: {name}, {age} tuổi, {indication}",
    "tts_rate": 165,

    # --- Profile âm thanh: Ca mới ---
    "sound_new_case": {
        "style": "hospital_chime",  # beep_classic, hospital_chime, double_bell, siren_urgent, radar_ping, melody_alert, custom_file
        "duration_sec": 600,
        "volume": 85,               # 0 - 100
        "freq_hz": 880,             # 200 - 3000 Hz
        "beep_ms": 180,             # độ dài 1 tiếng bíp (ms)
        "interval_ms": 400,         # khoảng nghỉ giữa các tiếng (ms)
        "custom_file": "",
    },

    # --- Profile âm thanh: Cảnh báo (Logout / Lỗi / Mất kết nối / Ưu tiên) ---
    "sound_warning": {
        "style": "siren_urgent",
        "duration_sec": 15,
        "volume": 90,
        "freq_hz": 1200,
        "beep_ms": 200,
        "interval_ms": 300,
        "custom_file": "",
    },

    # --- Profile âm thanh: Test loa ---
    "sound_test": {
        "duration_sec": 5,
    },

    # --- Tự tắt chuông & phát tiếng xác nhận khi ca bệnh biến mất (đã làm / đã hủy chỉ định) ---
    "auto_stop_on_vanish": True,
    "vanish_sound_enabled": True,
    "vanish_notify_telegram": False,
    "vanish_confirm_scans": 1,
    "sound_vanish": {
        "style": "game_clear",
        "duration_sec": 2,
        "volume": 65,
        "freq_hz": 784,
        "beep_ms": 180,
        "interval_ms": 300,
        "custom_file": "",
    },

    # --- Lịch phát loa theo nhiều khung giờ (buổi trưa, buổi tối, trực đêm...) ---
    "sound_schedule_mode": "always",  # "always" (cả ngày, trừ giờ im lặng) hoặc "active_windows" (chỉ phát trong các khung giờ đã bật)
    "sound_active_start": "22:00",    # Giữ tương thích cũ
    "sound_active_end": "06:30",      # Giữ tương thích cũ
    "sound_active_windows": [
        {"enabled": True, "start": "11:30", "end": "13:30"},
        {"enabled": True, "start": "22:00", "end": "06:30"},
        {"enabled": False, "start": "17:30", "end": "22:00"},
    ],

    # --- Khung giờ im lặng (Quiet Hours — hỗ trợ 2 khung giờ độc lập) ---
    "quiet_hours_enabled": False,
    "quiet_start": "12:00",
    "quiet_end": "13:30",
    "quiet_windows": [
        {"enabled": True, "start": "12:00", "end": "13:30"},
        {"enabled": False, "start": "22:00", "end": "06:00"},
    ],
    "quiet_mute_telegram": False,  # False = chỉ tắt loa PC, True = tắt cả Telegram

    # --- Lịch gửi tin nhắn Telegram theo nhiều khung giờ ---
    "telegram_schedule_mode": "always",  # "always" hoặc "active_windows"
    "telegram_active_windows": [
        {"enabled": True, "start": "11:30", "end": "13:30"},
        {"enabled": True, "start": "17:30", "end": "07:00"},
        {"enabled": False, "start": "00:00", "end": "00:00"},
    ],

    # --- Ca ưu tiên luôn kêu tối thiểu bằng thời lượng Ca mới ---
    "priority_keep_new_case_duration": True,
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Gộp đệ quy dict để giữ đủ các key mặc định khi nâng cấp phiên bản."""
    result = copy.deepcopy(base)
    for key, val in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


def _normalize_data_folder(folder: str) -> str:
    """Chuyển các đường dẫn Log_Bot cũ về thư mục ping_sieu_am hiện tại."""
    cleaned = str(folder or "").strip()
    if not cleaned or "log_bot" in cleaned.lower():
        return DEFAULT_DATA_FOLDER
    return cleaned


class ConfigManager:
    """Quản lý đọc/ghi toàn bộ cấu hình vào bảng settings trong SQLite database.db."""

    def __init__(self, db_path: str = ""):
        self._lock = threading.RLock()
        self._config: Dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        os.makedirs(DEFAULT_DATA_FOLDER, exist_ok=True)

        if db_path:
            self.db_path = db_path
        else:
            self.db_path = os.path.join(DEFAULT_DATA_FOLDER, "database.db")

        self._db: DatabaseManager = DatabaseManager(self.db_path)
        self.load()

    def load(self) -> Dict[str, Any]:
        with self._lock:
            stored = self._db.get_all_settings()
            if stored:
                merged = _deep_merge(DEFAULT_CONFIG, stored)
                merged["data_folder"] = _normalize_data_folder(merged.get("data_folder", DEFAULT_DATA_FOLDER))
                self._config = merged
                # Đồng bộ lại nếu có key mặc định mới hoặc đường dẫn cũ
                if (
                    stored.get("data_folder") != merged["data_folder"]
                    or any(k not in stored for k in DEFAULT_CONFIG)
                ):
                    self.save()
            else:
                # Lần đầu chạy bản lưu DB: tự động chuyển dữ liệu từ config.json cũ (nếu có)
                legacy_json = os.path.join(DEFAULT_DATA_FOLDER, "config.json")
                loaded_legacy: Optional[Dict[str, Any]] = None
                if os.path.exists(legacy_json):
                    try:
                        with open(legacy_json, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        if isinstance(data, dict):
                            loaded_legacy = data
                    except Exception:
                        loaded_legacy = None

                if loaded_legacy:
                    merged = _deep_merge(DEFAULT_CONFIG, loaded_legacy)
                    merged["data_folder"] = _normalize_data_folder(merged.get("data_folder", DEFAULT_DATA_FOLDER))
                    self._config = merged
                else:
                    self._config = copy.deepcopy(DEFAULT_CONFIG)
                self.save()

            os.makedirs(self._config.get("data_folder", DEFAULT_DATA_FOLDER), exist_ok=True)
            return copy.deepcopy(self._config)

    def save(self) -> None:
        with self._lock:
            os.makedirs(self._config.get("data_folder", DEFAULT_DATA_FOLDER), exist_ok=True)
            self._db.set_many_settings(self._config)

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return copy.deepcopy(self._config.get(key, default))

    def get_all(self) -> Dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._config)

    def update(self, new_values: Dict[str, Any], save_now: bool = True) -> None:
        with self._lock:
            if "data_folder" in new_values:
                new_values = dict(new_values)
                new_values["data_folder"] = _normalize_data_folder(new_values["data_folder"])
            self._config = _deep_merge(self._config, new_values)
            folder = self._config.get("data_folder", DEFAULT_DATA_FOLDER)
            os.makedirs(folder, exist_ok=True)
            if save_now:
                # Nếu người dùng đổi thư mục dữ liệu, chuyển luôn database.db đích
                target_db = os.path.join(folder, "database.db")
                if os.path.abspath(target_db) != os.path.abspath(self.db_path):
                    self.db_path = target_db
                    self._db.set_db_path(target_db)
                self._db.set_many_settings(self._config)

    def reset_defaults(self) -> Dict[str, Any]:
        with self._lock:
            self._config = copy.deepcopy(DEFAULT_CONFIG)
            self.save()
            return copy.deepcopy(self._config)

    def get_db_path(self) -> str:
        folder = _normalize_data_folder(self.get("data_folder", DEFAULT_DATA_FOLDER))
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, "database.db")

    @staticmethod
    def _is_time_in_window(now_hm: str, start_str: str, end_str: str) -> bool:
        try:
            sh, sm = [int(x) for x in start_str.strip().split(":")]
            eh, em = [int(x) for x in end_str.strip().split(":")]
            nh, nm = [int(x) for x in now_hm.strip().split(":")]
            start_min = sh * 60 + sm
            end_min = eh * 60 + em
            now_min = nh * 60 + nm
            if start_min == end_min:
                return True
            if start_min < end_min:
                return start_min <= now_min < end_min
            # Khung giờ qua đêm (ví dụ 22:00 -> 06:30)
            return now_min >= start_min or now_min < end_min
        except Exception:
            return False

    @staticmethod
    def _normalize_windows(raw: Any, fallback_start: str, fallback_end: str, count: int) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        if isinstance(raw, list):
            for item in raw[:count]:
                if isinstance(item, dict):
                    result.append({
                        "enabled": bool(item.get("enabled", False)),
                        "start": str(item.get("start", "00:00")).strip() or "00:00",
                        "end": str(item.get("end", "00:00")).strip() or "00:00",
                    })
        while len(result) < count:
            if len(result) == 0:
                result.append({"enabled": True, "start": fallback_start, "end": fallback_end})
            else:
                result.append({"enabled": False, "start": "00:00", "end": "00:00"})
        return result

    @staticmethod
    def _format_enabled_windows(windows: List[Dict[str, Any]]) -> str:
        parts = [f"{w['start']}–{w['end']}" for w in windows if w.get("enabled", False)]
        return ", ".join(parts)

    def is_in_quiet_hours(self, now_hm: str = "") -> bool:
        """Kiểm tra thời điểm hiện tại (HH:MM) có nằm trong bất kỳ khung giờ im lặng nào đang bật không."""
        with self._lock:
            if not self._config.get("quiet_hours_enabled", False):
                return False
            wins = self._normalize_windows(
                self._config.get("quiet_windows"),
                str(self._config.get("quiet_start", "12:00")),
                str(self._config.get("quiet_end", "13:30")),
                2,
            )
        if not now_hm:
            import time as _time
            now_hm = _time.strftime("%H:%M")
        return any(
            w.get("enabled", False) and self._is_time_in_window(now_hm, w["start"], w["end"])
            for w in wins
        )

    def is_sound_allowed_now(self, now_hm: str = "") -> Tuple[bool, str]:
        """Kiểm tra hiện tại có được phép phát loa không theo các khung giờ chỉ định & giờ im lặng."""
        if not now_hm:
            import time as _time
            now_hm = _time.strftime("%H:%M")
        with self._lock:
            mode = str(self._config.get("sound_schedule_mode", "always")).strip()
            active_wins = self._normalize_windows(
                self._config.get("sound_active_windows"),
                str(self._config.get("sound_active_start", "22:00")),
                str(self._config.get("sound_active_end", "06:30")),
                3,
            )
            quiet_on = bool(self._config.get("quiet_hours_enabled", False))
            quiet_wins = self._normalize_windows(
                self._config.get("quiet_windows"),
                str(self._config.get("quiet_start", "12:00")),
                str(self._config.get("quiet_end", "13:30")),
                2,
            )

        # Hỗ trợ cả tên mode cũ "active_window" lẫn mới "active_windows"
        if mode in ("active_window", "active_windows"):
            enabled_wins = [w for w in active_wins if w.get("enabled", False)]
            if not enabled_wins:
                return False, "Chưa bật khung giờ báo loa nào"
            summary = self._format_enabled_windows(enabled_wins)
            for w in enabled_wins:
                if self._is_time_in_window(now_hm, w["start"], w["end"]):
                    return True, f"Trong giờ báo loa ({w['start']}–{w['end']})"
            return False, f"Ngoài giờ báo loa ({summary})"

        if quiet_on:
            enabled_quiet = [w for w in quiet_wins if w.get("enabled", False)]
            for w in enabled_quiet:
                if self._is_time_in_window(now_hm, w["start"], w["end"]):
                    return False, f"Đang giờ im lặng ({w['start']}–{w['end']})"

        return True, "Sẵn sàng báo loa"

    def is_telegram_allowed_now(self, now_hm: str = "") -> Tuple[bool, str]:
        """Kiểm tra hiện tại có được phép gửi tin nhắn Telegram tự động không."""
        if not now_hm:
            import time as _time
            now_hm = _time.strftime("%H:%M")
        with self._lock:
            mode = str(self._config.get("telegram_schedule_mode", "always")).strip()
            tg_wins = self._normalize_windows(
                self._config.get("telegram_active_windows"),
                "11:30",
                "13:30",
                3,
            )
            quiet_mute_tg = bool(self._config.get("quiet_mute_telegram", False))

        if quiet_mute_tg and self.is_in_quiet_hours(now_hm):
            return False, "Đang trong khung giờ im lặng"

        if mode in ("active_window", "active_windows"):
            enabled_wins = [w for w in tg_wins if w.get("enabled", False)]
            if not enabled_wins:
                return False, "Chưa bật khung giờ gửi Telegram nào"
            summary = self._format_enabled_windows(enabled_wins)
            for w in enabled_wins:
                if self._is_time_in_window(now_hm, w["start"], w["end"]):
                    return True, f"Trong giờ gửi Telegram ({w['start']}–{w['end']})"
            return False, f"Ngoài giờ gửi Telegram ({summary})"

        return True, "Gửi Telegram cả ngày"

    def get_telegram_viewers(self) -> List[Dict[str, Any]]:
        """Trả về danh sách người nhận Telegram phụ đã cấu hình."""
        with self._lock:
            raw = self._config.get("telegram_viewers", [])
            if not isinstance(raw, list):
                return []
            return copy.deepcopy(raw)

    def get_selected_machines(self) -> List[str]:
        """Trả về danh sách tên máy đầy đủ đang được chọn theo dõi."""
        with self._lock:
            raw = self._config.get("selected_machines", [DEFAULT_MACHINE_NAME])
            if not isinstance(raw, list):
                return [DEFAULT_MACHINE_NAME]
            return [str(x).strip() for x in raw if str(x).strip()]
