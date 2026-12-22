"""Điểm khởi chạy chính của phần mềm Ping Siêu Âm 4D (Giao diện Tkinter)."""

import os
import sys
import traceback
from tkinter import messagebox

# Đảm bảo import được package 'app' dù chạy từ thư mục nào
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.config_manager import ConfigManager
from app.gui.main_window import MainWindow
from app.monitor_server import MonitorController


def run_app() -> None:
    try:
        config = ConfigManager()
        controller = MonitorController(config)
        window = MainWindow(config, controller)
        window.run()
    except Exception as e:
        err = traceback.format_exc()
        try:
            messagebox.showerror("Lỗi khởi động Ping Siêu Âm 4D", f"{e}\n\n{err}")
        except Exception:
            print(err)


if __name__ == "__main__":
    run_app()
