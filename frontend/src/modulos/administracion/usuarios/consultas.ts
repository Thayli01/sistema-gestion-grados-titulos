// Consultas y operaciones de la administración de usuarios contra la API real.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, type AsignacionNueva, type AsignacionRol, type UsuarioAdmin, type UsuarioNuevo } from "../../../api/cliente";

export interface PaginaUsuarios {
  total?: number;
  resultados?: UsuarioAdmin[];
}

export interface Facultad {
  id: string;
  nombre: string;
  activa: boolean;
}

export interface Escuela {
  id: string;
  nombre: string;
  facultad: string;
  activa: boolean;
}

export const POR_PAGINA = 20;
const RAIZ = ["admin", "usuarios"] as const;

export function useUsuarios(buscar: string, pagina: number) {
  return useQuery({
    queryKey: [...RAIZ, buscar, pagina],
    queryFn: () => api.get<PaginaUsuarios>("/admin/usuarios", { buscar, pagina }),
    placeholderData: (anterior) => anterior,
  });
}

export function useCatalogo<T>(catalogo: "facultades" | "escuelas") {
  return useQuery({
    queryKey: ["admin", "catalogos", catalogo],
    queryFn: () => api.get<T[]>(`/admin/catalogos/${catalogo}`),
    staleTime: 5 * 60_000,
  });
}

function useInvalidarUsuarios() {
  const cliente = useQueryClient();
  return () => cliente.invalidateQueries({ queryKey: ["admin", "usuarios"] });
}

export function useCrearUsuario() {
  const invalidar = useInvalidarUsuarios();
  return useMutation({
    mutationFn: (datos: UsuarioNuevo) => api.post<UsuarioAdmin>("/admin/usuarios", datos),
    onSuccess: invalidar,
  });
}

export function useAsignarRol(usuarioId: string) {
  const invalidar = useInvalidarUsuarios();
  return useMutation({
    mutationFn: (datos: AsignacionNueva) => api.post<AsignacionRol>(`/admin/usuarios/${usuarioId}/roles`, datos),
    onSuccess: invalidar,
  });
}

export function useRevocarRol() {
  const invalidar = useInvalidarUsuarios();
  return useMutation({
    mutationFn: (asignacionId: string) => api.post<AsignacionRol>(`/admin/asignaciones-rol/${asignacionId}/revocar`),
    onSuccess: invalidar,
  });
}

export function nombreCompleto(usuario: UsuarioAdmin): string {
  return [usuario.nombres, usuario.apellido_paterno, usuario.apellido_materno].filter(Boolean).join(" ");
}
