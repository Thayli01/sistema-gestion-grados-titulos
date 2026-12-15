// Catálogos (T083, T085; FR-029): facultades, escuelas, requisitos, plazos y días no laborables.
// Todo se lee y se guarda con la API, que valida los campos, impide cambiar códigos y audita cada
// cambio. No hay borrado: los elementos se desactivan. Los cambios solo rigen para expedientes
// nuevos (los expedientes en curso conservan sus parámetros congelados).

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";

import { api, ErrorApi } from "../../../api/cliente";
import { EncabezadoPagina } from "../../../compartido/EncabezadoPagina";
import { Alerta, Aviso } from "../../../compartido/formulario/Campos";

type Fila = Record<string, string | number | boolean | null>;
type Tipo = "texto" | "largo" | "numero" | "fecha" | "logico" | "opcion" | "facultad" | "escuela";

interface Campo {
  nombre: string;
  etiqueta: string;
  tipo: Tipo;
  opciones?: Record<string, string>;
  /** No se modifica una vez creado (la API responde CAMPO_NO_MODIFICABLE). */
  fijo?: boolean;
  opcional?: boolean;
}

const PROCEDIMIENTOS = { BACHILLER: "Grado de bachiller", TITULACION_TESIS: "Título por tesis" };
const SUBPROCESOS = { "": "—", PROYECTO: "Proyecto", EJECUCION: "Ejecución", SUSTENTACION: "Sustentación", TRAMITE_TITULO: "Trámite del título" };
const TIPOS_DATO = { ARCHIVO_PDF: "Archivo PDF", ARCHIVO_IMAGEN: "Imagen", DATO: "Dato", VERIFICACION_EXTERNA: "Verificación externa" };
const UNIDADES = { DIAS_HABILES: "Días hábiles", HORAS: "Horas", MESES: "Meses" };
const ALCANCES = { NACIONAL: "Nacional", REGIONAL: "Regional", INSTITUCIONAL: "Institucional" };

interface DefinicionCatalogo {
  titulo: string;
  campos: Campo[];
  columnas: string[];
}

const CATALOGOS = {
  facultades: {
    titulo: "Facultades",
    campos: [
      { nombre: "codigo", etiqueta: "Código", tipo: "texto", fijo: true },
      { nombre: "nombre", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "activa", etiqueta: "Activa", tipo: "logico" },
    ],
    columnas: ["codigo", "nombre", "activa"],
  },
  escuelas: {
    titulo: "Escuelas profesionales",
    campos: [
      { nombre: "codigo", etiqueta: "Código", tipo: "texto", fijo: true },
      { nombre: "nombre", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "facultad", etiqueta: "Facultad", tipo: "facultad" },
      { nombre: "permite_tesis_grupal", etiqueta: "Admite tesis de dos integrantes (Art. 14)", tipo: "logico" },
      { nombre: "activa", etiqueta: "Activa", tipo: "logico" },
    ],
    columnas: ["codigo", "nombre", "facultad", "permite_tesis_grupal", "activa"],
  },
  requisitos: {
    titulo: "Requisitos",
    campos: [
      { nombre: "procedimiento", etiqueta: "Procedimiento", tipo: "opcion", opciones: PROCEDIMIENTOS, fijo: true },
      { nombre: "subproceso", etiqueta: "Fase (solo título por tesis)", tipo: "opcion", opciones: SUBPROCESOS, fijo: true, opcional: true },
      { nombre: "codigo", etiqueta: "Código", tipo: "texto", fijo: true },
      { nombre: "articulo", etiqueta: "Artículo", tipo: "texto" },
      { nombre: "descripcion", etiqueta: "Descripción (texto del reglamento)", tipo: "largo" },
      { nombre: "tipo_dato", etiqueta: "Tipo de dato", tipo: "opcion", opciones: TIPOS_DATO },
      { nombre: "obligatorio", etiqueta: "Obligatorio", tipo: "logico" },
      { nombre: "escuela", etiqueta: "Escuela (vacío: todas; Art. 1)", tipo: "escuela", opcional: true },
      { nombre: "vigente", etiqueta: "Vigente", tipo: "logico" },
    ],
    columnas: ["procedimiento", "subproceso", "articulo", "codigo", "escuela", "vigente"],
  },
  plazos: {
    titulo: "Plazos",
    campos: [
      { nombre: "codigo", etiqueta: "Código", tipo: "texto", fijo: true },
      { nombre: "descripcion", etiqueta: "Descripción", tipo: "largo" },
      { nombre: "articulo", etiqueta: "Artículo", tipo: "texto" },
      { nombre: "cantidad", etiqueta: "Cantidad", tipo: "numero" },
      { nombre: "unidad", etiqueta: "Unidad", tipo: "opcion", opciones: UNIDADES },
      { nombre: "escuela", etiqueta: "Escuela (vacío: general; con escuela, ajusta un plazo general, Art. 1)", tipo: "escuela", opcional: true },
    ],
    columnas: ["codigo", "articulo", "cantidad", "unidad", "escuela"],
  },
  "dias-no-laborables": {
    titulo: "Días no laborables",
    campos: [
      { nombre: "fecha", etiqueta: "Fecha", tipo: "fecha" },
      { nombre: "descripcion", etiqueta: "Descripción", tipo: "texto" },
      { nombre: "alcance", etiqueta: "Alcance", tipo: "opcion", opciones: ALCANCES },
    ],
    columnas: ["fecha", "descripcion", "alcance"],
  },
} satisfies Record<string, DefinicionCatalogo>;
type ClaveCatalogo = keyof typeof CATALOGOS;

