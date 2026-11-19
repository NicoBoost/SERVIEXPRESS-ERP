# Mapa de pruebas y cobertura

## Cobertura numérica

**No hay porcentaje de cobertura registrado.** La suite de Django mide resultados
de pruebas, no porcentaje de líneas. `coverage.py` no aparece en
`requirements.txt`; no se instaló ni ejecutó para esta documentación.

Si el equipo ya dispone de `coverage.py` en el entorno, una ejecución futura
puede producir métricas con:

```powershell
python -m coverage run --source=apps manage.py test
python -m coverage report -m
```

Guardar el resumen real en `reports/` con fecha y revisión. No inferir cobertura
a partir del número de pruebas.

## Mapa cualitativo

| Aplicación | Pruebas automáticas observadas | Brechas identificadas |
|---|---|---|
| `accounts` | Registro, correo, login/logout, recuperación, vehículos y permisos | No se calculó cobertura de ramas |
| `customers` | Normalización y comando de seed | CRUD completo del mantenedor sin prueba dedicada |
| `staff` | Roles y forma de `EmpleadoForm` | Flujos HTTP de alta/cambio/desactivación |
| `suppliers` | `tests.py` contiene solo marcador | Sin casos de prueba de proveedor |
| `inventory` | Validaciones de ajuste, stock y rama PL/SQL simulada | Oracle real no probado |
| `bookings` | Servicios, disponibilidad, portal, CSRF, permisos e idempotencia | No hay métrica de líneas |
| `workorders` | Transiciones, stock, visibilidad y rollback | No hay métrica de ramas |
| `purchasing` | Órdenes, recepciones parciales/totales, duplicados y permisos | No hay métrica de líneas |
| `billing` | Emisión idempotente, PDF y acceso por propietario | Flujos completos UI no todos integrados |
| `reports` | Filtros, CSV y permiso financiero | Sin cobertura numérica |
| `core` | Outbox, retry, lease determinista, admin y test Mongo opt-in | Carrera multi-proceso omitida en SQLite; Oracle no probado |

## Último resultado de suite conocido

El 17-11-2026, la suite completa reportó 110 tests: 108 aprobados, 2 omitidos,
0 fallidos. Los omitidos fueron la integración MongoDB optativa y la prueba
multiproceso omitida al usar SQLite. El dato es histórico y no representa una
ejecución realizada al crear este documento.
