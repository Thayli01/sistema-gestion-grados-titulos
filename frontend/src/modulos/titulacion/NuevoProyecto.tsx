// Registro del proyecto de tesis (T110; US3; FR-011, FR-012; Art. 14–15). El backend verifica
// el grado de bachiller de cada integrante y el perfil del asesor con los servicios simulados.

import { useId, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";

import { ErrorApi } from "../../api/cliente";
import { EncabezadoPagina } from "../../compartido/EncabezadoPagina";
import { Alerta } from "../../compartido/formulario/Campos";
import { Icono } from "../../compartido/Icono";
import { useOperacion } from "../expedientes/consultas";
import { operacionesTitulacion, useDocentes } from "./consultas";

const CONDICION: Record<string, string> = { NOMBRADO: "nombrado", CONTRATADO: "contratado" };

function mensaje(problema: unknown): string {
  if (problema instanceof ErrorApi) return problema.message;
  return "No se pudo registrar el proyecto.";
}

export function NuevoProyecto() {
  const id = useId();
  const navegar = useNavigate();
  const docentes = useDocentes();
  const crear = useOperacion(operacionesTitulacion.crearProyecto);
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const f = evento.currentTarget;
    const valor = (nombre: string) => (f.elements.namedItem(nombre) as HTMLInputElement | HTMLSelectElement).value.trim();
    if (!valor("titulo") || !valor("linea_investigacion") || !valor("enfoque") || !valor("asesor_id")) {
      setError("Complete el título, la línea de investigación, el enfoque y el asesor.");
      return;
    }
    setError(null);
    try {
      const creado = await crear.mutateAsync({
        titulo: valor("titulo"),
        linea_investigacion: valor("linea_investigacion"),
        enfoque: valor("enfoque"),
        asesor_id: valor("asesor_id"),
        segundo_integrante_codigo: valor("segundo_integrante_codigo") || undefined,
      });
      void navegar(`/expedientes/${creado.id ?? ""}`);
    } catch (problema) {
      setError(mensaje(problema));
    }
  }

  return (
    <>
      <Link className="volver" to="/mis-tramites">
        <Icono nombre="flecha" />
        Volver
      </Link>
      <EncabezadoPagina titulo="Registrar proyecto de tesis">
        <p>Un proyecto tiene uno o dos integrantes (Art. 14). Se verificará el grado de bachiller de cada uno y el perfil del asesor.</p>
      </EncabezadoPagina>
      <form className="tarjeta" onSubmit={(e) => void enviar(e)} noValidate aria-labelledby={`${id}-t`}>
        <h2 id={`${id}-t`}>Datos del proyecto</h2>
        {error && <Alerta>{error}</Alerta>}
        <div className="rejilla-campos">
          <div className="campo">
            <label htmlFor={`${id}-titulo`}>Título del proyecto</label>
            <input id={`${id}-titulo`} name="titulo" maxLength={300} />
          </div>
          <div className="campo">
            <label htmlFor={`${id}-linea`}>Línea de investigación</label>
            <input id={`${id}-linea`} name="linea_investigacion" maxLength={200} />
          </div>
          <div className="campo">
            <label htmlFor={`${id}-enfoque`}>Enfoque</label>
            <select id={`${id}-enfoque`} name="enfoque" defaultValue="">
              <option value="">Elija el enfoque</option>
              <option value="CUANTITATIVO">Cuantitativo</option>
              <option value="CUALITATIVO">Cualitativo</option>
              <option value="MIXTO">Mixto</option>
            </select>
          </div>
          <div className="campo">
            <label htmlFor={`${id}-asesor`}>Asesor propuesto</label>
            <select id={`${id}-asesor`} name="asesor_id" defaultValue="" aria-describedby={`${id}-asesor-ayuda`}>
              <option value="">{docentes.isPending ? "Cargando docentes…" : "Elija un docente"}</option>
              {(docentes.data ?? []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.nombre}
                  {d.verificacion ? ` — ${CONDICION[d.verificacion.condicion] ?? d.verificacion.condicion}, ${d.verificacion.antiguedad_anios} años` : ""}
                  {d.puede_ser_asesor === false ? " (no cumple el perfil de asesor)" : ""}
                </option>
              ))}
            </select>
            <p className="campo__ayuda" id={`${id}-asesor-ayuda`}>
              Docente nombrado, o contratado con dos años o más de antigüedad (Art. 15 b, 32), según el servicio de personal docente.
            </p>
          </div>
          <div className="campo">
            <label htmlFor={`${id}-segundo`}>Código del segundo integrante (opcional)</label>
            <input id={`${id}-segundo`} name="segundo_integrante_codigo" aria-describedby={`${id}-segundo-ayuda`} />
            <p className="campo__ayuda" id={`${id}-segundo-ayuda`}>
              Solo si su Escuela Profesional admite tesis de dos integrantes.
            </p>
          </div>
        </div>
        {docentes.isError && <Alerta>No se pudo cargar la lista de docentes: {docentes.error.message}</Alerta>}
        <button type="submit" disabled={crear.isPending}>
          {crear.isPending ? "Verificando y registrando…" : "Registrar proyecto"}
        </button>
      </form>
    </>
  );
}
