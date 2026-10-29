# Iteración 1: mantenedores, usuarios y roles

## Estado y alcance

Esta iteración implementa los mantenedores de clientes, vehículos, empleados,
proveedores y repuestos; grupos y permisos Django; y el registro controlado de
movimientos de inventario mediante `PKG_INVENTARIO.AJUSTAR_STOCK`.

Las entidades usan claves numéricas de Django/Oracle, restricciones de unicidad para
documentos, patentes, VIN y SKU, y relaciones protegidas para conservar historial.
Los registros se desactivan en vez de eliminarse. El stock actual no es editable en
el formulario del repuesto ni en el sitio de administración.

## Roles

Los grupos se crean o sincronizan explícitamente con `python manage.py crear_roles`.
El comando no se ejecuta automáticamente al iniciar Django.

| Grupo | Permisos de Iteración 1 |
|---|---|
| Administrador | Mantenedores completos (sin borrado), usuarios, consulta de movimientos y ajustes de inventario. |
| Recepcionista | Alta, consulta, edición y desactivación de clientes y vehículos. |
| Mecánico | Consulta del catálogo de repuestos. |
| Cliente Web | Sin acceso a mantenedores; sus flujos propios se implementarán en iteraciones posteriores. |

El administrador gestiona usuarios y pertenencia a grupos desde Django Admin. Para
acceder al Admin, una cuenta debe tener `is_staff=True`; el grupo no convierte
automáticamente una cuenta en personal del sitio. La aplicación comprueba permisos
en servidor y oculta los enlaces no autorizados solo como apoyo de navegación.

## Operación de inventario

La operación de ajuste usa el paquete Oracle `PKG_INVENTARIO`. El procedimiento
bloquea el registro del repuesto, comprueba el tipo/signo y que el stock final no sea
negativo, y guarda el movimiento junto con la actualización. No ejecuta `COMMIT`;
Django delimita la transacción. En Oracle se usa el paquete; SQLite local usa la
misma validación de stock y registra el movimiento mediante el ORM para desarrollo.

Instalación y prerrequisitos: `database/plsql/README.md`. La llamada PL/SQL no se ha
ejecutado en esta entrega.

Para desarrollo local puede seleccionarse SQLite con `SERVIEXPRESS_DATABASE=sqlite`;
Oracle sigue siendo la base final (`SERVIEXPRESS_DATABASE=oracle`). SQLite permite
probar flujos y no ejecuta `PKG_INVENTARIO` ni verifica bloqueos Oracle. Aplicar migraciones con `python manage.py migrate` modifica
el esquema del backend seleccionado y requiere autorización para esa base.

## Comprobaciones

Las pruebas unitarias de normalización, roles, validación de ajustes y página inicial
son independientes de Oracle. La generación de archivos de migración es local, pero
aplicarlas con `migrate` requiere autorización y una instancia de desarrollo aprobada.
Antes de usar la operación de inventario, se debe aplicar el esquema y compilar el
paquete en Oracle de desarrollo autorizado.
