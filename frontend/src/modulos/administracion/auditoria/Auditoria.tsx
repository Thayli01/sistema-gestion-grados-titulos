// Consulta general de auditoría (T084, T085; FR-027): filtros por usuario (DNI), acción y fechas.
// La API devuelve como máximo 500 registros, del más reciente al más antiguo, y audita la consulta.
// La bitácora no guarda direcciones IP.

import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { api, ErrorApi, type UsuarioAdmin } from "../../../api/cliente";
import { EncabezadoPagina } from "../../../compartido/EncabezadoPagina";
import { fechaHora } from "../../../compartido/formato";
import { Alerta } from "../../../compartido/formulario/Campos";
import type { PaginaUsuarios } from "../usuarios/consultas";

interface Registro {
  fecha_hora: string;
  id: string;
  usuario: string | null;
  rol_activo: string | null;
  accion: string;
  entidad: string;
  entidad_id: string;
  resumen: Record<string, unknown>;
}

type Filtros = Record<string, string>;

export function Auditoria() {
  const [filtros, setFiltros] = useState<Filtros>({});
  const [error, setError] = useState<string | null>(null);
  const [usuarios, setUsuarios] = useState<Record<string, UsuarioAdmin>>({});
  const consulta = useQuery({
    queryKey: ["admin", "auditoria", filtros],
    queryFn: () => api.get<Registro[]>("/auditoria", filtros),
  });

  async function buscar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const valor = (n: string) => (f.elements.namedItem(n) as HTMLInputElement).value.trim();
    const nuevos: Filtros = {};
    setError(null);
    if (valor("dni")) {
      try {
        const pagina = await api.get<PaginaUsuarios>("/admin/usuarios", { buscar: valor("dni"), pagina: 1 });
        const usuario = (pagina.resultados ?? []).find((u) => u.dni === valor("dni"));
        if (!usuario) {
          setError("No hay un usuario con ese DNI.");
          return;
        }
        nuevos.usuario = usuario.id ?? "";
        setUsuarios((u) => ({ ...u, [usuario.id ?? ""]: usuario }));
      } catch (problema) {
        setError(problema instanceof ErrorApi ? problema.message : "No se pudo buscar el usuario.");
        return;
      }
    }
    for (const n of ["accion", "desde", "hasta"]) if (valor(n)) nuevos[n] = valor(n);
    if (nuevos.desde && nuevos.hasta && nuevos.desde > nuevos.hasta) {
      setError("La fecha final es anterior a la inicial.");
      return;
    }
    setFiltros(nuevos);
  }

  const registros = consulta.data ?? [];
  const problema = consulta.error instanceof ErrorApi ? [consulta.error.message, ...Object.values(consulta.error.campos).flat()].join(" ") : consulta.error?.message;

  return (
    <>
      <EncabezadoPagina titulo="Auditoría" descripcion="Quién hizo qué, cuándo y con qué rol. Se muestran hasta 500 registros, del más reciente al más antiguo." />
      <form role="search" aria-label="Filtros de auditoría" onSubmit={(e) => void buscar(e)} className="tarjeta filtros" noValidate>
        <div>
          <label htmlFor="aud-dni">DNI del usuario</label>
          <input id="aud-dni" name="dni" inputMode="numeric" />
        </div>
        <div>
          <label htmlFor="aud-accion">Acción</label>
          <input id="aud-accion" name="accion" placeholder="p. ej. CATALOGO_MODIFICADO" />
        </div>
        <div>
          <label htmlFor="aud-desde">Desde</label>
          <input id="aud-desde" name="desde" type="date" />
        </div>
        <div>
          <label htmlFor="aud-hasta">Hasta</label>
          <input id="aud-hasta" name="hasta" type="date" />
        </div>
        <div>
          <button type="submit">Consultar</button>
        </div>
      </form>
      {error && <Alerta>{error}</Alerta>}
      {problema && <Alerta>{problema}</Alerta>}
      {consulta.isPending && <p role="status">Cargando…</p>}
      {consulta.isSuccess && registros.length === 0 && <p>No hay registros con esos filtros.</p>}
      {registros.length > 0 && (
        <div className="tabla-contenedor">
          <table className="tabla-apilable">
            <caption className="visualmente-oculto">Registros de auditoría</caption>
            <thead>
              <tr>
                <th scope="col">Fecha y hora</th>
                <th scope="col">Usuario</th>
                <th scope="col">Rol activo</th>
                <th scope="col">Acción</th>
                <th scope="col">Entidad</th>
                <th scope="col">Resumen</th>
              </tr>
            </thead>
            <tbody>
              {registros.map((r) => (
                <tr key={`${r.id}-${r.fecha_hora}`}>
                  <td data-rotulo="Fecha y hora">{fechaHora(r.fecha_hora)}</td>
                  <td data-rotulo="Usuario">{r.usuario ? (usuarios[r.usuario]?.dni ?? r.usuario) : "Sistema"}</td>
                  <td data-rotulo="Rol activo">{r.rol_activo ?? "—"}</td>
                  <td data-rotulo="Acción">{r.accion}</td>
                  <td data-rotulo="Entidad">{r.entidad}</td>
                  <td data-rotulo="Resumen">
                    <code>{JSON.stringify(r.resumen)}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
