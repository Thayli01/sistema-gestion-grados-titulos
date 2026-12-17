// Cliente HTTP de la API (T053; research R3, R14, R16).
//
// - Mismo origen: el proxy inverso sirve el frontend y /api/, así que la cookie de sesión
//   (HttpOnly) viaja sola con `credentials: "same-origin"`.
// - Toda solicitud que no sea GET lleva la cabecera `X-CSRFToken` con el valor de la cookie
//   `csrftoken` (no es HttpOnly). Si aún no existe, se obtiene con GET /auth/sesion, que la
//   entrega siempre, también con 401.
// - Los errores llegan como `Problema` {codigo, mensaje} o `ProblemaValidacion` {…, campos} y se
//   lanzan como `ErrorApi`. Ante un 401 o un 403 por rol activo revocado se avisa al oyente que
//   registró la sesión, para volver a la pantalla que corresponda.

import type { components, paths } from "./esquema";

export type Esquemas = components["schemas"];
export type Sesion = Esquemas["Sesion"];
export type AsignacionRol = Esquemas["AsignacionRol"];
export type Accion = Esquemas["Accion"];
export type Rol = Esquemas["Rol"];
export type UsuarioAdmin = Esquemas["UsuarioAdmin"];
export type UsuarioNuevo = Esquemas["UsuarioNuevo"];
export type AsignacionNueva = Esquemas["AsignacionNueva"];
export type ExpedienteResumen = Esquemas["ExpedienteResumen"];
/** Fila de la bandeja (GET /expedientes): ExpedienteResumen más `alerta_plazo`, que el contrato
 * solo agrega en esta respuesta. */
export type PaginaBandeja = paths["/expedientes"]["get"]["responses"][200]["content"]["application/json"];
export type FilaBandeja = NonNullable<PaginaBandeja["resultados"]>[number];
export type ExpedienteDetalle = Esquemas["ExpedienteDetalle"];
export type Etapa = Esquemas["Etapa"];
export type Documento = Esquemas["Documento"];
export type Observacion = Esquemas["Observacion"];
export type AccionDisponible = NonNullable<ExpedienteDetalle["acciones_disponibles"]>[number];
export type Requisito = NonNullable<ExpedienteDetalle["requisitos"]>[number];

export const PREFIJO_API = "/api/v1";

/** Enlace de descarga de un documento: la API verifica el permiso y audita la descarga. */
export function urlArchivo(documentoId: string): string {
  return `${PREFIJO_API}/documentos/${documentoId}/archivo`;
}

export class ErrorApi extends Error {
  readonly estado: number;
  readonly codigo: string;
  readonly campos: Record<string, string[]>;

  constructor(estado: number, codigo: string, mensaje: string, campos: Record<string, string[]> = {}) {
    super(mensaje);
    this.name = "ErrorApi";
    this.estado = estado;
    this.codigo = codigo;
    this.campos = campos;
  }
}

type Oyente = (error: ErrorApi) => void;
let oyenteSesion: Oyente | null = null;

/** Lo registra el proveedor de sesión para reaccionar a la sesión vencida o al rol revocado. */
export function registrarOyenteSesion(oyente: Oyente | null): void {
  oyenteSesion = oyente;
}

export function leerCookie(nombre: string): string | null {
  for (const parte of document.cookie.split(";")) {
    const [clave, ...valor] = parte.trim().split("=");
    if (clave === nombre) {
      return decodeURIComponent(valor.join("="));
    }
  }
  return null;
}

type Metodo = "GET" | "POST" | "PUT";
type Consulta = Record<string, string | number | boolean | undefined | null>;

interface Opciones {
  cuerpo?: unknown;
  formulario?: FormData;
  consulta?: Consulta;
}

function construirUrl(ruta: string, consulta?: Consulta): string {
  const parametros = new URLSearchParams();
  for (const [clave, valor] of Object.entries(consulta ?? {})) {
    if (valor !== undefined && valor !== null && valor !== "") {
      parametros.set(clave, String(valor));
    }
  }
  const texto = parametros.toString();
  return `${PREFIJO_API}${ruta}${texto ? `?${texto}` : ""}`;
}

async function tokenCsrf(): Promise<string> {
  let token = leerCookie("csrftoken");
  if (token === null) {
    await fetch(construirUrl("/auth/sesion"), { credentials: "same-origin" });
    token = leerCookie("csrftoken");
  }
  return token ?? "";
}

async function errorDesde(respuesta: Response): Promise<ErrorApi> {
  try {
    const cuerpo = (await respuesta.json()) as { codigo?: string; mensaje?: string; campos?: Record<string, string[]> };
    return new ErrorApi(
      respuesta.status,
      cuerpo.codigo ?? "ERROR",
      cuerpo.mensaje ?? "No se pudo completar la operación.",
      cuerpo.campos ?? {},
    );
  } catch {
    return new ErrorApi(respuesta.status, "ERROR", "No se pudo completar la operación. Intente de nuevo.");
  }
}

export async function solicitar<T>(metodo: Metodo, ruta: string, opciones: Opciones = {}): Promise<T> {
  const cabeceras: Record<string, string> = { Accept: "application/json" };
  if (metodo !== "GET") {
    cabeceras["X-CSRFToken"] = await tokenCsrf();
  }
  if (opciones.cuerpo !== undefined) {
    cabeceras["Content-Type"] = "application/json";
  }
  // Con FormData, el navegador fija Content-Type con su separador (multipart).
  const cuerpo = opciones.formulario ?? (opciones.cuerpo === undefined ? undefined : JSON.stringify(opciones.cuerpo));
  let respuesta: Response;
  try {
    respuesta = await fetch(construirUrl(ruta, opciones.consulta), {
      method: metodo,
      credentials: "same-origin",
      headers: cabeceras,
      body: cuerpo,
    });
  } catch {
    throw new ErrorApi(0, "SIN_CONEXION", "No hay conexión con el servidor. Intente de nuevo.");
  }
  if (!respuesta.ok) {
    const error = await errorDesde(respuesta);
    if (error.estado === 401 || error.codigo === "ROL_ACTIVO_REQUERIDO") {
      oyenteSesion?.(error);
    }
    throw error;
  }
  if (respuesta.status === 204) {
    return undefined as T;
  }
  return (await respuesta.json()) as T;
}

export const api = {
  get: <T>(ruta: string, consulta?: Consulta) => solicitar<T>("GET", ruta, { consulta }),
  post: <T>(ruta: string, cuerpo?: unknown) => solicitar<T>("POST", ruta, { cuerpo }),
  put: <T>(ruta: string, cuerpo?: unknown) => solicitar<T>("PUT", ruta, { cuerpo }),
  postFormulario: <T>(ruta: string, formulario: FormData) => solicitar<T>("POST", ruta, { formulario }),
};
