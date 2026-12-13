---

description: "Lista de tareas para implementar el Sistema de Gestión y Seguimiento de Grados y Títulos (UNSCH)"
---

# Tasks: Sistema Web Integrado de Gestión y Seguimiento de Grados Académicos y Títulos Profesionales de la UNSCH

**Input**: documentos de diseño en `/specs/001-gestion-grados-titulos/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md);
Constitución 1.1.0 (`.specify/memory/constitution.md`)

**Tests**: OBLIGATORIAS según el Principio V de la Constitución y research R13. Cada regla de
negocio derivada del reglamento, cada caso de uso y cada adaptador de integración (incluidos sus
casos de error y de servicio no disponible) tiene su prueba. **No se exige TDD** (research R13):
las pruebas pueden escribirse antes o después del código, pero deben estar terminadas y en verde
antes de cerrar cada historia y antes de integrar sus cambios a la rama principal. Los porcentajes
de cobertura de R13 (90 % `dominio/`, 80 % backend, 70 % frontend) son objetivos informados, no
bloqueantes.

**Organization**: las tareas se agrupan por historia de usuario (US1–US6 de spec.md) para que
cada una pueda implementarse y probarse por separado.

**Reglas que aplican a todas las tareas** (no se repiten en cada una):

- Stack fijo (Constitución, Principio II): React + Vite + TypeScript; Python + Django REST
  Framework; PostgreSQL; Redis; Docker; GitHub Actions. No se agregan tecnologías fuera de las
  librerías de apoyo de research R1, R9, R13–R15.
- Cada módulo de negocio del backend tiene las capas `dominio/`, `aplicacion/`, `infraestructura/`
  y `api/`. `dominio/` y `aplicacion/` no importan `django` ni `rest_framework` (research R2).
  `catalogos` usa la versión ligera sin capa de dominio propia.
- Ningún proceso automático cambia el estado de una etapa, subproceso o expediente (FR-008,
  FR-025, research R7). Las transiciones marcadas con 🔒 en data-model.md §5 solo ocurren al
  registrar una `Decision` con su documento.
- Toda acción relevante se audita con usuario, rol activo, acción (tipo de evento), entidad,
  identificador y fecha y hora. **No se almacenan direcciones IP**, contraseñas, tokens,
  identificadores de sesión, claves CSRF ni contenido de documentos (research R10).
- Solo datos ficticios (Principio X). Credenciales y claves por variables de entorno (`.env` no
  versionado).
- Los **17 aspectos normativos pendientes** de spec.md **no se resuelven en código**: donde
  aplican, el sistema muestra el aviso "pendiente de validación normativa" y no decide. En
  particular, tras un segundo desaprobado (aspecto 15) el sistema no cierra ni crea expedientes, y
  el trámite de título en tesis grupal (aspecto 16) se modela de forma provisional, uno por
  integrante.
- Los valores provisionales (respaldo diario conservando 7 copias, R16) se configuran por
  variable de entorno y no se presentan como política definitiva.
- **Escalamiento horizontal** (research R19): el backend debe poder ejecutarse con varias
  réplicas.
  - **Sin estado propio**: ninguna tarea guarda en memoria de proceso ni en el disco local de
    una réplica algo que otra necesite (sesiones, rol activo, documentos, fecha fijada, datos de
    negocio).
  - **Bloqueo de fila**: todo caso de uso que cambie el estado de un expediente o subproceso,
    también los de `bachiller` y `titulacion`, se ejecuta en una transacción. Bloquea primero el
    `Expediente` y después el `Subproceso` con `SELECT … FOR UPDATE` a través del repositorio
    (data-model §3, "Concurrencia e integridad").
  - **Migraciones**: nunca se ejecutan al arrancar un contenedor.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: puede ejecutarse en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: historia de usuario a la que pertenece (US1…US6)
- Cada tarea indica la ruta exacta del archivo

## Path Conventions

Aplicación web (plan.md, "Project Structure"):

- Backend: `backend/config/`, `backend/modulos/<modulo>/{dominio,aplicacion,infraestructura,api}/`,
  `backend/demo/`, `backend/tests/{unit,integration,contract,arquitectura}/`
- Frontend: `frontend/src/{app,api,compartido,modulos}/`, `frontend/tests/`
- Raíz: `docker/`, `docker-compose.yml`, `.env.example`, `deploy/`, `.github/workflows/ci.yml`

---

## Phase 1: Setup (infraestructura compartida)

**Purpose**: inicializar el repositorio, los dos proyectos y el entorno Docker reproducible.

- [X] T001 Crear la estructura de carpetas de plan.md ("Source Code"): `backend/config/`, `backend/modulos/` (compartido, identidad, catalogos, expedientes, bachiller, titulacion con proyecto/ejecucion/sustentacion/tramite_titulo, plazos, notificaciones, auditoria, integraciones, mock_servicios), `backend/demo/`, `backend/tests/{unit,integration,contract,arquitectura}/`, `frontend/src/{app,api,compartido,modulos}/`, `frontend/tests/`, `docker/`, `deploy/`, cada una con un `__init__.py` o `.gitkeep` según corresponda. Cada carpeta de primer nivel de `backend/modulos/` y `backend/demo/` se registra como aplicación de Django: `apps.py`, `models.py` que solo importa los modelos de `infraestructura/modelos.py` (y de `<subproceso>/infraestructura/modelos.py` en `titulacion`), `migrations/` y `management/commands/` en la raíz del módulo; los subprocesos de `titulacion` son subpaquetes, no aplicaciones (research R2)
- [X] T002 Crear `.gitignore` en la raíz que excluya `.env`, `node_modules/`, `__pycache__/`, `.venv/`, `media/`, `coverage/`, `dist/` y volúmenes locales
- [X] T003 Inicializar el proyecto Django en `backend/pyproject.toml` con Python 3.12, Django 5.2 LTS, djangorestframework 3.16, drf-spectacular, psycopg 3, django-storages[s3], redis, httpx; dependencias de desarrollo pytest, pytest-django, pytest-cov, ruff, mypy, django-stubs (research R1, R13, R15)
- [X] T004 Crear `backend/manage.py` y `backend/config/{__init__,urls,wsgi,asgi}.py` con el prefijo `/api/v1/` y `/api/docs/` solo cuando `ENTORNO=desarrollo` (research R15)
- [X] T005 Crear la configuración por entorno en `backend/config/settings/{base,desarrollo,pruebas,produccion}.py`, leyendo todo valor sensible de variables de entorno: `SECRET_KEY`, base de datos, `REDIS_URL`, `STORAGE_BACKEND`, credenciales S3, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `MOCK_SERVICIOS_URL`, `MOCK_SERVICIOS_API_KEY`
- [X] T006 [P] Configurar ruff y mypy (mypy estricto en **todas** las carpetas `dominio/` y `aplicacion/` bajo `backend/modulos/`, a cualquier profundidad, incluidas `titulacion/<subproceso>/dominio` y `titulacion/<subproceso>/aplicacion`) en `backend/pyproject.toml` y crear `backend/tests/conftest.py` con la configuración base de pytest-django
- [X] T007 [P] Inicializar el frontend con Vite 7 + React 19 + TypeScript 5 en `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, con React Router, TanStack Query, React Hook Form, Zod y openapi-typescript (research R14)
- [X] T008 [P] Configurar ESLint con `eslint-plugin-jsx-a11y`, Vitest y Testing Library en `frontend/eslint.config.js`, `frontend/vitest.config.ts` y `frontend/tests/setup.ts`; añadir los scripts `lint`, `typecheck` (`tsc --noEmit`), `test` y `generar-tipos` en `frontend/package.json` (research R13, R17)
- [X] T009 Crear `docker/backend.Dockerfile` (imagen única para backend, programador y mock-servicios; incluye el paquete cliente de PostgreSQL con `pg_dump` y `pg_restore`, research R16), `docker/frontend.Dockerfile` (compila los estáticos) y `docker/proxy/` con la configuración del proxy inverso que sirve `/` y `/api/` bajo el mismo origen y reenvía `Cookie`, `Set-Cookie`, `X-CSRFToken`, `Origin` y `Referer` sin modificarlas (research R3, R16). **Escalamiento horizontal** (research R19):
  - **Proxy**: un bloque `upstream` con `zone`, `server backend:8000 resolve`, `resolver 127.0.0.11 valid=10s`, detección pasiva (`max_fails`, `fail_timeout`) y reintentos conservadores (`proxy_next_upstream error timeout http_502 http_503`, `proxy_next_upstream_tries 2`, sin `non_idempotent`). El formato de registro `sin_ip` puede incluir `$upstream_addr`, que es la dirección interna de la réplica, nunca la del cliente.
  - **Gunicorn**: se configura con `backend/config/gunicorn.conf.py`, que lee de variables de entorno `GUNICORN_WORKERS` (3 por defecto), `GUNICORN_TIMEOUT` y `GUNICORN_GRACEFUL_TIMEOUT`. El `CMD` de la imagen solo inicia Gunicorn y nunca ejecuta migraciones
- [X] T010 Crear `docker-compose.yml` con los servicios disponibles en Setup (proxy en el puerto 8080, frontend, backend, postgres 17, redis 7), volúmenes persistentes para PostgreSQL y documentos (el volumen de documentos se monta en `backend`), el servicio `restaurador` de un solo uso (misma imagen, perfil de Compose `restauracion` para que `docker compose up` no lo inicie, volumen de documentos con lectura y escritura, credencial de mantenimiento de la base por variable de entorno; research R16) y healthchecks (quickstart). `mock-servicios` lo agrega T050 y `programador` lo agrega T166, cuando existe su implementación. **Escalamiento horizontal** (research R19):
  - **`backend`**: sin puertos publicados ni `container_name`, con `deploy.replicas: ${BACKEND_REPLICAS:-1}` (o `--scale backend=N`) y `stop_grace_period`.
  - **`proxy`**: depende de `backend` en estado `healthy`.
  - **`postgres`**: arranca con `-c max_connections=${POSTGRES_MAX_CONNECTIONS:-100}`.
  - **Migraciones**: ningún servicio las ejecuta al arrancar.
  - **`.env.example`**: se agregan `BACKEND_REPLICAS`, `GUNICORN_WORKERS`, `GUNICORN_TIMEOUT`, `GUNICORN_GRACEFUL_TIMEOUT`, `MOCK_SERVICIOS_WORKERS` (2 por defecto, que usa T050), `DB_CONN_MAX_AGE`, `DB_LOCK_TIMEOUT` y `POSTGRES_MAX_CONNECTIONS`, con la fórmula del presupuesto de conexiones de research R19 en un comentario.
  - **Healthcheck de `backend`**: sigue siendo TCP hasta que T173 lo cambie a `/api/v1/salud`
- [X] T011 [P] Crear `.env.example` con todas las variables de T005, `STORAGE_BACKEND=local`, la clave de los usuarios de demostración, la credencial de mantenimiento de la base que usa `restaurar` (research R16) y las variables de respaldo `RESPALDO_FRECUENCIA` y `RESPALDO_RETENCION` comentadas como **valores provisionales pendientes de validación** (Constitución 1.1.0, pendiente 3)
- [ ] T012 Crear `.github/workflows/ci.yml` que en cada pull request ejecute, con servicios PostgreSQL y Redis: `ruff check`, `mypy`, `pytest --cov` (informa la cobertura sin bloquear), `python manage.py makemigrations --check --dry-run`, `npm run lint`, `npm run typecheck`, `npm test -- --coverage` y la construcción de las imágenes de `docker/` (Constitución, Principio V; research R13)

**Checkpoint**: `docker compose up -d --build` levanta los cinco servicios de Setup (proxy, frontend, backend, postgres y redis) con sus healthchecks en verde, y la CI corre en verde sobre el esqueleto vacío. Con `docker compose up -d --scale backend=2`, las dos réplicas quedan `healthy` y el proxy sigue respondiendo al detener una de ellas (research R19). `mock-servicios` y `programador` todavía no se comprueban: se agregan en la fase fundacional (T050 y T166).

---

## Phase 2: Foundational (prerrequisitos bloqueantes)

**Purpose**: núcleo que todas las historias necesitan: límites de arquitectura, puertos
comunes, autenticación con rol activo, permisos, auditoría, catálogos base, núcleo de
expedientes, calendario hábil, base de integraciones y notificaciones, y el armazón del frontend.

**⚠️ CRITICAL**: ninguna historia puede empezar hasta terminar esta fase.

### Pruebas fundacionales (obligatorias, Principio V)

