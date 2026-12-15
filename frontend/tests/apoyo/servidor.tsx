// Servidor falso para las pruebas: responde a `fetch` según las rutas registradas y guarda las
// solicitudes recibidas. Renderiza la aplicación con un enrutador en memoria.

import { QueryClient } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { vi } from "vitest";

import type { AsignacionRol, Sesion } from "../../src/api/cliente";
import { Proveedores } from "../../src/app/proveedores";
import { rutas } from "../../src/app/rutas";

export interface Solicitud {
  metodo: string;
  ruta: string;
  consulta: URLSearchParams;
  cuerpo: unknown;
  cabeceras: Record<string, string>;
}

type Respuesta = { estado?: number; cuerpo?: unknown };
type Manejador = (solicitud: Solicitud) => Respuesta;

export function servidorFalso(manejadores: Record<string, Manejador | Respuesta>) {
  const solicitudes: Solicitud[] = [];
  document.cookie = "csrftoken=token-de-prueba";
  const falso = vi.fn(async (entrada: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(entrada), "http://localhost");
    const solicitud: Solicitud = {
      metodo: init?.method ?? "GET",
      ruta: url.pathname.replace("/api/v1", ""),
      consulta: url.searchParams,
      cuerpo:
        init?.body instanceof FormData
          ? Object.fromEntries(Array.from(init.body.entries()).map(([k, v]) => [k, typeof v === "string" ? v : `archivo:${v.name}`]))
          : init?.body
            ? JSON.parse(String(init.body))
            : undefined,
      cabeceras: (init?.headers ?? {}) as Record<string, string>,
    };
    solicitudes.push(solicitud);
    const manejador = manejadores[`${solicitud.metodo} ${solicitud.ruta}`];
    const respuesta: Respuesta =
      manejador === undefined
        ? { estado: 404, cuerpo: { codigo: "NO_ENCONTRADO", mensaje: "No existe." } }
        : typeof manejador === "function"
          ? manejador(solicitud)
          : manejador;
    const estado = respuesta.estado ?? 200;
    return new Response(estado === 204 ? null : JSON.stringify(respuesta.cuerpo ?? {}), {
      status: estado,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", falso);
  return { solicitudes, manejadores };
}

export function renderizar(ruta: string) {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const enrutador = createMemoryRouter(rutas, { initialEntries: [ruta] });
  render(
    <Proveedores cliente={cliente}>
      <RouterProvider router={enrutador} />
    </Proveedores>,
  );
  return enrutador;
}

export const NO_AUTENTICADO = { estado: 401, cuerpo: { codigo: "NO_AUTENTICADO", mensaje: "Inicie sesión para continuar." } };

export function asignacion(id: string, rol: AsignacionRol["rol"], ambito: Partial<AsignacionRol> = {}): AsignacionRol {
  return { id, rol, facultad: null, facultad_nombre: null, escuela: null, escuela_nombre: null, vigente: true, ...ambito };
}

export function sesion(asignaciones: AsignacionRol[], activa: AsignacionRol | null, acciones: Sesion["acciones"] = []): Sesion {
  return {
    usuario: { id: "u-1", nombre_completo: "Persona Ficticia Prueba" },
    asignaciones,
    rol_activo: activa,
    acciones,
  };
}

export const ADMIN = asignacion("a-admin", "ADMINISTRADOR");
export const SESION_ADMIN = sesion([ADMIN], ADMIN, [
  "ADMINISTRAR_CATALOGOS",
  "ADMINISTRAR_USUARIOS",
  "CONSULTAR_AUDITORIA",
  "CONSULTAR_EXPEDIENTE",
]);
