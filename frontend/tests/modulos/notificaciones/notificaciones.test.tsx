// Notificaciones (T048, T116; FR-024): contador de no leídas en la cabecera, bandeja con marcar
// como leída y enlace al expediente, y alertas de plazo en el detalle. Contra la API simulada.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderizar, servidorFalso } from "../../apoyo/servidor";
import { detalle, SESION_COMISION, SESION_ESTUDIANTE } from "../bachiller/datos";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const NOTIFICACIONES = [
  { id: "n-1", tipo: "VENCIDO", mensaje: "Venció el plazo de la etapa Comisión del expediente BAC-2026-000001 (14/12/2026 23:59).", expediente_id: "e-1", creada_en: "2026-12-15T10:00:00-05:00", leida_en: null },
  { id: "n-2", tipo: "OBSERVACION", mensaje: "Su expediente BAC-2026-000001 tiene observaciones (ronda 1).", expediente_id: "e-1", creada_en: "2026-12-14T09:00:00-05:00", leida_en: null },
  { id: "n-3", tipo: "DECISION", mensaje: "Se registró una decisión.", expediente_id: "e-1", creada_en: "2026-12-10T09:00:00-05:00", leida_en: "2026-12-10T10:00:00-05:00" },
];

describe("notificaciones", () => {
  it("muestra el contador de no leídas, lista las notificaciones y marca una como leída", async () => {
    let leidas = new Set<string>(["n-3"]);
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes": { cuerpo: { total: 0, resultados: [] } },
      "GET /notificaciones": (s) => ({
        cuerpo: NOTIFICACIONES.map((n) => ({ ...n, leida_en: leidas.has(n.id) ? "2026-12-15T11:00:00-05:00" : null })).filter(
          (n) => s.consulta.get("no_leidas") !== "true" || !n.leida_en,
        ),
      }),
      "POST /notificaciones/n-2/leer": () => {
        leidas = new Set([...leidas, "n-2"]);
        return { estado: 204 };
      },
    });
    renderizar("/notificaciones");
    expect(await screen.findByRole("link", { name: "Notificaciones: 2 sin leer" })).toBeInTheDocument();
    const lista = await screen.findByRole("list", { name: "Notificaciones" });
    const [primera, segunda, tercera] = within(lista).getAllByRole("listitem") as [HTMLElement, HTMLElement, HTMLElement];
    expect(within(lista).getAllByRole("listitem")).toHaveLength(3);
    expect(primera).toHaveTextContent("Plazo vencido");
    expect(primera).toHaveTextContent("Venció el plazo de la etapa Comisión");
    expect(within(primera).getByRole("link", { name: "Ver expediente" })).toHaveAttribute("href", "/expedientes/e-1");
    expect(within(tercera).queryByRole("button", { name: "Marcar como leída" })).not.toBeInTheDocument();

    fireEvent.click(within(segunda).getByRole("button", { name: "Marcar como leída" }));
    await waitFor(() => expect(solicitudes.some((s) => s.metodo === "POST" && s.ruta === "/notificaciones/n-2/leer")).toBe(true));
    expect(await screen.findByRole("link", { name: "Notificaciones: 1 sin leer" })).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText("Solo no leídas"));
    await waitFor(() => expect(within(screen.getByRole("list", { name: "Notificaciones" })).getAllByRole("listitem")).toHaveLength(1));
  });

  it("sin notificaciones muestra un mensaje claro", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_COMISION },
      "GET /notificaciones": { cuerpo: [] },
    });
    renderizar("/notificaciones");
    expect(await screen.findByRole("heading", { name: "No tiene notificaciones" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Notificaciones: 0 sin leer" })).toBeInTheDocument();
  });

  it("el detalle muestra las alertas de plazo registradas, sin cambiar el estado", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_COMISION },
      "GET /notificaciones": { cuerpo: [] },
      "GET /expedientes/e-1": {
        cuerpo: detalle({
          estado: "EN_COMISION",
          alertas_plazo: [
            { tipo: "VENCIDO", etapa: "Dictamen de la Comisión", subproceso: null, subproceso_id: null, vence: "2026-12-14T23:59:59-05:00", detectada_en: "2026-12-15T08:00:00-05:00" },
          ],
        }),
      },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
    });
    renderizar("/expedientes/e-1");
    const alertas = await screen.findByRole("region", { name: "Alertas de plazo" });
    expect(alertas).toHaveTextContent("Vencido");
    expect(alertas).toHaveTextContent("Dictamen de la Comisión");
    expect(alertas).toHaveTextContent("el expediente no cambia de estado");
  });
});
