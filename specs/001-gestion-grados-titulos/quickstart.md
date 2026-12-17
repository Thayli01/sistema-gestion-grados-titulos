# Quickstart: validación de extremo a extremo

**Fase**: 1 | **Fecha**: 2026-12-10 | **Plan**: [plan.md](plan.md)

Guía para comprobar que la funcionalidad cumple la especificación. No contiene código de
implementación: los comandos indicados existirán cuando se ejecuten las tareas de
`/speckit-tasks` y `/speckit-implement`. Los endpoints están en
[contracts/api-sistema.yaml](contracts/api-sistema.yaml); las entidades y estados, en
[data-model.md](data-model.md).

## Requisitos previos

- Docker Engine con Docker Compose v2.
- Git.
- Puertos libres: 8080 (aplicación), 5432 (PostgreSQL, solo desarrollo).
- Opcional, para trabajar fuera de contenedores: Python 3.12 y Node.js 24 LTS.

## Puesta en marcha

```bash
cp .env.example .env                 # completar las claves; .env no se versiona
docker compose build
docker compose up -d postgres redis
docker compose run --rm migrador     # migraciones, rol de la aplicación y particiones de auditoría del año actual y siguiente (research R10, R19)
docker compose up -d                 # proxy, frontend, backend, programador, mock-servicios, postgres, redis
docker compose run --rm --no-deps backend python manage.py cargar_demo   # datos ficticios, solo ENTORNO=desarrollo (Principio X)
```

Resultado esperado: `http://localhost:8080` muestra el inicio de sesión. `docker compose ps`
muestra los siete servicios en estado `running`/`healthy`; el healthcheck de `backend` consulta
`GET /api/v1/salud` (T173), así que una réplica sin acceso a PostgreSQL queda `unhealthy`.
`curl -s http://localhost:8080/api/v1/salud` responde `{"estado":"LISTO"}` y
`curl -s http://localhost:8080/api/v1/salud/proceso`, `{"estado":"ACTIVO"}`. Las migraciones nunca se ejecutan al
arrancar un contenedor: tras cada actualización se repite `docker compose run --rm migrador`
antes de `up`. En `.env` se completan dos claves de PostgreSQL distintas: `POSTGRES_PASSWORD`
(propietario, solo la recibe `migrador`) y `POSTGRES_APP_PASSWORD` (rol de la aplicación, con el
que se conectan las réplicas). Si se omite el paso del `migrador`, las réplicas no arrancan:
antes de crear sus procesos, Gunicorn comprueba que se conectan con el rol de la aplicación (no
superusuario ni propietario) y que no hay migraciones pendientes; si no, termina con el mensaje
"Ejecute primero: docker compose run --rm migrador" y la réplica nunca queda `healthy`.

## Usuarios de demostración

`cargar_demo` crea una cuenta por rol, todas con datos ficticios y la clave de la variable
`DEMO_CLAVE_USUARIOS` de `.env` (se valida con los validadores de clave y nunca se muestra). Solo
se ejecuta con `ENTORNO=desarrollo` y es idempotente. Incluye una persona con los roles Mesa de
Partes y Personal administrativo, para validar FR-026b. También crea una facultad con dos
escuelas (una admite tesis grupal y otra no) y días no laborables de ejemplo. Cada historia lo
amplía; los expedientes en distintas etapas, incluidos vencidos, llegan con esas historias.

| DNI | Correo | Rol |
|-----|--------|-----|
| 90000001 | administrador@demo.test | Administrador |
| 90000002 | estudiante@demo.test | Estudiante (ficha registrada a mano, sin verificar) |
| 90000003 | director@demo.test | Director de Escuela |
| 90000004 | comision@demo.test | Comisión dictaminadora |
| 90000005 | decano@demo.test | Decano |
| 90000006 | asesor@demo.test | Asesor |
| 90000007 | jurado@demo.test | Jurado |
| 90000008 | mesa.personal@demo.test | Mesa de Partes y Personal administrativo |
| 90000009 | unidad.cgt@demo.test | Unidad de Certificación, Grados y Títulos |
| 90000010–90000014 | estudiante.10@demo.test … estudiante.14@demo.test | Estudiantes con un expediente de bachiller en BORRADOR (Civil), PENDIENTE_RECEPCION_FISICA, EN_COMISION, OBSERVADO y EN_FACULTAD (Sistemas) |

**Primer administrador sin datos de demostración** (por ejemplo, en producción):

```bash
docker compose run --rm --no-deps backend python manage.py crear_administrador
```

Es interactivo: pide DNI, nombres, apellidos y correo, y la clave dos veces sin mostrarla. Se
niega si ya existe un administrador activo y queda en la auditoría. Los demás usuarios y sus roles
se crean desde "Usuarios y roles" en la aplicación.

