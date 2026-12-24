"""Tải thư viện giao diện đã ghim phiên bản từ npm và chép đúng các file cần dùng.

Chạy lại khi đổi phiên bản: python scripts/update_third_party.py
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import tarfile
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
THIRD_PARTY = ROOT / "static" / "third_party"
REGISTRY = "https://registry.npmjs.org"

# (gói, phiên bản, giấy phép, {đường dẫn trong gói: đường dẫn trong dự án})
FONT_FILES = {
    f"files/ibm-plex-sans-{subset}-{weight}-normal.woff2": THIRD_PARTY
    / "ibm-plex-sans"
    / f"{subset}-{weight}.woff2"
    for subset in ("vietnamese", "latin", "latin-ext")
    for weight in (400, 500, 600)
}
PACKAGES: list[tuple[str, str, str, dict[str, Path]]] = [
    (
        "htmx.org",
        "2.0.11",
        "0BSD",
        {
            "dist/htmx.min.js": THIRD_PARTY / "htmx" / "htmx.min.js",
            "LICENSE": THIRD_PARTY / "htmx" / "LICENSE",
        },
    ),
    (
        "@tabler/core",
        "1.8.5",
        "MIT",
        {
            "dist/css/tabler.min.css": THIRD_PARTY / "tabler" / "tabler.min.css",
            "dist/js/tabler.min.js": THIRD_PARTY / "tabler" / "tabler.min.js",
        },
    ),
    (
        "@fontsource/ibm-plex-sans",
        "5.3.1",
        "OFL-1.1",
        {**FONT_FILES, "LICENSE": THIRD_PARTY / "ibm-plex-sans" / "LICENSE"},
    ),
    # Bản in PDF cần file có đủ bộ chữ: WeasyPrint ghép chữ Việt từ nhiều file thì in sai dấu.
    (
        "@ibm/plex-sans",
        "1.1.0",
        "OFL-1.1",
        {
            f"fonts/complete/woff2/IBMPlexSans-{style}.woff2": THIRD_PARTY
            / "ibm-plex-sans"
            / f"complete-{weight}.woff2"
            for style, weight in (("Regular", 400), ("SemiBold", 600))
        },
    ),
    (
        "tom-select",
        "2.7.0",
        "Apache-2.0",
        {
            "dist/js/tom-select.complete.min.js": THIRD_PARTY / "tom-select" / "tom-select.min.js",
            "dist/css/tom-select.bootstrap5.min.css": THIRD_PARTY
            / "tom-select"
            / "tom-select.min.css",
            "LICENSE": THIRD_PARTY / "tom-select" / "LICENSE",
        },
    ),
    (
        "fullcalendar",
        "7.2.0",
        "MIT",
        {
            "all/global.js": THIRD_PARTY / "fullcalendar" / "fullcalendar.js",
            "locales/vi/global.js": THIRD_PARTY / "fullcalendar" / "locale-vi.js",
            "skeleton.css": THIRD_PARTY / "fullcalendar" / "skeleton.css",
            "themes/classic/global.js": THIRD_PARTY / "fullcalendar" / "theme-classic.js",
            "themes/classic/theme.css": THIRD_PARTY / "fullcalendar" / "theme-classic.css",
            "themes/classic/palette.css": THIRD_PARTY / "fullcalendar" / "palette-classic.css",
            "LICENSE.md": THIRD_PARTY / "fullcalendar" / "LICENSE",
        },
    ),
    (
        "sortablejs",
        "1.15.6",
        "MIT",
        {
            "Sortable.min.js": THIRD_PARTY / "sortablejs" / "sortable.min.js",
            "LICENSE": THIRD_PARTY / "sortablejs" / "LICENSE",
        },
    ),
    (
        "echarts",
        "6.1.0",
        "Apache-2.0",
        {
            "dist/echarts.common.min.js": THIRD_PARTY / "echarts" / "echarts.min.js",
            "LICENSE": THIRD_PARTY / "echarts" / "LICENSE",
            "NOTICE": THIRD_PARTY / "echarts" / "NOTICE",
        },
    ),
    (
        "axe-core",
        "4.14.1",
        "MPL-2.0",
        {"axe.min.js": ROOT / "tests" / "e2e" / "third_party" / "axe.min.js"},
    ),
]
# Gói npm của Tabler không kèm giấy phép.
TABLER_LICENSE_URL = "https://raw.githubusercontent.com/tabler/tabler/main/LICENSE"
ICONS_VERSION = "3.61.0"
ICONS = (
    "alert-circle",
    "arrow-down",
    "arrow-left",
    "arrow-up",
    "arrows-move",
    "bookmark",
    "calendar",
    "chart-bar",
    "chevron-down",
    "chevron-right",
    "circle-check",
    "clipboard-check",
    "clipboard-list",
    "clock",
    "components",
    "dots",
    "download",
    "engine",
    "filter",
    "gauge",
    "history",
    "id-badge-2",
    "key",
    "layout-dashboard",
    "layout-kanban",
    "list",
    "list-details",
    "logout",
    "mail",
    "map-pin",
    "menu-2",
    "message",
    "package",
    "paperclip",
    "pencil",
    "pin",
    "plus",
    "refresh",
    "report",
    "settings",
    "sitemap",
    "tool",
    "tools",
    "trash",
    "upload",
    "user",
    "user-check",
    "users",
    "x",
)


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 (URL cố định, https)
        data: bytes = response.read()
    return data


def open_package(name: str, version: str) -> tarfile.TarFile:
    meta: dict[str, Any] = json.loads(fetch(f"{REGISTRY}/{name}/{version}"))
    data = fetch(meta["dist"]["tarball"])
    digest = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if digest != meta["dist"]["integrity"]:
        raise SystemExit(f"{name}@{version}: sai mã kiểm tra")
    return tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")


def read_member(archive: tarfile.TarFile, path: str) -> bytes:
    member = archive.extractfile(f"package/{path}")
    if member is None:
        raise SystemExit(f"Không có {path} trong gói")
    return member.read()


def strip_source_map(data: bytes) -> bytes:
    """Bỏ dòng trỏ tới .map: file đó không chép theo, để lại thì collectstatic báo lỗi."""
    data = re.sub(rb"/\*# sourceMappingURL=[^*]*\*/", b"", data)
    return re.sub(rb"//# sourceMappingURL=\S*", b"", data)


def build_icon_sprite() -> None:
    symbols = []
    with open_package("@tabler/icons", ICONS_VERSION) as archive:
        for name in ICONS:
            svg = read_member(archive, f"icons/outline/{name}.svg").decode()
            body = svg[svg.index(">", svg.index("<svg")) + 1 : svg.rindex("</svg>")]
            shapes = " ".join(body.split())
            symbols.append(f'<symbol id="{name}" viewBox="0 0 24 24">{shapes}</symbol>')
    sprite = '<svg xmlns="http://www.w3.org/2000/svg">\n' + "\n".join(symbols) + "\n</svg>\n"
    (ROOT / "static" / "img" / "icons.svg").write_text(sprite, encoding="utf-8", newline="\n")


def main() -> None:
    rows = []
    for name, version, license_name, files in PACKAGES:
        with open_package(name, version) as archive:
            for source, target in files.items():
                data = read_member(archive, source)
                if target.suffix in {".css", ".js"}:
                    data = strip_source_map(data)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        rows.append(f"| {name} | {version} | {license_name} |")
    (THIRD_PARTY / "tabler" / "LICENSE").write_bytes(fetch(TABLER_LICENSE_URL))
    build_icon_sprite()
    rows.append(f"| @tabler/icons (static/img/icons.svg) | {ICONS_VERSION} | MIT |")
    (THIRD_PARTY / "VERSIONS.md").write_text(
        "# Thư viện chép kèm\n\nSinh bởi `scripts/update_third_party.py`, không sửa tay.\n\n"
        "| Gói | Phiên bản | Giấy phép |\n|---|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("\n".join(rows))


if __name__ == "__main__":
    main()
