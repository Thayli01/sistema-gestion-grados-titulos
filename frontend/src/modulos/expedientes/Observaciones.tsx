// Observaciones pendientes (FR-003): el estudiante las marca como subsanadas con un comentario;
// después presenta la subsanación (acción "Presentar subsanación").

import { useId, useState, type FormEvent } from "react";

import { ErrorApi, type Observacion } from "../../api/cliente";
import { Alerta } from "../../compartido/formulario/Campos";
import { operaciones, useOperacion } from "./consultas";

function Levantar({ observacion }: { observacion: Observacion }) {
  const id = useId();
  const levantar = useOperacion(operaciones.levantar);
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const comentario = (evento.currentTarget.elements.namedItem("comentario") as HTMLInputElement).value.trim();
    setError(null);
    try {
      await levantar.mutateAsync({ observacionId: observacion.id ?? "", comentario });
    } catch (problema) {
      setError(problema instanceof ErrorApi ? problema.message : "No se pudo registrar.");
    }
  }

  return (
    <form onSubmit={(e) => void enviar(e)} className="acciones">
      {error && <Alerta>{error}</Alerta>}
      <label htmlFor={`${id}-c`}>Qué hizo para subsanarla</label>
      <input id={`${id}-c`} name="comentario" />
      <button type="submit" disabled={levantar.isPending}>
        Marcar como subsanada
      </button>
    </form>
  );
}

export function Observaciones({ observaciones, puedeSubsanar }: { observaciones: Observacion[]; puedeSubsanar: boolean }) {
  if (observaciones.length === 0) return null;
  return (
    <section aria-labelledby="observaciones" className="seccion">
      <h2 id="observaciones">Observaciones pendientes</h2>
      <ul>
        {observaciones.map((o) => (
          <li key={o.id} className="tarjeta">
            <p>
              <strong>Ronda {o.ronda}:</strong> {o.texto}
            </p>
            {puedeSubsanar && <Levantar observacion={o} />}
          </li>
        ))}
      </ul>
      {puedeSubsanar && (
        <p className="campo__ayuda">
          Si una observación pide un documento nuevo, cárguelo en Requisitos. Cuando todas estén marcadas, use «Presentar subsanación».
        </p>
      )}
    </section>
  );
}
