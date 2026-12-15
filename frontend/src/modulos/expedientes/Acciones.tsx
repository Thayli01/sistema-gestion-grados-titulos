// Acciones disponibles del expediente para el rol activo (FR-003, FR-007, FR-008). Cada acción
// usa la ruta que indica su `tipo`. Las decisiones (🔒) exigen el documento emitido con su
// número y fecha: el sistema nunca decide por la autoridad.

import { useId, useState, type FormEvent } from "react";

import { ErrorApi, type AccionDisponible } from "../../api/cliente";
import { NOMBRE_DECISION } from "../../compartido/etiquetas";
import { Alerta } from "../../compartido/formulario/Campos";
import { operaciones, useOperacion } from "./consultas";

function mensaje(problema: unknown): string {
  if (problema instanceof ErrorApi) {
    return [problema.message, ...Object.entries(problema.campos).map(([campo, m]) => `${campo}: ${m.join(" ")}`)].join(" ");
  }
  return "No se pudo completar la acción.";
}

function BotonAccion({ expedienteId, accion, confirmar }: { expedienteId: string; accion: AccionDisponible; confirmar?: string }) {
  const enviar = useOperacion(operaciones.enviar);
  const transitar = useOperacion(operaciones.transitar);
  const [error, setError] = useState<string | null>(null);
  const pendiente = enviar.isPending || transitar.isPending;

  async function ejecutar() {
    if (confirmar && !window.confirm(confirmar)) return;
    setError(null);
    try {
      if (accion.tipo === "ENVIO") {
        await enviar.mutateAsync({ id: expedienteId, subproceso_id: accion.subproceso_id });
      } else {
        await transitar.mutateAsync({ id: expedienteId, accion: accion.accion ?? "", subproceso_id: accion.subproceso_id });
      }
    } catch (problema) {
      setError(mensaje(problema));
    }
  }

  return (
    <div>
      {error && <Alerta>{error}</Alerta>}
      <button type="button" disabled={pendiente} onClick={() => void ejecutar()}>
        {pendiente ? "Procesando…" : accion.etiqueta}
      </button>
    </div>
  );
}

function FormularioObservacion({ expedienteId, subprocesoId }: { expedienteId: string; subprocesoId?: string | null }) {
  const id = useId();
  const observar = useOperacion(operaciones.observar);
  const [error, setError] = useState<string | null>(null);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const texto = (formulario.elements.namedItem("observaciones") as HTMLTextAreaElement).value;
    const observaciones = texto.split("\n").map((l) => l.trim()).filter(Boolean);
    if (observaciones.length === 0) {
      setError("Escriba al menos una observación.");
      return;
    }
    setError(null);
    try {
      await observar.mutateAsync({ id: expedienteId, observaciones, subproceso_id: subprocesoId });
      formulario.reset();
    } catch (problema) {
      setError(mensaje(problema));
    }
  }

  return (
    <form onSubmit={(e) => void enviar(e)} className="tarjeta" noValidate>
      <h3>Registrar observaciones</h3>
      {error && <Alerta>{error}</Alerta>}
      <label htmlFor={`${id}-obs`}>Observaciones (una por línea)</label>
      <textarea id={`${id}-obs`} name="observaciones" />
      <p>
        <button type="submit" disabled={observar.isPending}>
          Registrar observaciones
        </button>
      </p>
    </form>
  );
}

