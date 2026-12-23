from django.db import migrations

# (id ở site cũ, tên). Không có id 5. Lấy nguyên văn từ discovery/site/raw/screens.json.
WORK_ORDER_STATUSES = [
    (1, "Mở"),
    (2, "Yêu cầu đột xuất, chờ kiểm tra"),
    (3, "Tạm dừng"),
    (4, "Yêu cầu định kỳ,chờ kiểm tra"),
    (6, "Đang thực hiện"),
    (7, "Đóng, Hoàn thành"),
    (8, "Đóng, Không hoàn thành"),
    (9, "Chờ duyệt đóng phiếu"),
    (10, "Đợi vật tư/phụ tùng"),
    (11, "Đợi phân công lại"),
    (12, "Đã phân công lại"),
    (13, "Từ chối phân công lại"),
    (14, "Từ chối duyệt đóng phiếu"),
    (15, "Đã kiểm tra, chờ mở phiếu"),
    (16, "Chờ duyệt đóng phiếu (1st)"),
]
MAINTENANCE_TYPES = [(1, "Định kỳ"), (3, "Đột xuất"), (10, "Khác")]


def create(apps, schema_editor):
    for model_name, rows in (
        ("WorkOrderStatus", WORK_ORDER_STATUSES),
        ("MaintenanceType", MAINTENANCE_TYPES),
    ):
        model = apps.get_model("catalogs", model_name)
        model.objects.bulk_create(
            (model(code=code, legacy_id=code, name=name) for code, name in rows),
            ignore_conflicts=True,  # lùi rồi chạy lại vẫn được
        )


class Migration(migrations.Migration):
    dependencies = [("catalogs", "0001_initial")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
