// Contexto de sesión y rol activo (T054; research R3).
//
// La sesión vive en el servidor (cookie HttpOnly). Aquí solo se guarda en la caché de
// TanStack Query la respuesta de GET /auth/sesion: usuario, asignaciones, rol activo y las
// `acciones` del rol activo. El menú y las rutas se arman con esas acciones; los permisos se
// calculan solo en el backend, que los vuelve a comprobar en cada solicitud.

import { useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, type ReactNode } from "react";

import { api, ErrorApi, registrarOyenteSesion, type Accion, type Sesion } from "../api/cliente";

export const CLAVE_SESION = ["sesion"] as const;

async function consultarSesion(): Promise<Sesion | null> {
  try {
    return await api.get<Sesion>("/auth/sesion");
  } catch (error) {
    if (error instanceof ErrorApi && error.estado === 401) {
      return null;
    }
    throw error;
  }
}

/** Quita de la caché todo lo que no es la sesión: los datos dependen del rol activo. */
function olvidarDatos(cliente: QueryClient): void {
  cliente.removeQueries({ predicate: (consulta) => consulta.queryKey[0] !== CLAVE_SESION[0] });
}

interface ValorSesion {
  sesion: Sesion | null;
  cargando: boolean;
  error: Error | null;
  iniciar: (usuario: string, clave: string) => Promise<Sesion>;
  cerrar: () => Promise<void>;
  cambiarRol: (asignacionId: string) => Promise<Sesion>;
  puede: (accion: Accion) => boolean;
}

const ContextoSesion = createContext<ValorSesion | null>(null);

export function ProveedorSesion({ children }: { children: ReactNode }) {
  const cliente = useQueryClient();
  const consulta = useQuery({
    queryKey: CLAVE_SESION,
    queryFn: consultarSesion,
    staleTime: 30_000,
    retry: false,
  });

  useEffect(() => {
    registrarOyenteSesion((error) => {
      if (error.estado === 401) {
        olvidarDatos(cliente);
        cliente.setQueryData(CLAVE_SESION, null);
      } else {
        // El rol activo se revocó: la sesión sigue, pero hay que elegir otro rol.
        void cliente.invalidateQueries({ queryKey: CLAVE_SESION });
      }
    });
    return () => registrarOyenteSesion(null);
  }, [cliente]);

  const iniciar = useCallback(
    async (usuario: string, clave: string) => {
      const sesion = await api.post<Sesion>("/auth/login", { usuario, clave });
      olvidarDatos(cliente);
      cliente.setQueryData(CLAVE_SESION, sesion);
      return sesion;
    },
    [cliente],
  );

  const cerrar = useCallback(async () => {
    try {
      await api.post<void>("/auth/logout");
    } finally {
      olvidarDatos(cliente);
      cliente.setQueryData(CLAVE_SESION, null);
    }
  }, [cliente]);

  const cambiarRol = useCallback(
    async (asignacionId: string) => {
      const sesion = await api.put<Sesion>("/auth/rol-activo", { asignacion_id: asignacionId });
      olvidarDatos(cliente);
      cliente.setQueryData(CLAVE_SESION, sesion);
      return sesion;
    },
    [cliente],
  );

  const sesion = consulta.data ?? null;
  const puede = useCallback((accion: Accion) => (sesion?.acciones ?? []).includes(accion), [sesion]);

  const valor = useMemo<ValorSesion>(
    () => ({
      sesion,
      cargando: consulta.isPending,
      error: consulta.error,
      iniciar,
      cerrar,
      cambiarRol,
      puede,
    }),
    [sesion, consulta.isPending, consulta.error, iniciar, cerrar, cambiarRol, puede],
  );

  return <ContextoSesion.Provider value={valor}>{children}</ContextoSesion.Provider>;
}

export function useSesion(): ValorSesion {
  const valor = useContext(ContextoSesion);
  if (valor === null) {
    throw new Error("useSesion debe usarse dentro de ProveedorSesion.");
  }
  return valor;
}
