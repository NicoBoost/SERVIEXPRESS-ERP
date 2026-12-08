# SERVIEXPRESS ERP

**Sistema de Gestión Integral para Taller Mecánico**

Plataforma ERP desarrollada con Python y Django para centralizar y administrar los procesos operacionales de SERVIEXPRESS, incluyendo clientes, vehículos, reservas, órdenes de trabajo, inventario, compras, proveedores y reportes.

El proyecto utiliza una arquitectura modular, con Oracle Database como base de datos objetivo, procedimientos PL/SQL versionados y Django Templates para la interfaz web integrada.

---

## 1. Tecnologías

| Tecnología | Utilización |
|---|---|
| Python 3.11 | Lenguaje de programación |
| Django | Framework backend |
| Oracle Database | Base de datos objetivo |
| PL/SQL | Procedimientos y operaciones de base de datos |
| SQLite | Desarrollo y pruebas locales |
| MongoDB | Componentes y arquitectura documentados |
| HTML / CSS / JavaScript | Interfaz de usuario |
| Django Templates | Renderizado frontend |
| ReportLab | Generación de documentos PDF |
| CSV | Exportación de reportes |
| Doppler | Gestión de variables de entorno y secretos |
| Git / GitHub | Control de versiones |

## 2. Arquitectura del sistema

El proyecto utiliza una arquitectura modular organizada en aplicaciones Django independientes, con separación entre configuración, lógica de negocio, persistencia de datos y presentación.

### Estructura general

```text
SERVIEXPRESS-ERP/
│
├── apps/
│   ├── accounts/       # Cuentas y autenticación
│   ├── billing/        # Comprobantes internos
│   ├── bookings/       # Reservas y agenda
│   ├── core/           # Funcionalidades centrales
│   ├── customers/      # Clientes y vehículos
│   ├── inventory/      # Control de inventario
│   ├── purchasing/     # Compras y recepciones
│   ├── reports/        # Reportes
│   ├── staff/          # Personal y roles
│   ├── suppliers/      # Proveedores
│   └── workorders/     # Órdenes de trabajo
│
├── config/             # Configuración Django
├── database/
│   └── plsql/          # Scripts Oracle PL/SQL
├── docs/               # Documentación técnica
├── static/             # CSS y JavaScript
├── templates/          # Plantillas HTML
├── testing/            # Documentación de pruebas
│
├── manage.py
├── requirements.txt
├── .env.example
├── doppler.yaml
└── README.md
```

## 3. Módulos funcionales

| Módulo | Descripción |
|---|---|
| Clientes | Registro, autenticación y administración de clientes |
| Vehículos | Gestión de vehículos asociados a clientes |
| Reservas | Agenda, disponibilidad y solicitudes de atención |
| Personal | Administración de empleados y roles |
| Órdenes de trabajo | Gestión de trabajos del taller |
| Inventario | Movimientos y control de stock |
| Compras | Solicitudes y gestión de adquisiciones |
| Recepciones | Registro de recepción de mercadería |
| Proveedores | Administración de proveedores |
| Facturación interna | Generación de comprobantes PDF internos |
| Reportes | Consulta y exportación de información |

## 4. Base de datos e integraciones

### Oracle Database

Oracle es la base de datos objetivo del sistema.

Los procedimientos almacenados y paquetes PL/SQL se encuentran versionados en:

`database/plsql/`

Incluye scripts correspondientes a las iteraciones de desarrollo y documentación para su instalación.

La integración productiva todavía requiere:

- Aplicación de migraciones en el esquema autorizado.
- Instalación y compilación de paquetes PL/SQL.
- Validación de operaciones y transacciones.
- Pruebas de concurrencia y persistencia directamente en Oracle.

### SQLite

Se utiliza como alternativa para desarrollo y pruebas locales.

No representa la base de datos definitiva del sistema.

### MongoDB

El repositorio incluye documentación de arquitectura, colecciones, conexión, índices y recuperación del mecanismo Outbox.

Consultar la documentación correspondiente en `docs/database/`.

## 5. Requisitos previos

- Python 3.11 o versión compatible con las dependencias.
- Git.
- Doppler CLI.
- Oracle Database accesible para pruebas de integración.
- Credenciales y esquema Oracle autorizados.
- Cliente y driver Oracle compatibles con el entorno.

## 6. Instalación local

### Clonar el repositorio

```bash
git clone https://github.com/NicoBoost/SERVIEXPRESS-ERP.git
cd SERVIEXPRESS-ERP
```

### Crear entorno virtual

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Instalar dependencias

```powershell
pip install -r requirements.txt
```

### Configurar variables de entorno

El proyecto utiliza Doppler para gestionar la configuración y los secretos.

El archivo `.env.example` documenta los nombres y valores de referencia. Django no carga archivos `.env`.

Configurar las variables necesarias en Doppler, incluyendo:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `SERVIEXPRESS_DATABASE`
- Credenciales de conexión según el backend seleccionado.

Para desarrollo local:

```text
SERVIEXPRESS_DATABASE=sqlite
```

