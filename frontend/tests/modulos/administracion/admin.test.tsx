// Administración de usuarios (parte de usuarios de T080): alta con validación clara, asignación
// de rol con el ámbito que pide cada rol, fichas no verificadas y revocación confirmada.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { UsuarioAdmin } from "../../../src/api/cliente";
import { asignacion, renderizar, servidorFalso, SESION_ADMIN, type Solicitud } from "../../apoyo/servidor";

afterEach(() => {
  vi.unstubAllGlobals();
});

const FACULTADES = [{ id: "1", nombre: "Facultad Ficticia", activa: true, codigo: "F" }];
const ESCUELAS = [{ id: "5", nombre: "Escuela Ficticia", facultad: "1", activa: true, codigo: "E" }];

function usuario(cambios: Partial<UsuarioAdmin> = {}): UsuarioAdmin {
  return {
    id: "u-9",
    dni: "31234567",
    nombres: "Nueva",
    apellido_paterno: "Persona",
    apellido_materno: "Ficticia",
    correo: "nueva@ejemplo.test",
    activo: true,
    asignaciones: [],
    ficha_estudiante: null,
    ficha_docente: null,
    ...cambios,
  };
}

function base(extra: Record<string, unknown> = {}) {
  return servidorFalso({
    "GET /auth/sesion": { cuerpo: SESION_ADMIN },
    "GET /admin/catalogos/facultades": { cuerpo: FACULTADES },
    "GET /admin/catalogos/escuelas": { cuerpo: ESCUELAS },
    ...extra,
  } as Parameters<typeof servidorFalso>[0]);
}

function escribir(etiqueta: string, valor: string) {
  fireEvent.change(screen.getByLabelText(etiqueta), { target: { value: valor } });
}

