// Formato de fechas en hora de Lima.

const FECHA_HORA = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeStyle: "short", timeZone: "America/Lima" });
const FECHA = new Intl.DateTimeFormat("es-PE", { dateStyle: "medium", timeZone: "America/Lima" });

export function fechaHora(valor: string | null | undefined): string {
  return valor ? FECHA_HORA.format(new Date(valor)) : "";
}

export function fecha(valor: string | null | undefined): string {
  return valor ? FECHA.format(new Date(valor.length === 10 ? `${valor}T12:00:00-05:00` : valor)) : "";
}
