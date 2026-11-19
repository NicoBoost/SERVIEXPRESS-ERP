# Plan Black Box

## Objetivo

Validar la experiencia observable de los perfiles públicos, clientes y personal
interno: entradas, salidas, errores, seguridad de acceso, navegación y
conservación de reglas de negocio.

## Áreas funcionales

| Flujo | Comportamiento observable |
|---|---|
| Registro y acceso | registro, verificación, login/logout y recuperación de contraseña |
| Clientes y vehículos | mantenedores con permisos y acceso del cliente solo a sus vehículos |
| Empleados | mantenedor protegido y permisos definidos para roles |
| Proveedores | mantenedor protegido y validación de formulario |
| Reservas | portal público, disponibilidad, CSRF, solicitudes y gestión interna |
| Órdenes de trabajo | creación, detalle, estados, visibilidad del cliente y errores de stock |
| Compras/recepción | orden, recepción parcial/total y rechazo de cantidades inválidas |
| Inventario | ajuste autenticado y resultado visible de stock/movimiento |
| Boletas | emisión interna, PDF y acceso por propietario/permisos |
| Reportes | filtros y exportación CSV con permiso específico |
| Outbox | lista administrativa de solo lectura y conteos de estado |

## Método

1. Utilizar Django Client con cuentas/roles de prueba y base temporal.
2. Comprobar tanto respuestas correctas como acceso denegado o datos no visibles.
3. En casos no cubiertos por una prueba de endpoint existente, registrar Pendiente
   hasta ejecutar el flujo completo; no extrapolar desde una prueba de servicio.
4. No usar usuarios, vehículos, identificadores ni mensajes reales.
5. El panel del Outbox debe funcionar con MongoDB deshabilitado y no revelar
   payload, claves de deduplicación ni tokens de reclamación.

## Criterios de aceptación

- Status HTTP, mensaje y destino coherentes con el flujo.
- Operaciones protegidas rechazan usuarios no autenticados/no autorizados.
- Un cliente no accede a recursos de otro cliente.
- Validaciones visibles no dependen exclusivamente del navegador.
- Flujos de stock/recepción/orden no dejan cambios parciales ante errores.
- Los casos no ejecutados permanecen Pendientes.

## Ejecución automática existente

```powershell
$env:SERVIEXPRESS_DATABASE = "sqlite"
$env:MONGODB_ENABLED = "False"
.\.venv\Scripts\python.exe manage.py test
```

Los tests de interfaz usan Django Client dentro de `apps/*/tests.py`. Consultar
los resultados documentados en `test_cases.md`; no crear una copia manual del
mismo test.
