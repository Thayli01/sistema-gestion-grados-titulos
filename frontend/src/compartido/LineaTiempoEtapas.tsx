// Línea de tiempo de etapas (T055; FR-003): completadas, actual y su plazo. Que una etapa esté
// vencida se indica aparte y no cambia su estado (FR-025).

import type { Etapa } from "../api/cliente";
import { fechaHora } from "./formato";

const ESTADO: Record<NonNullable<Etapa["estado"]>, string> = {
  PENDIENTE: "Pendiente",
  EN_CURSO: "En curso",
  OBSERVADA: "Observada",
  COMPLETADA: "Completada",
  ANULADA: "Anulada",
};

export function LineaTiempoEtapas({ etapas }: { etapas: Etapa[] }) {
  if (etapas.length === 0) {
    return <p>Aún no hay etapas registradas.</p>;
  }
  return (
    <ol className="linea-tiempo">
      {etapas.map((etapa) => {
        const actual = etapa.estado === "EN_CURSO" || etapa.estado === "OBSERVADA";
        return (
          <li key={etapa.id} className={`linea-tiempo__etapa linea-tiempo__etapa--${(etapa.estado ?? "").toLowerCase()}`} aria-current={actual ? "step" : undefined}>
            <strong>{etapa.nombre}</strong>
            <span className="etiqueta">{ESTADO[etapa.estado ?? "PENDIENTE"]}</span>
            {etapa.vencida && <span className="etiqueta etiqueta--vencida">Plazo vencido</span>}
            <span className="linea-tiempo__fechas">
              {etapa.inicio && <>Inicio: {fechaHora(etapa.inicio)}. </>}
              {etapa.vence && <>Vence: {fechaHora(etapa.vence)}. </>}
              {etapa.completada_en && <>Completada: {fechaHora(etapa.completada_en)}.</>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
