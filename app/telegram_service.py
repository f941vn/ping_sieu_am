"""Dịch vụ giao tiếp Telegram Bot (gửi tin, chụp ảnh màn hình, lắng nghe lệnh điều khiển từ xa)."""

import io
import json
import ssl
import threading
import time
import urllib.request
import uuid
from typing import Any, Callable, Dict, Optional

from PIL import ImageGrab

from app.config_manager import ConfigManager


class TelegramService:
    """Gửi thông báo, gửi ảnh chụp màn hình và nhận lệnh điều khiển qua Telegram."""

    def __init__(
        self,
        config: ConfigManager,
        logger: Optional[Callable[[str, str], None]] = None,
        command_handler: Optional[Callable[[str], None]] = None,
    ):
        self.config = config
        self._logger = logger
        self._command_handler = command_handler
        self._ssl_context = ssl._create_unverified_context()
        self._stop_event = threading.Event()
        self._listener_thread: Optional[threading.Thread] = None

    def _log(self, msg: str, level: str = "INFO") -> None:
        if self._logger:
            self._logger(msg, level)

    def _get_credentials(self):
        token = str(self.config.get("telegram_bot_token", "")).strip()
        chat_id = str(self.config.get("telegram_chat_id", "")).strip()
        return token, chat_id

    def send_message(self, text: str, max_retries: int = 3, force: bool = False) -> bool:
        """Gửi tin nhắn HTML tới Telegram. force=True bỏ qua cờ telegram_enabled (dùng khi bấm Test)."""
        if not force and not self.config.get("telegram_enabled", True):
            return False
        if not force and self.config.is_in_quiet_hours() and self.config.get("quiet_mute_telegram", False):
            return False

        token, chat_id = self._get_credentials()
        if not token or not chat_id:
            self._log("⚠️ Thiếu Telegram Bot Token hoặc Chat ID.", "WARNING")
            return False

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = json.dumps({
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
        }).encode("utf-8")

        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})

        for _ in range(1, max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=10, context=self._ssl_context) as resp:
                    if resp.status == 200:
                        return True
            except Exception:
                time.sleep(1)
        return False

    def send_screenshot(self, caption: str = "", max_retries: int = 3, force: bool = False) -> bool:
        """Chụp toàn màn hình và gửi qua Telegram với chất lượng JPEG tùy chỉnh."""
        if not force and not self.config.get("telegram_enabled", True):
            return False

        token, chat_id = self._get_credentials()
        if not token or not chat_id:
            self._log("⚠️ Thiếu Telegram Bot Token hoặc Chat ID.", "WARNING")
            return False

        quality = max(10, min(95, int(self.config.get("screenshot_quality", 45))))
        try:
            img = ImageGrab.grab()
            if img.mode != "RGB":
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality, optimize=True)
            photo_bytes = buf.getvalue()
        except Exception as e:
            self._log(f"❌ Lỗi chụp màn hình: {e}", "ERROR")
            self.send_message(f"❌ <b>LỖI CHỤP MÀN HÌNH:</b> {e}", force=force)
            return False

        url = f"https://api.telegram.org/bot{token}/sendPhoto"
        boundary = uuid.uuid4().hex
        body = bytearray()

        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(b'Content-Disposition: form-data; name="chat_id"\r\n\r\n')
        body.extend(f"{chat_id}\r\n".encode("utf-8"))

        if caption:
            body.extend(f"--{boundary}\r\n".encode("utf-8"))
            body.extend(b'Content-Disposition: form-data; name="caption"\r\n\r\n')
            body.extend(f"{caption}\r\n".encode("utf-8"))
            body.extend(f"--{boundary}\r\n".encode("utf-8"))
            body.extend(b'Content-Disposition: form-data; name="parse_mode"\r\n\r\n')
            body.extend(b"HTML\r\n")

        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(b'Content-Disposition: form-data; name="photo"; filename="screen.jpg"\r\n')
        body.extend(b"Content-Type: image/jpeg\r\n\r\n")
        body.extend(photo_bytes)
        body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

        req = urllib.request.Request(
            url,
            data=bytes(body),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )

        for _ in range(1, max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=20, context=self._ssl_context) as resp:
                    if resp.status == 200:
                        return True
            except Exception:
                time.sleep(1)
        return False

    def start_listener(self) -> None:
        if self._listener_thread and self._listener_thread.is_alive():
            return
        self._stop_event.clear()
        self._listener_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._listener_thread.start()

    def stop_listener(self) -> None:
        self._stop_event.set()

    def _poll_loop(self) -> None:
        last_update_id = 0
        # Lấy update_id mới nhất để bỏ qua lệnh cũ trước khi mở app
        token, chat_id = self._get_credentials()
        if token:
            try:
                init_url = f"https://api.telegram.org/bot{token}/getUpdates?offset=-1&timeout=5"
                with urllib.request.urlopen(init_url, timeout=10, context=self._ssl_context) as resp:
                    if resp.status == 200:
                        res_data = json.loads(resp.read().decode("utf-8"))
                        results = res_data.get("result", [])
                        if results:
                            last_update_id = results[-1]["update_id"]
            except Exception:
                pass

        while not self._stop_event.is_set():
            token, chat_id = self._get_credentials()
            if not token or not chat_id:
                time.sleep(5)
                continue
            try:
                poll_url = f"https://api.telegram.org/bot{token}/getUpdates?offset={last_update_id + 1}&timeout=15"
                with urllib.request.urlopen(poll_url, timeout=20, context=self._ssl_context) as resp:
                    if resp.status == 200:
                        res_data = json.loads(resp.read().decode("utf-8"))
                        for item in res_data.get("result", []):
                            last_update_id = item["update_id"]
                            msg_obj = item.get("message") or item.get("edited_message") or {}
                            incoming_chat_id = str(msg_obj.get("chat", {}).get("id", ""))
                            text = str(msg_obj.get("text", "")).strip()
                            if incoming_chat_id == chat_id and text and self._command_handler:
                                try:
                                    self._command_handler(text)
                                except Exception as e:
                                    self._log(f"Lỗi xử lý lệnh Telegram '{text}': {e}", "ERROR")
            except Exception:
                if self._stop_event.wait(3):
                    break
