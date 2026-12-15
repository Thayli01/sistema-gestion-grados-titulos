# Demostración temporal: Render + Supabase + Upstash

Despliegue **temporal** con **datos ficticios**, para que un evaluador pruebe el sistema desde
Internet. No es la instalación institucional (research R16): no hay acuerdo de nivel de servicio,
los planes gratuitos cambian sin aviso y no hay respaldos externos (Principio VII), así que **no se
cargan datos reales**. Si se pierde la base, se reconstruye repitiendo los pasos 4 a 7.

## Arquitectura

| Pieza | Servicio | Notas |
|---|---|---|
| Frontend | Render, sitio estático `grados-titulos-demo` | Reescribe `/api/*` a la API: un solo origen, cookie de primera parte |
| API | Render, servicio web Docker `grados-titulos-api` (gratuito) | Gunicorn con 2 procesos; servicios simulados en `127.0.0.1:8001` dentro del mismo contenedor |
| PostgreSQL | Supabase (gratuito), por el *Session pooler* (IPv4) | Usuario `<rol>.<proyecto>` (`POSTGRES_POOLER_PROYECTO`) y SSL |
| Documentos | Supabase Storage, API S3, bucket privado | Persisten fuera del contenedor (`STORAGE_BACKEND=s3`) |
| Caché | Upstash Redis (gratuito), `rediss://` | Solo catálogos; si falla, se lee de PostgreSQL |
| `revisar_plazos` | GitHub Actions, cada hora | `POST /api/v1/interno/tareas/revisar-plazos` con `X-Token-Tareas` |

Use la misma región en los tres proveedores (por ejemplo, Render *Virginia*, Supabase y Upstash
*us-east-1*).

**Limitaciones conocidas**:

- La API gratuita de Render se suspende tras 15 minutos sin tráfico. La primera solicitud
  después tarda alrededor de un minuto. Antes de una sesión de prueba, abra la página una vez.
- Supabase pausa los proyectos gratuitos tras una semana sin actividad.
- La reescritura del sitio estático agrega latencia.

## Requisitos

- Repositorio en GitHub (privado). Render despliega desde Git. **Antes de publicarlo**, revise
  qué se incluye: nunca `.env*` con valores, y no incluya `.claude/` ni `docs/normativa/` sin
  revisar y autorizar su contenido.
- Docker en la máquina local, con la imagen `grados-titulos-backend:local`. Los comandos montan
  el código actual de `backend/`.

## Pasos

### 1. Supabase

1. Cree el proyecto. Guarde la clave de la base, que es la del rol `postgres`.
2. Desactive la **Data API**: al crear el proyecto o en *Project Settings → Data API*.
3. *Connect → Session pooler*. Anote el host (`aws-0-<región>.pooler.supabase.com`) y el
   identificador del proyecto, que es lo que sigue a `postgres.` en el usuario.
4. *Storage*:
   - Cree el bucket **privado** `documentos`.
   - En *Storage → S3*, anote el endpoint (`https://<proyecto>.storage.supabase.co/storage/v1/s3`)
     y la región.
   - Genere un par de claves de acceso. Son de servidor, porque ignoran las políticas RLS.

### 2. Upstash

Cree una base Redis en la misma región. Anote la URL `rediss://default:<clave>@<host>:6379`.

### 3. Archivo de operación local

1. Copie `deploy/demo-render/operacion.env.ejemplo` como `.env.render-operacion` en la raíz.
   Lo ignoran git y Docker.
2. Complételo. Genere `POSTGRES_APP_PASSWORD` y `SECRET_KEY` largas y aleatorias, por ejemplo con
   `python -c "import secrets; print(secrets.token_urlsafe(40))"`.

### 4. Migraciones y rol de la aplicación (desde la máquina local, rol propietario)

```powershell
docker run --rm --env-file .env.render-operacion -e DB_CONEXION=propietario `
  -v "${PWD}/backend:/app" grados-titulos-backend:local `
  sh -c "python manage.py migrate && python manage.py preparar_rol_aplicacion && python manage.py preparar_particiones_auditoria"
```

`preparar_rol_aplicacion` funciona con el rol `postgres` de Supabase, que no es superusuario. El
rol `grados_titulos_app` queda sin atributos privilegiados.

Compruebe que la API podrá arrancar:

```powershell
docker run --rm --env-file .env.render-operacion -e DB_CONEXION=aplicacion `
  -v "${PWD}/backend:/app" grados-titulos-backend:local `
  python -m modulos.compartido.infraestructura.arranque
```

### 5. Cerrar la Data API

