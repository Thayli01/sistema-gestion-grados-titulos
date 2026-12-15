// Bandeja (T108, T116, T123): marca "Vencido" según la condición calculada, aviso de plazo por
// vencer con la alerta registrada, filtro por fase de la titulación y contador de notificaciones
// no leídas que se actualiza al volver a consultar. Contra la API simulada.

import { focusManager } from "@tanstack/react-query";
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderizar, servidorFalso } from "../../apoyo/servidor";
import { SESION_COMISION } from "../bachiller/datos";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function fila(codigo: string, cambios: Record<string, unknown> = {}) {
  return {
    id: `id-${codigo}`,
    codigo,
    numero_expediente_oficial: null,
    procedimiento: "BACHILLER",
    estado: "EN_COMISION",
    subproceso_actual: null,
    subproceso_id: null,
    integrante: null,
    integrantes: ["DEMO-0015"],
    escuela: "Escuela Ficticia",
    etapa_actual: "BAC_COMISION",
    vence: "2026-12-15T23:59:59-05:00",
    vencida: false,
    alerta_plazo: null,
    creado_en: "2026-12-01T10:00:00-05:00",
    cerrado_en: null,
    ...cambios,
  };
}

describe("bandeja: plazos y filtros", () => {
  it("marca vencido por la condición calculada y avisa los plazos por vencer", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_COMISION },
      "GET /notificaciones": { cuerpo: [] },
      "GET /expedientes": {
        cuerpo: {
          total: 3,
          resultados: [
            fila("BAC-2026-000008", { vencida: true, alerta_plazo: "VENCIDO" }),
            fila("BAC-2026-000009", { alerta_plazo: "POR_VENCER" }),
            // Alerta VENCIDO registrada pero la condición calculada dice que no venció: no se marca.
            fila("BAC-2026-000010", { alerta_plazo: "VENCIDO" }),
          ],
        },
      },
    });
    renderizar("/bandeja");
    const tabla = await screen.findByRole("table", { name: "Expedientes de su bandeja" });
    const [vencido, porVencer, otro] = within(tabla).getAllByRole("row").slice(1) as [HTMLElement, HTMLElement, HTMLElement];
    expect(within(vencido).getByText("Vencido")).toBeInTheDocument();
    expect(within(vencido).queryByText("Por vencer")).not.toBeInTheDocument();
    expect(within(porVencer).getByText("Por vencer")).toBeInTheDocument();
    expect(within(otro).queryByText("Vencido")).not.toBeInTheDocument();
    expect(screen.getByText(/1 expediente\(s\) de esta página con el plazo de su etapa por vencer/)).toHaveTextContent("no cambia el estado");
  });

  it("filtra por procedimiento y fase de la titulación", async () => {
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_COMISION },
      "GET /notificaciones": { cuerpo: [] },
      "GET /expedientes": { cuerpo: { total: 0, resultados: [] } },
    });
    renderizar("/bandeja");
    const filtros = await screen.findByRole("search");
    expect(within(filtros).queryByLabelText("Fase")).not.toBeInTheDocument();
    fireEvent.change(within(filtros).getByLabelText("Procedimiento"), { target: { value: "TITULACION_TESIS" } });
    fireEvent.change(await within(filtros).findByLabelText("Fase"), { target: { value: "SUSTENTACION" } });
    await waitFor(() =>
      expect(solicitudes.some((s) => s.ruta === "/expedientes" && s.consulta.get("subproceso") === "SUSTENTACION" && s.consulta.get("procedimiento") === "TITULACION_TESIS")).toBe(true),
    );
    // Al cambiar a bachiller, la fase desaparece y deja de enviarse.
    fireEvent.change(within(filtros).getByLabelText("Procedimiento"), { target: { value: "BACHILLER" } });
    await waitFor(() => expect(within(filtros).queryByLabelText("Fase")).not.toBeInTheDocument());
    const ultima = solicitudes.filter((s) => s.ruta === "/expedientes").at(-1);
    expect(ultima?.consulta.get("subproceso")).toBeNull();
    expect(ultima?.consulta.get("procedimiento")).toBe("BACHILLER");
  });

  it("el contador de no leídas se actualiza al volver a consultar", async () => {
    let pendientes = 1;
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_COMISION },
      "GET /expedientes": { cuerpo: { total: 0, resultados: [] } },
      "GET /notificaciones": () => ({
        cuerpo: Array.from({ length: pendientes }, (_, i) => ({
          id: `n-${i}`, tipo: "POR_VENCER", mensaje: "Plazo por vencer.", expediente_id: "e-1",
          creada_en: "2026-12-14T10:00:00-05:00", leida_en: null,
        })),
      }),
    });
    renderizar("/bandeja");
    expect(await screen.findByRole("link", { name: "Notificaciones: 1 sin leer" })).toBeInTheDocument();
    pendientes = 3; // revisar_plazos registró dos alertas más
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
    expect(await screen.findByRole("link", { name: "Notificaciones: 3 sin leer" })).toBeInTheDocument();
  });
});
