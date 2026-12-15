// Recepción física por Mesa de Partes (T056; FR-006, FR-006a): pendientes de su ámbito y registro
// con fecha oficial, número de expediente y constancia. Desde esa fecha corren los plazos.

import { useId, useState, type FormEvent } from "react";
import { Link } from "react-router";

import { ErrorApi, type ExpedienteResumen } from "../../api/cliente";
import { EncabezadoPagina } from "../../compartido/EncabezadoPagina";
import { EstadoVacio } from "../../compartido/EstadoVacio";
import { EtiquetaEstado } from "../../compartido/EtiquetaEstado";
import { NOMBRE_PROCEDIMIENTO } from "../../compartido/etiquetas";
import { fecha } from "../../compartido/formato";
import { Alerta, Aviso } from "../../compartido/formulario/Campos";
import { Icono } from "../../compartido/Icono";
import { operaciones, useOperacion, usePendientesRecepcion } from "../expedientes/consultas";

function ahoraLocal(): string {
  const ahora = new Date();
  ahora.setMinutes(ahora.getMinutes() - ahora.getTimezoneOffset());
  return ahora.toISOString().slice(0, 16);
}

function FormularioRecepcion({ expediente, alRegistrar }: { expediente: ExpedienteResumen; alRegistrar: (texto: string) => void }) {
  const id = useId();
  const recibir = useOperacion(operaciones.recibir);
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const valor = (n: string) => (formulario.elements.namedItem(n) as HTMLInputElement).value.trim();
    const constancia = (formulario.elements.namedItem("constancia") as HTMLInputElement).files?.[0];
    if (!valor("numero") || !valor("fecha") || !constancia) {
      setError("Complete el número de expediente, la fecha oficial y la constancia.");
      return;
    }
    const datos = new FormData();
    datos.set("expediente_id", expediente.id ?? "");
    if (expediente.subproceso_id) datos.set("subproceso_id", expediente.subproceso_id);
    datos.set("numero_expediente_oficial", valor("numero"));
    // La hora que escribe Mesa de Partes es hora de Lima (UTC−5, sin horario de verano).
    datos.set("fecha_oficial", `${valor("fecha")}:00-05:00`);
    datos.set("constancia", constancia);
    setError(null);
    try {
      await recibir.mutateAsync(datos);
      alRegistrar(`Recepción registrada: ${expediente.codigo} con N.° ${valor("numero")}.`);
    } catch (problema) {
      setError(problema instanceof ErrorApi ? [problema.message, ...Object.values(problema.campos).flat()].join(" ") : "No se pudo registrar.");
    }
  }

  return (
    <form onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
      <h3 id={`${id}-t`}>Registrar recepción de {expediente.codigo}</h3>
      {error && <Alerta>{error}</Alerta>}
      <div className="rejilla-campos">
        <div className="campo">
          <label htmlFor={`${id}-n`}>N.° de expediente oficial</label>
          <input id={`${id}-n`} name="numero" maxLength={40} />
        </div>
        <div className="campo">
          <label htmlFor={`${id}-f`}>Fecha y hora oficial de recepción (hora de Lima)</label>
          <input id={`${id}-f`} name="fecha" type="datetime-local" defaultValue={ahoraLocal()} />
        </div>
        <div className="campo">
          <label htmlFor={`${id}-c`}>Constancia de recepción</label>
          <input id={`${id}-c`} name="constancia" type="file" accept="application/pdf,image/jpeg,image/png" />
        </div>
      </div>
      <button type="submit" disabled={recibir.isPending}>
        {recibir.isPending ? "Registrando…" : "Registrar recepción"}
      </button>
    </form>
  );
}

export function RecepcionFisica() {
  const pendientes = usePendientesRecepcion();
  const [elegido, setElegido] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const lista = pendientes.data ?? [];

  return (
    <>
      <EncabezadoPagina
        titulo="Recepción física de expedientes"
        descripcion="Solicitudes enviadas que esperan la presentación del expediente físico en su facultad. Los plazos corren desde la fecha oficial que registre."
      />
      {aviso && <Aviso>{aviso}</Aviso>}
      {pendientes.isError && <Alerta>{pendientes.error.message}</Alerta>}
      {pendientes.isPending ? (
        <p role="status">Cargando…</p>
      ) : lista.length === 0 ? (
        <EstadoVacio icono="recepcion" titulo="No hay expedientes pendientes de recepción">
          <p>Cuando un estudiante envíe su solicitud, aparecerá aquí para registrar la recepción del expediente físico.</p>
        </EstadoVacio>
      ) : (
        <ul className="tarjetas">
          {lista.map((e) => {
            const clave = `${e.id}-${e.subproceso_id ?? ""}`;
            return (
              <li key={clave} className="tarjeta expediente" style={elegido === clave ? { gridColumn: "1 / -1" } : undefined}>
                <div className="expediente__cabecera">
                  <div>
                    <p className="expediente__procedimiento">{NOMBRE_PROCEDIMIENTO[e.procedimiento ?? ""] ?? e.procedimiento}</p>
                    <h2 className="expediente__codigo">
                      <Link to={`/expedientes/${e.id}`}>{e.codigo}</Link>
                    </h2>
                  </div>
                  <EtiquetaEstado estado={e.estado} />
                </div>
                <dl className="expediente__datos">
                  <dt>Estudiante(s)</dt>
                  <dd>{(e.integrantes ?? []).join(", ")}</dd>
                  {e.creado_en && (
                    <>
                      <dt>Registrado</dt>
                      <dd>{fecha(e.creado_en)}</dd>
                    </>
                  )}
                </dl>
                {elegido === clave ? (
                  <FormularioRecepcion
                    expediente={e}
                    alRegistrar={(texto) => {
                      setAviso(texto);
                      setElegido(null);
                    }}
                  />
                ) : (
                  <div className="expediente__pie">
                    <button type="button" onClick={() => setElegido(clave)}>
                      <Icono nombre="recepcion" />
                      Registrar recepción
                    </button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
