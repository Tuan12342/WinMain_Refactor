"""Trao đổi của site cũ: các dạng HTML, thông báo chỉ có chữ, người viết không rõ, theo dõi."""

from __future__ import annotations

from pathlib import Path

import pytest

from apps.accounts.models import User
from apps.core.models import ChangeLog, Comment, Follower

from . import exports
from .exports import ref
from .test_import import load, reconcile

pytestmark = pytest.mark.django_db


def run(tmp_path: Path, rows: exports.Rows) -> Path:
    folder = exports.write(tmp_path / "e", rows)
    load(folder)
    reconcile(folder)
    return folder


def changes(pk: int) -> set[tuple[str, str, str]]:
    logs = ChangeLog.objects.filter(legacy_id=pk)
    return set(logs.values_list("label", "old_value", "new_value"))


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("<div><b>Mã</b>: A1</div>", {("Mã", "", "A1")}),
        ("<ul><li><b>Mã</b>: A &rarr; B</li><li><b>Tên</b>: C → D</li></ul>",
         {("Mã", "A", "B"), ("Tên", "C", "D")}),
        ("<p><b>Mã</b>: A → B<br/><b>Mã</b>: B → C</p>",
         {("Mã", "A", "B"), ("Mã (2)", "B", "C")}),
        ("<div>\n  <b>Mã</b>\n  :  A\n  &rarr;  </div>", {("Mã", "A", "")}),
        ("<p>Phiếu đã được tạo</p>", {("Hệ thống", "", "Phiếu đã được tạo")}),
        ("<p>Lưu ý: không in đậm</p>", {("Hệ thống", "", "Lưu ý: không in đậm")}),
    ],
)  # fmt: skip
def test_notification_shapes(
    tmp_path: Path, body: str, expected: set[tuple[str, str, str]]
) -> None:
    rows = exports.basic()
    exports.message(rows, 302, "notification", body)
    run(tmp_path, rows)
    assert changes(302) == expected
    assert not Comment.objects.filter(legacy_id=302).exists()


def test_notification_with_only_a_subject(tmp_path: Path) -> None:
    rows = exports.basic()
    exports.message(rows, 302, "notification", "", subject="Đã duyệt")
    run(tmp_path, rows)
    assert changes(302) == {("Hệ thống", "", "Đã duyệt")}


def test_email_and_comment_keep_all_their_text(tmp_path: Path) -> None:
    rows = exports.basic()
    exports.message(rows, 302, "email", "<p>Dòng 1</p><p>Dòng 2</p>", subject="Tiêu đề")
    exports.message(rows, 303, "comment", "<p>Xong</p><p><b>Mã</b>: A → B</p>")
    exports.message(rows, 304, "comment", "")
    run(tmp_path, rows)
    assert Comment.objects.get(legacy_id=302).body == "Tiêu đề\nDòng 1\nDòng 2"
    assert Comment.objects.get(legacy_id=303).body == "Xong\nMã: A → B"
    assert Comment.objects.get(legacy_id=304).body


@pytest.mark.parametrize("author", [False, ref(30)])
def test_unknown_author(tmp_path: Path, author: object) -> None:
    rows = exports.basic()
    exports.message(rows, 302, "comment", "chào", author_id=author)
    exports.message(rows, 303, "notification", "đổi", author_id=author)
    run(tmp_path, rows)
    stand_in = Comment.objects.get(legacy_id=302).author
    assert not stand_in.is_active
    assert not stand_in.has_usable_password()
    assert ChangeLog.objects.get(legacy_id=303).changed_by is None


def test_follower_without_user_is_left_out_and_listed(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["mail.followers"].append(
        exports.row("mail.followers", 311, res_model="cmms.asset", res_id=101, partner_id=ref(30))
    )
    folder = run(tmp_path, rows)
    assert list(Follower.objects.values_list("user__username", flat=True)) == ["an.tv"]
    assert "311" in (folder / "import-issues.csv").read_text(encoding="utf-8-sig")


def test_second_import_updates_edited_messages(tmp_path: Path) -> None:
    rows = exports.basic()
    run(tmp_path, rows)
    rows["mail.message"][0]["body"] = "<p>Đã sửa</p>"
    total = (Comment.objects.count(), ChangeLog.objects.count(), User.objects.count())
    run(tmp_path, rows)
    assert Comment.objects.get(legacy_id=300).body == "Đã sửa"
    assert (Comment.objects.count(), ChangeLog.objects.count(), User.objects.count()) == total
