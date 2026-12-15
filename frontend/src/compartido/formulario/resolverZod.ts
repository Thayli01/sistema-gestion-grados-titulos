// Resolver de React Hook Form para esquemas de Zod, sin dependencias adicionales.

import type { FieldErrors, FieldValues, Resolver } from "react-hook-form";
import type { ZodType } from "zod";

export function resolverZod<T extends FieldValues>(esquema: ZodType<T>): Resolver<T> {
  return async (valores) => {
    const resultado = esquema.safeParse(valores);
    if (resultado.success) {
      return { values: resultado.data, errors: {} };
    }
    const errores: Record<string, { type: string; message: string }> = {};
    for (const problema of resultado.error.issues) {
      const ruta = problema.path.join(".");
      if (ruta && !(ruta in errores)) {
        errores[ruta] = { type: problema.code, message: problema.message };
      }
    }
    return { values: {}, errors: errores as FieldErrors<T> };
  };
}
