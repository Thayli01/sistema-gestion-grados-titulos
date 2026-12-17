// Diseño base (T054, T055): encabezado institucional con el usuario, el rol activo (y su cambio)
// y el cierre de sesión; menú lateral con iconos según las acciones del rol activo, que en móvil
// se despliega con el botón «Menú»; contenido de la ruta.

import { useState, type ChangeEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { ErrorApi } from "../api/cliente";
import { describirAsignacion } from "../compartido/etiquetas";
import { Alerta } from "../compartido/formulario/Campos";
import { Icono } from "../compartido/Icono";
import { ContadorNotificaciones } from "../modulos/notificaciones/Notificaciones";
import { opcionesDelRol } from "./menu";
import { perfilDe, rutaPendiente } from "./perfiles";
import { useSesion } from "./sesion";

/** Iniciales del nombre (primer nombre y primer apellido) para el distintivo de la cabecera. */
function iniciales(nombre: string | undefined): string {
  const partes = (nombre ?? "").trim().split(/\s+/).filter(Boolean);
  return ((partes[0]?.[0] ?? "") + (partes[1]?.[0] ?? "")).toUpperCase();
}

export function DisenoBase() {
  const { sesion, puede, cambiarRol, cerrar } = useSesion();
  const navegar = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [menuAbierto, setMenuAbierto] = useState(false);
  const asignaciones = sesion?.asignaciones ?? [];
  const ubicacion = useLocation();
  const rol = sesion?.rol_activo?.rol;
  const opciones = opcionesDelRol(puede, rol);
  // Accesos de trabajo del rol: la bandeja filtrada por los estados de sus etapas.
  const pendientes = puede("CONSULTAR_EXPEDIENTE") ? (perfilDe(rol)?.pendientes ?? []) : [];

  async function alCambiarRol(evento: ChangeEvent<HTMLSelectElement>) {
    setError(null);
    try {
      await cambiarRol(evento.target.value);
      await navegar("/");
    } catch (problema) {
      setError(problema instanceof ErrorApi ? problema.message : "No se pudo cambiar el rol.");
    }
  }

  // Sin sesión, la ruta protegida lleva sola a /ingresar.
  async function salir() {
    await cerrar();
  }

  return (
    <>
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <header className="cabecera">
        <button
          type="button"
          className="boton-icono boton-menu"
          aria-expanded={menuAbierto}
          aria-controls="menu-principal"
          onClick={() => setMenuAbierto((abierto) => !abierto)}
        >
          <Icono nombre="menu" />
          <span className="visualmente-oculto">Menú</span>
        </button>
        <div className="marca">
          <span className="marca__sello" aria-hidden="true">
            UNSCH
          </span>
          <div className="marca__texto">
            <p className="cabecera__titulo">Grados y Títulos</p>
            <p className="cabecera__subtitulo">Universidad Nacional de San Cristóbal de Huamanga</p>
          </div>
        </div>
        <div className="cabecera__usuario">
          <span className="usuario__avatar" aria-hidden="true">
            {iniciales(sesion?.usuario?.nombre_completo)}
          </span>
          <div className="usuario__datos">
            <span>{sesion?.usuario?.nombre_completo}</span>
            {asignaciones.length <= 1 && <span className="usuario__rol">{describirAsignacion(sesion?.rol_activo)}</span>}
          </div>
          {asignaciones.length > 1 && (
            <>
              <label htmlFor="rol-activo" className="visualmente-oculto">
                Rol activo
              </label>
              <select id="rol-activo" value={sesion?.rol_activo?.id ?? ""} onChange={(e) => void alCambiarRol(e)}>
                {asignaciones.map((asignacion) => (
                  <option key={asignacion.id} value={asignacion.id}>
                    {describirAsignacion(asignacion)}
                  </option>
                ))}
              </select>
            </>
          )}
          <ContadorNotificaciones />
          <button type="button" className="boton-icono" onClick={() => void salir()} aria-label="Cerrar sesión">
            <Icono nombre="salir" />
            <span className="boton-icono__texto" aria-hidden="true">
              Salir
            </span>
          </button>
        </div>
      </header>
      <div className="disposicion">
        <nav id="menu-principal" className={`menu${menuAbierto ? " menu--abierto" : ""}`} aria-label="Menú principal">
          <p className="menu__titulo" aria-hidden="true">
            Navegación
          </p>
          <ul>
            {opciones.map((opcion) => (
              <li key={opcion.ruta}>
                <NavLink to={opcion.ruta} end={opcion.ruta === "/"} onClick={() => setMenuAbierto(false)}>
                  <Icono nombre={opcion.icono} />
                  {opcion.texto}
                </NavLink>
              </li>
            ))}
          </ul>
          {pendientes.length > 0 && (
            <>
              <p className="menu__titulo" id="menu-trabajo">
                Mi trabajo
              </p>
              <ul aria-labelledby="menu-trabajo">
                {pendientes.map((p) => {
                  const ruta = rutaPendiente(p);
                  const activa = `${ubicacion.pathname}${ubicacion.search}` === ruta;
                  return (
                    <li key={p.clave}>
                      <Link to={ruta} aria-current={activa ? "page" : undefined} onClick={() => setMenuAbierto(false)}>
                        <Icono nombre="flecha" />
                        {p.nombre}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </nav>
        <main id="contenido" className="contenido" tabIndex={-1}>
          {error && <Alerta>{error}</Alerta>}
          <Outlet />
        </main>
      </div>
    </>
  );
}
