# White Box Testing

## Alcance

White Box documenta pruebas de las funciones, servicios, ramas, validaciones,
operaciones ORM, transacciones, permisos y tratamiento de errores internos.
Mantiene la ejecución automática en `apps/` y usa estos documentos como plan,
catálogo y registro, sin copiar pruebas Django.

## Módulos inspeccionados

| Módulo | Código interno relevante | Pruebas existentes observadas |
|---|---|---|
| `accounts` | registro, verificación, autenticación, recuperación, vehículos | `apps/accounts/tests.py` |
| `customers` | normalización de identificadores, formularios, seed de vehículos | `apps/customers/tests.py` |
| `staff` | roles y permisos; formulario de empleado | `apps/staff/tests.py` |
| `suppliers` | formulario y mantenedores genéricos con permisos | `apps/suppliers/tests.py` es un marcador sin casos |
| `inventory` | validación de ajustes, stock, entradas y consumos | `apps/inventory/tests.py` |
| `bookings` | disponibilidad, idempotencia, colisiones y transiciones | `apps/bookings/tests.py`, `apps/bookings/test_public_portal.py` |
| `workorders` | apertura, cambios de estado, consumo y rollback de stock | `apps/workorders/tests.py` |
| `purchasing` | órdenes, recepción parcial/total e idempotencia | `apps/purchasing/tests.py` |
| `billing` | permisos, cálculo e idempotencia de boletas | `apps/billing/tests.py` |
| `reports` | filtros, exportación CSV y permisos | `apps/reports/tests.py` |
| `core` | mantenedores genéricos, Outbox, administración y conexión documental | `apps/core/tests.py`, `apps/core/test_outbox.py`, `apps/core/test_outbox_mongodb.py` |

## Estrategia

- Ejecutar la lógica relacional con la base aislada del test runner.
- Verificar que errores de validación y rollback no dejen cambios parciales.
- Simular errores PyMongo con mocks en pruebas unitarias.
- Ejecutar la integración MongoDB solo contra una base aislada y con autorización
  para crear y eliminar esa base temporal.
- Ejecutar concurrencia real en el mismo backend relacional del despliegue. Los
  resultados SQLite no certifican Oracle.
- No generar porcentajes de cobertura sin una ejecución de herramienta que los
  produzca.

El catálogo y las brechas conocidas están en `test_cases.md` y `coverage.md`.
