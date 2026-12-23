"""Dịch vụ giao tiếp Telegram Bot (hỗ trợ nhiều người nhận phân quyền, gửi ảnh, nhận lệnh)."""

import io
import json
import ssl
import threading
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import ImageGrab

from app.config_manager import ConfigManager


class TelegramService:
    """Gửi thông báo tới Admin + danh sách người nhận phụ, chụp màn hình và lắng nghe lệnh có phân quyền."""

    def __init__(
        self,
        config: ConfigManager,
        logger: Optional[Callable[[str, str], None]] = None,
        command_handler: Optional[Callable[..., None]] = None,
    ):
        self.config = config
        self._logger = logger
        self._command_handler = command_handler
        self._ssl_context = ssl._create_unverified_context()
        self._stop_event = threading.Event()
        self._listener_thread: Optional[threading.Thread] = None
        self._conflict_warned = False

    def _log(self, msg: str, level: str = "INFO") -> None:
        if self._logger:
            self._logger(msg, level)

    def _get_credentials(self) -> Tuple[str, str]:
        token = str(self.config.get("telegram_bot_token", "")).strip()
        chat_id = str(self.config.get("telegram_chat_id", "")).strip()
        return token, chat_id

    def _get_authorized_sender(self, incoming_chat_id: str, sender_user_id: str = "") -> Optional[Tuple[str, str]]:
        """
        Trả về (role, display_name) nếu chat_id (cá nhân hoặc nhóm -100...) được phép giao tiếp.
        Trong nhóm chat (chat_id âm), nếu người gửi là Admin chính thì vẫn có full quyền Admin
        kể cả khi nhóm chỉ được đặt ở chế độ notify_only.
        """
        _, admin_chat_id = self._get_credentials()
        if admin_chat_id and incoming_chat_id == admin_chat_id:
            return "admin", "Admin"

        is_group = str(incoming_chat_id).startswith("-")
        if is_group and admin_chat_id and sender_user_id == admin_chat_id:
            return "admin", "Admin (nhóm)"

        for viewer in self.config.get_telegram_viewers():
            if not viewer.get("enabled", True):
                continue
            v_id = str(viewer.get("chat_id", "")).strip()
            if v_id and v_id == incoming_chat_id:
                role = str(viewer.get("role", "notify_only")).strip()
                if role not in ("viewer", "notify_only"):
                    role = "notify_only"
                name = str(viewer.get("name", "")).strip() or v_id
                return role, name
        return None

    def discover_recent_chats(self, token_override: str = "") -> Tuple[bool, List[Dict[str, str]], str]:
        """Dò danh sách Chat ID cá nhân/nhóm gần nhất từ getUpdates (không xóa hàng đợi)."""
        token = str(token_override or "").strip() or self._get_credentials()[0]
        if not token:
            return False, [], "Chưa nhập Telegram Bot Token."
        url = f"https://api.telegram.org/bot{token}/getUpdates?limit=30&timeout=0"
        try:
            with urllib.request.urlopen(url, timeout=10, context=self._ssl_context) as resp:
                if resp.status != 200:
                    return False, [], f"HTTP {resp.status}"
                data = json.loads(resp.read().decode("utf-8"))
                if not data.get("ok"):
                    return False, [], str(data.get("description", "Lỗi Telegram API"))
                seen: Dict[str, Dict[str, str]] = {}
                for item in data.get("result", []):
                    for key in ("message", "edited_message", "channel_post", "my_chat_member"):
                        obj = item.get(key)
                        if not isinstance(obj, dict):
                            continue
                        chat = obj.get("chat") or {}
                        cid = str(chat.get("id", "")).strip()
                        if not cid or cid in seen:
                            continue
                        ctype = str(chat.get("type", "private"))
                        title = (
                            str(chat.get("title", "")).strip()
                            or " ".join(
                                x for x in [str(chat.get("first_name", "")).strip(), str(chat.get("last_name", "")).strip()] if x
                            )
                            or str(chat.get("username", "")).strip()
                            or cid
                        )
                        seen[cid] = {
                            "chat_id": cid,
                            "type": ctype,
                            "title": title,
                            "username": str(chat.get("username", "")).strip(),
                        }
                return True, list(seen.values()), ""
        except urllib.error.HTTPError as e:
            if e.code == 409:
                return False, [], "HTTP 409: Bot Token này đang được máy khác dùng lắng nghe (nên tạo bot riêng qua @BotFather)."
            return False, [], f"Lỗi HTTP {e.code}: {e.reason}"
        except Exception as e:
            return False, [], str(e)

    def _get_broadcast_chat_ids(self, include_viewers: bool = False) -> List[str]:
        """Danh sách chat_id cần nhận thông báo (loại trùng, giữ nguyên thứ tự)."""
        _, admin_chat_id = self._get_credentials()
        recipients: List[str] = []
        if admin_chat_id:
            recipients.append(admin_chat_id)
        if include_viewers:
            for viewer in self.config.get_telegram_viewers():
                if not viewer.get("enabled", True):
                    continue
                v_id = str(viewer.get("chat_id", "")).strip()
                if v_id and v_id not in recipients:
                    recipients.append(v_id)
        return recipients

    def _send_single_message(self, token: str, chat_id: str, text: str, max_retries: int = 3) -> bool:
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

    def send_message(
        self,
        text: str,
        max_retries: int = 3,
        force: bool = False,
        recipient_chat_id: Optional[str] = None,
        include_viewers: bool = False,
        bypass_schedule: bool = False,
    ) -> bool:
        """
        Gửi tin nhắn HTML tới Telegram.
        - recipient_chat_id: gửi riêng tới 1 người (ví dụ trả lời lệnh hoặc test 1 người).
        - include_viewers=True: phát tới cả Admin lẫn danh sách người nhận phụ đang bật.
        - bypass_schedule=True: bỏ qua kiểm tra khung giờ (dùng khi chế độ 'Bật liên tục').
        - force=True: bỏ qua cờ telegram_enabled & kiểm tra khung giờ.
        """
        if not force and not self.config.get("telegram_enabled", True):
            return False
        if not force and not bypass_schedule:
            tg_allowed, tg_reason = self.config.is_telegram_allowed_now()
            if not tg_allowed:
                self._log(f"🌙 {tg_reason} — bỏ qua gửi tin Telegram.", "INFO")
                return False

        token, _ = self._get_credentials()
        if not token:
            self._log("⚠️ Thiếu Telegram Bot Token.", "WARNING")
            return False

        if recipient_chat_id:
            targets = [str(recipient_chat_id).strip()]
        else:
            targets = self._get_broadcast_chat_ids(include_viewers=include_viewers)

        if not targets:
            self._log("⚠️ Thiếu Telegram Chat ID.", "WARNING")
            return False

        any_ok = False
        for target_id in targets:
            ok = self._send_single_message(token, target_id, text, max_retries=max_retries)
            if ok:
                any_ok = True
            else:
                self._log(f"⚠️ Gửi Telegram thất bại tới Chat ID {target_id}.", "WARNING")
        return any_ok

    def send_screenshot(
        self,
        caption: str = "",
        max_retries: int = 3,
        force: bool = False,
        recipient_chat_id: Optional[str] = None,
    ) -> bool:
        """Chụp toàn màn hình và gửi qua Telegram (chỉ gửi cho Admin hoặc chat_id chỉ định)."""
        if not force and not self.config.get("telegram_enabled", True):
            return False

        token, admin_chat_id = self._get_credentials()
        chat_id = str(recipient_chat_id).strip() if recipient_chat_id else admin_chat_id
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
            self.send_message(f"❌ <b>LỖI CHỤP MÀN HÌNH:</b> {e}", force=force, recipient_chat_id=chat_id)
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
        token, _ = self._get_credentials()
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
            token, admin_chat_id = self._get_credentials()
            has_any_recipient = bool(admin_chat_id) or any(
                v.get("enabled", True) and str(v.get("chat_id", "")).strip()
                for v in self.config.get_telegram_viewers()
            )
            if not token or not has_any_recipient:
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
                            incoming_chat_id = str(msg_obj.get("chat", {}).get("id", "")).strip()
                            sender_user_id = str((msg_obj.get("from") or {}).get("id", "")).strip()
                            text = str(msg_obj.get("text", "")).strip()
                            if not incoming_chat_id or not text or not self._command_handler:
                                continue
                            auth = self._get_authorized_sender(incoming_chat_id, sender_user_id=sender_user_id)
                            if not auth:
                                continue
                            role, display_name = auth
                            try:
                                self._command_handler(
                                    text,
                                    sender_chat_id=incoming_chat_id,
                                    role=role,
                                    sender_name=display_name,
                                )
                            except Exception as e:
                                self._log(f"Lỗi xử lý lệnh Telegram '{text}' từ {display_name}: {e}", "ERROR")
                        self._conflict_warned = False
            except urllib.error.HTTPError as e:
                if e.code == 409 and not self._conflict_warned:
                    self._conflict_warned = True
                    self._log(
                        "⚠️ Xung đột Telegram (409): Bot Token đang được dùng cùng lúc trên máy khác! "
                        "Nên tạo Bot Token riêng qua @BotFather cho mỗi máy độc lập.",
                        "WARNING",
                    )
                if self._stop_event.wait(5 if e.code == 409 else 3):
                    break
            except Exception:
                if self._stop_event.wait(3):
                    break
