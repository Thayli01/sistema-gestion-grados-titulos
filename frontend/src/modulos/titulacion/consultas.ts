// Consultas y operaciones de titulación por tesis contra la API real (US3, US5, US6).

import { useQuery } from "@tanstack/react-query";

import { api, type ExpedienteDetalle } from "../../api/cliente";

export interface DocenteVerificado {
  id: string;
  nombre: string;
  verificacion: { condicion: string; categoria: string; antiguedad_anios: number; activo: boolean } | null;
  puede_ser_asesor: boolean | null;
}

export interface MiembroJurado {
  id: string;
  docente_id: string;
  nombre: string;
  cargo: "PRESIDENTE" | "MIEMBRO";
  es_asesor: boolean;
}

export interface CalificacionMiembro {
  miembro_id: string;
  docente_id: string;
  nombre: string;
  cargo: string;
  registrada: boolean;
  nota: number | null;
}

export interface Sustentacion {
  id: string;
  intento: number;
  fecha_hora: string;
  lugar: string;
  publicada_en: string | null;
  estado: "PROGRAMADA" | "SUSPENDIDA" | "REALIZADA";
  nota_final: number | null;
  resultado: string | null;
  con_observaciones: boolean;
  /** PROGRAMADA y ya llegó la fecha y hora programadas según el reloj del servidor (Art. 39–41). */
  calificacion_habilitada: boolean;
  calificaciones: CalificacionMiembro[];
  advertencias: string[];
}

export interface ProyectoTesis {
  titulo: string;
  linea_investigacion: string;
  enfoque: string;
  asesor_id: string;
  asesor: string;
  inscrito_en: string | null;
  url_repositorio: string | null;
  jurado: { nominado_en: string; miembros: MiembroJurado[] } | null;
  sustentaciones: Sustentacion[];
  /** Por trabajo (PROYECTO_TESIS, TESIS): porcentaje y constancia, sin calificar (Art. 21). */
  originalidad: Record<string, ResultadoOriginalidad>;
  integrantes: { id: string; codigo: string; nombre: string }[];
}

export interface ResultadoOriginalidad {
  analisis_id: string;
  porcentaje_similitud: number;
  constancia_url: string;
  documento_id: string;
  registrado_en: string;
}

export interface SolicitudCambio {
  id: string;
  tipo: "ASESOR" | "MIEMBRO_JURADO";
  miembro_id: string | null;
  miembro: string | null;
  solicitante: string;
  rol_solicitante: string;
  justificacion: string;
  estado: "PENDIENTE" | "RESUELTA_FAVORABLE" | "RESUELTA_DESFAVORABLE";
  creada_en: string;
  resolucion_id: string | null;
  reemplazo: string | null;
  resuelta_en: string | null;
}

export interface RetiroIntegrante {
  id: string;
  integrante_id: string;
  integrante: string;
  motivo: string;
  sustento_id: string | null;
  registrado_en: string;
  estado: "PENDIENTE_RESOLUCION" | "RESOLUCION_REGISTRADA";
  resolucion: { id: string; numero: string; fecha_emision: string | null } | null;
}

export interface NuevoProyecto {
  titulo: string;
  linea_investigacion: string;
  enfoque: string;
  asesor_id: string;
  segundo_integrante_codigo?: string;
}

export function useDocentes(activo = true) {
  return useQuery({
    queryKey: ["titulacion", "docentes"],
    queryFn: () => api.get<DocenteVerificado[]>("/titulacion/docentes"),
    enabled: activo,
  });
}

export function useProyecto(expedienteId: string) {
  // Bajo la clave "expedientes" para que cualquier operación del expediente la refresque.
  return useQuery({
    queryKey: ["expedientes", "titulacion", expedienteId],
    queryFn: () => api.get<ProyectoTesis>(`/titulacion/${expedienteId}/proyecto`),
  });
}

export function useSolicitudesCambio(expedienteId: string) {
  return useQuery({
    queryKey: ["expedientes", "titulacion", expedienteId, "solicitudes-cambio"],
    queryFn: () => api.get<SolicitudCambio[]>(`/titulacion/${expedienteId}/solicitudes-cambio`),
  });
}

