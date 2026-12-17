// Sesión, selección y cambio de rol, menú según acciones y protección de rutas (T057).

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ADMIN,
  asignacion,
  NO_AUTENTICADO,
  renderizar,
  servidorFalso,
  sesion,
  SESION_ADMIN,
  type Solicitud,
} from "../apoyo/servidor";

afterEach(() => {
  vi.unstubAllGlobals();
});

const MESA = asignacion("a-mesa", "MESA_PARTES", { facultad: "1", facultad_nombre: "Facultad Ficticia" });
const PERSONAL = asignacion("a-pers", "PERSONAL_ADMINISTRATIVO", { facultad: "1", facultad_nombre: "Facultad Ficticia" });
const BANDEJA = {
  "GET /expedientes": (s: Solicitud) => ({ cuerpo: { total: s.consulta.get("vencidos") ? 1 : 4, resultados: [] } }),
};

function escribir(etiqueta: string, valor: string) {
  fireEvent.change(screen.getByLabelText(etiqueta), { target: { value: valor } });
}

describe("inicio de sesión", () => {
  it("sin sesión lleva a /ingresar y, con credenciales correctas, al panel", async () => {
    let iniciada = false;
    const { solicitudes } = servidorFalso({
      ...BANDEJA,
      "GET /auth/sesion": () => (iniciada ? { cuerpo: SESION_ADMIN } : NO_AUTENTICADO),
      "POST /auth/login": () => {
        iniciada = true;
        return { cuerpo: SESION_ADMIN };
      },
      "GET /admin/usuarios": { cuerpo: { total: 7, resultados: [] } },
    });
    const enrutador = renderizar("/administracion/usuarios");
    expect(await screen.findByRole("heading", { name: "Iniciar sesión" })).toBeInTheDocument();
    escribir("DNI o correo", "90000001");
    escribir("Clave", "una-clave");
    fireEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    // Cada inicio de sesión empieza en el panel del rol activo, no en la página pedida antes.
    expect(await screen.findByRole("heading", { name: "Panel principal" })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/");
    const login = solicitudes.find((s) => s.ruta === "/auth/login");
    expect(login?.cuerpo).toEqual({ usuario: "90000001", clave: "una-clave" });
    expect(login?.cabeceras["X-CSRFToken"]).toBe("token-de-prueba");
  });

  it("muestra el error de credenciales y vacía la clave", async () => {
    servidorFalso({
      "GET /auth/sesion": NO_AUTENTICADO,
      "POST /auth/login": {
        estado: 401,
        cuerpo: { codigo: "CREDENCIALES_INVALIDAS", mensaje: "El usuario o la clave no son correctos." },
      },
    });
    renderizar("/ingresar");
    await screen.findByLabelText("DNI o correo");
    escribir("DNI o correo", "90000001");
    escribir("Clave", "mala");
    // La clave puede mostrarse antes de enviar; tras el error vuelve a ocultarse.
    const mostrar = screen.getByRole("button", { name: "Mostrar clave" });
    expect(screen.getByLabelText("Clave")).toHaveAttribute("type", "password");
    fireEvent.click(mostrar);
    expect(mostrar).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Clave")).toHaveAttribute("type", "text");
    fireEvent.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("El usuario o la clave no son correctos.");
    expect(screen.getByLabelText("Clave")).toHaveValue("");
    expect(screen.getByLabelText("Clave")).toHaveAttribute("type", "password");
    expect(mostrar).toHaveAttribute("aria-pressed", "false");
  });
});

describe("rol activo", () => {
  it("con varios roles pide elegir uno y luego arma el menú con las acciones de ese rol", async () => {
    const { solicitudes } = servidorFalso({
      ...BANDEJA,
      "GET /auth/sesion": { cuerpo: sesion([MESA, PERSONAL], null) },
      "PUT /auth/rol-activo": {
        cuerpo: sesion([MESA, PERSONAL], MESA, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_RECEPCION_FISICA"]),
      },
    });
    const enrutador = renderizar("/");
    expect(await screen.findByRole("heading", { name: "Elija con qué rol trabajará" })).toBeInTheDocument();
    const fila = screen.getByText("Mesa de Partes — Facultad Ficticia").closest("li");
    fireEvent.click(within(fila as HTMLElement).getByRole("button", { name: "Usar este rol" }));
    expect(await screen.findByRole("heading", { name: "Panel principal" })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/");
    expect(solicitudes.find((s) => s.metodo === "PUT")?.cuerpo).toEqual({ asignacion_id: "a-mesa" });
    const menu = screen.getByRole("navigation", { name: "Menú principal" });
    expect(within(menu).queryByRole("link", { name: "Usuarios y roles" })).not.toBeInTheDocument();
    expect(await screen.findByText("Registrar la recepción física")).toBeInTheDocument();
    expect(await screen.findByText("4")).toBeInTheDocument();
  });

  it("cambia el rol activo desde la cabecera sin cerrar sesión", async () => {
    const { solicitudes } = servidorFalso({
      ...BANDEJA,
      "GET /auth/sesion": { cuerpo: sesion([MESA, PERSONAL], MESA, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_RECEPCION_FISICA"]) },
      "PUT /auth/rol-activo": {
        cuerpo: sesion([MESA, PERSONAL], PERSONAL, ["CONSULTAR_EXPEDIENTE", "REVISAR_DOCUMENTACION"]),
      },
    });
    renderizar("/");
    const selector = await screen.findByLabelText("Rol activo");
    fireEvent.change(selector, { target: { value: "a-pers" } });
    expect(await screen.findByText("Revisar la documentación")).toBeInTheDocument();
    expect(screen.queryByText("Registrar la recepción física")).not.toBeInTheDocument();
    expect(solicitudes.filter((s) => s.metodo === "PUT")).toHaveLength(1);
  });

  it("el menú solo muestra la administración si la sesión trae ADMINISTRAR_USUARIOS", async () => {
    servidorFalso({ ...BANDEJA, "GET /auth/sesion": { cuerpo: SESION_ADMIN }, "GET /admin/usuarios": { cuerpo: { total: 3 } } });
    renderizar("/");
    const menu = await screen.findByRole("navigation", { name: "Menú principal" });
    expect(within(menu).getByRole("link", { name: "Usuarios y roles" })).toBeInTheDocument();
  });

  it("una ruta sin la acción muestra «Sin permiso» y no consulta la API", async () => {
    const { solicitudes } = servidorFalso({
      ...BANDEJA,
      "GET /auth/sesion": { cuerpo: sesion([MESA], MESA, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_RECEPCION_FISICA"]) },
    });
    renderizar("/administracion/usuarios");
    expect(await screen.findByRole("heading", { name: "Sin permiso" })).toBeInTheDocument();
    expect(solicitudes.some((s) => s.ruta === "/admin/usuarios")).toBe(false);
  });

  it("si el rol activo se revoca, la siguiente solicitud lleva a elegir otro rol", async () => {
    let revocado = false;
    servidorFalso({
      "GET /auth/sesion": () => ({ cuerpo: revocado ? sesion([], null) : SESION_ADMIN }),
      "GET /expedientes": () => {
        revocado = true;
        return { estado: 403, cuerpo: { codigo: "ROL_ACTIVO_REQUERIDO", mensaje: "Elija un rol activo para continuar." } };
      },
      "GET /admin/usuarios": { cuerpo: { total: 1 } },
    });
    const enrutador = renderizar("/");
    await waitFor(() => expect(enrutador.state.location.pathname).toBe("/seleccionar-rol"));
    expect(await screen.findByText(/No tiene roles vigentes/)).toBeInTheDocument();
  });
});

describe("cierre de sesión", () => {
  it("cierra la sesión en el servidor y vuelve a /ingresar", async () => {
    let abierta = true;
    const { solicitudes } = servidorFalso({
      ...BANDEJA,
      "GET /auth/sesion": () => (abierta ? { cuerpo: sesion([ADMIN], ADMIN, ["ADMINISTRAR_USUARIOS"]) } : NO_AUTENTICADO),
      "POST /auth/logout": () => {
        abierta = false;
        return { estado: 204 };
      },
      "GET /admin/usuarios": { cuerpo: { total: 1 } },
    });
    const enrutador = renderizar("/");
    fireEvent.click(await screen.findByRole("button", { name: "Cerrar sesión" }));
    expect(await screen.findByRole("heading", { name: "Iniciar sesión" })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/ingresar");
    expect(solicitudes.find((s) => s.ruta === "/auth/logout")?.cabeceras["X-CSRFToken"]).toBe("token-de-prueba");
  });
});
