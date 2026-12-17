// Perfil de presentación por rol activo: título y descripción del panel, nombre de la bandeja y
// los «pendientes de su etapa» (cifras reales de GET /expedientes filtrado por estado).
//
// Solo presentación: los permisos siguen siendo las `acciones` que devuelve la sesión y el ámbito
// lo aplica el backend en cada consulta. Los estados de cada pendiente corresponden a las etapas
// cuyo responsable es el rol según las máquinas de estados del backend
// (bachiller/dominio/procedimiento.py y titulacion/*/dominio/maquina.py); no agregan reglas.

import type { Rol } from "../api/cliente";

export type Procedimiento = "BACHILLER" | "TITULACION_TESIS";

export interface Pendiente {
  /** Identificador estable para las claves de consulta y las pruebas. */
  clave: string;
  nombre: string;
  estado: string;
  procedimiento?: Procedimiento;
}

export interface PerfilRol {
  titulo: string;
  descripcion: string;
  /** Texto de la opción «bandeja» del menú y título de la bandeja para este rol. */
  bandeja: string;
  pendientes: readonly Pendiente[];
  /** Aclaración que se muestra en el panel (p. ej. el alcance del registro documental). */
  aviso?: string;
}

export const PERFILES: Record<Rol, PerfilRol> = {
  ESTUDIANTE: {
    titulo: "Mi panel de trámites",
    descripcion: "Registre sus solicitudes, adjunte requisitos, envíelas y subsane las observaciones. Consulte la etapa y los plazos de cada expediente.",
    bandeja: "Mis trámites",
    pendientes: [],
  },
  MESA_PARTES: {
    titulo: "Panel de Mesa de Partes",
    descripcion: "Registre la recepción física de los expedientes enviados por los estudiantes de su Facultad. La recepción inicia la siguiente etapa del trámite.",
    bandeja: "Bandeja de expedientes",
    pendientes: [],
  },
  PERSONAL_ADMINISTRATIVO: {
    titulo: "Panel de apoyo administrativo",
    descripcion: "Expedientes de su Facultad: revisión de documentación y registro de los actos emitidos por las autoridades.",
    bandeja: "Expedientes de la Facultad",
    aviso: "El sistema registra los actos y documentos emitidos por las autoridades; no emite resoluciones oficiales.",
    pendientes: [
      { clave: "acto-facultad", nombre: "Actos de la Facultad por registrar", estado: "EN_FACULTAD" },
      { clave: "inscripcion", nombre: "Inscripciones de proyecto por registrar", estado: "PROYECTO_APROBADO", procedimiento: "TITULACION_TESIS" },
      { clave: "remision", nombre: "Tesis por remitir al jurado", estado: "TESIS_RECIBIDA", procedimiento: "TITULACION_TESIS" },
      { clave: "aprobacion-sustentacion", nombre: "Aprobaciones de sustentación por registrar", estado: "APROBADO", procedimiento: "TITULACION_TESIS" },
    ],
  },
  DIRECTOR_ESCUELA: {
    titulo: "Panel de la Dirección de Escuela",
    descripcion: "Expedientes de su Escuela Profesional: trámite a la Comisión dictaminadora, elevación de dictámenes al Decanato y nominación del jurado revisor.",
    bandeja: "Expedientes de la Escuela",
    pendientes: [
      { clave: "a-comision", nombre: "Por tramitar a la Comisión dictaminadora", estado: "EN_ESCUELA", procedimiento: "BACHILLER" },
      { clave: "elevar", nombre: "Dictámenes por elevar al Decanato", estado: "DICTAMINADO", procedimiento: "BACHILLER" },
      { clave: "nominar", nombre: "Proyectos por nominar jurado", estado: "PROYECTO_RECIBIDO", procedimiento: "TITULACION_TESIS" },
    ],
  },
  COMISION_DICTAMINADORA: {
    titulo: "Panel de la Comisión dictaminadora",
    descripcion: "Expedientes de grado y de título de su Facultad que esperan dictamen. Revise los requisitos, registre observaciones o el dictamen.",
    bandeja: "Expedientes por dictaminar",
    pendientes: [
      { clave: "dictaminar", nombre: "Por dictaminar", estado: "EN_COMISION" },
      { clave: "observados", nombre: "Observados, en espera de subsanación", estado: "OBSERVADO" },
    ],
  },
  DECANO: {
    titulo: "Panel del Decanato",
    descripcion: "Expedientes de su Facultad: derivaciones, nominación y remisión al jurado, programación de sustentaciones y actos de la Facultad.",
    bandeja: "Expedientes de la Facultad",
    pendientes: [
      { clave: "derivar", nombre: "Expedientes de título por derivar a la Comisión", estado: "EN_DECANATO", procedimiento: "TITULACION_TESIS" },
      { clave: "facultad", nombre: "Por acto de la Facultad", estado: "EN_FACULTAD" },
      { clave: "nominar", nombre: "Proyectos por nominar jurado", estado: "PROYECTO_RECIBIDO", procedimiento: "TITULACION_TESIS" },
      { clave: "inscribir", nombre: "Proyectos por inscribir", estado: "PROYECTO_APROBADO", procedimiento: "TITULACION_TESIS" },
      { clave: "remitir", nombre: "Tesis por remitir al jurado", estado: "TESIS_RECIBIDA", procedimiento: "TITULACION_TESIS" },
      { clave: "programar", nombre: "Sustentaciones por programar", estado: "POR_PROGRAMAR", procedimiento: "TITULACION_TESIS" },
      { clave: "resolucion", nombre: "Sustentaciones aprobadas por acto resolutivo", estado: "APROBADO", procedimiento: "TITULACION_TESIS" },
    ],
  },
  ASESOR: {
    titulo: "Panel del Asesor",
    descripcion: "Expedientes de titulación en los que está designado como asesor. Consulte su avance, etapas y plazos.",
    bandeja: "Tesis que asesora",
    pendientes: [{ clave: "ejecucion", nombre: "Tesis en ejecución", estado: "EN_EJECUCION", procedimiento: "TITULACION_TESIS" }],
  },
  JURADO: {
    titulo: "Panel del Jurado",
    descripcion: "Expedientes en los que está designado como jurado: revisión del proyecto, dictamen de la tesis y sustentación.",
    bandeja: "Expedientes como jurado",
    pendientes: [
      { clave: "proyecto", nombre: "Proyectos por revisar", estado: "PROYECTO_EN_REVISION", procedimiento: "TITULACION_TESIS" },
      { clave: "tesis", nombre: "Tesis por dictaminar", estado: "TESIS_EN_REVISION", procedimiento: "TITULACION_TESIS" },
      { clave: "sustentacion", nombre: "Sustentaciones programadas", estado: "SUSTENTACION_PROGRAMADA", procedimiento: "TITULACION_TESIS" },
    ],
  },
  UNIDAD_CGT: {
    titulo: "Panel de la Unidad de Certificación, Grados y Títulos",
    descripcion: "Expedientes de toda la Universidad elevados por las Facultades: revisión de la Unidad y registro de la decisión del Consejo Universitario.",
    bandeja: "Expedientes institucionales",
    pendientes: [
      { clave: "revision", nombre: "Por revisión de la Unidad", estado: "EN_UNIDAD_CGT" },
      { clave: "observados", nombre: "Observados por la Unidad", estado: "OBSERVADO_UNIDAD" },
      { clave: "consejo", nombre: "Por decisión del Consejo Universitario", estado: "EN_CONSEJO_UNIVERSITARIO" },
    ],
  },
  ADMINISTRADOR: {
    titulo: "Panel de administración",
    descripcion: "Usuarios y roles, catálogos, tareas programadas y auditoría. La consulta de expedientes es de solo lectura.",
    bandeja: "Bandeja de expedientes",
    pendientes: [],
  },
};

/** Perfil del rol activo; `null` sin rol activo. */
export function perfilDe(rol: Rol | null | undefined): PerfilRol | null {
  return rol ? PERFILES[rol] : null;
}

/** Ruta de la bandeja filtrada por un pendiente. */
export function rutaPendiente(p: Pendiente): string {
  const parametros = new URLSearchParams();
  if (p.procedimiento) parametros.set("procedimiento", p.procedimiento);
  parametros.set("estado", p.estado);
  return `/bandeja?${parametros.toString()}`;
}
