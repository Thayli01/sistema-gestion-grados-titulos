// "Mis trámites" (T064, T073): resumen y tarjetas de expedientes, «Continuar solicitud» del
// borrador, registro de la solicitud cuando no hay otra en curso, estado vacío y reintento.

import { fireEvent, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ExpedienteResumen } from "../../../src/api/cliente";
import { renderizar, servidorFalso } from "../../apoyo/servidor";
import { detalle, SESION_ESTUDIANTE } from "../bachiller/datos";

afterEach(() => {
  vi.unstubAllGlobals();
});

function expediente(cambios: Partial<ExpedienteResumen>): ExpedienteResumen {
  return {
    id: "e-1",
    codigo: "BAC-2026-000001",
    procedimiento: "BACHILLER",
    estado: "EN_COMISION",
    numero_expediente_oficial: "EXP-9",
    creado_en: "2026-12-01T15:00:00Z",
    cerrado_en: null,
    ...cambios,
  };
}

const BASE = { "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE } };

describe("Mis trámites", () => {
  it("sin expedientes: mensaje claro y registro de la solicitud que abre su detalle", async () => {
    servidorFalso({
      ...BASE,
      "GET /expedientes": { cuerpo: { total: 0, resultados: [] } },
      "POST /bachiller/solicitudes": { estado: 201, cuerpo: detalle() },
      "GET /expedientes/e-1": { cuerpo: detalle() },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
    });
    const enrutador = renderizar("/mis-tramites");
    expect(await screen.findByRole("heading", { name: "Aún no tiene expedientes" })).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Resumen de sus expedientes" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Solicitar grado de bachiller" }));
    expect(await screen.findByRole("heading", { name: /BAC-2026-000001/ })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/expedientes/e-1");
  });

  it("muestra cada expediente en una tarjeta con código, procedimiento, estado, número y fechas", async () => {
    servidorFalso({
      ...BASE,
      "GET /expedientes": {
        cuerpo: {
          total: 2,
          resultados: [
            expediente({}),
            expediente({ id: "e-0", codigo: "BAC-2025-000010", estado: "GRADO_CONFERIDO", numero_expediente_oficial: "EXP-1", cerrado_en: "2026-06-30T15:00:00Z" }),
          ],
        },
      },
    });
    renderizar("/mis-tramites");
    const tarjeta = await screen.findByRole("article", { name: "BAC-2026-000001" });
    expect(within(tarjeta).getByText("Grado académico de bachiller")).toBeInTheDocument();
    expect(within(tarjeta).getByText("En la Comisión dictaminadora")).toHaveClass("estado--tramite");
    expect(within(tarjeta).getByText("EXP-9")).toBeInTheDocument();
    expect(within(tarjeta).getByText("Registrado")).toBeInTheDocument();
    expect(within(tarjeta).getByRole("link", { name: "BAC-2026-000001" })).toHaveAttribute("href", "/expedientes/e-1");
    const concluido = screen.getByRole("article", { name: "BAC-2025-000010" });
    expect(within(concluido).getByText("Grado conferido")).toHaveClass("estado--conferido");
    expect(within(concluido).getByText("Concluido")).toBeInTheDocument();
    // Resumen calculado con los expedientes reales.
    const resumen = screen.getByRole("list", { name: "Resumen de sus expedientes" });
    expect(within(resumen).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["2Expedientes", "1En curso", "1Concluidos"]);
    // Con una solicitud de bachiller en curso no se ofrece otra (regla SOLICITUD_EN_CURSO).
    expect(screen.queryByRole("button", { name: "Solicitar grado de bachiller" })).not.toBeInTheDocument();
    // Sin tabla: en móvil y escritorio son tarjetas.
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("con un borrador ofrece «Continuar solicitud», que abre el detalle", async () => {
    servidorFalso({
      ...BASE,
      "GET /expedientes": { cuerpo: { total: 1, resultados: [expediente({ estado: "BORRADOR", numero_expediente_oficial: null })] } },
      "GET /expedientes/e-1": { cuerpo: detalle() },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
    });
    const enrutador = renderizar("/mis-tramites");
    const aviso = await screen.findByRole("region", { name: "Tiene una solicitud en borrador" });
    expect(within(aviso).getByText(/BAC-2026-000001, registrada el/)).toBeInTheDocument();
    fireEvent.click(within(aviso).getByRole("link", { name: "Continuar solicitud" }));
    expect(await screen.findByText(/Adjunte los requisitos obligatorios y envíe su solicitud/)).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/expedientes/e-1");
  });

  it("con todos sus trámites concluidos permite solicitar de nuevo desde el encabezado", async () => {
    servidorFalso({
      ...BASE,
      "GET /expedientes": {
        cuerpo: { total: 1, resultados: [expediente({ estado: "DENEGADO", cerrado_en: "2026-06-30T15:00:00Z" })] },
      },
    });
    renderizar("/mis-tramites");
    expect(await screen.findByRole("button", { name: "Solicitar grado de bachiller" })).toBeInTheDocument();
    expect(screen.getByText("Denegado")).toHaveClass("estado--denegado");
  });

  it("si el servicio académico no responde, informa sin crear nada", async () => {
    servidorFalso({
      ...BASE,
      "GET /expedientes": { cuerpo: { total: 0, resultados: [] } },
      "POST /bachiller/solicitudes": {
        estado: 503,
        cuerpo: { codigo: "SERVICIO_EXTERNO_NO_DISPONIBLE", mensaje: "El servicio externo no está disponible. Intente de nuevo más tarde." },
      },
    });
    renderizar("/mis-tramites");
    fireEvent.click(await screen.findByRole("button", { name: "Solicitar grado de bachiller" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("El servicio externo no está disponible");
  });

  it("si la lista no carga, permite reintentar", async () => {
    let intentos = 0;
    servidorFalso({
      ...BASE,
      "GET /expedientes": () => {
        intentos += 1;
        return intentos === 1 ? { estado: 500, cuerpo: { codigo: "ERROR", mensaje: "Error del servidor." } } : { cuerpo: { total: 0, resultados: [] } };
      },
    });
    renderizar("/mis-tramites");
    fireEvent.click(await screen.findByRole("button", { name: "Reintentar" }));
    expect(await screen.findByRole("heading", { name: "Aún no tiene expedientes" })).toBeInTheDocument();
  });
});

describe("diseño adaptable del menú", () => {
  it("el botón «Menú» abre y cierra el menú lateral, y elegir una opción lo cierra", async () => {
    servidorFalso({ ...BASE, "GET /expedientes": { cuerpo: { total: 0, resultados: [] } } });
    renderizar("/mis-tramites");
    const boton = await screen.findByRole("button", { name: "Menú" });
    const menu = screen.getByRole("navigation", { name: "Menú principal" });
    expect(boton).toHaveAttribute("aria-expanded", "false");
    expect(boton).toHaveAttribute("aria-controls", menu.id);
    fireEvent.click(boton);
    expect(boton).toHaveAttribute("aria-expanded", "true");
    expect(menu).toHaveClass("menu--abierto");
    const activo = within(menu).getByRole("link", { name: "Mis trámites" });
    expect(activo).toHaveAttribute("aria-current", "page");
    fireEvent.click(within(menu).getByRole("link", { name: "Panel principal" }));
    expect(boton).toHaveAttribute("aria-expanded", "false");
  });
});
