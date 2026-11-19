# SERVIEXPRESS — Documentación de pruebas

## Objetivo

Esta estructura organiza la estrategia y el registro de pruebas de SERVIEXPRESS.
Complementa las pruebas ejecutables de Django que permanecen junto a cada
aplicación en `apps/`; no las mueve, reemplaza ni duplica.

La arquitectura observada usa Python, Django 6.1.3, Django ORM, SQLite como
backend relacional habitual, una configuración alternativa histórica de Oracle
y MongoDB opcional mediante PyMongo para eventos documentales. No se debe inferir
compatibilidad con Oracle a partir de resultados obtenidos solo con SQLite.

## White Box y Black Box

- **White Box:** verifica la lógica interna: validaciones, ramas, servicios,
  consultas ORM, transacciones, excepciones, permisos y despacho del Outbox.
- **Black Box:** verifica el comportamiento observable: formularios, rutas,
  respuestas HTTP, mensajes, autenticación, permisos, navegación y flujos de
  usuario.

Ambas metodologías pueden referenciar la misma prueba Django cuando su propósito
lo justifica; no deben crear una segunda versión manual de una prueba automática.

## Organización

```text
testing/
├── README.md
├── whitebox/
│   ├── README.md
│   ├── test_plan.md
│   ├── test_cases.md
│   ├── coverage.md
│   └── reports/
│       └── README.md
└── blackbox/
    ├── README.md
    ├── test_plan.md
    ├── test_cases.md
    ├── test_scenarios.md
    └── reports/
        └── README.md
```

## Convenciones de identificadores y estados

- `WB-001`, `WB-002`, ... identifican casos White Box.
- `BB-001`, `BB-002`, ... identifican casos Black Box.
- `SC-001`, `SC-002`, ... identifican escenarios funcionales compuestos.
- **Pendiente:** caso diseñado, aún no ejecutado, o que requiere un backend no
  disponible.
- **Aprobado:** ejecución observada y resultado esperado cumplido. Debe anotarse
  el comando, la fecha y la evidencia.
- **Fallido:** ejecución observada con resultado distinto del esperado. No se
  debe convertir en pendiente ni eliminar para ocultar el fallo.

Los casos propuestos incluyen `Resultado obtenido`, `Estado` y `Evidencia`.
Mientras no se ejecuten, el resultado debe decir explícitamente que no se ha
ejecutado; la evidencia no se debe inventar.

## Cómo documentar un caso

Cada caso incluye ID, nombre, módulo, objetivo, precondiciones, datos de entrada,
pasos, resultado esperado, resultado obtenido, estado, evidencia y observaciones.
Usar datos sintéticos, por ejemplo `usuario@example.test`; nunca datos reales de
clientes.

Al añadir casos:

1. Revisar primero si ya hay una prueba Django que cubra el comportamiento.
2. Referenciar el archivo y método existente en lugar de duplicar su ejecución.
3. Escribir entradas reproducibles y expectativas observables.
4. Registrar el comando y el resumen literal de resultados al ejecutar.
5. Mantener los informes sin secretos, tokens ni datos personales.

## Relación con Django

Las pruebas automáticas continúan en sus ubicaciones actuales: por ejemplo,
`apps/accounts/tests.py`, `apps/bookings/tests.py`, `apps/core/test_outbox.py` y
`apps/core/test_outbox_mongodb.py`. La suite se ejecuta con:

```powershell
$env:SERVIEXPRESS_DATABASE = "sqlite"
$env:MONGODB_ENABLED = "False"
.\.venv\Scripts\python.exe manage.py test
```

El test runner crea una base SQLite temporal y aplica las migraciones a esa base;
no ejecutar una prueba contra una base de producción. La integración MongoDB es
optativa y se activa con `SERVIEXPRESS_RUN_MONGODB_INTEGRATION=1`; debe usar
exclusivamente la base aislada de pruebas que genera el test, no una base de
negocio.

## Evidencias e informes

Las carpetas `whitebox/reports/` y `blackbox/reports/` contienen inicialmente
solo instrucciones. Añadir allí informes de ejecuciones reales, con fecha,
versión/revisión, comando, backend, total/aprobadas/fallidas/omitidas y evidencia
redactada. No guardar capturas o logs con credenciales, correos, tokens ni
payloads sensibles.

Para actualizar informes, registrar una nueva ejecución en un archivo fechado;
no sobrescribir resultados anteriores ni presentar una ejecución histórica como
si se hubiera repetido.

## Último resultado conocido

En la auditoría operativa del 17-11-2026, `manage.py test --verbosity 1` ejecutó
110 pruebas con SQLite: 108 aprobadas, 2 omitidas y 0 fallidas. Las omisiones
correspondieron a la integración MongoDB optativa y a la prueba multiproceso
omitida con SQLite. Este es un resultado histórico; la creación de esta
documentación no ejecuta pruebas.
