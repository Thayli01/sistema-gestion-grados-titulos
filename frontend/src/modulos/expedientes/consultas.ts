// Consultas y operaciones de expedientes contra la API real (núcleo F4 y bachiller).

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, type Documento, type ExpedienteDetalle, type ExpedienteResumen, type FilaBandeja, type Observacion } from "../../api/cliente";

export interface PaginaExpedientes {
  total?: number;
  resultados?: FilaBandeja[];
}

export interface FiltroBandeja {
  procedimiento?: string;
  subproceso?: string;
  estado?: string;
  buscar?: string;
  vencidos?: boolean;
  pagina?: number;
}

export function useExpedientes(filtro: FiltroBandeja = {}) {
  return useQuery({
    queryKey: ["expedientes", "lista", filtro],
    queryFn: () =>
      api.get<PaginaExpedientes>("/expedientes", {
        procedimiento: filtro.procedimiento || undefined,
        subproceso: filtro.subproceso || undefined,
        estado: filtro.estado,
        buscar: filtro.buscar,
        vencidos: filtro.vencidos ? true : undefined,
        pagina: filtro.pagina,
      }),
    placeholderData: (anterior) => anterior,
  });
}

export function useDetalle(id: string) {
  return useQuery({
    queryKey: ["expedientes", "detalle", id],
    queryFn: () => api.get<ExpedienteDetalle>(`/expedientes/${id}`),
  });
}

export interface EventoHistorial {
  fecha_hora?: string;
  evento?: string;
  descripcion?: string;
  rol_activo?: string;
  actor?: string | null;
  etapa?: string | null;
}

export function useHistorial(id: string) {
  return useQuery({
    queryKey: ["expedientes", "historial", id],
    queryFn: () => api.get<EventoHistorial[]>(`/expedientes/${id}/historial`),
  });
}

export function usePendientesRecepcion() {
  return useQuery({
    queryKey: ["expedientes", "pendientes-recepcion"],
    queryFn: () => api.get<ExpedienteResumen[]>("/mesa-partes/pendientes"),
  });
}

/** Tras cualquier cambio, se vuelve a leer todo lo de expedientes (estado, etapas, bandejas). */
function useRefrescar() {
  const cliente = useQueryClient();
  return () => cliente.invalidateQueries({ queryKey: ["expedientes"] });
}

export function useOperacion<A, R>(operar: (argumentos: A) => Promise<R>) {
  const refrescar = useRefrescar();
  return useMutation({ mutationFn: operar, onSuccess: refrescar });
}

export const operaciones = {
  crearSolicitudBachiller: () => api.post<ExpedienteDetalle>("/bachiller/solicitudes"),
  adjuntar: ({ id, datos }: { id: string; datos: FormData }) =>
    api.postFormulario<Documento>(`/expedientes/${id}/documentos`, datos),
  reintentar: (documentoId: string) => api.post<Documento>(`/documentos/${documentoId}/reintentar-verificacion`),
  enviar: ({ id, subproceso_id }: { id: string; subproceso_id?: string | null }) =>
    api.post<void>(`/expedientes/${id}/enviar`, subproceso_id ? { subproceso_id } : {}),
  transitar: ({ id, accion, subproceso_id }: { id: string; accion: string; subproceso_id?: string | null }) =>
    api.post<void>(`/expedientes/${id}/transiciones`, { accion, ...(subproceso_id ? { subproceso_id } : {}) }),
  observar: ({ id, observaciones, subproceso_id }: { id: string; observaciones: string[]; subproceso_id?: string | null }) =>
    api.post<Observacion[]>(`/expedientes/${id}/observaciones`, { observaciones, ...(subproceso_id ? { subproceso_id } : {}) }),
  levantar: ({ observacionId, comentario }: { observacionId: string; comentario: string }) =>
    api.post<Observacion>(`/observaciones/${observacionId}/levantar`, comentario ? { comentario } : {}),
  decidir: async ({
    id,
    tipo,
    resultado,
    documento,
    subproceso_id,
    adicionales = {},
  }: {
    id: string;
    tipo: string;
    resultado: string;
    documento: FormData;
    subproceso_id?: string | null;
    adicionales?: Record<string, unknown>;
  }) => {
    if (subproceso_id) documento.set("subproceso_id", subproceso_id);
    const emitido = await api.postFormulario<Documento>(`/expedientes/${id}/documentos`, documento);
    return api.post<void>(`/expedientes/${id}/decisiones`, {
      tipo,
      resultado,
      documento_id: emitido.id,
      ...(subproceso_id ? { subproceso_id } : {}),
      ...adicionales,
    });
  },
  recibir: (datos: FormData) => api.postFormulario<ExpedienteDetalle>("/mesa-partes/recepciones", datos),
};
