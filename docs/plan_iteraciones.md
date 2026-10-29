# Plan incremental académico

## Iteración 1 — alcance aproximado 40%
- Planificación y diseño.
- Mantenedores de clientes, vehículos, mecánicos, proveedores y repuestos.
- Autenticación y roles.
- Primer modelo entidad-relación, diccionario de datos y pruebas.
- Criterio de salida: CRUD probado, permisos validados y conexión Oracle verificada.

## Iteración 2 — alcance aproximado 70%
- Reservas online y presenciales.
- Apertura, diagnóstico y edición de órdenes de servicio.
- Órdenes de pedido a proveedores.
- Modelo completo de base de datos.
- Criterio de salida: flujos principales probados, validaciones de horarios y estados documentadas.
- Estado: implementación y pruebas locales documentadas en `docs/iteracion_2.md`.
  La validación en Oracle queda pendiente de conexión, instalación autorizada del
  esquema/paquetes y pruebas de integración; no declarar la iteración académica
  completada hasta contar con esa evidencia.

## Iteración 3 — alcance 100%
- Recepción y cotejo de mercadería.
- Cierre de órdenes y generación de boletas PDF.
- Reportes de ventas, servicios e inventario.
- Notificaciones, manuales, soporte, capacitación e implementación.
- Estado: flujos, pruebas automatizadas locales y manuales implementados. Integración
  Oracle, concurrencia real, aceptación del usuario, DTE y despliegue necesitan
  autorización y pruebas posteriores; notificaciones por correo no están
  implementadas. No declarar validación productiva.

La distribución sigue el caso académico; los porcentajes son metas de alcance y no evidencia de avance real.
