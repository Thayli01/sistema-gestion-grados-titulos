// Solicitud de bachiller y detalle del expediente (T064): requisito faltante en lenguaje claro,
// recibo con número y verificación, envío, observaciones y decisiones registradas con su documento.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderizar, servidorFalso } from "../../apoyo/servidor";
import { detalle, SESION_COMISION, SESION_ESTUDIANTE, SESION_MESA } from "./datos";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const HISTORIAL = { "GET /expedientes/e-1/historial": { cuerpo: [] } };

describe("detalle del expediente del estudiante", () => {
  it("indica el requisito faltante y el siguiente paso, y pide el número del recibo", async () => {
    const { solicitudes } = servidorFalso({
      ...HISTORIAL,
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes/e-1": { cuerpo: detalle() },
      "POST /expedientes/e-1/documentos": { estado: 201, cuerpo: { id: "d-2" } },
    });
    renderizar("/expedientes/e-1");
    expect(await screen.findByText(/Faltan 1 requisito\(s\) obligatorio\(s\): Art. 10 b\)/)).toBeInTheDocument();
    expect(screen.getByText(/Adjunte los requisitos obligatorios y envíe su solicitud/)).toBeInTheDocument();
    expect(screen.getByText(/Pendiente de validación normativa/)).toBeInTheDocument();

    const formulario = screen.getByRole("form", { name: "Adjuntar Art. 10 b)" });
    fireEvent.change(within(formulario).getByLabelText("Archivo (PDF, JPG o PNG)"), {
      target: { files: [new File(["%PDF"], "recibo.pdf", { type: "application/pdf" })] },
    });
    fireEvent.click(within(formulario).getByRole("button", { name: "Adjuntar" }));
    expect(await within(formulario).findByRole("alert")).toHaveTextContent("Escriba el número de recibo.");
    fireEvent.change(within(formulario).getByLabelText("N.° de recibo"), { target: { value: "REC-1" } });
    fireEvent.click(within(formulario).getByRole("button", { name: "Adjuntar" }));
    await waitFor(() => expect(solicitudes.some((s) => s.metodo === "POST")).toBe(true));
    expect(solicitudes.find((s) => s.metodo === "POST")?.cuerpo).toEqual({
      clase: "REQUISITO",
      tipo_requisito: "BAC_RECIBO_PAGO",
      archivo: "archivo:recibo.pdf",
      datos: JSON.stringify({ numero_recibo: "REC-1" }),
    });
  });

  it("los requisitos c) y d) se consignan como dato, sin archivo (Art. 10)", async () => {
    const { solicitudes } = servidorFalso({
      ...HISTORIAL,
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes/e-1": {
        cuerpo: detalle({
          requisitos: [
            { codigo: "BAC_ANIO_CULMINACION", descripcion: "Consignar datos del año de culminación de estudios.", articulo: "Art. 10 c)", obligatorio: true, cumplido: false, tipo_dato: "DATO", documento: null },
            { codigo: "BAC_FECHA_PRIMERA_MATRICULA", descripcion: "Consignar la fecha de la primera matrícula.", articulo: "Art. 10 d)", obligatorio: true, cumplido: true, tipo_dato: "DATO", documento: { id: "d-9", datos: { valor: "2019-03-18" } } },
          ],
        }),
      },
      "POST /expedientes/e-1/documentos": { estado: 201, cuerpo: { id: "d-3" } },
    });
    renderizar("/expedientes/e-1");
    expect(await screen.findByText("Consignado: 2019-03-18")).toBeInTheDocument();
    const formulario = screen.getByRole("form", { name: "Consignar Art. 10 c)" });
    expect(within(formulario).queryByLabelText("Archivo (PDF, JPG o PNG)")).not.toBeInTheDocument();
    fireEvent.change(within(formulario).getByLabelText("Dato que consigna"), { target: { value: "2024" } });
    fireEvent.click(within(formulario).getByRole("button", { name: "Consignar" }));
    await waitFor(() => expect(solicitudes.some((s) => s.metodo === "POST")).toBe(true));
    expect(solicitudes.find((s) => s.metodo === "POST")?.cuerpo).toEqual({
      clase: "REQUISITO",
      tipo_requisito: "BAC_ANIO_CULMINACION",
      datos: JSON.stringify({ valor: "2024" }),
    });
  });

  it("envía tras confirmar y muestra el rechazo por requisito faltante", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    servidorFalso({
      ...HISTORIAL,
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes/e-1": { cuerpo: detalle() },
      "POST /expedientes/e-1/enviar": {
        estado: 400,
        cuerpo: { codigo: "REQUISITO_FALTANTE", mensaje: "Faltan requisitos obligatorios.", campos: { BAC_RECIBO_PAGO: ["Requisito obligatorio sin presentar."] } },
      },
    });
    renderizar("/expedientes/e-1");
    fireEvent.click(await screen.findByRole("button", { name: "Enviar solicitud" }));
    expect(await screen.findByText(/Faltan requisitos obligatorios. BAC_RECIBO_PAGO/)).toBeInTheDocument();
  });

  it("pendiente de recepción: indica acudir a Mesa de Partes y no permite cargar", async () => {
    servidorFalso({
      ...HISTORIAL,
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes/e-1": { cuerpo: detalle({ estado: "PENDIENTE_RECEPCION_FISICA", acciones_disponibles: [] }) },
    });
    renderizar("/expedientes/e-1");
    expect(await screen.findByText(/Presente su expediente físico en Mesa de Partes/)).toBeInTheDocument();
    expect(screen.getByText("Se asigna en la recepción física")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Adjuntar" })).not.toBeInTheDocument();
  });

  it("observado: muestra la observación y permite marcarla como subsanada", async () => {
    const { solicitudes } = servidorFalso({
      ...HISTORIAL,
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes/e-1": {
        cuerpo: detalle({
          estado: "OBSERVADO",
          observaciones_pendientes: [{ id: "o-1", ronda: 1, texto: "Copia ilegible", estado: "PENDIENTE" }],
          acciones_disponibles: [{ accion: "SUBSANAR", etiqueta: "Presentar subsanación", subproceso_id: null, tipo: "SUBSANACION" }],
        }),
      },
      "POST /observaciones/o-1/levantar": { cuerpo: { id: "o-1", estado: "LEVANTADA" } },
    });
    renderizar("/expedientes/e-1");
    expect(await screen.findByText("Copia ilegible")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Qué hizo para subsanarla"), { target: { value: "Copia nueva" } });
    fireEvent.click(screen.getByRole("button", { name: "Marcar como subsanada" }));
    await waitFor(() => expect(solicitudes.find((s) => s.ruta === "/observaciones/o-1/levantar")?.cuerpo).toEqual({ comentario: "Copia nueva" }));
    expect(screen.getByRole("button", { name: "Presentar subsanación" })).toBeInTheDocument();
  });
});

