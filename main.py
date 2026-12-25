"""Điểm khởi chạy chính của phần mềm Ping Siêu Âm / Phòng Trực (Giao diện Tkinter).ok""" 

import atexit
import os
import signal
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
    controller = None
    try:
        config = ConfigManager()
        controller = MonitorController(config)

        def _cleanup_on_exit():
            if controller is not None:
                try:
                    controller.stop()
                except Exception:
                    pass

        atexit.register(_cleanup_on_exit)

        def _handle_sig(_sig, _frame):
            _cleanup_on_exit()
            os._exit(0)

        try:
            signal.signal(signal.SIGINT, _handle_sig)
            signal.signal(signal.SIGTERM, _handle_sig)
        except Exception:
            pass

        window = MainWindow(config, controller)
        window.run()
        _cleanup_on_exit()
    except Exception as e:
        err = traceback.format_exc()
        try:
            messagebox.showerror("Lỗi khởi động phần mềm", f"{e}\n\n{err}")
        except Exception:
            print(err)
    finally:
        if controller is not None:
            try:
                controller.stop()
            except Exception:
                pass
        # Đảm bảo thoát sạch 100%, không còn thread âm thanh/mạng treo ngầm sau khi đóng cửa sổ
        os._exit(0)


if __name__ == "__main__":
    run_app()
