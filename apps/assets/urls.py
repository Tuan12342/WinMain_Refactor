from django.urls import path

from . import asset_views, tab_views, tree_views, views

app_name = "assets"

urlpatterns = [
    path("tree/", tree_views.AssetTreeView.as_view(), name="tree"),
    path("tree/<int:pk>/", tree_views.AssetBranchView.as_view(), name="branch"),
    path("new/", asset_views.AssetCreateView.as_view(), name="create"),
    path("<int:pk>/", asset_views.AssetDetailView.as_view(), name="detail"),
    path("<int:pk>/relocate/", asset_views.RelocateView.as_view(), name="relocate"),
    path("<int:pk>/delete/", asset_views.AssetDeleteView.as_view(), name="delete"),
    path("<int:pk>/tabs/<slug:tab>/", tab_views.AssetTabView.as_view(), name="tab"),
    path("<int:pk>/images/<int:slot>/", tab_views.AssetImageView.as_view(), name="image"),
    path("<int:pk>/boms/", tab_views.AssetBomView.as_view(), name="boms"),
    path("<int:pk>/employees/", tab_views.AssetEmployeesView.as_view(), name="employees"),
    path("<int:pk>/lines/<slug:section>/", tab_views.AssetLineListView.as_view(), name="lines"),
    path(
        "<int:pk>/lines/<slug:section>/<int:line>/",
        tab_views.AssetLineView.as_view(),
        name="line",
    ),
    path("sites/", views.SiteListView.as_view(), name="site_list"),
    path("sites/new/", views.SiteCreateView.as_view(), name="site_create"),
    path("sites/<int:pk>/", views.SiteUpdateView.as_view(), name="site_update"),
]