- [X] T013 [P] Prueba de arquitectura en `backend/tests/arquitectura/test_limites_capas.py`: recorre **a cualquier profundidad** todas las carpetas `dominio/` y `aplicacion/` bajo `backend/modulos/` (incluidas `titulacion/proyecto/`, `ejecucion/`, `sustentacion/` y `tramite_titulo/`) y falla si algún archivo importa `django` o `rest_framework`; además falla si no encuentra ninguna carpeta `dominio/`, para que la prueba no pase en vacío. Y prueba de dependencias entre módulos en `backend/tests/arquitectura/test_dependencias_modulos.py`, que analiza las importaciones y las referencias diferidas del ORM (por ejemplo, `"titulacion.Modelo"`) de todos los archivos de `backend/modulos/`: los módulos comunes (`compartido`, `identidad`, `catalogos`, `auditoria`, `notificaciones`, `integraciones`, `expedientes`, `plazos`) no dependen de `bachiller`, `titulacion` ni `mock_servicios`; `bachiller` y `titulacion` no dependen entre sí; ningún módulo importa `mock_servicios`; `demo` queda exento. La prueba falla si no encuentra los módulos esperados, para no pasar en vacío (Constitución, Principio I; research R2, "Límites entre módulos")
- [X] T014 [P] Pruebas unitarias de `CalendarioHabil` en `backend/tests/unit/plazos/test_calendario_habil.py`: excluye sábados, domingos y días no laborables; el vencimiento es el N-ésimo día hábil posterior al evento; un plazo de 15 días hábiles que cruza un feriado coincide con el cálculo manual; plazos en HORAS se calculan como horas corridas (research R6; SC-004). Verificado: fallaban antes de T039; MESES rechazado con `UNIDAD_PLAZO_NO_SOPORTADA`
- [X] T015 [P] Pruebas unitarias del mapa de permisos en `backend/tests/unit/identidad/test_permisos.py`: `registrar_recepcion_fisica` solo para MESA_PARTES; PERSONAL_ADMINISTRATIVO no puede registrar recepciones; el ámbito por facultad o escuela limita el acceso; ASESOR y JURADO solo acceden a expedientes donde están designados (FR-004, FR-026a; research R4)
- [X] T016 [P] Pruebas unitarias del filtro de auditoría en `backend/tests/unit/auditoria/test_filtro_resumen.py`: el resumen excluye contraseñas, tokens, identificadores de sesión, claves CSRF, direcciones IP, contenido de documentos, texto de observaciones y datos personales del estudiante (research R10)
- [X] T017 [P] Prueba de integración de la auditoría de solo inserción en `backend/tests/integration/auditoria/test_solo_insercion.py`: un `UPDATE` o `DELETE` sobre `RegistroAuditoria` falla por el trigger de PostgreSQL; un `INSERT` con un `usuario_id` o `expediente_id` que no existe en la base se acepta (las referencias no tienen restricción de integridad, para conservar la auditoría al restaurar); y el modelo no tiene ningún campo de dirección IP (Constitución, Principio III; research R10, R16)
- [X] T018 [P] Pruebas de integración de autenticación en `backend/tests/integration/identidad/test_sesion_rol_activo.py`: login con sesión y cookie HttpOnly; POST sin `X-CSRFToken` es rechazado; `PUT /auth/rol-activo` solo acepta un rol asignado y vigente; el cambio de rol, el login, el logout y el acceso denegado quedan auditados con el rol activo (FR-026b; research R3)
- [X] T019 [P] Prueba de integración detrás de proxy en `backend/tests/integration/identidad/test_csrf_detras_de_proxy.py`: inicio de sesión y POST con CSRF con `SECURE_PROXY_SSL_HEADER` y `CSRF_TRUSTED_ORIGINS` configurados como en el despliegue (research R16)
- [X] T020 [P] Pruebas unitarias del motor de máquinas de estado en `backend/tests/unit/expedientes/test_maquina_estados.py`: rechaza transiciones no definidas, transiciones con un rol no autorizado y transiciones 🔒 sin `Decision` ni documento (FR-008; research R5). Y pruebas unitarias del registro de extensiones en `backend/tests/unit/expedientes/test_registro_extensiones.py`, con definiciones, manejadores y verificadores de prueba: una segunda inscripción para el mismo procedimiento, tipo de decisión o código de requisito falla; una decisión cuyo tipo necesita manejador, sin manejador inscrito, responde `MANEJADOR_NO_REGISTRADO` y no guarda nada; un campo adicional no declarado por el manejador, o enviado con un tipo sin manejador, se rechaza; el reintento sin verificador responde `VERIFICADOR_NO_REGISTRADO` y el documento no cambia; un tipo de subproceso no inscrito responde `PROCEDIMIENTO_NO_REGISTRADO`; un tipo de decisión, de trámite, de alerta o de notificación no inscrito por el procedimiento del expediente responde `TIPO_NO_REGISTRADO`, los valores genéricos del núcleo se aceptan sin inscripción y un mismo valor inscrito por dos procedimientos distintos no es un duplicado; dos efectos posteriores inscritos para la misma transición fallan al arrancar; un tipo de decisión registrado por un rol que el procedimiento no admite para ese tipo, o en un estado no admitido, se rechaza; el motor asigna a cada estado no final su etapa (completar la anterior y crear la nueva, mantener la etapa cuando dos estados la comparten, sin etapa en los estados finales), y la transición de subsanación con observaciones pendientes responde `OBSERVACIONES_PENDIENTES` (research R2, "Extensión del núcleo por procedimiento" y "Vocabulario extensible"; research R5; data-model §3, "Estados de la máquina y etapas")
- [ ] T021 [P] Pruebas unitarias del adaptador HTTP base en `backend/tests/unit/integraciones/test_cliente_http_base.py`: tiempo de espera, error 5xx y servicio no disponible se traducen al error de dominio `ServicioExternoNoDisponible`, sin propagar detalles de red al dominio (Constitución, Principio IV)
- [X] T022 [P] Prueba de contrato base en `backend/tests/contract/test_esquema_api.py`: el esquema generado por drf-spectacular es compatible con `specs/001-gestion-grados-titulos/contracts/api-sistema.yaml` para todas las rutas implementadas, incluidas las respuestas y los códigos de error 400, 403, 404 y 409 documentados en las rutas del núcleo de expedientes (research R13, R15)

### Implementación fundacional