function useLista(catalogo: string) {
  return useQuery({ queryKey: ["admin", "catalogos", catalogo], queryFn: () => api.get<Fila[]>(`/admin/catalogos/${catalogo}`) });
}

function useGuardar(catalogo: string) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: ({ id, datos }: { id?: string; datos: Record<string, unknown> }) =>
      id ? api.put<Fila>(`/admin/catalogos/${catalogo}/${id}`, datos) : api.post<Fila>(`/admin/catalogos/${catalogo}`, datos),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["admin", "catalogos"] }),
  });
}

function mensaje(problema: unknown): string {
  if (problema instanceof ErrorApi) {
    return [problema.message, ...Object.entries(problema.campos).map(([campo, m]) => `${campo}: ${m.join(" ")}`)].join(" ");
  }
  return "No se pudo guardar.";
}

export function Catalogos() {
  const [parametros, setParametros] = useSearchParams();
  const pedido = parametros.get("catalogo") ?? "";
  const catalogo: ClaveCatalogo = pedido in CATALOGOS ? (pedido as ClaveCatalogo) : "plazos";
  const definicion: DefinicionCatalogo = CATALOGOS[catalogo];
  const lista = useLista(catalogo);
  const facultades = useLista("facultades");
  const escuelas = useLista("escuelas");
  const [editando, setEditando] = useState<Fila | "nuevo" | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const etiqueta = (c: string) => definicion.campos.find((x) => x.nombre === c)?.etiqueta.split(" (")[0] ?? c;
  const nombre = (lista: Fila[] | undefined, id: unknown) => (id ? String(lista?.find((f) => f.id === String(id))?.nombre ?? id) : "Todas");

  function mostrar(campo: Campo | undefined, valor: Fila[string] | undefined): string {
    if (!campo) return String(valor ?? "");
    if (campo.tipo === "logico") return valor ? "Sí" : "No";
    if (campo.tipo === "facultad") return nombre(facultades.data, valor);
    if (campo.tipo === "escuela") return nombre(escuelas.data, valor);
    if (campo.opciones) return campo.opciones[String(valor ?? "")] ?? String(valor ?? "");
    return String(valor ?? "");
  }

  return (
    <>
      <EncabezadoPagina
        titulo="Catálogos"
        descripcion="Los cambios rigen para los expedientes nuevos: los expedientes en curso conservan los requisitos y plazos con los que se crearon. Cada cambio queda en la auditoría."
      />
      <div className="tarjeta filtros">
        <div>
          <label htmlFor="catalogo">Catálogo</label>
          <select
            id="catalogo"
            value={catalogo}
            onChange={(e) => {
              setEditando(null);
              setAviso(null);
              setParametros({ catalogo: e.target.value });
            }}
          >
            {Object.entries(CATALOGOS).map(([clave, c]) => (
              <option key={clave} value={clave}>
                {c.titulo}
              </option>
            ))}
          </select>
        </div>
        <div>
          <button type="button" onClick={() => setEditando("nuevo")}>
            Agregar a {definicion.titulo.toLowerCase()}
          </button>
        </div>
      </div>
      {aviso && <Aviso>{aviso}</Aviso>}
      {editando && (
        <FormularioElemento
          key={editando === "nuevo" ? "nuevo" : String(editando.id)}
          catalogo={catalogo}
          campos={definicion.campos}
          inicial={editando === "nuevo" ? null : editando}
          facultades={facultades.data ?? []}
          escuelas={escuelas.data ?? []}
          onCancelar={() => setEditando(null)}
          onGuardado={(texto) => {
            setEditando(null);
            setAviso(texto);
          }}
        />
      )}
      <section className="seccion" aria-labelledby="lista-catalogo">
        <h2 id="lista-catalogo">{definicion.titulo}</h2>
        {lista.isPending && <p role="status">Cargando…</p>}
        {lista.isError && <Alerta>{lista.error.message}</Alerta>}
        {lista.data && lista.data.length === 0 && <p>El catálogo está vacío.</p>}
        {lista.data && lista.data.length > 0 && (
          <div className="tabla-contenedor">
            <table className="tabla-apilable">
              <caption className="visualmente-oculto">{definicion.titulo}</caption>
              <thead>
                <tr>
                  {definicion.columnas.map((c) => (
                    <th key={c} scope="col">
                      {etiqueta(c)}
                    </th>
                  ))}
                  <th scope="col">
                    <span className="visualmente-oculto">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {lista.data.map((fila) => (
                  <tr key={String(fila.id)}>
                    {definicion.columnas.map((c) => (
                      <td key={c} data-rotulo={etiqueta(c)}>
                        {mostrar(definicion.campos.find((x) => x.nombre === c), fila[c])}
                      </td>
                    ))}
                    <td data-rotulo="Acciones">
                      <button type="button" className="secundario" onClick={() => setEditando(fila)} aria-label={`Editar ${String(fila.codigo ?? fila.fecha ?? fila.id)}`}>
                        Editar
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function FormularioElemento({
  catalogo,
  campos,
  inicial,
  facultades,
  escuelas,
  onCancelar,
  onGuardado,
}: {
  catalogo: string;
  campos: Campo[];
  inicial: Fila | null;
  facultades: Fila[];
  escuelas: Fila[];
  onCancelar: () => void;
  onGuardado: (aviso: string) => void;
}) {
  const id = useId();
  const guardar = useGuardar(catalogo);
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const datos: Record<string, unknown> = {};
    const faltan: string[] = [];
    for (const campo of campos) {
      if (inicial && campo.fijo) continue;
      const control = f.elements.namedItem(campo.nombre) as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
      if (campo.tipo === "logico") {
        datos[campo.nombre] = (control as HTMLInputElement).checked;
        continue;
      }
      const valor = control.value.trim();
      if (!valor && !campo.opcional) faltan.push(campo.etiqueta.split(" (")[0] ?? campo.etiqueta);
      datos[campo.nombre] = campo.tipo === "numero" ? Number(valor) : (campo.tipo === "escuela" || campo.tipo === "facultad") && !valor ? null : valor;
    }
    if (faltan.length > 0) {
      setError(`Complete: ${faltan.join(", ")}.`);
      return;
    }
    setError(null);
    try {
      await guardar.mutateAsync({ id: inicial ? String(inicial.id) : undefined, datos });
      onGuardado(inicial ? "Cambios guardados. Rigen para los expedientes nuevos." : "Elemento agregado.");
    } catch (problema) {
      setError(mensaje(problema));
    }
  }

  function control(campo: Campo) {
    const cid = `${id}-${campo.nombre}`;
    const valor = inicial?.[campo.nombre];
    const bloqueado = Boolean(inicial && campo.fijo);
    const opciones =
      campo.tipo === "facultad" || campo.tipo === "escuela"
        ? { ...(campo.opcional ? { "": "—" } : {}), ...Object.fromEntries((campo.tipo === "facultad" ? facultades : escuelas).map((x) => [String(x.id), String(x.nombre)])) }
        : campo.opciones;
    if (campo.tipo === "logico") {
      return (
        <div className="campo" key={campo.nombre}>
          <label>
            <input type="checkbox" name={campo.nombre} defaultChecked={inicial ? Boolean(valor) : true} /> {campo.etiqueta}
          </label>
        </div>
      );
    }
    return (
      <div className="campo" key={campo.nombre}>
        <label htmlFor={cid}>{campo.etiqueta}</label>
        {opciones ? (
          <select id={cid} name={campo.nombre} defaultValue={valor == null ? "" : String(valor)} disabled={bloqueado}>
            {!campo.opcional && !(campo.tipo === "facultad" || campo.tipo === "escuela") && <option value="">Elija una opción</option>}
            {!campo.opcional && campo.tipo === "facultad" && <option value="">Elija la facultad</option>}
            {Object.entries(opciones).map(([clave, texto]) => (
              <option key={clave} value={clave}>
                {texto}
              </option>
            ))}
          </select>
        ) : campo.tipo === "largo" ? (
          <textarea id={cid} name={campo.nombre} defaultValue={valor == null ? "" : String(valor)} />
        ) : (
          <input
            id={cid}
            name={campo.nombre}
            type={campo.tipo === "numero" ? "number" : campo.tipo === "fecha" ? "date" : "text"}
            min={campo.tipo === "numero" ? 1 : undefined}
            defaultValue={valor == null ? "" : String(valor)}
            disabled={bloqueado}
          />
        )}
        {bloqueado && <p className="campo__ayuda">No se modifica una vez creado.</p>}
      </div>
    );
  }

  return (
    <form className="tarjeta" onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
      <h2 id={`${id}-t`}>{inicial ? `Editar ${String(inicial.codigo ?? inicial.fecha ?? "")}` : "Nuevo elemento"}</h2>
      {error && <Alerta>{error}</Alerta>}
      <div className="rejilla-campos">{campos.map(control)}</div>
      <div className="acciones">
        <button type="submit" disabled={guardar.isPending}>
          {guardar.isPending ? "Guardando…" : "Guardar"}
        </button>
        <button type="button" className="secundario" onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
