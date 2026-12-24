from django.urls import path

from .views import SystemStatusView

app_name = "operations"

urlpatterns = [path("", SystemStatusView.as_view(), name="status")]
