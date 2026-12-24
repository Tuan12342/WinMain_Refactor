"""Dữ liệu của danh sách không phải trang HTML: sự kiện lịch, điểm biểu đồ, file Excel."""

from __future__ import annotations

from typing import Any

from django.db.models import Q
from django.http import FileResponse, Http404, HttpRequest, HttpResponseBase, JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.core.export_log import log_export

from .base_view import ListView
from .export import CONTENT_TYPE, write_workbook
from .timeline import timeline_data

MAX_EVENTS = 3000


class ListEventsView(ListView):
    """Phiếu trong khoảng ngày lịch đang hiện."""

    def get(self, request: HttpRequest) -> HttpResponseBase:
        source = self.definition.calendar
        if source is None:
            raise Http404
        start, end = (self.read_moment(name) for name in ("start", "end"))
        if start is None or end is None:
            return JsonResponse({"error": "Thiếu start hoặc end."}, status=400)
        begins, ends = source.start, source.end
        in_range = Q(**{f"{ends}__gte": start}) | Q(
            **{f"{ends}__isnull": True, f"{begins}__gte": start}
        )
        # Kết thúc trước lúc bắt đầu là dữ liệu cũ sai; vẫn hiện ở ngày bắt đầu.
        in_range |= Q(**{f"{begins}__gte": start})
        items = self.state.queryset().filter(in_range, **{f"{begins}__lt": end})
        found = items.select_related(*self.definition.select_related).order_by(begins, "pk")
        return JsonResponse([self.event(item) for item in found[:MAX_EVENTS]], safe=False)

    def read_moment(self, name: str) -> Any:
        try:
            moment = parse_datetime(self.request.GET.get(name, "").replace(" ", "+"))
            if moment is None or not 1900 <= moment.year <= 2200:
                return None
        except ValueError:
            return None
        return timezone.make_aware(moment) if timezone.is_naive(moment) else moment

    def event(self, item: Any) -> dict[str, Any]:
        source = self.definition.calendar
        assert source is not None  # noqa: S101
        begins, ends = getattr(item, source.start), getattr(item, source.end)
        tone = self.definition.tone(item)
        title = f"{item} ({tone.label})" if tone and tone.label else str(item)
        return {
            "id": str(item.pk),
            "title": title,
            # Giờ Việt Nam không kèm múi giờ, để máy đặt sai múi giờ vẫn hiện đúng.
            "start": timezone.make_naive(begins).isoformat(),
            "end": timezone.make_naive(ends).isoformat() if ends and ends > begins else None,
            "url": self.definition.item_url(item),
            "className": tone.css if tone else "",
        }


class ListTimelineView(ListView):
    """Các điểm của biểu đồ đường, theo đúng bộ lọc trên URL."""

    def get(self, request: HttpRequest) -> HttpResponseBase:
        if self.definition.timeline is None:
            raise Http404
        return JsonResponse(timeline_data(self.definition.timeline, self.state.queryset()))


class ListExportView(ListView):
    def get(self, request: HttpRequest) -> HttpResponseBase:
        definition = self.definition
        found = self.state.queryset()
        conditions = "; ".join(chip.label for chip in self.state.chips())
        log_export(request.user, definition.title, conditions, found.count())
        items = self.state.ordered(definition.for_display(found))
        # Hàng nghìn dòng dùng chung vài chục mục danh mục: nạp riêng nhanh hơn nối bảng.
        items = items.select_related(None).prefetch_related(*definition.select_related)
        name = f"{self.definition.key}-{timezone.localtime():%Y%m%d-%H%M}.xlsx"
        return FileResponse(
            write_workbook(self.definition, items, request.user),
            as_attachment=True,
            filename=name,
            content_type=CONTENT_TYPE,
        )
