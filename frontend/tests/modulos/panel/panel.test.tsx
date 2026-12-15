// Panel y bandeja por rol (T054, T056): cada rol ve sus cifras reales y sus accesos según sus
// permisos; la bandeja vacía muestra un mensaje claro.

import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { asignacion, renderizar, servidorFalso, sesion, type Solicitud } from "../../apoyo/servidor";
import { SESION_ESTUDIANTE, SESION_MESA } from "../bachiller/datos";

afterEach(() => {
  vi.unstubAllGlobals();
});

const DIRECTOR = asignacion("a-dir", "DIRECTOR_ESCUELA", { escuela: "5", escuela_nombre: "Escuela Ficticia" });
const SESION_DIRECTOR = sesion([DIRECTOR], DIRECTOR, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_DECISION", "REGISTRAR_OBSERVACION", "TRANSITAR_ETAPA"]);

describe("panel por rol", () => {
  it("Mesa de Partes ve sus pendientes de recepción y su bandeja", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_MESA },
      "GET /expedientes": (s: Solicitud) => ({ cuerpo: { total: s.consulta.get("vencidos") ? 0 : 6, resultados: [] } }),
      "GET /mesa-partes/pendientes": { cuerpo: [{ id: "e-1" }, { id: "e-2" }] },
    });
    renderizar("/");
    const pendientes = await screen.findByRole("link", { name: /Pendientes de recepción física/ });
    expect(pendientes).toHaveAttribute("href", "/mesa-partes");
    expect(await within(pendientes).findByText("2")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Expedientes en su bandeja/ })).toHaveAttribute("href", "/bandeja");
    const accesos = screen.getByRole("region", { name: "Accesos" });
    expect(within(accesos).getAllByRole("link").map((a) => a.textContent)).toEqual(["Bandeja de expedientes", "Recepción física"]);
  });

  it("el estudiante ve sus expedientes y solo el acceso a Mis trámites", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes": { cuerpo: { total: 1, resultados: [{ id: "e-1", estado: "EN_COMISION", cerrado_en: null }] } },
    });
    renderizar("/");
    expect(await screen.findByRole("link", { name: /Mis expedientes/ })).toHaveAttribute("href", "/mis-tramites");
    expect(screen.queryByRole("link", { name: /Expedientes en su bandeja/ })).not.toBeInTheDocument();
    const accesos = screen.getByRole("region", { name: "Accesos" });
    expect(within(accesos).getAllByRole("link").map((a) => a.textContent)).toEqual(["Mis trámites"]);
  });

  it("el Director ve la bandeja vacía con un mensaje claro", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_DIRECTOR },
      "GET /expedientes": { cuerpo: { total: 0, resultados: [] } },
    });
    renderizar("/bandeja");
    expect(await screen.findByRole("heading", { name: "No hay expedientes con estos filtros" })).toBeInTheDocument();
    expect(screen.getByText(/Expedientes de su ámbito como Director de Escuela Profesional — Escuela Ficticia/)).toBeInTheDocument();
  });
});
