# Escenarios funcionales compuestos

Los escenarios atraviesan más de una pantalla o módulo. Los casos con estado
Aprobado cubren componentes individuales; un escenario compuesto permanece
Pendiente hasta ejecutarse completo.

## SC-001 — Registro, verificación y vehículo propio

- **Módulos:** `accounts`, `customers`.
- **Objetivo:** recorrer desde registro hasta administración de un vehículo propio.
- **Precondiciones:** base de prueba y email de consola.
- **Datos de entrada:** usuario sintético, token de verificación y vehículo ficticio.
- **Pasos:** registrarse; verificar; iniciar sesión; agregar vehículo; probar acceso al vehículo de otra cuenta.
- **Resultado esperado:** cuenta habilitada y recurso propio accesible; recurso ajeno denegado.
- **Resultado obtenido:** hay pruebas de cada comportamiento, pero no una ejecución compuesta documentada.
- **Estado:** Pendiente.
- **Evidencia:** componentes en `apps/accounts/tests.py`.
- **Observaciones:** no utilizar direcciones de correo reales.

## SC-002 — Solicitud de reserva pública hasta gestión interna

- **Módulos:** `bookings`, `customers`, `staff`.
- **Objetivo:** recorrer disponibilidad, solicitud pública y resolución por personal autorizado.
- **Precondiciones:** agenda de prueba, servicio y usuario interno con permiso.
- **Datos de entrada:** fecha libre y fecha ocupada; datos de contacto sintéticos.
- **Pasos:** consultar disponibilidad; enviar solicitud; revisar como usuario autorizado; verificar reserva resultante.
- **Resultado esperado:** horario libre aceptado, ocupado rechazado y revisión limitada a personal autorizado.
- **Resultado obtenido:** los tests cubren disponibilidad, solicitud y revisión por componentes.
- **Estado:** Pendiente.
- **Evidencia:** `apps/bookings/test_public_portal.py`.
- **Observaciones:** confirmar el recorrido completo en un test de aceptación antes de marcar aprobado.

## SC-003 — Compra, recepción y actualización de inventario

- **Módulos:** `purchasing`, `suppliers`, `inventory`, `core`.
- **Objetivo:** validar el flujo desde una compra hasta el stock resultante y su evento Outbox.
- **Precondiciones:** proveedor, producto y usuario receptor sintéticos.
- **Datos de entrada:** orden y recepción parcial seguida de recepción total.
- **Pasos:** crear orden; consultar; recibir unidades; verificar stock y Outbox; repetir solicitud.
- **Resultado esperado:** stock refleja unidades aceptadas, la repetición no duplica y el evento permanece en la base relacional hasta despacharse.
- **Resultado obtenido:** compras/recepción e Outbox tienen tests por separado; no se documentó este recorrido integral.
- **Estado:** Pendiente.
- **Evidencia:** `apps/purchasing/tests.py`, `apps/inventory/tests.py`, `apps/core/test_outbox.py`.
- **Observaciones:** no conectar con datos de compras reales.

## SC-004 — Orden de trabajo hasta boleta interna

- **Módulos:** `workorders`, `inventory`, `billing`, `core`.
- **Objetivo:** recorrer la orden, consumo, finalización, emisión y descarga.
- **Precondiciones:** orden y stock sintéticos; permisos de personal y facturación.
- **Datos de entrada:** servicio y repuesto de prueba.
- **Pasos:** abrir orden; consumir repuesto; terminar; emitir boleta; descargar PDF; revisar eventos Outbox.
- **Resultado esperado:** transacciones relacionales consistentes, folio único y documento marcado interno.
- **Resultado obtenido:** servicios y pantallas se prueban en casos separados; escenario completo pendiente.
- **Estado:** Pendiente.
- **Evidencia:** `apps/workorders/tests.py`, `apps/billing/tests.py`, `apps/core/test_outbox.py`.
- **Observaciones:** la boleta no representa un documento tributario.

## SC-005 — Reporte operativo y exportación

- **Módulos:** `reports`, `inventory`, `workorders`.
- **Objetivo:** comparar el reporte filtrado con datos operativos sintéticos.
- **Precondiciones:** permiso de reporte; datos de stock y órdenes de prueba.
- **Datos de entrada:** filtro por período/estado y exportación CSV.
- **Pasos:** generar reporte; aplicar filtros; descargar CSV; comparar filas.
- **Resultado esperado:** pantalla y CSV contienen las mismas filas elegibles.
- **Resultado obtenido:** los tests de reporte/CSV pasan, pero no se conserva una evidencia de comparación del flujo compuesto.
- **Estado:** Pendiente.
- **Evidencia:** `apps/reports/tests.py`.
- **Observaciones:** no incluir datos personales en artefactos.

## SC-006 — Outbox opcional y recuperación

- **Módulos:** `core`, `config.mongodb`.
- **Objetivo:** comprobar que el negocio funciona con Mongo deshabilitado y que un evento puede publicarse al recuperarse el servicio.
- **Precondiciones:** SQLite temporal y, para integración, MongoDB de pruebas aislado.
- **Datos de entrada:** un evento sintético, Mongo deshabilitado/preflight fallido y luego disponible.
- **Pasos:** dejar pendiente; verificar admin sin Mongo; habilitar servicio de prueba; despachar y comprobar un documento por UUID.
- **Resultado esperado:** el Outbox relacional no se pierde y la republicación es idempotente.
- **Resultado obtenido:** pruebas unitarias simuladas y una integración Mongo local se reportaron en fases previas.
- **Estado:** Pendiente.
- **Evidencia:** `apps/core/test_outbox.py` y ejecución optativa histórica de `apps/core/test_outbox_mongodb.py`.
- **Observaciones:** no detener/reiniciar un servidor compartido; el resultado histórico no sustituye una prueba operativa controlada.
