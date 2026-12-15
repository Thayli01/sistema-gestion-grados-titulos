// Requisitos del expediente (T072; FR-005, FR-009): estado de cada uno, carga de la copia
// digital y, en los que se verifican con un servicio externo, número de recibo, estado de la
// verificación y reintento (quickstart V20).

import { useId, useState, type FormEvent } from "react";

import { ErrorApi, urlArchivo, type Requisito } from "../../api/cliente";
import { Alerta } from "../../compartido/formulario/Campos";
import { operaciones, useOperacion } from "../expedientes/consultas";

const VERIFICACION: Record<string, { texto: string; clase: string }> = {
  PENDIENTE: { texto: "Verificación pendiente", clase: "etiqueta--pendiente" },
  VERIFICADO: { texto: "Verificado", clase: "etiqueta--ok" },
  RECHAZADO: { texto: "Rechazado por el servicio", clase: "etiqueta--vencida" },
  NO_DISPONIBLE: { texto: "Servicio no disponible: reintente", clase: "etiqueta--pendiente" },
};
// Documento del proyecto o de la tesis enviado al servicio de originalidad (Art. 21): el
// resultado se registra sin calificarlo (spec, aspecto 19), así que no se muestra "Verificado".
const ORIGINALIDAD: Record<string, { texto: string; clase: string }> = {
  VERIFICADO: { texto: "Análisis de originalidad registrado", clase: "etiqueta--ok" },
  NO_DISPONIBLE: { texto: "Análisis de originalidad pendiente: servicio no disponible", clase: "etiqueta--pendiente" },
  PENDIENTE: { texto: "Análisis de originalidad pendiente", clase: "etiqueta--pendiente" },
};

function CargaRequisito({ expedienteId, requisito }: { expedienteId: string; requisito: Requisito }) {
  const id = useId();
  const adjuntar = useOperacion(operaciones.adjuntar);
  const [error, setError] = useState<string | null>(null);
  const externo = requisito.tipo_dato === "VERIFICACION_EXTERNA";
  // Art. 10 c) y d): se consignan como dato; no se adjunta archivo.
  const esDato = requisito.tipo_dato === "DATO";

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setError(null);
    const formulario = evento.currentTarget;
    const archivo = (formulario.elements.namedItem("archivo") as HTMLInputElement | null)?.files?.[0];
    const recibo = (formulario.elements.namedItem("numero_recibo") as HTMLInputElement | null)?.value.trim();
    const valor = (formulario.elements.namedItem("valor") as HTMLInputElement | null)?.value.trim();
    if (esDato && !valor) {
      setError("Escriba el dato que se consigna.");
      return;
    }
    if (!esDato && !archivo) {
      setError("Elija el archivo PDF o la imagen del requisito.");
      return;
    }
    if (externo && !recibo) {
      setError("Escriba el número de recibo.");
      return;
    }
    const datos = new FormData();
    datos.set("clase", "REQUISITO");
    datos.set("tipo_requisito", requisito.codigo ?? "");
    if (requisito.subproceso_id) datos.set("subproceso_id", requisito.subproceso_id);
    if (archivo) datos.set("archivo", archivo);
    if (externo) datos.set("datos", JSON.stringify({ numero_recibo: recibo }));
    if (esDato) datos.set("datos", JSON.stringify({ valor }));
    try {
      await adjuntar.mutateAsync({ id: expedienteId, datos });
      formulario.reset();
    } catch (problema) {
      setError(problema instanceof ErrorApi ? [problema.message, ...Object.values(problema.campos).flat()].join(" ") : "No se pudo adjuntar.");
    }
  }

  return (
    <form onSubmit={(e) => void enviar(e)} className="acciones" aria-label={`${esDato ? "Consignar" : "Adjuntar"} ${requisito.articulo ?? requisito.codigo}`}>
      {error && <Alerta>{error}</Alerta>}
      {externo && (
        <>
          <label htmlFor={`${id}-recibo`}>N.° de recibo</label>
          <input id={`${id}-recibo`} name="numero_recibo" />
        </>
      )}
      {esDato ? (
        <>
          <label htmlFor={`${id}-valor`}>{requisito.cumplido ? "Corregir el dato" : "Dato que consigna"}</label>
          <input id={`${id}-valor`} name="valor" />
        </>
      ) : (
        <>
          <label htmlFor={`${id}-archivo`}>{requisito.cumplido ? "Reemplazar archivo" : "Archivo (PDF, JPG o PNG)"}</label>
          <input id={`${id}-archivo`} name="archivo" type="file" accept="application/pdf,image/jpeg,image/png" />
        </>
      )}
      <button type="submit" disabled={adjuntar.isPending}>
        {adjuntar.isPending ? "Guardando…" : esDato ? "Consignar" : "Adjuntar"}
      </button>
    </form>
  );
}

