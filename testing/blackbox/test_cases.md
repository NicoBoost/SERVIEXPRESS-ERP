# Casos Black Box

El estado Aprobado refiere a componentes automatizados ejecutados en la suite
completa conocida del 17-11-2026. Si un caso compuesto no fue recorrido como un
solo flujo, se indica en Observaciones y permanece Pendiente.

## Registro y autenticación

### BB-001 — Registro y verificación de correo
- **Módulo:** `accounts`.
- **Objetivo:** comprobar el resultado visible del registro y activación.
- **Precondiciones:** SQLite de prueba; email backend de consola/mock; usuario sintético.
- **Datos de entrada:** formulario de registro válido y enlace de verificación.
- **Pasos:** enviar registro; verificar respuesta/correo; abrir enlace válido; repetir verificación.
- **Resultado esperado:** cuenta inicialmente pendiente; enlace válido activa una vez; reenvíos inválidos no exponen cuenta.
- **Resultado obtenido:** pruebas de registro y verificación pasaron por separado.
- **Estado:** Aprobado.
- **Evidencia:** `apps/accounts/tests.py`: `test_registration_creates_inactive_customer_role_and_verification_email`, `test_email_verification_creates_customer_and_enables_login_once`.
- **Observaciones:** el flujo completo no está registrado como un único caso manual.

### BB-002 — Login, logout y recuperación de contraseña
- **Módulo:** `accounts`.
- **Objetivo:** validar acceso, cierre de sesión y enlace de recuperación.
- **Precondiciones:** usuarios sintéticos verificado/no verificado.
- **Datos de entrada:** credenciales válidas/incorrectas y token de un solo uso.
- **Pasos:** iniciar/cerrar sesión; solicitar reset; abrir enlace y cambiar contraseña.
- **Resultado esperado:** acceso correcto solo cuando corresponde; enlace de uso único; la contraseña nueva permite acceso.
- **Resultado obtenido:** los tests de login/logout y recuperación pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/accounts/tests.py`: `test_login_logout_and_customer_dashboard`, `test_password_reset_sends_single_use_link_and_changes_password`.
- **Observaciones:** el correo se captura en entorno de prueba.

## Clientes y personal

### BB-003 — Vehículo propio frente a vehículo ajeno
- **Módulo:** `accounts`, `customers`.
- **Objetivo:** validar que la cuenta administre solo sus vehículos.
- **Precondiciones:** dos clientes y vehículos sintéticos; cliente autenticado.
- **Datos de entrada:** identificador del vehículo propio y de otro cliente.
- **Pasos:** agregar/consultar vehículo propio; solicitar edición del vehículo ajeno.
- **Resultado esperado:** operación propia permitida; acceso ajeno denegado/no encontrado.
- **Resultado obtenido:** la prueba de propiedad de vehículo pasó.
- **Estado:** Aprobado.
- **Evidencia:** `apps/accounts/tests.py`: `test_customer_can_add_own_vehicle_but_cannot_access_another_customers_vehicle`.
- **Observaciones:** no sustituye pruebas CRUD del mantenedor interno.

### BB-004 — Mantenedor de clientes y vehículos
- **Módulo:** `customers`.
- **Objetivo:** recorrer altas, consulta, actualización y desactivación del mantenedor.
- **Precondiciones:** personal autenticado con permisos de ver/crear/cambiar.
- **Datos de entrada:** valores conformes e inconformes con `ClienteForm` y `VehiculoForm`.
- **Pasos:** listar; crear; cambiar; intentar acceso sin permiso; desactivar por POST.
- **Resultado esperado:** formularios y permisos se respetan; desactivar conserva historial.
- **Resultado obtenido:** no existe evidencia de un flujo HTTP CRUD completo en la suite observada.
- **Estado:** Pendiente.
- **Evidencia:** caso propuesto; endpoints en `apps/customers/urls.py`.
- **Observaciones:** probar con datos sintéticos y reglas actuales del formulario.

### BB-005 — Mantenedor de empleados
- **Módulo:** `staff`.
- **Objetivo:** validar el flujo observable del mantenedor según rol.
- **Precondiciones:** usuarios de prueba con y sin permisos de empleado.
- **Datos de entrada:** formulario `EmpleadoForm` válido/inválido según campos actuales.
- **Pasos:** listar, crear, editar, desactivar y repetir con usuario sin permiso.
- **Resultado esperado:** operaciones protegidas; formulario no asigna cuentas de usuario.
- **Resultado obtenido:** solo hay pruebas de matriz de roles y campos del formulario, no del CRUD HTTP.
- **Estado:** Pendiente.
- **Evidencia:** `apps/staff/tests.py`; rutas en `apps/staff/urls.py`.
- **Observaciones:** no inferir resultados funcionales a partir del test de permisos.

### BB-006 — Mantenedor de proveedores
- **Módulo:** `suppliers`.
- **Objetivo:** comprobar rutas, validación visible y autorización.
- **Precondiciones:** personal con y sin permisos; proveedor ficticio.
- **Datos de entrada:** formulario `ProveedorForm` válido/inválido.
- **Pasos:** listar, crear, editar, desactivar y probar acceso no autorizado.
- **Resultado esperado:** respuesta y mensajes coherentes con permisos/formulario.
- **Resultado obtenido:** no hay pruebas automatizadas de proveedor.
- **Estado:** Pendiente.
- **Evidencia:** caso propuesto; `apps/suppliers/tests.py` solo contiene marcador.
- **Observaciones:** el CRUD se enruta mediante el mantenedor genérico de `apps/core`.

## Reservas y órdenes

### BB-007 — Solicitud pública de reserva y disponibilidad
- **Módulo:** `bookings`.
- **Objetivo:** validar disponibilidad, CSRF, solicitudes de invitado y restricciones.
- **Precondiciones:** servicio/agenda sintéticos; fechas de prueba.
- **Datos de entrada:** horario libre, ocupado, feriado/bloqueo y solicitud repetida.
- **Pasos:** consultar disponibilidad; enviar solicitud con/sin CSRF; repetir; probar horario ocupado.
- **Resultado esperado:** se ofrecen solo horarios disponibles; el servidor rechaza solapamientos; reenvío idempotente.
- **Resultado obtenido:** los tests de portal y servicio pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/bookings/test_public_portal.py`, `apps/bookings/tests.py`.
- **Observaciones:** cubre tanto acceso invitado como permisos de revisión interna.

