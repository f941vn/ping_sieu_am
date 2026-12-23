"""Đồng bộ KÉO mã nguồn & toàn bộ cài đặt (Telegram, loa, lịch, máy chọn...) từ GitHub về máy hiện tại."""

import os
import shutil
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


def backup_local_db() -> None:
    db_path = os.path.join(BASE_DIR, "database.db")
    if os.path.exists(db_path):
        bak_path = os.path.join(BASE_DIR, f"database_backup_{time.strftime('%Y%m%d_%H%M%S')}.db.bak")
        try:
            shutil.copy2(db_path, bak_path)
            print(f"[OK] Đã sao lưu an toàn database.db -> {os.path.basename(bak_path)}")
        except Exception as e:
            print(f"[CẢNH BÁO] Không sao lưu được database.db: {e}")


def import_settings_snapshot() -> None:
    """Nạp toàn bộ cài đặt từ settings_sync.json vào database.db cục bộ (không làm mất lịch sử bệnh nhân)."""
    if "--no-settings" in sys.argv:
        return
    sync_file = os.path.join(BASE_DIR, "settings_sync.json")
    if not os.path.exists(sync_file):
        print("[THÔNG TIN] Chưa thấy file settings_sync.json trên GitHub (chỉ cập nhật code).")
        return
    try:
        from app.config_manager import ConfigManager
        cfg = ConfigManager()
        keep_tg = "--keep-telegram" in sys.argv
        was_local_tg = bool(cfg.get("telegram_keep_local_on_sync", False))
        ok, count = cfg.import_settings_json(sync_file, keep_telegram=keep_tg)
        if ok:
            if keep_tg or was_local_tg:
                print(f"[OK] Đã nạp {count} mục cài đặt (giữ nguyên tài khoản Telegram riêng của máy này)!")
            else:
                print(f"[OK] Đã nạp {count} mục cài đặt (Telegram, loa, lịch, máy chọn, giao diện...) vào database.db!")
    except Exception as e:
        print(f"[CẢNH BÁO] Không nạp được settings_sync.json: {e}")


def pause_if_interactive() -> None:
    if "--no-pause" not in sys.argv and sys.stdin and sys.stdin.isatty():
        input("\nNhấn Enter để đóng cửa sổ...")


def main() -> int:
    print("=" * 64)
    print("  TẢI MÃ NGUỒN & CÀI ĐẶT TỪ GITHUB — PING SIÊU ÂM / PHÒNG TRỰC")
    print("=" * 64)
    print(f"Thư mục : {BASE_DIR}")
    print(f"GitHub  : {REPO_URL} (nhánh: {BRANCH})\n")

    try:
        code, ver, _ = run_git(["--version"])
        if code != 0:
            raise FileNotFoundError()
        print(f"[OK] {ver}")
    except Exception:
        print("[LỖI] Máy chưa cài Git hoặc chưa thêm Git vào PATH.")
        pause_if_interactive()
        return 1

    backup_local_db()

    if not os.path.isdir(os.path.join(BASE_DIR, ".git")):
        print("-> Thư mục chưa gắn Git (máy mới). Đang kết nối tới GitHub...")
        try:
            run_git(["init", "-b", BRANCH], check=True)
            run_git(["remote", "add", "origin", REPO_URL], check=True)
            run_git(["fetch", "origin", BRANCH], check=True)
            code, out, err = run_git(["checkout", "-f", "-B", BRANCH, f"origin/{BRANCH}"])
            if code != 0:
                print(f"[LỖI] Không thể tải mã nguồn: {err or out}")
                pause_if_interactive()
                return 1
            run_git(["branch", "--set-upstream-to", f"origin/{BRANCH}", BRANCH])
            import_settings_snapshot()
            print("\n[THÀNH CÔNG] Đã đồng bộ xong mã nguồn & cài đặt mới nhất từ GitHub!")
            print("Lưu ý: Nếu là máy mới, cài thư viện Python bằng: pip install pillow pygame gtts pyttsx3")
            pause_if_interactive()
            return 0
        except Exception as e:
            print(f"[LỖI] {e}")
            pause_if_interactive()
            return 1

    code, out, _ = run_git(["remote", "get-url", "origin"])
    if code != 0 or not out:
        run_git(["remote", "add", "origin", REPO_URL])
    elif out.rstrip("/") != REPO_URL.rstrip("/"):
        run_git(["remote", "set-url", "origin", REPO_URL])

    _, dirty, _ = run_git(["status", "-s"])
    stashed = False
    if dirty:
        print("\nPhát hiện thay đổi cục bộ chưa đẩy lên GitHub:")
        for line in dirty.splitlines():
            print("  ", line)
        if "--force-stash" in sys.argv:
            choice = "y"
        elif sys.stdin and sys.stdin.isatty():
            choice = input("\nTạm cất (stash) thay đổi cục bộ để tải bản mới về? (Y/n): ").strip().lower()
        else:
            choice = "y"
        if choice in ("", "y", "yes", "c", "co"):
            code, _, err = run_git(["stash", "push", "-u", "-m", f"auto-stash {time.strftime('%Y-%m-%d %H:%M')}"])
            if code == 0:
                stashed = True
                print("[OK] Đã tạm cất thay đổi cục bộ.")
            else:
                print(f"[LỖI] Không thể tạm cất thay đổi: {err}")
                pause_if_interactive()
                return 1
        else:
            print("Đã hủy thao tác tải về.")
            pause_if_interactive()
            return 0

    print("\n-> Đang tải bản mới nhất từ GitHub...")
    code, out, err = run_git(["pull", "--ff-only", "origin", BRANCH])
    if code != 0:
        print("-> Thử đồng bộ lại theo chế độ rebase...")
        code, out, err = run_git(["pull", "--rebase", "origin", BRANCH])

    if code == 0:
        import_settings_snapshot()
        print("\n[THÀNH CÔNG] Đã cập nhật mã nguồn & cài đặt mới nhất từ GitHub!")
        if out:
            print(out)
        if stashed:
            print("\nLưu ý: Thay đổi cục bộ trước đó đã được cất trong git stash.")
        print("Lịch sử bệnh nhân & nhật ký cục bộ trong database.db vẫn được giữ nguyên an toàn.")
        pause_if_interactive()
        return 0

    print(f"\n[LỖI] Kéo dữ liệu thất bại: {err or out}")
    pause_if_interactive()
    return 1


if __name__ == "__main__":
    sys.exit(main())
