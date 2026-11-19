# Black Box Testing

Black Box verifica respuestas observables sin depender de detalles internos:
formularios, rutas, status HTTP, mensajes, autenticación, permisos, navegación y
flujos de negocio. Los tests Django existentes siguen siendo la fuente de
ejecución automática; los casos Pendientes son propuestas, no resultados.

El catálogo está en `test_cases.md`; los flujos que atraviesan más de un módulo
están en `test_scenarios.md`. Ejecutar solo con datos sintéticos y una base
aislada. No enviar correos reales ni usar MongoDB de negocio.

Los mantenedores de clientes/vehículos, empleados y proveedores usan rutas
protegidas por login y permisos. La administración del Outbox es solo de lectura
y obtiene estado desde la base relacional.
