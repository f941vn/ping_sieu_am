"""Đồng bộ ĐẨY mã nguồn & toàn bộ cài đặt (Telegram, loa, lịch, máy chọn...) lên GitHub."""

import os
import subprocess
import sys
import time
from typing import List, Tuple

REPO_URL = "https://github.com/f941vn/ping_sieu_am.git"
BRANCH = "main"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def run_git(args: List[str], check: bool = False) -> Tuple[int, str, str]:
    res = subprocess.run(
        ["git"] + args,
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or res.stdout.strip() or f"Lỗi git {' '.join(args)}")
    return res.returncode, res.stdout.strip(), res.stderr.strip()


def ensure_repo_and_remote() -> None:
    if not os.path.isdir(os.path.join(BASE_DIR, ".git")):
        print("-> Chưa khởi tạo Git, đang khởi tạo kho mới...")
        run_git(["init", "-b", BRANCH], check=True)

    code, out, _ = run_git(["remote", "get-url", "origin"])
    if code != 0 or not out:
        run_git(["remote", "add", "origin", REPO_URL], check=True)
    elif out.rstrip("/") != REPO_URL.rstrip("/"):
        print(f"-> Đang cập nhật địa chỉ GitHub về: {REPO_URL}")
        run_git(["remote", "set-url", "origin", REPO_URL], check=True)

    _, uname, _ = run_git(["config", "user.name"])
    if not uname:
        run_git(["config", "user.name", "f941vn"])
    _, uemail, _ = run_git(["config", "user.email"])
    if not uemail:
        run_git(["config", "user.email", "f941vn@users.noreply.github.com"])


def export_settings_snapshot() -> None:
    """Xuất toàn bộ cài đặt trong database.db ra settings_sync.json để đồng bộ sạch giữa các máy."""
    if "--no-settings" in sys.argv:
        return
    try:
        from app.config_manager import ConfigManager
        cfg = ConfigManager()
        out_path = cfg.export_settings_json(os.path.join(BASE_DIR, "settings_sync.json"))
        print(f"[OK] Đã xuất toàn bộ cài đặt (Telegram, loa, lịch, máy chọn...) -> {os.path.basename(out_path)}")
    except Exception as e:
        print(f"[CẢNH BÁO] Không xuất được settings_sync.json: {e}")


def pause_if_interactive() -> None:
    if "--no-pause" not in sys.argv and sys.stdin and sys.stdin.isatty():
        input("\nNhấn Enter để đóng cửa sổ...")


def main() -> int:
    print("=" * 64)
    print("  ĐẨY MÃ NGUỒN & CÀI ĐẶT LÊN GITHUB — PING SIÊU ÂM / PHÒNG TRỰC")
    print("=" * 64)
    print(f"Thư mục : {BASE_DIR}")
    print(f"GitHub  : {REPO_URL} (nhánh: {BRANCH})\n")
    print("Lưu ý: Hãy chuyển repository GitHub sang PRIVATE để bảo vệ token Telegram & cài đặt!\n")

    try:
        code, ver, _ = run_git(["--version"])
        if code != 0:
            raise FileNotFoundError()
        print(f"[OK] {ver}")
    except Exception:
        print("[LỖI] Máy chưa cài Git hoặc chưa thêm Git vào PATH.")
        pause_if_interactive()
        return 1

    try:
        ensure_repo_and_remote()
    except Exception as e:
        print(f"[LỖI] Không thể thiết lập kho Git: {e}")
        pause_if_interactive()
        return 1

    # Xuất toàn bộ cài đặt ra settings_sync.json trước khi commit
    export_settings_snapshot()

    _, status_out, _ = run_git(["status", "-s"])
    if not status_out:
        print("\nKhông có thay đổi mới nào cần commit.")
        code, _, err = run_git(["push", "-u", "origin", BRANCH])
        if code == 0:
            print("[OK] Mã nguồn và cài đặt trên GitHub đã được đồng bộ đầy đủ!")
            pause_if_interactive()
            return 0
        print(f"[LỖI] Không đẩy được lên GitHub: {err}")
        pause_if_interactive()
        return 1

    print("\nCác tệp tin thay đổi sẽ được đẩy lên (file database.db nhị phân vẫn giữ cục bộ):")
    for line in status_out.splitlines():
        print("  ", line)

    # Chặn đẩy file database.db nhị phân (dễ hỏng khi merge)
    for line in status_out.splitlines():
        low = line.lower()
        if "database.db" in low or low.endswith("config.json"):
            print("\n[CẢNH BÁO] Phát hiện file database.db / config.json bị track! Kiểm tra .gitignore trước khi đẩy.")
            pause_if_interactive()
            return 1

    msg = ""
    if "-m" in sys.argv:
        idx = sys.argv.index("-m")
        if idx + 1 < len(sys.argv):
            msg = sys.argv[idx + 1].strip()
    elif "--yes" not in sys.argv and sys.stdin and sys.stdin.isatty():
        msg = input("\nNhập ghi chú cập nhật (nhấn Enter để dùng ngày giờ tự động): ").strip()

    if not msg:
        msg = f"Dong bo code & cai dat {time.strftime('%d/%m/%Y %H:%M')}"

    print("\n-> Đang đóng gói thay đổi...")
    code, _, err = run_git(["add", "-A"])
    if code != 0:
        print(f"[LỖI] git add thất bại: {err}")
        pause_if_interactive()
        return 1

    code, out, err = run_git(["commit", "-m", msg])
    if code != 0:
        print(f"[LỖI] git commit thất bại: {err or out}")
        pause_if_interactive()
        return 1
    print(f"[OK] Đã tạo bản lưu: {msg}")

    print("-> Đang đẩy lên GitHub...")
    code, out, err = run_git(["push", "-u", "origin", BRANCH])
    if code == 0:
        print("\n[THÀNH CÔNG] Đã đẩy toàn bộ mã nguồn & settings_sync.json lên GitHub!")
        print("Trên máy khác, chỉ cần chạy 'python sync_pull.py' để nhận đủ code + cài đặt Telegram!")
        pause_if_interactive()
        return 0

    print(f"\n[LỖI] Đẩy lên GitHub thất bại: {err or out}")
    print("Gợi ý: Nếu GitHub có bản mới hơn, chạy 'sync_pull.py' trước rồi chạy lại 'sync_push.py'.")
    pause_if_interactive()
    return 1


if __name__ == "__main__":
    sys.exit(main())