- [X] T023 [P] Crear en `backend/modulos/compartido/dominio/errores.py` los errores de dominio comunes (`ReglaNegocioViolada`, `TransicionNoPermitida`, `RequisitoFaltante`, `AccesoDenegado`, `ServicioExternoNoDisponible`, `ExpedienteOcupado` con código `EXPEDIENTE_OCUPADO`, research R19) con un `codigo` estable para la API
- [X] T024 [P] Crear en `backend/modulos/compartido/aplicacion/puertos.py` los puertos `Reloj`, `Auditor`, `AlmacenDocumentos` (guardar, abrir, existe, generar_enlace_temporal) y `CanalNotificacion` con `typing.Protocol` (research R2, R8, R9)
- [X] T025 [P] Implementar `RelojSistema` y `RelojFijable` en `backend/modulos/compartido/infraestructura/reloj.py`. `RelojFijable` recibe la función que devuelve la fecha fijada en desarrollo, y T051 le conecta la lectura desde la base. No guarda la fecha en memoria ni en archivos, para que todas las réplicas usen la misma (research R19)
- [X] T026 [P] Implementar los adaptadores de almacenamiento `AlmacenSistemaArchivos` y `AlmacenS3` (django-storages) en `backend/modulos/compartido/infraestructura/almacen.py`, elegidos por `STORAGE_BACKEND`, que calculan SHA-256, rechazan formatos distintos de PDF/JPG/PNG y archivos de más de 10 MB (configurable), y nunca sobrescriben archivos (research R9)
- [X] T027 [P] Prueba de integración de almacenamiento en `backend/tests/integration/compartido/test_almacen.py`: guardar y abrir con el adaptador local, formato o tamaño no permitido rechazado con un mensaje que indica lo aceptado, y la configuración de `produccion.py` no usa almacenamiento efímero; además, el adaptador `AlmacenS3` se prueba con el cliente S3 simulado `botocore.stub.Stubber` (sin MinIO): guardado correcto, enlace temporal de 60 s, error de acceso denegado, error 5xx y servicio no disponible, que se traducen a errores de dominio sin perder el expediente (research R9, R16)
- [X] T028 Crear el manejador de excepciones de DRF en `backend/modulos/compartido/api/excepciones.py` que traduce los errores de dominio a los formatos `Problema` (401, 403, 404, 409) y `ProblemaValidacion` (400) de `contracts/api-sistema.yaml`; `ExpedienteOcupado` se traduce a 409 con código `EXPEDIENTE_OCUPADO`
- [X] T029 [P] Crear los modelos `Facultad`, `EscuelaProfesional` (con `permite_tesis_grupal`), `TipoRequisito`, `ParametroPlazo` y `DiaNoLaborable` en `backend/modulos/catalogos/infraestructura/modelos.py` con su migración (data-model §2)
- [X] T030 Implementar los servicios de lectura de catálogos con caché de Redis (TTL 1 h) e invalidación explícita al modificar en `backend/modulos/catalogos/aplicacion/servicios.py`; si Redis no está disponible, lee de PostgreSQL (research R11; Principio VI). Realizado con puertos y adaptadores: `aplicacion/puertos.py` y `aplicacion/servicios.py` sin Django (T013); `infraestructura/lector.py` (ORM), `infraestructura/cache.py` (Redis), `infraestructura/versiones.py` (versión compartida de cada catálogo en PostgreSQL, migración `catalogos/0002`, que forma parte de la clave: evita publicar datos antiguos tras una invalidación y conserva las invalidaciones si Redis no responde o la réplica se reinicia), `infraestructura/invalidacion.py` (señales, operaciones masivas, `post_migrate`) y el comando `invalidar_cache_catalogos` para SQL directo
- [X] T031 [P] Prueba de integración de caché en `backend/tests/integration/catalogos/test_cache_catalogos.py`: solo se guardan claves de catálogos, todas con TTL; la modificación invalida la clave; el sistema responde con Redis detenido (research R11)
- [X] T032 Crear los modelos `Usuario` (DNI de 8 dígitos, correo único, activo), `AsignacionRol` (rol, facultad, escuela, vigente), `Estudiante` y `Docente` (solo `usuario` y `facultad`; la condición, la categoría y la antigüedad **no se guardan localmente**: se obtienen del servicio de personal docente, research R12) en `backend/modulos/identidad/infraestructura/modelos.py` con su migración; `AUTH_USER_MODEL` apunta a `Usuario`; sesiones en PostgreSQL (data-model §1); `SESSION_ENGINE` de base de datos declarado explícitamente en `backend/config/settings/base.py`, para que cualquier réplica reconozca la sesión y el rol activo (research R19)
- [X] T033 [P] Implementar el mapa `rol → acciones` y la evaluación de ámbito en `backend/modulos/identidad/dominio/permisos.py` (research R4)
- [X] T034 Implementar los casos de uso `IniciarSesion`, `CerrarSesion`, `ConsultarSesion` y `CambiarRolActivo` en `backend/modulos/identidad/aplicacion/casos_uso.py`, guardando una sola asignación como rol activo y auditando cada uno (research R3)
- [X] T035 Implementar las vistas `/auth/login`, `/auth/logout`, `/auth/sesion` y `/auth/rol-activo` en `backend/modulos/identidad/api/vistas.py` y la clase de permiso de DRF que valida el rol activo en cada solicitud y delega en `permisos.py` en `backend/modulos/identidad/api/permisos.py`
- [X] T036 Configurar en `backend/config/settings/base.py` y `produccion.py` las cookies (`SESSION_COOKIE_HTTPONLY`, `SameSite=Lax`, `Secure` fuera del desarrollo local), CSRF, `SECURE_PROXY_SSL_HEADER` y `CSRF_TRUSTED_ORIGINS`; nunca `SameSite=None` (Constitución, Principio III; research R16)
- [X] T037 Crear el modelo `RegistroAuditoria` (fecha_hora, `usuario_id`, rol_activo, accion, entidad, entidad_id, `expediente_id`, resumen JSON; **sin campo IP**; `usuario_id` y `expediente_id` sin restricción de integridad referencial en la base, research R10) en `backend/modulos/auditoria/infraestructura/modelos.py` y la migración con el trigger de PostgreSQL que impide `UPDATE` y `DELETE`, con la tabla preparada para partición por año (research R10)
- [X] T038 Implementar el adaptador `AuditorPostgres` del puerto `Auditor` y el filtro central de resumen en `backend/modulos/auditoria/infraestructura/auditor.py` y `backend/modulos/auditoria/aplicacion/filtro.py` (research R10)
- [X] T178 Proteger la auditoría con privilegios mínimos y contra `TRUNCATE` (research R10): clave primaria compuesta `(id, fecha_hora)` declarada en el modelo igual que en la base (`CompositePrimaryKey`, `managed = False`); migración `backend/modulos/auditoria/migrations/0002_proteccion_truncate_particiones.py` con el trigger contra `TRUNCATE` en la tabla y en cada partición y la función `auditoria_crear_particion_anual`; rol de PostgreSQL de la aplicación (`POSTGRES_APP_USER`, sin superusuario ni propiedad, solo `SELECT` e `INSERT` en la auditoría) creado por `backend/modulos/compartido/management/commands/preparar_rol_aplicacion.py`; servicio `migrador` (perfil `mantenimiento`) en `docker-compose.yml`, único con la clave del propietario. Las réplicas no arrancan antes del `migrador`: Gunicorn (`on_starting` en `backend/config/gunicorn.conf.py`) ejecuta `backend/modulos/compartido/infraestructura/arranque.py`, que sin migrar exige el rol de la aplicación y ninguna migración pendiente; la integración continua repite la secuencia sobre una base vacía. Pruebas en `backend/tests/integration/auditoria/test_solo_insercion.py`, `backend/tests/integration/compartido/test_preparar_rol_aplicacion.py` y `backend/tests/integration/compartido/test_arranque_replica.py`; verificado además en una instalación limpia sobre una base temporal (clave primaria, partición por defecto, triggers, privilegios, ORM, partición anual nueva y reparación de una partición sin trigger, sin privilegios adicionales). Después de T037 y T038
- [X] T039 Implementar `CalendarioHabil` (dominio puro, recibe la lista de días no laborables) en `backend/modulos/plazos/dominio/calendario.py` (research R6)
- [X] T040 Crear los modelos `Expediente` (código `BAC-AAAA-NNNNNN`/`TIT-AAAA-NNNNNN`, procedimiento BACHILLER | TITULACION_TESIS, estado, subproceso_actual, etapa_actual, parametros_congelados), `IntegranteExpediente`, `Subproceso` (tipo como texto validado contra los tipos inscritos, integrante opcional, estado, `etapa_actual`; unicidad parcial por `(expediente, tipo)` sin integrante y por `(expediente, tipo, integrante)` con integrante), `Etapa` (con FK opcional `subproceso`; sin campo "vencida"), `Documento` (con FK opcional `subproceso`), `Observacion`, `Decision` (`tipo` como texto validado, sin enumeración fija) y `RecepcionFisica` (con FK opcional `subproceso`; `tramite` como texto validado; campo `anio` calculado en la hora de Lima a partir de `fecha_oficial` y unicidad en la base sobre `(numero_expediente_oficial, anio)`) y `ContadorExpediente` (`procedimiento`, `anio`, `ultimo`; único por `(procedimiento, anio)`) en `backend/modulos/expedientes/infraestructura/modelos.py` con su migración. `Expediente.codigo` es único y `Decision` tiene unicidad sobre `(etapa, tipo, documento)`, que permite usar un mismo documento en decisiones de etapas o subprocesos distintos (data-model §3, "Concurrencia e integridad"; research R19). `Subproceso` pertenece al núcleo desde esta fase. Ningún campo de tipo de estos modelos lleva en la base una enumeración ni restricción con valores de bachiller o titulación (data-model §3, "Vocabulario extensible"; research R2, R18)
- [X] T041 Implementar en `backend/modulos/expedientes/dominio/maquina_estados.py` el motor genérico de máquinas de estado (estados, transiciones, rol que puede ejecutarlas, requisitos, regla de plazo, marca 🔒, estados finales, la etapa que corresponde a cada estado no final, la transición de subsanación y el máximo de rondas de observación). La regla de plazo declara su evento de inicio (fecha oficial de recepción, fecha de la transición o sin evento definido) y si una transición que vuelve a la misma etapa reinicia el plazo; el motor no elige ninguna interpretación por defecto (research R5; data-model §3, "Estados de la máquina y etapas"). Los estados son texto validado contra la máquina inscrita, sin enumeraciones de un procedimiento y en `backend/modulos/expedientes/dominio/etapa.py` la condición calculada `esta_vencida` (`vence < ahora` y estado distinto de COMPLETADA y ANULADA) (research R5; data-model §3)
- [X] T042 Implementar en `backend/modulos/expedientes/aplicacion/casos_uso.py` los casos de uso comunes: `ConsultarBandeja` (por rol activo y ámbito), `ConsultarDetalle` (etapa actual, completadas, observaciones pendientes, acciones disponibles, avisos normativos), `AdjuntarDocumento`, `DescargarDocumento` (verifica permisos y audita), `ReintentarVerificacionExterna` (genérico: delega en el verificador registrado para el tipo de requisito; si el servicio sigue sin responder, el documento queda `NO_DISPONIBLE`), `EjecutarTransicion`, `RegistrarObservacion`, `LevantarObservacion`, `ConsultarHistorial` (historial visible filtrado de la auditoría, sin datos técnicos y sin identificar a otros usuarios ante el estudiante; la auditoría técnica completa exige `CONSULTAR_AUDITORIA`; research R4), `RegistrarDecision` (valida que el procedimiento admita ese tipo para el rol activo y el estado actual, incluido el registro documental por `PERSONAL_ADMINISTRATIVO`; si el tipo solo produce una transición 🔒 la aplica el motor; si necesita lógica del procedimiento la delega en el `ManejadorDecision` inscrito, dentro de la misma transacción; sin manejador, 409 `MANEJADOR_NO_REGISTRADO`; los campos adicionales como `solicitud_cambio_id` solo se admiten si el manejador del tipo los declara), `AbrirSubproceso`, `ConcluirSubproceso` y `CongelarParametros` (FR-002–FR-008). Reglas aprobadas el 2026-12-12 (data-model §3): toda transición aplica en la misma transacción el efecto posterior inscrito para ella, que es idempotente; `AdjuntarDocumento` crea una versión nueva de un requisito y marca la anterior con `reemplazado_por`, bloqueando el expediente; la subsanación exige que no queden observaciones pendientes; `cerrado_en` solo se fija en un estado final de la máquina; los casos de uso notifican por el puerto `CanalNotificacion` (observación y decisión al estudiante; etapa asignada al responsable con persona concreta), conectado en esta fase al adaptador de consola de `backend/modulos/notificaciones/infraestructura/canales.py`, sin el modelo `Notificacion` (T048; research R8). Declarar en `backend/modulos/expedientes/aplicacion/puertos.py` los puertos `DefinicionProcedimiento` (incluidos la etapa de cada estado, el trámite de cada estado pendiente de recepción, los roles y estados admitidos por tipo de decisión y los efectos posteriores), `ManejadorDecision`, `VerificadorRequisito`, `ParticipantesExpediente` (asesores y jurados de un expediente y expedientes de un participante, para el ámbito y la bandeja; sin inscripción, vacío) y `GeneradorCodigoExpediente` (research R2, R19), e implementar en `backend/modulos/expedientes/aplicacion/registro.py` el registro donde se inscriben, con error al arrancar ante inscripciones duplicadas y las respuestas `VERIFICADOR_NO_REGISTRADO` y `PROCEDIMIENTO_NO_REGISTRADO`. El registro también guarda el vocabulario que inscribe cada procedimiento (tipos de decisión, de trámite de recepción, de alerta y de notificación) y ofrece su validación a los demás módulos comunes: un valor que no es genérico del núcleo ni está inscrito por el procedimiento del expediente responde 400 `TIPO_NO_REGISTRADO` (research R2, "Vocabulario extensible"). `expedientes` no importa ningún módulo de procedimiento. Todas las acciones sobre un expediente con subprocesos resuelven el subproceso con una única regla genérica (data-model §3, "Selección del subproceso"): con un solo subproceso abierto puede omitirse; con varios, `subproceso_id` es obligatorio (`SUBPROCESO_REQUERIDO`); debe pertenecer al expediente, y un estudiante solo actúa sobre subprocesos sin integrante o de los que es integrante. Los casos de uso que cambian estado (`EjecutarTransicion`, `RegistrarDecision`, `RegistrarObservacion`, `LevantarObservacion`, `AbrirSubproceso`, `ConcluirSubproceso`, el envío y la recepción física) obtienen el expediente y el subproceso del repositorio "para modificar" (bloqueados) y vuelven a validar el estado sobre esa lectura. Toda creación de un expediente, también la de `bachiller` y `titulacion`, obtiene su código del puerto `GeneradorCodigoExpediente` en la misma transacción. Si se supera la espera de bloqueo, la respuesta es 409 `EXPEDIENTE_OCUPADO` y no se guarda nada (data-model §3, "Concurrencia e integridad"; research R19)
- [X] T043 Implementar los repositorios del ORM que implementan los puertos de `expedientes` en `backend/modulos/expedientes/infraestructura/repositorios.py`. El repositorio ofrece "obtener para modificar" con `select_for_update()`, siempre `Expediente` antes que `Subproceso`, y fija `SET LOCAL lock_timeout` con el ajuste `DB_LOCK_TIMEOUT` de T174 (5 s por defecto), traduciendo su superación al error de dominio de `EXPEDIENTE_OCUPADO`. El adaptador de `GeneradorCodigoExpediente` usa `ContadorExpediente` (`INSERT … ON CONFLICT DO NOTHING`, luego `SELECT … FOR UPDATE` e incremento) en la transacción de creación, con el año del puerto `Reloj` (data-model §3, `ContadorExpediente`; research R19)
- [X] T044 Implementar las vistas `/expedientes`, `/expedientes/{id}`, `/expedientes/{id}/enviar`, `/expedientes/{id}/documentos`, `/documentos/{id}/archivo`, `/documentos/{id}/reintentar-verificacion`, `/expedientes/{id}/transiciones`, `/expedientes/{id}/observaciones`, `/observaciones/{id}/levantar`, `/expedientes/{id}/decisiones`, `/expedientes/{id}/historial` (historial visible) y `/expedientes/{id}/auditoria` (auditoría técnica, solo con `CONSULTAR_AUDITORIA`) en `backend/modulos/expedientes/api/vistas.py`, según `contracts/api-sistema.yaml`, con los códigos 400, 403, 404 y 409 que el contrato documenta en cada ruta y la lista de documentos recibidos y emitidos (con sus versiones) en el detalle, incluidos los campos `subproceso_id` (en documentos, enviar, transiciones, observaciones y decisiones) y `solicitud_cambio_id` (en decisiones); en las respuestas de lectura, la bandeja devuelve una fila por subproceso abierto cuando hay varios, y las etapas, alertas, recepciones, observaciones, acciones disponibles y subprocesos del detalle llevan `subproceso_id` (data-model §3, "Identificación en las respuestas de lectura")
- [X] T045 [P] Implementar los casos de uso y la vista de Mesa de Partes `/mesa-partes/pendientes` y `/mesa-partes/recepciones` en `backend/modulos/expedientes/aplicacion/recepcion.py` y `backend/modulos/expedientes/api/mesa_partes.py`: solo el rol activo MESA_PARTES registra la recepción con número oficial único por año, fecha oficial no futura y constancia; los pendientes se listan una fila por subproceso que espera recepción, con su `subproceso_id`, y la recepción se asocia al subproceso según la misma regla; el trámite (`RecepcionFisica.tramite`) no lo envía Mesa de Partes: se obtiene de la definición del procedimiento según el estado pendiente de recepción; la fecha oficial es el evento de inicio de la etapa siguiente cuando su regla de plazo lo declara así (FR-006a, FR-006b; research R5). El registro de la recepción bloquea el expediente y el subproceso según la regla de concurrencia de T042 (research R19)
- [X] T046 [P] Prueba de integración de recepción física en `backend/tests/integration/expedientes/test_recepcion_fisica.py`: solo MESA_PARTES puede registrarla; sin ella, el expediente no avanza; con una regla de plazo de prueba cuyo evento de inicio es la recepción, el plazo de la etapa siguiente se cuenta desde la fecha oficial y nunca desde la carga digital; el trámite de la recepción es el que la definición indica para el estado pendiente (FR-006a, FR-006b). Y prueba de la selección del subproceso en `backend/tests/integration/expedientes/test_seleccion_subproceso.py`, con una máquina y subprocesos de prueba: con un solo subproceso abierto, las acciones genéricas funcionan sin `subproceso_id`; con más de un subproceso abierto, documentos, enviar, transiciones, observaciones, decisiones y recepción sin `subproceso_id` responden 400 `SUBPROCESO_REQUERIDO`; un `subproceso_id` de otro expediente o, para un estudiante, de otro integrante responde 403; un documento queda asociado a su subproceso; en lectura, la bandeja y los pendientes de Mesa de Partes muestran una fila por subproceso abierto con su `subproceso_id`, y las etapas, recepciones, observaciones y acciones disponibles del detalle indican su `subproceso_id` (data-model §3)
- [X] T047 [P] Crear el catálogo de avisos normativos en `backend/modulos/expedientes/dominio/avisos_normativos.py` con los 17 aspectos pendientes de spec.md (código, texto, artículos), que el detalle del expediente muestra donde aplican; no contiene ninguna regla que los resuelva (Principio VIII)
- [ ] T048 [P] Crear el modelo `Notificacion` (destinatario, expediente, etapa, alerta, tipo como texto validado contra los valores genéricos y los inscritos en el registro de T042, mensaje, leida_en) en `backend/modulos/notificaciones/infraestructura/modelos.py`, el adaptador del puerto `CanalNotificacion` que guarda la notificación en el sistema en `backend/modulos/notificaciones/infraestructura/canales.py` (el adaptador de consola de ese archivo ya lo crea T042) y lo conecta en lugar del de consola, y las vistas `/notificaciones` y `/notificaciones/{id}/leer` en `backend/modulos/notificaciones/api/vistas.py` (research R8). La FK y la unicidad `(destinatario, alerta)` se añaden en US4
- [ ] T049 [P] Crear el cliente HTTP base de integraciones (tiempo de espera, traducción de errores a `ServicioExternoNoDisponible`, cabecera `X-Api-Key` solo para el servicio simulado) en `backend/modulos/integraciones/infraestructura/cliente_http.py` (research R12)
- [ ] T050 [P] Crear el armazón del módulo `mock_servicios` en `backend/modulos/mock_servicios/` (URLs propias, autenticación por `X-Api-Key`, datos ficticios generados) y su arranque como servicio `mock-servicios` en `docker-compose.yml` (misma imagen, Gunicorn con `GUNICORN_WORKERS=${MOCK_SERVICIOS_WORKERS:-2}`, que suma al presupuesto de conexiones de research R19), según `contracts/mock-servicios.yaml` (research R12)
- [X] T051 Crear el comando `fijar_fecha` en `backend/modulos/compartido/management/commands/fijar_fecha.py`, que solo funciona con `ENTORNO=desarrollo` y guarda la fecha en el modelo `FechaFijada` (una sola fila; data-model §6) de `backend/modulos/compartido/infraestructura/modelos.py`, con su migración. Se hace después de T025. También conecta a `RelojFijable` (T025) la lectura de esa fila en cada consulta, para que todas las réplicas y el `programador` usen la misma fecha (quickstart; research R19). T166 se hace después de esta tarea, porque ambas editan `modelos.py` de `compartido`
- [ ] T052 [P] Crear el esqueleto del comando `cargar_demo` en `backend/demo/management/commands/cargar_demo.py` y las fábricas de datos ficticios en `backend/demo/fabricas.py`: una facultad con dos escuelas (una con `permite_tesis_grupal`), una cuenta por rol (incluida una persona con MESA_PARTES y PERSONAL_ADMINISTRATIVO), feriados de ejemplo; no lee ningún archivo externo (Principio X). Cada historia lo amplía
- [ ] T166 Crear la infraestructura común de tareas periódicas en `backend/modulos/compartido/` (research R7, "Infraestructura común de tareas"): modelo `EjecucionTarea` (con `detalle` JSON) en `infraestructura/modelos.py` con su migración, bloqueo consultivo de PostgreSQL por tarea en `infraestructura/tareas.py`, el bucle del servicio `programador` en `docker/programador/bucle.sh` (ejecuta cada comando inscrito en `docker/programador/tareas.env` con su frecuencia, **uno tras otro, nunca dos a la vez**, para que el `programador` use como máximo 2 conexiones a PostgreSQL: la de Django y la de `pg_dump` en `respaldar`; sin comandos inscritos no hace nada), la definición del servicio `programador` en `docker-compose.yml` (imagen del backend, volumen de documentos en solo lectura, ejecuta el bucle; research R16) y la vista `GET /admin/tareas/{tarea}/ultima-ejecucion` en `backend/modulos/compartido/api/tareas.py` con el umbral de advertencia configurable por tarea (data-model §6). Usada por US4 (T119, T120) y por los respaldos (T162). Se hace después de T050 (ambas editan `docker-compose.yml`) de T028 y T035 (errores y permisos de la vista), y de T051 (ambas editan `modelos.py` de `compartido`). El `programador` tiene una sola réplica y no se escala (research R19)
- [ ] T167 [P] Pruebas de la infraestructura de tareas en `backend/tests/integration/compartido/test_tareas_periodicas.py`: una segunda ejecución simultánea termina `OMITIDA_EN_CURSO`; cada ejecución queda en `EjecucionTarea`; la última ejecución muestra advertencia al superar el umbral; y prueba de contrato de `/admin/tareas/{tarea}/ultima-ejecucion` en `backend/tests/contract/test_api_tareas.py`

