"""Đổi một dòng cũ thành giá trị các cột của bảng mới: tra khoá ngoại, bù chỗ thiếu, ghi lý do."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property
from typing import Any

from django.db.models import CharField

from apps.accounts.models import User
from apps.assets.models import Asset, AssetCategory, AssetClass

from .columns import Link, Links, Moment, moment
from .issues import Issues
from .source import TEST_RECORDS, Row, Source, link_id
from .tables import TARGETS, Table

UNKNOWN = "Chưa rõ (từ site cũ)"
PLACE = "Chưa xác định vị trí"
PLACE_CODE = "LEGACY-CHUA-RO"
UNREADABLE = "Liên kết không đọc được"


@dataclass(frozen=True)
class Note:
    """Giá trị gốc không lưu được vào cột của nó, ghi vào nhật ký của bản ghi."""

    model: str
    legacy_id: int
    label: str
    original: datetime


@dataclass
class Context:
    source: Source
    issues: Issues = field(default_factory=Issues)
    notes: list[Note] = field(default_factory=list)
    _ids: dict[str, dict[int, int]] = field(default_factory=dict)

    def ids(self, model: str) -> dict[int, int]:
        """id cũ → khoá chính mới. Đọc từ DB một lần, sau khi bảng đó đã nạp.

        Không tính bản ghi giữ chỗ do `stub` tạo: chúng xuất hiện giữa chừng, tính vào thì kết quả
        tuỳ thứ tự nạp và lệnh đối chiếu tính ra khác lệnh nạp.
        """
        if model not in self._ids:
            table = User if model == "res.users" else TARGETS[model]
            rows = table._base_manager.filter(legacy_id__isnull=False)
            known = self.source.rows(model)
            pairs = rows.values_list("legacy_id", "pk")
            self._ids[model] = {old: pk for old, pk in pairs if old in known}
        return self._ids[model]

    def new_id(self, model: str, old: int | None) -> int | None:
        return None if old is None else self.ids(model).get(old)

    def forget(self, model: str) -> None:
        self._ids.pop(model, None)

    def issue(self, kind: str, model: str, row: Row, column: str, action: str) -> None:
        self.issues.add(kind, model, row["id"], column, row.get(column, ""), action)

    def values(self, table: Table, row: Row) -> dict[str, Any]:
        """Tên cột trong DB → giá trị. Chưa gồm các cột `derived`."""
        found: dict[str, Any] = {}
        for name, column in table.columns.items():
            if isinstance(column, Link):
                value: Any = self.link(table.legacy, row, column)
            else:
                value = column.read(row[column.source])
            if isinstance(column, Moment) and column.required and value is None:
                self.issue("Thiếu ngày bắt buộc", table.legacy, row, column.source, "Lấy ngày tạo")
                value = self.audit(row)[0] or self.source.exported_at
            if isinstance(value, str):
                value = self.fit(table, row, name, value, column.source)
            found[table.target._meta.get_field(name).attname] = value
        return found

    def fit(self, table: Table, row: Row, name: str, value: str, source: str) -> str:
        """Chữ vừa cột `name`; bản gốc của chỗ bị cắt nằm trong danh sách cần xem."""
        if name == "name" and not value:
            self.issue("Tên trống", table.legacy, row, source, "Đặt tên theo id")
            return f"(không tên, id cũ {row['id']})"
        column = table.target._meta.get_field(name)
        limit = column.max_length if isinstance(column, CharField) else None
        if limit is not None and len(value) > limit:
            self.issue("Chữ quá dài", table.legacy, row, source, f"Cắt còn {limit} ký tự")
            return value[:limit]
        return value

    def link(self, table: str, row: Row, column: Link) -> int | None:
        old = column.read(row[column.source])
        if old is None and not column.required:
            return None
        if found := self.new_id(column.model, old):
            return found
        if old is None:
            self.issue("Thiếu liên kết bắt buộc", table, row, column.source, f"Gán “{UNKNOWN}”")
            return self.unknown(column.model)
        if not column.required:
            test = old in TEST_RECORDS.get(column.model, ())
            kind = "Trỏ tới bản ghi thử" if test else UNREADABLE
            self.issue(kind, table, row, column.source, "Để trống")
            return None
        if column.model in {"cmms.asset", "cmms.asset.category"}:
            self.issue(UNREADABLE, table, row, column.source, f"Gán “{UNKNOWN}”")
            return self.unknown(column.model)
        self.issue(UNREADABLE, table, row, column.source, "Tạo bản ghi chỉ có tên")
        return self.stub(column.model, old, row[column.source])

    def many(self, table: Table, row: Row, column: Links) -> set[int]:
        known = self.ids(column.model)
        wanted = column.read(row[column.source])
        if missing := [old for old in wanted if old not in known]:
            self.issues.add(UNREADABLE, table.legacy, row["id"], column.source, missing, "Bỏ")
        return {known[old] for old in wanted if old in known}

    def stub(self, model: str, old: int, value: Any) -> int:
        """Bản ghi site cũ không cho đọc nhưng bắt buộc phải có: giữ id và tên."""
        table = TARGETS[model]
        name = str(value[1] or UNKNOWN)[: table._meta.get_field("name").max_length]
        found = table.objects.filter(legacy_id=old).first()
        pk: int = (found or table.objects.create(legacy_id=old, name=name, active=False)).pk
        return pk

    def unknown(self, model: str) -> int:
        if model == "cmms.asset":
            return self.unknown_place
        if model == "cmms.asset.category":
            root: int = AssetCategory.objects.get(depth=1, sys_code=AssetClass.EQUIPMENT).pk
            return root
        rows = TARGETS[model].objects
        found = rows.filter(legacy_id=None, name=UNKNOWN).first()
        pk: int = (found or rows.create(name=UNKNOWN, active=False)).pk
        return pk

    @cached_property
    def unknown_place(self) -> int:
        """Vị trí gốc chứa những gì site cũ không cho biết nằm ở đâu."""
        found = Asset.objects.filter(legacy_id=None, code=PLACE_CODE).first()
        if found is None:
            found = Asset(
                name=PLACE,
                full_name=PLACE,
                code=PLACE_CODE,
                category=AssetCategory.objects.get(depth=1, sys_code=AssetClass.LOCATION),
                asset_class=AssetClass.LOCATION,
            )
            Asset.objects.add_root(instance=found)
        pk: int = found.pk
        return pk

    def audit(self, row: Row) -> tuple[datetime | None, datetime | None, int | None]:
        """Ngày tạo, ngày sửa, người tạo.

        Bảng nào site cũ không cho đọc ngày tạo thì lấy ngày sửa.
        """
        updated = moment(row.get("__last_update"))
        created = moment(row.get("create_date")) or updated
        # Phiếu có ô "Người Tạo" riêng, là người site cũ hiện ra; `create_uid` của phiếu thường là
        # tài khoản chạy bộ sinh phiếu.
        creator = row.get("create_user_id") or row.get("create_uid")
        author = self.new_id("res.users", link_id(creator))
        return created, updated or created, author
