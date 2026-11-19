# Casos White Box

`Aprobado` indica una prueba existente que pasó en la suite completa registrada
el 17-11-2026 (110 ejecutadas; 108 aprobadas, 2 omitidas, 0 fallidas). `Pendiente`
indica un caso diseñado o un backend no probado. No se ejecutó una suite nueva
para crear este catálogo.

## Cuentas

### WB-001 — Registro, verificación y activación
- **Módulo:** `accounts`.
- **Objetivo:** comprobar persistencia y ramas de registro/verificación.
- **Precondiciones:** SQLite de prueba; correo de consola o mock, sin SMTP real.
- **Datos de entrada:** formulario sintético, token válido y token vencido.
- **Pasos:** registrar cuenta; inspeccionar estado inicial; verificar; probar token vencido.
- **Resultado esperado:** cuenta no verificada inicialmente; verificación válida activa una vez; token vencido es rechazado.
- **Resultado obtenido:** las pruebas correspondientes de `RegistroClienteTests` pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/accounts/tests.py`: `test_registration_creates_inactive_customer_role_and_verification_email`, `test_email_verification_creates_customer_and_enables_login_once`, `test_expired_verification_token_is_rejected`.
- **Observaciones:** ejecución cubierta por la suite completa registrada.

## Clientes

### WB-002 — Normalización y comando de seed idempotente
- **Módulo:** `customers`.
- **Objetivo:** verificar normalización de documento y que repetir el seed no duplique filas.
- **Precondiciones:** base de prueba aislada.
- **Datos de entrada:** documento con espacios/minúsculas; ejecución repetida de `seed_vehiculos`.
- **Pasos:** normalizar documento; ejecutar dos veces el comando; consultar cliente y vehículo.
- **Resultado esperado:** documento canónico y un solo cliente/vehículo relacionado.
- **Resultado obtenido:** las pruebas de normalización e idempotencia pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/customers/tests.py`: `NormalizacionClienteTests`, `SeedVehiculosCommandTests`.
- **Observaciones:** no equivale a cobertura completa de CRUD de clientes.

## Personal

### WB-003 — Matriz de roles y campos del formulario
- **Módulo:** `staff`.
- **Objetivo:** verificar permisos definidos por rol y que el formulario no asigne cuentas.
- **Precondiciones:** importación de la matriz de permisos del proyecto.
- **Datos de entrada:** los cuatro roles configurados.
- **Pasos:** inspeccionar permisos por rol y campos de `EmpleadoForm`.
- **Resultado esperado:** roles esperados; Cliente Web sin permisos de mantenedores; sin permiso de borrado; el formulario no contiene `usuario`.
- **Resultado obtenido:** las aserciones de `RolesTests` pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/staff/tests.py`.
- **Observaciones:** no cubre CRUD HTTP de empleados.

## Proveedores

### WB-004 — Validación y autorización del mantenedor
- **Módulo:** `suppliers`.
- **Objetivo:** verificar validación de `ProveedorForm` y permisos del mantenedor genérico.
- **Precondiciones:** rol con y sin permisos de proveedor; datos sintéticos conformes al formulario real.
- **Datos de entrada:** formulario válido e inválido según campos definidos por `ProveedorForm`.
- **Pasos:** validar formulario; ejercitar vistas genéricas de lista, alta, cambio y desactivación.
- **Resultado esperado:** entradas inválidas rechazadas; operaciones permitidas solo con el permiso correspondiente.
- **Resultado obtenido:** no existe una prueba automatizada de proveedores en `apps/suppliers/tests.py`.
- **Estado:** Pendiente.
- **Evidencia:** caso propuesto; no hay resultado de ejecución.
- **Observaciones:** confirmar reglas concretas del formulario al implementar el test; no inferirlas de otros módulos.

## Inventario

### WB-005 — Validación de ajuste y consistencia transaccional
- **Módulo:** `inventory`.
- **Objetivo:** cubrir deltas válidos/invalidos y no modificar stock ante rechazo.
- **Precondiciones:** repuesto creado en la base de prueba.
- **Datos de entrada:** entradas/salidas con signo, delta cero, tipo inválido y salida que deja stock negativo.
- **Pasos:** llamar `validar_ajuste` y `ajustar_stock`; consultar stock y movimiento.
- **Resultado esperado:** solo ajustes válidos persisten movimiento y cantidad; errores dejan stock intacto.
- **Resultado obtenido:** las pruebas de validación y ajuste local pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/inventory/tests.py`: `ValidacionAjusteStockTests`, `AjusteStockTests`.
- **Observaciones:** el caso de paquete PL/SQL sustituye `connection.vendor` con un mock; no valida un servidor Oracle.

