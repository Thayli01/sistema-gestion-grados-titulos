# Modelo de datos

Resumen. El modelo completo, con campos, tipos, reglas y restricciones, está en
[data-model.md](../specs/001-gestion-grados-titulos/data-model.md). Los modelos de Django están en
`backend/modulos/<módulo>/infraestructura/modelos.py` y sus migraciones en
`backend/modulos/<módulo>/migrations/`. Base de datos: PostgreSQL 17.

## Entidades por módulo

| Módulo | Entidades | Notas |
|---|---|---|
| `identidad` | `Usuario`, `AsignacionRol`, `Estudiante`, `Docente` | Una asignación por rol, con su ámbito (facultad o escuela) y vigencia. La elegibilidad docente se consulta al servicio simulado y se guarda como constancia, no como maestro local |
| `catalogos` | `Facultad`, `EscuelaProfesional`, `TipoRequisito`, `ParametroPlazo`, `DiaNoLaborable`, `VersionCacheCatalogo` | La versión invalida la caché de Redis |
| `expedientes` | `Expediente`, `ContadorExpediente`, `IntegranteExpediente`, `Subproceso`, `Etapa`, `RecepcionFisica`, `Documento`, `Observacion`, `Decision` | Núcleo común a los dos procedimientos. Numeración anual (p. ej. `TIT-2026-000001`) |
| `titulacion` | `ProyectoTesis`, `Jurado`, `MiembroJurado`, `Sustentacion`, `Calificacion`, `SolicitudCambio`, `RetiroIntegrante` | Solo para el procedimiento `TITULACION_TESIS` |
| `plazos` | `AlertaPlazo` | Alertas «por vencer» y «vencido»; no cambian estados |
| `notificaciones` | `Notificacion` | Notificaciones internas, con fecha de lectura |
| `auditoria` | `RegistroAuditoria` | Solo inserción; particionada por año |
| `compartido` | `EjecucionTarea`, `FechaFijada` | Registro de tareas periódicas; fecha fijada solo en desarrollo |

## Relaciones principales

```text
Usuario 1─* AsignacionRol (rol, facultad?, escuela?, vigente)
Expediente 1─* IntegranteExpediente *─1 Usuario/Estudiante
Expediente 1─* Subproceso 1─* Etapa
Expediente 1─* Documento, Observacion, Decision, RecepcionFisica
Expediente (TITULACION_TESIS) 1─1 ProyectoTesis
Expediente 1─1 Jurado 1─* MiembroJurado *─1 Docente
Expediente 1─* Sustentacion 1─* Calificacion *─1 MiembroJurado
Etapa 1─* AlertaPlazo 1─* Notificacion *─1 Usuario
```

## Reglas de integridad destacadas

- **Decisiones idempotentes**: restricción única sobre `(etapa, tipo, documento)`; el doble envío
  de la misma decisión no se registra dos veces.
- **Concurrencia**: las transiciones bloquean la fila del expediente; si el bloqueo no se obtiene
  a tiempo (`DB_LOCK_TIMEOUT`), la API responde `EXPEDIENTE_OCUPADO`.
- **Jurado**: exactamente tres miembros vigentes, un presidente y un miembro que es el asesor
  (Art. 16).
- **Calificación**: una nota entera de 0 a 20 por miembro. Nota final = `piso(promedio + 0,5)`
  (Art. 42). Resultado (Art. 43): 0–10 desaprobado; 11–16 aprobado; 17–19 aprobado con mención
  honrosa; 20 aprobado con excelencia.
- **Parámetros de plazo congelados** al crear el expediente.
- **Auditoría inmutable**: la clave primaria es `(id, fecha_hora)` por el particionado anual. El
  rol de la aplicación no tiene permisos de `UPDATE`, `DELETE` ni `TRUNCATE` sobre ella.
- **Documentos**: el archivo se guarda fuera de la base (volumen o S3), con su SHA-256 registrado.

## Migraciones

| Módulo | Migraciones |
|---|---|
| `identidad` | `0001_initial` |
| `catalogos` | `0001_initial`, `0002_version_cache_catalogo` |
| `expedientes` | `0001_initial`, `0002_clase_documento_sustento` |
| `titulacion` | `0001_proyecto_jurado_sustentacion`, `0002_solicitudes_retiros_originalidad` |
| `plazos` | `0001_tareas_alertas_notificaciones` |
| `notificaciones` | `0001_tareas_alertas_notificaciones`, `0002_tareas_alertas_notificaciones` |
| `auditoria` | `0001_initial`, `0002_proteccion_truncate_particiones` |
| `compartido` | `0001_initial`, `0002_tareas_alertas_notificaciones` |

`python manage.py makemigrations --check --dry-run` confirma que no hay migraciones pendientes
(también se comprueba en la CI).
