# Scripts Oracle / PL/SQL

## Orden de instalación

1. Aplicar las migraciones Django aprobadas de las iteraciones 1–3 en el esquema autorizado.
2. Ejecutar `010_inventory_pkg.sql` para compilar `PKG_INVENTARIO`.
3. Ejecutar `020_iteration2_pkg.sql` para compilar `PKG_SERVIEXPRESS_ITER2`.
4. Ejecutar `030_iteration3_pkg.sql` para compilar `PKG_SERVIEXPRESS_ITER3`.
5. Crear/sincronizar permisos y grupos mediante `python manage.py crear_roles`.

El paquete asume los nombres de tabla y columna generados por los modelos `Repuesto`
y `MovimientoInventario` de Django. `AJUSTAR_STOCK` bloquea la fila del repuesto,
valida que el stock no quede negativo y registra el movimiento junto con la actualización.
No ejecuta `COMMIT`: la transacción la controla Django.

Antes de ejecutar cualquier script:
1. Confirmar instancia, PDB, usuario/esquema y privilegios.
2. Revisar el script y el efecto de cada sentencia.
3. Ejecutar solo en entorno de desarrollo autorizado.
4. Documentar resultado y estrategia de reversión cuando sea posible.

El archivo de paquete solo crea o reemplaza el objeto PL/SQL; no contiene operaciones
destructivas ni datos de prueba. Su ejecución requiere autorización para el esquema destino.

`020_iteration2_pkg.sql` contiene `VALIDAR_RESERVA`, `VALIDAR_APERTURA_ORDEN`,
`VALIDAR_ESTADO_ORDEN` y `VALIDAR_ESTADO_COMPRA`. Validan reglas y bloquean la fila
de mecánico, reserva u orden durante la transacción que Django mantiene abierta. No
insertan/actualizan las entidades ni ejecutan `COMMIT`. Errores de dominio se devuelven
con códigos `-20101` a `-20132`.

`030_iteration3_pkg.sql` implementa entradas de stock desde unidades aceptadas de una
recepción, consumo único de los repuestos de una orden finalizada y emisión única de
boleta interna. Bloquea filas, verifica estado/cantidad/stock y usa las restricciones
únicas de las tablas como segunda barrera de idempotencia. No realiza `COMMIT`; Django
controla la transacción completa. Los errores de dominio usan los códigos `-20301` a
`-20327`. Las cantidades dañadas quedan en el historial pero no se incorporan al stock.

`AJUSTAR_STOCK` recibe además el usuario Django para dejar trazabilidad en
`registrado_por_usuario_id`; la firma de `010_inventory_pkg.sql` debe coincidir con
la llamada de la versión desplegada de la aplicación. La ejecución y compilación de
todos estos scripts siguen pendientes hasta contar con autorización para una instancia
Oracle concreta.