- [ ] T053 Generar los tipos de la API desde `specs/001-gestion-grados-titulos/contracts/api-sistema.yaml` en `frontend/src/api/esquema.d.ts` y crear el cliente HTTP en `frontend/src/api/cliente.ts`, que envía la cookie de sesión y la cabecera `X-CSRFToken` leída de la cookie `csrftoken` en toda solicitud que no sea GET (research R14, R16)
- [ ] T054 Crear el armazón del frontend en `frontend/src/app/`: `rutas.tsx`, `proveedores.tsx` (TanStack Query), `sesion.tsx` (contexto de sesión y rol activo), pantalla de inicio de sesión, selector de rol activo y diseño adaptable base
- [ ] T055 [P] Crear los componentes accesibles compartidos en `frontend/src/compartido/`: campos de formulario con etiqueta y error asociado (React Hook Form + Zod), `AvisoNormativo` (muestra un aspecto pendiente), `LineaTiempoEtapas`, `TablaBandeja` y estilos con contraste AA (FR-032; Principio IX)
- [ ] T056 [P] Crear las pantallas comunes en `frontend/src/modulos/bandeja/` (bandeja por rol activo, con una fila por subproceso abierto cuando hay varios, y detalle del expediente con etapas, observaciones, documentos, avisos normativos y acciones disponibles; cada acción envía el `subproceso_id` que trae la respuesta de lectura), `frontend/src/modulos/mesa-partes/` (pendientes y registro de recepción) y `frontend/src/modulos/notificaciones/` (lista y contador de no leídas)
- [ ] T057 [P] Pruebas de componentes en `frontend/tests/compartido/formularios.test.tsx` y `frontend/tests/app/sesion.test.tsx`: los mensajes de error quedan asociados a su campo, el formulario se navega con teclado y el selector de rol cambia el rol activo

#### Escalamiento horizontal (FR-033, SC-009; research R19)

- [X] T168 [P] Pruebas de concurrencia de transiciones y decisiones en `backend/tests/integration/expedientes/test_concurrencia.py`, con dos conexiones o hilos reales contra PostgreSQL y una máquina de prueba inscrita. Dos transiciones simultáneas sobre el mismo expediente o subproceso: se aplica una y la otra responde 409 `TRANSICION_NO_PERMITIDA`, con una sola transición en la auditoría. Dos decisiones simultáneas sobre la misma etapa: una sola `Decision` guardada. Con el bloqueo retenido más allá de `DB_LOCK_TIMEOUT`, la segunda responde 409 `EXPEDIENTE_OCUPADO` y no guarda nada. Insertar directamente, sin el caso de uso, una segunda `Decision` con la misma etapa, tipo y documento, o una `RecepcionFisica` con el mismo número oficial y `anio`, falla por la restricción de la base; en cambio, un mismo documento en decisiones de dos subprocesos distintos se acepta. El bloqueo sigue el orden expediente → subproceso y dos acciones sobre subprocesos distintos del mismo expediente no se interbloquean (data-model §3, "Concurrencia e integridad")
- [X] T169 [P] Pruebas de la numeración de expedientes en `backend/tests/integration/expedientes/test_codigo_expediente.py`. N creaciones simultáneas del mismo procedimiento y año producen N códigos distintos y consecutivos. Cada procedimiento tiene su correlativo. Al cambiar el año del `Reloj`, la numeración empieza en `000001`. Una creación que se deshace no consume número. La unicidad de `Expediente.codigo` rechaza un duplicado insertado directamente (data-model §3, `ContadorExpediente`)
- [ ] T170 [P] Pruebas de las comprobaciones de salud en `backend/tests/integration/compartido/test_salud.py` y `backend/tests/contract/test_api_salud.py`. `GET /api/v1/salud` responde 200 `LISTO` sin sesión, y 503 `NO_LISTO` si PostgreSQL no responde (conexión simulada caída), sin mensajes de error. `GET /api/v1/salud/proceso` responde 200 `ACTIVO` sin consultar la base. Con Redis caído, `/salud` sigue en 200. Ninguna respuesta incluye versiones, nombres de servidor, réplica ni datos de la base. No se crean registros de auditoría. El esquema coincide con `contracts/api-sistema.yaml`
- [X] T171 [P] Pruebas de la configuración de conexiones en `backend/tests/unit/compartido/test_presupuesto_conexiones.py`:
  - `CONN_MAX_AGE`, `CONN_HEALTH_CHECKS` y `DB_LOCK_TIMEOUT` se toman de las variables de entorno, con sus valores por defecto, y `CONN_MAX_AGE` es 0 en pruebas;
  - `SESSION_ENGINE` es el de base de datos;
  - el chequeo del sistema advierte cuando no se cumple `BACKEND_REPLICAS × GUNICORN_WORKERS + MOCK_SERVICIOS_WORKERS + 2 (programador) + 5 (mantenimiento) ≤ POSTGRES_MAX_CONNECTIONS − 3 (reservadas al superusuario)`, y no advierte con los valores de `.env.example` (research R19)
- [X] T172 [P] Prueba de la fecha fijada compartida en `backend/tests/integration/compartido/test_fecha_fijada.py`: una fecha fijada con `fijar_fecha` es la que ve `RelojFijable` desde otra conexión, que simula otra réplica o el `programador`. Fuera de `ENTORNO=desarrollo`, el comando se niega y el reloj usa la hora real (research R19)
- [ ] T179 Crear por adelantado la partición anual de `RegistroAuditoria` del año siguiente con `auditoria_crear_particion_anual` como tarea periódica del `programador`, con el rol propietario (research R10). Si un año llega sin su partición, sus registros quedan en la partición por defecto y esa partición ya no puede crearse sin mover registros. Después de T166 y T178. La retención y el archivado siguen pendientes de validación institucional
- [ ] T173 Implementar las comprobaciones `GET /api/v1/salud` (consulta mínima a PostgreSQL; 200 `LISTO` o 503 `NO_LISTO`) y `GET /api/v1/salud/proceso` (200 `ACTIVO`, sin dependencias) en `backend/modulos/compartido/api/salud.py`, con sus rutas en `backend/config/urls.py`. Son públicas, sin sesión ni auditoría, y nunca devuelven detalles del servidor ni del error. Cambiar el `healthcheck` de `backend` en `docker-compose.yml` a `/api/v1/salud`, consultado con Python (`urllib.request`) dentro de la imagen, que no incluye `curl` ni `wget`; no se instala ninguna herramienta. Se hace después de T166, porque ambas editan `docker-compose.yml` (contracts/api-sistema.yaml, etiqueta Operación; research R19)
- [X] T174 Configurar las conexiones persistentes en `backend/config/settings/base.py`: `CONN_MAX_AGE` desde `DB_CONN_MAX_AGE` (60 s por defecto; 0 en `pruebas.py`), `CONN_HEALTH_CHECKS = True` y el ajuste `DB_LOCK_TIMEOUT` (5 s por defecto), que el repositorio de T043 aplica con `SET LOCAL lock_timeout` solo en las transacciones que bloquean. Agregar el chequeo del sistema de Django del presupuesto de conexiones en `backend/modulos/compartido/infraestructura/verificaciones.py`, inscrito en `backend/modulos/compartido/apps.py`. Usa `BACKEND_REPLICAS`, `GUNICORN_WORKERS`, `MOCK_SERVICIOS_WORKERS` y `POSTGRES_MAX_CONNECTIONS`, con la fórmula de research R19. Se hace después de T032 y T036, porque editan `base.py`. No se agrega PgBouncer
#### Decisiones del núcleo de expedientes (2026-12-12)

- [X] T180 [P] Añadir `REGISTRAR_DECISION` a `PERSONAL_ADMINISTRATIVO` en `backend/modulos/identidad/dominio/permisos.py` y actualizar `backend/tests/unit/identidad/test_permisos.py` (T015): Personal administrativo puede registrar decisiones dentro de su facultad y sigue sin poder registrar recepciones físicas; no cambia ningún otro permiso. Es un registro documental de la decisión de la autoridad: qué tipos puede registrar y en qué estados lo indica cada procedimiento (T042), y la auditoría guarda el rol activo (spec, supuestos; research R4). Antes de T042
- [X] T181 [P] Pruebas de integración de las reglas del núcleo aprobadas el 2026-12-12 en `backend/tests/integration/expedientes/test_reglas_nucleo.py`, con un procedimiento de prueba inscrito: el efecto posterior de una transición se ejecuta en la misma transacción, no duplica lo que ya existe y, si falla, no se guarda la transición; un requisito cargado dos veces deja dos versiones, la anterior con `reemplazado_por` y solo la nueva cuenta como cumplida, y la base rechaza dos versiones vigentes; la subsanación con observaciones pendientes responde 409 `OBSERVACIONES_PENDIENTES`; `cerrado_en` solo se fija en un estado final; Personal administrativo registra un tipo de decisión que el procedimiento le admite y recibe 403 con uno que no; ASESOR y JURADO solo ven los expedientes que indica `ParticipantesExpediente` (y ninguno sin inscripción); el historial visible del estudiante no incluye el resumen técnico, accesos denegados, descargas ni la identidad de otros usuarios, y la auditoría técnica responde 403 sin `CONSULTAR_AUDITORIA`; el detalle lista los documentos recibidos y emitidos; las notificaciones de observación y decisión se envían por el puerto (research R2, R4, R5, R8; data-model §3)
- [ ] T175 Inscribir `clearsessions` (comando nativo de Django) en `docker/programador/tareas.env` con frecuencia diaria, para eliminar las sesiones caducadas de PostgreSQL. No usa `EjecucionTarea`, porque es idempotente. Se hace después de T166 (data-model §1; research R19)

**Checkpoint**: autenticación con rol activo, permisos, auditoría, catálogos, núcleo de expedientes, Mesa de Partes y armazón del frontend funcionan; la prueba de arquitectura pasa. `docker compose up -d --build` levanta los siete servicios con sus healthchecks en verde (el de `backend` con `/api/v1/salud`); el `programador` ejecuta su ciclo con `clearsessions` como única tarea inscrita y deja constancia en sus registros, `GET /admin/tareas/{tarea}/ultima-ejecucion` responde, `python manage.py check` no advierte con los valores de `.env.example`, y T167–T172 están en verde.

---

## Phase 3: User Story 1 - Trámite del grado académico de bachiller con seguimiento (Priority: P1) 🎯 MVP

**Goal**: el egresado registra su solicitud de bachiller con los requisitos a)–i) del Art. 10, presenta el expediente físico por mesa de partes, y el trámite recorre Escuela → Comisión dictaminadora → Decanato y Facultad → Unidad CGT → Consejo Universitario, mientras el egresado ve su etapa, observaciones y acciones.

**Independent Test**: con datos ficticios, un egresado registra la solicitud y cada responsable cumple su etapa hasta "Grado conferido"; en cada paso el egresado ve la etapa correcta (quickstart V1–V4, V20, V21).

### Tests for User Story 1 (MANDATORY - Constitution Principle V)

> Obligatorias: deben estar terminadas y en verde antes de cerrar la historia e integrar sus
> cambios. El orden de escritura respecto del código queda a criterio del desarrollador (no se
> exige TDD).

- [ ] T058 [P] [US1] Pruebas unitarias de la máquina de estados de bachiller en `backend/tests/unit/bachiller/test_maquina_bachiller.py`: cada transición de data-model §5.1 con su rol; BORRADOR no pasa a PENDIENTE_RECEPCION_FISICA con un requisito obligatorio faltante; DICTAMINADO, EN_UNIDAD_CGT, EN_CONSEJO_UNIVERSITARIO y GRADO_CONFERIDO | DENEGADO solo con `Decision` 🔒; plazos de 5 d.h. (Comisión, Art. 11) y 7 d.h. (Facultad, Art. 12)
- [ ] T059 [P] [US1] Pruebas unitarias de requisitos de bachiller en `backend/tests/unit/bachiller/test_requisitos_bachiller.py`: exige a)–i) del Art. 10, incluido el idioma por certificado del INDI o acta de la escuela (Art. 9, 10 i); no bloquea por duración de estudios si aprobó el plan (Disposición Final Cuarta)
- [ ] T060 [P] [US1] Pruebas de los adaptadores de registro académico y de pagos en `backend/tests/integration/integraciones/test_adaptadores_academico_pagos.py` contra el servicio simulado: respuesta correcta, recibo inexistente, error y servicio no disponible (el documento queda en `NO_DISPONIBLE` y `POST /documentos/{id}/reintentar-verificacion` lo vuelve a verificar cuando el servicio responde; quickstart V20)
- [ ] T061 [P] [US1] Prueba de contrato de `mock_servicios` en `backend/tests/contract/test_mock_academico_pagos.py`: `/registro-academico/estudiantes/{codigo}` y `/pagos/recibos/{numero}` cumplen `contracts/mock-servicios.yaml`
- [ ] T062 [P] [US1] Prueba de integración del recorrido completo en `backend/tests/integration/bachiller/test_recorrido_bachiller.py`: crear solicitud, rechazo por requisito faltante, envío, recepción por Mesa de Partes, derivación, observación y subsanación, dictamen, elevación, acto de Facultad, conformidad y acuerdo hasta GRADO_CONFERIDO; cada transición aparece en la auditoría con usuario, rol activo y fecha (SC-001, SC-007)
- [ ] T063 [P] [US1] Prueba de contrato de `/bachiller/solicitudes` y `/documentos/{id}/reintentar-verificacion` en `backend/tests/contract/test_api_bachiller.py`
- [ ] T064 [P] [US1] Pruebas de componentes del frontend en `frontend/tests/modulos/bachiller/solicitud.test.tsx` y `frontend/tests/modulos/seguimiento/mis-tramites.test.tsx`: el formulario indica el requisito faltante en lenguaje claro y "Mis trámites" muestra la etapa actual, las completadas, las observaciones pendientes y la instrucción de acudir a mesa de partes

### Implementation for User Story 1

