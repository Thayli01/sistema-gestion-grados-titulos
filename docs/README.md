# Documentación técnica

Resumen técnico del sistema para su revisión. El detalle de diseño (decisiones, alternativas y
trazabilidad con los requisitos) está en [`specs/001-gestion-grados-titulos/`](../specs/001-gestion-grados-titulos/),
que es la fuente de verdad del proyecto.

| Documento | Contenido |
|---|---|
| [arquitectura.md](arquitectura.md) | Arquitectura general, módulos, capas e infraestructura Docker |
| [flujos.md](flujos.md) | Flujo del grado de bachiller y de la titulación por tesis |
| [actores-y-permisos.md](actores-y-permisos.md) | Matriz de roles, acciones y ámbitos |
| [modelo-de-datos.md](modelo-de-datos.md) | Entidades principales por módulo |
| [api.md](api.md) | Grupos de endpoints, errores y documentación interactiva |
| [pruebas.md](pruebas.md) | Tipos de prueba, cómo ejecutarlas y últimos resultados |
| `normativa/` | Reglamento General de Grados y Títulos (RCU N° 3403-2024-UNSCH-CU), fuente normativa del sistema. Solo se incluye en el repositorio si se autoriza su publicación |

Documentos de diseño en `specs/001-gestion-grados-titulos/`:

| Documento | Contenido |
|---|---|
| `spec.md` | Especificación funcional: historias de usuario, requisitos FR-xxx, criterios de éxito y aspectos normativos pendientes |
| `plan.md` | Plan de implementación y estructura del código |
| `research.md` | Decisiones técnicas R1–R19 con sus alternativas |
| `data-model.md` | Modelo de datos completo y máquinas de estados |
| `contracts/api-sistema.yaml` | Contrato OpenAPI de la API |
| `contracts/mock-servicios.yaml` | Contrato de los servicios externos simulados |
| `quickstart.md` | Guía de validación de extremo a extremo (escenarios V1–V22) |
| `tasks.md` | Tareas de implementación |
