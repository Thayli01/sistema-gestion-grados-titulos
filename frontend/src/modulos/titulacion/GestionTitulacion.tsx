// Solicitudes de cambio de asesor o de jurado (Art. 18, 33), verificación de originalidad
// (Art. 21, 30) y retiro de integrante (Art. 23). Todo se lee y se registra con la API, que
// valida roles y reglas. Ninguna de estas pantallas decide por la autoridad: los cambios solo se
// aplican con el acto resolutivo, y el retiro no cambia el trámite.

import { useId, useState, type FormEvent } from "react";

import { ErrorApi, urlArchivo, type ExpedienteDetalle } from "../../api/cliente";
import { fecha, fechaHora } from "../../compartido/formato";
import { Alerta, Aviso } from "../../compartido/formulario/Campos";
import { operaciones, useOperacion } from "../expedientes/consultas";
import {
  operacionesTitulacion as op,
  useDocentes,
  useRetiros,
  useSolicitudesCambio,
  type ProyectoTesis,
  type SolicitudCambio,
} from "./consultas";

const FASES_CAMBIO = ["EN_PROYECTO", "EN_EJECUCION", "EN_SUSTENTACION"];
const ESTADO_SOLICITUD: Record<string, { texto: string; clase: string }> = {
  PENDIENTE: { texto: "Pendiente de acto resolutivo", clase: "etiqueta--pendiente" },
  RESUELTA_FAVORABLE: { texto: "Resuelta: favorable", clase: "etiqueta--ok" },
  RESUELTA_DESFAVORABLE: { texto: "Resuelta: desfavorable", clase: "etiqueta--vencida" },
};
const TRABAJOS = [
  { trabajo: "PROYECTO_TESIS", requisito: "PROY_DOCUMENTO", nombre: "Proyecto de tesis" },
  { trabajo: "TESIS", requisito: "TES_DOCUMENTO", nombre: "Tesis" },
];

function texto(problema: unknown): string {
  if (problema instanceof ErrorApi) return [problema.message, ...Object.values(problema.campos).flat()].join(" ");
  return "No se pudo completar la operación.";
}

/** Campos del documento emitido (número, fecha y archivo) con el que se registra un acto. */
function CamposDocumento({ id }: { id: string }) {
  return (
    <>
      <div className="campo">
        <label htmlFor={`${id}-num`}>N.° del documento</label>
        <input id={`${id}-num`} name="numero" />
      </div>
      <div className="campo">
        <label htmlFor={`${id}-fec`}>Fecha de emisión</label>
        <input id={`${id}-fec`} name="fecha_emision" type="date" />
      </div>
      <div className="campo">
        <label htmlFor={`${id}-arch`}>Archivo del documento</label>
        <input id={`${id}-arch`} name="archivo" type="file" accept="application/pdf,image/jpeg,image/png" />
      </div>
    </>
  );
}

function documentoDe(f: HTMLFormElement): FormData | null {
  const valor = (n: string) => (f.elements.namedItem(n) as HTMLInputElement).value.trim();
  const archivo = (f.elements.namedItem("archivo") as HTMLInputElement).files?.[0];
  if (!valor("numero") || !valor("fecha_emision") || !archivo) return null;
  const datos = new FormData();
  datos.set("clase", "RESOLUCION");
  datos.set("numero", valor("numero"));
  datos.set("fecha_emision", valor("fecha_emision"));
  datos.set("archivo", archivo);
  return datos;
}

// --- Solicitudes de cambio ------------------------------------------------------------------

