# Pruebas

Estrategia y cobertura objetivo: [research.md, R13](../specs/001-gestion-grados-titulos/research.md).
Escenarios manuales de extremo a extremo (V1–V22): [quickstart.md](../specs/001-gestion-grados-titulos/quickstart.md).

## Tipos de prueba

| Carpeta | Archivos | Qué comprueba |
|---|---|---|
| `backend/tests/unit/` | 17 | Reglas de dominio y casos de uso sin base de datos: máquinas de estados, calificación, plazos, permisos |
| `backend/tests/integration/` | 32 | API + PostgreSQL + Redis: recorridos completos de bachiller y titulación, ámbito de acceso, auditoría, catálogos, plazos, integraciones simuladas, reloj |
| `backend/tests/contract/` | 6 | Esquema generado frente a `api-sistema.yaml` (incluidas las comprobaciones de salud) y contratos de los servicios simulados |
| `backend/tests/arquitectura/` | 2 | Límites de capas (sin Django en `dominio/` y `aplicacion/`) y dependencias entre módulos |
| `backend/tests/test_arranque.py` | 1 | Comprobaciones de arranque de las réplicas |
| `frontend/tests/` | 15 | Componentes y pantallas con Vitest y Testing Library: sesión, cambio de usuario, paneles por rol, bandeja, administración, titulación |

## Ejecución

### Backend

Se ejecutan con el servicio `migrador`, que tiene el rol propietario y crea su propia base de
pruebas (`test_grados_titulos`). La base de desarrollo no se modifica. La imagen debe incluir las
herramientas de desarrollo (`BACKEND_DESARROLLO=true` en `.env`).

```bash
docker compose run --rm migrador sh -c "ruff check . && mypy"
docker compose run --rm migrador pytest
docker compose run --rm migrador python manage.py makemigrations --check --dry-run
```

Para probar el código local sin reconstruir la imagen, se puede montar la carpeta `backend/`:

```bash
docker compose run --rm -v "$PWD/backend:/app" migrador pytest
```

### Frontend

Con Node.js 24:

```bash
cd frontend
npm ci
npm test            # Vitest
npm run typecheck   # tsc --noEmit
npm run lint        # ESLint
npm run build       # tsc + vite build
```

### Configuración de Docker Compose

```bash
docker compose config --quiet
docker compose --profile mantenimiento config --quiet
docker compose --profile restauracion config --quiet
```

## Integración continua

`.github/workflows/ci.yml` corre en cada pull request y en `main`:

- **backend**: Ruff, mypy, pytest con cobertura (informativa), migraciones pendientes y una
  instalación limpia (migrador, rol de la aplicación y arranque de una réplica);
- **frontend**: ESLint, TypeScript y Vitest con cobertura (informativa);
- **imágenes**: construcción de las imágenes Docker y validación de `docker compose config`.

## Últimos resultados (16/12/2026, entorno local)

| Verificación | Resultado |
|---|---|
| Ruff | Sin errores |
| mypy (estricto en `dominio/` y `aplicacion/`) | Sin errores en 62 archivos |
| pytest | 601 aprobadas, 1 omitida |
| Migraciones pendientes | Ninguna |
| Vitest | 74 aprobadas en 15 archivos |
| TypeScript | Sin errores |
| ESLint | Sin errores |
| Build de producción | Correcto (aviso de Vite: paquete mayor de 500 kB) |
| `docker compose config` (perfiles por defecto, mantenimiento y restauración) | Válida |
| Contrato frente a Django | 45 rutas en el contrato, en Django y en el esquema generado, con los mismos métodos |
| Healthcheck de `backend` (2 réplicas) | Ambas `healthy` con `GET /api/v1/salud` |

La prueba omitida necesita `.env.example` dentro de la imagen, que no se copia; en la CI sí se
ejecuta.