- [ ] T065 [P] [US1] Implementar en `backend/modulos/mock_servicios/academico.py` y `backend/modulos/mock_servicios/pagos.py` los endpoints simulados `/registro-academico/estudiantes/{codigo}` (incluido el campo `grado_bachiller` que usa US3) y `/pagos/recibos/{numero}` con datos ficticios
- [ ] T066 [P] [US1] Declarar los puertos `RegistroAcademico` (incluida la consulta del grado de bachiller, que reutiliza US3) y `Pagos` en `backend/modulos/integraciones/aplicacion/puertos.py` e implementar sus adaptadores HTTP en `backend/modulos/integraciones/infraestructura/academico.py` y `backend/modulos/integraciones/infraestructura/pagos.py`
- [ ] T067 [US1] Definir la máquina de estados de bachiller (data-model §5.1) y la regla de requisitos del Art. 9–10 en `backend/modulos/bachiller/dominio/procedimiento.py`
- [ ] T068 [US1] Implementar los casos de uso `CrearSolicitudBachiller` (completa datos desde el registro académico, congela parámetros y obtiene el código con `GeneradorCodigoExpediente` de T042), `EnviarSolicitudBachiller` (valida requisitos y deja PENDIENTE_RECEPCION_FISICA) en `backend/modulos/bachiller/aplicacion/casos_uso.py`, y registrar los verificadores externos de los requisitos de bachiller (recibo de pago, situación académica) para el reintento genérico de T042 (FR-005, FR-006, FR-009, FR-010)
- [ ] T069 [US1] Inscribir la `DefinicionProcedimiento` de bachiller (su máquina, la recepción física que lleva a EN_ESCUELA y su vocabulario: tipos de decisión `DICTAMEN_COMISION`, `ACTO_FACULTAD`, `CONFORMIDAD_UNIDAD_CGT` y `ACUERDO_CONSEJO_UNIVERSITARIO`, y trámite `SOLICITUD_BACHILLER`) y los verificadores de T068 en el registro de T042, desde `backend/modulos/bachiller/infraestructura/registro.py`, llamado por el `ready()` de `backend/modulos/bachiller/apps.py`
- [ ] T070 [US1] Implementar la vista `POST /bachiller/solicitudes` en `backend/modulos/bachiller/api/vistas.py` y registrar sus URLs en `backend/config/urls.py`
- [ ] T071 [US1] Cargar en `backend/demo/datos_bachiller.py` (invocado por `cargar_demo`) los tipos de requisito a)–i) del Art. 10 con su artículo, los parámetros `BAC_COMISION=5` y `BAC_FACULTAD=7` días hábiles, y expedientes de bachiller ficticios en distintas etapas
- [ ] T072 [P] [US1] Crear las pantallas de solicitud de bachiller en `frontend/src/modulos/bachiller/` (formulario por pasos con carga de documentos, estado de verificación externa y reintento)
- [ ] T073 [P] [US1] Crear la pantalla "Mis trámites" del estudiante en `frontend/src/modulos/seguimiento/` con la línea de tiempo de etapas, el número oficial de expediente, las observaciones pendientes y la siguiente acción (FR-003; SC-002)
- [ ] T074 [US1] Mostrar en el detalle del expediente de bachiller los avisos normativos que aplican (aspectos 1, 9 y 14 de spec.md) en `frontend/src/modulos/bachiller/DetalleBachiller.tsx`

**Checkpoint**: US1 funciona por sí sola: quickstart V1–V4 y V20 pasan.

---

## Phase 4: User Story 2 - Administración de usuarios, roles y parámetros normativos (Priority: P2)

**Goal**: el administrador gestiona usuarios, roles con ámbito y catálogos (facultades, escuelas, requisitos, plazos, días no laborables); cada usuario solo ve lo de su rol y ámbito.

**Independent Test**: el administrador crea usuarios con distintos roles y comprueba su alcance; cambia un plazo y verifica que solo los expedientes nuevos usan el valor nuevo (quickstart V5–V8).

### Tests for User Story 2 (MANDATORY - Constitution Principle V)

- [ ] T075 [P] [US2] Pruebas de integración de ámbito en `backend/tests/integration/identidad/test_ambito_acceso.py`: el Director de la Escuela A solo ve expedientes de la Escuela A; abrir uno de la Escuela B devuelve 403 y queda auditado; un estudiante no abre expedientes ajenos (US2 escenarios 1–2; SC-006)
- [ ] T076 [P] [US2] Pruebas de integración de roles separados en `backend/tests/integration/identidad/test_roles_mesa_personal.py`: Personal administrativo recibe 403 al registrar una recepción; la persona con doble rol registra una recepción y una revisión documental, y la auditoría muestra cada acción con su rol (FR-026a, FR-026b; US2 escenarios 4–5)
- [ ] T077 [P] [US2] Prueba de integración de parámetros congelados en `backend/tests/integration/catalogos/test_parametros_congelados.py`: tras cambiar `BAC_COMISION` de 5 a 6, un expediente nuevo usa 6 y los expedientes en curso conservan 5 (US2 escenario 3; research R5)
- [ ] T078 [P] [US2] Pruebas de integración de la administración en `backend/tests/integration/admin/test_admin_usuarios_catalogos.py`: solo ADMINISTRADOR accede; `AsignacionRol` exige facultad o escuela según el rol (data-model §1); crear o modificar un catálogo invalida su caché y queda auditado
- [ ] T079 [P] [US2] Prueba de contrato de `/admin/usuarios`, `/admin/usuarios/{id}/roles`, `/admin/asignaciones-rol/{id}/revocar`, `/admin/catalogos/{catalogo}`, `/admin/catalogos/{catalogo}/{id}` y `/auditoria` en `backend/tests/contract/test_api_admin.py`
- [ ] T080 [P] [US2] Pruebas de componentes en `frontend/tests/modulos/administracion/admin.test.tsx`: formularios de usuario, asignación de rol con ámbito y edición de plazo con validación clara

### Implementation for User Story 2

- [ ] T081 [US2] Implementar los casos de uso `ListarUsuarios`, `CrearUsuario`, `AsignarRol` (valida ámbito obligatorio por rol) y `RevocarRol` (marca la asignación como no vigente, sin borrarla; si era el rol activo de una sesión, la siguiente solicitud se rechaza) en `backend/modulos/identidad/aplicacion/administracion.py`, auditados
- [ ] T082 [US2] Implementar las vistas `/admin/usuarios`, `/admin/usuarios/{id}/roles` y `/admin/asignaciones-rol/{id}/revocar` en `backend/modulos/identidad/api/administracion.py`
- [ ] T083 [US2] Implementar el CRUD ligero de catálogos (facultades, escuelas, requisitos, plazos, días no laborables) con invalidación de caché y auditoría en `backend/modulos/catalogos/aplicacion/administracion.py` y las vistas `/admin/catalogos/{catalogo}` y `/admin/catalogos/{catalogo}/{id}` en `backend/modulos/catalogos/api/vistas.py` (FR-029)
- [ ] T084 [US2] Implementar la consulta general de auditoría `/auditoria` (filtros por usuario, acción y fechas; solo ADMINISTRADOR) en `backend/modulos/auditoria/api/vistas.py`
- [ ] T085 [P] [US2] Crear las pantallas de administración en `frontend/src/modulos/administracion/`: usuarios, roles con ámbito, catálogos (incluido el ajuste por escuela de requisitos y plazos, Art. 1) y consulta de auditoría
- [ ] T086 [US2] Ampliar `cargar_demo` en `backend/demo/datos_admin.py` con usuarios de dos escuelas para demostrar el ámbito y con la cuenta de administrador

**Checkpoint**: US1 y US2 funcionan por separado: quickstart V5–V8 pasan.

---

## Phase 5: User Story 3 - Proyecto de tesis: registro, asesor, jurado revisor y aprobación (Priority: P3)

**Goal**: el bachiller (solo o con un segundo integrante) inicia el procedimiento de titulación con su proyecto de tesis, propone asesor, se nomina el jurado de 03 miembros, se tramitan hasta 02 rondas de observaciones y, con dictamen favorable y acto de inscripción, el proyecto queda "Inscrito".

**Independent Test**: dos tesistas registran un proyecto conjunto, se nomina el jurado, se registran dos rondas de observaciones con su levantamiento y se aprueba el proyecto; ambos ven el mismo estado (quickstart V9–V11).

### Tests for User Story 3 (MANDATORY - Constitution Principle V)

- [ ] T087 [P] [US3] Pruebas unitarias de integrantes en `backend/tests/unit/titulacion/test_integrantes.py`: máximo 2 integrantes; 2 solo si la escuela `permite_tesis_grupal`; un tercero se rechaza (FR-011; Art. 14)
- [ ] T088 [P] [US3] Pruebas unitarias del jurado en `backend/tests/unit/titulacion/test_jurado.py`: exactamente 3 miembros vigentes, 1 presidente y 1 asesor; se sugiere como presidente al de mayor categoría y antigüedad **según la verificación del servicio de personal docente**; contratados solo con justificación; cada miembro guarda su `verificacion_docente` (Art. 16, 20; FR-013; data-model, Docente)
- [ ] T089 [P] [US3] Pruebas unitarias del perfil de asesor en `backend/tests/unit/titulacion/test_asesor.py`: `puede_ser_asesor` se evalúa sobre la respuesta del servicio de personal docente (nombrado, o contratado con ≥ 2 años), nunca sobre datos maestros locales; en otro caso, advertencia antes de admitir la propuesta; con el servicio no disponible, la verificación queda pendiente y reintentable (Art. 15 b, 32; research R12)
- [ ] T090 [P] [US3] Pruebas unitarias de rondas en `backend/tests/unit/titulacion/test_rondas_observacion.py`: una tercera ronda del jurado se rechaza con `MAXIMO_RONDAS_OBSERVACION`; el levantamiento tiene plazo de 7 d.h. (Art. 18, 19; FR-014); si tras la segunda ronda subsisten observaciones, el subproceso queda con el aviso del aspecto 4 y el sistema no decide
- [ ] T091 [P] [US3] Pruebas unitarias de la máquina PROYECTO y del estado general en `backend/tests/unit/titulacion/test_maquina_proyecto.py`: transiciones de data-model §5.2; nominación, dictamen favorable e inscripción solo con `Decision` 🔒; INSCRITO concluye PROYECTO, abre EJECUCION y lleva el expediente a EN_EJECUCION; la etapa de dictamen del jurado sobre el proyecto queda **sin `vence`**, sin alertas de plazo y con el aviso del aspecto 3 (data-model §2, "Plazos sin evento de inicio validado")
- [ ] T092 [P] [US3] Pruebas unitarias de solicitudes de cambio en `backend/tests/unit/titulacion/test_solicitud_cambio.py`: el cambio de asesor o de miembro del jurado solo se aplica al registrar la decisión `RESOLUCION_CAMBIO` con el `solicitud_cambio_id` de la solicitud PENDIENTE del mismo expediente; sin él responde `SOLICITUD_CAMBIO_REQUERIDA`, con otro tipo de decisión se rechaza, y una solicitud ya resuelta o de otro expediente no se acepta (FR-022)
- [ ] T093 [P] [US3] Pruebas unitarias del retiro de integrante en `backend/tests/unit/titulacion/test_retiro_integrante.py`: lo registra un integrante (ESTUDIANTE) o el Personal administrativo de la facultad; registrar el retiro o adjuntar la resolución de la Facultad **no modifica** los integrantes, los subprocesos, los estados ni crea o cierra expedientes; se notifica al otro integrante, al asesor y al Director de Escuela; queda auditado (spec, casos límite; Art. 23)
- [ ] T094 [P] [US3] Pruebas de los adaptadores de personal docente y originalidad en `backend/tests/integration/integraciones/test_adaptadores_docente_originalidad.py`: respuesta correcta, docente inexistente, error y servicio no disponible; con el servicio de originalidad caído, `POST /titulacion/{id}/originalidad` deja el documento `NO_DISPONIBLE` y `POST /documentos/{id}/reintentar-verificacion` lo completa cuando el servicio responde
- [ ] T095 [P] [US3] Prueba de integración de la verificación del grado de bachiller en `backend/tests/integration/titulacion/test_verificacion_bachiller.py`, usando el puerto `RegistroAcademico` de T066 contra el servicio simulado: integrante con `grado_bachiller.obtenido` → requisito cumplido y constancia guardada en `verificacion_bachiller`; sin grado → el envío del proyecto se rechaza indicando el requisito; servicio no disponible → verificación pendiente y reintentable; `titulacion` no importa nada de `bachiller` (plan, Structure Decision; research R12)
- [ ] T096 [P] [US3] Prueba de contrato de `mock_servicios` en `backend/tests/contract/test_mock_docente_originalidad.py` para `/personal/docentes/{dni}` y `/originalidad/analisis`
- [ ] T097 [P] [US3] Prueba de integración del recorrido del proyecto en `backend/tests/integration/titulacion/test_recorrido_proyecto.py`: proyecto con dos integrantes, recepción física, nominación, dos rondas con levantamiento, dictamen e inscripción; ambos integrantes consultan el mismo expediente
- [ ] T098 [P] [US3] Prueba de contrato de `/titulacion/expedientes`, `/titulacion/{id}/jurado`, `/titulacion/{id}/solicitudes-cambio`, `/titulacion/{id}/originalidad`, `/titulacion/{id}/retiros` y `/titulacion/retiros/{id}/resolucion` en `backend/tests/contract/test_api_titulacion_proyecto.py`
- [ ] T099 [P] [US3] Pruebas de componentes en `frontend/tests/modulos/titulacion/proyecto.test.tsx`: registro con segundo integrante, mensaje claro si la escuela no lo admite y formulario de nominación del jurado

### Implementation for User Story 3

