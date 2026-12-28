from django.db import migrations
from django.db.models import Exists, OuterRef

CLOSED = (7, 8)
"""Đã hoàn thành, Đã huỷ."""


def mark(apps, schema_editor):
    """Phiếu của web cũ còn mở, chưa ai chuyển trạng thái ở web này.

    `update` không đụng `updated_at`, nên form đang mở vẫn lưu được.
    """
    order = apps.get_model("workorders", "WorkOrder")
    changed_here = apps.get_model("core", "ChangeLog").objects.filter(
        content_type__app_label="workorders",
        content_type__model="workorder",
        object_id=OuterRef("pk"),
        field="status",
        legacy_id=None,
    )
    order.objects.filter(~Exists(changed_here), legacy_id__isnull=False).exclude(
        status__code__in=CLOSED
    ).update(is_backlog=True)


class Migration(migrations.Migration):
    dependencies = [
        ("catalogs", "0002_fixed_catalogs"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("core", "0007_legacy_ids"),
        ("workorders", "0007_workorder_is_backlog"),
    ]

    operations = [migrations.RunPython(mark, migrations.RunPython.noop)]
