// Tarjeta de un expediente (reutilizable en Mis trámites y en las bandejas). Toda la tarjeta abre
// el detalle; en BORRADOR muestra «Continuar solicitud», que lleva al mismo detalle donde se
// completan los requisitos y se envía.

import { Link } from "react-router";

import type { ExpedienteResumen } from "../api/cliente";
import { EtiquetaEstado } from "./EtiquetaEstado";
import { NOMBRE_PROCEDIMIENTO } from "./etiquetas";
import { fecha, fechaHora } from "./formato";
import { Icono } from "./Icono";

export function TarjetaExpediente({ expediente }: { expediente: ExpedienteResumen }) {
  const ruta = `/expedientes/${expediente.id ?? ""}`;
  const borrador = expediente.estado === "BORRADOR";
  return (
    <article className="tarjeta expediente" aria-labelledby={`exp-${expediente.id}`}>
      <div className="expediente__cabecera">
        <div>
          <p className="expediente__procedimiento">{NOMBRE_PROCEDIMIENTO[expediente.procedimiento ?? ""] ?? expediente.procedimiento}</p>
          <h3 className="expediente__codigo" id={`exp-${expediente.id}`}>
            <Link className="expediente__enlace" to={ruta}>
              {expediente.codigo}
            </Link>
          </h3>
        </div>
        <EtiquetaEstado estado={expediente.estado} />
      </div>
      <dl className="expediente__datos">
        {expediente.numero_expediente_oficial && (
          <>
            <dt>N.° oficial</dt>
            <dd>{expediente.numero_expediente_oficial}</dd>
          </>
        )}
        {expediente.creado_en && (
          <>
            <dt>Registrado</dt>
            <dd>{fecha(expediente.creado_en)}</dd>
          </>
        )}
        {expediente.cerrado_en && (
          <>
            <dt>Concluido</dt>
            <dd>{fecha(expediente.cerrado_en)}</dd>
          </>
        )}
        {expediente.vence && !expediente.cerrado_en && (
          <>
            <dt>Plazo de la etapa</dt>
            <dd>
              {fechaHora(expediente.vence)}
              {expediente.vencida && <span className="etiqueta etiqueta--vencida">Vencido</span>}
            </dd>
          </>
        )}
      </dl>
      <div className="expediente__pie">
        {borrador ? (
          <Link className="boton" to={ruta}>
            <Icono nombre="editar" />
            Continuar solicitud
          </Link>
        ) : (
          <span className="ver-detalle" aria-hidden="true">
            Ver detalle <Icono nombre="flecha" />
          </span>
        )}
      </div>
    </article>
  );
}
