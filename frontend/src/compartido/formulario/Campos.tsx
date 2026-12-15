// Campos de formulario accesibles (T055; FR-032; Principio IX): cada campo tiene su etiqueta
// visible, y su mensaje de error queda asociado con `aria-describedby` y `aria-invalid`.

import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";
import type { UseFormRegisterReturn } from "react-hook-form";

interface Base {
  etiqueta: string;
  registro: UseFormRegisterReturn;
  error?: string | undefined;
  ayuda?: string | undefined;
}

/** Adornos opcionales del campo de texto: un icono al inicio y un control al final. */
interface Adornos {
  inicio?: ReactNode;
  final?: ReactNode;
}

function Descripcion({ id, ayuda, error }: { id: string; ayuda?: string | undefined; error?: string | undefined }) {
  return (
    <>
      {ayuda && (
        <p id={`${id}-ayuda`} className="campo__ayuda">
          {ayuda}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="campo__error">
          {error}
        </p>
      )}
    </>
  );
}

function describedBy(id: string, ayuda?: string, error?: string): string | undefined {
  const ids = [ayuda ? `${id}-ayuda` : "", error ? `${id}-error` : ""].filter(Boolean);
  return ids.length ? ids.join(" ") : undefined;
}

export function CampoTexto({
  etiqueta,
  registro,
  error,
  ayuda,
  inicio,
  final,
  ...resto
}: Base & Adornos & Omit<InputHTMLAttributes<HTMLInputElement>, "id" | "name">) {
  const id = useId();
  const entrada = (
    <input
      id={id}
      aria-invalid={error ? true : undefined}
      aria-describedby={describedBy(id, ayuda, error)}
      {...resto}
      {...registro}
    />
  );
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      {inicio || final ? (
        <div className="campo__control">
          {inicio && <span className="campo__inicio">{inicio}</span>}
          {entrada}
          {final}
        </div>
      ) : (
        entrada
      )}
      <Descripcion id={id} ayuda={ayuda} error={error} />
    </div>
  );
}

export function CampoSeleccion({
  etiqueta,
  registro,
  error,
  ayuda,
  children,
  ...resto
}: Base & { children: ReactNode } & Omit<SelectHTMLAttributes<HTMLSelectElement>, "id" | "name">) {
  const id = useId();
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      <select
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, ayuda, error)}
        {...resto}
        {...registro}
      >
        {children}
      </select>
      <Descripcion id={id} ayuda={ayuda} error={error} />
    </div>
  );
}

/** Mensaje de error general de un formulario o de una operación: se anuncia al aparecer. */
export function Alerta({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="alerta alerta--error">
      {children}
    </div>
  );
}

export function Aviso({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="alerta alerta--exito">
      {children}
    </div>
  );
}
