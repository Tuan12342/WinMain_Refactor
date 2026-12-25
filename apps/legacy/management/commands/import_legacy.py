from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.legacy.guards import refuse_second_import
from apps.legacy.importer import run_import
from apps.legacy.people import users_without_password
from apps.legacy.source import Source

ISSUES_FILE = "import-issues.csv"


def open_source(folder: Path) -> Source:
    if not (folder / "manifest.json").is_file():
        raise CommandError(f"{folder} không có manifest.json. Chạy scripts/legacy_export trước.")
    source = Source(folder)
    if not source.manifest.get("finished_at"):
        raise CommandError("Lượt xuất chưa xong. Chạy lại lệnh xuất, nó làm tiếp chỗ dở.")
    for name, files in source.manifest["files"].items():
        found = sum(1 for _ in (folder / "files" / name).glob("[0-9]*"))
        if found != files["count"]:
            raise CommandError(f"{name}: xuất {files['count']} file, thư mục có {found}. Chép lại.")
    return source


class Command(BaseCommand):
    help = "Nạp dữ liệu site cũ đã xuất ra file. Chỉ nạp một lần, vào DB trống."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("folder", type=Path, help="Thư mục do scripts/legacy_export tạo.")
        parser.add_argument(
            "--allow-trial", action="store_true", help="Nhận cả lượt xuất thử (thiếu dữ liệu)."
        )
        parser.add_argument("--dry-run", action="store_true", help="Nạp thử rồi huỷ hết.")
        parser.add_argument(
            "--again",
            action="store_true",
            help="Nạp lại đúng lượt xuất cũ vào DB thử: ghi đè tài khoản, vai trò, Site.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not options["again"]:
            refuse_second_import()
        source = open_source(options["folder"])
        if source.manifest["trial"] and not options["allow_trial"]:
            raise CommandError(
                "Đây là lượt xuất thử, thiếu dữ liệu. DB thử thì thêm --allow-trial."
            )
        context = run_import(source, dry_run=options["dry_run"], say=self.stdout.write)
        issues = options["folder"] / ISSUES_FILE
        context.issues.write(issues)
        for kind, count in context.issues.counts().items():
            self.stdout.write(f"  {kind}: {count}")
        self.stdout.write(f"{len(context.issues.rows)} chỗ cần xem lại, ghi ở {issues}")
        if options["dry_run"]:
            self.stdout.write("Chạy thử: đã huỷ, DB không đổi.")
            return
        self.stdout.write(
            f"Đã nạp xong. Tự sinh phiếu đang TẮT. {users_without_password()} người đang dùng "
            "chưa có mật khẩu: quản trị cấp mật khẩu tạm cho từng người."
        )
