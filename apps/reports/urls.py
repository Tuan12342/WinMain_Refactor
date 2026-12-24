from django.urls import path

from . import order_views, views

app_name = "reports"

urlpatterns = [
    path(
        "work-orders/<int:pk>/m1/",
        order_views.MaintenanceSheetView.as_view(),
        name="maintenance_sheet",
    ),
    path("work-orders/<int:pk>/m2/", order_views.PeriodicSheetView.as_view(), name="periodic"),
    path(
        "work-orders/<int:pk>/m2/export/",
        order_views.PeriodicExportView.as_view(),
        name="periodic_export",
    ),
    path("<slug:report>/", views.ReportView.as_view(), name="report"),
    path("<slug:report>/export/", views.ReportExportView.as_view(), name="export"),
]