1. Ejecute `deploy/demo-render/supabase-cerrar-data-api.sql` en el *SQL Editor*.
2. La consulta final debe devolver 0 filas.
3. Repita este paso después de cualquier migración posterior.

### 6. Administrador inicial (interactivo; la clave no se muestra)

```powershell
docker run --rm -it --env-file .env.render-operacion -e DB_CONEXION=aplicacion `
  -v "${PWD}/backend:/app" grados-titulos-backend:local python manage.py crear_administrador
```

Use una clave **propia y única**. No la comparta con el evaluador. Debe ejecutarse **antes** del
paso 7, porque `crear_administrador` se niega si ya existe un administrador activo.

### 7. Datos ficticios para el evaluador

`cargar_demo` solo se ejecuta con `ENTORNO=desarrollo`, en esta máquina local. El servidor
desplegado no puede cargarlos: en Render `ENTORNO=produccion` y `produccion` se niega a arrancar
si recibe `DEMO_CLAVE_USUARIOS`.

Use una clave **nueva**, distinta de la del entorno local. Escríbala en la variable de la sesión
de PowerShell y no la guarde en archivos:

```powershell
$env:DEMO_CLAVE_USUARIOS = Read-Host "Clave de las cuentas ficticias"
docker run --rm --env-file .env.render-operacion -e ENTORNO=desarrollo -e DB_CONEXION=propietario `
  -e DEMO_CLAVE_USUARIOS -v "${PWD}/backend:/app" grados-titulos-backend:local python manage.py cargar_demo
Remove-Item Env:DEMO_CLAVE_USUARIOS
```

- Crea cuentas ficticias por rol (`90000001`…`90000009`, tesistas y docentes) con esa clave,
  catálogos y expedientes de ejemplo.
- Los documentos de ejemplo se suben al bucket. Esto comprueba también el almacenamiento S3.
- La cuenta ficticia `90000001` tiene el rol de administrador con la clave compartida. Si el
  evaluador no debe administrar, desactívela desde *Administración → Usuarios* con el
  administrador del paso 6.

### 8. Render

1. *New → Blueprint*, con el repositorio. Render lee `render.yaml`.
2. Complete los valores `sync: false`:

   | Variable | Valor |
   |---|---|
   | `ALLOWED_HOSTS` | `grados-titulos-api.onrender.com` |
   | `CSRF_TRUSTED_ORIGINS` | `https://grados-titulos-demo.onrender.com` |
   | `POSTGRES_HOST`, `POSTGRES_POOLER_PROYECTO`, `POSTGRES_APP_PASSWORD` | Los del paso 3 |
   | `REDIS_URL` | La del paso 2 |
   | `S3_*` | Los del paso 1 |
   | `TAREAS_INTERNAS_TOKEN` | Nuevo, largo y aleatorio |

3. Si Render asignó otros nombres de host, corrija `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` y el
   destino de la reescritura `/api/*` en `render.yaml` o en *Redirects/Rewrites* del sitio.

### 9. `revisar_plazos` cada hora

1. En GitHub, *Settings → Secrets and variables → Actions*, cree:
   - `DEMO_URL_API`: `https://grados-titulos-api.onrender.com`;
   - `DEMO_TOKEN_TAREAS`: el mismo `TAREAS_INTERNAS_TOKEN`.
2. El flujo `.github/workflows/revisar-plazos-demo.yml` se ejecuta cada hora. También puede
   ejecutarse a mano desde *Actions*.
3. La última ejecución se consulta en `GET /api/v1/admin/tareas/revisar-plazos/ultima-ejecucion`.

### 10. Verificación

- Inicie sesión en `https://grados-titulos-demo.onrender.com` con un DNI ficticio.
- Compruebe en las herramientas del navegador que `sessionid` y `csrftoken` llevan `Secure` y
  `SameSite=Lax`, y que `sessionid` lleva además `HttpOnly`.
- `https://grados-titulos-demo.onrender.com/api/docs/` debe responder 404.
- Adjunte un documento y descárguelo de nuevo.
- Ejecute el flujo `revisar-plazos-demo` a mano: la respuesta debe ser `EXITOSA`.

## Qué entregar al evaluador

- La URL del frontend.
- Los DNI de las cuentas ficticias por rol.
- La clave de las cuentas ficticias, por un canal privado.

Explíquele que la primera carga puede tardar alrededor de un minuto. Nunca entregue la clave del
administrador del paso 6 ni las del archivo de operación.

## Retirar la demostración

1. Suspenda o elimine los servicios de Render.
2. Elimine el proyecto de Supabase y la base de Upstash.
3. Borre `.env.render-operacion` y los secretos de GitHub.