**Recorrido del primer ciclo (navegador, `http://localhost:8080`)**: entrar como administrador;
crear un usuario y asignarle Mesa de Partes y Personal administrativo en la facultad de
demostración; entrar como ese usuario, elegir el rol, comprobar el menú y cambiar de rol desde la
cabecera; como administrador, revocar el rol activo de ese usuario y comprobar que su siguiente
acción le pide elegir otro rol; intentar revocar el propio rol de administrador (se rechaza si es
el único); cerrar sesión. Repetir con la ventana a 375 px de ancho.

## Pruebas automatizadas

Backend (la imagen incluye las herramientas de desarrollo cuando `BACKEND_DESARROLLO=true` en
`.env`):

```bash
docker compose run --rm migrador pytest               # unitarias, integración y contrato
docker compose run --rm migrador pytest tests/unit    # reglas de dominio, sin base de datos
docker compose run --rm migrador sh -c "ruff check . && mypy"
```

Las pruebas usan el servicio `migrador` porque crean su propia base de pruebas
(`test_grados_titulos`) y algunas comprueban los privilegios con roles temporales: eso exige el
rol propietario. Las réplicas del backend (`exec backend`) usan el rol de la aplicación y no
pueden crear bases. La base de desarrollo no se toca.

Frontend: el contenedor `frontend` solo contiene Nginx con los archivos compilados y no tiene
Node.js, así que `docker compose exec frontend npm ...` no funciona. Las pruebas se ejecutan en el
entorno de desarrollo, con Node.js 24 instalado:

```bash
cd frontend
npm ci                                                 # instala las dependencias de package-lock.json
npm test                                               # componentes y formularios (Vitest)
npm run lint && npm run typecheck
```

Sin Node.js en el equipo, las mismas órdenes pueden ejecutarse en un contenedor temporal con la
imagen `node:24-alpine`, la misma que usa la etapa de compilación de `docker/frontend.Dockerfile`.
El volumen anónimo `/app/node_modules` evita que el contenedor escriba en la carpeta
`frontend/node_modules` del equipo dependencias compiladas para Linux:

```bash
docker run --rm -v "$PWD/frontend:/app" -v /app/node_modules -w /app node:24-alpine sh -c "npm ci && npm test && npm run lint && npm run typecheck"
```

Resultado esperado: todas las pruebas obligatorias de research R13 pasan (reglas de negocio, casos
de uso e integraciones, incluidos sus errores). La cobertura se informa como referencia frente a
los objetivos de R13, que no bloquean mientras no se confirme su viabilidad. Las mismas
verificaciones corren en GitHub Actions en cada pull request.

## Escalamiento horizontal (research R19)

```bash
docker compose up -d --scale backend=3        # o BACKEND_REPLICAS=3 en .env
docker compose ps backend                     # tres réplicas healthy
docker compose exec --index 2 backend python manage.py check   # exec entra en la réplica 1 si no se indica --index
```

Antes de escalar se comprueba el presupuesto de conexiones de research R19:
`BACKEND_REPLICAS × GUNICORN_WORKERS + MOCK_SERVICIOS_WORKERS + 2 (programador) + 5 (mantenimiento) ≤ POSTGRES_MAX_CONNECTIONS − 3 (reservadas al superusuario)`.
`python manage.py check` muestra una advertencia si no se cumple. El `programador` y el
`restaurador` nunca se escalan.

La prueba automatizada de escalamiento (`backend/tests/escalamiento/`) no forma parte de
`pytest` normal: se ejecuta contra el Compose levantado, en su propio trabajo de CI.

## Escenarios de validación manual

Para simular el paso del tiempo, el entorno de desarrollo permite fijar la fecha del sistema:
`docker compose exec backend python manage.py fijar_fecha 2027-03-15` (solo con
`ENTORNO=desarrollo`), seguido de `python manage.py revisar_plazos`.