export function SeccionCambios({ detalle, proyecto, rol }: { detalle: ExpedienteDetalle; proyecto: ProyectoTesis; rol: string }) {
  const expedienteId = detalle.id ?? "";
  const solicitudes = useSolicitudesCambio(expedienteId);
  const enFase = FASES_CAMBIO.includes(detalle.estado ?? "");
  const puedeSolicitar = enFase && (rol === "ESTUDIANTE" || rol === "ASESOR");
  const resuelve = rol === "DECANO" || rol === "PERSONAL_ADMINISTRATIVO";
  const lista = solicitudes.data ?? [];
  if (!puedeSolicitar && lista.length === 0) return null;

  return (
    <section className="seccion" aria-labelledby="cambios">
      <h2 id="cambios">Solicitudes de cambio de asesor o jurado</h2>
      <p className="campo__ayuda">El cambio solo se hace efectivo cuando se registra el acto resolutivo correspondiente (Art. 18, 33).</p>
      {solicitudes.isError && <Alerta>{solicitudes.error.message}</Alerta>}
      {lista.length > 0 && (
        <ul className="lista-requisitos" aria-label="Solicitudes de cambio">
          {lista.map((s) => (
            <li key={s.id} className="tarjeta requisito">
              <div className="requisito__cabecera">
                <h3>{s.tipo === "ASESOR" ? "Cambio de asesor" : `Cambio de miembro del jurado: ${s.miembro ?? ""}`}</h3>
                <span className={`etiqueta ${ESTADO_SOLICITUD[s.estado]?.clase ?? ""}`}>{ESTADO_SOLICITUD[s.estado]?.texto ?? s.estado}</span>
              </div>
              <p>{s.justificacion}</p>
              <p className="campo__ayuda">
                Solicitada por {s.solicitante} el {fechaHora(s.creada_en)}
                {s.reemplazo ? ` · Docente designado: ${s.reemplazo}` : ""}
              </p>
              {resuelve && s.estado === "PENDIENTE" && <FormularioResolucion expedienteId={expedienteId} solicitud={s} />}
            </li>
          ))}
        </ul>
      )}
      {puedeSolicitar && <FormularioSolicitud expedienteId={expedienteId} proyecto={proyecto} rol={rol} />}
    </section>
  );
}

function FormularioSolicitud({ expedienteId, proyecto, rol }: { expedienteId: string; proyecto: ProyectoTesis; rol: string }) {
  const id = useId();
  const solicitar = useOperacion(op.solicitarCambio);
  const [tipo, setTipo] = useState("ASESOR");
  const [error, setError] = useState<string | null>(null);
  const [hecho, setHecho] = useState(false);
  const miembros = (proyecto.jurado?.miembros ?? []).filter((m) => !m.es_asesor);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const justificacion = (f.elements.namedItem("justificacion") as HTMLTextAreaElement).value.trim();
    const miembro = tipo === "MIEMBRO_JURADO" ? (f.elements.namedItem("miembro") as HTMLSelectElement).value : "";
    if (justificacion.length < 20 || (tipo === "MIEMBRO_JURADO" && !miembro)) {
      setError("Escriba la justificación (al menos 20 caracteres) y, si es un cambio de jurado, elija el miembro.");
      return;
    }
    setError(null);
    setHecho(false);
    try {
      await solicitar.mutateAsync({ expedienteId, tipo, justificacion, ...(miembro ? { miembro_id: miembro } : {}) });
      f.reset();
      setHecho(true);
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <form className="tarjeta" onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
      <h3 id={`${id}-t`}>{rol === "ASESOR" ? "Renunciar a la asesoría (Art. 33)" : "Solicitar un cambio"}</h3>
      {error && <Alerta>{error}</Alerta>}
      {hecho && <Aviso>Solicitud registrada. Se resolverá con el acto resolutivo.</Aviso>}
      <div className="rejilla-campos">
        {rol === "ESTUDIANTE" && (
          <div className="campo">
            <label htmlFor={`${id}-tipo`}>Tipo de cambio</label>
            <select id={`${id}-tipo`} value={tipo} onChange={(e) => setTipo(e.target.value)}>
              <option value="ASESOR">Cambio de asesor (Art. 33)</option>
              {miembros.length > 0 && <option value="MIEMBRO_JURADO">Cambio de miembro del jurado (Art. 18)</option>}
            </select>
          </div>
        )}
        {tipo === "MIEMBRO_JURADO" && (
          <div className="campo">
            <label htmlFor={`${id}-miembro`}>Miembro del jurado</label>
            <select id={`${id}-miembro`} name="miembro" defaultValue="">
              <option value="">Elija el miembro</option>
              {miembros.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.nombre}
                </option>
              ))}
            </select>
          </div>
        )}
        <div className="campo">
          <label htmlFor={`${id}-just`}>Justificación</label>
          <textarea id={`${id}-just`} name="justificacion" />
        </div>
      </div>
      <button type="submit" disabled={solicitar.isPending}>
        {solicitar.isPending ? "Registrando…" : "Registrar solicitud"}
      </button>
    </form>
  );
}

