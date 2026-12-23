"""Quản lý cơ sở dữ liệu SQLite (bệnh nhân, log hoạt động, log gửi tin, thống kê, xuất CSV)."""

import csv
import json
import os
import sqlite3
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple


class DatabaseManager:
    """Lớp thao tác SQLite an toàn đa luồng, tương thích 100% với database.db cũ."""

    def __init__(self, db_path: str, logger: Optional[Callable[[str, str], None]] = None):
        self.db_path = db_path
        self._lock = threading.RLock()
        self._logger = logger
        self._ensure_dir()
        self.init_database()

    def _ensure_dir(self) -> None:
        folder = os.path.dirname(self.db_path)
        if folder:
            os.makedirs(folder, exist_ok=True)

    def _log(self, msg: str, level: str = "INFO") -> None:
        if self._logger:
            self._logger(msg, level)

    def set_db_path(self, new_path: str) -> None:
        with self._lock:
            self.db_path = new_path
            self._ensure_dir()
            self.init_database()

    @staticmethod
    def _now_full() -> str:
        return time.strftime("%Y-%m-%d %H:%M:%S")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def init_database(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                try:
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute("PRAGMA synchronous=NORMAL")
                except Exception:
                    pass
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS patients (
                        unique_key TEXT PRIMARY KEY,
                        patient_code TEXT,
                        name TEXT,
                        order_time TEXT,
                        indication TEXT,
                        diagnosis TEXT,
                        created_at TEXT
                    )
                """)
                # Bổ sung cột age, doctor nếu DB cũ chưa có (migrate nhẹ nhàng)
                existing_cols = {
                    row["name"] for row in conn.execute("PRAGMA table_info(patients)").fetchall()
                }
                if "age" not in existing_cols:
                    conn.execute("ALTER TABLE patients ADD COLUMN age TEXT DEFAULT ''")
                if "doctor" not in existing_cols:
                    conn.execute("ALTER TABLE patients ADD COLUMN doctor TEXT DEFAULT ''")
                if "priority" not in existing_cols:
                    conn.execute("ALTER TABLE patients ADD COLUMN priority INTEGER DEFAULT 0")

                conn.execute("""
                    CREATE TABLE IF NOT EXISTS active_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        message TEXT,
                        created_at TEXT
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS send_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        status TEXT,
                        patient_code TEXT,
                        name TEXT,
                        created_at TEXT
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS settings (
                        key TEXT PRIMARY KEY,
                        value TEXT,
                        updated_at TEXT
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS event_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        level TEXT,
                        message TEXT,
                        log_date TEXT,
                        created_at TEXT
                    )
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_event_logs_date ON event_logs(log_date)")
                conn.commit()
            finally:
                conn.close()

    def cleanup_old_records(self, days: int = 7) -> Tuple[int, int, int]:
        cutoff = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - max(1, days) * 86400))
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                cur.execute("DELETE FROM patients WHERE created_at < ?", (cutoff,))
                del_p = cur.rowcount
                cur.execute("DELETE FROM active_logs WHERE created_at < ?", (cutoff,))
                del_a = cur.rowcount
                cur.execute("DELETE FROM send_logs WHERE created_at < ?", (cutoff,))
                del_s = cur.rowcount
                cur.execute("DELETE FROM event_logs WHERE created_at < ?", (cutoff,))
                del_e = cur.rowcount
                conn.commit()
                if (del_p + del_a + del_s + del_e) > 0:
                    conn.execute("VACUUM")
                    self._log(
                        f"🧹 Đã dọn dữ liệu quá {days} ngày: {del_p} BN, {del_a} log hoạt động, {del_s} log gửi tin, {del_e} sự kiện.",
                        "INFO",
                    )
                return del_p, del_a, del_s
            except Exception as e:
                self._log(f"Lỗi dọn database.db: {e}", "ERROR")
                return 0, 0, 0
            finally:
                conn.close()

    def log_active(self, message: str) -> None:
        with self._lock:
            try:
                conn = self._connect()
                try:
                    conn.execute(
                        "INSERT INTO active_logs (message, created_at) VALUES (?, ?)",
                        (message, self._now_full()),
                    )
                    conn.commit()
                finally:
                    conn.close()
            except Exception as e:
                self._log(f"Lỗi ghi active_logs: {e}", "ERROR")

    def log_send(self, status: str, patient_code: str, name: str) -> None:
        with self._lock:
            try:
                conn = self._connect()
                try:
                    conn.execute(
                        "INSERT INTO send_logs (status, patient_code, name, created_at) VALUES (?, ?, ?, ?)",
                        (status, str(patient_code), str(name), self._now_full()),
                    )
                    conn.commit()
                finally:
                    conn.close()
            except Exception as e:
                self._log(f"Lỗi ghi send_logs: {e}", "ERROR")

    def insert_patient_if_new(
        self,
        key: str,
        code: str,
        name: str,
        order_time: str,
        indication: str,
        diagnosis: str,
        age: str = "",
        doctor: str = "",
        priority: int = 0,
    ) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT OR IGNORE INTO patients
                    (unique_key, patient_code, name, order_time, indication, diagnosis, created_at, age, doctor, priority)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (key, code, name, order_time, indication, diagnosis, self._now_full(), age, doctor, priority),
                )
                is_new = cur.rowcount > 0
                conn.commit()
                return is_new
            finally:
                conn.close()

    def get_patients(
        self,
        days: Optional[int] = 1,
        search_text: str = "",
        limit: int = 300,
    ) -> List[Dict[str, Any]]:
        """Lấy danh sách bệnh nhân theo số ngày (1=hôm nay, 3, 7, None=tất cả) và từ khóa."""
        with self._lock:
            conn = self._connect()
            try:
                clauses = []
                params: List[Any] = []

                if days == 1:
                    today_prefix = time.strftime("%Y-%m-%d")
                    clauses.append("created_at >= ?")
                    params.append(f"{today_prefix} 00:00:00")
                elif days and days > 1:
                    cutoff = time.strftime("%Y-%m-%d 00:00:00", time.localtime(time.time() - (days - 1) * 86400))
                    clauses.append("created_at >= ?")
                    params.append(cutoff)

                if search_text.strip():
                    kw = f"%{search_text.strip()}%"
                    clauses.append(
                        "(name LIKE ? OR patient_code LIKE ? OR indication LIKE ? OR diagnosis LIKE ? OR doctor LIKE ?)"
                    )
                    params.extend([kw, kw, kw, kw, kw])

                where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                sql = f"""
                    SELECT unique_key, patient_code, name, age, order_time, indication, diagnosis, doctor, priority, created_at
                    FROM patients
                    {where_sql}
                    ORDER BY created_at DESC
                    LIMIT ?
                """
                params.append(limit)
                rows = conn.execute(sql, params).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    def get_today_stats(self) -> Dict[str, int]:
        today_start = f"{time.strftime('%Y-%m-%d')} 00:00:00"
        with self._lock:
            conn = self._connect()
            try:
                total_today = conn.execute(
                    "SELECT COUNT(*) FROM patients WHERE created_at >= ?", (today_start,)
                ).fetchone()[0]
                sent_ok = conn.execute(
                    "SELECT COUNT(*) FROM send_logs WHERE status = 'SUCCESS' AND created_at >= ?",
                    (today_start,),
                ).fetchone()[0]
                sent_fail = conn.execute(
                    "SELECT COUNT(*) FROM send_logs WHERE status = 'FAILED' AND created_at >= ?",
                    (today_start,),
                ).fetchone()[0]
                total_all = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
                return {
                    "today_patients": int(total_today),
                    "sent_ok": int(sent_ok),
                    "sent_fail": int(sent_fail),
                    "total_all": int(total_all),
                }
            finally:
                conn.close()

    def export_patients_csv(self, filepath: str, days: Optional[int] = None) -> int:
        rows = self.get_patients(days=days, limit=10000)
        fieldnames = [
            "created_at",
            "patient_code",
            "name",
            "age",
            "order_time",
            "indication",
            "diagnosis",
            "doctor",
            "priority",
        ]
        # UTF-8 BOM để mở bằng Excel tiếng Việt không bị lỗi font
        with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return len(rows)

    # ================== CÀI ĐẶT HỆ THỐNG (LƯU TRONG SQLITE) ==================
    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
                if not row:
                    return default
                return json.loads(row["value"])
            except Exception:
                return default
            finally:
                conn.close()

    def get_all_settings(self) -> Dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT key, value FROM settings").fetchall()
                result: Dict[str, Any] = {}
                for row in rows:
                    try:
                        result[row["key"]] = json.loads(row["value"])
                    except Exception:
                        result[row["key"]] = row["value"]
                return result
            finally:
                conn.close()

    def set_setting(self, key: str, value: Any) -> None:
        self.set_many_settings({key: value})

    def set_many_settings(self, values: Dict[str, Any]) -> None:
        now_str = self._now_full()
        with self._lock:
            conn = self._connect()
            try:
                conn.executemany(
                    """
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    [(k, json.dumps(v, ensure_ascii=False), now_str) for k, v in values.items()],
                )
                conn.commit()
            finally:
                conn.close()

    def clear_settings(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("DELETE FROM settings")
                conn.commit()
            finally:
                conn.close()

    # ================== NHẬT KÝ SỰ KIỆN LƯU THEO NGÀY (KHÔNG LƯU HEARTBEAT) ==================
    def log_event(self, message: str, level: str = "INFO") -> None:
        """Lưu vĩnh viễn các sự kiện quan trọng (lỗi, ca mới, telegram, bật/tắt...) theo ngày."""
        lvl = str(level or "INFO").upper()
        if lvl == "HEARTBEAT":
            return
        now_full = self._now_full()
        log_date = now_full[:10]
        with self._lock:
            try:
                conn = self._connect()
                try:
                    conn.execute(
                        "INSERT INTO event_logs (level, message, log_date, created_at) VALUES (?, ?, ?, ?)",
                        (lvl, str(message), log_date, now_full),
                    )
                    conn.commit()
                finally:
                    conn.close()
            except Exception:
                pass

    def clear_event_logs(self, log_date: str = "") -> int:
        """Xóa nhật ký sự kiện theo ngày (log_date='YYYY-MM-DD') hoặc xóa toàn bộ (log_date=''). Không ảnh hưởng bảng bệnh nhân."""
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                if log_date:
                    cur.execute("DELETE FROM event_logs WHERE log_date = ?", (log_date,))
                else:
                    cur.execute("DELETE FROM event_logs")
                deleted = cur.rowcount
                conn.commit()
                return int(deleted)
            finally:
                conn.close()

    def get_event_log_dates(self) -> List[str]:
        """Trả về danh sách các ngày YYYY-MM-DD có sự kiện trong DB (mới nhất trước)."""
        today_str = time.strftime("%Y-%m-%d")
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT DISTINCT log_date FROM event_logs WHERE log_date IS NOT NULL AND log_date != '' ORDER BY log_date DESC"
                ).fetchall()
                dates = [str(r["log_date"]) for r in rows]
            finally:
                conn.close()
        if today_str not in dates:
            dates.insert(0, today_str)
        return dates

    def get_event_logs(self, log_date: str = "", limit: int = 2000) -> List[Dict[str, Any]]:
        """Lấy sự kiện theo ngày (YYYY-MM-DD) hoặc tất cả ngày (''), thứ tự cũ -> mới để đọc xuôi."""
        with self._lock:
            conn = self._connect()
            try:
                if log_date:
                    rows = conn.execute(
                        """
                        SELECT level, message, log_date, created_at
                        FROM event_logs
                        WHERE log_date = ?
                        ORDER BY id DESC
                        LIMIT ?
                        """,
                        (log_date, limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT level, message, log_date, created_at
                        FROM event_logs
                        ORDER BY id DESC
                        LIMIT ?
                        """,
                        (limit,),
                    ).fetchall()
                return [dict(r) for r in reversed(rows)]
            finally:
                conn.close()