- [ ] T100 [P] [US3] Implementar en `backend/modulos/mock_servicios/docentes.py` y `backend/modulos/mock_servicios/originalidad.py` los endpoints simulados `/personal/docentes/{dni}` y `/originalidad/analisis`
- [ ] T101 [P] [US3] Declarar los puertos `PersonalDocente` y `Originalidad` en `backend/modulos/integraciones/aplicacion/puertos.py` e implementar sus adaptadores HTTP en `backend/modulos/integraciones/infraestructura/docentes.py` y `backend/modulos/integraciones/infraestructura/originalidad.py`. El servicio de personal docente es la fuente de verdad de la elegibilidad (research R12)
- [ ] T102 [US3] Crear los modelos `ProyectoTesis` (con `verificacion_docente` y `verificacion_bachiller`), `Jurado`, `MiembroJurado` (con `verificacion_docente`), `SolicitudCambio` (con FK `decision`) y `RetiroIntegrante` en `backend/modulos/titulacion/infraestructura/modelos.py` con su migración; `Subproceso` no se crea aquí: es del núcleo (T040). `SolicitudCambio.decision` es única en la base (data-model §4; research R19)
- [ ] T103 [US3] Implementar en `backend/modulos/titulacion/dominio/procedimiento.py` el estado general de TITULACION_TESIS (BORRADOR → EN_PROYECTO → EN_EJECUCION → EN_SUSTENTACION → EN_TRAMITE_TITULO → CONCLUIDO; sin estado de cierre) y la regla de apertura ordenada de subprocesos, que usa `AbrirSubproceso` y `ConcluirSubproceso` de T042 (research R18). Crear `backend/modulos/titulacion/infraestructura/registro.py`, llamado por el `ready()` de `backend/modulos/titulacion/apps.py`, que inscribe la `DefinicionProcedimiento` de TITULACION_TESIS (tipos de subproceso y máquina PROYECTO de T104, con su recepción física, y el vocabulario de titulación: tipos de decisión de data-model §3, trámites `PROYECTO_TESIS`, `TESIS_CONCLUIDA`, `SOLICITUD_SUSTENTACION` y `SOLICITUD_TITULO`, alertas `INICIO_TITULO_FUERA_PLAZO` y `CADUCIDAD_TITULO_PROXIMA` y notificación `RETIRO_INTEGRANTE`); T135, T136 y T149 inscriben ahí sus máquinas
- [ ] T104 [US3] Implementar en `backend/modulos/titulacion/proyecto/dominio/` la máquina de estados PROYECTO, las reglas de integrantes, perfil de asesor (sobre la verificación recibida), composición del jurado y rondas (FR-011–FR-014). La etapa de dictamen del jurado sobre el proyecto se define **sin regla de vencimiento** hasta que se valide su evento de inicio (spec, aspecto 3); no se elige ningún evento por suposición
- [ ] T105 [US3] Implementar el caso de uso `VerificarGradoBachiller` en `backend/modulos/titulacion/proyecto/aplicacion/verificar_bachiller.py`, que consulta el puerto `RegistroAcademico` (T066, US1) por cada integrante, guarda la constancia en `ProyectoTesis.verificacion_bachiller`, se ejecuta al enviar el proyecto y se inscribe como `VerificadorRequisito` del requisito de grado en `backend/modulos/titulacion/infraestructura/registro.py` (T103) para el reintento genérico de T042 (FR-012; research R12)
- [ ] T106 [US3] Implementar los casos de uso `IniciarTitulacion` (crea el expediente, con el código de `GeneradorCodigoExpediente` de T042, y el subproceso PROYECTO en BORRADOR), `EnviarProyecto` (exige la verificación de T105 y la del asesor), `NominarJurado` (consulta el servicio de personal docente por cada miembro y registra la decisión `NOMINACION_JURADO`), `SolicitarCambio` y `ResolverCambio` (`ManejadorDecision` de `RESOLUCION_CAMBIO`, inscrito en `backend/modulos/titulacion/infraestructura/registro.py`, que declara el campo `solicitud_cambio_id`: valida la solicitud indicada por `solicitud_cambio_id`, la aplica y guarda `SolicitudCambio.decision`) en `backend/modulos/titulacion/proyecto/aplicacion/casos_uso.py`; e implementar `RegistrarOriginalidad` (proyecto o tesis) en `backend/modulos/titulacion/aplicacion/originalidad.py`, inscrito como `VerificadorRequisito` del requisito de originalidad en el mismo `registro.py`, para el reintento genérico de T042
- [ ] T107 [US3] Implementar los casos de uso `RegistrarRetiroIntegrante` y `RegistrarResolucionRetiro` en `backend/modulos/titulacion/aplicacion/retiros.py`: solo registran, notifican (tipo `RETIRO_INTEGRANTE`, inscrito en T103) y auditan; no modifican integrantes, subprocesos ni estados, y no deciden la continuidad (spec, casos límite; Art. 23; data-model, RetiroIntegrante)
- [ ] T108 [US3] Implementar las vistas `POST /titulacion/expedientes`, `GET|PUT /titulacion/{id}/jurado`, `POST /titulacion/{id}/solicitudes-cambio`, `POST /titulacion/{id}/originalidad`, `POST /titulacion/{id}/retiros` y `POST /titulacion/retiros/{id}/resolucion` en `backend/modulos/titulacion/api/vistas.py`, y el filtro `subproceso` de la bandeja
- [ ] T109 [US3] Ampliar `cargar_demo` en `backend/demo/datos_proyecto.py` con cuentas de docentes (sus condiciones, categorías y antigüedades ficticias viven en los datos del servicio simulado de personal docente, no en tablas locales), egresados con y sin grado de bachiller en el registro académico simulado, requisitos del Art. 15, el parámetro `PROY_LEVANTAMIENTO=7` y `PROY_JURADO_DICTAMEN=15` registrado **sin evento de inicio** (aspecto 3), y proyectos individuales y grupales en distintas etapas
- [ ] T110 [P] [US3] Crear las pantallas del subproceso de proyecto en `frontend/src/modulos/titulacion/proyecto/`: registro con segundo integrante y propuesta de asesor (con el resultado de las verificaciones y su reintento), nominación del jurado con la sugerencia de presidente, rondas de observaciones, solicitudes de cambio, registro de originalidad y registro del retiro de un integrante con su resolución (sin opciones que decidan la continuidad)
- [ ] T111 [US3] Mostrar en el detalle del expediente de titulación las fases (proyecto, ejecución, sustentación, trámite de título) y los avisos normativos que aplican (aspectos 2, 3, 4, 5 y 12) en `frontend/src/modulos/titulacion/DetalleTitulacion.tsx`

**Checkpoint**: US3 funciona por separado: quickstart V9–V11 pasan.

---

## Phase 6: User Story 4 - Control de plazos, alertas y notificaciones (Priority: P4)

**Goal**: el sistema calcula los vencimientos en días hábiles, avisa a los responsables antes de que venzan y marca los vencidos, **sin cambiar ningún estado** ni aplicar consecuencias.

**Independent Test**: se simula el paso del tiempo con `fijar_fecha` y se comprueba que las alertas aparecen en las fechas correctas, que repetir la tarea no duplica avisos y que los estados no cambian (quickstart V12–V14).

### Tests for User Story 4 (MANDATORY - Constitution Principle V)

- [ ] T112 [P] [US4] Pruebas unitarias de `RevisarPlazos` en `backend/tests/unit/plazos/test_revisar_plazos.py`: genera `POR_VENCER` a 2 días hábiles (configurable) y `VENCIDO` tras el vencimiento; decide qué alertas deben existir a partir de la fecha y los datos; ejecutar dos veces produce el mismo resultado (research R7)
- [ ] T113 [P] [US4] Prueba obligatoria de no cambio de estado en `backend/tests/integration/plazos/test_revisar_plazos_no_cambia_estados.py`: tras ejecutar `revisar_plazos` sobre expedientes vencidos, los estados de etapas, subprocesos y expedientes son idénticos a los de antes (FR-008, FR-025; research R7, R13)
- [ ] T114 [P] [US4] Pruebas de integración de concurrencia e idempotencia en `backend/tests/integration/plazos/test_bloqueo_y_unicidad.py`: una segunda ejecución simultánea termina con `OMITIDA_EN_CURSO` por `pg_try_advisory_lock`; las restricciones de unicidad de `AlertaPlazo (etapa, tipo)`, `(subproceso, tipo)` y `Notificacion (destinatario, alerta)` impiden duplicados aunque falle el bloqueo; un error en una etapa no deshace las demás y queda en `EjecucionTarea.error`
- [ ] T115 [P] [US4] Prueba de integración de notificaciones en `backend/tests/integration/notificaciones/test_notificaciones_eventos.py`: se notifica al llegar un expediente a una etapa, al registrar una observación y por cada alerta nueva, al responsable y, si corresponde, al estudiante; cuando la etapa es del jurado, también al Decano de la facultad, sin aplicar llamada de atención ni sanción (FR-024; Art. 27); una etapa sin `vence` (aspecto 3) no genera alertas
- [ ] T116 [P] [US4] Pruebas de componentes en `frontend/tests/modulos/bandeja/vencidos.test.tsx`: la bandeja marca "vencida" según la condición calculada y el contador de notificaciones no leídas se actualiza

### Implementation for User Story 4

- [ ] T117 [US4] Crear el modelo `AlertaPlazo` (con `tipo` como texto validado contra los valores genéricos `POR_VENCER` y `VENCIDO` y los inscritos en el registro de T042, las restricciones de unicidad y FK a `EjecucionTarea` de T166) en `backend/modulos/plazos/infraestructura/modelos.py`, y la FK `Notificacion.alerta` con la unicidad `(destinatario, alerta)` en `backend/modulos/notificaciones/infraestructura/modelos.py`, con sus migraciones (data-model §6)
- [ ] T118 [US4] Implementar el caso de uso `RevisarPlazos` en `backend/modulos/plazos/aplicacion/revisar_plazos.py`: solo lee etapas y subprocesos, registra `AlertaPlazo`, crea notificaciones con inserción que ignora conflictos (al responsable, al estudiante si corresponde y al Decano cuando la etapa es del jurado, Art. 27) y procesa cada etapa en su propia transacción; ignora las etapas sin `vence`; no llama a ninguna transición (research R7)
- [ ] T119 [US4] Implementar el comando `revisar_plazos`, que usa el bloqueo consultivo y el registro de `EjecucionTarea` de T166, en `backend/modulos/plazos/management/commands/revisar_plazos.py`, que solo construye los adaptadores e invoca el caso de uso (research R2)
- [ ] T120 [US4] Inscribir `revisar_plazos` en el bucle del servicio `programador` (T166) con frecuencia de una hora, en `docker/programador/tareas.env` (research R7)
- [ ] T121 [US4] Emitir las notificaciones de evento (etapa asignada, observación, decisión) desde los casos de uso de `backend/modulos/expedientes/aplicacion/casos_uso.py` a través del puerto `CanalNotificacion` (FR-024)
- [ ] T122 [US4] Exponer en el detalle y la bandeja la condición calculada "vencida" y las alertas registradas por subproceso, en `backend/modulos/expedientes/api/serializadores.py` y `backend/modulos/plazos/api/vistas.py`; la última ejecución de `revisar_plazos` se consulta con el endpoint de T166 (umbral de 3 horas)
- [ ] T123 [P] [US4] Mostrar en `frontend/src/modulos/bandeja/` la marca de vencido y el aviso de plazos por vencer, y en `frontend/src/modulos/administracion/` el estado de la última ejecución de `revisar_plazos`; mostrar el aviso del aspecto 8 (48 horas) donde se usan plazos en horas
- [ ] T124 [US4] Ampliar `cargar_demo` en `backend/demo/datos_plazos.py` con expedientes por vencer y vencidos y un feriado dentro de un plazo de 15 días hábiles (quickstart V12–V14)

**Checkpoint**: US4 funciona por separado: quickstart V12–V14 pasan y los estados no cambian.

---

## Phase 7: User Story 5 - Informe final de tesis, sustentación y calificación (Priority: P5)

**Goal**: el tesista presenta la tesis concluida, el mismo jurado la revisa, el Decanato programa la sustentación, se publica, el jurado califica y el sistema calcula la nota final y el resultado según los Art. 41–45.

**Independent Test**: con una tesis ficticia aprobada, se programa la sustentación, cada miembro registra su nota y el sistema muestra la nota final redondeada y su calificación cualitativa (quickstart V15–V17).

### Tests for User Story 5 (MANDATORY - Constitution Principle V)

- [ ] T125 [P] [US5] Pruebas unitarias de calificación en `backend/tests/unit/titulacion/test_calificacion.py`: `nota_final = piso(promedio + 0,5)`; 15-16-16 → 16 "Aprobado"; 16-17-17 → 17 "Aprobado con mención honrosa"; límites 10/11, 16/17 y 19/20 y promedios con fracción (Art. 42–43; SC-005)
- [ ] T126 [P] [US5] Pruebas unitarias de las máquinas EJECUCION y SUSTENTACION en `backend/tests/unit/titulacion/test_maquina_ejecucion_sustentacion.py`: transiciones de data-model §5.2; dictamen de tesis en 15 d.h.; máximo 2 rondas (Art. 26); con observaciones abre plazo de 15 d.h. (Art. 44); primer desaprobado permite nueva fecha en 3 meses
- [ ] T127 [P] [US5] Pruebas unitarias del segundo desaprobado en `backend/tests/unit/titulacion/test_segundo_desaprobado.py`: el subproceso SUSTENTACION queda en REQUIERE_NUEVO_PROYECTO, el estado general del expediente **no cambia**, **no se cierra el expediente ni se crea uno nuevo** y se muestra el aviso del aspecto 15 (Art. 45)
- [ ] T128 [P] [US5] Pruebas unitarias de advertencias de programación en `backend/tests/unit/titulacion/test_advertencias_sustentacion.py`: publicación con menos de 48 h (Art. 35) y entrega de ejemplares con menos de 7 d.h. (Art. 38) generan advertencia sin bloquear; la suspensión por inasistencia justificada reprograma en 48 h (Art. 37)
- [ ] T129 [P] [US5] Pruebas del adaptador de repositorio institucional en `backend/tests/integration/integraciones/test_adaptador_repositorio.py` y prueba de contrato de `/repositorio/tesis` en `backend/tests/contract/test_mock_repositorio.py`, incluidos error y servicio no disponible
- [ ] T130 [P] [US5] Prueba de integración del recorrido en `backend/tests/integration/titulacion/test_recorrido_sustentacion.py`: presentación de la tesis con recepción física, revisión, aprobación, programación, publicación, calificación de cada miembro, cierre por el presidente, decisión `APROBACION_SUSTENTACION` con URL del repositorio y **creación de un subproceso TRAMITE_TITULO por integrante en estado BORRADOR**, sin ninguna transición posterior: no queda enviado, recibido ni conferido
- [ ] T131 [P] [US5] Prueba de contrato de `/titulacion/{id}/sustentaciones` y `/titulacion/sustentaciones/{id}/{publicar,suspender,calificaciones,cerrar}` en `backend/tests/contract/test_api_sustentacion.py`
- [ ] T132 [P] [US5] Pruebas de componentes en `frontend/tests/modulos/titulacion/sustentacion.test.tsx`: programación con advertencias visibles y registro de nota por el miembro autenticado