## Reservas

### WB-006 — Disponibilidad, conflictos e idempotencia
- **Módulo:** `bookings`.
- **Objetivo:** comprobar reglas del servicio de reservas y protección contra duplicados.
- **Precondiciones:** horario y entidades de prueba; usuario con permisos adecuados.
- **Datos de entrada:** horario disponible, solapamiento, solicitud repetida y reserva cancelada.
- **Pasos:** crear/reservar, repetir solicitud, probar solapamientos y cancelación.
- **Resultado esperado:** una reserva por solicitud idempotente; conflictos rechazados; reintento tras cancelación según reglas existentes.
- **Resultado obtenido:** las pruebas de servicios y portal pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/bookings/tests.py` y `apps/bookings/test_public_portal.py`.
- **Observaciones:** incluye ramas de disponibilidad y permisos en el servidor.

## Órdenes de trabajo

### WB-007 — Transiciones y rollback por falta de stock
- **Módulo:** `workorders`.
- **Objetivo:** validar transiciones permitidas y atomicidad con consumo de repuestos.
- **Precondiciones:** orden de prueba y detalle de repuesto.
- **Datos de entrada:** transición inválida y finalización con stock insuficiente.
- **Pasos:** intentar transición; finalizar con stock válido e insuficiente; consultar orden, stock y eventos.
- **Resultado esperado:** transición inválida rechazada; fallo de stock revierte consumos y no termina la orden.
- **Resultado obtenido:** las pruebas de transición, consumo y rollback pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/workorders/tests.py`: `test_transicion_de_estado_invalida_se_rechaza`, `test_stock_insuficiente_revierte_consumos_y_no_finaliza_la_orden`.
- **Observaciones:** el evento Outbox participa en la transacción relacional.

## Compras

### WB-008 — Recepciones parciales, totales e idempotentes
- **Módulo:** `purchasing`.
- **Objetivo:** verificar cálculo de cantidades aceptadas y actualización de estado/stock.
- **Precondiciones:** orden y detalle de compra sintéticos.
- **Datos de entrada:** recepción parcial, recepción total, exceso y cantidad dañada inválida.
- **Pasos:** registrar recepciones; repetir un envío; probar cantidades inválidas.
- **Resultado esperado:** solo unidades aceptadas afectan stock; reenvío no duplica; inválidos no alteran registros.
- **Resultado obtenido:** las pruebas de recepción y rechazo pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/purchasing/tests.py`.
- **Observaciones:** base de prueba aislada.

## Facturación

### WB-009 — Total, permisos y folio idempotente
- **Módulo:** `billing`.
- **Objetivo:** verificar cálculo, autorización y reintento de emisión.
- **Precondiciones:** orden terminada y permiso de emisión.
- **Datos de entrada:** líneas de servicio/repuestos; repetición de emisión; usuario sin permiso.
- **Pasos:** emitir dos veces; comparar total/folio; intentar emisión sin permiso y con orden no terminada.
- **Resultado esperado:** total correcto, una sola boleta/folio y errores de autorización/estado.
- **Resultado obtenido:** las pruebas de servicio y permisos pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/billing/tests.py`: `test_emision_calcula_total_y_reintento_no_duplica_folio`, `test_requiere_permiso_y_la_orden_debe_estar_terminada`.
- **Observaciones:** la boleta está documentada como documento interno, no tributario.

## Reportes

### WB-010 — Filtros, exportación y autorización
- **Módulo:** `reports`.
- **Objetivo:** verificar construcción de reportes y control de permisos.
- **Precondiciones:** órdenes, stock y permisos de reporte de prueba.
- **Datos de entrada:** rango de fechas, estado, stock bajo y tipo financiero.
- **Pasos:** construir reporte; solicitar CSV; probar usuario sin permiso financiero.
- **Resultado esperado:** filtros aplicados; CSV contiene solo filas elegibles; reporte financiero denegado sin permiso.
- **Resultado obtenido:** las pruebas de filtros, CSV y permisos pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/reports/tests.py`.
- **Observaciones:** cobertura numérica no medida.

## Core y Outbox

### WB-011 — Validación, dedupe y atomicidad del Outbox
- **Módulo:** `core`.
- **Objetivo:** verificar payload permitido, clave idempotente y rollback junto al negocio.
- **Precondiciones:** base SQLite temporal.
- **Datos de entrada:** evento válido repetido, clave conflictiva, clave sensible y excepción en transacción.
- **Pasos:** encolar/repetir; provocar error; consultar fila.
- **Resultado esperado:** una fila por clave; datos sensibles rechazados; rollback elimina el evento de prueba.
- **Resultado obtenido:** pruebas de dedupe, validación y rollback pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/core/test_outbox.py`, clase `OutboxEnqueueTests`.
- **Observaciones:** no se modificaron entidades operativas.

