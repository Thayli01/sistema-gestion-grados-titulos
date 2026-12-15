// Textos para mostrar roles y acciones. Solo presentación: qué puede hacer cada rol lo decide el
// backend (`acciones` de la sesión).

import type { Accion, AsignacionRol, Rol } from "../api/cliente";

export const NOMBRE_ROL: Record<Rol, string> = {
  ESTUDIANTE: "Estudiante",
  DIRECTOR_ESCUELA: "Director de Escuela Profesional",
  COMISION_DICTAMINADORA: "Comisión dictaminadora",
  DECANO: "Decano",
  ASESOR: "Asesor de tesis",
  JURADO: "Jurado evaluador",
  MESA_PARTES: "Mesa de Partes",
  PERSONAL_ADMINISTRATIVO: "Personal administrativo",
  UNIDAD_CGT: "Unidad de Certificación, Grados y Títulos",
  ADMINISTRADOR: "Administrador del sistema",
};

export const NOMBRE_ACCION: Record<Accion, string> = {
  CONSULTAR_EXPEDIENTE: "Consultar expedientes de su ámbito",
  CREAR_EXPEDIENTE: "Registrar solicitudes",
  ADJUNTAR_DOCUMENTO: "Adjuntar documentos",
  ENVIAR_EXPEDIENTE: "Enviar solicitudes",
  SUBSANAR_OBSERVACION: "Subsanar observaciones",
  REGISTRAR_RECEPCION_FISICA: "Registrar la recepción física",
  REVISAR_DOCUMENTACION: "Revisar la documentación",
  REGISTRAR_OBSERVACION: "Registrar observaciones",
  REGISTRAR_DECISION: "Registrar decisiones",
  TRANSITAR_ETAPA: "Avanzar etapas",
  ADMINISTRAR_CATALOGOS: "Administrar catálogos",
  ADMINISTRAR_USUARIOS: "Administrar usuarios y roles",
  CONSULTAR_AUDITORIA: "Consultar la auditoría",
};

export function nombreRol(rol: Rol | undefined): string {
  return rol ? NOMBRE_ROL[rol] : "";
}

/** "Decano — Facultad de …", "Asesor de tesis", etc. */
export function describirAsignacion(asignacion: AsignacionRol | null | undefined): string {
  if (!asignacion) {
    return "";
  }
  const ambito = asignacion.escuela_nombre ?? asignacion.facultad_nombre;
  return ambito ? `${nombreRol(asignacion.rol)} — ${ambito}` : nombreRol(asignacion.rol);
}

/** Estados del procedimiento de bachiller (data-model §5.1). Un estado desconocido se muestra tal cual. */
export const NOMBRE_ESTADO: Record<string, string> = {
  BORRADOR: "Borrador",
  PENDIENTE_RECEPCION_FISICA: "Pendiente de recepción física",
  EN_ESCUELA: "Recepción en Escuela Profesional",
  EN_COMISION: "En la Comisión dictaminadora",
  OBSERVADO: "Observado por la Comisión",
  DICTAMINADO: "Dictaminado",
  EN_FACULTAD: "En Decanato y Facultad",
  EN_UNIDAD_CGT: "En la Unidad de Certificación, Grados y Títulos",
  OBSERVADO_UNIDAD: "Observado por la Unidad de Certificación, Grados y Títulos",
  EN_CONSEJO_UNIVERSITARIO: "En Consejo Universitario",
  GRADO_CONFERIDO: "Grado conferido",
  DENEGADO: "Denegado",
  // Titulación por tesis (data-model §5.2): estado general y estados de los subprocesos.
  EN_PROYECTO: "Proyecto de tesis",
  EN_EJECUCION: "Ejecución de la tesis",
  EN_SUSTENTACION: "Sustentación",
  EN_TRAMITE_TITULO: "Trámite del título",
  CONCLUIDO: "Concluido",
  PROYECTO_RECIBIDO: "Proyecto recibido: nominación del jurado",
  PROYECTO_EN_REVISION: "Proyecto en revisión del jurado",
  PROYECTO_OBSERVADO: "Proyecto observado por el jurado",
  PROYECTO_APROBADO: "Proyecto aprobado: pendiente de inscripción",
  INSCRITO: "Proyecto inscrito",
  TESIS_RECIBIDA: "Tesis recibida: remisión al jurado",
  TESIS_EN_REVISION: "Tesis en revisión del jurado",
  TESIS_OBSERVADA: "Tesis observada por el jurado",
  TESIS_APROBADA: "Tesis aprobada",
  EXPEDITO_SUSTENTACION: "Expedito para sustentar",
  POR_PROGRAMAR: "Sustentación por programar",
  SUSTENTACION_PROGRAMADA: "Sustentación programada",
  APROBADO: "Sustentación aprobada",
  APROBADO_CON_OBSERVACIONES: "Aprobada con observaciones por subsanar",
  DESAPROBADO: "Sustentación desaprobada",
  REQUIERE_NUEVO_PROYECTO: "Requiere un nuevo proyecto (Art. 45)",
  SUSTENTACION_CONCLUIDA: "Sustentación concluida",
  EN_DECANATO: "En el Decanato",
  TITULO_CONFERIDO: "Título conferido",
};

