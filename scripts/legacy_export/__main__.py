"""Xuất dữ liệu site cũ ra thư mục `export/`. Chỉ đọc; danh sách lệnh nằm ở `rpc.py`.

Chạy trên máy có cửa sổ trình duyệt người dùng đã đăng nhập, trong mạng công ty hoặc qua VPN:

    agent-browser --session winmain --headed open <địa chỉ site cũ>
    python -m scripts.legacy_export --trial   # 50 bản ghi mỗi bảng, toàn bộ luật thông số
    python -m scripts.legacy_export           # toàn bộ; đứt giữa chừng thì chạy lại lệnh này
"""

from __future__ import annotations

import argparse
import io
import sys
from functools import partial
from pathlib import Path

from .exporter import Exporter
from .rpc import LegacyError, LegacySite, run_in_page

EXPORT = Path(__file__).resolve().parents[2] / "export"
TRIAL_ROWS = 50


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        # Cửa sổ lệnh của Windows không mặc định dùng UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    parser = argparse.ArgumentParser(description="Xuất dữ liệu site cũ, chỉ đọc.")
    parser.add_argument("--session", default="winmain", help="tên phiên agent-browser")
    parser.add_argument("--trial", action="store_true", help=f"{TRIAL_ROWS} bản ghi mỗi bảng")
    parser.add_argument("--name", help="thư mục con trong export/, mặc định trial hoặc full")
    parser.add_argument("--pause", type=float, default=0.3, help="giây nghỉ giữa hai lần đọc")
    options = parser.parse_args()
    # Luôn ghi trong export/: thư mục duy nhất đã khai trong .gitignore.
    name = Path(options.name or ("trial" if options.trial else "full")).name
    if name in {"", ".."}:
        parser.error("--name phải là tên một thư mục con.")
    site = LegacySite(partial(run_in_page, session=options.session), options.pause)
    try:
        exporter = Exporter(site, EXPORT / name, TRIAL_ROWS if options.trial else None)
        exporter.run()
    except LegacyError as error:
        print(f"DỪNG: {error}\nSửa xong thì chạy lại lệnh cũ để đi tiếp.")
        return 1
    before, after = exporter.manifest["counts_before"], exporter.manifest["counts_after"]
    changed = {
        model: (count, after[model]) for model, count in before.items() if count != after[model]
    }
    print(f"Xong. Số lượng trên site cũ trước và sau khi xuất: {changed or 'không đổi'}")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
