// Diferenciación por actor: menú, panel («pendientes de su etapa» con cifras reales de la API) y
// bandeja según el rol activo; los permisos siguen viniendo de las acciones de la sesión.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Rol, Sesion } from "../../../src/api/cliente";
import { asignacion, renderizar, servidorFalso, sesion, SESION_ADMIN, type Solicitud } from "../../apoyo/servidor";
import { SESION_ESTUDIANTE, SESION_MESA } from "../bachiller/datos";

afterEach(() => {
  vi.unstubAllGlobals();
});

const ACADEMICAS: Sesion["acciones"] = ["CONSULTAR_EXPEDIENTE", "REGISTRAR_DECISION", "REGISTRAR_OBSERVACION", "TRANSITAR_ETAPA"];
const AMBITO = { facultad: "1", facultad_nombre: "Facultad Ficticia", escuela: "5", escuela_nombre: "Escuela Ficticia" };

function sesionDe(rol: Rol, acciones: Sesion["acciones"] = ACADEMICAS) {
  const a = asignacion(`a-${rol}`, rol, AMBITO);
  return sesion([a], a, acciones);
}

/** Bandeja falsa: el total depende del estado pedido, para distinguir cada pendiente. */
const TOTALES: Record<string, number> = { EN_ESCUELA: 3, DICTAMINADO: 1, PROYECTO_RECIBIDO: 2, EN_COMISION: 4, OBSERVADO: 2, POR_PROGRAMAR: 5, TESIS_EN_REVISION: 6, EN_UNIDAD_CGT: 7 };
function bandejaPorEstado(s: Solicitud) {
  const estado = s.consulta.get("estado");
  return { cuerpo: { total: estado ? (TOTALES[estado] ?? 0) : 9, resultados: [] } };
}

async function menu() {
  return screen.findByRole("navigation", { name: "Menú principal" });
}

/** Enlace de la sección «Pendientes de su etapa» del panel (el menú repite el nombre). */
function enPendientes(nombre: RegExp) {
  return within(screen.getByRole("region", { name: "Pendientes de su etapa" })).getByRole("link", { name: nombre });
}

function textosMenu(nav: HTMLElement) {
  return within(nav).getAllByRole("link").map((a) => a.textContent);
}