Para Oracle:

```text
SERVIEXPRESS_DATABASE=oracle
```

No almacenar credenciales reales ni claves privadas en el repositorio.

### Verificar configuración

```powershell
doppler run -- python manage.py check
```

### Ejecutar pruebas

```powershell
doppler run -- python manage.py test
```

### Revisar migraciones

```powershell
doppler run -- python manage.py makemigrations --check --dry-run
```

Aplicar migraciones únicamente después de confirmar el backend y contar con autorización sobre la base de datos correspondiente:

```powershell
doppler run -- python manage.py migrate
```

### Iniciar servidor local

```powershell
doppler run -- python manage.py runserver
```

## 7. Configuración de roles

Después de aplicar las migraciones aprobadas, se pueden provisionar los cuatro grupos de usuarios mediante:

```powershell
doppler run -- python manage.py crear_roles
```

## 8. Registro y portal de reservas

El sistema dispone de un portal público de reservas:

`/reservar/`

Antes de habilitar la disponibilidad, un administrador debe configurar servicios, mecánicos, horarios de atención y bloqueos.

### Cuentas de clientes

| Funcionalidad | Ruta |
|---|---|
| Registro | `/cuentas/registrarse/` |
| Inicio de sesión | `/cuentas/iniciar-sesion/` |
| Área privada | `/cuentas/mi-cuenta/` |

El registro asigna el grupo `Cliente Web` desde el backend.

Los vehículos y datos privados se consultan mediante autorización del servidor. La patente por sí sola no permite apropiarse de un vehículo existente.

La verificación de correo se controla mediante `ACCOUNT_EMAIL_VERIFICATION_REQUIRED`.

En desarrollo se puede utilizar el backend de consola para visualizar los correos generados en la terminal. En producción se requiere configurar un proveedor SMTP válido y sus credenciales mediante Doppler.

## 9. Documentación técnica

El repositorio contiene documentación complementaria:

| Documento | Ubicación |
|---|---|
| Arquitectura general | `docs/arquitectura.md` |
| Instalación y despliegue | `docs/instalacion_despliegue.md` |
| Manual de usuario | `docs/manual_usuario.md` |
| Plan de iteraciones | `docs/plan_iteraciones.md` |
| Iteración 1 | `docs/iteracion_1.md` |
| Iteración 2 | `docs/iteracion_2.md` |
| Iteración 3 | `docs/iteracion_3.md` |
| Portal de reservas | `docs/portal_reservas_publicas.md` |
| Arquitectura MongoDB | `docs/database/` |
| Procedimientos Oracle | `database/plsql/README.md` |
| Estrategia de pruebas | `testing/` |

## 10. Estado actual del proyecto

**Desarrollo: iteraciones 1–3**

Las iteraciones implementadas incluyen:

- Mantenedores.
- Gestión de roles y usuarios.
- Reservas y agenda.
- Órdenes de trabajo.
- Compras y recepciones.
- Movimientos de inventario.
- Comprobantes PDF internos.
- Reportes.

### Pendientes de validación

- Aplicación de migraciones en Oracle.
- Instalación y compilación de paquetes PL/SQL.
- Validación de operaciones transaccionales en Oracle.
- Pruebas de integración con infraestructura productiva.
- Configuración de SMTP productivo.
- Publicación de políticas de privacidad y condiciones de uso.
- Configuración de HTTPS, cookies seguras y caché compartida.
- Despliegue en infraestructura de producción.

**Importante:** las boletas generadas actualmente son comprobantes internos. No constituyen Documentos Tributarios Electrónicos (DTE) ni incorporan folios tributarios oficiales chilenos.

## 11. Consideraciones de producción

- No utilizar `runserver` como servidor de producción.
- Configurar `DJANGO_DEBUG=False`.
- Utilizar una clave secreta aleatoria y protegida.
- Configurar HTTPS y cookies seguras.
- Utilizar un backend de caché compartido cuando corresponda.
- Configurar SMTP mediante un gestor de secretos.
- Ejecutar `collectstatic` para recopilar archivos estáticos.
- Validar migraciones y procedimientos Oracle antes de su instalación.
- No ejecutar cambios sobre producción sin autorización.

Para recopilar los archivos estáticos:

```powershell
doppler run -- python manage.py collectstatic
```

Los archivos deben publicarse mediante el servidor estático configurado para el despliegue.

## 12. Seguridad

El proyecto utiliza controles de acceso y autorización desde el backend.

Se deben mantener fuera del control de versiones:

- Credenciales de bases de datos.
- Claves secretas Django.
- Contraseñas SMTP.
- Archivos de configuración privados.
- Bases de datos locales.
- Entornos virtuales.

El repositorio utiliza `.gitignore` para excluir archivos locales y temporales.

---

## Repositorio

**GitHub:** https://github.com/NicoBoost/SERVIEXPRESS-ERP

**Proyecto:** SERVIEXPRESS ERP  
**Framework principal:** Django  
**Lenguaje:** Python  
**Base de datos objetivo:** Oracle Database

