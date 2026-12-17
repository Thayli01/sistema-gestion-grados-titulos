# Sistema Web Integrado de Gestión y Seguimiento de Grados Académicos y Títulos Profesionales — UNSCH

Aplicación web que centraliza los expedientes de grado académico de bachiller y de título
profesional mediante tesis de la Universidad Nacional de San Cristóbal de Huamanga (UNSCH),
organiza las etapas del procedimiento según el reglamento vigente, coordina a los responsables de
cada etapa y permite que los estudiantes consulten el estado de sus trámites.

> **Proyecto académico con datos ficticios.** Todas las personas, expedientes, recibos y
> documentos de la demostración son inventados. Los sistemas institucionales externos (registro
> académico, pagos, personal docente, etc.) están **simulados**; el sistema no está conectado a
> ningún servicio real de la UNSCH ni de SUNEDU.

## Contenido

1. [Descripción general](#1-descripción-general)
2. [Problema que aborda](#2-problema-que-aborda)
3. [Objetivo general](#3-objetivo-general)
4. [Funcionalidades principales](#4-funcionalidades-principales)
5. [Perfiles de usuario](#5-perfiles-de-usuario)
6. [Arquitectura](#6-arquitectura)
7. [Tecnologías](#7-tecnologías)
8. [Estructura del repositorio](#8-estructura-del-repositorio)
9. [Requisitos de instalación](#9-requisitos-de-instalación)
10. [Variables de entorno](#10-variables-de-entorno)
11. [Puesta en marcha con Docker Compose](#11-puesta-en-marcha-con-docker-compose)
12. [Base de datos: migraciones e inicialización](#12-base-de-datos-migraciones-e-inicialización)
13. [Acceso a la demostración](#13-acceso-a-la-demostración)
14. [Pruebas](#14-pruebas)
15. [Documentación de la API](#15-documentación-de-la-api)
16. [Seguridad](#16-seguridad)
17. [Limitaciones conocidas](#17-limitaciones-conocidas)
18. [Documentación adicional](#18-documentación-adicional)

## 1. Descripción general

El sistema modela los dos procedimientos del **Reglamento General de Grados Académicos y Títulos
Profesionales de la UNSCH** (RCU N° 3403-2024-UNSCH-CU, del 20 de agosto de 2024):

- **Grado académico de bachiller** (Art. 10–12).
- **Título profesional mediante tesis** (Art. 13–48 y 73–75), individual o de dos integrantes,
  con cuatro subprocesos en el mismo expediente: proyecto de tesis, ejecución e informe final,
  sustentación y trámite del título.

La presentación es **híbrida**: el estudiante registra la solicitud y adjunta copias digitales,
y presenta además el expediente físico en Mesa de Partes, que registra la recepción con número y
fecha oficiales. Los plazos se cuentan desde esa recepción. El sistema **registra** las decisiones
de las autoridades (dictámenes, actos de Facultad, acuerdos del Consejo Universitario) con su
documento; **no las emite ni decide por ellas**.

## 2. Problema que aborda

El trámite de grados y títulos involucra a muchas dependencias (Escuela, Comisión dictaminadora,
Decanato, jurado, Mesa de Partes, Unidad de Certificación, Grados y Títulos y Consejo
Universitario), con requisitos y plazos fijados por el reglamento. Sin un sistema común:

- el estudiante no sabe en qué etapa está su expediente ni quién debe actuar;
- los responsables no tienen una bandeja de lo que les corresponde ni alertas de vencimiento;
- los plazos en días hábiles se calculan a mano;
- no queda una trazabilidad confiable de quién hizo qué, cuándo y con qué rol.

## 3. Objetivo general

Centralizar y dar seguimiento a los expedientes de grado de bachiller y de título profesional
mediante tesis de la UNSCH, aplicando las etapas, responsables, requisitos y plazos del
reglamento, con control de acceso por rol, auditoría de las acciones y consulta del estado del
trámite por parte del estudiante.

## 4. Funcionalidades principales

Implementadas y cubiertas por pruebas automatizadas:

- **Acceso**: inicio de sesión con DNI o correo; selección del rol activo cuando una persona
  tiene varios roles; cambio de rol desde la cabecera; cierre de sesión y expiración de sesión.
- **Panel por rol**: cada perfil ve su descripción, su bandeja y los «pendientes de su etapa»
  (cantidad real de expedientes por estado).
- **Grado de bachiller**: solicitud, requisitos del Art. 10 con carga de documentos, envío,
  recepción física, derivación a la Comisión, observaciones y subsanación, dictamen, acto de la
  Facultad, revisión de la Unidad de Certificación, Grados y Títulos y acuerdo del Consejo
  Universitario.
- **Titulación por tesis**:
  - proyecto (uno o dos integrantes según la escuela), verificación del grado de bachiller en el
    registro académico simulado, asesor, nominación del jurado, hasta dos rondas de
    observaciones, dictamen e inscripción;
  - ejecución: presentación de la tesis, verificación de originalidad (simulada), revisión y
    aprobación por el jurado;
  - sustentación: programación (con la advertencia del Art. 38), publicación, suspensión,
    calificación individual de cada miembro, nota final y resultado (Art. 41–45). La calificación
    solo se habilita desde la fecha y hora programadas (hora de Lima);
  - trámite del título por integrante, con requisitos precargados (acta, URL del repositorio,
    grado de bachiller) y las mismas etapas de dictamen, Facultad, Unidad y Consejo Universitario;
  - solicitudes de cambio y retiro de integrante.
- **Mesa de Partes**: bandeja de expedientes pendientes de recepción física y registro de la
  recepción (número oficial, fecha y constancia).
- **Plazos y alertas**: cálculo en días hábiles con feriados del catálogo; tarea periódica
  `revisar_plazos` que registra alertas «por vencer» y «vencido» y notifica, **sin cambiar
  estados**.
- **Notificaciones** dentro del sistema, con contador de no leídas.
- **Administración**: usuarios y asignación o revocación de roles con su ámbito (facultad o
  escuela), catálogos (facultades, escuelas, requisitos, parámetros de plazo, días no laborables),
  estado de las tareas programadas y consulta de la auditoría.
- **Auditoría** de solo inserción: cada acción registra usuario, rol activo, fecha, acción,
  entidad y expediente; los accesos denegados también se registran.
- **Interfaz adaptable** hasta 375 px de ancho, con componentes accesibles.

## 5. Perfiles de usuario

El sistema define diez roles (`backend/modulos/identidad/dominio/permisos.py`). Una persona puede
tener varios; actúa siempre con un **rol activo**, y la auditoría registra con qué rol hizo cada
acción.

| # | Rol | Ámbito | Responsabilidad en el sistema |
|---|-----|--------|-------------------------------|
| 1 | Estudiante | Sus propios expedientes | Crea solicitudes, adjunta requisitos, envía y subsana observaciones; consulta etapas y plazos |
| 2 | Mesa de Partes | Su facultad | Registra la recepción física (acción exclusiva de este rol) |
| 3 | Personal administrativo | Su facultad | Revisión documental y registro de los actos emitidos por las autoridades |
| 4 | Director de Escuela | Su escuela | Deriva a la Comisión, eleva dictámenes, nomina el jurado |
| 5 | Comisión dictaminadora | Su facultad | Revisa requisitos, observa y registra el dictamen |
| 6 | Decano | Su facultad | Deriva, nomina y remite al jurado, programa sustentaciones, actos de la Facultad |
| 7 | Asesor | Expedientes en que está designado | Consulta el avance de las tesis que asesora |
| 8 | Jurado | Expedientes en que está designado | Revisa el proyecto y la tesis; califica la sustentación |
| 9 | Unidad de Certificación, Grados y Títulos | Institucional | Revisión de la Unidad y registro del acuerdo del Consejo Universitario |
| 10 | Administrador | Institucional | Usuarios y roles, catálogos, tareas y auditoría; consulta de expedientes de solo lectura |

Detalle de acciones y permisos: [docs/actores-y-permisos.md](docs/actores-y-permisos.md).

## 6. Arquitectura

**Monolito modular** con capas hexagonales por módulo:

- `dominio/`: reglas de negocio y máquinas de estados en Python puro (sin Django);
- `aplicacion/`: casos de uso que dependen de puertos (interfaces);
- `infraestructura/`: adaptadores de ORM, almacenamiento, HTTP y caché;
- `api/`: vistas y serializadores de Django REST Framework.

Una prueba de arquitectura (`backend/tests/arquitectura/`) falla si `dominio/` o `aplicacion/`
importan Django o si un módulo depende de otro sin permiso.

```text
Navegador ──▶ proxy (Nginx :8080) ──┬──▶ frontend (Nginx, React compilado)
                                    └──▶ /api/ ─▶ backend (Django + Gunicorn, N réplicas)
                                                    │        │          │
                                               PostgreSQL  Redis   mock-servicios (HTTP)
                                            (fuente de   (solo     (6 servicios
                                              verdad)    caché de   institucionales
                                                         catálogos) simulados)
                         programador ─▶ tareas periódicas (revisar_plazos)
```

- **PostgreSQL** es la única fuente de verdad; **Redis** solo guarda en caché los catálogos.
- Las réplicas del backend no guardan estado propio (sesión y documentos fuera del proceso), por
  lo que pueden escalarse horizontalmente detrás de Nginx.
- Los documentos se guardan en un volumen local o en un almacenamiento compatible con S3.

Más detalle: [docs/arquitectura.md](docs/arquitectura.md).

### Servicios simulados frente a integraciones reales

| Servicio institucional | Estado en este proyecto |
|---|---|
| Registro académico (grado de bachiller, situación del egresado) | **Simulado** (`mock-servicios`) |
| Pagos (verificación de recibos) | **Simulado** |
| Personal docente (condición, categoría y antigüedad) | **Simulado** |
| Registro nacional de grados | **Simulado** |
| Verificación de originalidad | **Simulado** |
| Repositorio institucional de tesis | **Simulado** |
| Correo electrónico | **No implementado**: las notificaciones son internas (canal de consola en desarrollo) |

Los servicios simulados se comunican por HTTP real con su propio contenedor, pero su contrato es
una suposición: **conectar un sistema real exige escribir un adaptador nuevo** según el contrato
institucional, no solo cambiar una URL.

## 7. Tecnologías

| Capa | Tecnología |
|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework 3.16, drf-spectacular, Gunicorn |
| Frontend | React 19, TypeScript 5.9, Vite 7, React Router, TanStack Query, React Hook Form, Zod |
| Datos | PostgreSQL 17, Redis 7 (caché) |
| Infraestructura | Docker, Docker Compose, Nginx |
| Calidad | pytest, Ruff, mypy (estricto en dominio y aplicación), Vitest, Testing Library, ESLint |
| Integración continua | GitHub Actions (`.github/workflows/ci.yml`) |

## 8. Estructura del repositorio

```text
backend/
├── config/            Configuración de Django (settings por entorno, urls, gunicorn)
├── modulos/
│   ├── compartido/    Puertos comunes, errores, reloj, tareas, almacenamiento
│   ├── identidad/     Usuarios, roles, rol activo y permisos
│   ├── catalogos/     Facultades, escuelas, requisitos, plazos, días no laborables
│   ├── expedientes/   Núcleo: expediente, etapas, documentos, observaciones, decisiones
│   ├── bachiller/     Procedimiento de grado de bachiller
│   ├── titulacion/    Procedimiento de título por tesis (proyecto, ejecucion,
│   │                  sustentacion, tramite_titulo)
│   ├── plazos/        Calendario hábil y alertas de plazo
│   ├── notificaciones/
│   ├── auditoria/     Registro de auditoría de solo inserción
│   ├── integraciones/ Puertos y adaptadores HTTP de los servicios externos
│   └── mock_servicios/ Servicios externos simulados
├── demo/              Comando cargar_demo con datos ficticios
└── tests/             unit/, integration/, contract/, arquitectura/
frontend/
├── src/app/           Rutas, sesión, rol activo, menú y perfiles
├── src/modulos/       Pantallas por funcionalidad
├── src/compartido/    Componentes, formularios y estilos
└── tests/             Pruebas de componentes (Vitest)
docker/                Dockerfiles, proxy Nginx y programador de tareas
deploy/demo-render/    Guía de la demostración temporal en Render + Supabase + Upstash
specs/001-gestion-grados-titulos/
                       Especificación, plan, investigación, modelo de datos,
                       contratos OpenAPI, guía de validación y tareas
docs/                  Documentación técnica del proyecto
docker-compose.yml     Servicios locales
.env.example           Plantilla de variables de entorno (sin valores secretos)
```

## 9. Requisitos de instalación

- Docker Engine o Docker Desktop con **Docker Compose v2**.
- Git.
- Puertos libres: **8080** (aplicación) y **5432** (PostgreSQL, publicado solo en `127.0.0.1`).
- Opcional, para ejecutar las pruebas del frontend fuera de contenedores: **Node.js 24**.

## 10. Variables de entorno

La configuración se lee de un archivo `.env` en la raíz, que **nunca se versiona**. Se crea a
partir de la plantilla:

```bash
cp .env.example .env
```

Complete como mínimo estos valores (genere claves largas y aleatorias, distintas entre sí):

| Variable | Uso |
|---|---|
| `SECRET_KEY` | Clave de Django |
| `POSTGRES_PASSWORD` | Clave del propietario de la base; solo la recibe el servicio `migrador` |
| `POSTGRES_APP_PASSWORD` | Clave del rol de la aplicación, con privilegios mínimos, que usan las réplicas |
| `MOCK_SERVICIOS_API_KEY` | Clave con la que el backend se autentica ante los servicios simulados |
| `DEMO_CLAVE_USUARIOS` | Clave común de las cuentas ficticias que crea `cargar_demo` |

`ENTORNO` admite `desarrollo`, `pruebas` o `produccion`. Los datos de demostración, la
documentación interactiva de la API y el reloj ajustable solo funcionan con
`ENTORNO=desarrollo`. El resto de variables (réplicas, procesos de Gunicorn, almacenamiento S3,
límites de conexiones) está explicado en `.env.example`.

## 11. Puesta en marcha con Docker Compose

```bash
cp .env.example .env                 # y completar las claves
docker compose build
docker compose up -d postgres redis
docker compose run --rm migrador     # migraciones, rol de la aplicación y particiones de auditoría
docker compose up -d                 # proxy, frontend, backend, mock-servicios, programador
docker compose run --rm --no-deps backend python manage.py cargar_demo   # solo ENTORNO=desarrollo
```

La aplicación queda en **http://localhost:8080**. `docker compose ps` debe mostrar los servicios
`proxy`, `frontend`, `backend`, `mock-servicios`, `programador`, `postgres` y `redis` en
ejecución.

### Comprobaciones de salud

| Ruta | Qué indica | Respuestas |
|---|---|---|
| `GET /api/v1/salud` | **Preparación**: la réplica puede procesar solicitudes (PostgreSQL responde a `SELECT 1`) | `200 {"estado": "LISTO"}` o `503 {"estado": "NO_LISTO"}` |
| `GET /api/v1/salud/proceso` | **Disponibilidad**: el proceso de la aplicación atiende, sin consultar dependencias | `200 {"estado": "ACTIVO"}`; si el proceso no atiende, no hay respuesta |

```bash
curl -s http://localhost:8080/api/v1/salud            # {"estado":"LISTO"}
curl -s http://localhost:8080/api/v1/salud/proceso    # {"estado":"ACTIVO"}
```

- Son públicas: no exigen sesión, no se auditan y solo devuelven `estado` (sin versiones, nombres
  de servidor, réplica, errores ni datos).
- Redis no se comprueba: es solo caché de catálogos y el sistema funciona sin él.
- El healthcheck del servicio `backend` en Docker Compose consulta `/api/v1/salud` con
  `python -m modulos.compartido.infraestructura.sonda_salud` (la imagen no incluye `curl`). Una
  réplica sin base de datos queda `unhealthy` y el proxy no arranca hasta que haya una `healthy`.
- La conexión a PostgreSQL tiene un tiempo máximo (`DB_CONNECT_TIMEOUT`, 3 s por defecto): si la
  base no responde, `/salud` contesta 503 en ese tiempo y `/salud/proceso` sigue respondiendo.

Escalamiento horizontal del backend (opcional):

```bash
docker compose up -d --scale backend=3     # o BACKEND_REPLICAS=3 en .env
```

Para detener los servicios **sin borrar datos**: `docker compose stop` (o `docker compose down`
**sin** `-v`). La opción `-v` elimina los volúmenes con la base de datos y los documentos.

## 12. Base de datos: migraciones e inicialización

- Las migraciones **nunca** se ejecutan al arrancar un contenedor. Se aplican con
  `docker compose run --rm migrador` antes del primer inicio y después de cada actualización.
- El `migrador` es el único servicio con la clave del propietario. También crea o actualiza el
  rol de la aplicación (`preparar_rol_aplicacion`) y las particiones anuales de la auditoría
  (`preparar_particiones_auditoria`).
- Si se omite este paso, el backend no arranca: Gunicorn comprueba antes el rol y las migraciones
  y termina con el mensaje «Ejecute primero: docker compose run --rm migrador».
- Hay migraciones en los módulos `identidad`, `catalogos`, `expedientes`, `titulacion`,
  `plazos`, `notificaciones`, `auditoria` y `compartido` (carpetas `migrations/`).
- Primer administrador sin datos de demostración (interactivo, la clave no se muestra):

  ```bash
  docker compose run --rm --no-deps backend python manage.py crear_administrador
  ```

## 13. Acceso a la demostración

`cargar_demo` (solo con `ENTORNO=desarrollo`, idempotente) crea una facultad con dos escuelas,
días no laborables, requisitos, parámetros de plazo, expedientes en distintas etapas y una cuenta
ficticia por rol. Se ingresa con el **DNI o el correo**; la clave de todas las cuentas es el valor
de `DEMO_CLAVE_USUARIOS` del `.env` local. **La clave no se publica en este repositorio**; el
evaluador la recibe por un canal privado.

| DNI | Correo | Rol |
|-----|--------|-----|
| 90000001 | administrador@demo.test | Administrador |
| 90000002 | estudiante@demo.test | Estudiante |
| 90000003 | director@demo.test | Director de Escuela |
| 90000004 | comision@demo.test | Comisión dictaminadora |
| 90000005 | decano@demo.test | Decano |
| 90000006 | asesor@demo.test | Asesor y jurado |
| 90000007 | jurado@demo.test | Jurado |
| 90000008 | mesa.personal@demo.test | Mesa de Partes y Personal administrativo (dos roles) |
| 90000009 | unidad.cgt@demo.test | Unidad de Certificación, Grados y Títulos |

Datos adicionales: estudiantes 90000010–90000014 con expedientes de bachiller en distintas
etapas; 90000015 y 90000016 con plazos vencido y por vencer; tesistas 90000020, 90000021 y
90000026 (con grado de bachiller en el registro simulado) y 90000025 (sin él); docentes 90000022
y 90000023. Al terminar, `cargar_demo` muestra la lista completa de cuentas.

## 14. Pruebas

Backend (con el servicio `migrador`, que crea su propia base de pruebas `test_grados_titulos`;
la base de desarrollo no se toca). Requiere `BACKEND_DESARROLLO=true` en `.env`:

```bash
docker compose run --rm migrador sh -c "ruff check . && mypy"
docker compose run --rm migrador pytest
docker compose run --rm migrador python manage.py makemigrations --check --dry-run
```

Frontend (requiere Node.js 24):

```bash
cd frontend
npm ci
npm test              # Vitest
npm run typecheck     # TypeScript
npm run lint          # ESLint
npm run build         # build de producción
```

Sin Node.js instalado, las mismas órdenes pueden ejecutarse en un contenedor temporal:

```bash
docker run --rm -v "$PWD/frontend:/app" -v /app/node_modules -w /app node:24-alpine \
  sh -c "npm ci && npm test && npm run lint && npm run typecheck"
```

GitHub Actions ejecuta estas verificaciones, la comprobación de migraciones, una instalación
limpia y la construcción de las imágenes en cada pull request y en `main`. Detalle y últimos
resultados: [docs/pruebas.md](docs/pruebas.md).

## 15. Documentación de la API

- Contrato OpenAPI 3: [`specs/001-gestion-grados-titulos/contracts/api-sistema.yaml`](specs/001-gestion-grados-titulos/contracts/api-sistema.yaml).
  Describe solo las rutas implementadas (45, las mismas que expone Django); una prueba de
  contrato compara el esquema generado con este archivo.
- Tipos TypeScript del frontend generados desde el contrato: `cd frontend && npm run generar-tipos`.
- Contrato de los servicios simulados: [`contracts/mock-servicios.yaml`](specs/001-gestion-grados-titulos/contracts/mock-servicios.yaml).
- Documentación interactiva (Swagger UI), **solo con `ENTORNO=desarrollo`**:
  http://localhost:8080/api/docs/ (esquema en `/api/docs/esquema/`).
- Todas las rutas usan el prefijo `/api/v1/`. Resumen: [docs/api.md](docs/api.md).

## 16. Seguridad

- **Secretos fuera del repositorio**: `.env` y `.env.*` están en `.gitignore` (excepto
  `.env.example`, que no contiene valores). No hay claves en el código.
- **Sesión** de Django guardada en PostgreSQL, en cookie `HttpOnly` y `SameSite=Lax` (`Secure` fuera de desarrollo),
  con protección CSRF (cabecera `X-CSRFToken`); las claves se validan con los validadores de
  Django.
- **Permisos en el backend**: cada acción comprueba el rol activo, sus acciones y el ámbito del
  expediente (facultad, escuela o designación). El frontend solo oculta opciones; la autorización
  real la aplica la API.
- **Privilegios mínimos en la base**: las réplicas usan un rol que no es propietario ni
  superusuario y no puede modificar ni borrar la auditoría.
- **Auditoría** inmutable (solo inserción), incluidos los accesos denegados.
- **Datos ficticios**: `cargar_demo` solo se ejecuta en desarrollo y no lee archivos externos.
- **Reloj ajustable** (`fijar_fecha`) solo en desarrollo; en pruebas y producción se usa siempre
  la hora del servidor.
- Los servicios simulados exigen `MOCK_SERVICIOS_API_KEY` y no publican puertos.

## 17. Limitaciones conocidas

- **Integraciones simuladas**: ningún servicio institucional real está conectado (ver §6).
- **Sin correo electrónico**: las notificaciones solo se muestran dentro del sistema.
- **Fin del acto de sustentación**: el sistema habilita la calificación desde la fecha y hora
  programadas, pero no registra la finalización del acto público (Art. 39–40). Es una mejora
  propuesta, no implementada.
- **Aspectos normativos pendientes**: el reglamento tiene puntos ambiguos (plazos sin evento de
  inicio, qué ocurre tras la segunda ronda de observaciones, tesis grupales en el trámite de
  título, entre otros). El sistema los muestra como avisos y no decide por la universidad. Lista
  completa en la sección «Aspectos de la normativa pendientes de validación» de
  [spec.md](specs/001-gestion-grados-titulos/spec.md).
- **Plazo del Art. 44**: el sistema cuenta el plazo de levantamiento de observaciones desde el
  cierre de la calificación, mientras el reglamento lo cuenta desde la fecha de sustentación.
- **Respaldos y restauración no implementados**: no existen los comandos `respaldar` ni
  `restaurar`, ni respaldos automáticos. El servicio `restaurador` de Docker Compose solo está
  reservado (ejecuta `manage.py help`). La política de respaldo y su retención están pendientes de
  validación institucional; mientras tanto, la conservación de los datos depende de los volúmenes
  Docker (`postgres-datos` y `documentos`).
- **Pendiente de implementación**: la prueba automatizada de escalamiento con varias réplicas
  (`backend/tests/escalamiento/`).
- **Presentación completamente digital**: requiere autorización institucional; rige la modalidad
  híbrida.
- **Demostración pública temporal** (Render + Supabase + Upstash): planes gratuitos sin garantía
  de permanencia; la API se suspende tras 15 minutos sin tráfico. Ver
  [deploy/demo-render/README.md](deploy/demo-render/README.md).
- El paquete del frontend supera los 500 kB minificado (aviso de Vite, sin división de código).

## 18. Documentación adicional

| Documento | Contenido |
|---|---|
| [docs/README.md](docs/README.md) | Índice de la documentación técnica |
| [docs/arquitectura.md](docs/arquitectura.md) | Arquitectura general e infraestructura Docker |
| [docs/flujos.md](docs/flujos.md) | Flujos de bachiller y de titulación por tesis |
| [docs/actores-y-permisos.md](docs/actores-y-permisos.md) | Matriz de actores, acciones y ámbitos |
| [docs/modelo-de-datos.md](docs/modelo-de-datos.md) | Resumen del modelo de datos |
| [docs/api.md](docs/api.md) | Resumen de la API |
| [docs/pruebas.md](docs/pruebas.md) | Ejecución de pruebas y resultados |
| [specs/001-gestion-grados-titulos/](specs/001-gestion-grados-titulos/) | Especificación, plan, investigación técnica, modelo de datos, contratos y guía de validación |
