# API REST

- **Contrato oficial** (OpenAPI 3): [`api-sistema.yaml`](../specs/001-gestion-grados-titulos/contracts/api-sistema.yaml).
  La prueba `backend/tests/contract/test_esquema_api.py` exige que cada operación implementada
  esté en el contrato con los mismos códigos de respuesta. Al 16/12/2026 el contrato describe 45
  rutas, las mismas 45 que expone Django bajo `/api/v1/` y con los mismos métodos (comparación
  hecha contra el resolvedor de URL de Django y el esquema de drf-spectacular).
- **Tipos del frontend**: `frontend/src/api/esquema.d.ts`, generados desde el contrato con
  `npm run generar-tipos` (`openapi-typescript`). Se regeneran después de cada cambio del
  contrato; no se editan a mano.
- **Swagger UI** (solo `ENTORNO=desarrollo`): http://localhost:8080/api/docs/ (esquema en
  `/api/docs/esquema/`).
- **Servicios simulados**: [`mock-servicios.yaml`](../specs/001-gestion-grados-titulos/contracts/mock-servicios.yaml),
  bajo `/mock/v1/`, solo en la red interna de Docker y con la clave `MOCK_SERVICIOS_API_KEY`.

## Convenciones

- Prefijo: `/api/v1/`.
- Autenticación: sesión de Django por cookie. Las solicitudes que modifican datos envían el token
  CSRF en la cabecera `X-CSRFToken`.
- Rol activo: las acciones usan el rol activo de la sesión (`/auth/rol-activo`).
- Errores: cuerpo `{"codigo": "...", "mensaje": "..."}` (esquema `Problema`). El `codigo` es
  estable y el `mensaje` está pensado para el usuario.

| HTTP | Uso | Códigos de ejemplo |
|---|---|---|
| 400 | Datos inválidos o requisito incumplido | `DATOS_INVALIDOS`, `REQUISITO_FALTANTE`, `ARCHIVO_FORMATO_NO_PERMITIDO` |
| 401 | Sin sesión o credenciales incorrectas | `NO_AUTENTICADO`, `CREDENCIALES_INVALIDAS` |
| 403 | Sin permiso o fuera de ámbito | `ACCESO_DENEGADO`, `ROL_ACTIVO_REQUERIDO` |
| 404 | No existe o no es visible | `NO_ENCONTRADO` |
| 409 | Conflicto con el estado actual | `TRANSICION_NO_PERMITIDA`, `EXPEDIENTE_OCUPADO`, `DECISION_DUPLICADA`, `SUSTENTACION_NO_REALIZADA` |
| 503 | Servicio externo o almacenamiento no disponible | `SERVICIO_EXTERNO_NO_DISPONIBLE`, `ALMACENAMIENTO_NO_DISPONIBLE` |

La tabla resume el uso habitual; el código HTTP exacto de cada respuesta está en el contrato.

## Grupos de endpoints

| Grupo | Rutas |
|---|---|
| Sesión | `/auth/login`, `/auth/logout`, `/auth/sesion`, `/auth/rol-activo` |
| Expedientes (núcleo) | `/expedientes`, `/expedientes/{id}`, `…/enviar`, `…/documentos`, `…/transiciones`, `…/observaciones`, `…/decisiones`, `…/historial`, `…/auditoria` |
| Documentos y observaciones | `/documentos/{id}/archivo`, `/documentos/{id}/reintentar-verificacion`, `/observaciones/{id}/levantar` |
| Bachiller | `/bachiller/solicitudes` |
| Titulación | `/titulacion/expedientes`, `/titulacion/docentes`, `/titulacion/{id}/proyecto`, `…/jurado`, `…/solicitudes-cambio`, `…/originalidad`, `…/retiros`, `/titulacion/retiros/{id}/resolucion`, `…/tramite-titulo` |
| Sustentación | `/titulacion/{id}/sustentaciones`, `/titulacion/sustentaciones/{id}/publicar`, `…/suspender`, `…/calificaciones`, `…/cerrar` |
| Mesa de Partes | `/mesa-partes/pendientes`, `/mesa-partes/recepciones` |
| Notificaciones | `/notificaciones`, `/notificaciones/{id}/leer` |
| Administración | `/admin/usuarios`, `/admin/usuarios/{id}/roles`, `/admin/asignaciones-rol/{id}/revocar`, `/admin/catalogos/{catalogo}`, `/admin/catalogos/{catalogo}/{id}`, `/admin/tareas/{tarea}/ultima-ejecucion` |
| Auditoría | `/auditoria` |
| Tareas internas | `/interno/tareas/revisar-plazos` (programador externo con token; responde 404 si no hay token configurado) |
| Salud | `/salud`, `/salud/proceso` (públicas; ver abajo) |

## Comprobaciones de salud

Implementación: `backend/modulos/compartido/api/salud.py` (T173; research R19). Pruebas:
`backend/tests/integration/compartido/test_salud.py` y `backend/tests/contract/test_api_salud.py`
(T170).

| Ruta | Propósito | Comprueba | Respuestas |
|---|---|---|---|
| `GET /salud` | Preparación (puede procesar solicitudes) | PostgreSQL con `SELECT 1` | `200 {"estado":"LISTO"}`; `503 {"estado":"NO_LISTO"}` si la base no responde |
| `GET /salud/proceso` | Disponibilidad (el proceso atiende) | Nada externo | `200 {"estado":"ACTIVO"}`; sin respuesta si el proceso no atiende |

- **Redis** no se comprueba: es solo caché de catálogos y el sistema funciona sin él (research
  R11). Con Redis caído, `/salud` sigue en 200.
- **Acceso**: sin sesión, sin CSRF y sin auditoría; solo `GET` (otros métodos: 405).
- **Datos expuestos**: solo `estado`. Nunca versiones, nombres de servidor, réplica, mensajes de
  error ni datos de la base; `Cache-Control: no-store`. El proxy oculta además la versión de Nginx
  (`server_tokens off`). El motivo de un 503 solo queda en el registro del servidor, sin detalles
  de conexión.
- **Tiempo máximo**: la conexión a PostgreSQL usa `DB_CONNECT_TIMEOUT` (3 s por defecto), así que
  un 503 llega en ese tiempo aunque la base no conteste, y los procesos de Gunicorn no se quedan
  bloqueados.
- **Docker Compose**: el healthcheck de `backend` ejecuta
  `python -m modulos.compartido.infraestructura.sonda_salud`, que consulta `/salud` con
  `urllib.request` y termina con 0 solo si recibe `LISTO`. En un orquestador, `/salud/proceso`
  sería la sonda de vida y `/salud` la de preparación.

## Ejemplo: calificación de la sustentación

```http
PUT /api/v1/titulacion/sustentaciones/{id}/calificaciones
```

Registra la nota (entero de 0 a 20) del miembro del jurado autenticado (Art. 41).

- Antes de la fecha y hora programadas: `409` con `codigo = SUSTENTACION_NO_REALIZADA`.
- Calificación ya cerrada: `409` con `TRANSICION_NO_PERMITIDA`.
- Sin permiso sobre el expediente: `403`.
- El detalle de la sustentación incluye `calificacion_habilitada` (booleano), que el frontend usa
  para habilitar el formulario.