### BB-008 — Orden de trabajo y visibilidad del cliente
- **Módulo:** `workorders`.
- **Objetivo:** validar apertura, transición y acceso según propietario.
- **Precondiciones:** reserva, cliente, vehículo y personal sintéticos.
- **Datos de entrada:** estado válido/inválido y repuesto con stock suficiente/insuficiente.
- **Pasos:** abrir orden; cambiar estado; consultar como propietario y como otro cliente.
- **Resultado esperado:** reglas de estado y stock se aplican; cliente no ve diagnóstico interno ni orden ajena.
- **Resultado obtenido:** pruebas de orden, stock y visibilidad pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/workorders/tests.py`.
- **Observaciones:** no es una prueba de regresión contra datos reales.

## Compras e inventario

### BB-009 — Orden de compra y recepción
- **Módulo:** `purchasing`, `inventory`.
- **Objetivo:** comprobar la consulta de orden y el resultado de recepción parcial/total.
- **Precondiciones:** proveedor, orden y repuestos sintéticos.
- **Datos de entrada:** cantidades aceptadas, excedidas y dañadas.
- **Pasos:** crear/consultar orden; registrar recepción parcial y total; repetir envío.
- **Resultado esperado:** solo unidades aceptadas ingresan a stock; reenvío no duplica; inválidos no cambian datos.
- **Resultado obtenido:** las pruebas de recepción parcial/total, permisos y duplicación pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/purchasing/tests.py`.
- **Observaciones:** la creación de compra y recepción se cubren por componentes automatizados.

### BB-010 — Ajuste de inventario desde la interfaz
- **Módulo:** `inventory`.
- **Objetivo:** validar el formulario HTTP y el mensaje final de un movimiento.
- **Precondiciones:** usuario con permiso de ajuste; repuesto sintético.
- **Datos de entrada:** entrada/salida válida, stock negativo y observación vacía.
- **Pasos:** enviar cada ajuste; revisar status, mensaje, stock y movimiento.
- **Resultado esperado:** válido actualiza stock; inválidos son rechazados sin cambio.
- **Resultado obtenido:** hay tests de servicio/validación y autenticación, pero no se identificó un caso HTTP completo de ajuste.
- **Estado:** Pendiente.
- **Evidencia:** `apps/inventory/tests.py`; ruta en `apps/inventory/urls.py`.
- **Observaciones:** los tests existentes cubren lógica interna, no sustituyen este flujo Black Box.

## Facturación, reportes y Outbox

