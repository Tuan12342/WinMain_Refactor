"""Bảng và cột cần xuất. Không có cột cá nhân của nhân viên: CMND, ngày sinh, tài khoản, địa chỉ."""

from __future__ import annotations

UPDATED = "__last_update"
"""Cột ảo của OpenERP: lần ghi cuối, lấy được bằng `read` ở mọi bảng."""
CHATTER_MODELS = ["cmms.work.order", "cmms.unusual.breakdown", "cmms.asset"]

PART_LINE = "product_id suggest_quantity price uom_id"
RULE = (
    "name schedule_id asset_id assign_to assign_to_approve work_order_type priority project_id "
    "error_type_id estimate_completion_days overview description task_ids task_group_ids "
    "rule_document_ids"
)
_TABLES = {
    # Danh mục
    "cmms.work.order.status": "name",
    "cmms.maintenance.type": "name",
    "cmms.priority": "name value",
    "cmms.error.type": "name code description",
    "cmms.error.level": "name description",
    "cmms.downtime.type": "name",
    "cmms.work.order.type": "name",
    "cmms.misc.cost.type": "name code description",
    "cmms.event.type": "name code",
    "cmms.phase.arising": "name description",
    "product.uom": "name symbol active",
    "res.partner": "name ref active supplier customer is_company",
    "cmms.asset.status": "name description",
    "cmms.asset.important.level": "name description",
    "cmms.asset.location.code": "name code",
    "cmms.asset.category": "name parent_id sys_code",
    "cmms.task": "name description method expected_results estimate_hours document_ids",
    "cmms.task.group": "name task_ids asset_ids",
    "cmms.general.setting": "name unit_of_time sent_mail",
    # Người
    "res.groups": "name full_name",
    "res.users": "login name email active partner_id groups_id",
    "hr.job": "name",
    "hr.department": "name parent_id manager_id",
    "hr.employee": (
        "name code user_id department_id job_id parent_id work_email work_phone mobile_phone active"
    ),
    # Tài sản
    "cmms.asset": (
        "name code extra_code parent_id categ_id is_location_part asset_status "
        "asset_important_level asset_serial asset_model model asset_made asset_barcode "
        "using_department_id location_code asset_aisle asset_row asset_bin manufacturer_id "
        "supplier partner_id purchase_date produre_date using_from_date "
        "number_of_year_depreciation warranty_start_date warranty_end_date calib_cycle "
        "description note owner_employees_ids bom_ids asset_document"
    ),
    "cmms.sites": "name root user_ids",
    "cmms.project": "name site description start_date end_date document_ids",
    # Vật tư
    "product.product": "name default_code description standard_price uom_id active",
    "cmms.bom": "name",
    "cmms.bom.part.line": f"bom_id {PART_LINE}",
    "cmms.asset.part.line": f"asset_id {PART_LINE} commit_date",
    "cmms.asset.business": "asset_id name role_type supp_part_number",
    "cmms.change.location.history": (
        "name from_asset to_asset old_location_code new_location_code respon_user "
        "change_location_date description"
    ),
    # Thông số
    "cmms.meter.reading": (
        "asset_id description unit_id value_enable last_reading date_submitted "
        "previous_last_reading previous_date_read subtracted_value notes"
    ),
    "cmms.meter.reading.history": (
        "meter_reading_id date_read value subtracted_value notes create_uid"
    ),
    # Kế hoạch
    "cmms.scheduled.maintenance": (
        "name code main_asset_id asset_ids assign_to assign_to_approve work_order_type priority "
        "project_id error_type_id maintenance_type estimate_completion_days overview description "
        "admin_note is_activated task_ids task_group_ids notification_ids bom_ids "
        "schedule_document_ids create_date create_uid"
    ),
    "cmms.schedule.part.line": f"schedule_id {PART_LINE}",
    "cmms.schedule.trigger": (
        f"{RULE} is_activated generate_wo_with_open_status start_on frequency interval_type "
        "duration_generate end_date no_end_date floating_schedule nextcall is_generated"
    ),
    "cmms.schedule.meter.reading": (
        f"{RULE} is_activated_for_meter generate_wo_with_open_status type_every type_when "
        "every_unit_id when_unit_id compare_meter_reading mile_stone frequency start_at "
        "meter_alarm_diff end_by no_end_reading floating_schedule nextcall"
    ),
    "cmms.schedule.event": f"{RULE} is_activated_for_event event_type",
    "cmms.trigger.day.part.line": f"trigger_id {PART_LINE}",
    "cmms.trigger.meter.part.line": f"trigger_id {PART_LINE}",
    "cmms.trigger.event.part.line": f"trigger_id {PART_LINE}",
    # Sự kiện, yêu cầu, phiếu
    "cmms.asset.event": "asset_id name date_submitted description work_order_id create_date",
    "cmms.unusual.breakdown": (
        "code name main_asset_id asset_ids state arising_date person_detect error_type_id "
        "priority unusual_breakdown_detail downtime_from downtime_to assign_to time_to_check "
        "time_to_check_end test_case assistant_comments notification wo_id phase_arising_id "
        "document_ids create_date"
    ),
    "cmms.wor.part.line": f"work_request_id {PART_LINE}",
    "cmms.work.order": (
        "code name main_asset_id asset_ids unusualy_breakdown_id work_order_status progress_rate "
        "maintenance_type priority error_type_id error_level work_order_type_id downtime_type_id "
        "project_id assign_to assign_to_approve supplier overview description sugested_start_date "
        "suggest_end_date date_start date_completed generate_downtime_history "
        "generate_breakdown_analysis downtime_from downtime_to repair_time completion_notes "
        "problem_details root_issue solution_for_problem task_group_ids notification_ids meter_ref "
        "meter_when_repair meter_frequence schedule_id schedule_trigger_id "
        "schedule_meter_reading_trigger schedule_event_id rule_generate_wo_with_open_status "
        "document_ids create_date create_uid create_user_id"
    ),
    "cmms.task.line": (
        "work_order_id name description method expected_results assign_to estimate_hours "
        "actual_hours status create_date"
    ),
    "cmms.wo.part.line": (
        f"work_order_id {PART_LINE} actual_quantity commit_date assign_to partner description "
        "is_used"
    ),
    "cmms.work.order.misc.cost": (
        "work_order_id schedule_id name type description est_quantity est_price actual_quantity "
        "actual_price"
    ),
    "cmms.work.order.log": "work_order_id user_id completion_note hours_taken create_date",
    "cmms.downtime.history": (
        "wo_id downtime_from downtime_to time_to_repair downtime_reason resolve_solution "
        "user_resolve"
    ),
    # Trao đổi, file
    "cmms.document": "name note",
    "ir.attachment": "name datas_fname res_model res_id type create_date create_uid",
    "mail.message": "model res_id type date author_id body subject attachment_ids",
    "mail.followers": "res_model res_id partner_id",
}
TABLES = {model: [*columns.split(), UPDATED] for model, columns in _TABLES.items()}
DOMAINS = {
    "mail.message": [["model", "in", CHATTER_MODELS]],
    "mail.followers": [["res_model", "in", CHATTER_MODELS]],
}
"""Chỉ trao đổi của phiếu, yêu cầu, tài sản."""