describe("responsables", () => {
  it("la Comisión registra el dictamen con su documento emitido (sin decisión automática)", async () => {
    const { solicitudes } = servidorFalso({
      ...HISTORIAL,
      "GET /auth/sesion": { cuerpo: SESION_COMISION },
      "GET /expedientes/e-1": {
        cuerpo: detalle({
          estado: "EN_COMISION",
          acciones_disponibles: [
            { accion: "OBSERVAR", etiqueta: "Registrar observaciones", subproceso_id: null, tipo: "OBSERVACION" },
            { accion: "REGISTRAR_DECISION", etiqueta: "Registrar decisión", subproceso_id: null, tipo: "DECISION", tipo_decision: "DICTAMEN_COMISION" },
          ],
        }),
      },
      "POST /expedientes/e-1/documentos": { estado: 201, cuerpo: { id: "d-dict" } },
      "POST /expedientes/e-1/decisiones": { estado: 201, cuerpo: {} },
    });
    renderizar("/expedientes/e-1");
    const form = await screen.findByRole("form", { name: "Registrar: Dictamen de la Comisión dictaminadora" });
    fireEvent.click(within(form).getByRole("button", { name: "Registrar decisión" }));
    expect(await within(form).findByRole("alert")).toHaveTextContent(/Complete el resultado/);
    fireEvent.change(within(form).getByLabelText("Resultado"), { target: { value: "FAVORABLE" } });
    fireEvent.change(within(form).getByLabelText("Número del documento"), { target: { value: "DICT-7-2026" } });
    fireEvent.change(within(form).getByLabelText("Fecha de emisión"), { target: { value: "2026-12-13" } });
    fireEvent.change(within(form).getByLabelText("Archivo del documento"), {
      target: { files: [new File(["%PDF"], "dictamen.pdf", { type: "application/pdf" })] },
    });
    fireEvent.click(within(form).getByRole("button", { name: "Registrar decisión" }));
    await waitFor(() => expect(solicitudes.some((s) => s.ruta === "/expedientes/e-1/decisiones")).toBe(true));
    expect(solicitudes.find((s) => s.ruta === "/expedientes/e-1/documentos")?.cuerpo).toMatchObject({ clase: "DICTAMEN", numero: "DICT-7-2026", fecha_emision: "2026-12-13" });
    expect(solicitudes.find((s) => s.ruta === "/expedientes/e-1/decisiones")?.cuerpo).toEqual({ tipo: "DICTAMEN_COMISION", resultado: "FAVORABLE", documento_id: "d-dict" });
  });

  it("Mesa de Partes registra la recepción física con fecha oficial en hora de Lima", async () => {
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_MESA },
      "GET /mesa-partes/pendientes": { cuerpo: [{ id: "e-1", codigo: "BAC-2026-000001", integrantes: ["DEMO-0001"], estado: "PENDIENTE_RECEPCION_FISICA" }] },
      "POST /mesa-partes/recepciones": { estado: 201, cuerpo: detalle({ estado: "EN_ESCUELA" }) },
    });
    renderizar("/mesa-partes");
    fireEvent.click(await screen.findByRole("button", { name: "Registrar recepción" }));
    fireEvent.change(screen.getByLabelText("N.° de expediente oficial"), { target: { value: "EXP-77" } });
    fireEvent.change(screen.getByLabelText("Fecha y hora oficial de recepción (hora de Lima)"), { target: { value: "2026-12-13T09:30" } });
    fireEvent.change(screen.getByLabelText("Constancia de recepción"), {
      target: { files: [new File(["%PDF"], "constancia.pdf", { type: "application/pdf" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Registrar recepción" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Recepción registrada: BAC-2026-000001 con N.° EXP-77.");
    expect(solicitudes.find((s) => s.metodo === "POST")?.cuerpo).toEqual({
      expediente_id: "e-1",
      numero_expediente_oficial: "EXP-77",
      fecha_oficial: "2026-12-13T09:30:00-05:00",
      constancia: "archivo:constancia.pdf",
    });
  });
});
