// Panel del expediente de titulación por tesis (T110, T111; US3, US5, US6). Todo se lee y se
// registra con la API: el backend valida roles, estados y reglas (Art. 14–45, 73–75). Los
// formularios solo se muestran cuando la acción corresponde al rol activo y a la fase actual.

import { useId, useState, type FormEvent } from "react";

import { ErrorApi, type ExpedienteDetalle } from "../../api/cliente";
import { EtiquetaEstado } from "../../compartido/EtiquetaEstado";
import { NOMBRE_SUBPROCESO } from "../../compartido/etiquetas";
import { fecha, fechaHora } from "../../compartido/formato";
import { Alerta, Aviso } from "../../compartido/formulario/Campos";
import { useOperacion } from "../expedientes/consultas";
import {
  isoLima,
  operacionesTitulacion as op,
  sugerirPresidente,
  useDocentes,
  useProyecto,
  type ProyectoTesis,
  type Sustentacion,
} from "./consultas";
import { SeccionCambios, SeccionOriginalidad, SeccionRetiros } from "./GestionTitulacion";

const ENFOQUE: Record<string, string> = { CUALITATIVO: "Cualitativo", CUANTITATIVO: "Cuantitativo", MIXTO: "Mixto" };
const RESULTADO: Record<string, string> = {
  DESAPROBADO: "Desaprobado",
  APROBADO: "Aprobado",
  APROBADO_MENCION_HONROSA: "Aprobado con mención honrosa",
  APROBADO_EXCELENCIA: "Aprobado con excelencia",
};

function texto(problema: unknown): string {
  if (problema instanceof ErrorApi) {
    return [problema.message, ...Object.values(problema.campos).flat()].join(" ");
  }
  return "No se pudo completar la operación.";
}

type Subproceso = NonNullable<ExpedienteDetalle["subprocesos"]>[number];

/** Aspecto normativo 8 (T123): dónde se usan las 48 horas de los Art. 35 y 37. */
function AvisoHoras() {
  return (
    <p className="campo__ayuda" role="note">
      Pendiente de validación normativa (aspecto 8): los Art. 35 y 37 no precisan si las 48 horas son corridas o hábiles. El sistema las cuenta como horas
      corridas.
    </p>
  );
}

interface Props {
  detalle: ExpedienteDetalle;
  rol: string;
  usuarioId: string;
}

export function PanelTitulacion({ detalle, rol, usuarioId }: Props) {
  const proyecto = useProyecto(detalle.id ?? "");
  const subprocesos = detalle.subprocesos ?? [];
  const estadoDe = (tipo: string) => subprocesos.find((s) => s.tipo === tipo && !s.concluido_en)?.estado;

  if (proyecto.isPending) return <p role="status">Cargando el proyecto de tesis…</p>;
  if (proyecto.isError) return <Alerta>{proyecto.error.message}</Alerta>;
  const p = proyecto.data;
  const nominar = (detalle.acciones_disponibles ?? []).some((a) => a.tipo_decision === "NOMINACION_JURADO");
  const sustentacion = estadoDe("SUSTENTACION");
  const miTramite = subprocesos.find((s) => s.tipo === "TRAMITE_TITULO" && s.estado === "BORRADOR");

  return (
    <>
      <section className="seccion" aria-labelledby="proyecto-tesis">
        <h2 id="proyecto-tesis">Proyecto de tesis</h2>
        <div className="tarjeta">
          <dl className="datos-clave">
            <div>
              <dt>Título</dt>
              <dd>{p.titulo}</dd>
            </div>
            <div>
              <dt>Línea de investigación</dt>
              <dd>{p.linea_investigacion}</dd>
            </div>
            <div>
              <dt>Enfoque</dt>
              <dd>{ENFOQUE[p.enfoque] ?? p.enfoque}</dd>
            </div>
            <div>
              <dt>Asesor</dt>
              <dd>{p.asesor}</dd>
            </div>
            <div>
              <dt>Integrantes</dt>
              <dd>{(detalle.integrantes ?? []).join(", ")}</dd>
            </div>
            {p.inscrito_en && (
              <div>
                <dt>Inscrito</dt>
                <dd>{fecha(p.inscrito_en)}</dd>
              </div>
            )}
            {p.url_repositorio && (
              <div>
                <dt>Repositorio</dt>
                <dd>
                  <a href={p.url_repositorio} target="_blank" rel="noreferrer">
                    {p.url_repositorio}
                  </a>
                </dd>
              </div>
            )}
          </dl>
        </div>
      </section>

      <Fases subprocesos={subprocesos} />

      <section className="seccion" aria-labelledby="jurado">
        <h2 id="jurado">Jurado revisor</h2>
        {p.jurado ? (
          <ul className="tarjeta lista-roles">
            {p.jurado.miembros.map((m) => (
              <li key={m.id}>
                <span>{m.nombre}</span>
                <span>
                  {m.cargo === "PRESIDENTE" && <span className="etiqueta etiqueta--ok">Presidente</span>}{" "}
                  {m.es_asesor && <span className="etiqueta">Asesor</span>}
                </span>
              </li>
            ))}
          </ul>
        ) : nominar ? (
          <FormularioNominacion expedienteId={detalle.id ?? ""} asesorId={p.asesor_id} />
        ) : (
          <p>El jurado se nomina cuando Mesa de Partes recibe el proyecto (Art. 16).</p>
        )}
      </section>

      <SeccionCambios detalle={detalle} proyecto={p} rol={rol} />
      <SeccionOriginalidad detalle={detalle} proyecto={p} rol={rol} />
      <SeccionRetiros detalle={detalle} proyecto={p} rol={rol} />

      {(sustentacion || p.sustentaciones.length > 0) && (
        <SeccionSustentacion expedienteId={detalle.id ?? ""} proyecto={p} estado={sustentacion} rol={rol} usuarioId={usuarioId} />
      )}

      {rol === "ESTUDIANTE" && miTramite && <IniciarTramite expedienteId={detalle.id ?? ""} />}
    </>
  );
}