export function useRetiros(expedienteId: string) {
  return useQuery({
    queryKey: ["expedientes", "titulacion", expedienteId, "retiros"],
    queryFn: () => api.get<RetiroIntegrante[]>(`/titulacion/${expedienteId}/retiros`),
  });
}

export function sugerirPresidente(expedienteId: string, miembros: string[]) {
  return api.get<{ presidente_sugerido_id: string | null }>(`/titulacion/${expedienteId}/jurado`, {
    miembros: miembros.join(","),
  });
}

export const operacionesTitulacion = {
  crearProyecto: (datos: NuevoProyecto) => api.post<ExpedienteDetalle>("/titulacion/expedientes", datos),
  nominarJurado: ({
    expedienteId,
    acto,
    miembros,
    presidente_id,
    justificacion_contratados,
  }: {
    expedienteId: string;
    acto: FormData;
    miembros: string[];
    presidente_id: string;
    justificacion_contratados: string;
  }) =>
    api
      .postFormulario<{ id: string }>(`/expedientes/${expedienteId}/documentos`, acto)
      .then((documento) =>
        api.put<unknown>(`/titulacion/${expedienteId}/jurado`, {
          miembros,
          presidente_id,
          acto_nominacion_id: documento.id,
          justificacion_contratados,
        }),
      ),
  programar: ({ expedienteId, fecha_hora, lugar, preside_id }: { expedienteId: string; fecha_hora: string; lugar: string; preside_id: string }) =>
    api.post<Sustentacion>(`/titulacion/${expedienteId}/sustentaciones`, { fecha_hora, lugar, preside_id }),
  publicar: (sustentacionId: string) => api.post<Sustentacion>(`/titulacion/sustentaciones/${sustentacionId}/publicar`),
  suspender: ({ sustentacionId, motivo, nueva_fecha_hora }: { sustentacionId: string; motivo: string; nueva_fecha_hora: string }) =>
    api.post<Sustentacion>(`/titulacion/sustentaciones/${sustentacionId}/suspender`, { motivo, nueva_fecha_hora }),
  calificar: ({ sustentacionId, nota }: { sustentacionId: string; nota: number }) =>
    api.put<Sustentacion>(`/titulacion/sustentaciones/${sustentacionId}/calificaciones`, { nota }),
  cerrar: ({ sustentacionId, con_observaciones }: { sustentacionId: string; con_observaciones: boolean }) =>
    api.post<Sustentacion>(`/titulacion/sustentaciones/${sustentacionId}/cerrar`, { con_observaciones }),
  iniciarTramiteTitulo: (expedienteId: string) => api.post<ExpedienteDetalle>(`/titulacion/${expedienteId}/tramite-titulo`),
  solicitarCambio: ({ expedienteId, ...cuerpo }: { expedienteId: string; tipo: string; miembro_id?: string; justificacion: string }) =>
    api.post<SolicitudCambio>(`/titulacion/${expedienteId}/solicitudes-cambio`, cuerpo),
  registrarOriginalidad: ({ expedienteId, ...cuerpo }: { expedienteId: string; trabajo: string; documento_id: string }) =>
    api.post<{ verificacion_externa: string | null }>(`/titulacion/${expedienteId}/originalidad`, cuerpo),
  registrarRetiro: ({ expedienteId, archivo, ...cuerpo }: { expedienteId: string; integrante_id: string; motivo: string; archivo?: File }) => {
    if (!archivo) return api.post<RetiroIntegrante>(`/titulacion/${expedienteId}/retiros`, cuerpo);
    const formulario = new FormData();
    formulario.set("integrante_id", cuerpo.integrante_id);
    formulario.set("motivo", cuerpo.motivo);
    formulario.set("archivo", archivo);
    return api.postFormulario<RetiroIntegrante>(`/titulacion/${expedienteId}/retiros`, formulario);
  },
  resolverRetiro: ({ expedienteId, retiroId, documento }: { expedienteId: string; retiroId: string; documento: FormData }) =>
    api
      .postFormulario<{ id: string }>(`/expedientes/${expedienteId}/documentos`, documento)
      .then((d) => api.post<RetiroIntegrante>(`/titulacion/retiros/${retiroId}/resolucion`, { documento_id: d.id })),
};

/** Fecha local del campo datetime-local → ISO con la zona de Lima (UTC−5, sin horario de verano). */
export function isoLima(valor: string): string {
  return `${valor}:00-05:00`;
}
