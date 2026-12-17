// Protección de rutas (T054). Solo orienta la navegación: el backend vuelve a comprobar la
// sesión, el rol activo y el permiso en cada solicitud.

import type { ReactNode } from "react";
import { Navigate } from "react-router";

import type { Accion } from "../api/cliente";
import { Alerta } from "../compartido/formulario/Campos";
import { useSesion } from "./sesion";

export function Cargando() {
  return (
    <p role="status" className="centrado">
      Cargando…
    </p>
  );
}

/** Exige sesión y rol activo; sin rol activo lleva a elegirlo. */
export function RutaProtegida({ children }: { children: ReactNode }) {
  const { sesion, cargando, error } = useSesion();
  if (cargando) {
    return <Cargando />;
  }
  if (error) {
    return (
      <main className="centrado">
        <Alerta>No se pudo conectar con el servidor. Recargue la página para intentarlo de nuevo.</Alerta>
      </main>
    );
  }
  if (!sesion) {
    // Sin ruta de retorno: quien ingrese después (otro usuario o el mismo tras vencer la sesión)
    // empieza en el panel de su rol activo y no hereda la navegación anterior.
    return <Navigate to="/ingresar" replace />;
  }
  if (!sesion.rol_activo) {
    return <Navigate to="/seleccionar-rol" replace />;
  }
  return <>{children}</>;
}

/** Exige una acción del rol activo; si no la tiene, muestra la página de permiso denegado. */
export function RequiereAccion({ accion, children }: { accion: Accion; children: ReactNode }) {
  const { puede } = useSesion();
  return puede(accion) ? <>{children}</> : <SinPermiso />;
}

export function SinPermiso() {
  return (
    <>
      <h1>Sin permiso</h1>
      <div className="tarjeta">
        <p>Su rol activo no tiene permiso para esta sección. Si tiene otro rol, puede cambiarlo en la cabecera.</p>
      </div>
    </>
  );
}

export function NoEncontrado() {
  return (
    <>
      <h1>Página no encontrada</h1>
      <div className="tarjeta">
        <p>La dirección no existe. Use el menú para continuar.</p>
      </div>
    </>
  );
}
