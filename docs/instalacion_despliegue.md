# Instalación y despliegue

## Preparación

1. Instale una versión Python compatible, cree un entorno virtual y ejecute
   `pip install -r requirements.txt`.
2. No es necesario crear `.env`: Django lee la configuración del entorno del proceso.
   Use `.env.example` como referencia de variables y configure en Doppler un
   `DJANGO_SECRET_KEY` aleatorio, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`,
   `SERVIEXPRESS_DATABASE=oracle` y las variables de conexión Oracle. Configure
   `PUBLIC_BASE_URL` con la URL
   canónica HTTPS de la aplicación, por ejemplo `https://taller.example.com`; debe
   coincidir con el origen que visitan los usuarios. Configure
   `ACCOUNT_EMAIL_VERIFICATION_REQUIRED=True` en producción (es el valor predeterminado
   si no se define). No uses `DJANGO_DEBUG` como sustituto de esta opción.
   `DJANGO_SECRET_KEY` es obligatorio.
3. Configure `DJANGO_CSRF_TRUSTED_ORIGINS` con orígenes HTTPS exactos. Active
   `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE` y
   `DJANGO_CSRF_COOKIE_SECURE` detrás de HTTPS. Habilite HSTS solo después de comprobar
   HTTPS y la configuración del dominio.
4. Configure `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`,
   `EMAIL_HOST`, `EMAIL_PORT`, `DEFAULT_FROM_EMAIL` y, si el proveedor los requiere,
   `EMAIL_HOST_USER` y `EMAIL_HOST_PASSWORD` en Doppler. Active exactamente
   uno de `EMAIL_USE_TLS` o `EMAIL_USE_SSL`, según la configuración del proveedor.
   Sin host y remitente configurados, la verificación de correo y la recuperación de
   contraseña no están disponibles. Pruebe el envío SMTP en el entorno de despliegue; no
   se considera validado solo por configurar estos valores. Use un backend de caché
   compartido para que la limitación de solicitudes sea efectiva en todos los procesos.
5. Publique la política de privacidad y condiciones de uso aprobadas antes de producción.
   El formulario actual solo solicita consentimiento para crear y gestionar la ficha;
   no representa la aceptación de una política o condiciones no publicadas.
6. Confirme explícitamente servidor/PDB, esquema, propietario, permisos y respaldo.
   Compruebe `doppler run -- python manage.py check` y revise las migraciones generadas.

## Base de datos y PL/SQL

Las migraciones y scripts no se ejecutan automáticamente. Solo con autorización para
la instancia identificada, ventana y respaldo:

1. Aplique las migraciones aprobadas con `doppler run -- python manage.py migrate`.
2. Compile en orden `010_inventory_pkg.sql`, `020_iteration2_pkg.sql` y
   `030_iteration3_pkg.sql` desde `database/plsql/README.md`.
3. Ejecute `doppler run -- python manage.py crear_roles`.
4. Pruebe entrada/salida de stock, reservas, recepción, finalización, boleta y permisos
   desde una cuenta de prueba; compruebe el registro en Oracle.

No ejecutar `migrate` ni scripts de este repositorio en producción sin autorización
específica, backup probado y plan de reversión.

## Comprobaciones de aplicación

En local, para probar la verificación configure `DJANGO_DEBUG=True`,
`PUBLIC_BASE_URL=http://127.0.0.1:8000`,
`ACCOUNT_EMAIL_VERIFICATION_REQUIRED=True` y
`EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` en Doppler. Inicie el
servidor con `doppler run -- python manage.py runserver`, registre una cuenta de prueba y
abra en el mismo equipo el enlace que imprime la consola. La página y su formulario de verificación deben permanecer en el
origen `http://127.0.0.1:8000`. Para probar desde otro host, configure como
`PUBLIC_BASE_URL` el origen exacto donde se sirve la aplicación. No agregue `null` a
`CSRF_TRUSTED_ORIGINS`; un origen opaco debe seguir rechazado.

Para probar la entrega SMTP, configure `ACCOUNT_EMAIL_VERIFICATION_REQUIRED=True`,
`PUBLIC_BASE_URL` con el origen real y SMTP operativo. El backend de consola imprime
enlaces para desarrollo, pero no entrega correo por SMTP. Con la verificación
habilitada, la cuenta no se activa hasta validar el token, que vence y no puede
reutilizarse.

```powershell
doppler run -- python manage.py check
doppler run -- python manage.py test
doppler run -- python manage.py makemigrations --check --dry-run
doppler run -- python -m compileall -q apps config
```

Para validar presentación, consulte las rutas `reportes/`, `compras/recepciones/` y
`boletas/` con un usuario de cada rol. La prueba SQLite local no valida bloqueos,
tipos Oracle, PL/SQL, concurrencia ni DTE.

## Operación

- Configure rotación/retención de logs, respaldos cifrados y procedimiento de
  recuperación.
- No registre contraseñas, datos financieros innecesarios ni datos personales en logs.
- Use HTTPS, servidor WSGI/ASGI de producción y servidor estático; no use `runserver`
  en producción.
- Configure el servidor estático para publicar los recursos recopilados desde
  `STATIC_ROOT`; ejecute `doppler run -- python manage.py collectstatic` durante el despliegue.
- Supervise errores de conexión, fallos PL/SQL, stock crítico y resultados de
  comprobaciones tras el despliegue.
- La boleta de esta versión es interna; su sustitución por DTE requiere proveedor y
  validación tributaria independiente.
- En producción, mantenga `ACCOUNT_EMAIL_VERIFICATION_REQUIRED=True`. Las coincidencias
  con fichas existentes pasan a revisión del personal; no se vinculan automáticamente
  sin verificar la identidad.
