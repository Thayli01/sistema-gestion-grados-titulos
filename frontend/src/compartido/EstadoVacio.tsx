// Mensaje claro cuando una lista no tiene elementos.

import type { ReactNode } from "react";

import { Icono, type NombreIcono } from "./Icono";

export function EstadoVacio({ icono, titulo, children }: { icono: NombreIcono; titulo: string; children?: ReactNode }) {
  return (
    <div className="tarjeta vacio">
      <Icono nombre={icono} />
      <h2>{titulo}</h2>
      {children}
    </div>
  );
}
