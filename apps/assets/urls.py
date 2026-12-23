from django.urls import path

from . import views

app_name = "assets"

urlpatterns = [
    path("sites/", views.SiteListView.as_view(), name="site_list"),
    path("sites/new/", views.SiteCreateView.as_view(), name="site_create"),
    path("sites/<int:pk>/", views.SiteUpdateView.as_view(), name="site_update"),
]