describe("diferenciación por actor", () => {
  it("el Director de Escuela ve su panel, sus pendientes con cifras reales y su menú de trabajo", async () => {
    const { solicitudes } = servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("DIRECTOR_ESCUELA") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/");
    expect(await screen.findByRole("heading", { name: "Panel de la Dirección de Escuela" })).toBeInTheDocument();
    const pendientes = screen.getByRole("region", { name: "Pendientes de su etapa" });
    const aComision = within(pendientes).getByRole("link", { name: /Por tramitar a la Comisión dictaminadora/ });
    expect(aComision).toHaveAttribute("href", "/bandeja?procedimiento=BACHILLER&estado=EN_ESCUELA");
    expect(await within(aComision).findByText("3")).toBeInTheDocument();
    expect(await within(pendientes).findByText("2")).toBeInTheDocument(); // proyectos por nominar
    expect(solicitudes.some((s) => s.consulta.get("estado") === "DICTAMINADO" && s.consulta.get("procedimiento") === "BACHILLER")).toBe(true);
    const nav = await menu();
    expect(textosMenu(nav)).toEqual([
      "Panel principal",
      "Expedientes de la Escuela",
      "Por tramitar a la Comisión dictaminadora",
      "Dictámenes por elevar al Decanato",
      "Proyectos por nominar jurado",
    ]);
  });

  it("la Comisión dictaminadora ve los expedientes por dictaminar y los observados", async () => {
    servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("COMISION_DICTAMINADORA") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/");
    expect(await screen.findByRole("heading", { name: "Panel de la Comisión dictaminadora" })).toBeInTheDocument();
    const porDictaminar = within(screen.getByRole("region", { name: "Pendientes de su etapa" })).getByRole("link", { name: /Por dictaminar/ });
    expect(porDictaminar).toHaveAttribute("href", "/bandeja?estado=EN_COMISION");
    expect(await within(porDictaminar).findByText("4")).toBeInTheDocument();
    expect(within(await menu()).getByRole("link", { name: "Expedientes por dictaminar" })).toHaveAttribute("href", "/bandeja");
  });

  it("el Decano ve las tareas del Decanato y no las de la Comisión ni de la Unidad", async () => {
    servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("DECANO") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/");
    expect(await screen.findByRole("heading", { name: "Panel del Decanato" })).toBeInTheDocument();
    const programar = enPendientes(/Sustentaciones por programar/);
    expect(await within(programar).findByText("5")).toBeInTheDocument();
    const nav = await menu();
    expect(within(nav).getByRole("link", { name: "Expedientes de la Facultad" })).toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Por dictaminar" })).not.toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: "Por revisión de la Unidad" })).not.toBeInTheDocument();
  });

  it("Asesor y Jurado, con las mismas acciones, ven paneles y menús distintos", async () => {
    servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("JURADO") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/");
    expect(await screen.findByRole("heading", { name: "Panel del Jurado" })).toBeInTheDocument();
    const tesis = enPendientes(/Tesis por dictaminar/);
    expect(tesis).toHaveAttribute("href", "/bandeja?procedimiento=TITULACION_TESIS&estado=TESIS_EN_REVISION");
    expect(await within(tesis).findByText("6")).toBeInTheDocument();
    const menuJurado = textosMenu(await menu());
    vi.unstubAllGlobals();
    document.body.innerHTML = "";

    servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("ASESOR") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/");
    expect(await screen.findByRole("heading", { name: "Panel del Asesor" })).toBeInTheDocument();
    const menuAsesor = textosMenu(await menu());
    expect(menuAsesor).toContain("Tesis que asesora");
    expect(menuAsesor).not.toEqual(menuJurado);
    expect(menuAsesor).not.toContain("Tesis por dictaminar");
  });

  it("la Unidad CGT ve los expedientes elevados a la Unidad y al Consejo Universitario", async () => {
    servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("UNIDAD_CGT") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/");
    expect(await screen.findByRole("heading", { name: "Panel de la Unidad de Certificación, Grados y Títulos" })).toBeInTheDocument();
    const revision = enPendientes(/Por revisión de la Unidad/);
    expect(await within(revision).findByText("7")).toBeInTheDocument();
    expect(within(await menu()).getByRole("link", { name: "Por decisión del Consejo Universitario" })).toBeInTheDocument();
  });

  it("el Personal administrativo ve que el sistema registra los actos, no los emite", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: sesionDe("PERSONAL_ADMINISTRATIVO", [...ACADEMICAS, "REVISAR_DOCUMENTACION"]) },
      "GET /expedientes": bandejaPorEstado,
    });
    renderizar("/");
    expect(await screen.findByRole("note")).toHaveTextContent("no emite resoluciones oficiales");
    expect(enPendientes(/Actos de la Facultad por registrar/)).toBeInTheDocument();
  });

  it("el estudiante no ve opciones de administración ni pendientes de etapa", async () => {
    servidorFalso({ "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE }, "GET /expedientes": { cuerpo: { total: 0, resultados: [] } } });
    renderizar("/");
    const nav = await menu();
    expect(textosMenu(nav)).toEqual(["Panel principal", "Mis trámites"]);
    expect(screen.queryByRole("region", { name: "Pendientes de su etapa" })).not.toBeInTheDocument();
  });

  it("Mesa de Partes solo tiene la bandeja y la recepción física", async () => {
    servidorFalso({ "GET /auth/sesion": { cuerpo: SESION_MESA }, "GET /expedientes": bandejaPorEstado, "GET /mesa-partes/pendientes": { cuerpo: [] } });
    renderizar("/");
    expect(textosMenu(await menu())).toEqual(["Panel principal", "Bandeja de expedientes", "Recepción física"]);
  });

  it("el administrador llega a los módulos de administración", async () => {
    servidorFalso({ "GET /auth/sesion": { cuerpo: SESION_ADMIN }, "GET /expedientes": bandejaPorEstado, "GET /admin/usuarios": { cuerpo: { total: 1 } } });
    renderizar("/");
    expect(await screen.findByRole("heading", { name: "Panel de administración" })).toBeInTheDocument();
    const nav = await menu();
    for (const opcion of ["Usuarios y roles", "Catálogos", "Tareas programadas", "Auditoría"]) {
      expect(within(nav).getByRole("link", { name: opcion })).toBeInTheDocument();
    }
  });

  it("un rol académico no entra a la administración aunque escriba la ruta", async () => {
    const { solicitudes } = servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("DECANO") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/administracion/auditoria");
    expect(await screen.findByRole("heading", { name: "Sin permiso" })).toBeInTheDocument();
    expect(solicitudes.some((s) => s.ruta.startsWith("/admin"))).toBe(false);
  });

  it("al cambiar de rol el menú y el panel se actualizan sin cerrar sesión", async () => {
    const director = asignacion("a-dir", "DIRECTOR_ESCUELA", AMBITO);
    const jurado = asignacion("a-jur", "JURADO", AMBITO);
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: sesion([director, jurado], director, ACADEMICAS) },
      "PUT /auth/rol-activo": { cuerpo: sesion([director, jurado], jurado, ACADEMICAS) },
      "GET /expedientes": bandejaPorEstado,
    });
    renderizar("/");
    expect(within(await menu()).getByRole("link", { name: "Expedientes de la Escuela" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Rol activo"), { target: { value: "a-jur" } });
    expect(await screen.findByRole("heading", { name: "Panel del Jurado" })).toBeInTheDocument();
    const nav = await menu();
    await waitFor(() => expect(within(nav).getByRole("link", { name: "Expedientes como jurado" })).toBeInTheDocument());
    expect(within(nav).queryByRole("link", { name: "Expedientes de la Escuela" })).not.toBeInTheDocument();
    expect(solicitudes.filter((s) => s.metodo !== "GET").map((s) => `${s.metodo} ${s.ruta}`)).toEqual(["PUT /auth/rol-activo"]);
  });

  it("la bandeja abierta desde un pendiente lleva el nombre del rol y del pendiente", async () => {
    const { solicitudes } = servidorFalso({ "GET /auth/sesion": { cuerpo: sesionDe("COMISION_DICTAMINADORA") }, "GET /expedientes": bandejaPorEstado });
    renderizar("/bandeja?estado=EN_COMISION");
    expect(await screen.findByRole("heading", { name: "Expedientes por dictaminar" })).toBeInTheDocument();
    expect(screen.getByText(/Mostrando: Por dictaminar\./)).toBeInTheDocument();
    await waitFor(() => expect(solicitudes.some((s) => s.ruta === "/expedientes" && s.consulta.get("estado") === "EN_COMISION")).toBe(true));
  });
});
