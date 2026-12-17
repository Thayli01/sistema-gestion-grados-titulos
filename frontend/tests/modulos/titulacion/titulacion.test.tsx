// Titulación por tesis (T099): registro del proyecto con asesor y segundo integrante, nominación
// del jurado con sugerencia de presidente, calificación y cierre por el presidente, e inicio del
// trámite de título. Todo contra la API simulada; las reglas las aplica el backend.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { asignacion, renderizar, servidorFalso, sesion } from "../../apoyo/servidor";
import { detalle, SESION_ESTUDIANTE } from "../bachiller/datos";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const DECANO = asignacion("a-dec", "DECANO", { facultad: "1", facultad_nombre: "Facultad Ficticia" });
const SESION_DECANO = sesion([DECANO], DECANO, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_DECISION", "REGISTRAR_OBSERVACION", "TRANSITAR_ETAPA"]);
const JURADO = asignacion("a-jur", "JURADO");
const SESION_JURADO = sesion([JURADO], JURADO, ["CONSULTAR_EXPEDIENTE", "REGISTRAR_DECISION", "REGISTRAR_OBSERVACION", "TRANSITAR_ETAPA"]);

const DOCENTES = [
  { id: "doc-a", nombre: "Arturo Asesor", verificacion: { condicion: "NOMBRADO", categoria: "ASOCIADO", antiguedad_anios: 12, activo: true }, puede_ser_asesor: true },
  { id: "doc-j", nombre: "Julia Jurado", verificacion: { condicion: "NOMBRADO", categoria: "PRINCIPAL", antiguedad_anios: 20, activo: true }, puede_ser_asesor: true },
  { id: "doc-k", nombre: "Jorge Jurado", verificacion: { condicion: "NOMBRADO", categoria: "AUXILIAR", antiguedad_anios: 6, activo: true }, puede_ser_asesor: true },
  { id: "doc-c", nombre: "Carmen Contratada", verificacion: { condicion: "CONTRATADO", categoria: "AUXILIAR", antiguedad_anios: 1, activo: true }, puede_ser_asesor: false },
];

function proyecto(cambios: Record<string, unknown> = {}) {
  return {
    titulo: "Tesis ficticia",
    linea_investigacion: "Sistemas",
    enfoque: "CUANTITATIVO",
    asesor_id: "doc-a",
    asesor: "Arturo Asesor",
    inscrito_en: null,
    url_repositorio: null,
    jurado: null,
    sustentaciones: [],
    ...cambios,
  };
}

function detalleTesis(subproceso: { tipo: string; estado: string }, cambios = {}) {
  return detalle({
    codigo: "TIT-2026-000001",
    procedimiento: "TITULACION_TESIS",
    estado: "EN_PROYECTO",
    integrantes: ["DEMO-0020", "DEMO-0021"],
    subprocesos: [{ id: "s-1", tipo: subproceso.tipo, estado: subproceso.estado, integrante: null }],
    requisitos: [],
    acciones_disponibles: [],
    ...cambios,
  });
}

describe("titulación por tesis", () => {
  it("registra el proyecto con asesor y segundo integrante, y muestra el rechazo del backend", async () => {
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /titulacion/docentes": { cuerpo: DOCENTES },
      "POST /titulacion/expedientes": {
        estado: 400,
        cuerpo: { codigo: "GRADO_BACHILLER_REQUERIDO", mensaje: "El estudiante DEMO-0022 no tiene el grado de bachiller según el registro académico." },
      },
    });
    renderizar("/titulacion/nuevo");
    const formulario = await screen.findByRole("form", { name: "Datos del proyecto" });
    expect(await within(formulario).findByRole("option", { name: /Carmen Contratada .*no cumple el perfil de asesor/ })).toBeInTheDocument();

    fireEvent.click(within(formulario).getByRole("button", { name: "Registrar proyecto" }));
    expect(await within(formulario).findByRole("alert")).toHaveTextContent("Complete el título");

    fireEvent.change(within(formulario).getByLabelText("Título del proyecto"), { target: { value: "Tesis ficticia" } });
    fireEvent.change(within(formulario).getByLabelText("Línea de investigación"), { target: { value: "Sistemas" } });
    fireEvent.change(within(formulario).getByLabelText("Enfoque"), { target: { value: "MIXTO" } });
    fireEvent.change(within(formulario).getByLabelText("Asesor propuesto"), { target: { value: "doc-a" } });
    fireEvent.change(within(formulario).getByLabelText("Código del segundo integrante (opcional)"), { target: { value: "DEMO-0022" } });
    fireEvent.click(within(formulario).getByRole("button", { name: "Registrar proyecto" }));

    expect(await within(formulario).findByRole("alert")).toHaveTextContent("no tiene el grado de bachiller");
    expect(solicitudes.find((s) => s.metodo === "POST")?.cuerpo).toEqual({
      titulo: "Tesis ficticia",
      linea_investigacion: "Sistemas",
      enfoque: "MIXTO",
      asesor_id: "doc-a",
      segundo_integrante_codigo: "DEMO-0022",
    });
  });

  it("el Decano nomina el jurado con la sugerencia de presidente y el acto de nominación", async () => {
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_DECANO },
      "GET /expedientes/e-1": {
        cuerpo: detalleTesis(
          { tipo: "PROYECTO", estado: "PROYECTO_RECIBIDO" },
          {
            acciones_disponibles: [
              { accion: "NOMINAR", etiqueta: "Registrar nominación del jurado", subproceso_id: "s-1", tipo: "DECISION", tipo_decision: "NOMINACION_JURADO" },
            ],
          },
        ),
      },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
      "GET /titulacion/e-1/proyecto": { cuerpo: proyecto() },
      "GET /titulacion/docentes": { cuerpo: DOCENTES },
      "GET /titulacion/e-1/jurado": { cuerpo: { jurado: null, presidente_sugerido_id: "doc-j" } },
      "POST /expedientes/e-1/documentos": { estado: 201, cuerpo: { id: "acto-1" } },
      "PUT /titulacion/e-1/jurado": { cuerpo: { jurado: null } },
    });
    renderizar("/expedientes/e-1");
    const formulario = await screen.findByRole("form", { name: "Registrar la nominación del jurado" });
    // La nominación no aparece además como decisión genérica.
    expect(screen.queryByRole("form", { name: /Registrar: Nominación/ })).not.toBeInTheDocument();
    expect((await within(formulario).findAllByRole("option", { name: /Julia Jurado/ })).length).toBeGreaterThan(0);
    fireEvent.change(within(formulario).getByLabelText("Miembro 2"), { target: { value: "doc-j" } });
    fireEvent.change(within(formulario).getByLabelText("Miembro 3"), { target: { value: "doc-k" } });
    fireEvent.click(within(formulario).getByRole("button", { name: "Sugerir presidente" }));
    expect(await within(formulario).findByText(/Se sugiere como presidente a Julia Jurado/)).toBeInTheDocument();
    expect(solicitudes.find((s) => s.ruta === "/titulacion/e-1/jurado")?.consulta.get("miembros")).toBe("doc-a,doc-j,doc-k");

    fireEvent.change(within(formulario).getByLabelText("N.° del acto de nominación"), { target: { value: "RD-001" } });
    fireEvent.change(within(formulario).getByLabelText("Fecha de emisión"), { target: { value: "2026-12-11" } });
    fireEvent.change(within(formulario).getByLabelText("Archivo del acto"), {
      target: { files: [new File(["%PDF"], "acto.pdf", { type: "application/pdf" })] },
    });
    fireEvent.click(within(formulario).getByRole("button", { name: "Registrar nominación" }));
    await waitFor(() => expect(solicitudes.some((s) => s.metodo === "PUT")).toBe(true));
    expect(solicitudes.find((s) => s.metodo === "PUT")?.cuerpo).toEqual({
      miembros: ["doc-a", "doc-j", "doc-k"],
      presidente_id: "doc-j",
      acto_nominacion_id: "acto-1",
      justificacion_contratados: "",
    });
  });

  it("el presidente del jurado registra su nota y puede cerrar la calificación", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const sustentacion = {
      id: "su-1",
      intento: 1,
      fecha_hora: "2027-01-20T15:00:00Z",
      lugar: "Auditorio",
      publicada_en: null,
      estado: "PROGRAMADA",
      nota_final: null,
      resultado: null,
      con_observaciones: false,
      calificacion_habilitada: true,
      advertencias: [],
      calificaciones: [
        { miembro_id: "m-1", docente_id: "u-1", nombre: "Persona Ficticia Prueba", cargo: "PRESIDENTE", registrada: false, nota: null },
        { miembro_id: "m-2", docente_id: "doc-a", nombre: "Arturo Asesor", cargo: "MIEMBRO", registrada: true, nota: null },
      ],
    };
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_JURADO },
      "GET /expedientes/e-1": { cuerpo: detalleTesis({ tipo: "SUSTENTACION", estado: "SUSTENTACION_PROGRAMADA" }, { estado: "EN_SUSTENTACION" }) },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
      "GET /titulacion/e-1/proyecto": { cuerpo: proyecto({ sustentaciones: [sustentacion] }) },
      "PUT /titulacion/sustentaciones/su-1/calificaciones": { cuerpo: sustentacion },
      "POST /titulacion/sustentaciones/su-1/cerrar": { cuerpo: sustentacion },
    });
    renderizar("/expedientes/e-1");
    const nota = await screen.findByLabelText("Nota de 0 a 20");
    fireEvent.change(nota, { target: { value: "16" } });
    fireEvent.click(screen.getByRole("button", { name: "Registrar nota" }));
    await waitFor(() => expect(solicitudes.some((s) => s.metodo === "PUT")).toBe(true));
    expect(solicitudes.find((s) => s.metodo === "PUT")?.cuerpo).toEqual({ nota: 16 });

    fireEvent.click(screen.getByRole("checkbox", { name: /Aprobada con observaciones/ }));
    fireEvent.click(screen.getByRole("button", { name: "Cerrar calificación" }));
    await waitFor(() => expect(solicitudes.some((s) => s.ruta.endsWith("/cerrar"))).toBe(true));
    expect(solicitudes.find((s) => s.ruta.endsWith("/cerrar"))?.cuerpo).toEqual({ con_observaciones: true });
  });

  it("antes de la fecha y hora programadas la calificación está deshabilitada (Art. 39–41)", async () => {
    const sustentacion = {
      id: "su-1",
      intento: 1,
      fecha_hora: "2027-01-04T15:00:00Z",
      lugar: "Auditorio",
      publicada_en: "2026-12-15T20:00:00Z",
      estado: "PROGRAMADA",
      nota_final: null,
      resultado: null,
      con_observaciones: false,
      calificacion_habilitada: false,
      advertencias: [],
      calificaciones: [
        { miembro_id: "m-1", docente_id: "u-1", nombre: "Persona Ficticia Prueba", cargo: "PRESIDENTE", registrada: false, nota: null },
        { miembro_id: "m-2", docente_id: "doc-a", nombre: "Arturo Asesor", cargo: "MIEMBRO", registrada: false, nota: null },
      ],
    };
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_JURADO },
      "GET /expedientes/e-1": { cuerpo: detalleTesis({ tipo: "SUSTENTACION", estado: "SUSTENTACION_PROGRAMADA" }, { estado: "EN_SUSTENTACION" }) },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
      "GET /titulacion/e-1/proyecto": { cuerpo: proyecto({ sustentaciones: [sustentacion] }) },
    });
    renderizar("/expedientes/e-1");
    expect(await screen.findByText(/La calificación se habilita desde el .*4 ene\. 2027.*10:00/)).toBeInTheDocument();
    expect(screen.getByLabelText("Nota de 0 a 20")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Registrar nota" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cerrar calificación" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Registrar nota" }));
    expect(solicitudes.some((s) => s.metodo !== "GET")).toBe(false);
  });

  it("si el servidor responde SUSTENTACION_NO_REALIZADA, se muestra su mensaje", async () => {
    const sustentacion = {
      id: "su-1",
      intento: 1,
      fecha_hora: "2027-01-04T15:00:00Z",
      lugar: "Auditorio",
      publicada_en: null,
      estado: "PROGRAMADA",
      nota_final: null,
      resultado: null,
      con_observaciones: false,
      calificacion_habilitada: true,
      advertencias: [],
      calificaciones: [{ miembro_id: "m-2", docente_id: "u-1", nombre: "Persona Ficticia Prueba", cargo: "MIEMBRO", registrada: false, nota: null }],
    };
    servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_JURADO },
      "GET /expedientes/e-1": { cuerpo: detalleTesis({ tipo: "SUSTENTACION", estado: "SUSTENTACION_PROGRAMADA" }, { estado: "EN_SUSTENTACION" }) },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
      "GET /titulacion/e-1/proyecto": { cuerpo: proyecto({ sustentaciones: [sustentacion] }) },
      "PUT /titulacion/sustentaciones/su-1/calificaciones": {
        estado: 409,
        cuerpo: { codigo: "SUSTENTACION_NO_REALIZADA", mensaje: "La calificación se registra después del acto de sustentación (Art. 39–41)." },
      },
    });
    renderizar("/expedientes/e-1");
    fireEvent.change(await screen.findByLabelText("Nota de 0 a 20"), { target: { value: "16" } });
    fireEvent.click(screen.getByRole("button", { name: "Registrar nota" }));
    expect(await screen.findByText(/después del acto de sustentación/)).toBeInTheDocument();
  });

  it("el titulando inicia su trámite de título para precargar los requisitos conocidos", async () => {
    const { solicitudes } = servidorFalso({
      "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
      "GET /expedientes/e-1": { cuerpo: detalleTesis({ tipo: "TRAMITE_TITULO", estado: "BORRADOR" }, { estado: "EN_TRAMITE_TITULO" }) },
      "GET /expedientes/e-1/historial": { cuerpo: [] },
      "GET /titulacion/e-1/proyecto": { cuerpo: proyecto() },
      "POST /titulacion/e-1/tramite-titulo": { cuerpo: detalleTesis({ tipo: "TRAMITE_TITULO", estado: "BORRADOR" }) },
    });
    renderizar("/expedientes/e-1");
    fireEvent.click(await screen.findByRole("button", { name: "Iniciar mi trámite de título" }));
    expect(await screen.findByText(/Se precargaron los requisitos/)).toBeInTheDocument();
    expect(solicitudes.some((s) => s.metodo === "POST" && s.ruta === "/titulacion/e-1/tramite-titulo")).toBe(true);
  });
});
