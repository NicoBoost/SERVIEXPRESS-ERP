# Arquitectura híbrida de auditoría

## Fuentes de verdad

SQLite (o el backend relacional explícitamente seleccionado para el despliegue)
mantiene la autoridad sobre usuarios, reservas, inventario, compras, órdenes y
boletas. MongoDB conserva documentos append-only para consulta de auditoría y no
reemplaza Django ORM ni replica las entidades completas.

Los eventos se insertan en `core_outbox_event` dentro de la misma transacción
Django que confirma el cambio de negocio. Los servicios no llaman a MongoDB.
`dispatch_outbox` es un proceso separado y opcional; si MongoDB está deshabilitado
o fuera de línea, los eventos siguen en el Outbox y las operaciones del ERP no
esperan por esa base.

Los paquetes PL/SQL actuales dejan la transacción bajo control de Django. La
garantía de Outbox requiere que los paquetes de cada despliegue sigan sin ejecutar
`COMMIT`; hay que confirmar esta condición en Oracle antes de habilitar allí la
auditoría.

## Entrega e idempotencia

El despachador reclama cada fila mediante una actualización condicional y un lease
con token de reclamación; no conserva una transacción SQL abierta durante la
llamada de red. Un lease vencido permite recuperar trabajo abandonado por un
proceso terminado.

Los documentos usan el UUID de Outbox como `_id`. Se publican con `$setOnInsert`
y upsert. Si MongoDB confirma la inserción pero el proceso termina antes de marcar
la fila como entregada, el reintento conserva el mismo `_id` y no crea otro
documento. La garantía es entrega al menos una vez con efecto idempotente, no una
transacción distribuida ni “exactly once”.

Las claves `dedupe_key` únicas se usan cuando existe un identificador de operación
estable o una transición material identificable. En solicitudes ya idempotentes
se reutiliza su UUID. Las actualizaciones de órdenes/reservas registran solo
cambios efectivos. No se asigna una clave común a operaciones repetibles
legítimamente, como ajustes sucesivos de stock.

## Operación

1. Configurar `MONGODB_ENABLED=True` solo en los procesos que usarán el despachador.
2. Ejecutar `python manage.py migrate` en el backend relacional autorizado para
   crear la tabla del Outbox.
3. Ejecutar `python manage.py ensure_mongodb_indexes` una vez por base MongoDB.
   El comando crea las dos colecciones con validadores y los índices declarados;
   no se ejecuta durante el arranque de Django.
4. Programar `python manage.py dispatch_outbox --batch-size 100` como tarea
   periódica externa. En Windows puede programarse con el Programador de tareas.
5. Supervisar la salida del comando y las filas pendientes. Los fallos de
   escritura se devuelven a `pending` con backoff exponencial limitado a una hora;
   se almacena el tipo de error, no su texto ni detalles de conexión.
6. Usar `Administración > Core > Eventos del outbox` para consultar conteos y
   filas operativas. Es una vista de solo lectura sobre el Outbox relacional y
   no depende de la disponibilidad de MongoDB.

Si MongoDB está deshabilitado, el comando de despacho omite la conexión. Si el
ping previo falla, no reclama las filas. Después de un fallo durante una escritura,
la fila vuelve a quedar disponible para un intento posterior.

## Eventos emitidos

- `audit_events`: alta/verificación de cuenta, reservas, cambios de inventario,
  compras/recepciones y emisión de documentos internos.
- `workorder_events`: apertura, actualización efectiva de campos y transiciones
  de órdenes de trabajo.

Un consumo de repuestos y la transición de la orden a terminada son acciones
distintas y tienen sus respectivos eventos; no se vuelca una copia de la fila de
orden o movimiento. Los documentos no contienen contraseñas, tokens, credenciales,
correos, teléfonos, nombres ni texto libre del usuario.

Los IDs de actor y entidad son referencias a claves relacionales, no claves
foráneas entre bases. La validación también se realiza en el servicio de Outbox;
MongoDB aplica `$jsonSchema` en las colecciones tras ejecutar el comando de
provisión.

## Pruebas y despliegue

Las pruebas unitarias usan la base SQLite aislada de Django y dobles de PyMongo.
No conectan con bases de negocio. La integración manual debe usar una base Mongo
con nombre de pruebas y credenciales de pruebas. SQLite no demuestra concurrencia
de fila de Oracle; las reclamaciones de Outbox se basan en compare-and-set y
requieren prueba en cada backend relacional habilitado.
