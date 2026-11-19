# Conexión de MongoDB

MongoDB se conecta a SERVIEXPRESS mediante PyMongo como servicio documental
opcional e independiente. Django mantiene su base relacional en `DATABASES`:
SQLite sigue siendo la opción local y Oracle conserva su configuración existente.
MongoDB no reemplaza el ORM, no crea colecciones por sí solo y no recibe datos de
negocio durante el inicio de Django.

## Requisitos

- Python y las dependencias del proyecto instaladas desde `requirements.txt`.
- MongoDB Community Server accesible desde el entorno de SERVIEXPRESS.
- No se requieren credenciales en el repositorio. Si la instancia exige
  autenticación, configure el URI autorizado en el entorno del proceso o en
  Doppler; Django no carga archivos `.env`.

PyMongo ya está incluido en `requirements.txt`.

## Configuración

Use `.env.example` como referencia y configure estas variables en el entorno del
proceso o en Doppler:

```text
MONGODB_ENABLED=False
MONGODB_URI=mongodb://127.0.0.1:27017/
MONGODB_DATABASE=serviexpress
MONGODB_SERVER_SELECTION_TIMEOUT_MS=5000
```

`MONGODB_ENABLED` acepta `True` o `False` (sin distinguir mayúsculas). El valor
predeterminado es `False`. El tiempo de espera debe ser un entero positivo.

## Activación y comprobación

Para habilitar MongoDB, establezca `MONGODB_ENABLED=True` en el entorno del
proceso. Después ejecute:

```powershell
doppler run -- python manage.py check_mongodb
```

El comando envía `db.command("ping")` y comunica éxito o un error de conexión
sin exponer el URI. La conexión es bajo demanda; iniciar Django no conecta con
MongoDB. Si el servicio está habilitado pero no disponible, la comprobación
explícita informa el error. La aplicación conserva SQLite/Oracle para sus
operaciones existentes.

También se puede desactivar MongoDB estableciendo esta variable en el entorno del
proceso:

```text
MONGODB_ENABLED=False
```

Con MongoDB deshabilitado, el comando omite el ping y el acceso al cliente se
rechaza explícitamente; ninguna operación intenta conectarse en segundo plano.
El cliente compartido se cierra al finalizar el proceso y puede cerrarse antes
mediante `close_mongodb_connection()`.

## Pruebas

Las pruebas unitarias de `config` simulan PyMongo para verificar cliente único,
ping, cierre, errores y el comportamiento deshabilitado sin depender de datos
reales. Para probar una instancia local, habilite MongoDB en el entorno y ejecute
`doppler run -- python manage.py check_mongodb`. No ejecute pruebas contra una base de datos de
producción.
