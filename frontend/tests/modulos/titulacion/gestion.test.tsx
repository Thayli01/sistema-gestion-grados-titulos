// Solicitudes de cambio (Art. 18, 33), originalidad (Art. 21) y retiro de integrante (Art. 23)
// desde el detalle del expediente, y requisitos del Art. 73 f) y l) pendientes de validación.
// Todo contra la API simulada; las reglas las aplica el backend.

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { asignacion, renderizar, servidorFalso, sesion } from "../../apoyo/servidor";
import { detalle, SESION_ESTUDIANTE } from "../bachiller/datos";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const ACCIONES = ["CONSULTAR_EXPEDIENTE", "REGISTRAR_DECISION", "REGISTRAR_OBSERVACION", "TRANSITAR_ETAPA"] as const;
const DECANO = asignacion("a-dec", "DECANO", { facultad: "1", facultad_nombre: "Facultad Ficticia" });
const SESION_DECANO = sesion([DECANO], DECANO, [...ACCIONES]);
const ASESOR = asignacion("a-ase", "ASESOR");
const SESION_ASESOR = sesion([ASESOR], ASESOR, [...ACCIONES]);
const PERSONAL = asignacion("a-per", "PERSONAL_ADMINISTRATIVO", { facultad: "1", facultad_nombre: "Facultad Ficticia" });
const SESION_PERSONAL = sesion([PERSONAL], PERSONAL, ["CONSULTAR_EXPEDIENTE", "REVISAR_DOCUMENTACION", ...ACCIONES]);

const PROYECTO = {
  titulo: "Tesis ficticia",
  linea_investigacion: "Sistemas",
  enfoque: "MIXTO",
  asesor_id: "doc-a",
  asesor: "Arturo Asesor",
  inscrito_en: null,
  url_repositorio: null,
  jurado: {
    nominado_en: "2026-12-11T10:00:00Z",
    miembros: [
      { id: "m-1", docente_id: "doc-j", nombre: "Julia Jurado", cargo: "PRESIDENTE", es_asesor: false },
      { id: "m-2", docente_id: "doc-a", nombre: "Arturo Asesor", cargo: "MIEMBRO", es_asesor: true },
      { id: "m-3", docente_id: "doc-k", nombre: "Jorge Jurado", cargo: "MIEMBRO", es_asesor: false },
    ],
  },
  sustentaciones: [],
  originalidad: {},
  integrantes: [
    { id: "i-1", codigo: "DEMO-0020", nombre: "Tesista Uno" },
    { id: "i-2", codigo: "DEMO-0021", nombre: "Tesista Dos" },
  ],
};

const PENDIENTE = {
  id: "sc-1",
  tipo: "MIEMBRO_JURADO",
  miembro_id: "m-3",
  miembro: "Jorge Jurado",
  solicitante: "Tesista Uno",
  rol_solicitante: "ESTUDIANTE",
  justificacion: "Incomprensiones reiteradas con el miembro revisor.",
  estado: "PENDIENTE",
  creada_en: "2026-12-12T10:00:00Z",
  resolucion_id: null,
  reemplazo: null,
  resuelta_en: null,
};

function expediente(cambios = {}) {
  return detalle({
    codigo: "TIT-2026-000001",
    procedimiento: "TITULACION_TESIS",
    estado: "EN_PROYECTO",
    integrantes: ["DEMO-0020", "DEMO-0021"],
    subprocesos: [{ id: "s-1", tipo: "PROYECTO", estado: "PROYECTO_EN_REVISION", integrante: null }],
    requisitos: [],
    acciones_disponibles: [],
    ...cambios,
  });
}

function rutas(extra: Record<string, unknown>) {
  return {
    "GET /expedientes/e-1": { cuerpo: expediente() },
    "GET /expedientes/e-1/historial": { cuerpo: [] },
    "GET /titulacion/e-1/proyecto": { cuerpo: PROYECTO },
    "GET /titulacion/e-1/solicitudes-cambio": { cuerpo: [] },
    "GET /titulacion/e-1/retiros": { cuerpo: [] },
    ...extra,
  } as Parameters<typeof servidorFalso>[0];
}

