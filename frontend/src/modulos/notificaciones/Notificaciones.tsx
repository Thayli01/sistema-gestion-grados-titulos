// Bandeja de notificaciones del usuario (T048; FR-024): llegada de etapas, observaciones,
// decisiones y alertas de plazo. Cada una lleva a su expediente y se puede marcar como leída.

import { useState } from "react";
import { Link } from "react-router";

import { EncabezadoPagina } from "../../compartido/EncabezadoPagina";
import { EstadoVacio } from "../../compartido/EstadoVacio";
import { fechaHora } from "../../compartido/formato";
import { Alerta } from "../../compartido/formulario/Campos";
import { Icono } from "../../compartido/Icono";
import { NOMBRE_TIPO_NOTIFICACION, useMarcarLeida, useNotificaciones } from "./consultas";

const CLASE_TIPO: Record<string, string> = {
  VENCIDO: "etiqueta--vencida",
  POR_VENCER: "etiqueta--pendiente",
};

export function Notificaciones() {
  const [soloNoLeidas, setSoloNoLeidas] = useState(false);
  const consulta = useNotificaciones(soloNoLeidas);
  const marcar = useMarcarLeida();

  return (
    <>
      <EncabezadoPagina titulo="Notificaciones" descripcion="Avisos de sus expedientes: etapas, observaciones, decisiones y plazos." />
      <p>
        <label>
          <input type="checkbox" checked={soloNoLeidas} onChange={(e) => setSoloNoLeidas(e.target.checked)} /> Solo no leídas
        </label>
      </p>
      {marcar.isError && <Alerta>{marcar.error.message}</Alerta>}
      {consulta.isPending && <p role="status">Cargando notificaciones…</p>}
      {consulta.isError && <Alerta>{consulta.error.message}</Alerta>}
      {consulta.data?.length === 0 && (
        <EstadoVacio icono="campana" titulo={soloNoLeidas ? "No tiene notificaciones sin leer" : "No tiene notificaciones"} />
      )}
      {consulta.data && consulta.data.length > 0 && (
        <ul className="lista-roles" aria-label="Notificaciones">
          {consulta.data.map((n) => {
            const leida = Boolean(n.leida_en);
            return (
              <li key={n.id} className="tarjeta">
                <p>
                  <span className={`etiqueta ${CLASE_TIPO[n.tipo ?? ""] ?? (leida ? "etiqueta--ok" : "etiqueta--pendiente")}`}>
                    {NOMBRE_TIPO_NOTIFICACION[n.tipo ?? ""] ?? n.tipo}
                  </span>{" "}
                  {!leida && <strong>Nueva · </strong>}
                  <small>{fechaHora(n.creada_en)}</small>
                </p>
                <p>{n.mensaje}</p>
                <div className="acciones">
                  {n.expediente_id && (
                    <Link to={`/expedientes/${n.expediente_id}`} onClick={() => !leida && n.id && marcar.mutate(n.id)}>
                      Ver expediente
                    </Link>
                  )}
                  {!leida && n.id && (
                    <button type="button" className="boton secundario" disabled={marcar.isPending} onClick={() => marcar.mutate(n.id ?? "")}>
                      Marcar como leída
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}

export function ContadorNotificaciones() {
  const consulta = useNotificaciones(true);
  const cantidad = consulta.data?.length ?? 0;
  return (
    <Link to="/notificaciones" className="boton-icono" aria-label={`Notificaciones: ${cantidad} sin leer`}>
      <Icono nombre="campana" />
      {cantidad > 0 && (
        <span className="insignia-no-leidas" aria-hidden="true">
          {cantidad > 99 ? "99+" : cantidad}
        </span>
      )}
    </Link>
  );
}
