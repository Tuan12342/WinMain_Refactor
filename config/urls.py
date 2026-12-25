from django.urls import include, path

urlpatterns = [
    path("", include("apps.core.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("assets/", include("apps.assets.urls")),
    path("work-orders/", include("apps.workorders.urls")),
    path("repair-requests/", include("apps.repair_requests.urls")),
    path("meters/", include("apps.meters.urls")),
    path("maintenance-plans/", include("apps.planning.urls")),
    path("inventory/", include("apps.inventory.urls")),
    path("reports/", include("apps.reports.urls")),
    path("system/", include("apps.operations.urls")),
]
