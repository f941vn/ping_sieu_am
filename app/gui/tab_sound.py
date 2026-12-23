"""Tab 3: Phòng Thu Âm Thanh — Tùy chỉnh chi tiết kiểu âm, tần số, nhịp, âm lượng, file riêng, TTS và Giờ im lặng."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict

from app.gui.widgets import RoundedButton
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

    def _bind_mousewheel(self, _widget) -> None:
        def _is_descendant(w) -> bool:
            cur = w
            while cur is not None:
                if cur is self:
                    return True
                cur = getattr(cur, "master", None)
            return False

        def _on_wheel(event):
            if _is_descendant(event.widget):
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.canvas.bind_all("<MouseWheel>", _on_wheel, add="+")

    def _build_ui(self) -> None:
        # 0. Lịch phát loa theo nhiều khung giờ (buổi trưa, buổi tối, trực đêm...)
        sched_box = ttk.LabelFrame(self.inner, text="LỊCH PHÁT LOA (HỖ TRỢ 3 KHUNG GIỜ LINH HOẠT)", padding=12)
        sched_box.pack(fill="x", pady=(0, 10))

        self._vars["sound_schedule_mode"] = tk.StringVar(value="always")
        self._sound_win_vars = []

        s1 = ttk.Frame(sched_box, style="Card.TFrame")
        s1.pack(fill="x", pady=(0, 4))
        ttk.Radiobutton(
            s1,
            text="Phát loa cả ngày (trừ các khung giờ im lặng bên dưới)",
            variable=self._vars["sound_schedule_mode"],
            value="always",
        ).pack(side="left")

        s2 = ttk.Frame(sched_box, style="Card.TFrame")
        s2.pack(fill="x", pady=(2, 4))
        ttk.Radiobutton(
            s2,
            text="Chỉ phát loa trong các khung giờ đã tích chọn:",
            variable=self._vars["sound_schedule_mode"],
            value="active_windows",
        ).pack(side="left")

        win_labels = ["Khung 1 (vd: Trưa):", "Khung 2 (vd: Đêm):", "Khung 3 (Tùy chọn):"]
        for i in range(3):
            row = ttk.Frame(sched_box, style="Card.TFrame")
            row.pack(fill="x", pady=2, padx=(22, 0))
            en_var = tk.BooleanVar(value=(i < 2))
            st_var = tk.StringVar(value="11:30" if i == 0 else ("22:00" if i == 1 else "17:30"))
            ed_var = tk.StringVar(value="13:30" if i == 0 else ("06:30" if i == 1 else "22:00"))
            self._sound_win_vars.append((en_var, st_var, ed_var))
            ttk.Checkbutton(row, text=win_labels[i], variable=en_var, width=20).pack(side="left")
            ttk.Label(row, text="Từ:", style="Card.TLabel").pack(side="left", padx=(6, 4))
            ttk.Entry(row, textvariable=st_var, width=8).pack(side="left", padx=(0, 14))
            ttk.Label(row, text="Đến:", style="Card.TLabel").pack(side="left", padx=(0, 4))
            ttk.Entry(row, textvariable=ed_var, width=8).pack(side="left")

        ttk.Label(
            sched_box,
            text="Hỗ trợ khung giờ qua nửa đêm (vd: 22:00 đến 06:30). Định dạng 24 giờ HH:MM.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        # 1. Cài đặt âm thanh chung & Giọng nói TTS
        gen_box = ttk.LabelFrame(self.inner, text="CÀI ĐẶT ÂM THANH CHUNG & GIỌNG ĐỌC (TTS)", padding=12)
        gen_box.pack(fill="x", pady=(0, 10))

        row1 = ttk.Frame(gen_box, style="Card.TFrame")
        row1.pack(fill="x", pady=(0, 6))

        self._vars["sound_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(row1, text="Bật âm thanh cảnh báo trên loa PC", variable=self._vars["sound_enabled"]).pack(side="left", padx=(0, 18))

        self._vars["escalating_volume"] = tk.BooleanVar()
        ttk.Checkbutton(row1, text="Âm lượng tăng dần (êm lúc đầu, to dần)", variable=self._vars["escalating_volume"]).pack(side="left")

        row1b = ttk.Frame(gen_box, style="Card.TFrame")
        row1b.pack(fill="x", pady=(0, 6))
        ttk.Label(row1b, text="Thời lượng chế độ loa ngắn (giây):", style="Card.TLabel").pack(side="left", padx=(0, 6))
        self._vars["sound_short_duration_sec"] = tk.IntVar(value=5)
        ttk.Spinbox(row1b, from_=1, to=60, textvariable=self._vars["sound_short_duration_sec"], width=6).pack(side="left", padx=(0, 14))
        self._vars["priority_keep_new_case_duration"] = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            row1b,
            text="Ca ưu tiên kêu tối thiểu bằng thời lượng Ca mới (khi ở chế độ liên tục)",
            variable=self._vars["priority_keep_new_case_duration"],
        ).pack(side="left")

        row2 = ttk.Frame(gen_box, style="Card.TFrame")
        row2.pack(fill="x", pady=(0, 6))

        self._vars["tts_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(row2, text="🗣️ Đọc tên & chỉ định bệnh nhân bằng giọng nói tiếng Việt", variable=self._vars["tts_enabled"]).pack(side="left", padx=(0, 12))

        ttk.Label(row2, text="Tốc độ đọc:", style="Card.TLabel").pack(side="left", padx=(6, 4))
        self._vars["tts_rate"] = tk.IntVar(value=165)
        sp_rate = ttk.Spinbox(row2, from_=100, to=260, increment=5, textvariable=self._vars["tts_rate"], width=6)
        sp_rate.pack(side="left", padx=(0, 6))
        self._lbl_tts_speed = ttk.Label(row2, text="(1.00×)", style="Muted.TLabel", width=8)
        self._lbl_tts_speed.pack(side="left", padx=(0, 8))
        self._vars["tts_rate"].trace_add("write", lambda *_: self._refresh_tts_speed_label())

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

        # 2b. Tự tắt chuông & âm thanh xác nhận khi ca bệnh biến mất (đã làm / bị hủy)
        vanish_box = ttk.LabelFrame(
            self.inner,
            text="TỰ TẮT CHUÔNG KHI CA BIẾN MẤT (ĐÃ LÀM / BÁC SĨ ĐÃ XÓA CHỈ ĐỊNH)",
            padding=12,
        )
        vanish_box.pack(fill="x", pady=(0, 10))

        v1 = ttk.Frame(vanish_box, style="Card.TFrame")
        v1.pack(fill="x", pady=(0, 4))
        self._vars["auto_stop_on_vanish"] = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            v1,
            text="Tự động tắt chuông khi ca vừa báo không còn trong danh sách chờ",
            variable=self._vars["auto_stop_on_vanish"],
        ).pack(side="left", padx=(0, 20))

        ttk.Label(v1, text="Số lượt quét xác nhận:", style="Card.TLabel").pack(side="left", padx=(0, 4))
        self._vars["vanish_confirm_scans"] = tk.IntVar(value=1)
        ttk.Spinbox(v1, from_=1, to=5, textvariable=self._vars["vanish_confirm_scans"], width=5).pack(side="left")

        v2 = ttk.Frame(vanish_box, style="Card.TFrame")
        v2.pack(fill="x", pady=(0, 6))
        self._vars["vanish_sound_enabled"] = tk.BooleanVar(value=True)
        self._vars["vanish_notify_telegram"] = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            v2,
            text="Phát 1 tiếng xác nhận nhẹ nhàng ('bính boong') khi tự tắt chuông",
            variable=self._vars["vanish_sound_enabled"],
        ).pack(side="left", padx=(0, 20))
        ttk.Checkbutton(
            v2,
            text="Gửi tin báo Telegram khi ca rời danh sách chờ",
            variable=self._vars["vanish_notify_telegram"],
        ).pack(side="left")

        style_labels = [label for _, label in SOUND_STYLES]
        self._vars["vanish_style"] = tk.StringVar()
        self._vars["vanish_volume"] = tk.IntVar(value=65)
        self._vars["vanish_custom_file"] = tk.StringVar(value="")

        v3 = ttk.Frame(vanish_box, style="Card.TFrame")
        v3.pack(fill="x", pady=3)
        ttk.Label(v3, text="Âm thanh xác nhận:", style="Card.TLabel", width=18).pack(side="left")
        ttk.Combobox(v3, textvariable=self._vars["vanish_style"], values=style_labels, state="readonly").pack(side="left", fill="x", expand=True, padx=(0, 14))
        ttk.Label(v3, text="Âm lượng (%):", style="Card.TLabel").pack(side="left", padx=(0, 4))
        v_vol_lbl = ttk.Label(v3, text="65%", style="Card.TLabel", width=5)
        v_vol_lbl.pack(side="right")

        def _on_v_vol(val, lbl=v_vol_lbl, var=self._vars["vanish_volume"]):
            iv = int(float(val))
            var.set(iv)
            lbl.configure(text=f"{iv}%")

        v_scale = ttk.Scale(v3, from_=0, to=100, orient="horizontal", length=140, command=_on_v_vol)
        v_scale.pack(side="left", padx=(0, 6))
        self._vars["vanish_vol_scale"] = v_scale
        self._vars["vanish_vol_lbl"] = v_vol_lbl

        v4 = ttk.Frame(vanish_box, style="Card.TFrame")
        v4.pack(fill="x", pady=(4, 0))
        ttk.Label(v4, text="File riêng (nếu chọn):", style="Card.TLabel", width=18).pack(side="left")
        ttk.Entry(v4, textvariable=self._vars["vanish_custom_file"]).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(v4, text="Chọn file", width=10, command=self._browse_vanish_audio).pack(side="left", padx=(0, 8))
        ttk.Button(v4, text="Nghe thử (1 lần)", style="Success.TButton", command=self._preview_vanish).pack(side="right")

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

        # Khung giờ im lặng (2 khung giờ độc lập)
        quiet_box = ttk.LabelFrame(bottom_row, text="KHUNG GIỜ IM LẶNG (2 KHUNG ĐỘC LẬP)", padding=12)
        quiet_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        q1 = ttk.Frame(quiet_box, style="Card.TFrame")
        q1.pack(fill="x", pady=(0, 6))
        self._vars["quiet_hours_enabled"] = tk.BooleanVar()
        ttk.Checkbutton(q1, text="Bật khung giờ im lặng", variable=self._vars["quiet_hours_enabled"]).pack(side="left")

        self._quiet_win_vars = []
        for i in range(2):
            qr = ttk.Frame(quiet_box, style="Card.TFrame")
            qr.pack(fill="x", pady=2)
            en_var = tk.BooleanVar(value=(i == 0))
            st_var = tk.StringVar(value="12:00" if i == 0 else "22:00")
            ed_var = tk.StringVar(value="13:30" if i == 0 else "06:00")
            self._quiet_win_vars.append((en_var, st_var, ed_var))
            ttk.Checkbutton(qr, text=f"Im lặng {i + 1}:", variable=en_var, width=12).pack(side="left")
            ttk.Label(qr, text="Từ:", style="Card.TLabel").pack(side="left", padx=(4, 4))
            ttk.Entry(qr, textvariable=st_var, width=7).pack(side="left", padx=(0, 10))
            ttk.Label(qr, text="Đến:", style="Card.TLabel").pack(side="left", padx=(0, 4))
            ttk.Entry(qr, textvariable=ed_var, width=7).pack(side="left")

        q3 = ttk.Frame(quiet_box, style="Card.TFrame")
        q3.pack(fill="x", pady=(4, 0))
        self._vars["quiet_mute_telegram"] = tk.BooleanVar()
        ttk.Checkbutton(q3, text="Tắt cả tin nhắn Telegram trong giờ im lặng", variable=self._vars["quiet_mute_telegram"]).pack(side="left")

        # Nút Lưu & Tắt loa cân đối bằng nhau
        btn_row = tk.Frame(self.inner, bg=self.palette["bg"])
        btn_row.pack(fill="x", pady=(8, 12))
        btn_row.columnconfigure(0, weight=1, uniform="snd_btn")
        btn_row.columnconfigure(1, weight=1, uniform="snd_btn")
        RoundedButton(
            btn_row, text="Lưu cài đặt âm thanh", command=self.save_to_config,
            bg_color=self.palette["accent"], hover_color=self.palette["accent_hover"], fg_color="#ffffff",
            parent_bg=self.palette["bg"], width=220, height=44, radius=12, font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        RoundedButton(
            btn_row, text="Dừng nghe thử", command=lambda: self.controller.sound.stop(),
            bg_color=self.palette["danger"], hover_color=self.palette["danger_dark"], fg_color="#ffffff",
            parent_bg=self.palette["bg"], width=220, height=44, radius=12, font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=1, sticky="ew", padx=(8, 0))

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

    def _browse_vanish_audio(self) -> None:
        path = filedialog.askopenfilename(
            title="Chọn file âm thanh xác nhận ca đã xong / bị hủy",
            filetypes=[("File âm thanh", "*.wav *.mp3 *.ogg"), ("Tất cả file", "*.*")],
        )
        if path:
            self._vars["vanish_custom_file"].set(path)
            self._vars["vanish_style"].set(STYLE_KEY_TO_LABEL["custom_file"])

    def _collect_vanish_profile(self) -> Dict[str, Any]:
        return {
            "style": STYLE_LABEL_TO_KEY.get(self._vars["vanish_style"].get(), "game_clear"),
            "volume": int(self._vars["vanish_volume"].get()),
            "duration_sec": 2,
            "freq_hz": 784,
            "beep_ms": 180,
            "interval_ms": 300,
            "custom_file": self._vars["vanish_custom_file"].get().strip(),
        }

    def _preview_vanish(self) -> None:
        self.controller.sound.play_once_profile(
            self._collect_vanish_profile(),
            label="Nghe thử âm báo ca xong/hủy",
            force=True,
        )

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

    def _refresh_tts_speed_label(self) -> None:
        if not hasattr(self, "_lbl_tts_speed"):
            return
        try:
            r = max(100, min(260, int(self._vars["tts_rate"].get())))
            spd = max(0.60, min(1.85, r / 165.0))
            self._lbl_tts_speed.configure(text=f"({spd:.2f}×)")
        except Exception:
            pass

    def _test_tts(self) -> None:
        tpl = self._vars["tts_template"].get().strip() or "Có bệnh nhân mới: {name}"
        sample = tpl.format(
            name="Nguyễn Văn An",
            age="42",
            indication="Siêu âm ổ bụng tổng quát",
            diagnosis="Đau bụng",
            doctor="Bác sĩ Hùng",
        )
        rate = max(100, min(260, int(self._vars["tts_rate"].get())))
        spd = max(0.60, min(1.85, rate / 165.0))
        self.controller.sound.speak_text(sample, rate=rate)
        self.controller.log(f"🗣️ Đang đọc thử (tốc độ {rate} ≈ {spd:.2f}×): {sample}", "INFO")

    def load_from_config(self) -> None:
        cfg = self.controller.config.get_all()
        self._vars["sound_enabled"].set(bool(cfg.get("sound_enabled", True)))
        mode = str(cfg.get("sound_schedule_mode", "always"))
        self._vars["sound_schedule_mode"].set("active_windows" if mode in ("active_window", "active_windows") else "always")
        self._vars["sound_short_duration_sec"].set(int(cfg.get("sound_short_duration_sec", 5)))
        self._vars["priority_keep_new_case_duration"].set(bool(cfg.get("priority_keep_new_case_duration", True)))

        s_wins = self.controller.config._normalize_windows(
            cfg.get("sound_active_windows"),
            str(cfg.get("sound_active_start", "22:00")),
            str(cfg.get("sound_active_end", "06:30")),
            3,
        )
        for i, (en_v, st_v, ed_v) in enumerate(self._sound_win_vars):
            en_v.set(bool(s_wins[i].get("enabled", False)))
            st_v.set(str(s_wins[i].get("start", "00:00")))
            ed_v.set(str(s_wins[i].get("end", "00:00")))

        self._vars["escalating_volume"].set(bool(cfg.get("escalating_volume", False)))
        self._vars["tts_enabled"].set(bool(cfg.get("tts_enabled", False)))
        self._vars["tts_rate"].set(int(cfg.get("tts_rate", 165)))
        self._refresh_tts_speed_label()
        self._vars["tts_template"].set(str(cfg.get("tts_template", "")))
        self._vars["test_duration"].set(int(cfg.get("sound_test", {}).get("duration_sec", 5)))

        self._vars["quiet_hours_enabled"].set(bool(cfg.get("quiet_hours_enabled", False)))
        q_wins = self.controller.config._normalize_windows(
            cfg.get("quiet_windows"),
            str(cfg.get("quiet_start", "12:00")),
            str(cfg.get("quiet_end", "13:30")),
            2,
        )
        for i, (en_v, st_v, ed_v) in enumerate(self._quiet_win_vars):
            en_v.set(bool(q_wins[i].get("enabled", False)))
            st_v.set(str(q_wins[i].get("start", "00:00")))
            ed_v.set(str(q_wins[i].get("end", "00:00")))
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

        self._vars["auto_stop_on_vanish"].set(bool(cfg.get("auto_stop_on_vanish", True)))
        self._vars["vanish_sound_enabled"].set(bool(cfg.get("vanish_sound_enabled", True)))
        self._vars["vanish_notify_telegram"].set(bool(cfg.get("vanish_notify_telegram", False)))
        self._vars["vanish_confirm_scans"].set(int(cfg.get("vanish_confirm_scans", 1)))
        v_prof = cfg.get("sound_vanish", {})
        v_style_key = v_prof.get("style", "game_clear")
        self._vars["vanish_style"].set(STYLE_KEY_TO_LABEL.get(v_style_key, STYLE_KEY_TO_LABEL["game_clear"]))
        v_vol = int(v_prof.get("volume", 65))
        self._vars["vanish_volume"].set(v_vol)
        self._vars["vanish_vol_scale"].set(v_vol)
        self._vars["vanish_vol_lbl"].configure(text=f"{v_vol}%")
        self._vars["vanish_custom_file"].set(str(v_prof.get("custom_file", "")))

    def sync_quick_flags(self) -> None:
        """Chỉ đồng bộ cờ bật/tắt loa từ Trang Chính mà không ghi đè các ô người dùng đang chỉnh."""
        if "sound_enabled" in self._vars:
            self._vars["sound_enabled"].set(bool(self.controller.config.get("sound_enabled", True)))

    def save_to_config(self, silent: bool = False) -> None:
        try:
            sound_wins = [
                {"enabled": bool(en.get()), "start": st.get().strip() or "00:00", "end": ed.get().strip() or "00:00"}
                for en, st, ed in self._sound_win_vars
            ]
            quiet_wins = [
                {"enabled": bool(en.get()), "start": st.get().strip() or "00:00", "end": ed.get().strip() or "00:00"}
                for en, st, ed in self._quiet_win_vars
            ]
            updates = {
                "sound_enabled": bool(self._vars["sound_enabled"].get()),
                "sound_schedule_mode": str(self._vars["sound_schedule_mode"].get()),
                "sound_active_windows": sound_wins,
                "sound_active_start": sound_wins[0]["start"],
                "sound_active_end": sound_wins[0]["end"],
                "sound_short_duration_sec": max(1, min(60, int(self._vars["sound_short_duration_sec"].get()))),
                "priority_keep_new_case_duration": bool(self._vars["priority_keep_new_case_duration"].get()),
                "escalating_volume": bool(self._vars["escalating_volume"].get()),
                "tts_enabled": bool(self._vars["tts_enabled"].get()),
                "tts_rate": int(self._vars["tts_rate"].get()),
                "tts_template": self._vars["tts_template"].get().strip(),
                "sound_new_case": self._collect_profile("sound_new_case"),
                "sound_warning": self._collect_profile("sound_warning"),
                "sound_test": {"duration_sec": max(1, int(self._vars["test_duration"].get()))},
                "quiet_hours_enabled": bool(self._vars["quiet_hours_enabled"].get()),
                "quiet_windows": quiet_wins,
                "quiet_start": quiet_wins[0]["start"],
                "quiet_end": quiet_wins[0]["end"],
                "quiet_mute_telegram": bool(self._vars["quiet_mute_telegram"].get()),
                "auto_stop_on_vanish": bool(self._vars["auto_stop_on_vanish"].get()),
                "vanish_sound_enabled": bool(self._vars["vanish_sound_enabled"].get()),
                "vanish_notify_telegram": bool(self._vars["vanish_notify_telegram"].get()),
                "vanish_confirm_scans": max(1, min(5, int(self._vars["vanish_confirm_scans"].get()))),
                "sound_vanish": self._collect_vanish_profile(),
            }
            self.controller.config.update(updates, save_now=True)
            self.controller.notify_ui_refresh("state")
            if not silent:
                self.controller.log("💾 Đã lưu toàn bộ cấu hình âm thanh!", "SUCCESS")
                messagebox.showinfo("Đã lưu", "Cấu hình âm thanh đã được lưu vào database.db & settings_sync.json!")
        except Exception as e:
            if not silent:
                messagebox.showerror("Lỗi lưu cấu hình", f"Vui lòng kiểm tra lại các giá trị nhập vào:\n{e}")
