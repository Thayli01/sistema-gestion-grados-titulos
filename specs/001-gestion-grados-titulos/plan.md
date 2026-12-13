# Implementation Plan: Sistema Web Integrado de Gestión y Seguimiento de Grados Académicos y Títulos Profesionales de la UNSCH

**Branch**: `001-gestion-grados-titulos` | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-gestion-grados-titulos/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command. See `.specify/templates/plan-template.md` for the execution workflow.

## Summary

El sistema centraliza los expedientes de los dos procedimientos institucionales de la UNSCH:
grado académico de bachiller y título profesional mediante tesis. En el segundo, el proyecto de
tesis, la revisión, la ejecución, el informe final, la sustentación y el trámite final de
titulación son etapas o subprocesos del mismo procedimiento (research R18). El sistema modela
las etapas, responsables, requisitos y plazos del Reglamento General de Grados
y Títulos (RCU N° 3403-2024-UNSCH-CU) y permite que cada estudiante siga su trámite. La
presentación es híbrida: copia digital en el sistema y expediente físico registrado por Mesa de
Partes, desde cuya recepción corren los plazos.

Enfoque técnico: monolito modular en Django REST Framework con capas hexagonales por módulo
(dominio en Python puro, casos de uso con puertos, adaptadores de ORM y HTTP), frontend React +
Vite + TypeScript, PostgreSQL como fuente de verdad, Redis solo como caché de catálogos, seis
servicios externos simulados detrás de adaptadores (integrar uno real exige un adaptador propio,
no solo otra URL), documentos detrás de un puerto de almacenamiento (volumen local o servicio
compatible con S3), todo ejecutable con Docker Compose y verificado en GitHub Actions. La
demostración pública se despliega en una VM gratuita con el mismo Docker Compose (opción A,
seleccionada); los servicios gestionados con planes gratuitos quedan solo como alternativa de
contingencia (opción B). Ninguna de las dos tiene garantía de permanencia ni SLA (research R16).
La tarea periódica de plazos solo calcula vencimientos, registra alertas y notifica: nunca cambia
estados (research R7). El backend escala horizontalmente como varias réplicas idénticas del
mismo monolito detrás de Nginx, sin estado propio en cada réplica; se demuestra en un solo
servidor con Docker Compose y el paso a varios servidores u orquestadores solo se documenta
(research R19). Las decisiones están en [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (backend); TypeScript 5.x sobre Node.js 24 LTS (frontend)

**Primary Dependencies**: Django 5.2 LTS, Django REST Framework 3.16, drf-spectacular; React 19,
Vite 7, React Router, TanStack Query, React Hook Form + Zod (research R1, R14, R15)

**Storage**: PostgreSQL 17 (datos y sesiones); documentos detrás del puerto `AlmacenDocumentos`
con dos adaptadores: volumen de Docker (local y opción A, el que se usa) o bucket privado
compatible con S3 vía `django-storages` (si se activa la opción B, y **obligatorio** si el backend se despliega en más de un servidor, research R19), siempre persistente y con respaldo externo (research R9); Redis 7
solo como caché de catálogos con TTL (research R11)

**Testing**: pytest + pytest-django (unitarias, integración, contrato, arquitectura); Vitest +
Testing Library; ruff, mypy, ESLint (con jsx-a11y), tsc (research R13, R17)

**Target Platform**: contenedores Linux con Docker Compose; navegadores actuales de computadora y
teléfono. Demostración pública: opción A, VM gratuita con Docker Compose (seleccionada; riesgos aceptados:
disponibilidad regional, posible solicitud de tarjeta, recuperación de instancias inactivas, sin
SLA); opción B, servicios gestionados gratuitos, solo como contingencia. Entorno de producción institucional: no
definido (research R16)

**Project Type**: aplicación web (frontend SPA + API REST), monolito modular

**Performance Goals**: el 95 % de las consultas de bandeja y detalle responden en menos de 1 s con
200 usuarios concurrentes; carga de archivos de 10 MB en menos de 10 s en red institucional

**Escalamiento horizontal** (FR-033, SC-009; research R19): varias réplicas del backend en un solo servidor con
`docker compose up --scale backend=N`, repartidas por Nginx (`upstream` con `resolve`);
sesiones, rol activo, bloqueos de tareas y fecha fijada en PostgreSQL; documentos en el volumen
compartido (con más de un servidor, `STORAGE_BACKEND=s3` es obligatorio); bloqueo de fila en
transiciones y decisiones; numeración de expedientes con tabla contador; conexiones
persistentes con presupuesto verificado, sin PgBouncer; migraciones como paso aparte;
`programador` con una sola réplica; comprobaciones `/salud` y `/salud/proceso`. Kubernetes y
Docker Swarm solo se documentan como evolución, sin adoptarse

**Constraints**: un solo desarrollador; solo datos ficticios; integraciones externas solo
simuladas; el sistema no toma decisiones de autoridades (FR-008); plazos en días hábiles con
feriados configurables; el dominio no importa Django; cookie de sesión siempre de primera parte
(mismo origen o mismo sitio, nunca `SameSite=None`); los planes gratuitos pueden cambiar o
desaparecer y no ofrecen disponibilidad garantizada; en una sola VM, las réplicas comparten CPU,
memoria y el límite de conexiones de PostgreSQL (research R19)

**Scale/Scope**: 1 universidad, ~10 facultades, ~30 escuelas, ~3 000 trámites por año, ~200
usuarios concurrentes en picos; 2 procedimientos (bachiller; título por tesis con 4 subprocesos), 10 roles (incluye Mesa de Partes), ~35 pantallas

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Verificación en este plan | Estado |
|-----------|---------------------------|--------|
| I. Arquitectura modular | Monolito modular con módulos delimitados (estructura abajo); capas hexagonales `dominio/aplicacion/infraestructura/api`; frontend y backend separados por API REST ([contracts/api-sistema.yaml](contracts/api-sistema.yaml)); prueba automática de límites de capas y de dependencias entre módulos; los módulos comunes no dependen de `bachiller` ni de `titulacion`, que aportan sus reglas por puertos inscritos en `expedientes` (R2); el escalamiento horizontal replica el monolito completo, sin dividirlo en microservicios (R19) | ✅ |
| II. Tecnologías establecidas | React + Vite + TypeScript, Python + DRF, PostgreSQL, Redis, Docker, GitHub Actions. Las librerías de apoyo son del mismo ecosistema y están justificadas en R9 (`django-storages`) y R13–R15; el proxy inverso es Nginx y Django se ejecuta con Gunicorn, como herramientas de despliegue (R16, decisión del 2026-12-12); los respaldos usan las herramientas cliente de PostgreSQL (`pg_dump`, `pg_restore`) y `boto3`, que ya llega con `django-storages` (R16); los servicios gratuitos de R16 alojan las mismas tecnologías y no las sustituyen; se rechazaron Celery, MinIO obligatorio y JWT por complejidad innecesaria (R3, R7, R9) | ✅ |
| III. Seguridad | Roles y permisos con ámbito (R4); rol activo auditado (R3); auditoría de solo inserción sin contraseñas, tokens ni contenido sensible, con retención pendiente de validación (R10); archivos solo por endpoint autorizado o URL firmada de 60 s (R9); cookies seguras, CSRF y proxy configurados (R16); secretos en `.env` no versionado | ✅ |
| IV. Integraciones por adaptadores | Seis puertos con adaptadores HTTP hacia `mock-servicios` con datos ficticios ([contracts/mock-servicios.yaml](contracts/mock-servicios.yaml)); cada integración real tendrá su propio adaptador (datos, autenticación, errores); sin acceso a bases de datos ajenas (R12) | ✅ |
| V. Calidad y pruebas | Criterios de aceptación en spec.md; unitarias de dominio, integración y contrato; pruebas obligatorias de reglas de negocio e integraciones; CI obligatoria antes de integrar a la rama principal; porcentajes de cobertura como objetivos sujetos a evaluación: 90 % en `dominio/`, 80 % global en el backend y 70 % en el frontend (R13) | ✅ |
| VI. Caché | Redis solo para catálogos, TTL de 1 h, invalidación al modificar, sin datos sensibles; el sistema funciona sin Redis; bloqueos de tareas en PostgreSQL, no en Redis (R7, R11) | ✅ |
| VII. Despliegue | Docker Compose reproducible; GitHub Actions construye y prueba; configuración por entorno en `.env`; migraciones versionadas y verificadas en CI; archivos y base de datos persistentes entre despliegues, con respaldos externos ejecutados periódicamente por el servicio `programador` mediante el comando `respaldar`, registrados en `EjecucionTarea` y con restauración probada; la copia de documentos es acumulativa y la retención solo afecta a los volcados de la base, y `restaurar` se ejecuta en un contenedor de un solo uso (`restaurador`), se niega a sobrescribir una base con datos sin confirmación explícita y, al sobrescribir, conserva y reincorpora toda la auditoría, fallando de forma segura si no puede garantizarlo (R9, R16; frecuencia y retención provisionales); demostración pública en una VM con el mismo Docker Compose (R16, opción A); tareas periódicas sin Celery, con bloqueo y registro de ejecución, que no cambian estados (R7); varias réplicas del backend con el mismo Docker Compose (`--scale`), migraciones como paso aparte y `programador` de una sola réplica; los orquestadores solo se documentan, sin cambiar este principio (R19) | ✅ |
| VIII. Trazabilidad normativa | Máquinas de estado con artículo de origen por etapa, requisito y plazo ([data-model.md](data-model.md) §5); los 17 aspectos pendientes de spec.md se muestran como avisos y no se resuelven en código | ✅ |
| IX. Usabilidad y accesibilidad | Diseño adaptable; validación con mensajes claros (R14); meta WCAG 2.1 AA (R17) | ✅ |
| X. Datos de demostración | Comando `cargar_demo` con datos generados; ningún dato real (quickstart) | ✅ |

**Resultado (antes de la fase 0)**: aprobado, sin violaciones.

**Re-evaluación (después de la fase 1)**: aprobado. El diseño no introdujo tecnologías fuera del
Principio II. Estas decisiones merecen atención, aunque no son violaciones:
- El contenedor `programador` (R7) y el contenedor `mock-servicios` (R12) reutilizan la imagen del
  backend; no son tecnologías nuevas.
- R16 adopta la opción A, que usa el mismo `docker-compose.yml` que el entorno local. La opción
  B (varios proveedores con límites de uso que pueden cambiar) queda como contingencia; no cambia
  las tecnologías del Principio II. Los respaldos externos son obligatorios.
- `revisar_plazos` (R7) solo calcula vencimientos, registra `AlertaPlazo` y notifica; no ejecuta
  transiciones, coherente con FR-008 y FR-025.
- data-model.md y contracts/api-sistema.yaml ya reflejan R18: `procedimiento` solo admite
  `BACHILLER` y `TITULACION_TESIS`, y la titulación tiene un único expediente con subprocesos.
- R2, R3, R10, R12, R13, R16 y R17 quedaron incorporadas a la Constitución en la enmienda 1.1.0
  (2026-12-11), en su parte obligatoria. Los porcentajes de cobertura (R13), la lista de servicios
  simulados (R12) y la opción de despliegue (R16) siguen definidos solo en research.md y en este
  plan. La verificación anterior se repitió contra la versión 1.1.0 y sigue aprobada.
- Correcciones aprobadas tras `/speckit-analyze` (2026-12-11): la prueba de límites recorre las
  capas a cualquier profundidad (R2); cada módulo es una aplicación de Django (R2); el grado de
  bachiller y la elegibilidad docente se verifican con los servicios de registro académico y de
  personal docente, que son su fuente de verdad (R12); el plazo del jurado sobre el proyecto no
  calcula vencimiento mientras no se valide su inicio (R5); los respaldos se ejecutan desde
  `programador` sin tecnologías nuevas (R16); no se exige TDD (R13). La verificación sigue
  aprobada.
- Decisiones del 2026-12-11 tras el tercer análisis: `Subproceso` pasa al núcleo `expedientes`
  y cada procedimiento aporta sus reglas por puertos inscritos (R2, R18); la infraestructura de
  tareas (`EjecucionTarea`, bloqueo, bucle del `programador`) pasa a `compartido` y a la fase
  fundacional (R7); la restauración usa el contenedor `restaurador` y conserva la auditoría (R16;
  Principio III). Ninguna agrega tecnologías: los perfiles son parte de Docker Compose. La
  verificación sigue aprobada.
- Tras el cuarto análisis (2026-12-11): los tipos de decisión, de trámite de recepción, de alerta
  y de notificación son vocabulario extensible que inscribe cada procedimiento; el núcleo solo
  define los valores genéricos (R2).
- Escalamiento horizontal (2026-12-12, R19): se mantiene el monolito modular y se ejecutan
  varias réplicas del backend en un solo servidor. Todo lo que usa son funciones de Nginx,
  Django, PostgreSQL y Docker Compose (`upstream` con `resolve`, `select_for_update`,
  `CONN_MAX_AGE`, chequeos del sistema, `--scale`); no se agrega PgBouncer ni un orquestador.
  Kubernetes y Docker Swarm quedan documentados como evolución posible, sin adoptarse ni
  enmendar la Constitución. La verificación sigue aprobada.

## Project Structure

### Documentation (this feature)

```text
specs/001-gestion-grados-titulos/
├── plan.md              # Este archivo
├── research.md          # Fase 0: decisiones R1–R19
├── data-model.md        # Fase 1: entidades, reglas y máquinas de estado
├── quickstart.md        # Fase 1: puesta en marcha y escenarios V1–V22
├── contracts/
│   ├── api-sistema.yaml     # API REST frontend ↔ backend (OpenAPI 3.1)
│   └── mock-servicios.yaml  # Servicios externos simulados (OpenAPI 3.1)
├── checklists/
│   └── requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks; no lo crea /speckit-plan)
```

### Source Code (repository root)

```text
backend/
├── config/                      # settings (base, desarrollo, pruebas, produccion), urls, wsgi, gunicorn.conf.py (R19)
├── modulos/
│   ├── compartido/              # puertos comunes (Reloj, Auditor, AlmacenDocumentos, DestinoRespaldo), errores de dominio
│   │                            # comprobaciones /salud y /salud/proceso, fecha fijada y presupuesto de conexiones (R19)
│   │                            # infraestructura de tareas: EjecucionTarea, bloqueo consultivo, respaldar/restaurar (R7, R16)
│   │                            # adaptadores de almacenamiento: sistema de archivos y S3 compatible (R9)
│   ├── identidad/               # usuarios, AsignacionRol, rol activo, permisos (R3, R4)
│   ├── catalogos/               # facultades, escuelas, requisitos, plazos, días no laborables (CRUD ligero + caché)
│   ├── expedientes/             # núcleo: Expediente, Subproceso, Etapa, Documento, Observacion, Decision, RecepcionFisica;
│   │                            # puertos y registro de DefinicionProcedimiento (con estados→etapas y efectos
│   │                            # posteriores), ManejadorDecision, VerificadorRequisito y ParticipantesExpediente (R2)
│   ├── bachiller/               # procedimiento 1: grado académico de bachiller
│   ├── titulacion/              # procedimiento 2: título profesional mediante tesis (R18); estado general y orden de los subprocesos
│   │   ├── proyecto/            #   subproceso: proyecto, asesor, jurado, observaciones, inscripción
│   │   ├── ejecucion/           #   subproceso: ejecución, informe final y su revisión
│   │   ├── sustentacion/        #   subproceso: programación, calificación y resultado
│   │   └── tramite_titulo/      #   subproceso: expediente final de título (Art. 73–75)
│   ├── plazos/                  # CalendarioHabil, RevisarPlazos (solo alertas y avisos), AlertaPlazo (R6, R7)
│   ├── notificaciones/          # Notificacion, puerto CanalNotificacion (R8)
│   ├── auditoria/               # RegistroAuditoria de solo inserción (R10)
│   ├── integraciones/           # puertos y adaptadores HTTP de los 6 servicios externos (R12)
│   └── mock_servicios/          # servicios simulados; se despliega como contenedor aparte
│   # cada módulo de negocio:  dominio/  aplicacion/  infraestructura/  api/
│   # cada módulo es una aplicación de Django: apps.py, models.py (importa infraestructura/modelos.py),
│   # migrations/ y management/commands/ en la raíz del módulo (R2)
├── demo/                        # comando cargar_demo y fábricas de datos ficticios
└── tests/
    ├── unit/                    # dominio y casos de uso, sin base de datos
    ├── integration/             # API + PostgreSQL + Redis
    ├── contract/                # esquema generado vs contracts/*.yaml
    ├── arquitectura/            # límites de capas y dependencias entre módulos (R2)
    └── escalamiento/            # prueba con varias réplicas en Docker Compose; fuera de la ejecución normal (R19)

frontend/
├── src/
│   ├── app/                     # rutas, proveedores, sesión y rol activo
│   ├── api/                     # cliente HTTP y tipos generados desde contracts/api-sistema.yaml
│   ├── compartido/              # componentes, formularios accesibles, estilos
│   └── modulos/
│       ├── seguimiento/         # "Mis trámites" del estudiante
│       ├── bandeja/             # bandeja por rol y detalle de expediente
│       ├── mesa-partes/
│       ├── bachiller/
│       ├── titulacion/          # fases: proyecto, ejecución, sustentación, trámite de título
│       ├── notificaciones/
│       └── administracion/
└── tests/

docker/                          # Dockerfiles y configuración del proxy inverso (upstream con varias réplicas, R19)
docker-compose.yml               # proxy, frontend, backend (BACKEND_REPLICAS réplicas), programador (una réplica), mock-servicios, postgres, redis; restaurador (perfil restauracion, solo a mano)
.env.example                     # incluye STORAGE_BACKEND, credenciales S3, orígenes confiables, réplicas, procesos de Gunicorn y conexiones (R19)
deploy/                          # guía y archivos de la opción A de R16 (VM); nota de contingencia de la opción B; procedimiento de respaldo y restauración (los comandos respaldar y restaurar están en el backend); escalamiento/ (limitaciones de una VM y evolución, R19)
.github/workflows/ci.yml         # lint, tipos, pruebas, migraciones, imágenes
docs/normativa/                  # reglamento (existente)
```

**Structure Decision**: aplicación web con `backend/` y `frontend/` separados (Principio I). El
backend es un solo proyecto Django dividido en módulos por responsabilidad del negocio, no por
tipo técnico. `expedientes` es el núcleo compartido: es dueño de `Expediente`, `Subproceso`,
`Etapa`, `Documento`, `Observacion`, `Decision` y `RecepcionFisica`, y no importa ningún módulo de
procedimiento; `bachiller` y `titulacion` le aportan sus máquinas, manejadores de decisión y
verificadores por los puertos que él declara (R2). Hay un módulo por procedimiento institucional
(R18): `bachiller` y `titulacion`. Dentro de `titulacion`, cada subproceso tiene su propia máquina
de estados, pero todos pertenecen al mismo procedimiento y comparten el expediente de titulación.
`bachiller` y `titulacion` no dependen entre sí: el requisito de tener el grado de bachiller se
verifica con el servicio externo de registro académico (simulado), a través del puerto
`RegistroAcademico` del módulo `integraciones` (R12). Ese puerto y su adaptador se construyen en
US1 y US3 los reutiliza. `catalogos` usa capas ligeras (R2).

## Complexity Tracking

No hay violaciones de la Constitución que justificar.
