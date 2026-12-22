"""Động cơ phát âm thanh đa chế độ (tổng hợp sóng âm WAV, file MP3/WAV tùy chọn, giọng nói TTS, Snooze, âm lượng tăng dần)."""

import io
import math
import os
import struct
import tempfile
import threading
import time
import wave
import winsound
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import pygame
    PYGAME_AVAILABLE = True
except Exception:
    pygame = None
    PYGAME_AVAILABLE = False

try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except Exception:
    pyttsx3 = None
    PYTTSX3_AVAILABLE = False

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except Exception:
    gTTS = None
    GTTS_AVAILABLE = False


SOUND_STYLES: List[Tuple[str, str]] = [
    ("hospital_chime", "🔔 Chuông bệnh viện (Ding-Dong-Ding êm dịu)"),
    ("double_bell", "🛎️ Chuông đôi (Ding-Dong)"),
    ("melody_alert", "🎵 Giai điệu thông báo (4 nốt vui tai)"),
    ("radar_ping", "📡 Sonar / Radar Ping"),
    ("beep_classic", "📟 Bíp chuẩn (tùy chỉnh Hz & nhịp)"),
    ("siren_urgent", "🚨 Còi cảnh báo khẩn cấp (Cao - Thấp)"),
    ("custom_file", "📂 File âm thanh tùy chọn (.wav / .mp3 / .ogg)"),
]

STYLE_KEY_TO_LABEL = {k: v for k, v in SOUND_STYLES}
STYLE_LABEL_TO_KEY = {v: k for k, v in SOUND_STYLES}


