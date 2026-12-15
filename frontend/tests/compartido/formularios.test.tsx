// Formularios accesibles (T055, T057): el error queda asociado a su campo y el formulario se
// recorre con el teclado en orden.

import { fireEvent, render, screen } from "@testing-library/react";
import { useForm } from "react-hook-form";
import { afterEach, describe, expect, it, vi } from "vitest";
import { z } from "zod";

import { CampoSeleccion, CampoTexto } from "../../src/compartido/formulario/Campos";
import { resolverZod } from "../../src/compartido/formulario/resolverZod";
import { NO_AUTENTICADO, renderizar, servidorFalso } from "../apoyo/servidor";

afterEach(() => {
  vi.unstubAllGlobals();
});

const esquema = z.object({ dni: z.string().regex(/^[0-9]{8}$/, "El DNI debe tener 8 dígitos."), rol: z.string() });

function Formulario() {
  const { register, handleSubmit, formState } = useForm({ resolver: resolverZod(esquema), defaultValues: { dni: "", rol: "" } });
  return (
    <form onSubmit={handleSubmit(() => undefined)} noValidate>
      <CampoTexto etiqueta="DNI" ayuda="Ocho dígitos." registro={register("dni")} error={formState.errors.dni?.message} />
      <CampoSeleccion etiqueta="Rol" registro={register("rol")}>
        <option value="">Ninguno</option>
      </CampoSeleccion>
      <button type="submit">Guardar</button>
    </form>
  );
}

describe("campos de formulario", () => {
  it("asocia la etiqueta, la ayuda y el mensaje de error al campo", async () => {
    render(<Formulario />);
    const dni = screen.getByLabelText("DNI");
    expect(dni).not.toHaveAttribute("aria-invalid");
    expect(dni).toHaveAccessibleDescription("Ocho dígitos.");
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    expect(await screen.findByText("El DNI debe tener 8 dígitos.")).toBeInTheDocument();
    expect(dni).toHaveAttribute("aria-invalid", "true");
    expect(dni).toHaveAccessibleDescription("Ocho dígitos. El DNI debe tener 8 dígitos.");
    expect(screen.getByLabelText("Rol").tagName).toBe("SELECT");
  });

  it("el inicio de sesión se recorre con el teclado en el orden visual y valida sin enviar", async () => {
    const { solicitudes } = servidorFalso({ "GET /auth/sesion": NO_AUTENTICADO });
    renderizar("/ingresar");
    const usuario = await screen.findByLabelText("DNI o correo");
    const clave = screen.getByLabelText("Clave");
    const mostrarClave = screen.getByRole("button", { name: "Mostrar clave" });
    const boton = screen.getByRole("button", { name: "Ingresar" });
    const enfocables = Array.from(document.querySelectorAll<HTMLElement>("input, button, select, a[href]"));
    expect(enfocables.filter((e) => e.tabIndex >= 0)).toEqual([usuario, clave, mostrarClave, boton]);
    fireEvent.submit(boton.closest("form") as HTMLFormElement);
    expect(await screen.findByText("Escriba su DNI o su correo.")).toBeInTheDocument();
    expect(screen.getByText("Escriba su clave.")).toBeInTheDocument();
    expect(usuario).toHaveAttribute("aria-invalid", "true");
    expect(solicitudes.some((s) => s.ruta === "/auth/login")).toBe(false);
  });
});
