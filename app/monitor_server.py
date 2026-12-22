"""Trung tâm điều phối: HTTP Server nội bộ, Watchdog kết nối Chrome, xử lý ca mới & lệnh Telegram."""

import json
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional

from app.config_manager import ConfigManager
from app.database import DatabaseManager
from app.sound_engine import SoundEngine
from app.telegram_service import TelegramService


class MonitorController:
    """Bộ não trung tâm điều phối Server, Database, Âm thanh, Telegram và cập nhật GUI."""

    def __init__(self, config: ConfigManager):
        self.config = config
        self.event_queue: "queue.Queue[Dict[str, Any]]" = queue.Queue()

        self.db = DatabaseManager(self.config.get_db_path(), logger=self.log)
        self.sound = SoundEngine(logger=self.log)
        self.telegram = TelegramService(
            config=self.config,
            logger=self.log,
            command_handler=self.handle_telegram_command,
        )

        # Trạng thái runtime (đọc trạng thái ON/OFF đã lưu từ database.db)
        self._state_lock = threading.RLock()
        self.is_bot_active: bool = bool(self.config.get("bot_active", True))
        self.force_stop_chrome_alarm: bool = False
        self.last_heartbeat_time: float = time.time()
        self.is_disconnected_alerted: bool = False
        self.total_scans_count: int = 0
        self.last_patient_count: int = -1
        self.current_waiting_patients: List[Dict[str, Any]] = []
        self.has_live_waiting_list: bool = False
        self.last_disk_log_time: float = 0.0
        self.last_logout_alert_time: float = 0.0

        # Trạng thái khởi động Chrome
        self.startup_time: float = time.time()
        self.startup_awaiting_chrome: bool = True
        self.startup_chrome_ready: bool = False
        self.startup_fail_alerted: bool = False

        # Server & Threads
        self._server: Optional[ThreadingHTTPServer] = None
        self._server_thread: Optional[threading.Thread] = None
        self._watchdog_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self.running_port: int = int(self.config.get("server_port", 8989))

    # ================== TIỆN ÍCH LOG & SỰ KIỆN GUI ==================
    @staticmethod
    def get_now() -> str:
        return time.strftime("%H:%M:%S")

    @staticmethod
    def get_now_full() -> str:
        return time.strftime("%Y-%m-%d %H:%M:%S")

    def log(self, message: str, level: str = "INFO") -> None:
        self.event_queue.put({
            "type": "log",
            "time": self.get_now(),
            "level": level,
            "message": message,
        })

    def notify_ui_refresh(self, kind: str = "state") -> None:
        self.event_queue.put({"type": kind})

    # ================== KHỞI CHẠY / DỪNG HỆ THỐNG ==================
    def start(self) -> None:
        self._stop_event.clear()
        self.startup_time = time.time()
        self.db.cleanup_old_records(int(self.config.get("db_retention_days", 7)))

        self._start_http_server()
        self.telegram.start_listener()

        self._watchdog_thread = threading.Thread(target=self._connection_watchdog, daemon=True)
        self._watchdog_thread.start()

        self.log(
            f"🚀 Hệ thống đã khởi động trên http://{self.config.get('server_host', '127.0.0.1')}:{self.running_port}",
            "SUCCESS",
        )
        self.log(
            f"💾 Cơ sở dữ liệu: {self.db.db_path} (tự dọn quá {self.config.get('db_retention_days', 7)} ngày)",
            "INFO",
        )

    def stop(self) -> None:
        self._stop_event.set()
        self.sound.stop()
        self.telegram.stop_listener()
        if self._server:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None

    def restart_server_if_needed(self) -> None:
        new_port = int(self.config.get("server_port", 8989))
        if new_port != self.running_port:
            if self._server:
                try:
                    self._server.shutdown()
                    self._server.server_close()
                except Exception:
                    pass
                self._server = None
            self._start_http_server()

    def _start_http_server(self) -> None:
        host = str(self.config.get("server_host", "127.0.0.1"))
        port = int(self.config.get("server_port", 8989))
        controller = self

        class LogHandler(BaseHTTPRequestHandler):
            def do_OPTIONS(self):
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.end_headers()

            def do_GET(self):
                if self.path == "/status":
                    self._send_res(controller.get_status_snapshot())
                else:
                    self._send_res({"status": "ok", "app": "Ping Sieu Am 4D v2.0"})

            def do_POST(self):
                try:
                    content_len = int(self.headers.get("Content-Length", 0))
                    post_data = self.rfile.read(content_len)
                    data = json.loads(post_data.decode("utf-8"))
                    resp = controller.handle_http_action(data)
                    self._send_res(resp)
                except Exception as e:
                    controller.log(f"❌ Lỗi xử lý HTTP POST: {e}", "ERROR")
                    self._send_res({"status": "error", "message": str(e)})

            def _send_res(self, res_obj: Dict[str, Any]):
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(json.dumps(res_obj).encode("utf-8"))
                except Exception:
                    pass

            def log_message(self, format, *args):
                return

        try:
            ThreadingHTTPServer.allow_reuse_address = True
            self._server = ThreadingHTTPServer((host, port), LogHandler)
            self.running_port = port
            self._server_thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._server_thread.start()
        except Exception as e:
            self.log(f"❌ Không thể mở cổng {host}:{port} — {e}", "ERROR")

    # ================== ĐIỀU KHIỂN TỪ GUI / TELEGRAM ==================
    def set_bot_active(self, active: bool, source: str = "GUI") -> None:
        active_bool = bool(active)
        with self._state_lock:
            self.is_bot_active = active_bool
        self.config.update({"bot_active": active_bool}, save_now=True)
        if not active_bool:
            self.stop_all_alarms(notify_chrome=True)
            self.log(f"⏸ Đã TẠM DỪNG thông báo (OFF) từ {source} — đã lưu vào DB.", "WARNING")
            self.db.log_active(f"[MODE-OFF] Tam dung gui thong bao tu {source}.")
        else:
            self.log(f"▶️ Đã BẬT LẠI thông báo (ON) từ {source} — đã lưu vào DB.", "SUCCESS")
            self.db.log_active(f"[MODE-ON] Khoi phuc gui thong bao tu {source}.")
        self.notify_ui_refresh("state")

    def stop_all_alarms(self, notify_chrome: bool = True, source: str = "GUI") -> None:
        if notify_chrome:
            with self._state_lock:
                self.force_stop_chrome_alarm = True
        was_playing = self.sound.is_playing()
        self.sound.stop()
        if was_playing:
            self.log(f"🔕 Đã tắt loa cảnh báo ngay lập tức ({source}).", "SUCCESS")
        self.notify_ui_refresh("state")

    def trigger_sound_for_event(
        self,
        event_type: str,
        label: str = "",
        tts_text: str = "",
        force: bool = False,
    ) -> bool:
        """Phát âm thanh theo event_type ('new_case', 'warning', 'test')."""
        if not force:
            if not self.config.get("sound_enabled", True):
                return False
            allowed, reason = self.config.is_sound_allowed_now()
            if not allowed:
                self.log(f"🌙 {reason} — bỏ qua phát loa.", "INFO")
                return False

        escalating = bool(self.config.get("escalating_volume", False))
        tts_rate = int(self.config.get("tts_rate", 165))

        if event_type == "test":
            profile = self.config.get("sound_new_case", {})
            dur = float(self.config.get("sound_test", {}).get("duration_sec", 5))
            return self.sound.trigger_profile(
                profile=profile,
                duration_override=dur,
                escalating=False,
                label=label or "Kiểm tra loa",
                force=True,
                tts_text=tts_text,
                tts_rate=tts_rate,
            )

        profile_key = "sound_warning" if event_type == "warning" else "sound_new_case"
        profile = self.config.get(profile_key, {})
        use_tts = tts_text if (self.config.get("tts_enabled", False) or force) else ""
        return self.sound.trigger_profile(
            profile=profile,
            escalating=escalating,
            label=label or ("Cảnh báo" if event_type == "warning" else "Bệnh nhân mới"),
            force=force,
            tts_text=use_tts,
            tts_rate=tts_rate,
        )

    def _is_priority_patient(self, indication: str, diagnosis: str) -> bool:
        raw = str(self.config.get("priority_keywords", "")).strip()
        if not raw:
            return False
        haystack = f"{indication} {diagnosis}".lower()
        for kw in raw.split(","):
            k = kw.strip().lower()
            if k and k in haystack:
                return True
        return False

    def format_patient_telegram_msg(self, p: Dict[str, Any], is_priority: bool = False) -> str:
        name = str(p.get("name", "")).strip()
        age = str(p.get("age", "")).strip()
        order_time = str(p.get("time", "")).strip()
        indication = str(p.get("indication", "")).strip()
        diagnosis = str(p.get("diagnosis", "")).strip()
        doctor = str(p.get("doctor", "")).strip()
        code = str(p.get("patientCode", p.get("patient_code", ""))).strip()

        lines = []
        if is_priority:
            lines.append("🔥 <b>CA ƯU TIÊN / CẤP CỨU</b>")
        age_part = f" {age}t" if age else ""
        lines.append(f"👤 <b>{name}</b>{age_part}")
        if self.config.get("msg_show_code", False) and code:
            lines.append(f"🆔 Mã BN: <code>{code}</code>")
        ind_text = f"{order_time} - {indication}" if order_time else indication
        if ind_text:
            lines.append(f"📋 {ind_text}")
        if self.config.get("msg_show_diagnosis", True) and diagnosis:
            lines.append(f"📌 {diagnosis}")
        if self.config.get("msg_show_doctor", True) and doctor:
            lines.append(f"👨‍⚕️ <b>Bs:</b> {doctor}")
        return "\n".join(lines)

    def _build_tts_text(self, p: Dict[str, Any]) -> str:
        tpl = str(self.config.get("tts_template", "Có bệnh nhân mới: {name}, {age} tuổi, {indication}"))
        try:
            return tpl.format(
                name=p.get("name", ""),
                age=p.get("age", ""),
                indication=p.get("indication", ""),
                diagnosis=p.get("diagnosis", ""),
                doctor=p.get("doctor", ""),
            )
        except Exception:
            return f"Có bệnh nhân mới: {p.get('name', '')}"

    # ================== XỬ LÝ DỮ LIỆU TỪ TAMPERMONKEY ==================
    def _notify_chrome_startup_ready(self, detail_note: str = "") -> None:
        should_notify = False
        with self._state_lock:
            if self.startup_awaiting_chrome and not self.startup_chrome_ready:
                self.startup_awaiting_chrome = False
                self.startup_chrome_ready = True
                self.startup_fail_alerted = False
                self.is_disconnected_alerted = False
                should_notify = True

        if should_notify:
            self.sound.stop()
            bot_on = self.is_bot_active
            mode_str = "🟢 ĐANG BẬT (ON)" if bot_on else "⏸ ĐANG TẠM DỪNG (OFF)"
            extra_line = f"\n{detail_note}" if detail_note else ""
            if bot_on:
                msg_text = (
                    f"🚀 <b>PING SIÊU ÂM ĐÃ KHỞI ĐỘNG!</b>\n"
                    f"✅ Chrome đã kết nối trang phòng siêu âm.\n"
                    f"🔔 Chế độ: <b>{mode_str}</b>{extra_line}\n"
                    f"⏰ Thời gian: {self.get_now_full()}"
                )
            else:
                msg_text = (
                    f"🚀 <b>PING SIÊU ÂM ĐÃ KHỞI ĐỘNG (ĐANG TẮT - OFF)</b>\n"
                    f"✅ Chrome đã kết nối trang phòng siêu âm.\n"
                    f"🔕 Trạng thái OFF được lưu từ trước nên bot <b>chỉ báo 1 tin này</b> và không báo cáo thường xuyên.\n"
                    f"👉 Nhắn <b>on</b> để bật lại, hoặc <b>ds</b> để xem danh sách chờ.\n"
                    f"⏰ Thời gian: {self.get_now_full()}"
                )
            self.log(f"🚀 Chrome đã kết nối trang phòng siêu âm thành công! (Chế độ: {'ON' if bot_on else 'OFF'})", "SUCCESS")
            self.db.log_active(f"[STARTUP-READY] Script da khoi dong (mode={'ON' if bot_on else 'OFF'}).")
            if self.config.get("notify_on_startup", True):
                threading.Thread(
                    target=self.telegram.send_message,
                    kwargs={"text": msg_text, "force": True},
                    daemon=True,
                ).start()
            self.notify_ui_refresh("state")

    def handle_http_action(self, data: Dict[str, Any]) -> Dict[str, Any]:
        action = data.get("action")
        timestamp = self.get_now_full()

        if action == "HEARTBEAT":
            with self._state_lock:
                self.last_heartbeat_time = time.time()
                self.total_scans_count += 1
                scan_num = self.total_scans_count
                stop_sound_val = False
                if self.force_stop_chrome_alarm:
                    stop_sound_val = True
                    self.force_stop_chrome_alarm = False

            count = int(data.get("count", 0))
            if isinstance(data.get("patients"), list):
                cleaned_waiting: List[Dict[str, Any]] = []
                for item in data["patients"]:
                    if not isinstance(item, dict):
                        continue
                    cleaned_waiting.append({
                        "name": str(item.get("name", "")).replace("\n", " ").replace("\r", " ").strip(),
                        "age": str(item.get("age", "")).replace("\n", " ").replace("\r", " ").strip(),
                        "indication": str(item.get("indication", "")).replace("\n", " ").replace("\r", " ").strip(),
                        "time": str(item.get("time", "")).replace("\n", " ").replace("\r", " ").strip(),
                        "patientCode": str(item.get("patientCode", "")).replace("\n", " ").replace("\r", " ").strip(),
                    })
                with self._state_lock:
                    self.current_waiting_patients = cleaned_waiting
                    self.has_live_waiting_list = True
                    count = len(cleaned_waiting)

            self._notify_chrome_startup_ready(f"👥 Số ca chờ hiện tại: <b>{count} ca</b>")

            mode_tag = "" if self.is_bot_active else " [OFF]"
            self.log(f"[Lượt #{scan_num:04d}] Máy 4D quét tốt. Đang chờ: {count} ca{mode_tag}", "HEARTBEAT")

            now_sec = time.time()
            with self._state_lock:
                if count != self.last_patient_count or (now_sec - self.last_disk_log_time > 1800):
                    self.db.log_active(f"TRANG_THAI: Danh sach cho dang co {count} ca.")
                    self.last_patient_count = count
                    self.last_disk_log_time = now_sec
                else:
                    self.last_patient_count = count

            self.notify_ui_refresh("state")
            return {"status": "ok", "stop_sound": stop_sound_val}

        elif action == "NEW_PATIENTS":
            with self._state_lock:
                self.last_heartbeat_time = time.time()
            self._notify_chrome_startup_ready()

            patients = data.get("patients", [])
            new_alerts: List[Dict[str, Any]] = []

            for p in patients:
                key = str(p.get("uniqueKey", "")).replace("\n", "").replace("\r", "").strip()
                if not key:
                    continue
                name_clean = str(p.get("name", "")).replace("\n", "").replace("\r", "").strip()
                time_clean = str(p.get("time", "")).replace("\n", "").replace("\r", "").strip()
                ind_clean = str(p.get("indication", "")).replace("\n", "").replace("\r", "").strip()
                code_clean = str(p.get("patientCode", "")).replace("\n", "").replace("\r", "").strip()
                diag_clean = str(p.get("diagnosis", "")).replace("\n", "").replace("\r", "").strip()
                age_clean = str(p.get("age", "")).replace("\n", "").replace("\r", "").strip()
                doc_clean = str(p.get("doctor", "")).replace("\n", "").replace("\r", "").strip()
                is_prio = 1 if self._is_priority_patient(ind_clean, diag_clean) else 0

                if self.db.insert_patient_if_new(
                    key, code_clean, name_clean, time_clean, ind_clean, diag_clean,
                    age=age_clean, doctor=doc_clean, priority=is_prio,
                ):
                    p_copy = dict(p)
                    p_copy["_priority"] = bool(is_prio)
                    new_alerts.append(p_copy)

            if not self.is_bot_active:
                if new_alerts:
                    self.log(
                        f"🔕 Phát hiện {len(new_alerts)} ca mới nhưng đang OFF (đã lưu DB, không báo loa/Telegram).",
                        "WARNING",
                    )
                    self.notify_ui_refresh("patients")
                return {"status": "ok", "new_count": 0}

            if new_alerts:
                self._dispatch_new_patient_alerts(new_alerts)
                self.notify_ui_refresh("patients")

            return {"status": "ok", "new_count": len(new_alerts)}

        elif action == "LOGOUT_ALERT":
            with self._state_lock:
                self.last_heartbeat_time = time.time()
            self._notify_chrome_startup_ready("🔑 Trang web đang ở màn hình đăng nhập.")

            now_sec = time.time()
            if now_sec - self.last_logout_alert_time > 60:
                self.last_logout_alert_time = now_sec
                self.log("⚠️ CẢNH BÁO: TRANG WEB RIS BỊ ĐĂNG XUẤT! Đang tự động đăng nhập lại...", "ERROR")
                self.db.log_active("[LOGOUT] Trang RIS bi logout! Dang tu dong dang nhap lai...")
                if self.is_bot_active:
                    self.trigger_sound_for_event("warning", label="RIS bị đăng xuất")
                    if self.config.get("notify_on_logout", True):
                        threading.Thread(
                            target=self.telegram.send_message,
                            args=(
                                f"⚠️ <b>CẢNH BÁO: TRANG RIS BỊ ĐĂNG XUẤT!</b>\n"
                                f"🔄 Hệ thống đang tự động đăng nhập lại...\n"
                                f"⏰ Thời gian: {timestamp}",
                            ),
                            daemon=True,
                        ).start()
            return {"status": "ok"}

        elif action == "AUTO_LOGIN_SUCCESS":
            with self._state_lock:
                self.last_heartbeat_time = time.time()
            self._notify_chrome_startup_ready()
            self.sound.stop()
            custom_msg = data.get("message", "✅ Đã đăng nhập lại và chọn máy Siêu âm màu 4D!")
            self.log(custom_msg.replace("<b>", "").replace("</b>", ""), "SUCCESS")
            self.db.log_active("[AUTO-LOGIN-SUCCESS] Da dang nhap lai va chon rieng may Sieu am mau 4D.")
            if self.is_bot_active and self.config.get("notify_on_autologin", True):
                threading.Thread(
                    target=self.telegram.send_message,
                    args=(f"{custom_msg}\n⏰ Thời gian: {timestamp}",),
                    daemon=True,
                ).start()
            self.notify_ui_refresh("state")
            return {"status": "ok"}

        return {"status": "ok"}

    def _dispatch_new_patient_alerts(self, new_alerts: List[Dict[str, Any]]) -> None:
        has_priority = any(p.get("_priority") for p in new_alerts)
        first_p = new_alerts[0]
        tts_text = self._build_tts_text(first_p) if self.config.get("tts_enabled", False) else ""

        event_type = "warning" if has_priority else "new_case"
        label = f"{'🔥 CA ƯU TIÊN' if has_priority else '🏥 Ca mới'}: {first_p.get('name', '')}"
        self.trigger_sound_for_event(event_type, label=label, tts_text=tts_text)

        max_batch = max(1, int(self.config.get("telegram_max_batch", 5)))
        delay_sec = max(0.5, float(self.config.get("telegram_send_delay_sec", 3.0)))
        self.log(
            f"🚨 PHÁT HIỆN {len(new_alerts)} CA MỚI! (Giãn cách gửi {delay_sec:.1f}s)",
            "NEW_CASE",
        )

        def _send_worker():
            to_send = new_alerts[:max_batch]
            for idx, p in enumerate(to_send):
                is_prio = bool(p.get("_priority"))
                prio_tag = " [ƯU TIÊN]" if is_prio else ""
                self.log(f"  👉 ({idx+1}/{len(to_send)}) BN: {p.get('name')}{prio_tag} — {p.get('indication')}", "NEW_CASE")
                msg = self.format_patient_telegram_msg(p, is_priority=is_prio)
                success = self.telegram.send_message(msg, include_viewers=True)
                if success:
                    self.log("     ✔ Gửi Telegram thành công!", "SUCCESS")
                    self.db.log_send("SUCCESS", p.get("patientCode", ""), p.get("name", ""))
                else:
                    if self.config.get("telegram_enabled", True):
                        self.log("     ✖ Gửi Telegram thất bại!", "ERROR")
                        self.db.log_send("FAILED", p.get("patientCode", ""), p.get("name", ""))
                    else:
                        self.log("     ℹ️ Telegram đang tắt, chỉ phát loa PC.", "INFO")
                if idx < len(to_send) - 1:
                    time.sleep(delay_sec)
            self.notify_ui_refresh("state")

        threading.Thread(target=_send_worker, daemon=True).start()

    def simulate_new_patient(self) -> None:
        """Giả lập 1 bệnh nhân mới để bác sĩ test toàn bộ hệ thống (Loa + TTS + Telegram + Bảng BN)."""
        fake_key = f"TEST_{int(time.time())}"
        fake_patient = {
            "uniqueKey": fake_key,
            "patientCode": f"TEST{time.strftime('%H%M')}",
            "name": "NGUYỄN VĂN TEST",
            "age": "35",
            "time": time.strftime("%H:%M %d/%m/%Y"),
            "indication": "Siêu âm ổ bụng tổng quát (Kiểm tra hệ thống)",
            "diagnosis": "Kiểm tra chuông báo & tin nhắn",
            "doctor": "BS. Test",
        }
        self.handle_http_action({"action": "NEW_PATIENTS", "patients": [fake_patient]})

    # ================== WATCHDOG KẾT NỐI CHROME ==================
    def _connection_watchdog(self) -> None:
        last_cleanup_time = time.time()
        while not self._stop_event.wait(5):
            # Tự động dọn DB mỗi 24h
            if time.time() - last_cleanup_time >= 86400:
                self.db.cleanup_old_records(int(self.config.get("db_retention_days", 7)))
                last_cleanup_time = time.time()

            startup_timeout = max(10, int(self.config.get("chrome_startup_timeout_sec", 60)))
            disconnect_timeout = max(15, int(self.config.get("chrome_disconnect_timeout_sec", 40)))

            with self._state_lock:
                awaiting = self.startup_awaiting_chrome
                already_ready = self.startup_chrome_ready
                already_alerted = self.startup_fail_alerted
                waited_sec = int(time.time() - self.startup_time)
                elapsed = time.time() - self.last_heartbeat_time

            if awaiting and not already_ready and not already_alerted and waited_sec >= startup_timeout:
                with self._state_lock:
                    self.startup_fail_alerted = True
                self.log(f"🚨 KHỞI ĐỘNG THẤT BẠI KẾT NỐI CHROME SAU {waited_sec}s!", "ERROR")
                self.db.log_active(f"[STARTUP-FAIL] Khong ket noi duoc Chrome sau {waited_sec}s.")
                if self.is_bot_active and self.config.get("alarm_on_startup_fail", True):
                    self.trigger_sound_for_event("warning", label="Chưa kết nối Chrome")
                if self.config.get("notify_on_startup", True):
                    off_note = "\n🔕 Chế độ đang <b>OFF</b> — bot chỉ nhắn 1 tin khởi động này." if not self.is_bot_active else ""
                    self.telegram.send_message(
                        f"🚨 <b>LỖI KHỞI ĐỘNG: KHÔNG KẾT NỐI ĐƯỢC CHROME!</b>\n"
                        f"⚠️ Đã chạy <b>{waited_sec} giây</b> nhưng Chrome chưa vào trang phòng siêu âm.{off_note}\n"
                        f"👉 Nhắn <b>ok</b> để tắt loa hoặc <b>c</b> để chụp màn hình kiểm tra.\n"
                        f"⏰ Thời gian: {self.get_now_full()}",
                        force=True,
                    )
                self.notify_ui_refresh("state")
                continue

            if elapsed > disconnect_timeout:
                if not self.is_disconnected_alerted:
                    with self._state_lock:
                        self.is_disconnected_alerted = True
                    self.log(f"⚠️ CẢNH BÁO MẤT KẾT NỐI VỚI CHROME! (Ngừng {int(elapsed)}s)", "ERROR")
                    self.db.log_active(f"[CANH BAO] Mat ket noi voi Chrome (Ngung {int(elapsed)}s)")
                    if self.is_bot_active:
                        if self.config.get("alarm_on_disconnect", False):
                            self.trigger_sound_for_event("warning", label="Mất kết nối Chrome")
                        if self.config.get("notify_on_disconnect", True):
                            self.telegram.send_message(
                                f"🚨 <b>CẢNH BÁO MẤT KẾT NỐI VỚI CHROME!</b>\n"
                                f"⚠️ Đã ngừng nhận tín hiệu quét <b>{int(elapsed)} giây</b>.\n"
                                f"🔍 Nguyên nhân: Tab web bị đơ/tắt, rớt mạng hoặc kẹt đăng nhập.\n"
                                f"⏰ Thời gian: {self.get_now_full()}"
                            )
                    self.notify_ui_refresh("state")
            else:
                if self.is_disconnected_alerted:
                    with self._state_lock:
                        self.is_disconnected_alerted = False
                    self.log("✅ ĐÃ KHÔI PHỤC KẾT NỐI VỚI CHROME!", "SUCCESS")
                    self.db.log_active("[KHOI PHUC] Da ket noi lai voi Chrome.")
                    if self.is_bot_active and self.config.get("notify_on_disconnect", True):
                        self.telegram.send_message(
                            f"✅ <b>ĐÃ KHÔI PHỤC KẾT NỐI VỚI CHROME!</b>\n"
                            f"🖥 Hệ thống tiếp tục quét máy Siêu âm màu 4D bình thường.\n"
                            f"⏰ Thời gian: {self.get_now_full()}"
                        )
                    self.notify_ui_refresh("state")

    # ================== XỬ LÝ LỆNH TELEGRAM (CÓ PHÂN QUYỀN) ==================
    def handle_telegram_command(
        self,
        raw_text: str,
        sender_chat_id: str = "",
        role: str = "admin",
        sender_name: str = "Admin",
    ) -> None:
        text = raw_text.strip().lower()
        parts = text.split()
        cmd = parts[0] if parts else ""
        reply_to = sender_chat_id or None

        def _reply(msg: str) -> None:
            self.telegram.send_message(msg, force=True, recipient_chat_id=reply_to)

        # Kiểm tra phân quyền cho tài khoản phụ
        if role == "notify_only":
            self.log(f"⛔ Chặn lệnh '{raw_text}' từ {sender_name} (chế độ chỉ nhận tin).", "WARNING")
            _reply("⛔ <b>Tài khoản của bạn ở chế độ chỉ nhận thông báo</b>, không có quyền gửi lệnh.")
            return

        viewer_allowed = {"ds", "/ds", "list", "/list", "p", "ping", "/p", "/ping", "tk", "stats", "/tk", "/stats", "help", "?", "/help"}
        if role == "viewer" and cmd not in viewer_allowed:
            self.log(f"⛔ Chặn lệnh '{raw_text}' từ {sender_name} (chỉ có quyền xem).", "WARNING")
            _reply(
                "⛔ <b>Bạn không có quyền thực hiện lệnh này.</b>\n"
                "Tài khoản của bạn chỉ dùng được: <b>ds</b>, <b>p</b>, <b>tk</b>, <b>help</b>."
            )
            return

        with self._state_lock:
            elapsed = int(time.time() - self.last_heartbeat_time)
            scans = self.total_scans_count
            p_count = self.last_patient_count
            bot_on = self.is_bot_active

        disconnect_timeout = max(15, int(self.config.get("chrome_disconnect_timeout_sec", 40)))
        wait_str = f"{p_count} ca" if p_count >= 0 else "Chưa có dữ liệu"
        mode_str = "🟢 ĐANG BẬT (ON)" if bot_on else "⏸ ĐANG TẠM DỪNG (OFF)"
        who_tag = f" ({sender_name})" if role != "admin" else ""

        if cmd in ["ping", "p", "/ping", "/p"]:
            status_header = (
                "🟢 <b>KẾT NỐI CHROME TỐT</b>"
                if elapsed <= disconnect_timeout
                else f"🔴 <b>CẢNH BÁO: MẤT TÍN HIỆU CHROME ({elapsed}s)</b>"
            )
            stats = self.db.get_today_stats()
            snooze_rem = self.sound.get_snooze_remaining_sec()
            sound_allowed, schedule_msg = self.config.is_sound_allowed_now()
            sound_state = (
                "🔇 Đang tắt tiếng (Mute)" if self.sound.is_manual_muted()
                else (
                    f"🌙 Snooze còn {snooze_rem // 60}p{snooze_rem % 60:02d}s" if snooze_rem > 0
                    else (f"🔊 {schedule_msg}" if sound_allowed else f"🌙 {schedule_msg}")
                )
            )
            reply_msg = (
                f"{status_header}\n"
                f"🔔 Chế độ báo tin: <b>{mode_str}</b>\n"
                f"🔊 Loa PC: <b>{sound_state}</b>\n"
                f"🖥 Máy: <b>Siêu âm màu 4D (Hôm nay)</b>\n"
                f"🔄 Lượt quét: <b>#{scans:04d}</b> (cách đây {elapsed}s)\n"
                f"👥 Đang chờ: <b>{wait_str}</b> | Hôm nay: <b>{stats['today_patients']} ca</b>\n"
                f"⏰ Giờ PC: {self.get_now_full()}"
            )
            self.log(f"📲 Nhận lệnh '{raw_text}'{who_tag} -> Đã phản hồi trạng thái.", "TELEGRAM")
            _reply(reply_msg)

        elif cmd in ["c", "camera", "/c", "/camera"]:
            caption_msg = (
                f"🔔 Chế độ: <b>{mode_str}</b>\n"
                f"👥 Đang chờ: <b>{wait_str}</b> (last {elapsed}s)\n"
                f"⏰ Giờ PC: {self.get_now_full()}"
            )
            self.log(f"📸 Nhận lệnh '{raw_text}' -> Đang chụp màn hình...", "TELEGRAM")
            self.db.log_active("[CAMERA-COMMAND] Chup va gui anh man hinh tu Telegram.")
            self.telegram.send_screenshot(caption_msg, force=True, recipient_chat_id=reply_to)

        elif cmd in ["loa", "/loa"]:
            dur = int(self.config.get("sound_test", {}).get("duration_sec", 5))
            self.log(f"🔊 Nhận lệnh '{raw_text}' -> Test loa {dur}s...", "TELEGRAM")
            self.db.log_active(f"[LOA-COMMAND] Phat am thanh kiem tra loa {dur}s tu Telegram.")
            self.trigger_sound_for_event("test", label="Test loa (Telegram)", force=True)
            _reply(
                f"🔊 <b>ĐANG PHÁT ÂM THANH KIỂM TRA LOA ({dur}s)</b>\n"
                f"⏰ Giờ PC: {self.get_now_full()}"
            )

        elif cmd in ["ok", "/ok"]:
            self.stop_all_alarms(notify_chrome=True, source="Telegram")
            self.db.log_active("[OK-COMMAND] Tat loa PC tu Telegram.")
            _reply(
                f"🔕 <b>ĐÃ TẮT LOA PC (OK)</b>\n"
                f"🛑 Loa đã ngưng kêu ngay lập tức.\n"
                f"⏰ Giờ PC: {self.get_now_full()}"
            )

        elif cmd in ["off", "/off"]:
            self.set_bot_active(False, source="Telegram")
            _reply(
                "⏸ <b>ĐÃ TẠM DỪNG THÔNG BÁO (OFF)</b>\n"
                "🔕 Bot ngừng gửi tin và tắt loa PC (vẫn lưu ngầm DB).\n"
                "👉 Nhắn <b>on</b> để bật lại."
            )

        elif cmd in ["on", "/on"]:
            self.set_bot_active(True, source="Telegram")
            _reply(
                f"▶️ <b>ĐÃ BẬT LẠI THÔNG BÁO (ON)</b>\n"
                f"🔔 Hệ thống đã khôi phục báo ca mới.\n"
                f"⏰ Giờ PC: {self.get_now_full()}"
            )

        elif cmd in ["mute", "/mute"]:
            self.sound.set_manual_mute(True)
            self.log("🔇 Đã TẮT LOA PC (Mute) từ Telegram (vẫn gửi tin nhắn).", "TELEGRAM")
            _reply("🔇 <b>ĐÃ TẮT LOA PC (MUTE)</b>\nBạn vẫn sẽ nhận tin nhắn Telegram bình thường. Nhắn <b>unmute</b> để mở lại loa.")
            self.notify_ui_refresh("state")

        elif cmd in ["unmute", "/unmute"]:
            self.sound.set_manual_mute(False)
            self.sound.cancel_snooze()
            self.log("🔊 Đã MỞ LẠI LOA PC (Unmute) từ Telegram.", "TELEGRAM")
            _reply("🔊 <b>ĐÃ MỞ LẠI LOA PC (UNMUTE)</b>")
            self.notify_ui_refresh("state")

        elif cmd in ["snooze", "/snooze"]:
            mins = 15
            if len(parts) > 1 and parts[1].isdigit():
                mins = max(1, min(240, int(parts[1])))
            self.sound.snooze(mins)
            self.log(f"🌙 Đã tạm tắt loa {mins} phút (Snooze) từ Telegram.", "TELEGRAM")
            _reply(f"🌙 <b>ĐÃ TẠM TẮT LOA {mins} PHÚT</b>\nTin nhắn Telegram vẫn hoạt động bình thường.")
            self.notify_ui_refresh("state")

        elif cmd in ["ds", "/ds", "list", "/list"]:
            self._handle_ds_command(raw_text, recipient_chat_id=reply_to, sender_name=sender_name if role != "admin" else "")

        elif cmd in ["stats", "tk", "/stats", "/tk"]:
            stats = self.db.get_today_stats()
            recent = self.db.get_patients(days=1, limit=5)
            lines = [
                f"📊 <b>THỐNG KÊ HÔM NAY ({time.strftime('%d/%m/%Y')})</b>",
                f"🏥 Tổng số ca mới: <b>{stats['today_patients']} ca</b>",
                f"👥 Đang chờ hiện tại: <b>{wait_str}</b>",
                f"📨 Gửi Telegram: ✅ {stats['sent_ok']} | ❌ {stats['sent_fail']}",
            ]
            if recent:
                lines.append("\n<b>5 ca gần nhất:</b>")
                for idx, r in enumerate(recent, 1):
                    t_short = str(r.get("created_at", ""))[11:16]
                    lines.append(f"{idx}. [{t_short}] <b>{r.get('name')}</b> — {r.get('indication', '')[:45]}")
            self.log(f"📊 Nhận lệnh '{raw_text}'{who_tag} -> Đã gửi thống kê hôm nay.", "TELEGRAM")
            _reply("\n".join(lines))

        elif cmd in ["help", "?", "/help"]:
            if role == "viewer":
                help_msg = (
                    "📖 <b>DANH SÁCH LỆNH (QUYỀN XEM):</b>\n"
                    "• <b>ds</b> — Xem danh sách BN còn treo trên máy\n"
                    "• <b>p</b> / <b>ping</b> — Kiểm tra trạng thái máy\n"
                    "• <b>tk</b> / <b>stats</b> — Thống kê ca bệnh hôm nay\n"
                    "• <b>help</b> — Xem hướng dẫn lệnh"
                )
            else:
                help_msg = (
                    "📖 <b>DANH SÁCH LỆNH ĐIỀU KHIỂN (ADMIN):</b>\n"
                    "• <b>p</b> / <b>ping</b> — Kiểm tra kết nối & trạng thái\n"
                    "• <b>ds</b> — Xem danh sách BN còn treo trên máy (tên, tuổi, chỉ định)\n"
                    "• <b>c</b> / <b>camera</b> — Chụp ảnh màn hình PC\n"
                    "• <b>ok</b> — Tắt loa cảnh báo ngay lập tức\n"
                    "• <b>loa</b> — Phát âm thanh kiểm tra loa PC\n"
                    "• <b>on</b> / <b>off</b> — Bật / Tạm dừng toàn bộ thông báo\n"
                    "• <b>mute</b> / <b>unmute</b> — Tắt / Mở riêng loa PC\n"
                    "• <b>snooze 15</b> — Tạm tắt loa 15 phút (tùy chọn số phút)\n"
                    "• <b>tk</b> / <b>stats</b> — Thống kê ca bệnh hôm nay"
                )
            _reply(help_msg)

    def _handle_ds_command(
        self,
        raw_text: str,
        recipient_chat_id: Optional[str] = None,
        sender_name: str = "",
    ) -> None:
        """Gửi danh sách ngắn gọn tất cả bệnh nhân còn treo trên máy (tên, tuổi, chỉ định)."""
        with self._state_lock:
            has_live = self.has_live_waiting_list
            live_list = list(self.current_waiting_patients)
        who_tag = f" ({sender_name})" if sender_name else ""

        if has_live:
            if not live_list:
                self.log(f"📋 Nhận lệnh '{raw_text}'{who_tag} -> Danh sách chờ trống.", "TELEGRAM")
                self.telegram.send_message(
                    f"✅ <b>Hiện tại không có bệnh nhân nào đang chờ trên máy.</b>\n"
                    f"⏰ Giờ PC: {self.get_now()}",
                    force=True,
                    recipient_chat_id=recipient_chat_id,
                )
                return

            header = f"📋 <b>DANH SÁCH CHỜ TRÊN MÁY ({len(live_list)} ca)</b>"
            item_lines = []
            for idx, p in enumerate(live_list, 1):
                name = p.get("name") or "Không rõ tên"
                age = p.get("age", "").strip()
                age_str = f" ({age}t)" if age else ""
                ind = p.get("indication") or "Chưa rõ chỉ định"
                item_lines.append(f"{idx}. <b>{name}</b>{age_str} — {ind}")
        else:
            recent = self.db.get_patients(days=1, limit=20)
            if not recent:
                self.log(f"📋 Nhận lệnh '{raw_text}'{who_tag} -> Chưa có danh sách chờ trực tiếp.", "TELEGRAM")
                self.telegram.send_message(
                    "ℹ️ Chưa nhận được danh sách chờ trực tiếp từ Chrome.\n"
                    "Hãy đảm bảo đã cập nhật script Tampermonkey mới nhất.",
                    force=True,
                    recipient_chat_id=recipient_chat_id,
                )
                return

            header = (
                f"📋 <b>DANH SÁCH GHI NHẬN HÔM NAY ({len(recent)} ca)</b>\n"
                f"<i>(Chưa có đồng bộ trực tiếp từ Chrome — hiển thị bản ghi DB)</i>"
            )
            item_lines = []
            for idx, p in enumerate(recent, 1):
                name = p.get("name") or "Không rõ tên"
                age = str(p.get("age", "")).strip()
                age_str = f" ({age}t)" if age else ""
                ind = p.get("indication") or "Chưa rõ chỉ định"
                item_lines.append(f"{idx}. <b>{name}</b>{age_str} — {ind}")

        self.log(f"📋 Nhận lệnh '{raw_text}'{who_tag} -> Đã gửi danh sách {len(item_lines)} ca.", "TELEGRAM")
        chunks: List[str] = []
        current = header
        for line in item_lines:
            if len(current) + len(line) + 1 > 3500:
                chunks.append(current)
                current = line
            else:
                current = f"{current}\n{line}"
        chunks.append(current)

        for chunk in chunks:
            self.telegram.send_message(chunk, force=True, recipient_chat_id=recipient_chat_id)

    # ================== SNAPSHOT TRẠNG THÁI CHO GUI ==================
    def get_status_snapshot(self) -> Dict[str, Any]:
        with self._state_lock:
            elapsed = int(time.time() - self.last_heartbeat_time)
            disconnect_timeout = max(15, int(self.config.get("chrome_disconnect_timeout_sec", 40)))
            if self.startup_awaiting_chrome and not self.startup_chrome_ready:
                chrome_status = "waiting"
            elif elapsed > disconnect_timeout:
                chrome_status = "disconnected"
            else:
                chrome_status = "connected"

            sound_allowed, schedule_text = self.config.is_sound_allowed_now()

            return {
                "chrome_status": chrome_status,
                "elapsed_sec": elapsed,
                "total_scans": self.total_scans_count,
                "waiting_count": self.last_patient_count,
                "is_bot_active": self.is_bot_active,
                "is_alarm_playing": self.sound.is_playing(),
                "alarm_remaining_sec": self.sound.get_alarm_remaining_sec(),
                "alarm_label": self.sound.get_current_label(),
                "is_muted": self.sound.is_manual_muted(),
                "snooze_remaining_sec": self.sound.get_snooze_remaining_sec(),
                "in_quiet_hours": self.config.is_in_quiet_hours(),
                "sound_enabled": bool(self.config.get("sound_enabled", True)),
                "sound_allowed": sound_allowed,
                "sound_schedule_text": schedule_text,
                "server_port": self.running_port,
            }
