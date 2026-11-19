# Plan White Box

## Objetivo y alcance

Verificar las unidades internas de las once aplicaciones desplegadas en
`INSTALLED_APPS`: `accounts`, `customers`, `staff`, `suppliers`, `inventory`,
`bookings`, `workorders`, `purchasing`, `billing`, `reports` y `core`.
El plan incluye validaciones, ramas positivas/negativas, persistencia ORM,
transacciones, permisos y errores. No reemplaza los tests existentes.

## Entorno seguro

- Usar el test runner de Django, que prepara una base aislada.
- Para pruebas ordinarias fijar `SERVIEXPRESS_DATABASE=sqlite` y
  `MONGODB_ENABLED=False` en la configuración de desarrollo de Doppler.
- `DJANGO_SECRET_KEY` debe estar configurado; Django no carga archivos `.env`.
- No cargar datos reales ni ejecutar migraciones contra bases productivas.
- Los mocks de PyMongo verifican errores sin depender de un servidor.
- La integración real MongoDB requiere `SERVIEXPRESS_RUN_MONGODB_INTEGRATION=1`
  y una base Mongo aislada creada por la prueba.

## Cobertura por módulo

| Módulo | Lógica/ramas a verificar |
|---|---|
| `accounts` | normalización RUT, verificación y expiración de tokens, activación, errores de SMTP, límites y permisos |
| `customers` | normalización, vínculos de cuenta, idempotencia del comando de seed |
| `staff` | matriz de permisos por rol, ausencia de permisos de borrado y campos no asignables |
| `suppliers` | validación del formulario, autorización de altas/cambios/desactivación en mantenedores genéricos |
| `inventory` | signos/tipos de delta, stock negativo, transacción, rollback, paquete Oracle cuando el backend sea Oracle |
| `bookings` | disponibilidad, colisiones, días no hábiles, idempotencia y autorización |
| `workorders` | transiciones válidas, persistencia, consumo de stock, rollback por stock insuficiente |
| `purchasing` | cálculos de líneas, recepción parcial/total, cantidades inválidas y duplicación por reenvío |
| `billing` | permisos, estado de orden, totales y folio idempotente |
| `reports` | filtros de fechas/estado y permisos por tipo de reporte |
| `core` | Outbox transaccional, validación de payload, dedupe, backoff, leases, panel y Mongo opcional |

## Ejecución

```powershell
doppler run -- python manage.py test
```

Para aislar el Outbox:

```powershell
doppler run -- python manage.py test apps.core.test_outbox
```

Para la integración MongoDB, revisar primero el alcance de limpieza del test y
usar solo un servidor/base de pruebas:

```powershell
$env:SERVIEXPRESS_RUN_MONGODB_INTEGRATION = "1"
doppler run -- python manage.py test apps.core.test_outbox_mongodb
```

## Criterios de salida

- Los tests existentes pasan sin suprimir casos.
- Los errores esperados no dejan datos parciales.
- Los estados del Outbox y las fechas reflejan las operaciones observadas.
- Las pruebas optativas omitidas quedan identificadas con su motivo.
- La compatibilidad con Oracle solo se informa después de ejecutar en Oracle.

## Referencias

Los casos con estado y evidencia están en `test_cases.md`; el mapa cualitativo
de pruebas y brechas está en `coverage.md`.
