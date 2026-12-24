-- Mọi file mà DB trỏ tới. Thêm FileField mới thì thêm một dòng; tests/operations sẽ nhắc nếu quên.
SELECT file FROM core_attachment WHERE file <> ''
UNION ALL SELECT file FROM assets_assetimage WHERE file <> ''
UNION ALL SELECT thumbnail FROM assets_assetimage WHERE thumbnail <> ''
UNION ALL SELECT image FROM workorders_workorder WHERE image <> '';
