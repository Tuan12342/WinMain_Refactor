from django.urls import path

from . import board, line_views, removal_view, views

app_name = "workorders"

urlpatterns = [
    path("new/", views.WorkOrderCreateView.as_view(), name="create"),
    path("<int:pk>/", views.WorkOrderDetailView.as_view(), name="detail"),
    path("<int:pk>/delete/", removal_view.WorkOrderDeleteView.as_view(), name="delete"),
    path("<int:pk>/image/", views.WorkOrderImageView.as_view(), name="image"),
    path("<int:pk>/move/", board.CardMoveView.as_view(), name="move"),
    path("<int:pk>/task-groups/", line_views.TaskGroupView.as_view(), name="task_groups"),
    path("<int:pk>/lines/<slug:section>/", line_views.LineListView.as_view(), name="lines"),
    path("<int:pk>/lines/<slug:section>/<int:line>/", line_views.LineView.as_view(), name="line"),
]
