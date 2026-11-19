# Colecciones de auditoría MongoDB

Los documentos son proyecciones inmutables de eventos. El campo `_id` es el UUID
canónico del evento del Outbox como cadena BSON; una repetición de publicación
usa el mismo `_id`. Los IDs relacionales se conservan como referencias numéricas
int64, salvo IDs UUID que permanecen como cadenas. Todas las fechas se envían como
`datetime` UTC y se almacenan como BSON Date.

## `audit_events`

### Propósito y documento

Registra acciones relevantes fuera del ciclo de vida de órdenes: cuentas,
reservas, stock, compras, recepciones y documentos internos.

```javascript
{
  _id: "UUID canónico",
  schema_version: 1,
  event_type: "inventory.stock_adjusted",
  occurred_at: ISODate("... UTC"),
  actor: { user_id: NumberLong(17) }, // null para acciones anónimas
  target: { type: "part", id: NumberLong(31) },
  correlation_id: "UUID opcional",
  metadata: { movement_type: "ENTRADA", delta: 4 }
}
```

Tipos: `_id` string, `schema_version` int32, `event_type` string enumerado,
`occurred_at` BSON Date, `actor`/`target`/`metadata` documentos, `user_id` y
objetivos numéricos int32/int64 o IDs string. `correlation_id` es opcional.
`metadata` contiene solo valores tipados y permitidos para la acción; no contiene
contenido de formularios.

### Índices y validación

- `_id` único incorporado por MongoDB.
- `{ "target.type": 1, "target.id": 1, "occurred_at": -1 }`
- `{ "actor.user_id": 1, "occurred_at": -1 }`
- `{ "event_type": 1, "occurred_at": -1 }`
- Validador `$jsonSchema` estricto; documentos, actor, target e identificadores
  deben tener tipos y campos requeridos.

### Referencias y ciclo de vida

`actor.user_id` y `target.id` son referencias blandas a las tablas relacionales.
Los eventos se agregan con upsert `$setOnInsert`; no se actualizan ni borran por
cascada al cambiar o desactivar una entidad. No hay TTL configurado.

## `workorder_events`

### Propósito y documento

Registra la apertura de una orden, la lista de campos cambiados en actualizaciones
efectivas y cada transición de estado.

```javascript
{
  _id: "UUID canónico",
  schema_version: 1,
  event_type: "workorder.state_changed",
  occurred_at: ISODate("... UTC"),
  order_id: NumberLong(23),
  order_number: "OS-...",
  actor: { user_id: NumberLong(17) },
  from_state: "EN_REPARACION",
  to_state: "TERMINADA",
  changed_fields: []
}
```

`order_id` es la PK relacional; `order_number` ayuda a localizar la orden. En
aperturas `from_state` es null; en transiciones ambos estados están presentes.
`changed_fields` incluye solo nombres de campos permitidos, nunca valores de
diagnóstico, trabajos u observaciones. Actor y fechas usan los mismos tipos que
en `audit_events`.

### Índices, validación y ciclo de vida

- `_id` único incorporado por MongoDB.
- `{ "order_id": 1, "occurred_at": -1 }`
- Validador `$jsonSchema` estricto para el documento, actor, estados y array de
  nombres de campo.
- Append-only; rectificaciones se añaden como otro evento. No se borran junto con
  una orden ni tienen TTL.

## Provisión

`python manage.py ensure_mongodb_indexes` crea las colecciones si no existen,
instala los validadores (o los actualiza en una colección existente) y aplica los
índices. Ejecutarlo con MongoDB habilitado y una cuenta con permisos de creación
de colección/índice y `collMod`. No ejecuta drop ni elimina documentos.