describe("alta de usuario", () => {
  it("valida en el formulario sin llamar a la API y muestra cada error junto a su campo", async () => {
    const { solicitudes } = base();
    renderizar("/administracion/usuarios/nuevo");
    await screen.findByRole("heading", { name: "Nuevo usuario" });
    escribir("DNI", "123");
    escribir("Clave inicial", "Una-clave-larga-1");
    escribir("Repita la clave inicial", "Otra");
    fireEvent.click(screen.getByRole("button", { name: "Crear usuario" }));
    expect(await screen.findByText("El DNI debe tener 8 dígitos.")).toBeInTheDocument();
    expect(screen.getByLabelText("Repita la clave inicial")).toHaveAccessibleDescription("Las claves no coinciden.");
    expect(screen.getByLabelText("Correo")).toHaveAttribute("aria-invalid", "true");
    expect(solicitudes.some((s) => s.metodo === "POST")).toBe(false);
  });

  it("muestra los errores del servidor en sus campos y no reenvía la confirmación", async () => {
    const { solicitudes } = base({
      "POST /admin/usuarios": {
        estado: 400,
        cuerpo: { codigo: "DATOS_INVALIDOS", mensaje: "Revise los datos indicados.", campos: { dni: ["Ya existe un usuario con este DNI."] } },
      },
    });
    renderizar("/administracion/usuarios/nuevo");
    await screen.findByRole("heading", { name: "Nuevo usuario" });
    escribir("DNI", "31234567");
    escribir("Correo", "nueva@ejemplo.test");
    escribir("Nombres", "Nueva");
    escribir("Apellido paterno", "Persona");
    escribir("Apellido materno", "Ficticia");
    escribir("Clave inicial", "Una-clave-larga-1");
    escribir("Repita la clave inicial", "Una-clave-larga-1");
    fireEvent.click(screen.getByRole("button", { name: "Crear usuario" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Revise los datos indicados.");
    expect(screen.getByLabelText("DNI")).toHaveAccessibleDescription("Ya existe un usuario con este DNI.");
    expect(screen.getByLabelText("Clave inicial")).toHaveValue("");
    const envio = solicitudes.find((s) => s.metodo === "POST");
    expect(envio?.cuerpo).toEqual({
      dni: "31234567",
      nombres: "Nueva",
      apellido_paterno: "Persona",
      apellido_materno: "Ficticia",
      correo: "nueva@ejemplo.test",
      clave: "Una-clave-larga-1",
    });
  });
});

describe("roles de un usuario", () => {
  it("pide la facultad, la escuela o el código según el rol y envía solo esos campos", async () => {
    const { solicitudes } = base({
      "GET /admin/usuarios": { cuerpo: { total: 1, resultados: [usuario()] } },
      "POST /admin/usuarios/u-9/roles": {
        estado: 201,
        cuerpo: asignacion("a-n", "ESTUDIANTE", { escuela: "5", escuela_nombre: "Escuela Ficticia" }),
      },
    });
    renderizar("/administracion/usuarios?seleccion=u-9");
    const panel = await screen.findByRole("region", { name: "Roles de Nueva Persona Ficticia" });
    const rol = within(panel).getByLabelText("Rol");

    fireEvent.change(rol, { target: { value: "DECANO" } });
    expect(await within(panel).findByLabelText("Facultad")).toBeInTheDocument();
    expect(within(panel).queryByLabelText("Escuela profesional")).not.toBeInTheDocument();

    fireEvent.change(rol, { target: { value: "UNIDAD_CGT" } });
    await waitFor(() => expect(within(panel).queryByLabelText("Facultad")).not.toBeInTheDocument());

    fireEvent.change(rol, { target: { value: "ASESOR" } });
    expect(await within(panel).findByLabelText("Facultad del docente")).toBeInTheDocument();

    fireEvent.change(rol, { target: { value: "ESTUDIANTE" } });
    const escuela = await within(panel).findByLabelText("Escuela profesional");
    await within(panel).findByRole("option", { name: "Escuela Ficticia" });
    fireEvent.change(escuela, { target: { value: "5" } });
    fireEvent.change(within(panel).getByLabelText("Código de estudiante"), { target: { value: "2020-001" } });
    fireEvent.click(within(panel).getByRole("button", { name: "Asignar rol" }));
    expect(await within(panel).findByRole("status")).toHaveTextContent("Se asignó el rol Estudiante — Escuela Ficticia.");
    expect(solicitudes.find((s) => s.metodo === "POST")?.cuerpo).toEqual({
      rol: "ESTUDIANTE",
      escuela_id: 5,
      codigo_estudiante: "2020-001",
    });
  });

  it("muestra las fichas como no verificadas y las asignaciones revocadas", async () => {
    base({
      "GET /admin/usuarios": {
        cuerpo: {
          total: 1,
          resultados: [
            usuario({
              ficha_estudiante: { codigo: "2020-001", escuela: "5", escuela_nombre: "Escuela Ficticia", verificada: false },
              asignaciones: [asignacion("a-old", "DECANO", { facultad: "1", facultad_nombre: "Facultad Ficticia", vigente: false })],
            }),
          ],
        },
      },
    });
    renderizar("/administracion/usuarios?seleccion=u-9");
    const panel = await screen.findByRole("region", { name: "Roles de Nueva Persona Ficticia" });
    expect(within(panel).getByText("Registrada a mano · no verificada")).toBeInTheDocument();
    expect(within(panel).getByText(/\(revocada\)/)).toBeInTheDocument();
    expect(within(panel).queryByRole("button", { name: "Revocar" })).not.toBeInTheDocument();
  });

  it("revoca solo después de confirmar y muestra el rechazo de la última asignación de administrador", async () => {
    const { solicitudes } = base({
      "GET /admin/usuarios": {
        cuerpo: { total: 1, resultados: [usuario({ asignaciones: [asignacion("a-adm", "ADMINISTRADOR")] })] },
      },
      "POST /admin/asignaciones-rol/a-adm/revocar": {
        estado: 409,
        cuerpo: { codigo: "ULTIMO_ADMINISTRADOR", mensaje: "No se puede revocar la última asignación de administrador vigente." },
      },
    });
    renderizar("/administracion/usuarios?seleccion=u-9");
    const panel = await screen.findByRole("region", { name: "Roles de Nueva Persona Ficticia" });
    fireEvent.click(within(panel).getByRole("button", { name: "Revocar" }));
    expect(solicitudes.some((s) => s.ruta.endsWith("/revocar"))).toBe(false);
    fireEvent.click(within(panel).getByRole("button", { name: "Cancelar" }));
    fireEvent.click(within(panel).getByRole("button", { name: "Revocar" }));
    fireEvent.click(within(panel).getByRole("button", { name: "Sí, revocar" }));
    expect(await within(panel).findByRole("alert")).toHaveTextContent("No se puede revocar la última asignación");
    expect(solicitudes.filter((s) => s.ruta.endsWith("/revocar"))).toHaveLength(1);
  });

  it("busca y pagina con la API", async () => {
    const { solicitudes } = base({
      "GET /admin/usuarios": (s: Solicitud) => ({
        cuerpo: { total: 45, resultados: [usuario({ id: `u-${s.consulta.get("pagina")}` })] },
      }),
    });
    renderizar("/administracion/usuarios");
    expect(await screen.findByText("45 usuario(s) encontrado(s).")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Buscar por DNI, nombre o correo"), { target: { value: "ficticia" } });
    fireEvent.click(screen.getByRole("button", { name: "Buscar" }));
    await waitFor(() => expect(solicitudes.at(-1)?.consulta.get("buscar")).toBe("ficticia"));
    fireEvent.click(screen.getByRole("button", { name: "Siguiente" }));
    await waitFor(() => expect(solicitudes.at(-1)?.consulta.get("pagina")).toBe("2"));
    expect(screen.getByText("Página 2 de 3")).toBeInTheDocument();
  });
});