### WB-012 — Despacho apagado, error y recuperación
- **Módulo:** `core`.
- **Objetivo:** verificar estados, intentos, backoff y reintento.
- **Precondiciones:** evento en base SQLite temporal; PyMongo simulado.
- **Datos de entrada:** Mongo deshabilitado, error de preflight, error de escritura y respuesta confirmada.
- **Pasos:** ejecutar despacho en cada condición; revisar estado y fechas.
- **Resultado esperado:** deshabilitado/no disponible no marca entregado; escritura fallida vuelve a pending; éxito acknowledged permite entrega.
- **Resultado obtenido:** pruebas unitarias correspondientes pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/core/test_outbox.py`, clase `OutboxDispatchTests`.
- **Observaciones:** los fallos Mongo de esta clase son simulados.

### WB-013 — Métricas y permisos del panel
- **Módulo:** `core`.
- **Objetivo:** contrastar conteos por estado y acceso de solo lectura.
- **Precondiciones:** filas sintéticas en los estados soportados y usuario con permiso de visualización.
- **Datos de entrada:** pending sin error, pending con error, processing vencido y delivered.
- **Pasos:** obtener snapshot; abrir lista/detalle; intentar POST de alta, cambio y borrado.
- **Resultado esperado:** conteos separados; payload/dedupe no visibles; operaciones mutables no alteran filas.
- **Resultado obtenido:** pruebas de métricas y admin read-only pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/core/test_outbox.py`, clase `OutboxMonitoringTests`.
- **Observaciones:** la paginación de 51 filas se verificó aparte en SQLite temporal, 50+1 IDs únicos.

### WB-014 — Exclusión por lease vigente
- **Módulo:** `core`.
- **Objetivo:** comprobar que una segunda reclamación no toma una fila con lease vivo.
- **Precondiciones:** una fila pending en test DB.
- **Datos de entrada:** dos reclamaciones secuenciales con el mismo instante y lease futuro.
- **Pasos:** reclamar una vez y repetir inmediatamente.
- **Resultado esperado:** primera reclamación exitosa; segunda vacía; contador de intentos igual a uno.
- **Resultado obtenido:** la prueba determinista pasó en SQLite.
- **Estado:** Aprobado.
- **Evidencia:** `apps/core/test_outbox.py`: `test_second_dispatcher_cannot_take_a_live_lease`.
- **Observaciones:** no demuestra concurrencia multiproceso en Oracle.

### WB-015 — Carrera multiproceso en backend relacional
- **Módulo:** `core`.
- **Objetivo:** competir dos despachadores por una fila en una base compartida.
- **Precondiciones:** backend de prueba concurrente, dos conexiones y evento pending.
- **Datos de entrada:** dos workers sincronizados por barrera.
- **Pasos:** arrancar ambos workers y comparar tokens, intentos y resultado de publicación.
- **Resultado esperado:** solo un worker reclama el evento vigente.
- **Resultado obtenido:** omitido con SQLite por bloqueo de escritores; Oracle no ejecutado.
- **Estado:** Pendiente.
- **Evidencia:** el método existe en `apps/core/test_outbox.py`; la suite SQLite lo reportó como omitido.
- **Observaciones:** ejecutar contra el backend relacional objetivo antes de habilitar varios workers.

### WB-016 — Integración aislada con MongoDB
- **Módulo:** `core`.
- **Objetivo:** validar colecciones, persistencia y repetición con el mismo `_id`.
- **Precondiciones:** MongoDB de pruebas y flag opt-in; nombre de base aleatorio.
- **Datos de entrada:** eventos audit y workorder, preflight simulado fallido y lease expirado.
- **Pasos:** confirmar que falla preflight sin reclamar; publicar al Mongo local; reintentar un evento ya insertado.
- **Resultado esperado:** documentos validados, estado delivered y un documento por UUID.
- **Resultado obtenido:** una ejecución anterior con Mongo local aprobó la prueba.
- **Estado:** Aprobado.
- **Evidencia:** `apps/core/test_outbox_mongodb.py`, `test_outbox_events_persist_in_their_validated_collections`.
- **Observaciones:** resultado histórico de integración; omitido en la suite ordinaria.
