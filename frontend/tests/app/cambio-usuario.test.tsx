// Cambio de usuario y sesión vencida: cada inicio de sesión empieza en el panel principal del rol
// activo (o en el selector, si hay varios roles), sin la ruta ni los datos del usuario anterior.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Sesion } from "../../src/api/cliente";
import { asignacion, NO_AUTENTICADO, renderizar, servidorFalso, sesion, type Solicitud } from "../apoyo/servidor";

afterEach(() => {
  vi.unstubAllGlobals();
});

const AMBITO = { facultad: "1", facultad_nombre: "Facultad Ficticia" };
const MESA = asignacion("a-mesa", "MESA_PARTES", AMBITO);
const PERSONAL = asignacion("a-pers", "PERSONAL_ADMINISTRATIVO", AMBITO);
const DECANO = asignacion("a-dec", "DECANO", AMBITO);
const SESION_MESA = sesion([MESA], MESA, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_RECEPCION_FISICA"]);
const SESION_DECANO = sesion([DECANO], DECANO, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_DECISION", "REGISTRAR_OBSERVACION", "TRANSITAR_ETAPA"]);
const SESION_VARIOS_SIN_ROL: Sesion = { ...sesion([MESA, PERSONAL], null), usuario: { id: "u-2", nombre_completo: "Otra Persona Ficticia" } };
const PENDIENTE_MESA = { id: "e-mesa", codigo: "TIT-2099-000001", procedimiento: "TITULACION_TESIS", estado: "PENDIENTE_RECEPCION_FISICA", integrantes: ["Estudiante Ficticio"] };

function escribir(etiqueta: string, valor: string) {
  fireEvent.change(screen.getByLabelText(etiqueta), { target: { value: valor } });
}

async function ingresar(dni: string) {
  expect(await screen.findByRole("heading", { name: "Iniciar sesión" })).toBeInTheDocument();
  escribir("DNI o correo", dni);
  escribir("Clave", "una-clave");
  fireEvent.click(screen.getByRole("button", { name: "Ingresar" }));
}

/** Servidor con una sesión que cambia: login devuelve la sesión según el DNI, logout la borra. */
function servidorConUsuarios(porDni: Record<string, Sesion>, inicial: Sesion | null) {
  let actual: Sesion | null = inicial;
  const control = {
    vencer: () => {
      actual = null;
    },
  };
  const { solicitudes } = servidorFalso({
    "GET /auth/sesion": () => (actual ? { cuerpo: actual } : NO_AUTENTICADO),
    "POST /auth/login": (s: Solicitud) => {
      actual = porDni[(s.cuerpo as { usuario: string }).usuario] ?? null;
      return actual ? { cuerpo: actual } : { estado: 400, cuerpo: { codigo: "CREDENCIALES_INVALIDAS", mensaje: "Credenciales inválidas." } };
    },
    "POST /auth/logout": () => {
      actual = null;
      return { estado: 204 };
    },
    "PUT /auth/rol-activo": (s: Solicitud) => {
      const id = (s.cuerpo as { asignacion_id: string }).asignacion_id;
      const elegida = [MESA, PERSONAL].find((a) => a.id === id) ?? null;
      actual = { ...SESION_VARIOS_SIN_ROL, rol_activo: elegida, acciones: ["CONSULTAR_EXPEDIENTE", "REGISTRAR_RECEPCION_FISICA"] };
      return { cuerpo: actual };
    },
    "GET /expedientes": () => (actual ? { cuerpo: { total: 0, resultados: [] } } : NO_AUTENTICADO),
    "GET /mesa-partes/pendientes": () => (actual ? { cuerpo: [PENDIENTE_MESA] } : NO_AUTENTICADO),
  });
  return { solicitudes, control };
}

describe("cambio de usuario y sesión vencida", () => {
  it("tras cerrar sesión en Mesa de Partes, el Decano entra a su panel y no a la página anterior", async () => {
    const { solicitudes } = servidorConUsuarios({ "90000005": SESION_DECANO }, SESION_MESA);
    const enrutador = renderizar("/mesa-partes");
    expect(await screen.findByText("TIT-2099-000001")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
    await waitFor(() => expect(enrutador.state.location.pathname).toBe("/ingresar"));
    expect(enrutador.state.location.state).toBeNull(); // no se guarda la ruta anterior
    const antes = solicitudes.length;

    await ingresar("90000005");
    expect(await screen.findByRole("heading", { name: "Panel principal" })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/");
    expect(screen.queryByRole("heading", { name: "Sin permiso" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Panel del Decanato" })).toBeInTheDocument();
    // Nada del usuario anterior: ni su expediente en pantalla ni consultas de su sección.
    expect(screen.queryByText("TIT-2099-000001")).not.toBeInTheDocument();
    expect(solicitudes.slice(antes).some((s) => s.ruta === "/mesa-partes/pendientes")).toBe(false);
    const menu = screen.getByRole("navigation", { name: "Menú principal" });
    expect(within(menu).queryByRole("link", { name: "Recepción física" })).not.toBeInTheDocument();
  });

  it("con varios roles, el nuevo usuario elige primero el rol y luego llega al panel", async () => {
    servidorConUsuarios({ "90000008": SESION_VARIOS_SIN_ROL }, SESION_DECANO);
    const enrutador = renderizar("/bandeja");
    expect(await screen.findByRole("heading", { name: "Expedientes de la Facultad" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Cerrar sesión" }));
    await ingresar("90000008");
    expect(await screen.findByRole("heading", { name: "Elija con qué rol trabajará" })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/seleccionar-rol");
    const fila = screen.getByText(/^Mesa de Partes/).closest("li") as HTMLElement;
    fireEvent.click(within(fila).getByRole("button", { name: "Usar este rol" }));
    expect(await screen.findByRole("heading", { name: "Panel principal" })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/");
  });

  it("si la sesión vence, al volver a ingresar se empieza en el panel principal", async () => {
    const { control } = servidorConUsuarios({ "90000008": SESION_MESA }, SESION_MESA);
    const enrutador = renderizar("/mesa-partes");
    expect(await screen.findByText("TIT-2099-000001")).toBeInTheDocument();

    control.vencer();
    // La siguiente consulta recibe 401: la sesión se borra y se pide ingresar sin ruta de retorno.
    fireEvent.click(within(screen.getByRole("navigation", { name: "Menú principal" })).getByRole("link", { name: "Bandeja de expedientes" }));
    await waitFor(() => expect(enrutador.state.location.pathname).toBe("/ingresar"));
    expect(enrutador.state.location.state).toBeNull();

    await ingresar("90000008");
    expect(await screen.findByRole("heading", { name: "Panel principal" })).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/");
  });
});
