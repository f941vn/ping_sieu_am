"""Tab 3: Phòng Thu Âm Thanh — Tùy chỉnh chi tiết kiểu âm, tần số, nhịp, âm lượng, file riêng, TTS và Giờ im lặng."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict

from app.monitor_server import MonitorController
from app.sound_engine import SOUND_STYLES, STYLE_KEY_TO_LABEL, STYLE_LABEL_TO_KEY


class SoundTab(ttk.Frame):
    """Cấu hình toàn diện âm thanh cảnh báo trên loa PC."""

    def __init__(self, parent, controller: MonitorController, palette: Dict[str, str]):
        super().__init__(parent)
        self.controller = controller
        self.palette = palette

        # Vùng cuộn mượt cho màn hình nhỏ
        self.canvas = tk.Canvas(self, bg=palette["bg"], highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, padding=12)
        self.inner_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")

        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.inner_id, width=e.width))
        self._bind_mousewheel(self.canvas)

        self._vars: Dict[str, Any] = {}
        self._build_ui()
        self.load_from_config()

    def _bind_mousewheel(self, widget) -> None:
        def _on_wheel(event):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        widget.bind("<Enter>", lambda _e: self.canvas.bind_all("<MouseWheel>", _on_wheel))
        widget.bind("<Leave>", lambda _e: self.canvas.unbind_all("<MouseWheel>"))

    def _build_ui(self) -> None:
        # 0. Lịch phát loa theo khung giờ (phù hợp ca trực đêm)
        sched_box = ttk.LabelFrame(self.inner, text="LỊCH PHÁT LOA (TRỰC ĐÊM / KHUNG GIỜ CHỈ ĐỊNH)", padding=12)
        sched_box.pack(fill="x", pady=(0, 10))

        self._vars["sound_schedule_mode"] = tk.StringVar(value="always")
        self._vars["sound_active_start"] = tk.StringVar(value="22:00")
        self._vars["sound_active_end"] = tk.StringVar(value="06:30")

        s1 = ttk.Frame(sched_box, style="Card.TFrame")
        s1.pack(fill="x", pady=(0, 4))
        ttk.Radiobutton(
            s1,
            text="Phát loa cả ngày (có thể kết hợp khung giờ im lặng bên dưới)",
            variable=self._vars["sound_schedule_mode"],
            value="always",
        ).pack(side="left")

        s2 = ttk.Frame(sched_box, style="Card.TFrame")
        s2.pack(fill="x", pady=(2, 4))
        ttk.Radiobutton(
            s2,
            text="Chỉ phát loa trong khung giờ:",
            variable=self._vars["sound_schedule_mode"],
            value="active_window",
        ).pack(side="left", padx=(0, 12))
        ttk.Label(s2, text="Từ (HH:MM):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        ttk.Entry(s2, textvariable=self._vars["sound_active_start"], width=8).pack(side="left", padx=(0, 12))
        ttk.Label(s2, text="Đến (HH:MM):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        ttk.Entry(s2, textvariable=self._vars["sound_active_end"], width=8).pack(side="left")

        ttk.Label(
            sched_box,
            text="Ví dụ: nhập 22:00 đến 06:30 để ban ngày không kêu ồn, nửa đêm có bệnh nhân sẽ báo loa chuẩn bị trước.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        # 1. Cài đặt âm thanh chung & Giọng nói TTS
        gen_box = ttk.LabelFrame(self.inner, text="CÀI ĐẶT ÂM THANH CHUNG & GIỌNG ĐỌC (TTS)", padding=12)
        gen_box.pack(fill="x", pady=(0, 10))

        row1 = ttk.Frame(gen_box, style="Card.TFrame")
        row1.pack(fill="x", pady=(0, 8))

        self._vars["sound_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(row1, text="🔊 Bật âm thanh cảnh báo trên loa PC", variable=self._vars["sound_enabled"]).pack(side="left", padx=(0, 18))

        self._vars["escalating_volume"] = tk.BooleanVar()
        ttk.Checkbutton(row1, text="📈 Âm lượng tăng dần (êm lúc đầu, to dần nếu chưa tắt)", variable=self._vars["escalating_volume"]).pack(side="left")

        row2 = ttk.Frame(gen_box, style="Card.TFrame")
        row2.pack(fill="x", pady=(0, 6))

        self._vars["tts_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(row2, text="🗣️ Đọc tên & chỉ định bệnh nhân bằng giọng nói tiếng Việt", variable=self._vars["tts_enabled"]).pack(side="left", padx=(0, 12))

        ttk.Label(row2, text="Tốc độ đọc:", style="Card.TLabel").pack(side="left", padx=(6, 4))
        self._vars["tts_rate"] = tk.IntVar(value=165)
        ttk.Spinbox(row2, from_=100, to=250, increment=5, textvariable=self._vars["tts_rate"], width=6).pack(side="left", padx=(0, 10))

        ttk.Button(row2, text="▶ Thử giọng đọc", command=self._test_tts).pack(side="left")

        row3 = ttk.Frame(gen_box, style="Card.TFrame")
        row3.pack(fill="x")
        ttk.Label(row3, text="Mẫu câu đọc:", style="Card.TLabel").pack(side="left", padx=(0, 8))
        self._vars["tts_template"] = tk.StringVar()
        ttk.Entry(row3, textvariable=self._vars["tts_template"]).pack(side="left", fill="x", expand=True)

        # 2. Hai Profile Âm thanh: Ca mới & Cảnh báo
        profiles_row = ttk.Frame(self.inner)
        profiles_row.pack(fill="x", pady=(0, 10))
        profiles_row.columnconfigure(0, weight=1, uniform="prof")
        profiles_row.columnconfigure(1, weight=1, uniform="prof")

        self._build_profile_card(
            profiles_row, 0, "sound_new_case",
            "🏥 ÂM THANH BÁO CA BỆNH NHÂN MỚI",
            padx=(0, 6),
        )
        self._build_profile_card(
            profiles_row, 1, "sound_warning",
            "🚨 ÂM THANH CẢNH BÁO (LOGOUT / MẤT KẾT NỐI / ƯU TIÊN)",
            padx=(6, 0),
        )

        # 3. Kiểm tra loa & Khung giờ im lặng
        bottom_row = ttk.Frame(self.inner)
        bottom_row.pack(fill="x", pady=(0, 12))
        bottom_row.columnconfigure(0, weight=1, uniform="bot")
        bottom_row.columnconfigure(1, weight=1, uniform="bot")

        # Test loa
        test_box = ttk.LabelFrame(bottom_row, text="🔊 CẤU HÌNH LỆNH KIỂM TRA LOA ('loa')", padding=12)
        test_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        t_row = ttk.Frame(test_box, style="Card.TFrame")
        t_row.pack(fill="x")
        ttk.Label(t_row, text="Thời lượng phát kiểm tra (giây):", style="Card.TLabel").pack(side="left", padx=(0, 8))
        self._vars["test_duration"] = tk.IntVar(value=5)
        ttk.Spinbox(t_row, from_=1, to=60, textvariable=self._vars["test_duration"], width=7).pack(side="left", padx=(0, 12))
        ttk.Button(t_row, text="▶ Test Loa Ngay", command=self._preview_test).pack(side="left")

        # Khung giờ im lặng
        quiet_box = ttk.LabelFrame(bottom_row, text="🌙 KHUNG GIỜ IM LẶNG (QUIET HOURS)", padding=12)
        quiet_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        q1 = ttk.Frame(quiet_box, style="Card.TFrame")
        q1.pack(fill="x", pady=(0, 6))
        self._vars["quiet_hours_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(q1, text="Bật khung giờ im lặng (vd: nghỉ trưa / hết giờ làm)", variable=self._vars["quiet_hours_enabled"]).pack(side="left")

        q2 = ttk.Frame(quiet_box, style="Card.TFrame")
        q2.pack(fill="x", pady=(0, 6))
        ttk.Label(q2, text="Từ (HH:MM):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["quiet_start"] = tk.StringVar(value="12:00")
        ttk.Entry(q2, textvariable=self._vars["quiet_start"], width=8).pack(side="left", padx=(0, 12))
        ttk.Label(q2, text="Đến (HH:MM):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["quiet_end"] = tk.StringVar(value="13:30")
        ttk.Entry(q2, textvariable=self._vars["quiet_end"], width=8).pack(side="left")

        q3 = ttk.Frame(quiet_box, style="Card.TFrame")
        q3.pack(fill="x")
        self._vars["quiet_mute_telegram"] = tk.BooleanVar()
        ttk.Checkbutton(q3, text="Tắt luôn cả tin nhắn Telegram trong khung giờ này", variable=self._vars["quiet_mute_telegram"]).pack(side="left")

        # Nút Lưu & Tắt loa
        btn_row = ttk.Frame(self.inner)
        btn_row.pack(fill="x", pady=(4, 8))
        ttk.Button(btn_row, text="💾 Lưu Cài Đặt Âm Thanh", style="Accent.TButton", command=self.save_to_config).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="🔕 Dừng Nghe Thử", style="Danger.TButton", command=lambda: self.controller.sound.stop()).pack(side="left")

    def _build_profile_card(self, parent, col: int, prefix: str, title: str, padx=(0, 0)) -> None:
        box = ttk.LabelFrame(parent, text=title, padding=12)
        box.grid(row=0, column=col, sticky="nsew", padx=padx)

        style_labels = [label for _, label in SOUND_STYLES]
        self._vars[f"{prefix}_style"] = tk.StringVar()
        self._vars[f"{prefix}_volume"] = tk.IntVar(value=85)
        self._vars[f"{prefix}_duration"] = tk.IntVar(value=60)
        self._vars[f"{prefix}_freq"] = tk.IntVar(value=880)
        self._vars[f"{prefix}_beep_ms"] = tk.IntVar(value=180)
        self._vars[f"{prefix}_interval_ms"] = tk.IntVar(value=400)
        self._vars[f"{prefix}_custom_file"] = tk.StringVar(value="")

        # Kiểu âm thanh
        r = ttk.Frame(box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="Kiểu âm thanh:", style="Card.TLabel", width=16).pack(side="left")
        ttk.Combobox(r, textvariable=self._vars[f"{prefix}_style"], values=style_labels, state="readonly").pack(side="left", fill="x", expand=True)

        # Âm lượng
        r = ttk.Frame(box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="Âm lượng (%):", style="Card.TLabel", width=16).pack(side="left")
        vol_lbl = ttk.Label(r, text="85%", style="Card.TLabel", width=5)
        vol_lbl.pack(side="right")

        def _on_vol(val, lbl=vol_lbl, var=self._vars[f"{prefix}_volume"]):
            v = int(float(val))
            var.set(v)
            lbl.configure(text=f"{v}%")

        scale = ttk.Scale(r, from_=0, to=100, orient="horizontal", command=_on_vol)
        scale.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._vars[f"{prefix}_vol_scale"] = scale
        self._vars[f"{prefix}_vol_lbl"] = vol_lbl

        # Thời lượng kêu (giây)
        r = ttk.Frame(box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="Thời lượng (giây):", style="Card.TLabel", width=16).pack(side="left")
        ttk.Spinbox(r, from_=1, to=3600, increment=5, textvariable=self._vars[f"{prefix}_duration"], width=10).pack(side="left")
        ttk.Label(r, text="  (600s = 10 phút)", style="Muted.TLabel").pack(side="left")

        # Tần số (Hz)
        r = ttk.Frame(box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="Tần số bíp (Hz):", style="Card.TLabel", width=16).pack(side="left")
        ttk.Spinbox(r, from_=200, to=3500, increment=40, textvariable=self._vars[f"{prefix}_freq"], width=10).pack(side="left")
        ttk.Label(r, text="  (Trầm 440 - Cao 1500)", style="Muted.TLabel").pack(side="left")

        # Độ dài tiếng bíp (ms) & Khoảng nghỉ giữa các nhịp (ms)
        r = ttk.Frame(box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="Độ dài tiếng (ms):", style="Card.TLabel", width=16).pack(side="left")
        ttk.Spinbox(r, from_=50, to=1500, increment=25, textvariable=self._vars[f"{prefix}_beep_ms"], width=8).pack(side="left", padx=(0, 10))
        ttk.Label(r, text="Nghỉ (ms):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        ttk.Spinbox(r, from_=50, to=5000, increment=50, textvariable=self._vars[f"{prefix}_interval_ms"], width=8).pack(side="left")

        # Chọn file âm thanh riêng
        r = ttk.Frame(box, style="Card.TFrame")
        r.pack(fill="x", pady=3)
        ttk.Label(r, text="File riêng:", style="Card.TLabel", width=16).pack(side="left")
        ttk.Entry(r, textvariable=self._vars[f"{prefix}_custom_file"]).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Button(r, text="📂 Chọn", width=7, command=lambda p=prefix: self._browse_audio(p)).pack(side="right")

        # Nút nghe thử 4 giây
        r = ttk.Frame(box, style="Card.TFrame")
        r.pack(fill="x", pady=(8, 0))
        ttk.Button(r, text="▶ Nghe thử kiểu này (4s)", style="Success.TButton", command=lambda p=prefix: self._preview_profile(p)).pack(side="left")

    def _browse_audio(self, prefix: str) -> None:
        path = filedialog.askopenfilename(
            title="Chọn file âm thanh thông báo",
            filetypes=[("File âm thanh", "*.wav *.mp3 *.ogg"), ("Tất cả file", "*.*")],
        )
        if path:
            self._vars[f"{prefix}_custom_file"].set(path)
            self._vars[f"{prefix}_style"].set(STYLE_KEY_TO_LABEL["custom_file"])

    def _collect_profile(self, prefix: str) -> Dict[str, Any]:
        style_label = self._vars[f"{prefix}_style"].get()
        return {
            "style": STYLE_LABEL_TO_KEY.get(style_label, "hospital_chime"),
            "volume": int(self._vars[f"{prefix}_volume"].get()),
            "duration_sec": max(1, int(self._vars[f"{prefix}_duration"].get())),
            "freq_hz": max(200, min(3500, int(self._vars[f"{prefix}_freq"].get()))),
            "beep_ms": max(50, min(1500, int(self._vars[f"{prefix}_beep_ms"].get()))),
            "interval_ms": max(50, min(5000, int(self._vars[f"{prefix}_interval_ms"].get()))),
            "custom_file": self._vars[f"{prefix}_custom_file"].get().strip(),
        }

    def _preview_profile(self, prefix: str) -> None:
        try:
            prof = self._collect_profile(prefix)
            self.controller.sound.trigger_profile(
                profile=prof,
                duration_override=4.0,
                escalating=False,
                label="Nghe thử âm thanh",
                force=True,
            )
            self.controller.notify_ui_refresh("state")
        except Exception as e:
            messagebox.showerror("Lỗi tham số", f"Vui lòng kiểm tra lại giá trị số:\n{e}")

    def _preview_test(self) -> None:
        try:
            prof = self._collect_profile("sound_new_case")
            dur = max(1, int(self._vars["test_duration"].get()))
            self.controller.sound.trigger_profile(prof, duration_override=dur, label="Test loa", force=True)
            self.controller.notify_ui_refresh("state")
        except Exception as e:
            messagebox.showerror("Lỗi tham số", str(e))

    def _test_tts(self) -> None:
        tpl = self._vars["tts_template"].get().strip() or "Có bệnh nhân mới: {name}"
        sample = tpl.format(
            name="Nguyễn Văn An",
            age="42",
            indication="Siêu âm ổ bụng tổng quát",
            diagnosis="Đau bụng",
            doctor="Bác sĩ Hùng",
        )
        self.controller.sound.speak_text(sample, rate=int(self._vars["tts_rate"].get()))
        self.controller.log(f"🗣️ Đang đọc thử: {sample}", "INFO")

    def load_from_config(self) -> None:
        cfg = self.controller.config.get_all()
        self._vars["sound_enabled"].set(bool(cfg.get("sound_enabled", True)))
        self._vars["sound_schedule_mode"].set(str(cfg.get("sound_schedule_mode", "always")))
        self._vars["sound_active_start"].set(str(cfg.get("sound_active_start", "22:00")))
        self._vars["sound_active_end"].set(str(cfg.get("sound_active_end", "06:30")))
        self._vars["escalating_volume"].set(bool(cfg.get("escalating_volume", False)))
        self._vars["tts_enabled"].set(bool(cfg.get("tts_enabled", False)))
        self._vars["tts_rate"].set(int(cfg.get("tts_rate", 165)))
        self._vars["tts_template"].set(str(cfg.get("tts_template", "")))
        self._vars["test_duration"].set(int(cfg.get("sound_test", {}).get("duration_sec", 5)))

        self._vars["quiet_hours_enabled"].set(bool(cfg.get("quiet_hours_enabled", False)))
        self._vars["quiet_start"].set(str(cfg.get("quiet_start", "12:00")))
        self._vars["quiet_end"].set(str(cfg.get("quiet_end", "13:30")))
        self._vars["quiet_mute_telegram"].set(bool(cfg.get("quiet_mute_telegram", False)))

        for prefix in ("sound_new_case", "sound_warning"):
            prof = cfg.get(prefix, {})
            style_key = prof.get("style", "hospital_chime")
            self._vars[f"{prefix}_style"].set(STYLE_KEY_TO_LABEL.get(style_key, STYLE_KEY_TO_LABEL["hospital_chime"]))
            vol = int(prof.get("volume", 85))
            self._vars[f"{prefix}_volume"].set(vol)
            self._vars[f"{prefix}_vol_scale"].set(vol)
            self._vars[f"{prefix}_vol_lbl"].configure(text=f"{vol}%")
            self._vars[f"{prefix}_duration"].set(int(prof.get("duration_sec", 60)))
            self._vars[f"{prefix}_freq"].set(int(prof.get("freq_hz", 880)))
            self._vars[f"{prefix}_beep_ms"].set(int(prof.get("beep_ms", 180)))
            self._vars[f"{prefix}_interval_ms"].set(int(prof.get("interval_ms", 400)))
            self._vars[f"{prefix}_custom_file"].set(str(prof.get("custom_file", "")))

    def save_to_config(self) -> None:
        try:
            updates = {
                "sound_enabled": bool(self._vars["sound_enabled"].get()),
                "sound_schedule_mode": str(self._vars["sound_schedule_mode"].get()),
                "sound_active_start": self._vars["sound_active_start"].get().strip() or "22:00",
                "sound_active_end": self._vars["sound_active_end"].get().strip() or "06:30",
                "escalating_volume": bool(self._vars["escalating_volume"].get()),
                "tts_enabled": bool(self._vars["tts_enabled"].get()),
                "tts_rate": int(self._vars["tts_rate"].get()),
                "tts_template": self._vars["tts_template"].get().strip(),
                "sound_new_case": self._collect_profile("sound_new_case"),
                "sound_warning": self._collect_profile("sound_warning"),
                "sound_test": {"duration_sec": max(1, int(self._vars["test_duration"].get()))},
                "quiet_hours_enabled": bool(self._vars["quiet_hours_enabled"].get()),
                "quiet_start": self._vars["quiet_start"].get().strip(),
                "quiet_end": self._vars["quiet_end"].get().strip(),
                "quiet_mute_telegram": bool(self._vars["quiet_mute_telegram"].get()),
            }
            self.controller.config.update(updates, save_now=True)
            self.controller.log("💾 Đã lưu toàn bộ cấu hình âm thanh!", "SUCCESS")
            self.controller.notify_ui_refresh("state")
            messagebox.showinfo("Đã lưu", "Cấu hình âm thanh đã được lưu và áp dụng ngay lập tức!")
        except Exception as e:
            messagebox.showerror("Lỗi lưu cấu hình", f"Vui lòng kiểm tra lại các giá trị nhập vào:\n{e}")