function Fases({ subprocesos }: { subprocesos: Subproceso[] }) {
  if (subprocesos.length === 0) return null;
  return (
    <section className="seccion" aria-labelledby="fases">
      <h2 id="fases">Fases del trámite</h2>
      <ul className="tarjeta lista-roles">
        {subprocesos.map((s) => (
          <li key={s.id}>
            <span>
              {NOMBRE_SUBPROCESO[s.tipo ?? ""] ?? s.tipo}
              {s.integrante ? ` — ${s.integrante}` : ""}
            </span>
            <EtiquetaEstado estado={s.estado} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function FormularioNominacion({ expedienteId, asesorId }: { expedienteId: string; asesorId: string }) {
  const id = useId();
  const docentes = useDocentes();
  const nominar = useOperacion(op.nominarJurado);
  const [miembros, setMiembros] = useState<string[]>([asesorId, "", ""]);
  const [presidente, setPresidente] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [nota, setNota] = useState<string | null>(null);
  const elegidos = miembros.filter(Boolean);
  const nombre = (docente: string) => docentes.data?.find((d) => d.id === docente)?.nombre ?? docente;
  const hayContratados = elegidos.some((m) => docentes.data?.find((d) => d.id === m)?.verificacion?.condicion === "CONTRATADO");

  async function sugerir() {
    setError(null);
    try {
      const r = await sugerirPresidente(expedienteId, elegidos);
      if (r.presidente_sugerido_id) {
        setPresidente(r.presidente_sugerido_id);
        setNota(`Se sugiere como presidente a ${nombre(r.presidente_sugerido_id)} (mayor categoría y antigüedad, Art. 16).`);
      }
    } catch (problema) {
      setError(texto(problema));
    }
  }

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const valor = (n: string) => (f.elements.namedItem(n) as HTMLInputElement | HTMLTextAreaElement).value.trim();
    const archivo = (f.elements.namedItem("archivo") as HTMLInputElement).files?.[0];
    if (elegidos.length !== 3 || !presidente || !valor("numero") || !valor("fecha_emision") || !archivo) {
      setError("Elija los tres miembros y el presidente, y adjunte el acto de nominación con su número y fecha.");
      return;
    }
    const acto = new FormData();
    acto.set("clase", "ACTO_ADMINISTRATIVO");
    acto.set("numero", valor("numero"));
    acto.set("fecha_emision", valor("fecha_emision"));
    acto.set("archivo", archivo);
    setError(null);
    try {
      await nominar.mutateAsync({ expedienteId, acto, miembros: elegidos, presidente_id: presidente, justificacion_contratados: valor("justificacion") });
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <form className="tarjeta" onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
      <h3 id={`${id}-t`}>Registrar la nominación del jurado</h3>
      <p className="campo__ayuda">Tres docentes, entre ellos el asesor (Art. 16). Los contratados requieren justificación (Art. 20).</p>
      {error && <Alerta>{error}</Alerta>}
      {nota && <Aviso>{nota}</Aviso>}
      <div className="rejilla-campos">
        {[0, 1, 2].map((i) => (
          <div className="campo" key={i}>
            <label htmlFor={`${id}-m${i}`}>{i === 0 ? "Miembro 1 (asesor)" : `Miembro ${i + 1}`}</label>
            <select
              id={`${id}-m${i}`}
              value={miembros[i]}
              disabled={i === 0}
              onChange={(e) => setMiembros(miembros.map((m, j) => (j === i ? e.target.value : m)))}
            >
              <option value="">Elija un docente</option>
              {(docentes.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.nombre}
                  {d.verificacion ? ` — ${d.verificacion.categoria.toLowerCase()}, ${d.verificacion.condicion.toLowerCase()}` : ""}
                </option>
              ))}
            </select>
          </div>
        ))}
        <div className="campo">
          <label htmlFor={`${id}-pres`}>Presidente</label>
          <select id={`${id}-pres`} value={presidente} onChange={(e) => setPresidente(e.target.value)}>
            <option value="">Elija el presidente</option>
            {elegidos.map((m) => (
              <option key={m} value={m}>
                {nombre(m)}
              </option>
            ))}
          </select>
          <button type="button" className="boton--secundario" disabled={elegidos.length !== 3} onClick={() => void sugerir()}>
            Sugerir presidente
          </button>
        </div>
        {hayContratados && (
          <div className="campo">
            <label htmlFor={`${id}-just`}>Justificación de docentes contratados</label>
            <textarea id={`${id}-just`} name="justificacion" />
          </div>
        )}
        <div className="campo">
          <label htmlFor={`${id}-num`}>N.° del acto de nominación</label>
          <input id={`${id}-num`} name="numero" />
        </div>
        <div className="campo">
          <label htmlFor={`${id}-fec`}>Fecha de emisión</label>
          <input id={`${id}-fec`} name="fecha_emision" type="date" />
        </div>
        <div className="campo">
          <label htmlFor={`${id}-arch`}>Archivo del acto</label>
          <input id={`${id}-arch`} name="archivo" type="file" accept="application/pdf,image/jpeg,image/png" />
        </div>
      </div>
      {!hayContratados && <input type="hidden" name="justificacion" value="" />}
      <button type="submit" disabled={nominar.isPending}>
        {nominar.isPending ? "Verificando docentes…" : "Registrar nominación"}
      </button>
    </form>
  );
}

function SeccionSustentacion({
  expedienteId,
  proyecto,
  estado,
  rol,
  usuarioId,
}: {
  expedienteId: string;
  proyecto: ProyectoTesis;
  estado: string | undefined;
  rol: string;
  usuarioId: string;
}) {
  const [avisos, setAvisos] = useState<string[]>([]);
  const actual = proyecto.sustentaciones.find((s) => s.estado === "PROGRAMADA");
  const programable = rol === "DECANO" && (estado === "POR_PROGRAMAR" || estado === "DESAPROBADO");
  return (
    <section className="seccion" aria-labelledby="sustentacion">
      <h2 id="sustentacion">Sustentación</h2>
      {avisos.map((a) => (
        <div key={a} role="status" className="alerta">
          {a}
        </div>
      ))}
      {estado === "REQUIERE_NUEVO_PROYECTO" && (
        <Alerta>Segundo desaprobado: se debe elaborar un nuevo proyecto de tesis y tesis (Art. 45). El sistema no cierra el expediente.</Alerta>
      )}
      {proyecto.sustentaciones.length === 0 && !programable && <p>La sustentación aún no está programada.</p>}
      {proyecto.sustentaciones.map((s) => (
        <TarjetaSustentacion key={s.id} s={s} />
      ))}
      {programable && <FormularioProgramar expedienteId={expedienteId} usuarioId={usuarioId} onAvisos={setAvisos} reprogramar={estado === "DESAPROBADO"} />}
      {actual && (rol === "DECANO" || rol === "PERSONAL_ADMINISTRATIVO") && <AccionesDecanato s={actual} rol={rol} onAvisos={setAvisos} />}
      {actual && rol === "JURADO" && <Calificar s={actual} usuarioId={usuarioId} />}
    </section>
  );
}

function TarjetaSustentacion({ s }: { s: Sustentacion }) {
  return (
    <div className="tarjeta">
      <h3>
        {s.intento === 1 ? "Primera sustentación" : "Segunda sustentación"} · {fechaHora(s.fecha_hora)}
      </h3>
      <dl className="datos-clave">
        <div>
          <dt>Lugar</dt>
          <dd>{s.lugar}</dd>
        </div>
        <div>
          <dt>Publicación</dt>
          <dd>{s.publicada_en ? fechaHora(s.publicada_en) : "Sin publicar"}</dd>
        </div>
        <div>
          <dt>Calificaciones</dt>
          <dd>
            {s.calificaciones.filter((c) => c.registrada).length} de {s.calificaciones.length}
          </dd>
        </div>
        {s.nota_final !== null && (
          <div>
            <dt>Nota final</dt>
            <dd>
              {s.nota_final} — {RESULTADO[s.resultado ?? ""] ?? s.resultado}
              {s.con_observaciones ? " (con observaciones por subsanar en 15 días hábiles, Art. 44)" : ""}
            </dd>
          </div>
        )}
      </dl>
    </div>
  );
}

function FormularioProgramar({
  expedienteId,
  usuarioId,
  reprogramar,
  onAvisos,
}: {
  expedienteId: string;
  usuarioId: string;
  reprogramar: boolean;
  onAvisos: (a: string[]) => void;
}) {
  const id = useId();
  const programar = useOperacion(op.programar);
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const valor = (n: string) => (f.elements.namedItem(n) as HTMLInputElement).value.trim();
    if (!valor("fecha_hora") || !valor("lugar")) {
      setError("Indique la fecha, la hora y el lugar.");
      return;
    }
    setError(null);
    try {
      const r = await programar.mutateAsync({ expedienteId, fecha_hora: isoLima(valor("fecha_hora")), lugar: valor("lugar"), preside_id: usuarioId });
      onAvisos(r.advertencias);
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <form className="tarjeta" onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
      <h3 id={`${id}-t`}>{reprogramar ? "Programar nueva fecha (dentro de los tres meses, Art. 45)" : "Programar la sustentación"}</h3>
      {error && <Alerta>{error}</Alerta>}
      <div className="rejilla-campos">
        <div className="campo">
          <label htmlFor={`${id}-f`}>Fecha y hora</label>
          <input id={`${id}-f`} name="fecha_hora" type="datetime-local" />
        </div>
        <div className="campo">
          <label htmlFor={`${id}-l`}>Lugar</label>
          <input id={`${id}-l`} name="lugar" maxLength={200} />
        </div>
      </div>
      <p className="campo__ayuda">La preside usted como Decano (Art. 36).</p>
      <AvisoHoras />
      <button type="submit" disabled={programar.isPending}>
        {programar.isPending ? "Programando…" : "Programar"}
      </button>
    </form>
  );
}

function AccionesDecanato({ s, rol, onAvisos }: { s: Sustentacion; rol: string; onAvisos: (a: string[]) => void }) {
  const id = useId();
  const publicar = useOperacion(op.publicar);
  const suspender = useOperacion(op.suspender);
  const [error, setError] = useState<string | null>(null);

  async function registrarPublicacion() {
    setError(null);
    try {
      onAvisos((await publicar.mutateAsync(s.id)).advertencias);
    } catch (problema) {
      setError(texto(problema));
    }
  }

  async function enviarSuspension(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const valor = (n: string) => (f.elements.namedItem(n) as HTMLInputElement).value.trim();
    if (!valor("motivo") || !valor("nueva")) {
      setError("Indique el motivo y la nueva fecha.");
      return;
    }
    setError(null);
    try {
      await suspender.mutateAsync({ sustentacionId: s.id, motivo: valor("motivo"), nueva_fecha_hora: isoLima(valor("nueva")) });
      f.reset();
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <div className="tarjeta">
      {error && <Alerta>{error}</Alerta>}
      <AvisoHoras />
      {!s.publicada_en && (
        <p>
          <button type="button" disabled={publicar.isPending} onClick={() => void registrarPublicacion()}>
            Registrar publicación (Art. 35)
          </button>
        </p>
      )}
      {rol === "DECANO" && (
        <form onSubmit={(e) => void enviarSuspension(e)} noValidate aria-labelledby={`${id}-t`}>
          <h3 id={`${id}-t`}>Suspender por inasistencia justificada (Art. 37)</h3>
          <div className="rejilla-campos">
            <div className="campo">
              <label htmlFor={`${id}-m`}>Motivo</label>
              <input id={`${id}-m`} name="motivo" />
            </div>
            <div className="campo">
              <label htmlFor={`${id}-n`}>Nueva fecha (dentro de 48 horas)</label>
              <input id={`${id}-n`} name="nueva" type="datetime-local" />
            </div>
          </div>
          <button type="submit" className="boton--secundario" disabled={suspender.isPending}>
            Suspender y reprogramar
          </button>
        </form>
      )}
    </div>
  );
}

function Calificar({ s, usuarioId }: { s: Sustentacion; usuarioId: string }) {
  const id = useId();
  const calificar = useOperacion(op.calificar);
  const cerrar = useOperacion(op.cerrar);
  const [error, setError] = useState<string | null>(null);
  const mia = s.calificaciones.find((c) => c.docente_id === usuarioId);
  if (!mia) return null;
  const esPresidente = mia.cargo === "PRESIDENTE";
  // Lo decide el backend con el reloj del servidor; si se intenta antes, responde 409.
  const habilitada = s.calificacion_habilitada;

  async function enviarNota(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const nota = Number((evento.currentTarget.elements.namedItem("nota") as HTMLInputElement).value);
    if (!Number.isInteger(nota) || nota < 0 || nota > 20) {
      setError("La nota es un entero de 0 a 20.");
      return;
    }
    setError(null);
    try {
      await calificar.mutateAsync({ sustentacionId: s.id, nota });
    } catch (problema) {
      setError(texto(problema));
    }
  }

  async function enviarCierre(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const conObservaciones = (evento.currentTarget.elements.namedItem("obs") as HTMLInputElement).checked;
    if (!window.confirm("¿Cerrar la calificación? Se calculará la nota final y ya no podrá modificarse.")) return;
    setError(null);
    try {
      await cerrar.mutateAsync({ sustentacionId: s.id, con_observaciones: conObservaciones });
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <div className="tarjeta">
      {error && <Alerta>{error}</Alerta>}
      {!habilitada && (
        <p className="campo__ayuda" role="note">
          La calificación se habilita desde el {fechaHora(s.fecha_hora)} (hora de Lima), fecha y hora programadas de la sustentación: el jurado califica
          después del acto público (Art. 39–41).
        </p>
      )}
      <form onSubmit={(e) => void enviarNota(e)} noValidate aria-labelledby={`${id}-t`}>
        <h3 id={`${id}-t`}>Su calificación (Art. 41)</h3>
        <fieldset disabled={!habilitada} className="sin-borde">
        <div className="campo">
          <label htmlFor={`${id}-n`}>Nota de 0 a 20</label>
          <input id={`${id}-n`} name="nota" type="number" min={0} max={20} step={1} defaultValue={mia.nota ?? ""} />
        </div>
        <button type="submit" disabled={calificar.isPending}>
          {mia.registrada ? "Corregir nota" : "Registrar nota"}
        </button>
        </fieldset>
      </form>
      {esPresidente && (
        <form onSubmit={(e) => void enviarCierre(e)} noValidate aria-labelledby={`${id}-c`}>
          <h3 id={`${id}-c`}>Cerrar la calificación</h3>
          <ul>
            {s.calificaciones.map((c) => (
              <li key={c.miembro_id}>
                {c.nombre}: {c.registrada ? "calificó" : "pendiente"}
              </li>
            ))}
          </ul>
          <label>
            <input type="checkbox" name="obs" /> Aprobada con observaciones (15 días hábiles para subsanar, Art. 44)
          </label>
          <p>
            <button type="submit" disabled={cerrar.isPending || !habilitada}>
              Cerrar calificación
            </button>
          </p>
        </form>
      )}
    </div>
  );
}

function IniciarTramite({ expedienteId }: { expedienteId: string }) {
  const iniciar = useOperacion(op.iniciarTramiteTitulo);
  const [error, setError] = useState<string | null>(null);
  const [hecho, setHecho] = useState(false);

  async function ejecutar() {
    setError(null);
    try {
      await iniciar.mutateAsync(expedienteId);
      setHecho(true);
    } catch (problema) {
      setError(texto(problema));
    }
  }

  return (
    <section className="seccion" aria-labelledby="tramite-titulo">
      <h2 id="tramite-titulo">Trámite del título</h2>
      <div className="tarjeta">
        {error && <Alerta>{error}</Alerta>}
        {hecho && <Aviso>Se precargaron los requisitos que el sistema ya conoce. Adjunte los que faltan y envíe su trámite.</Aviso>}
        <p>
          Su sustentación concluyó. Inicie su trámite: el sistema completará con datos ya registrados el acta, la URL del repositorio y el grado de bachiller. La
          resolución del Art. 73 f) la consigna usted y queda pendiente de validación.
        </p>
        <button type="button" disabled={iniciar.isPending} onClick={() => void ejecutar()}>
          {iniciar.isPending ? "Precargando…" : "Iniciar mi trámite de título"}
        </button>
      </div>
    </section>
  );
}

