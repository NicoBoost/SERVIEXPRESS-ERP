# Outbox, reintentos y recuperación

## Tabla relacional

`core_outbox_event` conserva el UUID único del evento, su tipo/acción, referencia
al agregado, instante UTC, payload validado, clave de deduplicación opcional y
estado de despacho. Los intentos y la próxima fecha de reintento son relacionales.
El payload no debe incluir credenciales, contraseñas, tokens, datos personales ni
texto libre. `last_error_code` guarda solo el nombre de la clase de error.
`last_attempt_at` registra el inicio del último intento, al reclamar la fila;
permanece vacío si el ping previo falla antes de reclamarla.

La escritura del Outbox participa en la transacción que realiza la acción de
negocio. Si una validación, cambio de stock o transición falla y se revierte, el
evento también se revierte. Si MongoDB está caído, el evento permanece pendiente
y el flujo del ERP no realiza ninguna llamada de red a MongoDB.

## Despacho operativo

```powershell
python manage.py migrate
python manage.py ensure_mongodb_indexes
python manage.py dispatch_outbox --batch-size 100
```

Programe el último comando periódicamente fuera del proceso web. Se puede ajustar
el lease con `--lease-seconds`; el lote y el lease deben ser enteros positivos.
Un fallo de preflight deja las filas intactas. Un fallo de escritura registra el
código del error, libera el lease y agenda reintento exponencial, con máximo de
una hora. Los eventos en `processing` cuyo lease vence pueden ser reclamados.

Si MongoDB está deshabilitado, la tarea de despacho omite la operación. Al
reactivar el servicio, las filas pendientes siguen disponibles. Un evento que se
insertó en MongoDB pero no alcanzó a marcarse como `delivered` se reenvía con el
mismo `_id`, sin duplicar el documento.

## Monitoreo de solo lectura

El panel `Administración > Core > Eventos del outbox` consulta exclusivamente
`core_outbox_event` en la base relacional. No hace ping ni consulta MongoDB, por
lo que continúa disponible con MongoDB apagado. El acceso requiere el permiso
de visualización de eventos del Outbox; no hay acciones de alta, edición ni
eliminación.

El resumen presenta:

- **Pendientes:** `pending` sin error de despacho previo.
- **Fallidos (reintento pendiente):** `pending` con `last_error_code`. No es un
  estado terminal; el despachador volverá a intentarlo cuando venza
  `next_attempt_at`.
- **En procesamiento:** `processing`; el contador de leases vencidos ayuda a
  identificar filas recuperables tras la caída de un proceso.
- **Entregados:** `delivered`, con `delivered_at` y `last_attempt_at`.

La lista muestra tipo/acción, referencia al agregado, estado, cantidad de
intentos, último intento, próxima ejecución, entrega y clase del último error.
No muestra `payload`, clave de deduplicación ni token de reclamación. Un evento
`delivered` significa que MongoDB confirmó la escritura en ese momento; no
certifica la presencia actual del documento después de una restauración de
MongoDB.
Para filas anteriores a la incorporación de `last_attempt_at`, el instante del
intento no puede reconstruirse; `delivered_at` se conserva como referencia para
las entregas históricas.

El panel es para supervisión, no para recuperación manual. No cambiar estados ni
eliminar filas desde el administrador. Para recuperar un respaldo de MongoDB,
seguir el procedimiento transaccional documentado abajo.

La reclamación usa una actualización condicional con lease. Con SQLite, operar
varios despachadores concurrentes puede producir bloqueos de escritura; mantener
un solo trabajador en ese backend. Validar varios trabajadores en el backend
relacional de producción (Oracle, si corresponde) antes de aumentar la
concurrencia.

## Backup y restauración

1. Respaldar la base relacional, incluyendo `core_outbox_event`, y MongoDB como
   componentes separados. Definir ventanas y retención con el responsable del
   sistema; no hay borrado automático de eventos entregados.
2. En una restauración normal, restaurar ambos respaldos y ejecutar el despacho
   para vaciar eventos pendientes.
3. Si se restaura MongoDB a un punto anterior y faltan documentos que el Outbox
   ya marcó como entregados, marcar como `pending` las filas entregadas del rango
   afectado en la base relacional, limpiando `delivered_at`, `claim_token` y
   `locked_until`, y fijando `next_attempt_at` al momento actual. Realizarlo en
   una transacción controlada y con respaldo previo; después ejecutar el
   despachador. Los upserts por `_id` insertan documentos ausentes y dejan intactos
   los ya restaurados.
4. Si la base relacional se restaura a una copia anterior a ciertos cambios, solo
   los eventos presentes en esa copia pueden republicarse. MongoDB no es una fuente
   de reconstrucción para las tablas operativas.
5. Comparar conteos por período y muestras por `_id`, revisar errores y pendientes
   antes de volver al servicio normal. No borrar el Outbox ni reemplazar la base
   relacional como parte de esta recuperación.

Los eventos entregados se conservan para permitir auditoría y reenvío tras una
restauración. Si el volumen requiere archivado o purga, definir previamente
retención, respaldo verificable y procedimiento de recuperación; no agregar TTL
directo a las colecciones.
