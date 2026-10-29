import csv

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import render
from django.views import View

from apps.reports.forms import ReporteForm
from apps.reports.services import construir_reporte


class ReportesView(LoginRequiredMixin, View):
    template_name = "reports/list.html"

    def get(self, request):
        form = ReporteForm(request.GET or None)
        reporte = None
        if request.GET:
            if form.is_valid():
                reporte = construir_reporte(
                    usuario=request.user,
                    filtros=form.cleaned_data,
                )
                if request.GET.get("formato") == "csv":
                    return self._csv(reporte)
        return render(
            request,
            self.template_name,
            {"form": form, "reporte": reporte},
        )

    @staticmethod
    def _csv(reporte):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="serviexpress-{reporte["tipo"]}.csv"'
        )
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(reporte["columnas"])
        for fila in reporte["filas"]:
            writer.writerow(
                [
                    f"'{valor}"
                    if isinstance(valor, str) and valor.startswith(("=", "+", "-", "@"))
                    else valor
                    for valor in fila
                ]
            )
        if reporte["total"] is not None:
            writer.writerow(("Total", reporte["total"]))
        if reporte["nota"]:
            writer.writerow((reporte["nota"],))
        return response
