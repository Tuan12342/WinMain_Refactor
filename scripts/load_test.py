"""Đo tải: nhiều người cùng mở danh sách, form, cây. Chỉ đọc, không ghi dữ liệu.

LOAD_PASSWORD=... python scripts/load_test.py http://127.0.0.1:8080 --users a,b --seconds 60
Trên Windows đừng dùng `localhost`: mỗi lượt mất thêm 2 giây thử IPv6.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar

TIMEOUT = 60
Samples = dict[str, list[float]]


class Visitor:
    """Một người dùng: phiên đăng nhập riêng, mở lần lượt từng trang."""

    def __init__(self, base: str, username: str, password: str) -> None:
        self.base = base
        cookies = urllib.request.HTTPCookieProcessor(CookieJar())
        self.opener = urllib.request.build_opener(cookies)
        token = self.find(r'name="csrfmiddlewaretoken" value="([^"]+)"', "/accounts/login/")
        form = {"csrfmiddlewaretoken": token, "username": username, "password": password}
        self.fetch("/accounts/login/", urllib.parse.urlencode(form).encode())
        # Trang chỉ người đã đăng nhập mở được; chưa vào được thì không có mẫu này.
        order = self.find(r'href="(/work-orders/\d+/)', "/lists/work-orders/?view=list")
        asset = self.find(r'href="(/assets/\d+/)', "/lists/assets/?view=list")
        self.pages = {
            "Bảng làm việc": "/",
            "Danh sách phiếu": "/lists/work-orders/?view=list",
            "Tìm phiếu": "/lists/work-orders/?view=list&q=" + urllib.parse.quote("vòng bi"),
            "Form phiếu": order,
            "Danh sách tài sản": "/lists/assets/?view=list",
            "Trang tài sản": asset,
            "Cây tài sản": "/assets/tree/",
            "Kế hoạch": "/lists/maintenance-plans/?view=list",
        }

    def fetch(self, path: str, data: bytes | None = None) -> str:
        request = urllib.request.Request(  # noqa: S310 (địa chỉ do người chạy nhập)
            self.base + path, data, {"Referer": self.base + "/"}
        )
        with self.opener.open(request, timeout=TIMEOUT) as response:
            body: bytes = response.read()
        return body.decode()

    def find(self, pattern: str, path: str) -> str:
        found = re.search(pattern, self.fetch(path))
        if found is None:
            raise SystemExit(f"Không thấy {pattern} ở {path}. Sai mật khẩu hoặc chưa có dữ liệu?")
        return found.group(1)

    def browse(self, until: float) -> tuple[Samples, int]:
        samples: Samples = defaultdict(list)
        failures = 0
        while time.monotonic() < until:
            for label, path in self.pages.items():
                started = time.monotonic()
                try:
                    self.fetch(path)
                except OSError:
                    failures += 1
                samples[label].append(time.monotonic() - started)
        return samples, failures


def percentile(values: list[float], share: float) -> float:
    return sorted(values)[math.ceil(len(values) * share) - 1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("--users", required=True, help="Tên đăng nhập, cách nhau bằng dấu phẩy.")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=60)
    options = parser.parse_args()
    names = options.users.split(",")
    password = os.environ["LOAD_PASSWORD"]
    visitors = [
        Visitor(options.base, names[number % len(names)], password)
        for number in range(options.concurrency)
    ]
    until = time.monotonic() + options.seconds
    with ThreadPoolExecutor(options.concurrency) as pool:
        results = list(pool.map(lambda visitor: visitor.browse(until), visitors))

    merged: Samples = defaultdict(list)
    for samples, _ in results:
        for label, values in samples.items():
            merged[label] += values
    print("| Trang | Lần | Trung vị (s) | p95 (s) | Lâu nhất (s) |\n|---|---|---|---|---|")
    everything = [value for values in merged.values() for value in values]
    for label, values in [*merged.items(), ("Tất cả", everything)]:
        middle, high = percentile(values, 0.5), percentile(values, 0.95)
        print(f"| {label} | {len(values)} | {middle:.2f} | {high:.2f} | {max(values):.2f} |")
    print(f"Lỗi: {sum(failures for _, failures in results)}")


if __name__ == "__main__":
    main()
