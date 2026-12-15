// Tabla de expedientes (T055): una fila por expediente (o por subproceso abierto).

import { Link } from "react-router";

import type { ExpedienteResumen } from "../api/cliente";
import { EtiquetaEstado } from "./EtiquetaEstado";
import { fechaHora } from "./formato";

export function TablaBandeja({ expedientes, titulo }: { expedientes: ExpedienteResumen[]; titulo: string }) {
  return (
    <div className="tabla-contenedor">
      <table className="tabla-apilable">
        <caption className="visualmente-oculto">{titulo}</caption>
        <thead>
          <tr>
            <th scope="col">Código</th>
            <th scope="col">N.° oficial</th>
            <th scope="col">Estado</th>
            <th scope="col">Plazo de la etapa</th>
          </tr>
        </thead>
        <tbody>
          {expedientes.map((e) => (
            <tr key={`${e.id}-${e.subproceso_id ?? ""}`}>
              <td data-rotulo="Código">
                <Link to={`/expedientes/${e.id}`}>{e.codigo}</Link>
              </td>
              <td data-rotulo="N.° oficial">{e.numero_expediente_oficial ?? "—"}</td>
              <td data-rotulo="Estado">
                <EtiquetaEstado estado={e.estado} />
              </td>
              <td data-rotulo="Plazo">
                {e.vence ? fechaHora(e.vence) : "—"}
                {e.vencida && <span className="etiqueta etiqueta--vencida">Vencido</span>}
                {!e.vencida && e.alerta_plazo === "POR_VENCER" && <span className="etiqueta etiqueta--pendiente">Por vencer</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
