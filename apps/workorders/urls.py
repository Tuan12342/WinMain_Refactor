from django.urls import path

from . import views

app_name = "workorders"

urlpatterns = [
    path("<int:pk>/", views.WorkOrderDetailView.as_view(), name="detail"),
]
