from django.urls import path

from . import reading_views, views

app_name = "meters"

urlpatterns = [
    path("new/", views.MeterCreateView.as_view(), name="create"),
    path("<int:pk>/", views.MeterDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.MeterUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.MeterDeleteView.as_view(), name="delete"),
    path("entry/<int:pk>/", reading_views.EntryView.as_view(), name="entry"),
    path("readings/<int:pk>/show/", reading_views.ReadingView.as_view(), name="reading"),
    path("readings/<int:pk>/", reading_views.ReadingUpdateView.as_view(), name="reading_update"),
    path(
        "readings/<int:pk>/delete/",
        reading_views.ReadingDeleteView.as_view(),
        name="reading_delete",
    ),
]
