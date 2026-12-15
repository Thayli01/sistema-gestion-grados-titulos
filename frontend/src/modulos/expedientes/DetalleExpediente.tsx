// Detalle del expediente para todos los roles (T056, T073, T074; FR-003): estado, número oficial,
// siguiente paso, línea de tiempo, avisos normativos, observaciones, requisitos, documentos,
// historial y las acciones que el rol activo puede ejecutar ahora.

import { Link, useParams } from "react-router";

import { urlArchivo, type ExpedienteDetalle } from "../../api/cliente";
import { useSesion } from "../../app/sesion";
import { AvisosNormativos } from "../../compartido/AvisoNormativo";
import { EncabezadoPagina } from "../../compartido/EncabezadoPagina";
import { EtiquetaEstado } from "../../compartido/EtiquetaEstado";
import { NOMBRE_PROCEDIMIENTO, NOMBRE_SUBPROCESO, nombreEstado } from "../../compartido/etiquetas";
import { fecha, fechaHora } from "../../compartido/formato";
import { Alerta } from "../../compartido/formulario/Campos";
import { Icono } from "../../compartido/Icono";
import { LineaTiempoEtapas } from "../../compartido/LineaTiempoEtapas";
import { Requisitos } from "../bachiller/Requisitos";
import { PanelTitulacion } from "../titulacion/PanelTitulacion";
import { AccionesExpediente } from "./Acciones";
import { useDetalle, useHistorial } from "./consultas";
import { Observaciones } from "./Observaciones";

const CLASE: Record<string, string> = {
  REQUISITO: "Requisito",
  CONSTANCIA_RECEPCION: "Constancia de recepción",
  DICTAMEN: "Dictamen",
  ACTO_ADMINISTRATIVO: "Acto administrativo",
  RESOLUCION: "Resolución",
  ACTA: "Acta",
  SUSTENTO: "Sustento de retiro de integrante",
};

function siguientePaso(d: ExpedienteDetalle, esEstudiante: boolean): string {
  const acciones = d.acciones_disponibles ?? [];
  if (d.estado === "GRADO_CONFERIDO") return "El Consejo Universitario confirió el grado. El trámite concluyó.";
  if (d.estado === "CONCLUIDO") return "El trámite de titulación concluyó: los trámites de título de todos los integrantes tienen la decisión del Consejo Universitario.";
  if (d.estado === "DENEGADO") return "El trámite concluyó con decisión desfavorable del Consejo Universitario.";
  if (!esEstudiante) {
    return acciones.length > 0 ? "Tiene acciones disponibles con su rol activo (ver «Acciones»)." : "No requiere una acción suya en este momento.";
  }
  if (acciones.some((a) => a.tipo === "ENVIO")) return "Adjunte los requisitos obligatorios y envíe su solicitud.";
  const pendienteRecepcion =
    d.estado === "PENDIENTE_RECEPCION_FISICA" || (d.subprocesos ?? []).some((s) => !s.concluido_en && s.estado === "PENDIENTE_RECEPCION_FISICA");
  if (pendienteRecepcion) {
    return "Presente su expediente físico en Mesa de Partes de su facultad. El trámite avanza cuando Mesa de Partes registra la recepción; la carga digital no la reemplaza.";
  }
  if (acciones.some((a) => a.tipo === "SUBSANACION")) {
    return "Tiene observaciones: subsánelas, márquelas como subsanadas y presente la subsanación.";
  }
  const etapa = (d.etapas ?? []).find((e) => e.codigo === d.etapa_actual);
  return `Su expediente está en la etapa «${etapa?.nombre ?? nombreEstado(d.estado)}». No requiere una acción suya por ahora.`;
}

