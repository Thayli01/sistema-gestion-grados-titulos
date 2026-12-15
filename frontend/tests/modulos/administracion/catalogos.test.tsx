// Administración de catálogos y consulta de auditoría (T080 en lo que cubre, T085): edición de un
// plazo con validación clara, código bloqueado, alta de un día no laborable, rechazo del backend
// y filtros de auditoría por DNI y fechas. Todo contra la API simulada.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderizar, SESION_ADMIN, servidorFalso } from "../../apoyo/servidor";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const PLAZO = { id: "7", codigo: "BAC_COMISION", descripcion: "Dictamen de la Comisión", articulo: "Art. 11", cantidad: 5, unidad: "DIAS_HABILES", escuela: null };

describe("catálogos", () => {
  it("edita un plazo: el código no se modifica y la cantidad se envía a la API", async () => {
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ADMIN },
      "GET /admin/catalogos/plazos": { cuerpo: [PLAZO] },
      "GET /admin/catalogos/facultades": { cuerpo: [] },
      "GET /admin/catalogos/escuelas": { cuerpo: [{ id: "3", nombre: "Escuela Ficticia", facultad: "1", activa: true }] },
      "PUT /admin/catalogos/plazos/7": { cuerpo: { ...PLAZO, cantidad: 6 } },
    });
    renderizar("/administracion/catalogos?catalogo=plazos");
    const tabla = await screen.findByRole("table", { name: "Plazos" });
    expect(within(tabla).getByText("Días hábiles")).toBeInTheDocument();
    expect(within(tabla).getByText("Todas")).toBeInTheDocument();
    fireEvent.click(within(tabla).getByRole("button", { name: "Editar BAC_COMISION" }));

    const formulario = await screen.findByRole("form", { name: "Editar BAC_COMISION" });
    expect(within(formulario).getByLabelText("Código")).toBeDisabled();
    fireEvent.change(within(formulario).getByLabelText("Cantidad"), { target: { value: "6" } });
    fireEvent.click(within(formulario).getByRole("button", { name: "Guardar" }));
    expect(await screen.findByText(/Rigen para los expedientes nuevos/)).toBeInTheDocument();
    const enviado = solicitudes.find((s) => s.metodo === "PUT")?.cuerpo as Record<string, unknown>;
    expect(enviado).toEqual({ descripcion: "Dictamen de la Comisión", articulo: "Art. 11", cantidad: 6, unidad: "DIAS_HABILES", escuela: null });
    expect(enviado).not.toHaveProperty("codigo");
  });

  it("agrega un día no laborable y muestra el rechazo del backend", async () => {
    let intentos = 0;
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ADMIN },
      "GET /admin/catalogos/dias-no-laborables": { cuerpo: [] },
      "GET /admin/catalogos/facultades": { cuerpo: [] },
      "GET /admin/catalogos/escuelas": { cuerpo: [] },
      "POST /admin/catalogos/dias-no-laborables": () =>
        ++intentos === 1
          ? { estado: 409, cuerpo: { codigo: "ELEMENTO_DUPLICADO", mensaje: "Ya existe un elemento con ese código (o esa fecha) en este catálogo." } }
          : { estado: 201, cuerpo: { id: "1", fecha: "2027-06-29", descripcion: "Feriado ficticio", alcance: "NACIONAL" } },
    });
    renderizar("/administracion/catalogos?catalogo=dias-no-laborables");
    expect(await screen.findByText("El catálogo está vacío.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Agregar a días no laborables" }));
    const formulario = await screen.findByRole("form", { name: "Nuevo elemento" });
    fireEvent.click(within(formulario).getByRole("button", { name: "Guardar" }));
    expect(await within(formulario).findByRole("alert")).toHaveTextContent("Complete: Fecha, Descripción, Alcance.");

    fireEvent.change(within(formulario).getByLabelText("Fecha"), { target: { value: "2027-06-29" } });
    fireEvent.change(within(formulario).getByLabelText("Descripción"), { target: { value: "Feriado ficticio" } });
    fireEvent.change(within(formulario).getByLabelText("Alcance"), { target: { value: "NACIONAL" } });
    fireEvent.click(within(formulario).getByRole("button", { name: "Guardar" }));
    expect(await within(formulario).findByRole("alert")).toHaveTextContent("Ya existe un elemento");
    fireEvent.click(within(formulario).getByRole("button", { name: "Guardar" }));
    expect(await screen.findByText("Elemento agregado.")).toBeInTheDocument();
    expect(solicitudes.filter((s) => s.metodo === "POST").at(-1)?.cuerpo).toEqual({ fecha: "2027-06-29", descripcion: "Feriado ficticio", alcance: "NACIONAL" });
  });
});

describe("auditoría", () => {
  it("filtra por DNI y fechas y muestra los registros", async () => {
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ADMIN },
      "GET /admin/usuarios": { cuerpo: { total: 1, resultados: [{ id: "u-9", dni: "90000001", nombres: "Ana", apellido_paterno: "Admin", asignaciones: [] }] } },
      "GET /auditoria": {
        cuerpo: [
          { fecha_hora: "2026-12-14T15:00:00Z", id: "r-1", usuario: "u-9", rol_activo: "ADMINISTRADOR", accion: "CATALOGO_MODIFICADO", entidad: "Catalogo:plazos", entidad_id: "7", resumen: { campos: ["cantidad"] } },
        ],
      },
    });
    renderizar("/administracion/auditoria");
    expect(await screen.findByRole("table", { name: "Registros de auditoría" })).toHaveTextContent("CATALOGO_MODIFICADO");
    const filtros = screen.getByRole("search", { name: "Filtros de auditoría" });
    fireEvent.change(within(filtros).getByLabelText("DNI del usuario"), { target: { value: "90000001" } });
    fireEvent.change(within(filtros).getByLabelText("Desde"), { target: { value: "2026-12-14" } });
    fireEvent.change(within(filtros).getByLabelText("Hasta"), { target: { value: "2026-12-14" } });
    fireEvent.click(within(filtros).getByRole("button", { name: "Consultar" }));
    await waitFor(() => expect(solicitudes.some((s) => s.ruta === "/auditoria" && s.consulta.get("usuario") === "u-9")).toBe(true));
    const ultima = solicitudes.filter((s) => s.ruta === "/auditoria").at(-1);
    expect(ultima?.consulta.get("desde")).toBe("2026-12-14");
    expect(await screen.findByRole("cell", { name: "90000001" })).toBeInTheDocument();

    fireEvent.change(within(filtros).getByLabelText("Desde"), { target: { value: "2026-12-15" } });
    fireEvent.click(within(filtros).getByRole("button", { name: "Consultar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("La fecha final es anterior a la inicial.");
  });
});