export const NOMBRE_SUBPROCESO: Record<string, string> = {
  PROYECTO: "Proyecto de tesis",
  EJECUCION: "Ejecución de la tesis",
  SUSTENTACION: "Sustentación",
  TRAMITE_TITULO: "Trámite del título",
};

export type CategoriaEstado = "borrador" | "pendiente" | "tramite" | "observado" | "conferido" | "denegado";

/** Categoría visual del estado: solo cambia el color de la etiqueta. */
export function categoriaEstado(estado: string | undefined): CategoriaEstado {
  switch (estado) {
    case "BORRADOR":
      return "borrador";
    case "PENDIENTE_RECEPCION_FISICA":
      return "pendiente";
    case "OBSERVADO":
    case "OBSERVADO_UNIDAD":
    case "PROYECTO_OBSERVADO":
    case "TESIS_OBSERVADA":
    case "APROBADO_CON_OBSERVACIONES":
      return "observado";
    case "GRADO_CONFERIDO":
    case "TITULO_CONFERIDO":
    case "CONCLUIDO":
      return "conferido";
    case "DENEGADO":
    case "DESAPROBADO":
    case "REQUIERE_NUEVO_PROYECTO":
      return "denegado";
    default:
      return "tramite";
  }
}

export function nombreEstado(estado: string | undefined): string {
  return estado ? (NOMBRE_ESTADO[estado] ?? estado) : "";
}

export const NOMBRE_DECISION: Record<string, string> = {
  DICTAMEN_COMISION: "Dictamen de la Comisión dictaminadora",
  ACTO_FACULTAD: "Aprobación en Consejo de Facultad (acto de la Facultad)",
  CONFORMIDAD_UNIDAD_CGT: "Revisión y propuesta de la Unidad de Certificación, Grados y Títulos al Consejo Universitario",
  ACUERDO_CONSEJO_UNIVERSITARIO: "Acuerdo del Consejo Universitario",
  NOMINACION_JURADO: "Nominación del jurado revisor",
  DICTAMEN_PROYECTO: "Dictamen del jurado sobre el proyecto",
  INSCRIPCION_PROYECTO: "Aprobación e inscripción del proyecto",
  APROBACION_TESIS: "Dictamen de aprobación de la tesis",
  APROBACION_SUSTENTACION: "Acto resolutivo de aprobación de la sustentación",
  DICTAMEN_TITULO: "Dictamen de la Comisión sobre el expediente de título",
  ACTO_FACULTAD_TITULO: "Acto administrativo de la Facultad (título)",
  CONFORMIDAD_TITULO: "Conformidad y propuesta de la Unidad al Consejo Universitario",
  ACUERDO_CU_TITULO: "Acuerdo del Consejo Universitario (título)",
  RESOLUCION_CAMBIO: "Acto resolutivo de una solicitud de cambio",
};

export const NOMBRE_PROCEDIMIENTO: Record<string, string> = {
  BACHILLER: "Grado académico de bachiller",
  TITULACION_TESIS: "Título profesional por tesis",
};
