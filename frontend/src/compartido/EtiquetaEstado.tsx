// Estado del expediente como etiqueta visual (color + texto; el color nunca es la única señal).

import { categoriaEstado, nombreEstado } from "./etiquetas";

export function EtiquetaEstado({ estado }: { estado: string | undefined }) {
  return <span className={`etiqueta estado--${categoriaEstado(estado)}`}>{nombreEstado(estado)}</span>;
}
