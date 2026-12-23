from django.db import migrations

CATEGORY_ROOTS = [(1, "Cơ sở vật chất/Vị trí"), (2, "Thiết bị"), (3, "Công cụ dụng cụ")]
# (id ở site cũ, tên). Không có id 4.
STATUSES = [
    (1, "Đang bảo hành"),
    (2, "Đang sử dụng"),
    (3, "Ngừng sử dụng"),
    (5, "Đang hiệu chuẩn/kiểm định"),
]
IMPORTANCE_LEVELS = [
    (1, "A", "Thiết bị rất quan trọng, dừng thì dừng cả hệ thống."),
    (2, "B", "Dừng quá một thời gian nhất định mà không khắc phục được thì dừng cả hệ thống."),
    (3, "C", "Dừng ít ảnh hưởng đến sản xuất, do có thiết bị dự phòng hoặc được phép dừng."),
]


def create(apps, schema_editor):
    category = apps.get_model("assets", "AssetCategory")
    # Model trong migration không có hàm của treebeard, nên ghi thẳng đường dẫn ba gốc.
    category.objects.bulk_create(
        (
            category(path=f"{code:04}", depth=1, numchild=0, sys_code=code, name=name)
            for code, name in CATEGORY_ROOTS
        ),
        ignore_conflicts=True,  # lùi rồi chạy lại vẫn được
    )
    status = apps.get_model("assets", "AssetStatus")
    status.objects.bulk_create(
        (status(legacy_id=pk, name=name) for pk, name in STATUSES), ignore_conflicts=True
    )
    level = apps.get_model("assets", "ImportanceLevel")
    level.objects.bulk_create(
        (
            level(legacy_id=pk, name=name, description=description)
            for pk, name, description in IMPORTANCE_LEVELS
        ),
        ignore_conflicts=True,
    )
    apps.get_model("assets", "Site").objects.get_or_create(
        is_system=True, defaults={"legacy_id": 1, "name": "No Site"}
    )


class Migration(migrations.Migration):
    dependencies = [("assets", "0001_initial")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