### Implementation for User Story 5

- [ ] T133 [P] [US5] Implementar el endpoint simulado `/repositorio/tesis` en `backend/modulos/mock_servicios/repositorio.py`, el puerto `RepositorioInstitucional` en `backend/modulos/integraciones/aplicacion/puertos.py` y su adaptador en `backend/modulos/integraciones/infraestructura/repositorio.py`
- [ ] T134 [US5] Crear los modelos `Sustentacion` y `Calificacion` (única por miembro) en `backend/modulos/titulacion/infraestructura/modelos.py` con su migración (data-model §4)
- [ ] T135 [US5] Implementar la máquina EJECUCION y los casos de uso `PresentarTesis` y `RemitirTesisAlJurado`, y usar `RegistrarOriginalidad` (T106, `POST /titulacion/{id}/originalidad` con `trabajo=TESIS`) para la tesis, en `backend/modulos/titulacion/ejecucion/dominio/` y `backend/modulos/titulacion/ejecucion/aplicacion/casos_uso.py`, e inscribir la máquina EJECUCION en `backend/modulos/titulacion/infraestructura/registro.py` (FR-015, FR-016)
- [ ] T136 [US5] Implementar la máquina SUSTENTACION, la regla de nota final y resultado (Art. 42–43) y la regla académica del Art. 45 en `backend/modulos/titulacion/sustentacion/dominio/`, e inscribir la máquina SUSTENTACION en `backend/modulos/titulacion/infraestructura/registro.py`
- [ ] T137 [US5] Implementar los casos de uso `ProgramarSustentacion`, `PublicarSustentacion`, `SuspenderSustentacion`, `RegistrarCalificacion`, `CerrarCalificacion`, `SubsanarObservacionesSustentacion` y `ConcluirSustentacion` (registra la decisión `APROBACION_SUSTENTACION` y la URL del repositorio, y **crea solo el registro** `Subproceso` TRAMITE_TITULO en estado BORRADOR por cada integrante, con `AbrirSubproceso` de T042; no ejecuta transiciones, porque la máquina TRAMITE_TITULO se implementa en US6, y crear el subproceso no aprueba ni confiere el título; data-model §5.2) en `backend/modulos/titulacion/sustentacion/aplicacion/casos_uso.py` (FR-017–FR-020)
- [ ] T138 [US5] Implementar las vistas de sustentación en `backend/modulos/titulacion/api/sustentacion.py` según `contracts/api-sistema.yaml`
- [ ] T139 [US5] Ampliar `cargar_demo` en `backend/demo/datos_sustentacion.py` con el parámetro `TESIS_SUSTENTAR=30`, `SUST_PUBLICACION=48 HORAS` y tesis ficticias en revisión, programadas y calificadas
- [ ] T140 [P] [US5] Crear las pantallas de ejecución y sustentación en `frontend/src/modulos/titulacion/ejecucion/` y `frontend/src/modulos/titulacion/sustentacion/`: presentación de la tesis, programación con advertencias, publicación, calificación y resultado; mostrar los avisos de los aspectos 6, 8, 10, 11 y 15

**Checkpoint**: US5 funciona sobre un expediente con proyecto inscrito: quickstart V15–V17 pasan.

---

## Phase 8: User Story 6 - Trámite del título profesional (Priority: P6)

**Goal**: tras la sustentación aprobada, cada titulando presenta su expediente de título con los requisitos a)–n) del Art. 73, que recorre Decanato → Comisión dictaminadora → Facultad → Unidad CGT → Consejo Universitario, dentro del mismo expediente de titulación.

**Independent Test**: con una sustentación aprobada ficticia, el titulando inicia el trámite con los datos ya conocidos precargados y avanza hasta "Título conferido" (quickstart V18–V19).

### Tests for User Story 6 (MANDATORY - Constitution Principle V)

- [ ] T141 [P] [US6] Pruebas unitarias de la máquina TRAMITE_TITULO en `backend/tests/unit/titulacion/test_maquina_tramite_titulo.py`: transiciones de data-model §5.2; Comisión en 5 d.h. (Art. 74); dictamen, acto de Facultad, conformidad y acuerdo solo con `Decision` 🔒; el subproceso parte de BORRADOR (creado en US5) y solo el titulando lo envía; TITULO_CONFERIDO exige la decisión `ACUERDO_CONSEJO_UNIVERSITARIO` FAVORABLE; CONCLUIDO solo cuando terminan los trámites de todos los integrantes
- [ ] T142 [P] [US6] Pruebas unitarias del modelo provisional por integrante en `backend/tests/unit/titulacion/test_tramite_por_integrante.py`: en una tesis de dos integrantes existe un subproceso TRAMITE_TITULO por integrante desde la conclusión de la sustentación; los requisitos comunes (a, e, f, i, l) se precargan para ambos y los personales se piden a cada uno; el detalle muestra el aviso del aspecto 16; los documentos personales, el envío, la recepción física, las observaciones y las decisiones de cada integrante se dirigen con `subproceso_id` y quedan en su propio subproceso, y sin él la API responde `SUBPROCESO_REQUERIDO` (data-model §3)
- [ ] T143 [P] [US6] Pruebas unitarias de alertas del Art. 46 en `backend/tests/unit/plazos/test_alertas_art46.py`: `INICIO_TITULO_FUERA_PLAZO` a los 30 d.h. sin enviar y `CADUCIDAD_TITULO_PROXIMA` al acercarse a los 6 meses; solo alertan, **no dejan sin efecto lo actuado ni cambian estados**; se muestra el aviso del aspecto 7
- [ ] T144 [P] [US6] Pruebas del adaptador del registro nacional de grados en `backend/tests/integration/integraciones/test_adaptador_registro_nacional.py` y prueba de contrato de `/registro-nacional/grados` en `backend/tests/contract/test_mock_registro_nacional.py`: inscrito, no inscrito (requisito g del Art. 73 no cumplido), error y servicio no disponible
- [ ] T145 [P] [US6] Prueba de integración del recorrido en `backend/tests/integration/titulacion/test_recorrido_tramite_titulo.py`: inicio con precarga de acta, resolución y URL del repositorio; recepción física; recorrido completo hasta TITULO_CONFERIDO y estado general CONCLUIDO
- [ ] T146 [P] [US6] Prueba de contrato de `/titulacion/{id}/tramite-titulo` en `backend/tests/contract/test_api_tramite_titulo.py`
- [ ] T147 [P] [US6] Pruebas de componentes en `frontend/tests/modulos/titulacion/tramite-titulo.test.tsx`: requisitos precargados marcados como tales y requisito g) señalado como no cumplido

### Implementation for User Story 6

- [ ] T148 [P] [US6] Implementar el endpoint simulado `/registro-nacional/grados` en `backend/modulos/mock_servicios/registro_nacional.py`, el puerto `RegistroNacionalGrados` en `backend/modulos/integraciones/aplicacion/puertos.py` y su adaptador en `backend/modulos/integraciones/infraestructura/registro_nacional.py`
- [ ] T149 [US6] Implementar la máquina TRAMITE_TITULO y los requisitos a)–n) del Art. 73 (comunes y personales) en `backend/modulos/titulacion/tramite_titulo/dominio/`, e inscribir la máquina TRAMITE_TITULO en `backend/modulos/titulacion/infraestructura/registro.py`
- [ ] T150 [US6] Implementar los casos de uso `IniciarTramiteTitulo` (no crea el subproceso: toma el TRAMITE_TITULO en BORRADOR del integrante autenticado, creado en US5, y precarga los requisitos conocidos; responde 409 si la sustentación no concluyó) y `EnviarTramiteTitulo` (actúa sobre el subproceso indicado por `subproceso_id` según la regla de T042, y verifica el requisito g con el registro nacional simulado) en `backend/modulos/titulacion/tramite_titulo/aplicacion/casos_uso.py`, y la actualización del estado general a CONCLUIDO cuando todos los integrantes terminan (FR-021)
- [ ] T151 [US6] Añadir a `RevisarPlazos` en `backend/modulos/plazos/aplicacion/revisar_plazos.py` las alertas `INICIO_TITULO_FUERA_PLAZO` y `CADUCIDAD_TITULO_PROXIMA` (tipos inscritos por titulación en T103) por subproceso, con los parámetros `TIT_INICIO=30` y `TIT_CADUCIDAD=6 MESES` (Art. 46; data-model §6)
- [ ] T152 [US6] Implementar la vista `POST /titulacion/{id}/tramite-titulo` en `backend/modulos/titulacion/api/tramite_titulo.py`
- [ ] T153 [US6] Ampliar `cargar_demo` en `backend/demo/datos_tramite_titulo.py` con requisitos del Art. 73, un titulando sin inscripción en el registro nacional simulado y trámites fuera del plazo del Art. 46
- [ ] T154 [P] [US6] Crear las pantallas del trámite de título en `frontend/src/modulos/titulacion/tramite-titulo/` con requisitos precargados, requisitos personales por integrante (cada carga, envío y acción se envía con el `subproceso_id` del integrante; las bandejas de Mesa de Partes, Comisión, Facultad y Unidad CGT muestran y seleccionan el subproceso de cada integrante), alertas del Art. 46 y avisos de los aspectos 7, 9 y 16

**Checkpoint**: las seis historias funcionan; quickstart V18–V19 pasan.

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: accesibilidad, rendimiento, despliegue de demostración, respaldos y validación final.

