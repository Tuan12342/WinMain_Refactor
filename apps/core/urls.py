from django.urls import path

from . import views
from .crud import views as crud

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("healthz", views.healthz, name="healthz"),
    path("catalogs/", crud.CatalogIndexView.as_view(), name="catalog_index"),
    path("catalogs/<slug:slug>/", crud.CatalogListView.as_view(), name="catalog_list"),
    path("catalogs/<slug:slug>/new/", crud.CatalogCreateView.as_view(), name="catalog_create"),
    path("catalogs/<slug:slug>/<int:pk>/", crud.CatalogUpdateView.as_view(), name="catalog_update"),
    path(
        "catalogs/<slug:slug>/<int:pk>/delete/",
        crud.CatalogDeleteView.as_view(),
        name="catalog_delete",
    ),
]
