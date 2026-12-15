// Tareas programadas (T123): última ejecución de revisar_plazos y advertencia si no hay una
// ejecución exitosa reciente. Contra la API simulada.

import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderizar, SESION_ADMIN, servidorFalso } from "../../apoyo/servidor";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const EXITOSA = {
  tarea: "REVISAR_PLAZOS", inicio: "2026-12-14T09:00:00-05:00", fin: "2026-12-14T09:00:02-05:00",
  estado: "EXITOSA", alertas_registradas: 2, notificaciones_creadas: 5, detalle: null, error: null,
};

describe("tareas programadas", () => {
  it("muestra la última ejecución de revisar_plazos", async () => {
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ADMIN },
      "GET /notificaciones": { cuerpo: [] },
      "GET /admin/tareas/revisar-plazos/ultima-ejecucion": { cuerpo: { ultima: EXITOSA, ultima_exitosa: EXITOSA, advertencia: false } },
    });
    renderizar("/administracion/tareas");
    const ultima = await screen.findByRole("group", { name: "Última ejecución" });
    expect(within(ultima).getByText("Exitosa")).toBeInTheDocument();
    expect(within(ultima).getByText("Alertas registradas").nextSibling).toHaveTextContent("2");
    expect(within(ultima).getByText("Notificaciones creadas").nextSibling).toHaveTextContent("5");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Última ejecución exitosa" })).not.toBeInTheDocument();
  });

  it("advierte si la última ejecución falló y no hay una exitosa reciente", async () => {
    const fallida = { ...EXITOSA, inicio: "2026-12-14T12:00:00-05:00", estado: "FALLIDA", error: "Error de conexión" };
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ADMIN },
      "GET /notificaciones": { cuerpo: [] },
      "GET /admin/tareas/revisar-plazos/ultima-ejecucion": { cuerpo: { ultima: fallida, ultima_exitosa: EXITOSA, advertencia: true } },
    });
    renderizar("/administracion/tareas");
    expect(await screen.findByRole("alert")).toHaveTextContent("No hay una revisión de plazos exitosa en las últimas 3 horas");
    expect(within(screen.getByRole("group", { name: "Última ejecución" })).getByText("Error de conexión")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Última ejecución exitosa" })).toBeInTheDocument();
  });
});