- [ ] T155 [P] Revisión de accesibilidad WCAG 2.1 AA de las pantallas principales (contraste, navegación con teclado, etiquetas, errores asociados) y corrección de hallazgos en `frontend/src/`; registrar la revisión manual en `docs/accesibilidad/revision-wcag.md` (Constitución, Principio IX; research R17)
- [ ] T156 [P] Verificar el diseño adaptable a 375 px de ancho en todas las pantallas de US1–US6 y corregir en `frontend/src/compartido/` y los módulos (FR-032; quickstart V21)
- [ ] T157 [P] Prueba de rendimiento básica en `backend/tests/integration/rendimiento/test_bandeja_detalle.py`: consultas de bandeja y detalle sin N+1 (`select_related`/`prefetch_related`) y con índices sobre `escuela`, `estado` y `etapa_actual` (plan, Performance Goals). La medición con varias réplicas y carga concurrente está en T176
- [ ] T158 [P] Prueba de integración del filtro de auditoría sobre todos los casos de uso en `backend/tests/integration/auditoria/test_cobertura_auditoria.py`: cada operación de la lista mínima del Principio III genera su registro, ninguno contiene datos prohibidos ni IP (SC-007)
- [ ] T159 Completar `cargar_demo` en `backend/demo/management/commands/cargar_demo.py` para que cubra ambos procedimientos, todos los roles, observaciones, plazos vencidos y servicios simulados (FR-031)
- [ ] T160 Crear en `deploy/opcion-a/` la guía de despliegue de la demostración pública en una VM gratuita con el mismo `docker-compose.yml` (HTTPS con Let's Encrypt, dominio, `.env` de demostración, actualizaciones del sistema operativo) y los riesgos 1–5 de research R16; en `deploy/contingencia-opcion-b.md`, solo la nota de contingencia, sin implementación
- [ ] T161 Pruebas de integración de respaldo y restauración en `backend/tests/integration/compartido/test_respaldos.py` con el adaptador de sistema de archivos de `DestinoRespaldo`: `respaldar` genera el volcado de la base, copia los documentos nuevos y un manifiesto con el SHA-256 de todos los documentos referenciados, y registra `EjecucionTarea` (tarea `RESPALDAR`); falta un documento del manifiesto → FALLIDA; una segunda ejecución simultánea termina `OMITIDA_EN_CURSO`; **tras aplicar la retención**, el respaldo retenido más antiguo se restaura con todos sus documentos (la retención solo borra volcados, nunca documentos); `restaurar` en una base vacía deja base y documentos iguales a los respaldados; sobre una base con datos se niega sin `--confirmar-sobrescritura=<nombre de la base>` y con un nombre distinto; cada restauración queda registrada (tarea `RESTAURAR` con su `detalle`, salida del comando y registro del destino). **Conservación de la auditoría al sobrescribir** (research R16): con registros de auditoría creados después del respaldo, la restauración confirmada los conserva y los reincorpora con su mismo identificador, fecha y contenido, y la conciliación informa los registros del respaldo, los reincorporados y las referencias sin entidad; la base previa queda renombrada y no se elimina; se niega si hay otras conexiones abiertas; si el archivo de auditoría conservada no se puede escribir o comprobar, se detiene antes de tocar la base; si falla la reincorporación o la conciliación (incluido un registro del respaldo que difiere del de la base actual con el mismo identificador), la base actual queda intacta y la ejecución queda FALLIDA; ningún registro de auditoría se elimina ni se modifica en ningún caso. Los documentos se restauran de forma aditiva: no se borra ni se sobrescribe ningún archivo, y uno existente con otro SHA-256 detiene la restauración. Además, el adaptador S3 de `DestinoRespaldo` se prueba con `botocore.stub.Stubber` (sin MinIO): subida correcta, error de credenciales, error 5xx y servicio no disponible, que dejan el respaldo como FALLIDA sin datos parciales marcados como válidos (Constitución, Principios V y VII; research R16)
- [ ] T162 Implementar los respaldos (research R16): puerto `DestinoRespaldo` en `backend/modulos/compartido/aplicacion/puertos.py`; adaptadores S3 compatible (con `boto3`, ya presente por `django-storages`) y de sistema de archivos en `backend/modulos/compartido/infraestructura/respaldos.py`; comandos `respaldar` y `restaurar` en `backend/modulos/compartido/management/commands/` que usan `pg_dump`/`pg_restore`, toman un bloqueo consultivo propio y registran `EjecucionTarea`. `respaldar` copia los documentos de forma **acumulativa** (cada archivo una vez, por SHA-256), escribe el manifiesto y aplica `RESPALDO_RETENCION` **solo a los volcados de la base**, nunca a los documentos. El manifiesto incluye el resumen de la auditoría (número de registros, fecha del último y hash de sus identificadores). `restaurar` se ejecuta en el contenedor `restaurador` (T010), comprueba el manifiesto, se niega sobre una base con datos salvo con `--confirmar-sobrescritura=<nombre exacto de la base>`, restaura los documentos de forma aditiva y, al sobrescribir, sigue el procedimiento de conservación de la auditoría de research R16 (sin otras conexiones; exportar y comprobar la auditoría conservada en el destino antes de tocar la base; restaurar en una base de trabajo; reincorporar, conciliar y verificar integridad; renombrar la base previa sin eliminarla; fallo seguro). Registra cada ejecución (tarea `RESTAURAR` con su `detalle`, salida del comando y registro del destino). Inscribir `respaldar` en el bucle del servicio `programador` (T166) con la frecuencia de `RESPALDO_FRECUENCIA`; el `programador` monta el volumen de documentos en solo lectura y recibe las credenciales de la base y del bucket por variables de entorno (`RESPALDO_FRECUENCIA` y `RESPALDO_RETENCION` son **valores provisionales**, pendientes de validación; Constitución 1.1.0, pendiente 3). No se agrega ninguna herramienta nueva
- [ ] T163 Probar la restauración en un entorno limpio con el comando `restaurar` a partir de un respaldo real del bucket externo de la demostración (incluido el respaldo retenido más antiguo, después de aplicar la retención), verificar que base de datos y documentos coinciden con el manifiesto, repetir sobre una base con datos y auditoría posterior al respaldo para comprobar que la auditoría se conserva y se reincorpora, y documentar el procedimiento y el resultado en `deploy/respaldos/README.md` (Constitución, Principio VII)
- [ ] T176 Prueba de escalamiento con Docker Compose en `backend/tests/escalamiento/test_replicas.py`, con el marcador `escalamiento`, excluido de `pytest` normal mediante `addopts` en `backend/pyproject.toml`. Usa `httpx` contra el proxy y la CLI de Docker Compose. Agregar a `.github/workflows/ci.yml` un trabajo `escalamiento` que la ejecute, y la nota sobre `exec --index` en el README.
  - **Preparación**: construir, levantar `postgres` y `redis`, ejecutar `migrate` **una sola vez** con `run --rm`, `cargar_demo` y levantar los servicios con una réplica de `backend`.
  - **Primera fase, con una réplica**: iniciar sesión, cambiar el rol activo y cargar un documento de bachiller.
  - **Segunda fase**: escalar a 3 réplicas y detener la réplica 1.
  - **Qué se comprueba**:
    - la sesión y el rol activo siguen válidos en las réplicas que no atendieron el inicio de sesión, y un POST con CSRF funciona;
    - el documento se descarga con el mismo SHA-256;
    - al detener la réplica 2 mientras se envían consultas, ninguna falla mientras quede la réplica 3;
    - el registro del proxy muestra más de una dirección interna de réplica;
    - ninguna réplica ejecutó migraciones al arrancar (sus registros no las muestran y `showmigrations` no tiene pendientes);
    - `revisar_plazos` ejecutado a la vez en dos réplicas (`exec --index`) deja una ejecución `OMITIDA_EN_CURSO` o dos sin duplicar alertas ni notificaciones;
    - las conexiones de `pg_stat_activity` con carga no superan el presupuesto;
    - el 95 % de las consultas de bandeja y detalle con carga concurrente responde en menos de 1 s, como referencia; se registran la CPU y la memoria de cada réplica (`docker stats`).
  - **Dependencias**: necesita US1 (documentos de bachiller), US4 (`revisar_plazos`), T173 y T174 (FR-033, SC-009; research R19; quickstart V22).
- [ ] T177 Documentar el escalamiento horizontal en `deploy/escalamiento/README.md` (research R19):
  - cómo escalar con `--scale` o `BACKEND_REPLICAS`;
  - el presupuesto de conexiones con un ejemplo;
  - las migraciones como paso aparte;
  - el `programador` de una sola réplica;
  - las limitaciones de una sola VM (CPU, memoria, conexiones a PostgreSQL y puntos únicos de fallo), con los valores medidos en T176;
  - la obligación de `STORAGE_BACKEND=s3` con más de un servidor;
  - la evolución posible hacia Kubernetes o Docker Swarm, con la tabla de correspondencias. Se presenta como alternativa documentada, no adoptada, que requeriría enmendar la Constitución.
- [ ] T164 [P] Documentar en `README.md` de la raíz la puesta en marcha, las pruebas, los usuarios de demostración, los valores provisionales y los aspectos pendientes de validación, con enlaces a `specs/001-gestion-grados-titulos/`
- [ ] T165 Ejecutar la validación completa de `specs/001-gestion-grados-titulos/quickstart.md` (escenarios V1–V22 y verificación de la Constitución) y registrar el resultado en `specs/001-gestion-grados-titulos/checklists/validacion-quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sin dependencias. Su punto de control solo comprueba los servicios disponibles en Setup; `mock-servicios` (T050) y `programador` (T166) se comprueban al cerrar la fase fundacional.
- **Foundational (Phase 2)**: depende de Setup; **bloquea todas las historias**.
- **US1, US2, US4 (Phases 3, 4 y 6)**: dependen solo de Foundational; pueden hacerse en paralelo o en orden de prioridad.
- **US3 (Phase 5)**: depende de Foundational y de **T065–T066 (US1)**: el servicio simulado y el puerto `RegistroAcademico`, con los que verifica el grado de bachiller (T095, T105).
- **US5 (Phase 7)**: depende de US3 (necesita el expediente de titulación, el jurado y el proyecto inscrito).
- **US6 (Phase 8)**: depende de US5, que crea el subproceso TRAMITE_TITULO en BORRADOR al concluir la sustentación, y, para las alertas del Art. 46 (T151), de US4.
- **Polish (Phase 9)**: depende de las historias que se quieran entregar.

### User Story Dependencies

- **US1 (P1)**: tras Foundational. Independiente.
- **US2 (P2)**: tras Foundational. Independiente; sus pruebas de ámbito usan expedientes creados con fábricas.
- **US3 (P3)**: tras Foundational y T065–T066 (US1). No depende del módulo `bachiller` ni de sus expedientes: reutiliza solo el puerto `RegistroAcademico` y su servicio simulado, que son la fuente de verdad del grado (plan, Structure Decision; research R12). El resto de US1 no es necesario.
- **US4 (P4)**: tras Foundational. Independiente; usa etapas creadas con fábricas.
- **US5 (P5)**: tras US3. Crea el registro del subproceso TRAMITE_TITULO en BORRADOR, sin usar su máquina de estados.
- **US6 (P6)**: tras US5; T151 tras US4. La selección por `subproceso_id` que necesita el trámite por integrante ya la aportan T040, T042, T044, T045 y T046 (Foundational).
- **US3, resolución de cambios y originalidad**: T092 y T106 usan el campo `solicitud_cambio_id`, los puertos y el registro de extensiones y el reintento genérico, definidos en T042 y T044 (Foundational); la FK `SolicitudCambio.decision` se crea en T102. `titulacion` inscribe sus máquinas, manejadores y verificadores en su `registro.py` (T103, T105, T106, T135, T136, T149).
- **Subproceso**: pertenece a `expedientes` y se crea en T040 (Foundational); T046 lo prueba con subprocesos de prueba, y T102, T103 y T137 lo usan sin crearlo.
- **Tareas periódicas**: T166 (Foundational) aporta `EjecucionTarea`, el bloqueo, el bucle del `programador` y la última ejecución; US4 (T117–T120) y los respaldos (T162) solo se inscriben en ella. Los respaldos **no dependen de US4**.
- **Núcleo de expedientes, decisiones del 2026-12-12**: T180 va antes de T042, que valida el registro de decisiones por rol. T181 va después de T042, T043 y T044. T048 (fase de integraciones) usa el adaptador de consola que crea T042 y conecta el adaptador con el modelo `Notificacion`.
- **Phase 9**: T162 exige T010 (servicio `restaurador`), T037 (auditoría sin restricción de integridad) y T166; T163 exige T162; T161 debe estar en verde antes de cerrar T162; desplegar la demostración (T160) exige T161, T162 y T163.
- **Escalamiento horizontal** (research R19):
  - **Setup**: T009 y T010 preparan el proxy con `upstream`, Gunicorn configurable y las réplicas en Compose.
  - **Foundational**: T025, T032, T040, T042, T043, T045 y T051 incorporan las reglas sin estado y de concurrencia. T168–T172 son sus pruebas. Orden de las tareas nuevas:
    - T173 va después de T166 (ambas editan `docker-compose.yml`);
    - T174, después de T032 y T036 (editan `base.py`) y antes de T043, que usa su ajuste `DB_LOCK_TIMEOUT`;
    - T175, después de T166;
    - T166, después de T051 (ambas editan `modelos.py` de `compartido`);
    - T051, después de T025, porque conecta la lectura de `FechaFijada` a `RelojFijable`;
    - T032, después de T029, porque `AsignacionRol`, `Estudiante` y `Docente` tienen FK a `Facultad` y `EscuelaProfesional`.
  - **Phase 9**: T176 exige US1, US4, T173 y T174. T177 usa las mediciones de T176.

### Within Each User Story

- Pruebas obligatorias terminadas y en verde antes de cerrar la historia e integrar sus cambios; no se exige escribirlas antes del código (no TDD).
- Servicios simulados y adaptadores → dominio → casos de uso → vistas → frontend → datos de demostración.
- Cada historia se cierra en su checkpoint antes de pasar a la siguiente prioridad.

### Parallel Opportunities

- Setup: T006, T007, T008 y T011 en paralelo.
- Foundational: todas las pruebas T013–T022 y T167–T172 en paralelo (T181 después de T044); T180 en paralelo con T040 y T041; T023–T027, T029, T033, T047–T050 y T052 en paralelo; T051 después de T025; T032 después de T029; T166 después de T028, T035, T050 y T051; T173 y T175 después de T166; T174 después de T032 y T036, y antes de T043; T178 después de T037 y T038; T179 después de T166 y T178.
- Con Foundational terminado, US1, US2 y US4 pueden avanzar en paralelo; US3 también, en cuanto estén T065–T066.
- Dentro de cada historia, todas las tareas de prueba [P] y los simulados/adaptadores [P] en paralelo.

---

## Parallel Example: User Story 1

```bash
# Pruebas de US1 en paralelo:
Task: "T058 Pruebas unitarias de la máquina de bachiller en backend/tests/unit/bachiller/test_maquina_bachiller.py"
Task: "T059 Pruebas unitarias de requisitos en backend/tests/unit/bachiller/test_requisitos_bachiller.py"
Task: "T060 Pruebas de adaptadores académico y pagos en backend/tests/integration/integraciones/test_adaptadores_academico_pagos.py"
Task: "T061 Prueba de contrato del simulado en backend/tests/contract/test_mock_academico_pagos.py"

# Simulados, adaptadores y pantallas de US1 en paralelo:
Task: "T065 Endpoints simulados en backend/modulos/mock_servicios/academico.py y pagos.py"
Task: "T066 Puertos y adaptadores en backend/modulos/integraciones/"
Task: "T072 Pantallas de solicitud en frontend/src/modulos/bachiller/"
Task: "T073 Mis trámites en frontend/src/modulos/seguimiento/"
```

## Parallel Example: User Story 3

```bash
Task: "T087 Pruebas de integrantes en backend/tests/unit/titulacion/test_integrantes.py"
Task: "T088 Pruebas del jurado en backend/tests/unit/titulacion/test_jurado.py"
Task: "T090 Pruebas de rondas en backend/tests/unit/titulacion/test_rondas_observacion.py"
Task: "T100 Simulados de docentes y originalidad en backend/modulos/mock_servicios/"
Task: "T101 Adaptadores de docentes y originalidad en backend/modulos/integraciones/infraestructura/"
```

## Parallel Example: User Story 4

```bash
Task: "T112 Pruebas de RevisarPlazos en backend/tests/unit/plazos/test_revisar_plazos.py"
Task: "T113 Prueba de no cambio de estado en backend/tests/integration/plazos/test_revisar_plazos_no_cambia_estados.py"
Task: "T114 Pruebas de bloqueo y unicidad en backend/tests/integration/plazos/test_bloqueo_y_unicidad.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1 (Setup).
2. Completar Phase 2 (Foundational): bloquea todo lo demás.
3. Completar Phase 3 (US1, bachiller).
4. **Detenerse y validar**: quickstart V1–V4 y V20; CI en verde.
5. Desplegar la demostración si conviene (requiere T160–T163 para respaldos y restauración probada; la infraestructura de tareas ya está en la fase fundacional, T166). La prueba de escalamiento con varias réplicas (T176) se ejecuta cuando US1 y US4 estén listas.

### Incremental Delivery

1. Setup + Foundational → base lista.
2. US1 → validar → demostración (MVP).
3. US2 → validar (ámbito y parámetros).
4. US3 → validar (proyecto de tesis).
5. US4 → validar (plazos y alertas sin cambio de estado).
6. US5 → validar (sustentación y calificación).
7. US6 → validar (trámite de título) → Polish.

### Un solo desarrollador

El plan supone un único desarrollador (plan, Constraints): se recomienda el orden de prioridad
P1 → P6, cerrando cada checkpoint con la CI en verde antes de pasar a la siguiente historia.

---

## Notes

- [P] = archivos distintos, sin dependencias pendientes.
- [Story] vincula cada tarea con su historia para la trazabilidad.
- Las pruebas son obligatorias (Principio V) y deben estar terminadas antes de cerrar cada historia e integrar; no se exige TDD. La cobertura se informa frente a los objetivos de R13 sin bloquear.
- Ninguna tarea resuelve los 17 aspectos normativos pendientes ni los pendientes de la Constitución; solo los muestran como avisos o los dejan configurables como valores provisionales.
- Evitar tareas vagas, conflictos en el mismo archivo y dependencias entre historias que rompan su independencia.
