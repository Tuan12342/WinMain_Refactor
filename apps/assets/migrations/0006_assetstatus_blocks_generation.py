from django.db import migrations, models

RETIRED = 3
"""`legacy_id` của “Ngừng sử dụng”; tên thì người dùng đổi được."""


def mark_retired(apps, schema_editor):
    status = apps.get_model("assets", "AssetStatus")
    status.objects.filter(legacy_id=RETIRED).update(blocks_generation=True)


class Migration(migrations.Migration):
    dependencies = [("assets", "0005_asset_records")]

    operations = [
        migrations.AddField(
            model_name="assetstatus",
            name="blocks_generation",
            field=models.BooleanField(
                default=False,
                help_text="Tài sản ở trạng thái này không được sinh phiếu từ kế hoạch bảo trì.",
                verbose_name="chặn tự sinh phiếu",
            ),
        ),
        migrations.RunPython(mark_retired, migrations.RunPython.noop),
    ]
