// Notificaciones del usuario (T048; FR-024) contra la API real. El contador se vuelve a leer cada
// minuto y al volver a la ventana; las crean el backend (eventos) y `revisar_plazos` (alertas).

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, type Esquemas } from "../../api/cliente";

export type Notificacion = Esquemas["Notificacion"];

const CLAVE = ["notificaciones"] as const;

export function useNotificaciones(soloNoLeidas = false) {
  return useQuery({
    queryKey: [...CLAVE, soloNoLeidas ? "no-leidas" : "todas"],
    queryFn: () => api.get<Notificacion[]>("/notificaciones", soloNoLeidas ? { no_leidas: true } : undefined),
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
  });
}

export function useMarcarLeida() {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.post<void>(`/notificaciones/${id}/leer`),
    onSuccess: () => cliente.invalidateQueries({ queryKey: CLAVE }),
  });
}

export const NOMBRE_TIPO_NOTIFICACION: Record<string, string> = {
  ETAPA_ASIGNADA: "Etapa",
  OBSERVACION: "Observación",
  DECISION: "Decisión",
  POR_VENCER: "Plazo por vencer",
  VENCIDO: "Plazo vencido",
  SOLICITUD_CAMBIO: "Solicitud de cambio",
  RETIRO_INTEGRANTE: "Retiro de integrante",
  ORIGINALIDAD: "Originalidad",
};
