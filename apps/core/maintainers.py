from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView


class MaintainerListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    template_name = "maintainers/list.html"
    context_object_name = "objects"
    paginate_by = 25

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["model_name"] = self.model._meta.verbose_name
        context["model_name_plural"] = self.model._meta.verbose_name_plural
        context["add_permission"] = (
            f"{self.model._meta.app_label}.add_{self.model._meta.model_name}"
        )
        context["change_permission"] = (
            f"{self.model._meta.app_label}.change_{self.model._meta.model_name}"
        )
        context["can_add"] = self.request.user.has_perm(context["add_permission"])
        context["can_change"] = self.request.user.has_perm(
            context["change_permission"]
        )
        context["list_url_name"] = f"{self.app_namespace}:listar"
        context["create_url_name"] = f"{self.app_namespace}:crear"
        context["update_url_name"] = f"{self.app_namespace}:editar"
        context["deactivate_url_name"] = f"{self.app_namespace}:desactivar"
        return context


class MaintainerCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, CreateView
):
    template_name = "maintainers/form.html"
    success_message = "Registro creado correctamente."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["model_name"] = self.model._meta.verbose_name
        context["list_url_name"] = f"{self.app_namespace}:listar"
        return context


class MaintainerUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, UpdateView
):
    template_name = "maintainers/form.html"
    success_message = "Registro actualizado correctamente."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["model_name"] = self.model._meta.verbose_name
        context["list_url_name"] = f"{self.app_namespace}:listar"
        return context


class MaintainerDeactivateView(
    LoginRequiredMixin, PermissionRequiredMixin, View
):
    def post(self, request, *args, **kwargs):
        obj = get_object_or_404(self.model, pk=kwargs["pk"])
        if obj.activo:
            obj.activo = False
            obj.save(update_fields=("activo", "actualizado_en"))
            messages.success(request, "Registro desactivado; se conserva su historial.")
        return redirect(f"{self.app_namespace}:listar")


def maintainer_patterns(model, form_class, app_namespace):
    app_label = model._meta.app_label
    model_name = model._meta.model_name
    permission_base = f"{app_label}.{model_name}"
    common = {"model": model, "app_namespace": app_namespace}

    list_view = type(
        f"{model.__name__}ListView",
        (MaintainerListView,),
        {"permission_required": f"{permission_base}.view_{model_name}", **common},
    )
    create_view = type(
        f"{model.__name__}CreateView",
        (MaintainerCreateView,),
        {
            "permission_required": f"{permission_base}.add_{model_name}",
            "form_class": form_class,
            "success_url": reverse_lazy(f"{app_namespace}:listar"),
            **common,
        },
    )
    update_view = type(
        f"{model.__name__}UpdateView",
        (MaintainerUpdateView,),
        {
            "permission_required": f"{permission_base}.change_{model_name}",
            "form_class": form_class,
            "success_url": reverse_lazy(f"{app_namespace}:listar"),
            **common,
        },
    )
    deactivate_view = type(
        f"{model.__name__}DeactivateView",
        (MaintainerDeactivateView,),
        {
            "permission_required": f"{permission_base}.change_{model_name}",
            **common,
        },
    )
    return [
        path("", list_view.as_view(), name="listar"),
        path("nuevo/", create_view.as_view(), name="crear"),
        path("<int:pk>/editar/", update_view.as_view(), name="editar"),
        path("<int:pk>/desactivar/", deactivate_view.as_view(), name="desactivar"),
    ]