function Verificacion({ requisito, puedeReintentar }: { requisito: Requisito; puedeReintentar: boolean }) {
  const reintentar = useOperacion(operaciones.reintentar);
  const [error, setError] = useState<string | null>(null);
  const estado = requisito.documento?.verificacion_externa;
  if (!estado) return null;
  const info = (requisito.tipo_dato === "VERIFICACION_EXTERNA" ? VERIFICACION : ORIGINALIDAD)[estado];
  return (
    <>
      <span className={`etiqueta ${info?.clase ?? ""}`}>{info?.texto ?? estado}</span>
      {puedeReintentar && (estado === "PENDIENTE" || estado === "NO_DISPONIBLE") && (
        <button
          type="button"
          className="secundario"
          disabled={reintentar.isPending}
          onClick={() => {
            setError(null);
            reintentar.mutateAsync(requisito.documento?.id ?? "").catch((e: unknown) => setError(e instanceof Error ? e.message : "No se pudo verificar."));
          }}
        >
          {estado === "PENDIENTE" ? "Verificar ahora" : "Reintentar verificación"}
        </button>
      )}
      {error && <Alerta>{error}</Alerta>}
    </>
  );
}

export function Requisitos({
  expedienteId,
  requisitos,
  editable,
  fase,
}: {
  expedienteId: string;
  requisitos: Requisito[];
  /** Si el estudiante puede presentar el requisito (por subproceso en la titulación). */
  editable: boolean | ((requisito: Requisito) => boolean);
  /** Nombre de la fase del requisito, cuando el expediente tiene subprocesos. */
  fase?: (requisito: Requisito) => string | undefined;
}) {
  const puedeEditar = (r: Requisito) => (typeof editable === "function" ? editable(r) : editable);
  const faltan = requisitos.filter((r) => r.obligatorio && !r.cumplido && puedeEditar(r));
  return (
    <section aria-labelledby="requisitos" className="seccion">
      <h2 id="requisitos">Requisitos</h2>
      {faltan.length > 0 && (
        <p role="status">
          Faltan {faltan.length} requisito(s) obligatorio(s): {faltan.map((r) => r.articulo ?? r.codigo).join(", ")}.
        </p>
      )}
      <ul className="lista-requisitos">
        {requisitos.map((requisito) => (
          <li key={`${requisito.subproceso_id ?? ""}-${requisito.codigo}`} className="tarjeta requisito">
            <div className="requisito__cabecera">
              <h3>
                {fase?.(requisito) ? `${fase(requisito)} · ` : ""}
                {requisito.articulo} {requisito.obligatorio ? "" : "(opcional)"}
              </h3>
              {requisito.cumplido && requisito.validacion_pendiente ? (
                <span className="etiqueta etiqueta--pendiente">Presentado · pendiente de validación</span>
              ) : requisito.cumplido ? (
                <span className="etiqueta etiqueta--ok">Presentado</span>
              ) : (
                <span className="etiqueta etiqueta--vencida">Falta</span>
              )}
            </div>
            <p>{requisito.descripcion}</p>
            {requisito.validacion_pendiente && (
              <p className="campo__ayuda" role="note">
                {requisito.validacion_pendiente}
              </p>
            )}
            <div className="acciones">
              {requisito.tipo_dato === "DATO" && requisito.documento?.datos && (
                <span>Consignado: {String((requisito.documento.datos as Record<string, unknown>).valor ?? "")}</span>
              )}
              {requisito.documento?.id && requisito.documento.nombre_archivo && (
                <a href={urlArchivo(requisito.documento.id)} target="_blank" rel="noreferrer">
                  Ver {requisito.documento.nombre_archivo ?? "archivo"}
                </a>
              )}
              <Verificacion requisito={requisito} puedeReintentar={puedeEditar(requisito)} />
            </div>
            {puedeEditar(requisito) && <CargaRequisito expedienteId={expedienteId} requisito={requisito} />}
          </li>
        ))}
      </ul>
    </section>
  );
}
