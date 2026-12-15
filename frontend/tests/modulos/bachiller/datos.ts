import type { ExpedienteDetalle } from "../../../src/api/cliente";
import { asignacion, sesion } from "../../apoyo/servidor";

export const ESTUDIANTE = asignacion("a-est", "ESTUDIANTE", { escuela: "5", escuela_nombre: "Escuela Ficticia" });
export const SESION_ESTUDIANTE = sesion([ESTUDIANTE], ESTUDIANTE, ["ADJUNTAR_DOCUMENTO", "CONSULTAR_EXPEDIENTE", "CREAR_EXPEDIENTE", "ENVIAR_EXPEDIENTE", "SUBSANAR_OBSERVACION"]);
export const COMISION = asignacion("a-com", "COMISION_DICTAMINADORA", { facultad: "1", facultad_nombre: "Facultad Ficticia" });
export const SESION_COMISION = sesion([COMISION], COMISION, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_DECISION", "REGISTRAR_OBSERVACION", "TRANSITAR_ETAPA"]);
export const MESA = asignacion("a-mesa", "MESA_PARTES", { facultad: "1", facultad_nombre: "Facultad Ficticia" });
export const SESION_MESA = sesion([MESA], MESA, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_RECEPCION_FISICA"]);

export function detalle(cambios: Partial<ExpedienteDetalle> = {}): ExpedienteDetalle {
  return {
    id: "e-1",
    codigo: "BAC-2026-000001",
    procedimiento: "BACHILLER",
    estado: "BORRADOR",
    numero_expediente_oficial: null,
    etapa_actual: "BAC_PRESENTACION",
    vence: null,
    vencida: false,
    etapas: [{ id: "t-1", codigo: "BAC_PRESENTACION", nombre: "Registro de la solicitud", estado: "EN_CURSO", inicio: "2026-12-13T15:00:00Z" }],
    requisitos: [
      { codigo: "BAC_REQ_A", descripcion: "Requisito a) del Art. 10", articulo: "Art. 10 a)", obligatorio: true, cumplido: true, tipo_dato: "ARCHIVO_PDF", documento: { id: "d-1", nombre_archivo: "a.pdf" } },
      { codigo: "BAC_RECIBO_PAGO", descripcion: "Recibo de pago", articulo: "Art. 10 b)", obligatorio: true, cumplido: false, tipo_dato: "VERIFICACION_EXTERNA", documento: null },
    ],
    observaciones_pendientes: [],
    acciones_disponibles: [{ accion: "ENVIAR", etiqueta: "Enviar solicitud", subproceso_id: null, tipo: "ENVIO" }],
    recepciones: [],
    documentos: [],
    avisos_normativos: ["Pendiente de validación normativa (plazo de la Comisión): ejemplo."],
    ...cambios,
  };
}
