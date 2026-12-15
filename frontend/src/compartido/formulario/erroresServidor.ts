// Pasa los errores por campo de la API (`ProblemaValidacion.campos`) a React Hook Form.

import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

import { ErrorApi } from "../../api/cliente";

/** Asigna los errores de los campos conocidos y devuelve el mensaje general para la alerta. */
export function aplicarErroresServidor<T extends FieldValues>(
  error: unknown,
  campos: readonly Path<T>[],
  setError: UseFormSetError<T>,
): string | null {
  if (!(error instanceof ErrorApi)) {
    return "No se pudo completar la operación. Intente de nuevo.";
  }
  const otros: string[] = [];
  for (const [campo, mensajes] of Object.entries(error.campos)) {
    if ((campos as readonly string[]).includes(campo)) {
      setError(campo as Path<T>, { type: "servidor", message: mensajes.join(" ") });
    } else {
      otros.push(...mensajes);
    }
  }
  return [error.message, ...otros].join(" ");
}
