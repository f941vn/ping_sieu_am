"""Quản lý cấu hình hệ thống (lưu toàn bộ vào SQLite database.db an toàn đa luồng)."""

import copy
import json
import os
import threading
from typing import Any, Dict, List, Optional, Tuple

from app.database import DatabaseManager

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA_FOLDER = APP_DIR

DEFAULT_CONFIG: Dict[str, Any] = {
    # --- Cài đặt chung & Lưu trữ ---
    "data_folder": DEFAULT_DATA_FOLDER,
    "db_retention_days": 7,
    "server_host": "127.0.0.1",
    "server_port": 8989,
    "theme": "dark",  # "dark" hoặc "light"
    "confirm_on_close": True,
    "always_on_top": False,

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

    # --- Lịch phát loa theo khung giờ (đặc biệt hữu ích cho trực đêm) ---
    "sound_schedule_mode": "always",  # "always" (cả ngày, trừ giờ im lặng) hoặc "active_window" (chỉ phát trong khung giờ chỉ định)
    "sound_active_start": "22:00",
    "sound_active_end": "06:30",

    # --- Khung giờ im lặng (Quiet Hours) ---
    "quiet_hours_enabled": False,
    "quiet_start": "12:00",
    "quiet_end": "13:30",
    "quiet_mute_telegram": False,  # False = chỉ tắt loa PC, True = tắt cả Telegram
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

    def is_in_quiet_hours(self, now_hm: str = "") -> bool:
        """Kiểm tra thời điểm hiện tại (HH:MM) có nằm trong khung giờ im lặng không."""
        with self._lock:
            if not self._config.get("quiet_hours_enabled", False):
                return False
            start_str = str(self._config.get("quiet_start", "12:00")).strip()
            end_str = str(self._config.get("quiet_end", "13:30")).strip()
        if not now_hm:
            import time as _time
            now_hm = _time.strftime("%H:%M")
        return self._is_time_in_window(now_hm, start_str, end_str)

    def is_sound_allowed_now(self, now_hm: str = "") -> Tuple[bool, str]:
        """Kiểm tra hiện tại có được phép phát loa không theo chế độ lịch loa & giờ im lặng."""
        if not now_hm:
            import time as _time
            now_hm = _time.strftime("%H:%M")
        with self._lock:
            mode = str(self._config.get("sound_schedule_mode", "always")).strip()
            active_start = str(self._config.get("sound_active_start", "22:00")).strip()
            active_end = str(self._config.get("sound_active_end", "06:30")).strip()
            quiet_on = bool(self._config.get("quiet_hours_enabled", False))
            quiet_start = str(self._config.get("quiet_start", "12:00")).strip()
            quiet_end = str(self._config.get("quiet_end", "13:30")).strip()

        if mode == "active_window":
            if self._is_time_in_window(now_hm, active_start, active_end):
                return True, f"Trong giờ báo loa ({active_start} – {active_end})"
            return False, f"Ngoài giờ báo loa ({active_start} – {active_end})"

        if quiet_on and self._is_time_in_window(now_hm, quiet_start, quiet_end):
            return False, f"Đang giờ im lặng ({quiet_start} – {quiet_end})"

        return True, "Sẵn sàng báo loa"

    def get_telegram_viewers(self) -> List[Dict[str, Any]]:
        """Trả về danh sách người nhận Telegram phụ đã cấu hình."""
        with self._lock:
            raw = self._config.get("telegram_viewers", [])
            if not isinstance(raw, list):
                return []
            return copy.deepcopy(raw)
