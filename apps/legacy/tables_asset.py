"""Tài sản, Site, thông số."""

from __future__ import annotations

from apps.assets import models as assets
from apps.meters.models import Meter, MeterReading

from .columns import (
    Choice,
    Day,
    Link,
    Links,
    Moment,
    Number,
    Text,
    Whole,
)
from .table_base import DESCRIBED, PART, Table

ASSET = Table(
    "cmms.asset",
    assets.Asset,
    {
        "code": Text("code"),
        "extra_code": Text("extra_code"),
        "category": Link("categ_id", "cmms.asset.category", required=True),
        "placement": Choice(
            "is_location_part", {"part_of": "part_of", "located_at": "located_at"}, "part_of"
        ),
        "status": Link("asset_status", "cmms.asset.status"),
        "importance": Link("asset_important_level", "cmms.asset.important.level"),
        "serial": Text("asset_serial"),
        "origin": Text("asset_made"),
        "barcode": Text("asset_barcode"),
        "managing_department": Link("using_department_id", "hr.department"),
        "location_code": Link("location_code", "cmms.asset.location.code"),
        "aisle": Whole("asset_aisle"),
        "row": Whole("asset_row"),
        "bin": Whole("asset_bin"),
        "manufacturer": Link("manufacturer_id", "res.partner"),
        "supplier": Link("supplier", "res.partner"),
        "partner": Link("partner_id", "res.partner"),
        "purchase_date": Day("purchase_date"),
        "manufactured_date": Day("produre_date"),
        "in_service_date": Day("using_from_date"),
        "depreciation_years": Number("number_of_year_depreciation"),
        "warranty_start": Day("warranty_start_date"),
        "warranty_end": Day("warranty_end_date"),
        "calibration_cycle": Text("calib_cycle"),
        "description": Text("description"),
        "note": Text("note"),
    },
    {
        "employees": Links("owner_employees_ids", "hr.employee"),
        "boms": Links("bom_ids", "cmms.bom"),
    },
    derived=("name", "full_name", "asset_class", "model_name", "path", "depth", "numchild"),
)
SITES = [
    Table(
        "cmms.sites",
        assets.Site,
        {"root": Link("root", "cmms.asset")},
        {"users": Links("user_ids", "res.users")},
        derived=("name",),
    ),
    Table(
        "cmms.project",
        assets.Project,
        DESCRIBED | {"start_date": Day("start_date"), "end_date": Day("end_date")},
        derived=("site",),
    ),
]
ASSET_LINES = [
    Table(
        "cmms.asset.part.line",
        assets.AssetPart,
        PART
        | {
            "asset": Link("asset_id", "cmms.asset", required=True),
            "installed_on": Day("commit_date"),
        },
    ),
    Table(
        "cmms.asset.business",
        assets.AssetPartner,
        {
            "asset": Link("asset_id", "cmms.asset", required=True),
            "partner": Link("name", "res.partner", required=True),
            "role": Choice(
                "role_type",
                {"manufacturer": "manufacturer", "supplier": "supplier"},
                "service",
            ),
            "part_number": Text("supp_part_number"),
        },
    ),
    Table(
        "cmms.change.location.history",
        assets.LocationHistory,
        {
            "asset": Link("name", "cmms.asset", required=True),
            "from_asset": Link("from_asset", "cmms.asset"),
            "to_asset": Link("to_asset", "cmms.asset"),
            "from_code": Link("old_location_code", "cmms.asset.location.code"),
            "to_code": Link("new_location_code", "cmms.asset.location.code"),
            "responsible": Link("respon_user", "hr.employee"),
            "reason": Text("description"),
        },
        derived=("from_name", "to_name", "moved_at"),
    ),
]
METERS = [
    Table(
        "cmms.meter.reading",
        Meter,
        {
            "asset": Link("asset_id", "cmms.asset", required=True),
            "name": Text("description"),
            "uom": Link("unit_id", "product.uom", required=True),
            "last_value": Number("last_reading", 3),
            "last_read_at": Moment("date_submitted"),
            "previous_value": Number("previous_last_reading", 3),
            "previous_read_at": Moment("previous_date_read"),
            "difference": Number("subtracted_value", 3),
        },
        derived=("enabled",),
    ),
    Table(
        "cmms.meter.reading.history",
        MeterReading,
        {
            "meter": Link("meter_reading_id", "cmms.meter.reading", required=True),
            "read_at": Moment("date_read", required=True),
            "value": Number("value", 3, 0),
            "difference": Number("subtracted_value", 3, 0),
            "notes": Text("notes"),
        },
    ),
]
