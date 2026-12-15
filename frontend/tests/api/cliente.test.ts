import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ErrorApi, registrarOyenteSesion } from "../../src/api/cliente";
import { servidorFalso } from "../apoyo/servidor";

afterEach(() => {
  vi.unstubAllGlobals();
  registrarOyenteSesion(null);
});

describe("cliente HTTP", () => {
  it("envía X-CSRFToken solo en las solicitudes que no son GET y conserva el mismo origen", async () => {
    const { solicitudes } = servidorFalso({
      "GET /admin/usuarios": { cuerpo: { total: 0, resultados: [] } },
      "POST /auth/logout": { estado: 204 },
    });
    await api.get("/admin/usuarios", { buscar: "ana", pagina: 2, vacio: "" });
    await api.post("/auth/logout");
    const [lectura, escritura] = solicitudes;
    expect(lectura?.cabeceras["X-CSRFToken"]).toBeUndefined();
    expect(lectura?.consulta.get("buscar")).toBe("ana");
    expect(lectura?.consulta.has("vacio")).toBe(false);
    expect(escritura?.cabeceras["X-CSRFToken"]).toBe("token-de-prueba");
    const llamada = vi.mocked(fetch).mock.calls[0];
    expect(llamada?.[1]?.credentials).toBe("same-origin");
  });

  it("convierte el Problema de la API en ErrorApi con sus campos", async () => {
    servidorFalso({
      "POST /admin/usuarios": {
        estado: 400,
        cuerpo: { codigo: "DATOS_INVALIDOS", mensaje: "Revise los datos indicados.", campos: { dni: ["Ya existe."] } },
      },
    });
    const error = await api.post("/admin/usuarios", {}).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ErrorApi);
    expect((error as ErrorApi).codigo).toBe("DATOS_INVALIDOS");
    expect((error as ErrorApi).campos).toEqual({ dni: ["Ya existe."] });
  });

  it("avisa a la sesión ante 401 y ante un rol activo revocado, no ante otros 403", async () => {
    const oyente = vi.fn();
    registrarOyenteSesion(oyente);
    servidorFalso({
      "GET /a": { estado: 401, cuerpo: { codigo: "NO_AUTENTICADO", mensaje: "x" } },
      "GET /b": { estado: 403, cuerpo: { codigo: "ROL_ACTIVO_REQUERIDO", mensaje: "x" } },
      "GET /c": { estado: 403, cuerpo: { codigo: "ACCESO_DENEGADO", mensaje: "x" } },
    });
    for (const ruta of ["/a", "/b", "/c"]) {
      await api.get(ruta).catch(() => undefined);
    }
    expect(oyente.mock.calls.map(([e]) => (e as ErrorApi).codigo)).toEqual(["NO_AUTENTICADO", "ROL_ACTIVO_REQUERIDO"]);
  });

  it("informa la falta de conexión con un mensaje claro", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const error = (await api.get("/x").catch((e: unknown) => e)) as ErrorApi;
    expect(error.codigo).toBe("SIN_CONEXION");
    expect(error.message).toMatch(/conexión/);
  });
});
