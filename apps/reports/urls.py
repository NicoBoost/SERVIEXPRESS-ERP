from django.urls import path

from apps.reports.views import ReportesView

app_name = "reports"

urlpatterns = [
    path("", ReportesView.as_view(), name="listar"),
]