function FormularioResolucion({ expedienteId, solicitud }: { expedienteId: string; solicitud: SolicitudCambio }) {
  const id = useId();
  const decidir = useOperacion(operaciones.decidir);
  const docentes = useDocentes();
  const [resultado, setResultado] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const documento = documentoDe(f);
    const docente = resultado === "FAVORABLE" ? (f.elements.namedItem("docente") as HTMLSelectElement).value : "";
    if (!resultado || !documento || (resultado === "FAVORABLE" && !docente)) {
      setError("Indique el resultado, el docente designado (si es favorable) y el acto resolutivo con su número, fecha y archivo.");
      return;
    }
    const justificacion = resultado === "FAVORABLE" ? (f.elements.namedItem("justificacion") as HTMLTextAreaElement).value.trim() : "";
    setError(null);
    try {
      await decidir.mutateAsync({
        id: expedienteId,
        tipo: "RESOLUCION_CAMBIO",
        resultado,
        documento,
        adicionales: {
          solicitud_cambio_id: solicitud.id,
          ...(docente ? { nuevo_docente_id: docente } : {}),
          ...(justificacion ? { justificacion_contratados: justificacion } : {}),
        },
      });
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <form onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
      <h4 id={`${id}-t`}>Registrar el acto resolutivo</h4>
      {error && <Alerta>{error}</Alerta>}
      <div className="rejilla-campos">
        <div className="campo">
          <label htmlFor={`${id}-res`}>Resultado</label>
          <select id={`${id}-res`} value={resultado} onChange={(e) => setResultado(e.target.value)}>
            <option value="">Elija el resultado</option>
            <option value="FAVORABLE">Favorable</option>
            <option value="DESFAVORABLE">Desfavorable</option>
          </select>
        </div>
        {resultado === "FAVORABLE" && (
          <>
            <div className="campo">
              <label htmlFor={`${id}-doc`}>{solicitud.tipo === "ASESOR" ? "Nuevo asesor designado" : "Nuevo miembro designado"}</label>
              <select id={`${id}-doc`} name="docente" defaultValue="">
                <option value="">Elija un docente</option>
                {(docentes.data ?? []).map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.nombre}
                    {d.verificacion ? ` — ${d.verificacion.categoria.toLowerCase()}, ${d.verificacion.condicion.toLowerCase()}` : ""}
                  </option>
                ))}
              </select>
            </div>
            <div className="campo">
              <label htmlFor={`${id}-just`}>Justificación si queda un docente contratado en el jurado (Art. 20)</label>
              <textarea id={`${id}-just`} name="justificacion" />
            </div>
          </>
        )}
        <CamposDocumento id={id} />
      </div>
      <button type="submit" disabled={decidir.isPending}>
        {decidir.isPending ? "Registrando…" : "Registrar acto resolutivo"}
      </button>
    </form>
  );
}

// --- Originalidad ---------------------------------------------------------------------------