| # | Historia | Pasos | Resultado esperado |
|---|----------|-------|--------------------|
| V1 | US1 | Como estudiante, crear solicitud de bachiller, adjuntar requisitos y enviar sin el recibo de pago | Se rechaza y se indica el requisito faltante (Art. 10 b) |
| V2 | US1 | Completar y enviar | Estado "Pendiente de recepción física"; el estudiante ve la instrucción de acudir a mesa de partes |
| V3 | US1, FR-006a | Como Mesa de Partes, registrar recepción con número oficial, fecha y constancia | Pasa a "En Escuela"; el estudiante ve el número oficial; la etapa tiene fecha de inicio igual a la fecha oficial |
| V4 | US1 | Director deriva; Comisión observa; estudiante subsana; Comisión emite dictamen; Director eleva; Personal administrativo registra el acto de Facultad; Unidad CGT registra conformidad y acuerdo de CU | Estado final "Grado conferido"; el historial muestra cada etapa con responsable y fecha |
| V5 | US2 | Como Director de la Escuela A, abrir un expediente de la Escuela B | 403 y registro de acceso denegado en la auditoría |
| V6 | US2, FR-026a | Como usuario con solo Personal administrativo, intentar registrar una recepción física | La opción no aparece y la API responde 403 |
| V7 | US2, FR-026b | Con la persona de doble rol, registrar una recepción (rol Mesa de Partes), cambiar de rol y registrar una revisión | La auditoría muestra ambas acciones con su rol |
| V8 | US2 | Cambiar el plazo `BAC_COMISION` de 5 a 6 días y crear un expediente nuevo | El nuevo usa 6; los expedientes en curso conservan 5 |
| V9 | US3 | Registrar proyecto con segundo integrante en la escuela que admite tesis grupal; intentar en la otra | Se acepta en la primera; en la segunda se rechaza con un mensaje claro |
| V10 | US3 | Nominar jurado con 2 miembros, o sin el asesor | Se rechaza (Art. 16) |
| V11 | US3 | Jurado registra 2 rondas de observaciones e intenta una tercera | La tercera se rechaza con `MAXIMO_RONDAS_OBSERVACION` |
| V12 | US4 | Fijar la fecha 2 días hábiles antes de un vencimiento y ejecutar `revisar_plazos` dos veces | El responsable recibe una sola notificación "por vencer" |
| V13 | US4 | Fijar la fecha después del vencimiento | La etapa aparece "vencida"; el estado del expediente no cambia |
| V14 | US4, SC-004 | Calcular un plazo de 15 días hábiles que cruza un feriado de la demo | El vencimiento coincide con el cálculo manual |
| V15 | US5 | Programar sustentación con menos de 7 días hábiles de anticipación | Se programa con la advertencia del Art. 38 |
| V16 | US5, SC-005 | Registrar notas 15, 16, 16 y cerrar; repetir con 16, 17, 17 | 16 "Aprobado"; 17 "Aprobado con mención honrosa" |
| V17 | US5 | Registrar resultado desaprobado dos veces | Tras el segundo, el expediente indica "Requiere nuevo proyecto" |
| V18 | US6 | Crear solicitud de título desde una tesis aprobada | Acta, resolución y URL del repositorio aparecen precargadas |
| V19 | US6 | Usar un egresado sin inscripción en el registro nacional simulado | Se marca el requisito g) del Art. 73 como no cumplido |
| V20 | Edge case | Detener `mock-servicios` y verificar un recibo | El documento queda "verificación pendiente" y se puede reintentar; no se pierde el expediente |
| V21 | FR-032 | Repetir V1–V3 en un teléfono o con el navegador a 375 px de ancho | Todas las pantallas son usables sin desplazamiento horizontal |
| V22 | FR-033, SC-009 (R19) | Con una réplica: iniciar sesión, cambiar el rol activo y cargar un documento. Escalar a 3 y detener la réplica 1. Repetir consultas, descargar el documento, detener la réplica 2 mientras se consulta la bandeja, y ejecutar `revisar_plazos` a la vez desde dos réplicas | La sesión y el rol activo siguen válidos en réplicas que no atendieron el inicio de sesión; el documento se descarga con el mismo SHA-256; las consultas siguen respondiendo mientras quede una réplica; no hay alertas ni notificaciones duplicadas; `pg_stat_activity` no supera el presupuesto de conexiones |

## Verificación de la Constitución

- **Principio I**: `pytest tests/arquitectura` falla si `dominio/` o `aplicacion/` importan
  Django o DRF.
- **Principio VI**: `docker compose exec redis redis-cli --scan` solo muestra claves de
  catálogos, y todas tienen TTL (`redis-cli ttl <clave>` > 0).
- **Principio III**: un `UPDATE` o `DELETE` manual sobre la tabla de auditoría en PostgreSQL falla.
- **Principio X**: `cargar_demo` no lee ningún archivo externo; todos sus datos son generados.
- **Escalamiento** (Principios I y VII; R19): `curl -s http://localhost:8080/api/v1/salud` responde
  `{"estado": "LISTO"}` sin sesión y sin datos del servidor (503 `NO_LISTO` si PostgreSQL no
  responde; con Redis caído sigue en 200), y `GET /api/v1/salud/proceso` responde
  `{"estado": "ACTIVO"}` sin consultar dependencias. Con varias réplicas, `docker compose ps
  backend` las muestra todas `healthy` y el sistema sigue siendo un solo monolito (la misma
  imagen en todas).
