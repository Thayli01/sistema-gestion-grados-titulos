// Bandeja por rol activo y ámbito (T056; FR-004): filtros por procedimiento, fase (titulación,
// T108), estado, búsqueda y vencidos; marca de vencido y aviso de plazo por vencer (T123).

import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";

import { perfilDe } from "../../app/perfiles";
import { useSesion } from "../../app/sesion";
import { EncabezadoPagina } from "../../compartido/EncabezadoPagina";
import { EstadoVacio } from "../../compartido/EstadoVacio";
import { describirAsignacion, NOMBRE_ESTADO, NOMBRE_PROCEDIMIENTO, NOMBRE_SUBPROCESO } from "../../compartido/etiquetas";
import { Alerta } from "../../compartido/formulario/Campos";
import { TablaBandeja } from "../../compartido/TablaBandeja";
import { useExpedientes } from "./consultas";

const POR_PAGINA = 20;

export function Bandeja() {
  const { sesion } = useSesion();
  const [parametros, setParametros] = useSearchParams();
  const procedimiento = parametros.get("procedimiento") ?? "";
  const subproceso = procedimiento === "TITULACION_TESIS" ? (parametros.get("subproceso") ?? "") : "";
  const estado = parametros.get("estado") ?? "";
  const buscar = parametros.get("buscar") ?? "";
  const vencidos = parametros.get("vencidos") === "1";
  const pagina = Math.max(1, Number(parametros.get("pagina") ?? "1") || 1);
  const [texto, setTexto] = useState(buscar);
  const perfil = perfilDe(sesion?.rol_activo?.rol);
  // Si los filtros coinciden con un pendiente de las etapas del rol, se nombra en el encabezado.
  const pendiente = perfil?.pendientes.find((p) => p.estado === estado && (p.procedimiento ?? "") === procedimiento);
  const consulta = useExpedientes({ procedimiento, subproceso, estado, buscar, vencidos, pagina });
  const porVencer = (consulta.data?.resultados ?? []).filter((e) => e.alerta_plazo === "POR_VENCER" && !e.vencida).length;
  const total = consulta.data?.total ?? 0;
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA));

  function cambiar(valores: Record<string, string | null>) {
    const nuevos = new URLSearchParams(parametros);
    for (const [clave, valor] of Object.entries(valores)) {
      if (valor) nuevos.set(clave, valor);
      else nuevos.delete(clave);
    }
    if (!("pagina" in valores)) nuevos.delete("pagina");
    setParametros(nuevos);
  }

  function filtrar(evento: FormEvent) {
    evento.preventDefault();
    cambiar({ buscar: texto.trim() || null });
  }

  return (
    <>
      <EncabezadoPagina
        titulo={perfil?.bandeja ?? "Bandeja de expedientes"}
        descripcion={`Expedientes de su ámbito como ${describirAsignacion(sesion?.rol_activo)}. Abra uno para ver sus etapas y las acciones que le corresponden.${pendiente ? ` Mostrando: ${pendiente.nombre}.` : ""}`}
      />
      <form role="search" onSubmit={filtrar} className="tarjeta filtros">
        <div>
          <label htmlFor="filtro-procedimiento">Procedimiento</label>
          <select id="filtro-procedimiento" value={procedimiento} onChange={(e) => cambiar({ procedimiento: e.target.value || null, subproceso: null })}>
            <option value="">Todos</option>
            {Object.entries(NOMBRE_PROCEDIMIENTO).map(([valor, nombre]) => (
              <option key={valor} value={valor}>
                {nombre}
              </option>
            ))}
          </select>
        </div>
        {procedimiento === "TITULACION_TESIS" && (
          <div>
            <label htmlFor="filtro-subproceso">Fase</label>
            <select id="filtro-subproceso" value={subproceso} onChange={(e) => cambiar({ subproceso: e.target.value || null })}>
              <option value="">Todas</option>
              {Object.entries(NOMBRE_SUBPROCESO).map(([valor, nombre]) => (
                <option key={valor} value={valor}>
                  {nombre}
                </option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label htmlFor="filtro-estado">Estado</label>
          <select id="filtro-estado" value={estado} onChange={(e) => cambiar({ estado: e.target.value || null })}>
            <option value="">Todos</option>
            {Object.entries(NOMBRE_ESTADO).map(([valor, nombre]) => (
              <option key={valor} value={valor}>
                {nombre}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="filtro-buscar">Código, número oficial o nombre</label>
          <input id="filtro-buscar" type="search" value={texto} onChange={(e) => setTexto(e.target.value)} />
        </div>
        <label className="filtros__casilla">
          <input type="checkbox" checked={vencidos} onChange={(e) => cambiar({ vencidos: e.target.checked ? "1" : null })} /> Solo con plazo vencido
        </label>
        <div>
          <button type="submit">Buscar</button>
        </div>
      </form>
      {consulta.isError && <Alerta>{consulta.error.message}</Alerta>}
      {porVencer > 0 && (
        <div role="status" className="alerta">
          {porVencer} expediente(s) de esta página con el plazo de su etapa por vencer (2 días hábiles o menos). El aviso no cambia el estado del expediente.
        </div>
      )}
      <p role="status" className="contador">
        {consulta.isPending ? "Cargando…" : `${total} expediente(s).`}
      </p>
      {consulta.isSuccess && total === 0 ? (
        <EstadoVacio icono="bandeja" titulo="No hay expedientes con estos filtros">
          <p>Cuando un expediente de su ámbito llegue a una etapa que le corresponde, aparecerá aquí.</p>
        </EstadoVacio>
      ) : (
        (consulta.data?.resultados ?? []).length > 0 && <TablaBandeja expedientes={consulta.data?.resultados ?? []} titulo="Expedientes de su bandeja" />
      )}
      {paginas > 1 && (
        <nav className="paginacion" aria-label="Paginación de la bandeja">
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
    </>
  );
}