function FormularioDecision({ expedienteId, accion }: { expedienteId: string; accion: AccionDisponible }) {
  const id = useId();
  const decidir = useOperacion(operaciones.decidir);
  const [error, setError] = useState<string | null>(null);
  const tipo = accion.tipo_decision ?? "";
  // Disposición Novena: el acto resolutivo de la sustentación registra la URL del repositorio.
  const pideUrl = tipo === "APROBACION_SUSTENTACION";
  const claseInicial = tipo.startsWith("DICTAMEN") ? "DICTAMEN" : tipo.startsWith("ACUERDO") ? "RESOLUCION" : "ACTO_ADMINISTRATIVO";

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const valor = (nombre: string) => (formulario.elements.namedItem(nombre) as HTMLInputElement | HTMLSelectElement).value.trim();
    const archivo = (formulario.elements.namedItem("archivo") as HTMLInputElement).files?.[0];
    if (!valor("numero") || !valor("fecha_emision") || !archivo || !valor("resultado")) {
      setError("Complete el resultado, la clase, el número, la fecha y el archivo del documento emitido.");
      return;
    }
    const adicionales: Record<string, unknown> = {};
    if (pideUrl) {
      if (!/^https?:\/\//.test(valor("url_repositorio"))) {
        setError("Escriba la URL de la tesis en el repositorio institucional (empieza con https://).");
        return;
      }
      adicionales.url_repositorio = valor("url_repositorio");
    }
    const documento = new FormData();
    documento.set("clase", valor("clase"));
    documento.set("numero", valor("numero"));
    documento.set("fecha_emision", valor("fecha_emision"));
    documento.set("archivo", archivo);
    setError(null);
    try {
      await decidir.mutateAsync({ id: expedienteId, tipo, resultado: valor("resultado"), documento, subproceso_id: accion.subproceso_id, adicionales });
      formulario.reset();
    } catch (problema) {
      setError(mensaje(problema));
    }
  }

  return (
    <form onSubmit={(e) => void enviar(e)} className="tarjeta" noValidate aria-labelledby={`${id}-titulo`}>
      <h3 id={`${id}-titulo`}>Registrar: {NOMBRE_DECISION[tipo] ?? tipo}</h3>
      <p className="campo__ayuda">Se registra la decisión que ya emitió la autoridad competente, con su documento.</p>
      {error && <Alerta>{error}</Alerta>}
      <div className="rejilla-campos">
        <div className="campo">
          <label htmlFor={`${id}-resultado`}>Resultado</label>
          <select id={`${id}-resultado`} name="resultado" defaultValue="">
            <option value="">Elija el resultado</option>
            <option value="FAVORABLE">Favorable</option>
            <option value="DESFAVORABLE">Desfavorable</option>
          </select>
        </div>
        <div className="campo">
          <label htmlFor={`${id}-clase`}>Clase de documento</label>
          <select id={`${id}-clase`} name="clase" defaultValue={claseInicial}>
            <option value="DICTAMEN">Dictamen</option>
            <option value="ACTO_ADMINISTRATIVO">Acto administrativo</option>
            <option value="RESOLUCION">Resolución</option>
            <option value="ACTA">Acta</option>
          </select>
        </div>
        <div className="campo">
          <label htmlFor={`${id}-numero`}>Número del documento</label>
          <input id={`${id}-numero`} name="numero" />
        </div>
        <div className="campo">
          <label htmlFor={`${id}-fecha`}>Fecha de emisión</label>
          <input id={`${id}-fecha`} name="fecha_emision" type="date" />
        </div>
        <div className="campo">
          <label htmlFor={`${id}-archivo`}>Archivo del documento</label>
          <input id={`${id}-archivo`} name="archivo" type="file" accept="application/pdf,image/jpeg,image/png" />
        </div>
        {pideUrl && (
          <div className="campo">
            <label htmlFor={`${id}-url`}>URL de la tesis en el repositorio</label>
            <input id={`${id}-url`} name="url_repositorio" type="url" placeholder="https://" />
          </div>
        )}
      </div>
      <button type="submit" disabled={decidir.isPending}>
        {decidir.isPending ? "Registrando…" : "Registrar decisión"}
      </button>
    </form>
  );
}

export function AccionesExpediente({
  expedienteId,
  acciones,
  omitirDecisiones = [],
}: {
  expedienteId: string;
  acciones: AccionDisponible[];
  /** Decisiones que se registran con un formulario propio (p. ej. la nominación del jurado). */
  omitirDecisiones?: string[];
}) {
  // La recepción física se registra desde la pantalla de Mesa de Partes.
  const visibles = acciones.filter((a) => a.tipo !== "RECEPCION" && !omitirDecisiones.includes(a.tipo_decision ?? ""));
  if (visibles.length === 0) {
    return <p>No tiene acciones pendientes sobre este expediente con su rol activo.</p>;
  }
  return (
    <div className="acciones-expediente">
      {visibles.map((accion) => {
        const clave = `${accion.accion}-${accion.tipo_decision ?? ""}-${accion.subproceso_id ?? ""}`;
        if (accion.tipo === "OBSERVACION") return <FormularioObservacion key={clave} expedienteId={expedienteId} subprocesoId={accion.subproceso_id} />;
        if (accion.tipo === "DECISION") return <FormularioDecision key={clave} expedienteId={expedienteId} accion={accion} />;
        return (
          <BotonAccion
            key={clave}
            expedienteId={expedienteId}
            accion={accion}
            confirmar={accion.tipo === "ENVIO" ? "¿Enviar la solicitud? Después deberá presentar el expediente físico en Mesa de Partes." : undefined}
          />
        );
      })}
    </div>
  );
}