export function SeccionOriginalidad({ detalle, proyecto, rol }: { detalle: ExpedienteDetalle; proyecto: ProyectoTesis; rol: string }) {
  const id = useId();
  const registrar = useOperacion(op.registrarOriginalidad);
  const [error, setError] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const puedeRegistrar = rol === "ASESOR" || rol === "PERSONAL_ADMINISTRATIVO";
  const documentos = TRABAJOS.map((t) => ({
    ...t,
    documento: (detalle.requisitos ?? []).find((r) => r.codigo === t.requisito && r.documento?.id)?.documento,
  }));
  const resultados = TRABAJOS.filter((t) => proyecto.originalidad?.[t.trabajo]);
  if (!puedeRegistrar && resultados.length === 0) return null;

  async function analizar(trabajo: string, documentoId: string) {
    setError(null);
    setAviso(null);
    try {
      const r = await registrar.mutateAsync({ expedienteId: detalle.id ?? "", trabajo, documento_id: documentoId });
      if (r.verificacion_externa === "NO_DISPONIBLE") setAviso("El servicio de originalidad no respondió. El análisis queda pendiente; puede reintentarlo más tarde.");
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <section className="seccion" aria-labelledby={`${id}-t`}>
      <h2 id={`${id}-t`}>Verificación de originalidad</h2>
      <p className="campo__ayuda">
        Se registra el porcentaje de similitud y la constancia del servicio (Art. 21). El sistema no lo califica: el umbral lo fija el Reglamento de
        originalidad, que no está disponible (aspecto normativo 19).
      </p>
      {error && <Alerta>{error}</Alerta>}
      {aviso && <Aviso>{aviso}</Aviso>}
      <ul className="tarjeta lista-roles" aria-label="Resultados de originalidad">
        {documentos.map((t) => {
          const r = proyecto.originalidad?.[t.trabajo];
          return (
            <li key={t.trabajo}>
              <span>
                {t.nombre}:{" "}
                {r ? (
                  <>
                    {r.porcentaje_similitud.toLocaleString("es-PE")} % de similitud · {fecha(r.registrado_en)} ·{" "}
                    <a href={r.constancia_url} target="_blank" rel="noreferrer">
                      constancia {r.analisis_id}
                    </a>
                  </>
                ) : t.documento ? (
                  "sin análisis registrado"
                ) : (
                  "el documento aún no se ha presentado"
                )}
              </span>
              {puedeRegistrar && t.documento?.id && (
                <button type="button" className="secundario" disabled={registrar.isPending} onClick={() => void analizar(t.trabajo, t.documento?.id ?? "")}>
                  {r ? "Analizar de nuevo" : "Registrar análisis"}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

// --- Retiro de integrante -------------------------------------------------------------------

export function SeccionRetiros({ detalle, proyecto, rol }: { detalle: ExpedienteDetalle; proyecto: ProyectoTesis; rol: string }) {
  const id = useId();
  const expedienteId = detalle.id ?? "";
  const retiros = useRetiros(expedienteId);
  const registrar = useOperacion(op.registrarRetiro);
  const [error, setError] = useState<string | null>(null);
  const grupal = (proyecto.integrantes ?? []).length > 1;
  const lista = retiros.data ?? [];
  const puedeRegistrar = grupal && detalle.estado !== "CONCLUIDO" && (rol === "ESTUDIANTE" || rol === "PERSONAL_ADMINISTRATIVO");
  if (!puedeRegistrar && lista.length === 0) return null;
  const pendiente = lista.some((r) => r.estado === "PENDIENTE_RESOLUCION");

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const integrante = (f.elements.namedItem("integrante") as HTMLSelectElement).value;
    const motivo = (f.elements.namedItem("motivo") as HTMLTextAreaElement).value.trim();
    const archivo = (f.elements.namedItem("sustento") as HTMLInputElement).files?.[0];
    if (!integrante || motivo.length < 20) {
      setError("Elija el integrante y describa el motivo (al menos 20 caracteres).");
      return;
    }
    if (!window.confirm("¿Registrar el retiro? Solo se registra para que la Facultad lo resuelva; el trámite no cambia.")) return;
    setError(null);
    try {
      await registrar.mutateAsync({ expedienteId, integrante_id: integrante, motivo, ...(archivo ? { archivo } : {}) });
      f.reset();
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <section className="seccion" aria-labelledby={`${id}-t`}>
      <h2 id={`${id}-t`}>Retiro o cambio de situación de un integrante</h2>
      {pendiente && (
        <div role="status" className="alerta">
          Hay un retiro registrado pendiente de resolución de la Facultad (Art. 23). El sistema no decide la continuidad del trámite.
        </div>
      )}
      {lista.length > 0 && (
        <ul className="lista-requisitos" aria-label="Retiros registrados">
          {lista.map((r) => (
            <li key={r.id} className="tarjeta requisito">
              <div className="requisito__cabecera">
                <h3>{r.integrante}</h3>
                <span className={`etiqueta ${r.estado === "PENDIENTE_RESOLUCION" ? "etiqueta--pendiente" : "etiqueta--ok"}`}>
                  {r.estado === "PENDIENTE_RESOLUCION" ? "Pendiente de resolución" : "Resolución registrada"}
                </span>
              </div>
              <p>{r.motivo}</p>
              {r.sustento_id && (
                <p>
                  <a href={urlArchivo(r.sustento_id)} target="_blank" rel="noreferrer">
                    Ver documento de sustento
                  </a>
                </p>
              )}
              <p className="campo__ayuda">
                Registrado el {fechaHora(r.registrado_en)}
                {r.resolucion ? ` · Resolución ${r.resolucion.numero}${r.resolucion.fecha_emision ? ` del ${fecha(r.resolucion.fecha_emision)}` : ""} (su aplicación no es automática)` : ""}
              </p>
              {rol === "PERSONAL_ADMINISTRATIVO" && r.estado === "PENDIENTE_RESOLUCION" && <FormularioResolucionRetiro expedienteId={expedienteId} retiroId={r.id} />}
            </li>
          ))}
        </ul>
      )}
      {puedeRegistrar && (
        <form className="tarjeta" onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-f`}>
          <h3 id={`${id}-f`}>Registrar un retiro</h3>
          {error && <Alerta>{error}</Alerta>}
          <div className="rejilla-campos">
            <div className="campo">
              <label htmlFor={`${id}-int`}>Integrante</label>
              <select id={`${id}-int`} name="integrante" defaultValue="">
                <option value="">Elija el integrante</option>
                {proyecto.integrantes.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.nombre} ({i.codigo})
                  </option>
                ))}
              </select>
            </div>
            <div className="campo">
              <label htmlFor={`${id}-mot`}>Motivo</label>
              <textarea id={`${id}-mot`} name="motivo" />
            </div>
            <div className="campo">
              <label htmlFor={`${id}-sus`}>Documento de sustento (opcional; PDF, JPG o PNG)</label>
              <input id={`${id}-sus`} name="sustento" type="file" accept="application/pdf,image/jpeg,image/png" />
            </div>
          </div>
          <button type="submit" disabled={registrar.isPending}>
            {registrar.isPending ? "Registrando…" : "Registrar retiro"}
          </button>
        </form>
      )}
    </section>
  );
}

function FormularioResolucionRetiro({ expedienteId, retiroId }: { expedienteId: string; retiroId: string }) {
  const id = useId();
  const resolver = useOperacion(op.resolverRetiro);
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const documento = documentoDe(evento.currentTarget);
    if (!documento) {
      setError("Adjunte la resolución de la Facultad con su número, fecha y archivo.");
      return;
    }
    setError(null);
    try {
      await resolver.mutateAsync({ expedienteId, retiroId, documento });
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <form onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
      <h4 id={`${id}-t`}>Registrar la resolución de la Facultad</h4>
      <p className="campo__ayuda">Solo se adjunta el documento: sus consecuencias no se aplican de forma automática.</p>
      {error && <Alerta>{error}</Alerta>}
      <div className="rejilla-campos">
        <CamposDocumento id={id} />
      </div>
      <button type="submit" disabled={resolver.isPending}>
        {resolver.isPending ? "Registrando…" : "Registrar resolución"}
      </button>
    </form>
  );
}
