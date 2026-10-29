# Manual de usuario por rol

Los enlaces dependen de permisos Django sincronizados con
`python manage.py crear_roles`. Un enlace oculto no sustituye la autorización del
servidor. Inicie sesión con su cuenta y no comparta credenciales.

## Administrador

- Administre personal, clientes, vehículos, proveedores, repuestos y usuarios desde
  los módulos habilitados y Django Admin.
- Revise inventario y registre ajustes solo con un motivo verificable.
- Administre reservas, órdenes y compras.
- En **Compras → Recepciones pendientes**, registre el documento del proveedor,
  cantidades recibidas, dañadas y observaciones. El sistema rechaza sobre-recepción.
- Emita el PDF interno cuando la orden de servicio esté terminada.
- Consulte reportes operativos y financieros y exporte a CSV.

## Recepcionista

- Mantenga clientes y vehículos; gestione reservas, órdenes y compras conforme a sus
  permisos.
- Registre recepciones de compras enviadas o parcialmente recibidas. Las unidades
  dañadas se conservan en el historial y no aumentan el stock aceptado.
- Emita y consulte boletas internas PDF y use reportes operativos.
- No puede acceder a la administración de usuarios ni a ajustes manuales de stock.

## Mecánico

- Consulta reservas y órdenes asignadas.
- Actualiza diagnóstico, trabajos realizados y estado de sus órdenes asignadas.
- Al avanzar una orden de **En reparación** a **Terminada**, se consume en una
  transacción la cantidad de repuestos registrada en la orden. Si no hay stock
  suficiente, la orden permanece en reparación y no se guarda ningún consumo parcial.

## Cliente Web

- Puede reservar en el portal público de `/reservar/` como invitado o, al iniciar sesión con una cuenta asociada a su ficha, elegir sus vehículos registrados.
- Las solicitudes de invitado quedan pendientes de revisión y no crean automáticamente un usuario ni una contraseña.
- Consulta únicamente sus propias reservas y órdenes.
- Una vez emitido el comprobante interno, puede abrir el PDF desde el detalle de su
  orden.
- No ve diagnóstico, datos internos de taller ni boletas de otros clientes.

## Revisión de solicitudes web (Administrador y Recepcionista)

- En Inicio, abre **Solicitudes web** para ver solicitudes públicas pendientes.
- Comprueba las coincidencias sugeridas por coincidencia exacta de nombre, apellido,
  correo y teléfono normalizados. La sugerencia no vincula automáticamente a nadie.
- Elige el cliente correcto o crea uno nuevo indicando el documento que el taller haya
  verificado; el sistema reutiliza un vehículo existente con la patente normalizada o
  registra el vehículo informado.
- Puedes proponer otra fecha y hora. La agenda vuelve a validar el horario antes de
  crear la reserva; después, el personal la confirma desde el flujo interno habitual.
- Rechazar una solicitud libera el espacio que mantenía apartado.

## Preparación de la agenda pública (Administrador)

Antes de publicar horas, configura en Django Admin los servicios agendables y su
duración, marca los empleados activos que realmente son mecánicos y asígnalos a los
servicios, y carga los horarios de atención y bloqueos reales. La agenda no incluye
horarios precargados: sin configuración válida no mostrará disponibilidad.

## Alcance de los documentos

El PDF está marcado como documento interno y no es una boleta de venta ni un DTE. No
acredita pago. No usarlo para declarar impuestos ni como documento tributario.
Consulte con el taller para medios de pago y documentos oficiales.
