// Rutas de la aplicación (T054).

import type { RouteObject } from "react-router";

import { Ingresar } from "../modulos/acceso/Ingresar";
import { SeleccionarRol } from "../modulos/acceso/SeleccionarRol";
import { Auditoria } from "../modulos/administracion/auditoria/Auditoria";
import { Catalogos } from "../modulos/administracion/catalogos/Catalogos";
import { Tareas } from "../modulos/administracion/tareas/Tareas";
import { NuevoUsuario } from "../modulos/administracion/usuarios/NuevoUsuario";
import { Usuarios } from "../modulos/administracion/usuarios/Usuarios";
import { Bandeja } from "../modulos/expedientes/Bandeja";
import { DetalleExpediente } from "../modulos/expedientes/DetalleExpediente";
import { RecepcionFisica } from "../modulos/mesa-partes/RecepcionFisica";
import { Panel } from "../modulos/panel/Panel";
import { MisTramites } from "../modulos/seguimiento/MisTramites";
import { Notificaciones } from "../modulos/notificaciones/Notificaciones";
import { NuevoProyecto } from "../modulos/titulacion/NuevoProyecto";
import { DisenoBase } from "./DisenoBase";
import { NoEncontrado, RequiereAccion, RutaProtegida, SinPermiso } from "./Guardias";

export const rutas: RouteObject[] = [
  { path: "/ingresar", element: <Ingresar /> },
  { path: "/seleccionar-rol", element: <SeleccionarRol /> },
  {
    element: (
      <RutaProtegida>
        <DisenoBase />
      </RutaProtegida>
    ),
    children: [
      { index: true, element: <Panel /> },
      {
        path: "administracion/usuarios",
        element: (
          <RequiereAccion accion="ADMINISTRAR_USUARIOS">
            <Usuarios />
          </RequiereAccion>
        ),
      },
      {
        path: "administracion/usuarios/nuevo",
        element: (
          <RequiereAccion accion="ADMINISTRAR_USUARIOS">
            <NuevoUsuario />
          </RequiereAccion>
        ),
      },
      {
        path: "administracion/catalogos",
        element: (
          <RequiereAccion accion="ADMINISTRAR_CATALOGOS">
            <Catalogos />
          </RequiereAccion>
        ),
      },
      {
        path: "administracion/tareas",
        element: (
          <RequiereAccion accion="ADMINISTRAR_CATALOGOS">
            <Tareas />
          </RequiereAccion>
        ),
      },
      {
        path: "administracion/auditoria",
        element: (
          <RequiereAccion accion="CONSULTAR_AUDITORIA">
            <Auditoria />
          </RequiereAccion>
        ),
      },
      {
        path: "mis-tramites",
        element: (
          <RequiereAccion accion="CREAR_EXPEDIENTE">
            <MisTramites />
          </RequiereAccion>
        ),
      },
      {
        path: "titulacion/nuevo",
        element: (
          <RequiereAccion accion="CREAR_EXPEDIENTE">
            <NuevoProyecto />
          </RequiereAccion>
        ),
      },
      {
        path: "bandeja",
        element: (
          <RequiereAccion accion="CONSULTAR_EXPEDIENTE">
            <Bandeja />
          </RequiereAccion>
        ),
      },
      {
        path: "expedientes/:id",
        element: (
          <RequiereAccion accion="CONSULTAR_EXPEDIENTE">
            <DetalleExpediente />
          </RequiereAccion>
        ),
      },
      {
        path: "mesa-partes",
        element: (
          <RequiereAccion accion="REGISTRAR_RECEPCION_FISICA">
            <RecepcionFisica />
          </RequiereAccion>
        ),
      },
      { path: "notificaciones", element: <Notificaciones /> },
      { path: "sin-permiso", element: <SinPermiso /> },
      { path: "*", element: <NoEncontrado /> },
    ],
  },
];
