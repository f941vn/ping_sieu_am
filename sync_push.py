"""Đồng bộ ĐẨY mã nguồn từ máy hiện tại lên GitHub (thay thế mọi lệnh Git phức tạp)."""

import os
import subprocess
import sys
import time
from typing import List, Tuple

REPO_URL = "https://github.com/f941vn/ping_sieu_am.git"
BRANCH = "main"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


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


def pause_if_interactive() -> None:
    if "--no-pause" not in sys.argv and sys.stdin and sys.stdin.isatty():
        input("\nNhấn Enter để đóng cửa sổ...")


def main() -> int:
    print("=" * 60)
    print("  ĐẨY MÃ NGUỒN LÊN GITHUB — PING SIÊU ÂM / PHÒNG TRỰC")
    print("=" * 60)
    print(f"Thư mục : {BASE_DIR}")
    print(f"GitHub  : {REPO_URL} (nhánh: {BRANCH})\n")

    # 1. Kiểm tra git
    try:
        code, ver, _ = run_git(["--version"])
        if code != 0:
            raise FileNotFoundError()
        print(f"[OK] {ver}")
    except Exception:
        print("[LỖI] Máy chưa cài Git hoặc chưa thêm Git vào PATH.")
        print("      Tải Git tại: https://git-scm.com/download/win")
        pause_if_interactive()
        return 1

    # 2. Đảm bảo repo & remote
    try:
        ensure_repo_and_remote()
    except Exception as e:
        print(f"[LỖI] Không thể thiết lập kho Git: {e}")
        pause_if_interactive()
        return 1

    # 3. Kiểm tra an toàn file nhạy cảm
    _, status_out, _ = run_git(["status", "-s"])
    if not status_out:
        print("\nKhông có thay đổi mới nào cần commit.")
        print("Đang kiểm tra xem có commit cũ nào chưa đẩy lên GitHub không...")
        code, _, err = run_git(["push", "-u", "origin", BRANCH])
        if code == 0:
            print("[OK] Dữ liệu trên GitHub đã được đồng bộ đầy đủ!")
            pause_if_interactive()
            return 0
        print(f"[LỖI] Không đẩy được lên GitHub: {err}")
        pause_if_interactive()
        return 1

    print("\nCác tệp tin thay đổi sẽ được đồng bộ (database.db & config.json luôn được giữ cục bộ):")
    for line in status_out.splitlines():
        print("  ", line)

    # Cảnh báo nếu vô tình tracked file nhạy cảm
    for line in status_out.splitlines():
        low = line.lower()
        if "database.db" in low or low.endswith("config.json"):
            print("\n[CẢNH BÁO] Phát hiện file nhạy cảm trong danh sách thay đổi! Hãy kiểm tra .gitignore trước khi đẩy.")
            pause_if_interactive()
            return 1

    # 4. Nhập ghi chú commit (hoặc lấy từ tham số -m)
    msg = ""
    if "-m" in sys.argv:
        idx = sys.argv.index("-m")
        if idx + 1 < len(sys.argv):
            msg = sys.argv[idx + 1].strip()
    elif "--yes" not in sys.argv and sys.stdin and sys.stdin.isatty():
        entered = input("\nNhập ghi chú cập nhật (nhấn Enter để dùng ngày giờ tự động): ").strip()
        msg = entered

    if not msg:
        msg = f"Cap nhat dong bo {time.strftime('%d/%m/%Y %H:%M')}"

    # 5. Add, Commit, Push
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
        print("\n[THÀNH CÔNG] Toàn bộ mã nguồn đã được đẩy lên GitHub!")
        print(f"Xem tại: https://github.com/f941vn/ping_sieu_am")
        pause_if_interactive()
        return 0

    print(f"\n[LỖI] Đẩy lên GitHub thất bại: {err or out}")
    print("Gợi ý: Nếu trên GitHub có bản mới hơn, hãy chạy 'sync_pull.py' trước rồi chạy lại 'sync_push.py'.")
    pause_if_interactive()
    return 1


if __name__ == "__main__":
    sys.exit(main())
