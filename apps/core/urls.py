from django.urls import path

from . import setting_views, views
from .chatter import views as chatter
from .crud import line_views as crud_lines
from .crud import views as crud
from .imports import views as imports
from .lists import data_views, group_views, saved_views
from .lists import views as lists
from .lists.lookups import LookupView

app_name = "core"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("healthz", views.healthz, name="healthz"),
    path("settings/", setting_views.GeneralSettingView.as_view(), name="general_settings"),
    path("catalogs/", crud.CatalogIndexView.as_view(), name="catalog_index"),
    path("catalogs/<slug:slug>/", crud.CatalogListView.as_view(), name="catalog_list"),
    path("catalogs/<slug:slug>/new/", crud.CatalogCreateView.as_view(), name="catalog_create"),
    path("catalogs/<slug:slug>/<int:pk>/", crud.CatalogUpdateView.as_view(), name="catalog_update"),
    path(
        "catalogs/<slug:slug>/<int:pk>/delete/",
        crud.CatalogDeleteView.as_view(),
        name="catalog_delete",
    ),
    path(
        "catalogs/<slug:slug>/<int:pk>/lines/<slug:section>/",
        crud_lines.CatalogLineListView.as_view(),
        name="catalog_lines",
    ),
    path(
        "catalogs/<slug:slug>/<int:pk>/lines/<slug:section>/<int:line>/",
        crud_lines.CatalogLineView.as_view(),
        name="catalog_line",
    ),
    path("lists/<slug:key>/", lists.ListPageView.as_view(), name="list"),
    path("lists/<slug:key>/group/", group_views.ListGroupView.as_view(), name="list_group"),
    path("lists/<slug:key>/events/", data_views.ListEventsView.as_view(), name="list_events"),
    path("lists/<slug:key>/timeline/", data_views.ListTimelineView.as_view(), name="list_timeline"),
    path("lists/<slug:key>/export/", data_views.ListExportView.as_view(), name="list_export"),
    path(
        "lists/<slug:key>/filters/",
        saved_views.SavedFilterCreateView.as_view(),
        name="saved_filter_create",
    ),
    path("filters/<int:pk>/", saved_views.SavedFilterView.as_view(), name="saved_filter"),
    path(
        "filters/<int:pk>/delete/",
        saved_views.SavedFilterDeleteView.as_view(),
        name="saved_filter_delete",
    ),
    path(
        "filters/<int:pk>/pin/", saved_views.SavedFilterPinView.as_view(), name="saved_filter_pin"
    ),
    path("lookup/<slug:lookup>/", LookupView.as_view(), name="lookup"),
    path("import/<slug:key>/", imports.ImportView.as_view(), name="import"),
    path("chatter/<slug:kind>/<int:pk>/", chatter.ChatterView.as_view(), name="chatter"),
    path("chatter/<slug:kind>/<int:pk>/comment/", chatter.CommentView.as_view(), name="comment"),
    path("chatter/<slug:kind>/<int:pk>/follow/", chatter.FollowView.as_view(), name="follow"),
    path(
        "chatter/<slug:kind>/<int:pk>/attach/",
        chatter.AttachmentCreateView.as_view(),
        name="attach",
    ),
    path("attachments/<int:pk>/", chatter.AttachmentDownloadView.as_view(), name="attachment"),
]
