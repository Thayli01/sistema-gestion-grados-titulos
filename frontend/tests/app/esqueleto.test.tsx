import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Esqueleto } from "../../src/app/Esqueleto";

// Verifica que el esqueleto de Setup compila, se renderiza y tiene un encabezado principal.
describe("Esqueleto", () => {
  it("muestra el encabezado principal del sistema", () => {
    render(<Esqueleto />);
    expect(
      screen.getByRole("heading", { level: 1, name: "Sistema de Gestión de Grados y Títulos" }),
    ).toBeInTheDocument();
  });
});
