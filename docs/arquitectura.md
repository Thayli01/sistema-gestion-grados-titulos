# Arquitectura

Decisiones completas: [research.md](../specs/001-gestion-grados-titulos/research.md) (R2 arquitectura
hexagonal, R11 Redis, R12 servicios simulados, R16 entornos, R19 escalamiento).

## Estilo: monolito modular hexagonal

Un solo proyecto Django dividido en módulos por responsabilidad del negocio. Cada módulo de
negocio tiene cuatro capas:

| Capa | Contenido | Puede depender de |
|---|---|---|
| `dominio/` | Entidades, reglas y máquinas de estados en Python puro | Nada externo (ni Django ni DRF) |
| `aplicacion/` | Casos de uso y puertos (interfaces) | `dominio/` |
| `infraestructura/` | Modelos ORM, adaptadores (almacenamiento, HTTP, caché, reloj) | `aplicacion/`, `dominio/`, Django |
| `api/` | Vistas y serializadores de DRF | Todas las anteriores |

Las pruebas de `backend/tests/arquitectura/` verifican estos límites y las dependencias
permitidas entre módulos. `mypy` se ejecuta en modo estricto sobre `dominio/` y `aplicacion/`.

## Módulos del backend

| Módulo | Responsabilidad |
|---|---|
| `compartido` | Puertos comunes (reloj, auditor, almacenamiento), errores de dominio, fecha fijada, tareas periódicas |
| `identidad` | Usuarios, asignación de roles con ámbito, rol activo y permisos |
| `catalogos` | Facultades, escuelas, tipos de requisito, parámetros de plazo, días no laborables (con caché en Redis) |
| `expedientes` | Núcleo: expediente, subproceso, etapa, documento, observación, decisión y recepción física; motor de máquinas de estados |
| `bachiller` | Procedimiento del grado de bachiller (máquina de estados y requisitos) |
| `titulacion` | Procedimiento de título por tesis; subprocesos `proyecto`, `ejecucion`, `sustentacion` y `tramite_titulo` |
| `plazos` | Calendario de días hábiles, alertas de plazo y la tarea `revisar_plazos` |
| `notificaciones` | Notificaciones internas y puerto de canal de envío |
| `auditoria` | Registro de auditoría de solo inserción, particionado por año |
| `integraciones` | Puertos y adaptadores HTTP de los seis servicios externos |
| `mock_servicios` | Implementación simulada de esos servicios (contenedor aparte) |

`expedientes` no importa ningún módulo de procedimiento: `bachiller` y `titulacion` le aportan sus
máquinas de estados, manejadores de decisión y verificadores de requisitos a través de puertos.
`bachiller` y `titulacion` no dependen entre sí: el grado de bachiller de un tesista se verifica
en el registro académico (simulado).

Las decisiones de las autoridades (🔒 en [flujos.md](flujos.md)) solo hacen avanzar un expediente
cuando se registran con su documento: el sistema nunca decide por ellas.

## Frontend

Aplicación de una sola página (React + TypeScript + Vite):

- `src/app/`: rutas, sesión, rol activo, guardias de acceso, menú y perfiles por rol;
- `src/api/`: cliente HTTP y tipos generados desde el contrato OpenAPI (`npm run generar-tipos`);
- `src/modulos/`: acceso, panel, expedientes (bandeja y detalle), seguimiento, bachiller,
  titulación, Mesa de Partes, notificaciones y administración;
- `src/compartido/`: componentes accesibles, formularios (React Hook Form + Zod) y estilos.

El frontend muestra u oculta opciones según las `acciones` que devuelve la sesión, pero la
autorización real la aplica siempre el backend.

## Infraestructura Docker

`docker-compose.yml` (proyecto `grados-titulos`):

| Servicio | Imagen | Función |
|---|---|---|
| `proxy` | `nginx:1.28-alpine` | Único puerto publicado (8080). `/api/` al backend; el resto al frontend |
| `frontend` | `docker/frontend.Dockerfile` | Nginx con el frontend compilado |
| `backend` | `docker/backend.Dockerfile` | Django + Gunicorn; `BACKEND_REPLICAS` réplicas, sin puertos propios. Healthcheck: `GET /api/v1/salud` (PostgreSQL responde) |
| `mock-servicios` | Misma imagen del backend | Servicios simulados en `:8001`, solo en la red interna, con clave |
| `programador` | Misma imagen del backend | Ejecuta las tareas de `docker/programador/tareas.env` (`revisar_plazos` cada hora) |
| `postgres` | `postgres:17-alpine` | Base de datos; publicada solo en `127.0.0.1` |
| `redis` | `redis:7-alpine` | Caché de catálogos, sin persistencia |
| `migrador` | Misma imagen (perfil `mantenimiento`) | Migraciones, rol de la aplicación y particiones de auditoría; también ejecuta las pruebas |
| `restaurador` | Misma imagen (perfil `restauracion`) | Reservado para la restauración; el comando aún no está implementado |

Volúmenes con nombre: `postgres-datos` (base de datos) y `documentos` (archivos adjuntos).
`docker compose down -v` los elimina.

### Roles de la base de datos

- **Propietario** (`POSTGRES_USER`): solo lo usa el `migrador`.
- **Aplicación** (`POSTGRES_APP_USER`): lo usan las réplicas y el programador. No es superusuario
  ni propietario; en la auditoría solo puede insertar y leer.
- Al arrancar, Gunicorn comprueba que la réplica usa el rol de la aplicación y que no hay
  migraciones pendientes; si no, termina.

### Comprobaciones de salud

- `GET /api/v1/salud` (preparación): 200 `LISTO` si PostgreSQL responde, 503 `NO_LISTO` si no.
- `GET /api/v1/salud/proceso` (disponibilidad): 200 `ACTIVO` sin consultar dependencias.
- Redis no se comprueba (solo caché). Ambas son públicas, sin auditoría y sin datos del servidor.
- Detalle en [api.md](api.md#comprobaciones-de-salud).

### Escalamiento horizontal

Las réplicas del backend son idénticas y no guardan estado propio: la sesión está en PostgreSQL,
los documentos en el volumen compartido (o S3) y la caché en Redis. Nginx las descubre por DNS.
El número de réplicas está limitado por el presupuesto de conexiones explicado en `.env.example`;
`python manage.py check` advierte si no se cumple.

### Entornos

| `ENTORNO` | Uso | Diferencias |
|---|---|---|
| `desarrollo` | Docker Compose local | `cargar_demo`, Swagger UI en `/api/docs/` y reloj ajustable (`fijar_fecha`) habilitados |
| `pruebas` | pytest y CI | Base de pruebas propia; reloj real |
| `produccion` | Despliegue | Cookies `Secure`, HSTS configurable, reloj real; sin datos de demostración ni Swagger |

La demostración pública temporal en Render + Supabase + Upstash está documentada en
[deploy/demo-render/README.md](../deploy/demo-render/README.md).