BINARIES = [
    ("cmms.asset", "image"),
    ("cmms.asset", "image2"),
    ("cmms.asset", "image3"),
    ("cmms.asset", "image4"),
    ("cmms.work.order", "image"),
    ("cmms.scheduled.maintenance", "schedule_image"),
    ("cmms.document", "file_document"),
    ("ir.attachment", "datas"),
]
WHOLE_IN_TRIAL = {"cmms.schedule.meter.reading", "cmms.meter.reading", "product.uom"}
"""Lượt chạy thử vẫn lấy đủ các bảng này để đếm luật không rõ thông số."""

WITHOUT_ORIGIN = {"mail.message", "mail.followers", "res.groups"}
"""Tin nhắn có ngày và người viết riêng; hai bảng kia không cần ngày tạo."""

SMALL_COLUMNS = {
    "id",
    "create_uid",
    "write_uid",
    "create_date",
    "write_date",
    "message_ids",
    "message_follower_ids",
}
"""Cột hệ thống, không cần báo là "có dữ liệu mà chưa chuyển"."""
CHECK_UNMAPPED = [
    "cmms.asset",
    "cmms.work.order",
    "cmms.unusual.breakdown",
    "cmms.scheduled.maintenance",
    "cmms.schedule.trigger",
    "cmms.schedule.meter.reading",
    "cmms.schedule.event",
    "cmms.meter.reading",
    "cmms.project",
]
OTHER_TABLES = [
    "cmms.asset.purchase",
    "cmms.asset.warranties",
    "cmms.calibration",
    "cmms.online.history",
    "cmms.cost.tracking",
    "cmms.breakdown.analysis",
    "cmms.common.incidents",
    "cmms.email.group",
]
"""Bảng web mới chưa có chỗ chứa: chỉ đếm, để biết có bỏ lại gì không."""
