// Usuarios y roles (T081, T082): búsqueda, paginación y gestión de los roles del usuario elegido.

import { useState, type FormEvent } from "react";
import { Link, useLocation, useSearchParams } from "react-router";

import { EncabezadoPagina } from "../../../compartido/EncabezadoPagina";
import { describirAsignacion } from "../../../compartido/etiquetas";
import { Alerta, Aviso } from "../../../compartido/formulario/Campos";
import { Icono } from "../../../compartido/Icono";
import { GestionRoles } from "./GestionRoles";
import { nombreCompleto, POR_PAGINA, useUsuarios } from "./consultas";

export function Usuarios() {
  const [parametros, setParametros] = useSearchParams();
  const ubicacion = useLocation();
  const aviso = (ubicacion.state as { aviso?: string } | null)?.aviso;
  const buscar = parametros.get("buscar") ?? "";
  const pagina = Math.max(1, Number(parametros.get("pagina") ?? "1") || 1);
  const seleccion = parametros.get("seleccion");
  const [texto, setTexto] = useState(buscar);
  const consulta = useUsuarios(buscar, pagina);
  const usuarios = consulta.data?.resultados ?? [];
  const total = consulta.data?.total ?? 0;
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA));
  const elegido = usuarios.find((u) => u.id === seleccion);

  function cambiar(valores: Record<string, string | null>) {
    const nuevos = new URLSearchParams(parametros);
    for (const [clave, valor] of Object.entries(valores)) {
      if (valor) nuevos.set(clave, valor);
      else nuevos.delete(clave);
    }
    setParametros(nuevos);
  }

  function buscarUsuarios(evento: FormEvent) {
    evento.preventDefault();
    cambiar({ buscar: texto.trim() || null, pagina: null, seleccion: null });
  }

  return (
    <>
      <EncabezadoPagina titulo="Usuarios y roles" descripcion="Cree cuentas y asigne o revoque roles con su ámbito. Cada operación queda en la auditoría.">
        <Link className="boton" to="/administracion/usuarios/nuevo">
          <Icono nombre="mas" />
          Nuevo usuario
        </Link>
      </EncabezadoPagina>
      {aviso && <Aviso>{aviso}</Aviso>}

      <form role="search" onSubmit={buscarUsuarios} className="tarjeta filtros">
        <div>
          <label htmlFor="buscar-usuarios">Buscar por DNI, nombre o correo</label>
          <input id="buscar-usuarios" type="search" value={texto} onChange={(e) => setTexto(e.target.value)} />
        </div>
        <div>
          <button type="submit">Buscar</button>
        </div>
      </form>

      {consulta.isError && <Alerta>{consulta.error.message}</Alerta>}
      <p role="status" className="contador">
        {consulta.isPending ? "Cargando usuarios…" : `${total} usuario(s) encontrado(s).`}
      </p>

      {usuarios.length > 0 && (
        <div className="tabla-contenedor">
          <table className="tabla-apilable">
            <caption className="visualmente-oculto">Usuarios, página {pagina} de {paginas}</caption>
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">DNI</th>
                <th scope="col">Correo</th>
                <th scope="col">Roles vigentes</th>
                <th scope="col">
                  <span className="visualmente-oculto">Acciones</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {usuarios.map((usuario) => {
                const vigentes = (usuario.asignaciones ?? []).filter((a) => a.vigente);
                const abierto = usuario.id === seleccion;
                return (
                  <tr key={usuario.id}>
                    <td data-rotulo="Nombre">{nombreCompleto(usuario)}</td>
                    <td data-rotulo="DNI">{usuario.dni}</td>
                    <td data-rotulo="Correo">{usuario.correo}</td>
                    <td data-rotulo="Roles vigentes">
                      {vigentes.length === 0
                        ? "Sin roles"
                        : vigentes.map((a) => (
                            <span key={a.id} className="etiqueta">
                              {describirAsignacion(a)}
                            </span>
                          ))}
                    </td>
                    <td data-rotulo="Acciones">
                      <button
                        type="button"
                        className="secundario"
                        aria-expanded={abierto}
                        aria-controls={abierto ? "gestion-roles" : undefined}
                        onClick={() => cambiar({ seleccion: abierto ? null : (usuario.id ?? null) })}
                      >
                        {abierto ? "Cerrar roles" : "Gestionar roles"}
                        <span className="visualmente-oculto"> de {nombreCompleto(usuario)}</span>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {paginas > 1 && (
        <nav className="paginacion" aria-label="Paginación de usuarios">
          <button type="button" className="secundario" disabled={pagina <= 1} onClick={() => cambiar({ pagina: String(pagina - 1) })}>
            Anterior
          </button>
          <span>
            Página {pagina} de {paginas}
          </span>
          <button type="button" className="secundario" disabled={pagina >= paginas} onClick={() => cambiar({ pagina: String(pagina + 1) })}>
            Siguiente
          </button>
        </nav>
      )}

      {elegido && <GestionRoles key={elegido.id} usuario={elegido} />}
    </>
  );
}
