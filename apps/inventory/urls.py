from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("import/", views.StockImportView.as_view(), name="import"),
]
