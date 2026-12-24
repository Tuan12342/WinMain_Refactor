from django.urls import path

from . import approve_view, line_views, log_views, rule_views, views

app_name = "planning"

urlpatterns = [
    path("new/", views.PlanCreateView.as_view(), name="create"),
    path("<int:pk>/", views.PlanDetailView.as_view(), name="detail"),
    path("<int:pk>/approve/", approve_view.PlanApproveView.as_view(), name="approve"),
    path("<int:pk>/delete/", views.PlanDeleteView.as_view(), name="delete"),
    path("<int:pk>/lines/<slug:section>/", line_views.PlanLineListView.as_view(), name="lines"),
    path(
        "<int:pk>/lines/<slug:section>/<int:line>/",
        line_views.PlanLineView.as_view(),
        name="line",
    ),
    path(
        "<int:pk>/rules/<slug:rule_kind>/new/",
        rule_views.RuleCreateView.as_view(),
        name="rule_create",
    ),
    path(
        "rules/<slug:rule_kind>/<int:pk>/", rule_views.RuleUpdateView.as_view(), name="rule_update"
    ),
    path(
        "rules/<slug:rule_kind>/<int:pk>/delete/",
        rule_views.RuleDeleteView.as_view(),
        name="rule_delete",
    ),
    path(
        "rules/<slug:rule_kind>/<int:pk>/lines/<slug:section>/",
        line_views.RuleLineListView.as_view(),
        name="rule_lines",
    ),
    path(
        "rules/<slug:rule_kind>/<int:pk>/lines/<slug:section>/<int:line>/",
        line_views.RuleLineView.as_view(),
        name="rule_line",
    ),
    path("logs/<int:pk>/", log_views.LogView.as_view(), name="log"),
]
