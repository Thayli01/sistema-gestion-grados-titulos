// Encabezado de página: título, descripción y acciones principales.

import type { ReactNode } from "react";

export function EncabezadoPagina({ titulo, descripcion, children }: { titulo: string; descripcion?: string; children?: ReactNode }) {
  return (
    <header className="encabezado-pagina">
      <div>
        <h1>{titulo}</h1>
        {descripcion && <p className="encabezado-pagina__descripcion">{descripcion}</p>}
      </div>
      {children && <div className="acciones">{children}</div>}
    </header>
  );
}
