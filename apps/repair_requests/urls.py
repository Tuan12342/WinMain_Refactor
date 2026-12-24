from django.urls import path

from . import lines, views

app_name = "repair_requests"

urlpatterns = [
    path("new/", views.RepairRequestCreateView.as_view(), name="create"),
    path("<int:pk>/", views.RepairRequestDetailView.as_view(), name="detail"),
    path("<int:pk>/lines/<slug:section>/", lines.LineListView.as_view(), name="lines"),
    path("<int:pk>/lines/<slug:section>/<int:line>/", lines.LineView.as_view(), name="line"),
]
