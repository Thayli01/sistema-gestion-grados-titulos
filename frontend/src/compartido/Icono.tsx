// Iconos de línea propios (SVG en línea, sin dependencias). Son decorativos: el texto que los
// acompaña da el nombre accesible.

const TRAZOS = {
  inicio: "M3 10.5 12 3l9 7.5M5 9.5V20h5v-6h4v6h5V9.5",
  tramites: "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6",
  bandeja: "M3 13h5l1.5 3h5L16 13h5M5 5h14l2 8v6H3v-6z",
  recepcion: "M4 7h16v13H4zM9 7V4h6v3M8 12h8M8 16h5",
  usuarios: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M16 3.5a4 4 0 0 1 0 7.5M22 21a7 7 0 0 0-4-6.3",
  salir: "M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10",
  menu: "M4 6h16M4 12h16M4 18h16",
  mas: "M12 5v14M5 12h14",
  flecha: "M9 6l6 6-6 6",
  calendario: "M4 6h16v14H4zM4 10h16M8 3v5M16 3v5",
  birrete: "M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5M22 9v6",
  editar: "M4 20h4L19 9l-4-4L4 16zM13 7l4 4",
  campana: "M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21h4",
  persona: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  candado: "M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4M12 15v2",
  ojo: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  ojoOculto: "M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.1M6.6 6.6C3.8 8.4 2 12 2 12s3.5 7 10 7a9.7 9.7 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2",
} as const;

export type NombreIcono = keyof typeof TRAZOS;

export function Icono({ nombre, className = "icono" }: { nombre: NombreIcono; className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={TRAZOS[nombre]} />
    </svg>
  );
}
