# SERVIEXPRESS ERP — estructura inicial

Base de proyecto para el Sistema de Gestión Integral del Taller Mecánico SERVIEXPRESS.

## Stack
- Python + Django
- Oracle Database como base de datos objetivo
- PL/SQL versionado en `database/plsql/`
- Django Templates para el frontend integrado
- Pruebas con Django TestCase
- ReportLab para documentos PDF internos
- CSV de Python para exportación de reportes

## Requisitos previos
- Python 3.11 o versión compatible con las dependencias elegidas por el equipo.
- Oracle Database accesible y credenciales/esquema autorizados.
- Cliente/driver Oracle compatible con el entorno.
- Git.

## Inicio local
1. Crear y activar entorno virtual:
   - Windows: `py -m venv .venv`
   - PowerShell: `.\.venv\Scripts\Activate.ps1`
2. Instalar dependencias: `pip install -r requirements.txt`
3. Configure las variables del entorno en Doppler (el archivo `.env.example` documenta
   los nombres y valores de referencia; Django ya no carga archivos `.env`). Para
   desarrollo local, use `SERVIEXPRESS_DATABASE=sqlite`; Oracle requiere
   `SERVIEXPRESS_DATABASE=oracle` y sus credenciales. Configure siempre un
   `DJANGO_SECRET_KEY` aleatorio. No guarde credenciales reales en `.env` ni en el
   repositorio.
4. Comprobar configuración: `doppler run -- python manage.py check`
5. Ejecutar pruebas de humo: `doppler run -- python manage.py test`
6. Generar/revisar migraciones con
   `doppler run -- python manage.py makemigrations --check --dry-run`. Aplicar migraciones
   con `doppler run -- python manage.py migrate` solo después de confirmar el backend
   seleccionado y autorizar cambios en esa base. SQLite es desarrollo/pruebas; Oracle sigue
   siendo la base final.
7. Iniciar servidor local: `doppler run -- python manage.py runserver`

No se incluye una base Oracle ni credenciales. No ejecutar migraciones contra producción.
Los flujos ORM funcionan en SQLite para desarrollo/pruebas; las operaciones Oracle usan
paquetes PL/SQL y la serialización/concurrencia de producción requiere validación en Oracle.
Las boletas generadas son documentos internos, no DTE.

## Estructura
- `config/`: configuración Django y rutas principales.
- `apps/`: módulos de negocio separados.
- `templates/` y `static/`: presentación integrada.
- `database/plsql/`: scripts versionados para Oracle/PLSQL.
- `docs/`: arquitectura, requisitos y plan de iteraciones.
- `.github/agents/serviexpress.agent.md`: agente personalizado para VS Code/Copilot Chat.

Los recursos del frontend en `static/` se registran mediante `STATICFILES_DIRS` para
desarrollo local. En despliegue, recopílelos con
`doppler run -- python manage.py collectstatic` y
publíquelos mediante el servidor estático configurado; no use `runserver` en producción.

## Estado
Las iteraciones 1–3 incluyen mantenedores, roles, reservas, órdenes, compras, recepciones,
movimientos de stock, boletas PDF internas y reportes. La integración Oracle aún requiere
aplicar migraciones y compilar los paquetes en una instancia autorizada; no se ha hecho en
esta entrega. Consulte `docs/iteracion_3.md`, el [manual por rol](docs/manual_usuario.md)
y la [guía de despliegue](docs/instalacion_despliegue.md). El portal público está en
`/reservar/`; antes de mostrar disponibilidad, un administrador debe configurar servicios,
mecánicos, horarios y bloqueos según `docs/portal_reservas_publicas.md`.

Para provisionar los cuatro grupos después de aplicar las migraciones aprobadas:
`doppler run -- python manage.py crear_roles`

La creación de migraciones (`makemigrations`) solo genera archivos locales. Aplicarlas
(`doppler run -- python manage.py migrate`) cambia el esquema de la base; no ejecutar sin autorización para la instancia
de desarrollo correspondiente. Los procedimientos Oracle deben instalarse por separado según
`database/plsql/README.md`. La emisión produce comprobantes internos y no incorpora
folios o datos tributarios oficiales chilenos.

## Registro de clientes

El alta pública está en `/cuentas/registrarse/`; el acceso, en
`/cuentas/iniciar-sesion/`, y el área privada, en `/cuentas/mi-cuenta/`. El registro
asigna el grupo `Cliente Web` desde el servidor. Vehículos y datos privados se consultan
con autorización del backend; la patente por sí sola no permite apropiarse de un vehículo
existente.

El requisito de verificación se controla con `ACCOUNT_EMAIL_VERIFICATION_REQUIRED`,
independientemente de `DJANGO_DEBUG`. En `.env.example` está desactivado para facilitar
pruebas locales sin SMTP: las cuentas nuevas se activan al enviar correctamente el
completar un formulario válido y no se envía ni se afirma que se envió un correo. Si el
RUT o correo coincide con una ficha existente, la cuenta queda activa pero la ficha
requiere revisión del taller antes de habilitar el área privada. En producción, elimina
la variable o configúrala como `True`; el valor predeterminado del código es `True`.

En desarrollo, configure `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend`
en Doppler (es también el backend predeterminado cuando `DJANGO_DEBUG=True` y
`EMAIL_BACKEND` no está definido):
los correos de recuperación y, cuando se habilita la verificación, los de verificación se
imprimen en la terminal donde se ejecuta `doppler run -- python manage.py runserver`,
con sus enlaces de un solo uso. Imprimir un enlace no equivale a verificar la cuenta.

Para SMTP, defina `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`,
`EMAIL_HOST`, `EMAIL_PORT`, `DEFAULT_FROM_EMAIL` y, según el proveedor,
`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` y exactamente una de `EMAIL_USE_TLS` o
`EMAIL_USE_SSL`. Use valores entregados por su proveedor y guarde las credenciales solo
en el gestor de secretos; nunca las agregue al repositorio. Fuera de desarrollo, SMTP es
el backend predeterminado si no se define `EMAIL_BACKEND`, pero se
requieren host y remitente configurados. La consola no se considera un backend válido
con `DJANGO_DEBUG=False`. El envío SMTP real depende de las credenciales y la red y no
se da por probado por estas instrucciones. En producción use un backend de cache
compartido, HTTPS, cookies seguras y límites de solicitudes apropiados para varios
procesos.

El formulario registra el consentimiento necesario para crear la ficha y gestionar el
servicio. El proyecto aún no publica una política de privacidad formal ni condiciones
de uso; no se debe presentar ese consentimiento como aceptación de documentos que no
existen. Antes de producción, el responsable del taller debe aprobar y publicar esos
textos. La migración de `accounts` se genera localmente, pero queda pendiente de
aplicación a Oracle hasta contar con autorización para el esquema objetivo.
