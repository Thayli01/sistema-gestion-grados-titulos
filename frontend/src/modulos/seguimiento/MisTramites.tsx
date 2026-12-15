// "Mis trámites" del estudiante (T073; FR-003; SC-002): resumen y tarjetas de sus expedientes
// (código, procedimiento, estado, número oficial y fechas), «Continuar solicitud» para el borrador
// y el registro de la solicitud de bachiller (T072) cuando no hay otra en curso (regla del
// backend: 409 SOLICITUD_EN_CURSO).

import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { ErrorApi, type ExpedienteResumen } from "../../api/cliente";
import { EncabezadoPagina } from "../../compartido/EncabezadoPagina";
import { EstadoVacio } from "../../compartido/EstadoVacio";
import { fecha } from "../../compartido/formato";
import { Alerta } from "../../compartido/formulario/Campos";
import { Icono } from "../../compartido/Icono";
import { TarjetaExpediente } from "../../compartido/TarjetaExpediente";
import { operaciones, useExpedientes, useOperacion } from "../expedientes/consultas";

const FINALES = new Set(["GRADO_CONFERIDO", "DENEGADO", "CONCLUIDO"]);

function concluido(e: ExpedienteResumen): boolean {
  return Boolean(e.cerrado_en) || FINALES.has(e.estado ?? "");
}

export function MisTramites() {
  const consulta = useExpedientes();
  const crear = useOperacion(operaciones.crearSolicitudBachiller);
  const navegar = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const expedientes = consulta.data?.resultados ?? [];
  const total = consulta.data?.total ?? 0;
  const bachillerEnCurso = expedientes.some((e) => e.procedimiento === "BACHILLER" && !concluido(e));
  const borrador = expedientes.find((e) => e.estado === "BORRADOR");
  const puedeSolicitar = consulta.isSuccess && !bachillerEnCurso;
  const titulacionEnCurso = expedientes.some((e) => e.procedimiento === "TITULACION_TESIS" && !concluido(e));
  const puedeRegistrarProyecto = consulta.isSuccess && !titulacionEnCurso;
  const completos = total === expedientes.length;

  async function solicitar() {
    setError(null);
    try {
      const creado = await crear.mutateAsync(undefined);
      await navegar(`/expedientes/${creado.id ?? ""}`);
    } catch (problema) {
      setError(problema instanceof ErrorApi ? problema.message : "No se pudo registrar la solicitud.");
    }
  }

  const botonSolicitar = (
    <button type="button" disabled={crear.isPending} onClick={() => void solicitar()}>
      <Icono nombre="mas" />
      {crear.isPending ? "Consultando su registro académico…" : "Solicitar grado de bachiller"}
    </button>
  );

  // Título profesional por tesis (US3): el registro verifica el grado de bachiller en el backend.
  const botonProyecto = (
    <Link className="boton boton--secundario" to="/titulacion/nuevo">
      <Icono nombre="mas" />
      Registrar proyecto de tesis
    </Link>
  );

  return (
    <>
      <EncabezadoPagina titulo="Mis trámites" descripcion="Siga el estado de sus trámites de grado académico y título profesional, y continúe los que tenga pendientes.">
        {puedeSolicitar && expedientes.length > 0 && botonSolicitar}
        {puedeRegistrarProyecto && botonProyecto}
      </EncabezadoPagina>

      {error && <Alerta>{error}</Alerta>}

      {borrador && (
        <section className="tarjeta tarjeta-borrador" aria-labelledby="borrador" style={{ marginBottom: "1.5rem" }}>
          <h2 id="borrador">Tiene una solicitud en borrador</h2>
          <p>
            {borrador.codigo}
            {borrador.creado_en ? `, registrada el ${fecha(borrador.creado_en)}` : ""}.{" "}
            {borrador.procedimiento === "BACHILLER" ? "Adjunte los requisitos del Art. 10 y envíela" : "Adjunte el proyecto de tesis y envíelo"}; después presente el
            expediente físico en Mesa de Partes.
          </p>
          <Link className="boton" to={`/expedientes/${borrador.id ?? ""}`}>
            <Icono nombre="editar" />
            Continuar solicitud
          </Link>
        </section>
      )}

      {consulta.isPending && <p role="status">Cargando sus expedientes…</p>}

      {consulta.isError && (
        <Alerta>
          No se pudieron cargar sus expedientes: {consulta.error.message}{" "}
          <button type="button" className="secundario" onClick={() => void consulta.refetch()}>
            Reintentar
          </button>
        </Alerta>
      )}

      {consulta.isSuccess && expedientes.length === 0 && (
        <EstadoVacio icono="birrete" titulo="Aún no tiene expedientes">
          <p>
            Para obtener el grado académico de bachiller, registre su solicitud, adjunte las copias digitales de los requisitos y envíela.
            El trámite avanza cuando Mesa de Partes recibe el expediente físico.
          </p>
          {puedeSolicitar && botonSolicitar}
        </EstadoVacio>
      )}

      {expedientes.length > 0 && (
        <>
          <ul className="resumen-cifras" aria-label="Resumen de sus expedientes">
            <li className="cifra">
              <span className="cifra__valor">{total}</span>
              <span className="cifra__nombre">Expedientes</span>
            </li>
            {completos && (
              <>
                <li className="cifra">
                  <span className="cifra__valor">{expedientes.filter((e) => !concluido(e)).length}</span>
                  <span className="cifra__nombre">En curso</span>
                </li>
                <li className="cifra">
                  <span className="cifra__valor">{expedientes.filter(concluido).length}</span>
                  <span className="cifra__nombre">Concluidos</span>
                </li>
              </>
            )}
          </ul>
          <section aria-labelledby="mis-expedientes">
            <h2 id="mis-expedientes">Mis expedientes</h2>
            <ul className="tarjetas">
              {expedientes.map((e) => (
                <li key={`${e.id}-${e.subproceso_id ?? ""}`}>
                  <TarjetaExpediente expediente={e} />
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </>
  );
}
