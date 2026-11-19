# Portal público de reservas

## Rutas

- `GET /reservar/`: portal guiado y adaptable para clientes autenticados e invitados.
- `POST /reservar/disponibilidad/`: consulta disponibilidad mediante POST con CSRF;
  la patente no se envía en la URL.
- `GET /reservas/solicitudes-publicas/`: lista interna de solicitudes pendientes,
  protegida por permiso.
- `GET/POST /reservas/solicitudes-publicas/<id>/`: revisión, asociación con un cliente
  y creación de la reserva o rechazo de la solicitud.

Las rutas de detalle y cancelación de reservas existentes siguen autenticadas. Los
invitados no reciben enlaces de consulta/cancelación ni pueden buscar una solicitud
por patente, número o UUID.

## Configuración previa obligatoria

No se cargaron servicios ni horarios predeterminados porque el horario real del taller
no está definido en el proyecto. Antes de activar la agenda:

1. Aplique las migraciones aprobadas de `staff` y `bookings`.
2. Ejecute `python manage.py crear_roles` para sincronizar los permisos.
3. En **Personal**, marque `es_mecanico` solo para empleados que atienden vehículos.
4. En **Servicios agendables**, cree los servicios reales, indique duración y asigne
   los mecánicos capaces de realizar cada servicio.
5. En **Horarios de atención**, registre apertura, cierre e intervalo de inicio para
   cada día hábil efectivamente atendido.
6. Registre feriados y cierres excepcionales en **Feriados** y **Bloqueos de agenda**.

Sin al menos un servicio activo, horario del día y mecánico activo asignado, no se
ofrecerán horas. Se conserva la regla existente de no agendar en fines de semana ni
feriados.

Para demostraciones locales con SQLite, `python manage.py seed_agenda` crea un mecánico
de prueba, tres servicios y horarios recurrentes de lunes a viernes de 09:00 a 17:00,
con inicios cada 30 minutos. El comando no se ejecuta en Oracle, no sobrescribe horarios
existentes y no crea reservas. Estos horarios son ficticios: no deben usarse como horario
real del taller. El modelo actual no guarda precios de servicios ni horarios fechados
asociados directamente a un mecánico; los mecánicos se asignan a los servicios.

Para pruebas de clientes con SQLite, `python manage.py seed_vehiculos` crea o encuentra
un vehículo de demostración activo para el primer usuario registrado. Se puede seleccionar
una cuenta explícitamente con `python manage.py seed_vehiculos --username NOMBRE`. Si no
hay usuarios, crea un cliente sin cuenta asociada. El comando no se ejecuta en Oracle y
no cambia los grupos ni permisos de usuarios.

## Flujo y consistencia

- El cliente registrado inicia sesión y solo puede reservar vehículos activos de su
  ficha. La nueva reserva queda pendiente y se asigna a un mecánico disponible para el
  servicio.
- El invitado informa los datos de contacto y del vehículo. Se registra una solicitud
  pendiente de revisión; no se crea usuario, cliente ni vehículo en ese momento.
- La coincidencia sugerida de cliente exige igualdad normalizada de nombre, apellido,
  correo y teléfono. Es una sugerencia solo para personal autorizado, nunca una
  asociación automática. Si hay más de una coincidencia, el personal elige; para crear
  un cliente nuevo debe ingresar un documento verificado.
- Se normalizan mayúsculas y separadores de patente. Antes de registrar el vehículo,
  la revisión comprueba si ya existe uno con la patente equivalente.
- Una solicitud pública pendiente mantiene ocupado el mecánico seleccionado. Rechazarla
  libera el horario. Al aceptarla se crea una sola reserva enlazada a la solicitud.
- Se comprueban apertura/cierre, duración completa, intervalo, feriados, bloqueos,
  reserva del vehículo, agenda del mecánico y solicitudes pendientes. La creación vuelve
  a comprobarlo dentro de una transacción.
- Las solicitudes simultáneas de la aplicación se serializan bloqueando los registros
  de los mecánicos elegibles. Oracle también ejecuta `PKG_SERVIEXPRESS_ITER2.VALIDAR_RESERVA`
  para las reservas con vehículo asociado.

El usuario puede proponer otra fecha/hora desde la revisión interna; la agenda vuelve a
validarla antes de guardar. La conversión a orden continúa utilizando el flujo existente,
que rechaza reservas canceladas y evita más de una orden por reserva.

## Privacidad y límites

La consulta de disponibilidad no devuelve titular ni información de clientes; se envía
por POST para evitar exponer la patente en la URL. La confirmación del invitado es
genérica y no incluye un identificador consultable. Datos de contacto y vehículo quedan
visibles solo al personal con permiso de revisión.

Validación local de la implementación: pasaron **60 pruebas**, `manage.py check`,
`makemigrations --check --dry-run` y `compileall`; el navegador integrado pudo cargar
el JavaScript, pero no se realizó una revisión visual de la página completa. Las pruebas
con SQLite verifican reglas secuenciales, propiedad y revalidación; no demuestran
concurrencia real ni el comportamiento de bloqueos Oracle.

Esta entrega genera `staff/0002_empleado_es_mecanico` y
`bookings/0002_bloqueoagenda_horarioatencion_servicioagendable_and_more`. Antes del
despliegue deben revisarse horarios y capacidad con el taller, aplicar las migraciones
pendientes en la instancia Oracle autorizada, confirmar que el paquete PL/SQL esté
instalado y ejecutar pruebas de integración concurrentes. No se ejecutó ninguna
migración ni paquete contra Oracle durante esta implementación.
