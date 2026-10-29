# Arquitectura técnica de SERVIEXPRESS

## Decisión
Aplicación web monolítica modular: Python + Django, frontend integrado mediante Django Templates y Oracle Database como persistencia final. PL/SQL se utilizará en las operaciones que requieran procedimientos almacenados según el caso académico.

## Capas
1. Presentación: templates, formularios, vistas y static.
2. Aplicación/negocio: servicios Python con reglas y transacciones.
3. Datos: modelos Django ORM y acceso a Oracle.
4. Base de datos: Oracle, restricciones, índices, procedimientos/paquetes PL/SQL.

## Módulos
- core: inicio y elementos compartidos.
- customers: clientes y vehículos.
- staff: empleados y roles de negocio.
- suppliers: proveedores.
- inventory: repuestos, niveles críticos y movimientos.
- bookings: reservas.
- workorders: órdenes de servicio e historial.
- purchasing: órdenes de pedido y recepción.
- billing: documentos PDF derivados de órdenes cerradas.
- reports: reportes administrativos.

Las apps `customers`, `staff`, `suppliers` e `inventory` contienen mantenedores.
`bookings`, `workorders` y `purchasing` implementan reservas, órdenes, compras y
recepciones. `billing` emite documentos PDF internos y `reports` entrega reportes
protegidos con exportación CSV.

## Seguridad
Usar autenticación y sesiones Django, permisos en servidor y grupos para Administrador, Recepcionista, Mecánico y Cliente Web. En producción, configurar HTTPS, cookies seguras, secretos y hosts permitidos.

## Integridad
Aplicar transacciones para cierre de órdenes y consumo de repuestos. Validar disponibilidad de stock, registrar movimientos y prevenir duplicidad de reservas y documentos. Las reglas definitivas deben diseñarse y probarse junto al modelo de datos.

Reservas se validan en servicio y, en Oracle, mediante `PKG_SERVIEXPRESS_ITER2`.
Las recepciones agregan unidades aceptadas al inventario; al terminar una orden se
consumen sus repuestos. Oracle ejecuta los cambios por paquetes PL/SQL en la
transacción Django. Compras no alteran stock hasta la recepción.

## Oracle y PL/SQL
La configuración usa variables de entorno. No se incluyen credenciales ni se han
ejecutado los paquetes en una instancia Oracle. Versionar cada script y documentar
orden, prerrequisitos y reversión cuando sea posible.