function adjuntar(contenedor: HTMLElement, numero: string) {
  fireEvent.change(within(contenedor).getByLabelText("N.° del documento"), { target: { value: numero } });
  fireEvent.change(within(contenedor).getByLabelText("Fecha de emisión"), { target: { value: "2026-12-13" } });
  fireEvent.change(within(contenedor).getByLabelText("Archivo del documento"), {
    target: { files: [new File(["%PDF"], "acto.pdf", { type: "application/pdf" })] },
  });
}

describe("gestión de la titulación", () => {
  it("el tesista solicita el cambio de un miembro del jurado (no del asesor)", async () => {
    const { solicitudes } = servidorFalso(
      rutas({
        "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
        "POST /titulacion/e-1/solicitudes-cambio": { estado: 201, cuerpo: PENDIENTE },
      }),
    );
    renderizar("/expedientes/e-1");
    const formulario = await screen.findByRole("form", { name: "Solicitar un cambio" }, { timeout: 5000 });
    fireEvent.change(within(formulario).getByLabelText("Tipo de cambio"), { target: { value: "MIEMBRO_JURADO" } });
    const miembros = within(formulario).getByLabelText("Miembro del jurado");
    // El asesor no se ofrece: se cambia con la solicitud de cambio de asesor.
    expect(within(miembros).queryByRole("option", { name: "Arturo Asesor" })).not.toBeInTheDocument();
    fireEvent.click(within(formulario).getByRole("button", { name: "Registrar solicitud" }));
    expect(await within(formulario).findByRole("alert")).toHaveTextContent("al menos 20 caracteres");

    fireEvent.change(miembros, { target: { value: "m-3" } });
    fireEvent.change(within(formulario).getByLabelText("Justificación"), { target: { value: PENDIENTE.justificacion } });
    fireEvent.click(within(formulario).getByRole("button", { name: "Registrar solicitud" }));
    expect(await within(formulario).findByText(/Se resolverá con el acto resolutivo/)).toBeInTheDocument();
    expect(solicitudes.find((s) => s.metodo === "POST")?.cuerpo).toEqual({
      tipo: "MIEMBRO_JURADO",
      miembro_id: "m-3",
      justificacion: PENDIENTE.justificacion,
    });
  });

  it("el Decano registra el acto resolutivo favorable con el docente designado", async () => {
    const { solicitudes } = servidorFalso(
      rutas({
        "GET /auth/sesion": { cuerpo: SESION_DECANO },
        "GET /titulacion/e-1/solicitudes-cambio": { cuerpo: [PENDIENTE] },
        "GET /titulacion/docentes": {
          cuerpo: [{ id: "doc-n", nombre: "Nora Nueva", verificacion: { condicion: "NOMBRADO", categoria: "ASOCIADO", antiguedad_anios: 6, activo: true }, puede_ser_asesor: true }],
        },
        "POST /expedientes/e-1/documentos": { estado: 201, cuerpo: { id: "doc-res" } },
        "POST /expedientes/e-1/decisiones": { estado: 201, cuerpo: expediente() },
      }),
    );
    renderizar("/expedientes/e-1");
    const lista = await screen.findByRole("list", { name: "Solicitudes de cambio" }, { timeout: 5000 });
    expect(within(lista).getByText("Pendiente de acto resolutivo")).toBeInTheDocument();
    const formulario = within(lista).getByRole("form", { name: "Registrar el acto resolutivo" });
    fireEvent.change(within(formulario).getByLabelText("Resultado"), { target: { value: "FAVORABLE" } });
    await within(formulario).findByRole("option", { name: /Nora Nueva/ });
    fireEvent.change(within(formulario).getByLabelText("Nuevo miembro designado"), { target: { value: "doc-n" } });
    adjuntar(formulario, "RD-050");
    fireEvent.click(within(formulario).getByRole("button", { name: "Registrar acto resolutivo" }));
    await waitFor(() => expect(solicitudes.some((s) => s.ruta === "/expedientes/e-1/decisiones")).toBe(true));
    expect(solicitudes.find((s) => s.ruta === "/expedientes/e-1/documentos")?.cuerpo).toMatchObject({ clase: "RESOLUCION", numero: "RD-050" });
    expect(solicitudes.find((s) => s.ruta === "/expedientes/e-1/decisiones")?.cuerpo).toEqual({
      tipo: "RESOLUCION_CAMBIO",
      resultado: "FAVORABLE",
      documento_id: "doc-res",
      solicitud_cambio_id: "sc-1",
      nuevo_docente_id: "doc-n",
    });
  });

  it("el asesor registra el análisis de originalidad y se muestra sin calificarlo", async () => {
    let analizado = false;
    const { solicitudes } = servidorFalso(
      rutas({
        "GET /auth/sesion": { cuerpo: SESION_ASESOR },
        "GET /expedientes/e-1": {
          cuerpo: expediente({
            requisitos: [
              {
                codigo: "PROY_DOCUMENTO",
                descripcion: "01 ejemplar del proyecto de tesis en físico y en digital.",
                articulo: "Art. 15 a)",
                obligatorio: true,
                cumplido: true,
                tipo_dato: "ARCHIVO_PDF",
                subproceso_id: "s-1",
                validacion_pendiente: null,
                documento: { id: "d-proy", clase: "REQUISITO", nombre_archivo: "proyecto.pdf", verificacion_externa: "VERIFICADO" },
              },
            ],
          }),
        },
        "GET /titulacion/e-1/proyecto": () => ({
          cuerpo: analizado
            ? {
                ...PROYECTO,
                originalidad: {
                  PROYECTO_TESIS: {
                    analisis_id: "ORI-1",
                    porcentaje_similitud: 12.5,
                    constancia_url: "https://ejemplo.invalid/ORI-1",
                    documento_id: "d-proy",
                    registrado_en: "2026-12-13T10:00:00Z",
                  },
                },
              }
            : PROYECTO,
        }),
        "POST /titulacion/e-1/originalidad": () => {
          analizado = true;
          return { estado: 201, cuerpo: { id: "d-proy", verificacion_externa: "VERIFICADO" } };
        },
      }),
    );
    renderizar("/expedientes/e-1");
    const resultados = await screen.findByRole("list", { name: "Resultados de originalidad" }, { timeout: 5000 });
    fireEvent.click(within(resultados).getByRole("button", { name: "Registrar análisis" }));
    await waitFor(() => expect(resultados).toHaveTextContent(/12[,.]5 % de similitud/));
    expect(resultados).toHaveTextContent("constancia ORI-1");
    expect(solicitudes.find((s) => s.metodo === "POST")?.cuerpo).toEqual({ trabajo: "PROYECTO_TESIS", documento_id: "d-proy" });
    // El documento del proyecto no se presenta como "Verificado": el análisis no se califica.
    expect(screen.getByText("Análisis de originalidad registrado")).toBeInTheDocument();
    expect(screen.queryByText("Verificado")).not.toBeInTheDocument();
  });

  it("registra el retiro de un integrante y la resolución sin cambiar el trámite", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const retiro = {
      id: "r-1",
      integrante_id: "i-2",
      integrante: "Tesista Dos",
      motivo: "El segundo integrante se retira por motivos personales.",
      registrado_en: "2026-12-13T10:00:00Z",
      estado: "PENDIENTE_RESOLUCION",
      resolucion: null,
      sustento_id: "d-sus",
    };
    const { solicitudes } = servidorFalso(
      rutas({
        "GET /auth/sesion": { cuerpo: SESION_PERSONAL },
        "GET /titulacion/e-1/retiros": { cuerpo: [retiro] },
        "POST /titulacion/e-1/retiros": { estado: 201, cuerpo: retiro },
        "POST /expedientes/e-1/documentos": { estado: 201, cuerpo: { id: "doc-rf" } },
        "POST /titulacion/retiros/r-1/resolucion": { cuerpo: { ...retiro, estado: "RESOLUCION_REGISTRADA" } },
      }),
    );
    renderizar("/expedientes/e-1");
    expect(await screen.findByText(/pendiente de resolución de la Facultad \(Art. 23\)/, undefined, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ver documento de sustento" })).toHaveAttribute("href", expect.stringContaining("/documentos/d-sus/archivo"));
    const formulario = screen.getByRole("form", { name: "Registrar la resolución de la Facultad" });
    adjuntar(formulario, "RF-007");
    fireEvent.click(within(formulario).getByRole("button", { name: "Registrar resolución" }));
    await waitFor(() => expect(solicitudes.some((s) => s.ruta === "/titulacion/retiros/r-1/resolucion")).toBe(true));
    expect(solicitudes.find((s) => s.ruta === "/titulacion/retiros/r-1/resolucion")?.cuerpo).toEqual({ documento_id: "doc-rf" });

    const nuevo = screen.getByRole("form", { name: "Registrar un retiro" });
    fireEvent.change(within(nuevo).getByLabelText("Integrante"), { target: { value: "i-1" } });
    fireEvent.change(within(nuevo).getByLabelText("Motivo"), { target: { value: "Cambio de situación del integrante por traslado." } });
    fireEvent.change(within(nuevo).getByLabelText(/Documento de sustento/), {
      target: { files: [new File(["%PDF"], "sustento.pdf", { type: "application/pdf" })] },
    });
    fireEvent.click(within(nuevo).getByRole("button", { name: "Registrar retiro" }));
    await waitFor(() => expect(solicitudes.some((s) => s.metodo === "POST" && s.ruta === "/titulacion/e-1/retiros")).toBe(true));
    // Con sustento, el retiro se envía como formulario con el archivo.
    expect(solicitudes.find((s) => s.ruta === "/titulacion/e-1/retiros" && s.metodo === "POST")?.cuerpo).toEqual({
      integrante_id: "i-1",
      motivo: "Cambio de situación del integrante por traslado.",
      archivo: "archivo:sustento.pdf",
    });
  });

  it("marca los requisitos del Art. 73 f) y l) como pendientes de validación", async () => {
    const nota = "Documento adjunto pendiente de validación de originalidad: la copia presentada no constituye originalidad verificada.";
    servidorFalso(
      rutas({
        "GET /auth/sesion": { cuerpo: SESION_ESTUDIANTE },
        "GET /expedientes/e-1": {
          cuerpo: expediente({
            estado: "EN_TRAMITE_TITULO",
            subprocesos: [{ id: "s-4", tipo: "TRAMITE_TITULO", estado: "EN_DECANATO", integrante: "DEMO-0020" }],
            requisitos: [
              {
                codigo: "TIT_CONSTANCIA_ORIGINALIDAD",
                descripcion: "Constancia de originalidad de la tesis.",
                articulo: "Art. 73 l)",
                obligatorio: true,
                cumplido: true,
                tipo_dato: "ARCHIVO_PDF",
                subproceso_id: "s-4",
                validacion_pendiente: nota,
                documento: { id: "d-l", clase: "REQUISITO", nombre_archivo: "constancia.pdf", verificacion_externa: null },
              },
            ],
          }),
        },
      }),
    );
    renderizar("/expedientes/e-1");
    expect(await screen.findByText("Presentado · pendiente de validación", undefined, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(nota);
    expect(screen.queryByText("Presentado")).not.toBeInTheDocument();
  });
});
