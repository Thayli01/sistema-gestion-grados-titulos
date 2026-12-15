// Tareas programadas (T123; research R7): última ejecución de revisar_plazos, que el servicio
// `programador` ejecuta cada hora. Advierte si no hay una ejecución exitosa en las últimas 3 horas.
// La tarea solo registra alertas y notificaciones: nunca cambia el estado de un expediente.

import { useQuery } from "@tanstack/react-query";

import { api } from "../../../api/cliente";
import { EncabezadoPagina } from "../../../compartido/EncabezadoPagina";
import { fechaHora } from "../../../compartido/formato";
import { Alerta } from "../../../compartido/formulario/Campos";

interface Ejecucion {
  tarea: string;
  inicio: string;
  fin: string | null;
  estado: "EXITOSA" | "FALLIDA" | "OMITIDA_EN_CURSO" | "EN_CURSO";
  alertas_registradas: number;
  notificaciones_creadas: number;
  error: string | null;
}

interface UltimaEjecucion {
  ultima: Ejecucion | null;
  ultima_exitosa: Ejecucion | null;
  advertencia: boolean;
}

const ESTADO: Record<string, { texto: string; clase: string }> = {
  EXITOSA: { texto: "Exitosa", clase: "etiqueta--ok" },
  FALLIDA: { texto: "Fallida", clase: "etiqueta--vencida" },
  OMITIDA_EN_CURSO: { texto: "Omitida: otra ejecución estaba en curso", clase: "etiqueta--pendiente" },
  EN_CURSO: { texto: "En curso", clase: "etiqueta--pendiente" },
};

function Datos({ e }: { e: Ejecucion }) {
  return (
    <dl className="datos-clave">
      <div>
        <dt>Inicio</dt>
        <dd>{fechaHora(e.inicio)}</dd>
      </div>
      <div>
        <dt>Fin</dt>
        <dd>{e.fin ? fechaHora(e.fin) : "—"}</dd>
      </div>
      <div>
        <dt>Estado</dt>
        <dd>
          <span className={`etiqueta ${ESTADO[e.estado]?.clase ?? ""}`}>{ESTADO[e.estado]?.texto ?? e.estado}</span>
        </dd>
      </div>
      <div>
        <dt>Alertas registradas</dt>
        <dd>{e.alertas_registradas}</dd>
      </div>
      <div>
        <dt>Notificaciones creadas</dt>
        <dd>{e.notificaciones_creadas}</dd>
      </div>
      {e.error && (
        <div>
          <dt>Error</dt>
          <dd>{e.error}</dd>
        </div>
      )}
    </dl>
  );
}

export function Tareas() {
  const consulta = useQuery({
    queryKey: ["admin", "tareas", "revisar-plazos"],
    queryFn: () => api.get<UltimaEjecucion>("/admin/tareas/revisar-plazos/ultima-ejecucion"),
    refetchInterval: 60_000,
  });
  const d = consulta.data;

  return (
    <>
      <EncabezadoPagina
        titulo="Tareas programadas"
        descripcion="Revisión de plazos: se ejecuta cada hora, registra alertas por vencer y vencidas y notifica a los responsables. Nunca cambia el estado de un expediente."
      />
      {consulta.isPending && <p role="status">Cargando…</p>}
      {consulta.isError && <Alerta>{consulta.error.message}</Alerta>}
      {d?.advertencia && (
        <Alerta>No hay una revisión de plazos exitosa en las últimas 3 horas. Revise el servicio programador.</Alerta>
      )}
      {d && (
        <section className="seccion" aria-labelledby="revisar-plazos">
          <h2 id="revisar-plazos">Revisión de plazos (revisar_plazos)</h2>
          <div className="tarjeta" aria-label="Última ejecución" role="group">
            <h3>Última ejecución</h3>
            {d.ultima ? <Datos e={d.ultima} /> : <p>Todavía no se ha ejecutado.</p>}
          </div>
          {d.ultima_exitosa && d.ultima_exitosa.inicio !== d.ultima?.inicio && (
            <div className="tarjeta" aria-label="Última ejecución exitosa" role="group">
              <h3>Última ejecución exitosa</h3>
              <Datos e={d.ultima_exitosa} />
            </div>
          )}
        </section>
      )}
    </>
  );
}
