from django.urls import path

from apps.billing.views import BoletaPdfView, EmitirBoletaView

app_name = "billing"

urlpatterns = [
    path("orden/<int:pk>/emitir/", EmitirBoletaView.as_view(), name="emitir"),
    path("<int:pk>/pdf/", BoletaPdfView.as_view(), name="pdf"),
]