### BB-011 — Descarga de PDF propio y ajeno
- **Módulo:** `billing`.
- **Objetivo:** comprobar respuesta PDF y autorización por cliente.
- **Precondiciones:** boleta interna asociada a una orden terminada y dos clientes sintéticos.
- **Datos de entrada:** ID de la boleta propia y ajena.
- **Pasos:** descargar PDF como propietario; repetir como otro cliente.
- **Resultado esperado:** propietario recibe PDF; otro cliente recibe no encontrado; documento declara su carácter interno.
- **Resultado obtenido:** las pruebas PDF y propiedad pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/billing/tests.py`: `test_pdf_incluye_aviso_de_documento_interno`, `test_cliente_web_solo_consulta_boleta_propia`.
- **Observaciones:** no se afirma que sea documento tributario.

### BB-012 — Emisión visible de boleta desde orden completada
- **Módulo:** `billing`, `workorders`.
- **Objetivo:** completar la emisión a través de la interfaz y verificar el resultado al usuario.
- **Precondiciones:** orden terminada y usuario con permiso de emisión.
- **Datos de entrada:** orden elegible y orden no terminada.
- **Pasos:** solicitar emisión; repetir; descargar PDF; intentar con usuario sin permiso.
- **Resultado esperado:** una boleta interna, mensaje adecuado y acceso según permiso/propietario.
- **Resultado obtenido:** el servicio de emisión y la descarga PDF están probados por separado; no hay evidencia del flujo HTTP completo.
- **Estado:** Pendiente.
- **Evidencia:** caso propuesto; componentes en `apps/billing/tests.py`.
- **Observaciones:** conservar la etiqueta de documento interno.

### BB-013 — Reporte filtrado y exportación CSV
- **Módulo:** `reports`.
- **Objetivo:** verificar tabla visible, filtros y archivo exportado.
- **Precondiciones:** permiso de reportes y stock sintético en distintos niveles.
- **Datos de entrada:** tipo de reporte, filtro de fecha/estado y formato CSV.
- **Pasos:** abrir reporte; filtrar; exportar; repetir reporte financiero sin permiso.
- **Resultado esperado:** filas coinciden con filtros; CSV contiene solo filas elegibles; reporte restringido se deniega.
- **Resultado obtenido:** pruebas de filtro, CSV y permiso pasaron.
- **Estado:** Aprobado.
- **Evidencia:** `apps/reports/tests.py`.
- **Observaciones:** no se registró cobertura porcentual.

### BB-014 — Monitoreo administrativo del Outbox
- **Módulo:** `core`.
- **Objetivo:** validar conteos, paginación y ausencia de operaciones mutables.
- **Precondiciones:** usuario con permiso de visualización; SQLite temporal; Mongo deshabilitado.
- **Datos de entrada:** filas sintéticas de los cuatro grupos de estado.
- **Pasos:** abrir lista/detalle; revisar conteos; probar POST de alta/cambio/borrado; recorrer páginas.
- **Resultado esperado:** solo lectura, sin payload/dedupe/token; conteos correctos y páginas sin omisiones/duplicados para conjunto estático.
- **Resultado obtenido:** tests admin/read-only pasaron; prueba temporal de 51 filas dio páginas 50+1 con 51 IDs únicos.
- **Estado:** Aprobado.
- **Evidencia:** `apps/core/test_outbox.py` y sondeo aislado realizado en SQLite durante auditoría 2026-11-17.
- **Observaciones:** el panel no comprueba disponibilidad actual de MongoDB.

### BB-015 — Navegación con permisos entre módulos
- **Módulo:** `accounts`, `customers`, `staff`, `suppliers`, `bookings`, `workorders`, `purchasing`, `billing`, `reports`, `core`.
- **Objetivo:** recorrer navegación por perfil y confirmar accesos permitidos/denegados.
- **Precondiciones:** usuarios sintéticos con roles diferenciados.
- **Datos de entrada:** enlaces y URLs de cada módulo.
- **Pasos:** entrar desde la navegación disponible; visitar una ruta permitida y una restringida por perfil.
- **Resultado esperado:** destinos correctos y rutas restringidas bloqueadas sin filtrar datos.
- **Resultado obtenido:** existen pruebas de permisos por módulo, pero no un recorrido integral de navegación.
- **Estado:** Pendiente.
- **Evidencia:** caso propuesto; no ejecutado como flujo transversal.
- **Observaciones:** usar el menú y URLs realmente presentes al ejecutar.
