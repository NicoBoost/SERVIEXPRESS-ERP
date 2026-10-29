# Iteración 3 — recepción, inventario, boletas y reportes

## Alcance implementado

- Recepciones parciales y totales para compras enviadas. Cada solicitud lleva UUID
  idempotente y un documento de proveedor único; cantidades fuera de lo pendiente se
  rechazan. El usuario registra cantidades dañadas y observaciones. Solo las unidades
  aceptadas aumentan stock.
- El servicio bloquea la orden y sus líneas, guarda recepción/detalles, movimientos y
  nuevo estado en una transacción. Los reenvíos con el mismo token devuelven la
  recepción original. El estado pasa a parcialmente recibido o recibido conforme a
  las cantidades registradas.
- Finalizar una orden de servicio consume sus repuestos una única vez y crea un
  movimiento trazable por cada línea. Si el stock no alcanza, la transacción completa
  se revierte y la orden no se finaliza.
- Ajustes de inventario requieren un motivo, usuario y delta válido; el stock no puede
  quedar negativo. En Oracle las escrituras delegan en `PKG_INVENTARIO`; los flujos
  locales de SQLite usan ORM transaccional para desarrollo y pruebas.
- Boletas internas PDF con folio `INT-...` único, snapshot de datos, servicios,
  repuestos, subtotales y total. Una orden solo puede tener una. El PDF advierte que
  no es boleta tributaria ni DTE, no acredita pago y no determina IVA u otro impuesto.
- Reportes de órdenes, reservas, compras por proveedor, recepciones, movimientos,
  stock bajo y boletas internas; permiten rango de fechas, estado, mecánico/proveedor
  según corresponda y exportación CSV. Los importes de boletas son facturados, no
  necesariamente pagados.
- Los permisos se asignan por rol y se validan en servidor; los clientes solo pueden
  consultar boletas de sus propias órdenes.
- La recepción se contabiliza por unidades físicamente recibidas para cerrar la orden;
  las unidades dañadas se registran como diferencia y no suman al stock. No hay flujo
  automático de reposición o devolución de producto dañado.
- No se añadieron notificaciones por correo: el proyecto no tenía un flujo/destinatarios
  aprobados para este alcance.

## Modelo y migraciones

Se agregan la clave de idempotencia de recepción, el detalle de cantidades dañadas y
observaciones, referencias desde movimientos a su origen y el snapshot/document type
de la boleta. `archivo` se conserva por compatibilidad y no se usa: el PDF se genera
bajo demanda. Las migraciones nuevas son aditivas; la clave UUID se completa con una
migración de datos antes de aplicar su restricción única.

Los archivos de migración se generaron, pero no se ejecutó `migrate` contra la base
local del proyecto ni Oracle. La suite Django crea y destruye su propia base temporal
de pruebas. El equipo debe revisar y aprobar la aplicación en la base objetivo.

## Pruebas y estado

La validación local final ejecutó `manage.py test`: 49 pruebas aprobadas. También
pasaron `manage.py check`, `makemigrations --check --dry-run` (“No changes detected”),
`compileall` y la carga de las siete plantillas afectadas. Las pruebas cubren permisos,
recepción parcial/total, daños, cantidades excesivas, idempotencia, actualización del
stock, movimiento de salida, rollback por stock insuficiente, emisión PDF, folio único
y filtros/exportación de reportes.

SQLite no reproduce el bloqueo de filas Oracle ni demuestra ausencia de carreras bajo
carga. No se conectó Oracle, no se compilaron los paquetes PL/SQL y no se ejecutó
ninguna migración contra Oracle.

## Pendientes antes de producción

1. Acordar datos tributarios, reglas de impuestos y autorización de un DTE con asesoría
   competente. Esta aplicación genera solo comprobantes internos.
2. Autorizar instancia, PDB, esquema y ventana de despliegue; revisar/aplicar las
   migraciones de todas las iteraciones.
3. Compilar `010_inventory_pkg.sql`, `020_iteration2_pkg.sql` y
   `030_iteration3_pkg.sql` y validar su compatibilidad con los nombres/columnas reales
   de Oracle.
4. Ejecutar integración/concurrencia en Oracle, comprobar restricciones e índices, y
   documentar restauración/rollback respaldado antes de publicar.
5. Configurar HTTPS, secretos, hosts, CSRF, cookies seguras y respaldos.

No se declara validada la integración Oracle ni la emisión de documentos tributarios.
