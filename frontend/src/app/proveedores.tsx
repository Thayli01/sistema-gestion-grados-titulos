// Proveedores de la aplicación (T054): TanStack Query y la sesión.

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

import { ErrorApi } from "../api/cliente";
import { ProveedorSesion } from "./sesion";

export function crearClienteConsultas(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Un error de permisos o de sesión no mejora al reintentar.
        retry: (intentos, error) =>
          !(error instanceof ErrorApi && error.estado >= 400 && error.estado < 500) && intentos < 2,
        refetchOnWindowFocus: false,
      },
    },
  });
}

export function Proveedores({ children, cliente }: { children: ReactNode; cliente?: QueryClient }) {
  const [porDefecto] = useState(crearClienteConsultas);
  return (
    <QueryClientProvider client={cliente ?? porDefecto}>
      <ProveedorSesion>{children}</ProveedorSesion>
    </QueryClientProvider>
  );
}