def _build_wav_bytes(
    notes: List[Tuple[float, int, int]],
    volume: float = 0.8,
    sample_rate: int = 22050,
    harmonics: bool = True,
) -> bytes:
    """
    Tổng hợp buffer WAV 16-bit mono mượt mà (có fade-in/fade-out chống nổ loa).
    notes: danh sách (freq_hz, duration_ms, pause_after_ms). freq_hz <= 0 là im lặng.
    """
    vol = max(0.0, min(1.0, volume))
    frames = bytearray()
    max_amp = int(32767 * vol)

    for freq, dur_ms, pause_ms in notes:
        n_samples = int(sample_rate * max(10, dur_ms) / 1000.0)
        fade_samples = max(1, min(n_samples // 6, int(sample_rate * 0.015)))

        if freq <= 0 or max_amp == 0:
            frames.extend(b"\x00\x00" * n_samples)
        else:
            two_pi_f = 2.0 * math.pi * freq / sample_rate
            for i in range(n_samples):
                # Envelope mượt (attack nhanh, decay nhẹ như chuông)
                if i < fade_samples:
                    env = i / fade_samples
                elif i > n_samples - fade_samples:
                    env = (n_samples - i) / fade_samples
                else:
                    env = 1.0 - 0.35 * (i / n_samples) if harmonics else 1.0

                val = math.sin(two_pi_f * i)
                if harmonics:
                    val = 0.72 * val + 0.20 * math.sin(2.0 * two_pi_f * i) + 0.08 * math.sin(3.0 * two_pi_f * i)

                sample = int(max(-32767, min(32767, val * env * max_amp)))
                frames.extend(struct.pack("<h", sample))

        if pause_ms > 0:
            p_samples = int(sample_rate * pause_ms / 1000.0)
            frames.extend(b"\x00\x00" * p_samples)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _pattern_for_style(style: str, freq_hz: int, beep_ms: int) -> Tuple[List[Tuple[float, int, int]], bool]:
    """Trả về (danh sách nốt, bật hòa âm) tương ứng với kiểu âm thanh."""
    f = max(150, min(4000, int(freq_hz)))
    b = max(50, min(2000, int(beep_ms)))

    if style == "hospital_chime":
        # C5 -> E5 -> G5 êm dịu như chuông bệnh viện/sân bay
        return [(523.25, 220, 40), (659.25, 220, 40), (783.99, 420, 0)], True
    if style == "double_bell":
        return [(880.0, 180, 70), (659.25, 320, 0)], True
    if style == "melody_alert":
        return [(587.33, 130, 30), (739.99, 130, 30), (880.0, 130, 30), (1174.66, 260, 0)], True
    if style == "radar_ping":
        return [(1320.0, 110, 60), (1320.0, 110, 0)], False
    if style == "siren_urgent":
        high = max(f, 950)
        low = max(450, int(high * 0.68))
        return [(high, 220, 30), (low, 220, 30), (high, 220, 0)], False
    # beep_classic
    return [(float(f), b, 0)], False


class SoundEngine:
    """Quản lý toàn bộ âm thanh cảnh báo, file âm thanh, TTS và Snooze."""

    def __init__(self, logger: Optional[Callable[[str, str], None]] = None):
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._alarm_end_time: float = 0.0
        self._is_playing: bool = False
        self._current_label: str = ""
        self._snooze_until: float = 0.0
        self._manual_muted: bool = False
        self._logger = logger
        self._pygame_ready = False

        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
                self._pygame_ready = True
            except Exception:
                self._pygame_ready = False

    def _log(self, msg: str, level: str = "INFO") -> None:
        if self._logger:
            self._logger(msg, level)

    # ---------- Trạng thái & Snooze / Mute ----------
    def set_manual_mute(self, muted: bool) -> None:
        with self._lock:
            self._manual_muted = bool(muted)
            if self._manual_muted:
                self.stop()

    def is_manual_muted(self) -> bool:
        with self._lock:
            return self._manual_muted

    def snooze(self, minutes: int) -> None:
        with self._lock:
            if minutes <= 0:
                self._snooze_until = 0.0
            else:
                self._snooze_until = time.time() + minutes * 60
                self.stop()

    def cancel_snooze(self) -> None:
        with self._lock:
            self._snooze_until = 0.0

    def get_snooze_remaining_sec(self) -> int:
        with self._lock:
            rem = self._snooze_until - time.time()
            return max(0, int(rem))

    def is_playing(self) -> bool:
        with self._lock:
            return self._is_playing and time.time() < self._alarm_end_time

    def get_alarm_remaining_sec(self) -> int:
        with self._lock:
            if not self._is_playing:
                return 0
            return max(0, int(self._alarm_end_time - time.time()))

    def get_current_label(self) -> str:
        with self._lock:
            return self._current_label if self.is_playing() else ""

    # ---------- Dừng phát ----------
    def stop(self) -> None:
        with self._lock:
            self._stop_event.set()
            self._is_playing = False
            self._alarm_end_time = 0.0
            self._current_label = ""
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
        if self._pygame_ready:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.stop()
            except Exception:
                pass

    # ---------- Phát 1 lần WAV / File ----------
    def _play_wav_once(self, wav_bytes: bytes, stop_ev: threading.Event) -> None:
        if stop_ev.is_set():
            return
        if self._pygame_ready:
            try:
                snd = pygame.mixer.Sound(io.BytesIO(wav_bytes))
                channel = snd.play()
                while channel and channel.get_busy():
                    if stop_ev.wait(0.05):
                        channel.stop()
                        return
                return
            except Exception:
                pass
        # Fallback dùng winsound.PlaySound từ RAM
        try:
            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY)
        except Exception:
            try:
                winsound.Beep(880, 150)
            except Exception:
                pass

    def _play_custom_file_loop(
        self,
        filepath: str,
        duration_sec: float,
        base_volume: float,
        escalating: bool,
        interval_sec: float,
        stop_ev: threading.Event,
    ) -> None:
        if not filepath or not os.path.exists(filepath):
            self._log(f"⚠️ Không tìm thấy file âm thanh '{filepath}', chuyển sang chuông mặc định.", "WARNING")
            self._play_synth_loop("hospital_chime", duration_sec, base_volume, escalating, 880, 180, interval_sec, stop_ev)
            return

        start_time = time.time()
        end_time = start_time + duration_sec

        if self._pygame_ready:
            try:
                pygame.mixer.music.load(filepath)
                while not stop_ev.is_set() and time.time() < end_time:
                    vol = self._calc_volume(base_volume, escalating, start_time, duration_sec)
                    pygame.mixer.music.set_volume(vol)
                    pygame.mixer.music.play()
                    while pygame.mixer.music.get_busy() and time.time() < end_time:
                        if stop_ev.wait(0.1):
                            pygame.mixer.music.stop()
                            return
                    if stop_ev.wait(max(0.1, interval_sec)):
                        break
                pygame.mixer.music.stop()
                return
            except Exception as e:
                self._log(f"⚠️ Lỗi phát file bằng pygame ({e}), thử winsound...", "WARNING")

        # Fallback nếu là file .wav
        if filepath.lower().endswith(".wav"):
            while not stop_ev.is_set() and time.time() < end_time:
                try:
                    winsound.PlaySound(filepath, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    if stop_ev.wait(max(1.0, interval_sec + 1.0)):
                        winsound.PlaySound(None, winsound.SND_PURGE)
                        return
                except Exception:
                    break
        else:
            self._play_synth_loop("hospital_chime", duration_sec, base_volume, escalating, 880, 180, interval_sec, stop_ev)

    @staticmethod
    def _calc_volume(base_volume: float, escalating: bool, start_time: float, duration_sec: float) -> float:
        base = max(0.05, min(1.0, base_volume))
        if not escalating:
            return base
        # Tăng dần từ 30% mức mục tiêu lên 100% mức mục tiêu trong 20 giây đầu
        elapsed = time.time() - start_time
        ramp = min(1.0, elapsed / max(5.0, min(20.0, duration_sec * 0.5)))
        return base * (0.3 + 0.7 * ramp)

    def _play_synth_loop(
        self,
        style: str,
        duration_sec: float,
        base_volume: float,
        escalating: bool,
        freq_hz: int,
        beep_ms: int,
        interval_sec: float,
        stop_ev: threading.Event,
    ) -> None:
        start_time = time.time()
        end_time = start_time + duration_sec
        notes, harmonics = _pattern_for_style(style, freq_hz, beep_ms)

        cached_vol = -1.0
        cached_wav = b""

        while not stop_ev.is_set() and time.time() < end_time:
            vol = round(self._calc_volume(base_volume, escalating, start_time, duration_sec), 2)
            if vol != cached_vol:
                cached_wav = _build_wav_bytes(notes, volume=vol, harmonics=harmonics)
                cached_vol = vol
            self._play_wav_once(cached_wav, stop_ev)
            if stop_ev.wait(max(0.08, interval_sec)):
                break

    # ---------- Text-to-Speech (Đọc tên bệnh nhân) ----------
    def speak_text(self, text: str, rate: int = 165, volume: float = 0.9) -> None:
        """Đọc văn bản tiếng Việt trên luồng riêng (ưu tiên gTTS giọng Việt tự nhiên, dự phòng pyttsx3)."""
        if not text.strip():
            return

        def _tts_worker():
            # Thử gTTS + pygame nếu có mạng & pygame sẵn sàng
            if GTTS_AVAILABLE and self._pygame_ready:
                tmp_path = ""
                try:
                    tts = gTTS(text=text, lang="vi", slow=False)
                    fd, tmp_path = tempfile.mkstemp(suffix=".mp3")
                    os.close(fd)
                    tts.save(tmp_path)
                    snd = pygame.mixer.Sound(tmp_path)
                    snd.set_volume(max(0.1, min(1.0, volume)))
                    ch = snd.play()
                    while ch and ch.get_busy():
                        time.sleep(0.1)
                    return
                except Exception:
                    pass
                finally:
                    if tmp_path and os.path.exists(tmp_path):
                        try:
                            os.remove(tmp_path)
                        except Exception:
                            pass

            # Dự phòng offline: pyttsx3
            if PYTTSX3_AVAILABLE:
                try:
                    engine = pyttsx3.init()
                    engine.setProperty("rate", max(100, min(260, int(rate))))
                    engine.setProperty("volume", max(0.1, min(1.0, volume)))
                    engine.say(text)
                    engine.runAndWait()
                except Exception as e:
                    self._log(f"⚠️ Không thể phát giọng nói TTS: {e}", "WARNING")

        threading.Thread(target=_tts_worker, daemon=True).start()

    # ---------- API Chính: Kích hoạt chuông theo Profile ----------
    def trigger_profile(
        self,
        profile: Dict[str, Any],
        duration_override: Optional[float] = None,
        escalating: bool = False,
        label: str = "Cảnh báo",
        force: bool = False,
        tts_text: str = "",
        tts_rate: int = 165,
    ) -> bool:
        """
        Phát âm thanh theo cấu hình profile.
        force=True: bỏ qua kiểm tra Mute/Snooze (dùng khi bấm nút Nghe Thử).
        """
        if not force:
            if self._manual_muted:
                return False
            if self.get_snooze_remaining_sec() > 0:
                return False

        duration_sec = float(duration_override if duration_override is not None else profile.get("duration_sec", 10))
        if duration_sec <= 0:
            return False

        style = str(profile.get("style", "hospital_chime"))
        volume = max(0, min(100, int(profile.get("volume", 85)))) / 100.0
        freq_hz = int(profile.get("freq_hz", 880))
        beep_ms = int(profile.get("beep_ms", 180))
        interval_sec = max(50, int(profile.get("interval_ms", 400))) / 1000.0
        custom_file = str(profile.get("custom_file", "")).strip()

        with self._lock:
            self._stop_event.set()
            new_ev = threading.Event()
            self._stop_event = new_ev
            self._is_playing = True
            self._alarm_end_time = time.time() + duration_sec
            self._current_label = label

        def _worker():
            try:
                if tts_text:
                    # Phát 1 tiếng chuông ngắn báo hiệu rồi đọc tên bệnh nhân
                    chime = _build_wav_bytes([(523.25, 160, 30), (783.99, 260, 0)], volume=volume, harmonics=True)
                    self._play_wav_once(chime, new_ev)
                    self.speak_text(tts_text, rate=tts_rate, volume=volume)
                    if new_ev.wait(3.5):
                        return

                if style == "custom_file":
                    self._play_custom_file_loop(custom_file, duration_sec, volume, escalating, interval_sec, new_ev)
                else:
                    self._play_synth_loop(style, duration_sec, volume, escalating, freq_hz, beep_ms, interval_sec, new_ev)
            finally:
                with self._lock:
                    if self._stop_event is new_ev:
                        self._is_playing = False
                        self._alarm_end_time = 0.0
                        self._current_label = ""

        threading.Thread(target=_worker, daemon=True).start()
        return True
