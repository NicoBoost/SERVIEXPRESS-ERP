from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError

from apps.staff.roles import ROLE_PERMISSIONS


class Command(BaseCommand):
    help = "Crea o sincroniza los grupos y permisos de SERVIEXPRESS."

    def handle(self, *args, **options):
        permission_map = {}
        for role_permissions in ROLE_PERMISSIONS.values():
            for permission in role_permissions:
                app_label, codename = permission.split(".", maxsplit=1)
                permission_map[(app_label, codename)] = None

        permissions = Permission.objects.filter(
            content_type__app_label__in={app for app, _ in permission_map},
            codename__in={code for _, code in permission_map},
        ).select_related("content_type")
        for permission in permissions:
            key = (permission.content_type.app_label, permission.codename)
            if key in permission_map:
                permission_map[key] = permission

        missing = [
            f"{app}.{code}"
            for (app, code), value in permission_map.items()
            if value is None
        ]
        if missing:
            raise CommandError(
                "Faltan permisos de modelos; aplique las migraciones autorizadas "
                "antes de crear roles: " + ", ".join(sorted(missing))
            )

        for role, permission_codes in ROLE_PERMISSIONS.items():
            group, created = Group.objects.get_or_create(name=role)
            group.permissions.set(
                [
                    permission_map[tuple(code.split(".", maxsplit=1))]
                    for code in permission_codes
                ]
            )
            action = "creado" if created else "sincronizado"
            self.stdout.write(f"Rol {role}: {action}.")
