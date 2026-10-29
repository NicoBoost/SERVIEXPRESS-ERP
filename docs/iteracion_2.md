# Iteración 2 — reservas, órdenes y compras

## Alcance implementado en código

- Reservas: crear/listar/detallar/editar/cancelar/confirmar; idempotencia por UUID,
  filtro de acceso para clientes, validación de días hábiles/feriados y prevención
  transaccional de solapamiento por mecánico.
- Órdenes de servicio: apertura desde una reserva o recepción directa, detalle de
  mano de obra y repuestos previstos, edición de datos/diagnóstico, filtros,
  transiciones explícitas y acceso de clientes limitado a sus órdenes sin diagnóstico
  ni valores internos.
- Compras: crear/editar borradores con líneas, historial por proveedor, total
  calculado y envío/cancelación controlados. La compra no incrementa stock.
- Entidades preparadas en Iteración 2 y ahora operativas en Iteración 3: recepciones y
  detalles, más boleta interna con folio único relacionada 1:1 con una orden.
- PL/SQL Oracle versionado en `database/plsql/020_iteration2_pkg.sql`; contiene
  validaciones y bloqueos para disponibilidad, apertura de orden y cambio de estado
  de órdenes. Django delimita las transacciones; el paquete no hace `COMMIT`.

## Matriz de permisos

| Funcionalidad | Administrador | Recepcionista | Mecánico | Cliente Web |
|---|---|---|---|---|
| Reservas | Todas las operaciones | Todas las operaciones | Consulta de asignadas | Crear, ver propias y cancelar propias pendientes/confirmadas |
| Órdenes de servicio | Todas las operaciones | Todas las operaciones | Consultar/actualizar diagnóstico y avance de asignadas | Consultar solo las propias, sin información interna |
| Proveedores/compra | Mantenedor y órdenes de compra | Crear, consultar y editar borradores | Sin acceso | Sin acceso |
| Recepciones/boletas | Gestiona recepciones y emite boletas internas | Registra recepciones y emite boletas internas | Sin acceso | Consulta solo su comprobante interno |

La autorización se comprueba en vistas y servicios. Los enlaces condicionales de
plantilla son solo navegación; CSRF permanece habilitado. Los grupos se sincronizan
explícitamente con `python manage.py crear_roles`, tras instalar migraciones.

## Oracle / SQLite

Oracle sigue siendo la base objetivo. SQLite puede seleccionarse explícitamente en
desarrollo local con `SERVIEXPRESS_DATABASE=sqlite`; permite validar modelos, vistas
y servicios ORM, pero no verifica la serialización Oracle ni ejecuta procedimientos.
En Oracle, instale el esquema autorizado, luego `010_inventory_pkg.sql` y
`020_iteration2_pkg.sql`. Las llamadas a PL/SQL se efectúan solo si la conexión es
Oracle. Esta entrega no ejecutó scripts SQL/PLSQL ni aplicó migraciones.

## Verificación y límites

Las pruebas automatizadas cubren idempotencia, conflicto/cancelación de horarios,
privacidad de reservas, apertura única de órdenes, total calculado, transición de
estados y ausencia de cambios de stock al crear una compra. Las pruebas Oracle y de
concurrencia real requieren una instancia autorizada y paquete compilado.

La Iteración 3 agrega recepción con trazabilidad, consumo de repuestos al cerrar la
orden, boletas PDF internas, reportes y manuales. Notificaciones, integración Oracle,
despliegue y validación de aceptación siguen pendientes según `docs/iteracion_3.md`.
