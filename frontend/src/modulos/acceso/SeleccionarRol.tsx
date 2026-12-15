// Selección del rol activo (T054; FR-026b): con varias asignaciones vigentes, la sesión no tiene
// rol activo hasta elegirlo.

import { useState } from "react";
import { Navigate, useNavigate } from "react-router";

import { ErrorApi } from "../../api/cliente";
import { Cargando } from "../../app/Guardias";
import { useSesion } from "../../app/sesion";
import { describirAsignacion } from "../../compartido/etiquetas";
import { Alerta } from "../../compartido/formulario/Campos";

export function SeleccionarRol() {
  const { sesion, cargando, cambiarRol, cerrar } = useSesion();
  const navegar = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  if (cargando) {
    return <Cargando />;
  }
  if (!sesion) {
    return <Navigate to="/ingresar" replace />;
  }
  const asignaciones = sesion.asignaciones ?? [];

  async function elegir(id: string) {
    setError(null);
    setEnviando(true);
    try {
      await cambiarRol(id);
      await navegar("/", { replace: true });
    } catch (problema) {
      setError(problema instanceof ErrorApi ? problema.message : "No se pudo cambiar el rol.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main id="contenido" className="acceso">
      <div className="acceso__marco">
        <section className="acceso__identidad" aria-label="Universidad Nacional de San Cristóbal de Huamanga">
          <span className="marca__sello" aria-hidden="true">
            UNSCH
          </span>
          <h1>Elija con qué rol trabajará</h1>
          <p>
            {sesion.usuario?.nombre_completo}, tiene varios roles. Cada acción queda registrada con el rol que elija; puede
            cambiarlo después sin cerrar sesión.
          </p>
        </section>
        <section className="acceso__formulario" aria-label="Roles disponibles">
          {error && <Alerta>{error}</Alerta>}
          {asignaciones.length === 0 ? (
            <Alerta>No tiene roles vigentes. Comuníquese con el administrador del sistema.</Alerta>
          ) : (
            <ul className="lista-roles">
              {asignaciones.map((asignacion) => (
                <li key={asignacion.id}>
                  <span>{describirAsignacion(asignacion)}</span>
                  <button type="button" disabled={enviando} onClick={() => void elegir(asignacion.id ?? "")}>
                    Usar este rol
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p>
            <button type="button" className="secundario" onClick={() => void cerrar()}>
              Cerrar sesión
            </button>
          </p>
        </section>
      </div>
    </main>
  );
}
