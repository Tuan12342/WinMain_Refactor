from __future__ import annotations

from apps.catalogs.models import Part, Uom
from apps.core.lists.filters import ListFilterSet, choice_filter, text_filter

from .models import Warehouse


class StockItemFilterSet(ListFilterSet):
    warehouse = choice_filter("warehouse", "Kho", Warehouse.objects.all())
    part = choice_filter("part", "Vật tư", Part.objects.all(), lookup="parts")
    name = text_filter("part__name", "Tên vật tư")
    code = text_filter("part__code", "Mã vật tư")
    erp_code = text_filter("erp_code", "Mã ERP")
    uom = choice_filter("uom", "ĐVT", Uom.objects.all())
