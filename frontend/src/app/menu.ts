// Opciones del menú. Cada una declara la acción que exige; se muestra solo si la sesión la trae
// en `acciones` (las calcula el backend). Se agregan opciones a medida que existen pantallas.

import type { Accion, Rol } from "../api/cliente";
import type { NombreIcono } from "../compartido/Icono";
import { perfilDe } from "./perfiles";

export interface OpcionMenu {
  ruta: string;
  texto: string;
  icono: NombreIcono;
  accion: Accion | null;
  /** Se oculta si el rol activo tiene esta acción (p. ej. la bandeja para el estudiante). */
  salvo?: Accion;
}

export const OPCIONES_MENU: readonly OpcionMenu[] = [
  { ruta: "/", texto: "Panel principal", icono: "inicio", accion: null },
  { ruta: "/mis-tramites", texto: "Mis trámites", icono: "tramites", accion: "CREAR_EXPEDIENTE" },
  { ruta: "/bandeja", texto: "Bandeja de expedientes", icono: "bandeja", accion: "CONSULTAR_EXPEDIENTE", salvo: "CREAR_EXPEDIENTE" },
  { ruta: "/mesa-partes", texto: "Recepción física", icono: "recepcion", accion: "REGISTRAR_RECEPCION_FISICA" },
  { ruta: "/administracion/usuarios", texto: "Usuarios y roles", icono: "usuarios", accion: "ADMINISTRAR_USUARIOS" },
  { ruta: "/administracion/catalogos", texto: "Catálogos", icono: "editar", accion: "ADMINISTRAR_CATALOGOS" },
  { ruta: "/administracion/tareas", texto: "Tareas programadas", icono: "calendario", accion: "ADMINISTRAR_CATALOGOS" },
  { ruta: "/administracion/auditoria", texto: "Auditoría", icono: "tramites", accion: "CONSULTAR_AUDITORIA" },
];

/** Opciones visibles para el rol activo, con el nombre de la bandeja propio del rol. */
export function opcionesDelRol(puede: (accion: Accion) => boolean, rol: Rol | null | undefined): OpcionMenu[] {
  const perfil = perfilDe(rol);
  return OPCIONES_MENU.filter((o) => (o.accion === null || puede(o.accion)) && !(o.salvo && puede(o.salvo))).map((o) =>
    o.ruta === "/bandeja" && perfil ? { ...o, texto: perfil.bandeja } : o,
  );
}
