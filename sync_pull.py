"""Đồng bộ KÉO mã nguồn mới nhất từ GitHub về máy hiện tại / máy mới (tự sao lưu database.db)."""

import os
import shutil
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


def backup_local_db() -> None:
    db_path = os.path.join(BASE_DIR, "database.db")
    if os.path.exists(db_path):
        bak_path = os.path.join(BASE_DIR, f"database_backup_{time.strftime('%Y%m%d_%H%M%S')}.db.bak")
        try:
            shutil.copy2(db_path, bak_path)
            print(f"[OK] Đã sao lưu an toàn database.db -> {os.path.basename(bak_path)}")
        except Exception as e:
            print(f"[CẢNH BÁO] Không sao lưu được database.db: {e}")


def pause_if_interactive() -> None:
    if "--no-pause" not in sys.argv and sys.stdin and sys.stdin.isatty():
        input("\nNhấn Enter để đóng cửa sổ...")


def main() -> int:
    print("=" * 60)
    print("  TẢI MÃ NGUỒN MỚI NHẤT TỪ GITHUB — PING SIÊU ÂM / PHÒNG TRỰC")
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

    # 2. Luôn sao lưu database.db trước khi đồng bộ
    backup_local_db()

    # 3. Khởi tạo git nếu là thư mục copy tay sang máy mới
    if not os.path.isdir(os.path.join(BASE_DIR, ".git")):
        print("-> Thư mục chưa gắn Git (máy mới). Đang kết nối tới GitHub...")
        try:
            run_git(["init", "-b", BRANCH], check=True)
            run_git(["remote", "add", "origin", REPO_URL], check=True)
            run_git(["fetch", "origin", BRANCH], check=True)
            # Checkout an toàn ghi đè code từ GitHub (database.db & config.json không nằm trên Git nên được giữ nguyên)
            code, out, err = run_git(["checkout", "-f", "-B", BRANCH, f"origin/{BRANCH}"])
            if code != 0:
                print(f"[LỖI] Không thể tải mã nguồn: {err or out}")
                pause_if_interactive()
                return 1
            run_git(["branch", "--set-upstream-to", f"origin/{BRANCH}", BRANCH])
            print("\n[THÀNH CÔNG] Đã đồng bộ xong mã nguồn mới nhất từ GitHub!")
            print("Lưu ý: Nếu là máy mới, hãy cài thư viện Python cần thiết bằng lệnh:")
            print("       pip install pillow pygame gtts pyttsx3")
            pause_if_interactive()
            return 0
        except Exception as e:
            print(f"[LỖI] {e}")
            pause_if_interactive()
            return 1

    # 4. Đảm bảo remote origin đúng
    code, out, _ = run_git(["remote", "get-url", "origin"])
    if code != 0 or not out:
        run_git(["remote", "add", "origin", REPO_URL])
    elif out.rstrip("/") != REPO_URL.rstrip("/"):
        run_git(["remote", "set-url", "origin", REPO_URL])

    # 5. Kiểm tra có chỉnh sửa cục bộ chưa commit không
    _, dirty, _ = run_git(["status", "-s"])
    stashed = False
    if dirty:
        print("\nPhát hiện có thay đổi cục bộ chưa đẩy lên GitHub:")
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
            print("Đã hủy thao tác tải về để giữ nguyên thay đổi cục bộ.")
            pause_if_interactive()
            return 0

    # 6. Fetch & Pull
    print("\n-> Đang tải bản mới nhất từ GitHub...")
    code, out, err = run_git(["pull", "--ff-only", "origin", BRANCH])
    if code != 0:
        print("-> Thử đồng bộ lại theo chế độ rebase...")
        code, out, err = run_git(["pull", "--rebase", "origin", BRANCH])

    if code == 0:
        print("\n[THÀNH CÔNG] Đã cập nhật mã nguồn mới nhất từ GitHub!")
        if out:
            print(out)
        if stashed:
            print("\nLưu ý: Thay đổi cục bộ trước đó đã được cất trong git stash (chạy 'git stash pop' nếu cần khôi phục).")
        print("Dữ liệu bệnh nhân & cài đặt riêng trong database.db vẫn được giữ nguyên an toàn.")
        pause_if_interactive()
        return 0

    print(f"\n[LỖI] Kéo dữ liệu thất bại: {err or out}")
    pause_if_interactive()
    return 1


if __name__ == "__main__":
    sys.exit(main())
