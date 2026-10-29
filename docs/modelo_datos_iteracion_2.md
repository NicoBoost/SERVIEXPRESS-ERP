# Modelo de datos — Iteraciones 2 y 3

Las claves numéricas `BigAutoField` usan la generación de Django/Oracle; las FK son
protegidas para preservar historial. Campos monetarios usan `DecimalField`. Totales
de órdenes se calculan desde el detalle y no se aceptan desde formularios.

## Diagrama lógico

```text
Cliente 1 ─── N Vehiculo
Cliente 1 ─── N Reserva N ─── 0..1 Empleado (mecánico)
Vehiculo 1 ── N Reserva
Reserva 0..1 ─── 1 OrdenServicio ─── N DetalleServicio
Vehiculo 1 ── N OrdenServicio ────── N RepuestoOrden N ─── 1 Repuesto
Empleado 0..1 ─ N OrdenServicio; Usuario 1 ─── N OrdenServicio (abierta_por)
Proveedor 1 ─── N OrdenCompra ────── N DetalleOrdenCompra N ─── 1 Repuesto
OrdenCompra 1 ─ N RecepcionMercaderia ─ N DetalleRecepcion ─ N DetalleOrdenCompra
OrdenServicio 1 ─ 0..1 Boleta
Repuesto 1 ─ N MovimientoInventario; movimiento ligado opcionalmente a recepción u orden
Feriado: calendario independiente, fecha única.
```

## Entidades y restricciones

| Tabla | Relaciones y claves | Restricciones/reglas |
|---|---|---|
| `bookings_feriado` | PK `id` | `fecha` única; activación lógica. |
| `bookings_reserva` | PK `id`; FK a cliente, vehículo y mecánico nullable | Solicitud UUID única; duración positiva; índice mecánico/inicio/estado y cliente/inicio; horario solapado se valida transaccionalmente. |
| `workorders_ordenservicio` | PK `id`; FK cliente, vehículo, reserva opcional OneToOne, mecánico opcional y usuario que abre | Número único; índices cliente/fecha y mecánico/estado. Una reserva no puede generar dos órdenes. |
| `workorders_detalleservicio` | PK `id`; FK a orden | Horas positivas y precio/hora no negativo. Subtotal calculado en servidor. |
| `workorders_repuestoorden` | PK `id`; FK a orden y repuesto | Único orden/repuesto; cantidad positiva y precio no negativo. Es un presupuesto/registro de trabajo, no descuenta stock. |
| `inventario_repuesto` | PK `id` | SKU único; precio y existencias no negativos; consulta de stock actual y mínimo. |
| `inventario_movimiento` | PK `id`; FK a repuesto, usuario/empleado opcionales; vínculo OneToOne opcional a detalle de recepción o línea de consumo | Tipo/delta coherentes, delta distinto de cero, vínculo de origen único para impedir doble stock y trazabilidad de actor/documento. |
| `purchasing_ordencompra` | PK `id`; FK proveedor y usuario responsable | Número único; índice proveedor/fecha; transiciones controladas. |
| `purchasing_detalleordencompra` | PK `id`; FK orden y repuesto | Único orden/repuesto; cantidad positiva y precio no negativo. |
| `purchasing_recepcion` | PK `id`; FK orden y usuario receptor | Documento del proveedor único; UUID de solicitud único para idempotencia. |
| `purchasing_detallerecepcion` | PK `id`; FK recepción y línea de orden | Único por recepción/línea; cantidad recibida positiva; dañadas no superan recibidas; dañadas no ingresan al stock. |
| `billing_boleta` | PK `id`; FK OneToOne a orden de servicio | Folio interno único, tipo `INTERNO`, snapshot del documento y total no negativo; orden terminada. No es DTE. |

Las tablas de cliente, vehículo, empleado, proveedor, repuesto y movimientos de
inventario de Iteración 1 se reutilizan; no se duplican. Las cardinalidades y
restricciones definitivas están en los modelos Django y sus migraciones versionadas.

## Estados y reglas

- Reserva: pendiente → confirmada → en atención → completada; cancelación solo desde
  pendiente o confirmada. Canceladas/completadas liberan el horario.
- Orden de servicio: abierta → diagnosticada → en reparación ↔ pendiente de repuestos
  → terminada. Al terminar se consumen sus repuestos una vez; stock insuficiente
  revierte toda la operación. Órdenes terminadas/entregadas quedan bloqueadas.
- Compra: borrador → enviada → parcialmente recibida → recibida, o
  cancelada antes de una recepción. Solo borradores permiten editar líneas.
- Las cantidades y subtotales se recalculan o validan en servidor; las unidades
  aceptadas ingresan al stock con un movimiento dentro de la transacción de recepción.
- Oracle bloquea filas y delega escrituras críticas a paquetes PL/SQL. SQLite sirve
  para desarrollo/pruebas, pero no verifica la concurrencia real de Oracle.
- Las boletas conservan snapshot de los datos. El importe facturado no demuestra pago.
