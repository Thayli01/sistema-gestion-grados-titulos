# Imagen única para backend, programador, mock-servicios y restaurador (research R12, R16).
# Contexto de construcción: raíz del repositorio.
#
# Debian trixie incluye el cliente de PostgreSQL 17 (pg_dump y pg_restore de la misma versión
# mayor que el servidor), que usan los respaldos (research R16).
FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencias primero, para aprovechar la caché de capas.
COPY backend/pyproject.toml ./
# Las herramientas de calidad (pytest, ruff, mypy) se instalan salvo que se indique lo contrario.
ARG INSTALAR_DESARROLLO=true
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir . \
    && if [ "$INSTALAR_DESARROLLO" = "true" ]; then pip install --no-cache-dir --group dev; fi

COPY backend/ ./

# Usuario sin privilegios; el volumen de documentos se monta en /datos/documentos.
RUN useradd --create-home --uid 1000 aplicacion \
    && mkdir -p /datos/documentos \
    && chown -R aplicacion:aplicacion /app /datos
USER aplicacion

EXPOSE 8000
# Solo inicia Gunicorn. Las migraciones nunca se ejecutan al arrancar: son un paso aparte
# (docker compose run --rm migrador, con el rol propietario), para que varias réplicas no
# migren a la vez (research R19). Antes de servir, Gunicorn comprueba el rol de la base y las
# migraciones pendientes, y termina si no están listos. Procesos, tiempos de espera y esa
# comprobación: config/gunicorn.conf.py.
CMD ["gunicorn", "--config", "config/gunicorn.conf.py", "config.wsgi:application"]