export function DetalleExpediente() {
  const { id = "" } = useParams();
  const { sesion } = useSesion();
  const consulta = useDetalle(id);
  const historial = useHistorial(id);

  if (consulta.isPending) return <p role="status">Cargando expediente…</p>;
  if (consulta.isError) return <Alerta>{consulta.error.message}</Alerta>;
  const d = consulta.data;
  const esEstudiante = sesion?.rol_activo?.rol === "ESTUDIANTE";
  const acciones = d.acciones_disponibles ?? [];
  const editable = esEstudiante && acciones.some((a) => a.tipo === "ENVIO" || a.tipo === "SUBSANACION");
  const recepcion = (d.recepciones ?? []).at(-1);
  const emitidos = (d.documentos ?? []).filter((doc) => doc.clase !== "REQUISITO");

  return (
    <>
      <Link className="volver" to={esEstudiante ? "/mis-tramites" : "/bandeja"}>
        <Icono nombre="flecha" />
        Volver
      </Link>
      <EncabezadoPagina titulo={`${NOMBRE_PROCEDIMIENTO[d.procedimiento ?? ""] ?? d.procedimiento} · ${d.codigo ?? ""}`}>
        <EtiquetaEstado estado={d.estado} />
      </EncabezadoPagina>

      <div className="detalle">
        <div>
          <div className="siguiente-paso" role="status">
            <strong>Siguiente paso:</strong> {siguientePaso(d, esEstudiante)}
          </div>

          {(d.alertas_plazo ?? []).length > 0 && (
            <section aria-labelledby="alertas-plazo" className="avisos">
              <h2 id="alertas-plazo">Alertas de plazo</h2>
              <p>Las alertas solo informan: el expediente no cambia de estado por un plazo vencido.</p>
              <ul>
                {(d.alertas_plazo ?? []).map((a) => (
                  <li key={`${a.tipo}-${a.etapa ?? ""}-${a.detectada_en}`}>
                    <span className={`etiqueta ${a.tipo === "VENCIDO" ? "etiqueta--vencida" : "etiqueta--pendiente"}`}>
                      {a.tipo === "VENCIDO" ? "Vencido" : a.tipo === "POR_VENCER" ? "Por vencer" : a.tipo}
                    </span>{" "}
                    {a.etapa ?? "Trámite"}: vence el {fechaHora(a.vence)} (detectado el {fechaHora(a.detectada_en)}).
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section aria-labelledby="acciones" className="seccion">
            <h2 id="acciones">Acciones</h2>
            <AccionesExpediente expedienteId={id} acciones={acciones} omitirDecisiones={["NOMINACION_JURADO"]} />
          </section>

          {d.procedimiento === "TITULACION_TESIS" && (
            <PanelTitulacion detalle={d} rol={sesion?.rol_activo?.rol ?? ""} usuarioId={sesion?.usuario?.id ?? ""} />
          )}

          <Observaciones observaciones={d.observaciones_pendientes ?? []} puedeSubsanar={editable} />

          <Requisitos
            expedienteId={id}
            requisitos={d.requisitos ?? []}
            editable={
              (d.subprocesos ?? []).length === 0
                ? editable
                : (r) =>
                    esEstudiante &&
                    acciones.some((a) => (a.tipo === "ENVIO" || a.tipo === "SUBSANACION") && a.subproceso_id === r.subproceso_id)
            }
            fase={(r) => {
              const tipo = (d.subprocesos ?? []).find((s) => s.id === r.subproceso_id)?.tipo;
              return tipo ? (NOMBRE_SUBPROCESO[tipo] ?? tipo) : undefined;
            }}
          />

          {emitidos.length > 0 && (
            <section aria-labelledby="documentos" className="seccion">
              <h2 id="documentos">Documentos emitidos y constancias</h2>
              <ul className="tarjeta lista-roles">
                {emitidos.map((doc) => (
                  <li key={doc.id}>
                    <span>
                      {CLASE[doc.clase ?? ""] ?? doc.clase} {doc.numero ? `N.° ${doc.numero}` : ""} {doc.fecha_emision ? `del ${fecha(doc.fecha_emision)}` : ""}
                    </span>
                    <a href={urlArchivo(doc.id ?? "")} target="_blank" rel="noreferrer">
                      Ver archivo
                    </a>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section aria-labelledby="historial" className="seccion">
            <h2 id="historial">Historial</h2>
            <div className="tarjeta">
              {historial.isPending ? (
                <p role="status">Cargando historial…</p>
              ) : (
                <ol>
                  {(historial.data ?? []).map((evento, i) => (
                    <li key={`${evento.fecha_hora}-${i}`}>
                      {fechaHora(evento.fecha_hora)} — {evento.descripcion}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </section>
        </div>

        <aside className="detalle__lateral" aria-label="Datos del expediente">
          <section className="tarjeta" aria-labelledby="datos">
            <h2 id="datos">Datos</h2>
            <dl className="datos-clave">
              <div>
                <dt>Estado</dt>
                <dd>{nombreEstado(d.estado)}</dd>
              </div>
              <div>
                <dt>N.° oficial de expediente</dt>
                <dd>{d.numero_expediente_oficial ?? "Se asigna en la recepción física"}</dd>
              </div>
              {recepcion && (
                <div>
                  <dt>Fecha oficial de recepción</dt>
                  <dd>{fechaHora(recepcion.fecha_oficial)}</dd>
                </div>
              )}
              {d.creado_en && (
                <div>
                  <dt>Registrado</dt>
                  <dd>{fecha(d.creado_en)}</dd>
                </div>
              )}
              {d.vence && (
                <div>
                  <dt>Plazo de la etapa actual</dt>
                  <dd>
                    {fechaHora(d.vence)} {d.vencida && <span className="etiqueta etiqueta--vencida">Vencido</span>}
                  </dd>
                </div>
              )}
            </dl>
          </section>

          <section className="tarjeta" aria-labelledby="etapas">
            <h2 id="etapas">Etapas</h2>
            <LineaTiempoEtapas etapas={d.etapas ?? []} />
          </section>

          <AvisosNormativos avisos={d.avisos_normativos ?? []} />
        </aside>
      </div>
    </>
  );
}
