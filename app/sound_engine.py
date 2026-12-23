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

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except Exception:
    np = None
    NUMPY_AVAILABLE = False


def _time_stretch_pcm(arr: Any, speed: float, sample_rate: int = 22050) -> Any:
    """
    Thay đổi tốc độ đọc giọng nói bằng overlap-add Hann window (giữ nguyên cao độ tự nhiên, không méo giọng chipmunk).
    speed > 1.0 là đọc nhanh hơn; speed < 1.0 là đọc chậm hơn.
    """
    if not NUMPY_AVAILABLE or arr is None or len(arr) < 1024:
        return arr
    spd = max(0.55, min(2.0, float(speed)))
    if abs(spd - 1.0) < 0.04:
        return arr

    src = arr.astype(np.float32)
    is_stereo = src.ndim == 2
    if not is_stereo:
        src = src[:, np.newaxis]

    n_in, n_ch = src.shape
    win_len = max(512, int(sample_rate * 0.045))  # 45ms window mượt cho giọng nói
    if win_len % 2 == 1:
        win_len += 1
    hop_out = win_len // 4
    hop_in = max(1, int(round(hop_out * spd)))

    window = np.hanning(win_len).astype(np.float32)[:, np.newaxis]
    n_frames = max(1, (n_in - win_len) // hop_in + 1)
    n_out = n_frames * hop_out + win_len

    out = np.zeros((n_out, n_ch), dtype=np.float32)
    norm = np.zeros((n_out, 1), dtype=np.float32)

    for i in range(n_frames):
        in_pos = i * hop_in
        out_pos = i * hop_out
        frame = src[in_pos:in_pos + win_len]
        if len(frame) < win_len:
            break
        out[out_pos:out_pos + win_len] += frame * window
        norm[out_pos:out_pos + win_len] += window * window

    norm = np.maximum(norm, 1e-4)
    out = out / norm
    out = np.clip(out, -32767.0, 32767.0).astype(np.int16)
    return np.ascontiguousarray(out if is_stereo else out[:, 0])


SOUND_STYLES: List[Tuple[str, str]] = [
    # --- Nhóm êm tai & thân thiện (mới bổ sung) ---
    ("soft_doorbell", "🚪 Chuông cửa 'Bính Boong' êm ái"),
    ("marimba_happy", "🎶 Marimba vui tươi (ấm áp, nảy nhẹ)"),
    ("music_box", "🎵 Hộp nhạc dịu êm (cực hợp trực đêm)"),
    ("wind_chime", "🎐 Chuông gió thư giãn (thanh thoát)"),
    ("harp_arpeggio", "🪕 Đàn Harp rải nốt mềm mại"),
    ("morning_birds", "🐦 Sáng sớm vui vẻ (tươi sáng nhẹ nhàng)"),
    # --- Nhóm game vui nhộn ---
    ("game_coin", "🪙 Ting! Nhặt xu (game vui nhộn)"),
    ("game_levelup", "⭐ Lên cấp / Chúc mừng (game nhẹ)"),
    ("game_clear", "🏁 Kết thúc màn / Hoàn thành (bính boong)"),
    ("bubble_pop", "🫧 Giọt nước / Bong bóng nhẹ vui tai"),
    # --- Nhóm chuông tiêu chuẩn (giữ lại) ---
    ("hospital_chime", "🔔 Chuông bệnh viện (Ding-Dong-Ding êm dịu)"),
    ("double_bell", "🛎️ Chuông đôi (Ding-Dong)"),
    ("melody_alert", "🎼 Giai điệu thông báo (4 nốt vui tai)"),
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
    envelope_mode: str = "bell",
) -> bytes:
    """
    Tổng hợp buffer WAV 16-bit mono mượt mà (có fade-in/fade-out chống nổ loa).
    notes: danh sách (freq_hz, duration_ms, pause_after_ms). freq_hz <= 0 là im lặng.
    envelope_mode: "bell" (chuông êm), "pluck" (gảy marimba/harp), "flat" (bíp phẳng), "bubble" (pitch sweep nhẹ).
    """
    vol = max(0.0, min(1.0, volume))
    frames = bytearray()
    max_amp = int(32767 * vol)

    for freq, dur_ms, pause_ms in notes:
        n_samples = int(sample_rate * max(10, dur_ms) / 1000.0)
        fade_in = max(1, min(n_samples // 6, int(sample_rate * 0.010)))
        fade_out = max(1, min(n_samples // 4, int(sample_rate * 0.020)))

        if freq <= 0 or max_amp == 0:
            frames.extend(b"\x00\x00" * n_samples)
        else:
            phase = 0.0
            for i in range(n_samples):
                progress = i / max(1, n_samples - 1)
                cur_freq = freq * (1.0 + 0.55 * progress) if envelope_mode == "bubble" else freq
                phase += 2.0 * math.pi * cur_freq / sample_rate

                if i < fade_in:
                    env = i / fade_in
                elif envelope_mode == "pluck":
                    env = math.exp(-3.2 * progress) * (1.0 if i < n_samples - fade_out else (n_samples - i) / fade_out)
                elif envelope_mode == "bubble":
                    env = math.sin(math.pi * progress)
                elif i > n_samples - fade_out:
                    env = (n_samples - i) / fade_out
                else:
                    env = (1.0 - 0.40 * progress) if harmonics else 1.0

                val = math.sin(phase)
                if harmonics:
                    val = 0.72 * val + 0.20 * math.sin(2.0 * phase) + 0.08 * math.sin(3.0 * phase)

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


def _pattern_for_style(style: str, freq_hz: int, beep_ms: int) -> Tuple[List[Tuple[float, int, int]], bool, str]:
    """Trả về (danh sách nốt, bật hòa âm, envelope_mode) tương ứng với kiểu âm thanh."""
    f = max(150, min(4000, int(freq_hz)))
    b = max(50, min(2000, int(beep_ms)))

    # --- Nhóm êm tai & thân thiện ---
    if style == "soft_doorbell":
        return [(659.25, 290, 60), (523.25, 480, 0)], True, "bell"
    if style == "marimba_happy":
        return [(523.25, 130, 30), (659.25, 130, 30), (783.99, 130, 30), (1046.50, 210, 40), (783.99, 240, 0)], True, "pluck"
    if style == "music_box":
        return [(783.99, 210, 30), (987.77, 210, 30), (1174.66, 210, 30), (1567.98, 420, 0)], True, "pluck"
    if style == "wind_chime":
        return [(880.0, 190, 30), (1108.73, 190, 30), (1318.51, 210, 30), (1760.0, 420, 0)], True, "pluck"
    if style == "harp_arpeggio":
        return [(523.25, 120, 20), (587.33, 120, 20), (659.25, 120, 20), (783.99, 120, 20), (880.0, 120, 20), (1046.50, 340, 0)], True, "pluck"
    if style == "morning_birds":
        return [(698.46, 120, 25), (880.0, 120, 25), (1046.50, 220, 45), (880.0, 200, 0)], True, "bell"

    # --- Nhóm game vui nhộn ---
    if style == "game_coin":
        return [(987.77, 85, 15), (1318.51, 320, 0)], True, "pluck"
    if style == "game_levelup":
        return [(523.25, 110, 20), (659.25, 110, 20), (783.99, 110, 20), (1046.50, 360, 0)], True, "bell"
    if style == "game_clear":
        # G5 -> E5 -> C5 -> G5 (bính boong kết thúc rất êm, tích cực!)
        return [(783.99, 140, 30), (659.25, 140, 30), (523.25, 180, 45), (783.99, 340, 0)], True, "pluck"
    if style == "bubble_pop":
        return [(420.0, 120, 55), (560.0, 140, 0)], False, "bubble"

    # --- Nhóm tiêu chuẩn (giữ lại) ---
    if style == "hospital_chime":
        return [(523.25, 220, 40), (659.25, 220, 40), (783.99, 420, 0)], True, "bell"
    if style == "double_bell":
        return [(880.0, 180, 70), (659.25, 320, 0)], True, "bell"
    if style == "melody_alert":
        return [(587.33, 130, 30), (739.99, 130, 30), (880.0, 130, 30), (1174.66, 260, 0)], True, "bell"
    if style == "radar_ping":
        return [(1320.0, 110, 60), (1320.0, 110, 0)], False, "bell"
    if style == "siren_urgent":
        high = max(f, 950)
        low = max(450, int(high * 0.68))
        return [(high, 220, 30), (low, 220, 30), (high, 220, 0)], False, "flat"
    # beep_classic
    return [(float(f), b, 0)], False, "flat"


class SoundEngine:
    """Quản lý toàn bộ âm thanh cảnh báo, file âm thanh, TTS và Snooze."""

    def __init__(self, logger: Optional[Callable[[str, str], None]] = None):
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._alarm_end_mono: float = 0.0
        self._is_playing: bool = False
        self._current_label: str = ""
        self._snooze_until: float = 0.0
        self._manual_muted: bool = False
        self._logger = logger
        self._pygame_ready = False
        self._mixer_lock = threading.RLock()
        self._is_shutting_down = False

        if PYGAME_AVAILABLE:
            # Khởi tạo pygame mixer ở luồng nền để KHÔNG làm chậm lúc mở giao diện chính
            threading.Thread(target=self._init_pygame_mixer, daemon=True).start()

    def _init_pygame_mixer(self) -> None:
        if not PYGAME_AVAILABLE or self._is_shutting_down:
            return
        with self._mixer_lock:
            if self._pygame_ready or self._is_shutting_down:
                return
            try:
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
                pygame.mixer.set_num_channels(16)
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
            return self._is_playing and time.monotonic() < self._alarm_end_mono

    def get_alarm_remaining_sec(self) -> int:
        with self._lock:
            if not self._is_playing:
                return 0
            return max(0, int(self._alarm_end_mono - time.monotonic()))

    def get_current_label(self) -> str:
        with self._lock:
            return self._current_label if self.is_playing() else ""

    # ---------- Dừng phát & đóng hẳn hệ thống âm thanh ----------
    def stop(self) -> None:
        with self._lock:
            self._stop_event.set()
            self._is_playing = False
            self._alarm_end_mono = 0.0
            self._current_label = ""
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
        if self._pygame_ready:
            # Dùng try-acquire (non-blocking) tránh treo luồng UI nếu luồng phát đang load file MP3
            acquired = self._mixer_lock.acquire(timeout=0.35)
            try:
                pygame.mixer.music.stop()
                pygame.mixer.stop()
            except Exception:
                pass
            finally:
                if acquired:
                    self._mixer_lock.release()

    def shutdown(self) -> None:
        """Tắt hẳn loa và giải phóng pygame mixer khi thoát phần mềm (không bao giờ còn tiếng sót lại)."""
        self._is_shutting_down = True
        self.stop()
        with self._mixer_lock:
            if self._pygame_ready:
                self._pygame_ready = False
                try:
                    pygame.mixer.music.stop()
                    pygame.mixer.stop()
                    pygame.mixer.quit()
                except Exception:
                    pass

    # ---------- Phát 1 lần WAV / File ----------
    def _play_wav_once(
        self,
        wav_bytes: bytes,
        stop_ev: threading.Event,
        cached_sound: Any = None,
    ) -> bool:
        """Phát 1 lần WAV; trả True nếu phát thành công qua pygame hoặc winsound."""
        if stop_ev.is_set() or self._is_shutting_down:
            return False
        if self._pygame_ready:
            try:
                with self._mixer_lock:
                    if stop_ev.is_set() or self._is_shutting_down:
                        return False
                    snd = cached_sound if cached_sound is not None else pygame.mixer.Sound(io.BytesIO(wav_bytes))
                    channel = snd.play()
                if channel is not None:
                    while channel.get_busy():
                        if stop_ev.wait(0.05) or self._is_shutting_down:
                            try:
                                channel.stop()
                            except Exception:
                                pass
                            return False
                    return True
            except Exception:
                pass
        if stop_ev.is_set() or self._is_shutting_down:
            return False
        try:
            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY)
            return True
        except Exception:
            try:
                winsound.Beep(880, 150)
                return True
            except Exception:
                return False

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

        start_mono = time.monotonic()
        end_mono = start_mono + duration_sec

        if self._pygame_ready:
            try:
                pygame.mixer.music.load(filepath)
                while not stop_ev.is_set() and time.monotonic() < end_mono:
                    vol = self._calc_volume(base_volume, escalating, start_mono, duration_sec)
                    pygame.mixer.music.set_volume(vol)
                    pygame.mixer.music.play()
                    while pygame.mixer.music.get_busy() and time.monotonic() < end_mono:
                        if stop_ev.wait(0.1):
                            pygame.mixer.music.stop()
                            return
                    remaining = end_mono - time.monotonic()
                    if remaining <= 0:
                        break
                    if stop_ev.wait(min(remaining, max(0.08, interval_sec))):
                        break
                pygame.mixer.music.stop()
                return
            except Exception as e:
                self._log(f"⚠️ Lỗi phát file bằng pygame ({e}), thử winsound...", "WARNING")

        # Fallback nếu là file .wav
        if filepath.lower().endswith(".wav"):
            while not stop_ev.is_set() and time.monotonic() < end_mono:
                try:
                    winsound.PlaySound(filepath, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    remaining = end_mono - time.monotonic()
                    if remaining <= 0:
                        winsound.PlaySound(None, winsound.SND_PURGE)
                        return
                    if stop_ev.wait(min(remaining, max(1.0, interval_sec + 1.0))):
                        winsound.PlaySound(None, winsound.SND_PURGE)
                        return
                except Exception:
                    break
        else:
            self._play_synth_loop("hospital_chime", duration_sec, base_volume, escalating, 880, 180, interval_sec, stop_ev)

    @staticmethod
    def _calc_volume(base_volume: float, escalating: bool, start_mono: float, duration_sec: float) -> float:
        base = max(0.05, min(1.0, base_volume))
        if not escalating:
            return base
        elapsed = time.monotonic() - start_mono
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
        start_mono = time.monotonic()
        end_mono = start_mono + duration_sec
        notes, harmonics, env_mode = _pattern_for_style(style, freq_hz, beep_ms)

        cached_vol = -1.0
        cached_wav = b""
        cached_snd = None

        while not stop_ev.is_set() and time.monotonic() < end_mono:
            vol = round(self._calc_volume(base_volume, escalating, start_mono, duration_sec), 2)
            if vol != cached_vol:
                cached_wav = _build_wav_bytes(notes, volume=vol, harmonics=harmonics, envelope_mode=env_mode)
                cached_vol = vol
                cached_snd = None
                if self._pygame_ready:
                    try:
                        cached_snd = pygame.mixer.Sound(io.BytesIO(cached_wav))
                    except Exception:
                        cached_snd = None
            played = self._play_wav_once(cached_wav, stop_ev, cached_sound=cached_snd)
            if stop_ev.is_set():
                break
            remaining = end_mono - time.monotonic()
            if remaining <= 0:
                break
            wait_sec = min(remaining, max(0.08, interval_sec if played else 0.5))
            if stop_ev.wait(wait_sec):
                break

    # ---------- Text-to-Speech (Đọc tên bệnh nhân) ----------
    def _speak_blocking(
        self,
        text: str,
        rate: int = 165,
        volume: float = 0.9,
        stop_ev: Optional[threading.Event] = None,
    ) -> bool:
        """
        Đọc văn bản tiếng Việt đồng bộ (có thể hủy ngay bằng stop_ev).
        Ưu tiên gTTS + pygame.mixer.music (ổn định nhất cho MP3 trên Windows), dự phòng pyttsx3.
        """
        clean_text = str(text or "").strip()
        if not clean_text:
            return False
        if stop_ev is not None and stop_ev.is_set():
            return False

        rate_val = max(100, min(260, int(rate)))
        speed_factor = max(0.60, min(1.85, rate_val / 165.0))
        self._log(f"🗣️ Đang đọc tiếng Việt ({speed_factor:.2f}×): {clean_text}", "INFO")

        # Ưu tiên gTTS + numpy overlap-add chỉnh tốc độ thật (giữ nguyên cao độ tự nhiên, không lệ thuộc ffmpeg/edge_tts)
        if GTTS_AVAILABLE and self._pygame_ready and not self._is_shutting_down:
            tmp_path = ""
            try:
                fd, tmp_path = tempfile.mkstemp(suffix=".mp3")
                os.close(fd)
                dl_done = threading.Event()
                dl_err: List[Exception] = []

                def _download_tts():
                    try:
                        # Dùng slow=True chỉ khi muốn tốc độ rất chậm để giữ rõ chữ
                        tts = gTTS(text=clean_text, lang="vi", slow=(rate_val < 115))
                        tts.save(tmp_path)
                    except Exception as ex:
                        dl_err.append(ex)
                    finally:
                        dl_done.set()

                threading.Thread(target=_download_tts, daemon=True).start()
                deadline = time.monotonic() + 8.0
                while not dl_done.is_set():
                    if self._is_shutting_down or (stop_ev is not None and stop_ev.is_set()):
                        return False
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Tải giọng đọc gTTS quá 8s")
                    if stop_ev is not None:
                        if stop_ev.wait(0.08):
                            return False
                    else:
                        time.sleep(0.08)
                if dl_err:
                    raise dl_err[0]
                if self._is_shutting_down or (stop_ev is not None and stop_ev.is_set()):
                    return False

                # Điều chỉnh speed thật bằng pygame.sndarray + numpy (nếu slow=True đã giảm ~0.75x nên bù lại)
                effective_speed = speed_factor / 0.78 if rate_val < 115 else speed_factor
                with self._mixer_lock:
                    if not self._pygame_ready or self._is_shutting_down:
                        return False
                    snd = pygame.mixer.Sound(tmp_path)
                    if NUMPY_AVAILABLE and abs(effective_speed - 1.0) >= 0.04:
                        try:
                            mixer_freq = (pygame.mixer.get_init() or (22050,))[0]
                            arr = pygame.sndarray.array(snd)
                            stretched = _time_stretch_pcm(arr, effective_speed, sample_rate=mixer_freq)
                            snd = pygame.sndarray.make_sound(stretched)
                        except Exception as se:
                            self._log(f"ℹ️ Không chỉnh tốc độ được ({se}), phát tốc độ chuẩn.", "INFO")
                    snd.set_volume(max(0.1, min(1.0, volume)))
                    ch = snd.play()
                while ch is not None and ch.get_busy():
                    if self._is_shutting_down or (stop_ev is not None and stop_ev.wait(0.06)):
                        try:
                            ch.stop()
                        except Exception:
                            pass
                        return False
                    if stop_ev is None:
                        time.sleep(0.06)
                return True
            except Exception as e:
                self._log(f"⚠️ gTTS lỗi ({e}), thử giọng đọc offline pyttsx3...", "WARNING")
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
                engine.say(clean_text)
                engine.runAndWait()
                return True
            except Exception as e:
                self._log(f"⚠️ Không thể phát giọng nói TTS: {e}", "WARNING")
        else:
            self._log("⚠️ Chưa có thư viện đọc giọng nói (gTTS / pyttsx3).", "WARNING")
        return False

    def speak_text(self, text: str, rate: int = 165, volume: float = 0.9) -> None:
        """Đọc văn bản tiếng Việt trên luồng riêng."""
        if not str(text or "").strip():
            return
        threading.Thread(
            target=self._speak_blocking,
            args=(text, rate, volume, None),
            daemon=True,
        ).start()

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
            self._alarm_end_mono = time.monotonic() + duration_sec
            self._current_label = label

        self._log(
            f"🔔 Bắt đầu phát loa [{label}] — kiểu {style}, thời lượng {int(duration_sec)}s, âm lượng {int(volume * 100)}%.",
            "INFO",
        )

        def _worker():
            worker_start = time.monotonic()
            try:
                if tts_text:
                    if duration_sec <= 15.0:
                        # Chế độ ngắn (vd: 5 giây + đọc tên):
                        # Phát chuông ngắn đủ duration_sec trước, rồi đọc rõ ràng TRỌN VẸN tên/tuổi/chỉ định
                        if style == "custom_file":
                            self._play_custom_file_loop(custom_file, duration_sec, volume, escalating, interval_sec, new_ev)
                        else:
                            self._play_synth_loop(style, duration_sec, volume, escalating, freq_hz, beep_ms, interval_sec, new_ev)
                        if not new_ev.is_set():
                            # Gia hạn thời gian trạng thái đang phát để nút Tắt Loa vẫn hủy được khi đang đọc
                            with self._lock:
                                if self._stop_event is new_ev:
                                    self._alarm_end_mono = max(self._alarm_end_mono, time.monotonic() + 20.0)
                            self._speak_blocking(tts_text, rate=tts_rate, volume=volume, stop_ev=new_ev)
                        return

                    # Chế độ liên tục (vd: 600s + đọc tên):
                    # Phát 1 tiếng chuông mở đầu -> đọc rõ tên/tuổi/chỉ định -> rồi tiếp tục kêu hết thời lượng
                    chime = _build_wav_bytes([(523.25, 160, 30), (783.99, 260, 0)], volume=volume, harmonics=True)
                    self._play_wav_once(chime, new_ev)
                    self._speak_blocking(tts_text, rate=tts_rate, volume=volume, stop_ev=new_ev)
                    if new_ev.is_set():
                        return

                remaining_dur = max(1.0, (worker_start + duration_sec) - time.monotonic())
                if style == "custom_file":
                    self._play_custom_file_loop(custom_file, remaining_dur, volume, escalating, interval_sec, new_ev)
                else:
                    self._play_synth_loop(style, remaining_dur, volume, escalating, freq_hz, beep_ms, interval_sec, new_ev)
            finally:
                with self._lock:
                    if self._stop_event is new_ev:
                        self._is_playing = False
                        self._alarm_end_mono = 0.0
                        self._current_label = ""

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def play_once_profile(self, profile: Dict[str, Any], label: str = "Xác nhận", force: bool = False) -> bool:
        """Phát đúng 1 lần âm thanh xác nhận nhẹ nhàng (không lặp lại, vd: khi ca đã làm hoặc bị hủy)."""
        if not force:
            if self._manual_muted or self.get_snooze_remaining_sec() > 0:
                return False

        style = str(profile.get("style", "game_clear"))
        volume = max(0, min(100, int(profile.get("volume", 65)))) / 100.0
        freq_hz = int(profile.get("freq_hz", 784))
        beep_ms = int(profile.get("beep_ms", 180))
        custom_file = str(profile.get("custom_file", "")).strip()

        def _once_worker():
            dummy_stop = threading.Event()
            if style == "custom_file" and custom_file and os.path.exists(custom_file):
                if self._pygame_ready:
                    try:
                        snd = pygame.mixer.Sound(custom_file)
                        snd.set_volume(volume)
                        ch = snd.play()
                        while ch and ch.get_busy():
                            time.sleep(0.05)
                        return
                    except Exception:
                        pass
                if custom_file.lower().endswith(".wav"):
                    try:
                        winsound.PlaySound(custom_file, winsound.SND_FILENAME)
                        return
                    except Exception:
                        pass
            notes, harmonics, env_mode = _pattern_for_style(style, freq_hz, beep_ms)
            wav_bytes = _build_wav_bytes(notes, volume=volume, harmonics=harmonics, envelope_mode=env_mode)
            self._play_wav_once(wav_bytes, dummy_stop)

        self._log(f"🎵 Phát âm thanh xác nhận 1 lần [{label}] — kiểu {style}, âm lượng {int(volume * 100)}%.", "INFO")
        threading.Thread(target=_once_worker, daemon=True).start()
        return True
