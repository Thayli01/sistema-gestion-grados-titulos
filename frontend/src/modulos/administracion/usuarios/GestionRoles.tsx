// Roles de un usuario (T081, T082; FR-026b): asignar con su ámbito y revocar con confirmación.
// Los campos que se piden según el rol orientan al administrador; la API vuelve a validarlo todo.

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import type { AsignacionNueva, AsignacionRol, Rol, UsuarioAdmin } from "../../../api/cliente";
import { useSesion } from "../../../app/sesion";
import { describirAsignacion, NOMBRE_ROL } from "../../../compartido/etiquetas";
import { Alerta, Aviso, CampoSeleccion, CampoTexto } from "../../../compartido/formulario/Campos";
import { aplicarErroresServidor } from "../../../compartido/formulario/erroresServidor";
import { resolverZod } from "../../../compartido/formulario/resolverZod";
import { nombreCompleto, useAsignarRol, useCatalogo, useRevocarRol, type Escuela, type Facultad } from "./consultas";

const ROLES = Object.keys(NOMBRE_ROL) as Rol[];
const CON_FACULTAD: readonly Rol[] = ["DECANO", "MESA_PARTES", "PERSONAL_ADMINISTRATIVO", "COMISION_DICTAMINADORA"];
const CON_ESCUELA: readonly Rol[] = ["DIRECTOR_ESCUELA", "ESTUDIANTE"];
const DOCENTES: readonly Rol[] = ["ASESOR", "JURADO"];

const esquema = z.object({
  rol: z.string().min(1, "Elija un rol."),
  facultad_id: z.string(),
  escuela_id: z.string(),
  codigo_estudiante: z.string().trim(),
});
type Datos = z.infer<typeof esquema>;
const CAMPOS = ["rol", "facultad_id", "escuela_id", "codigo_estudiante"] as const;

function Revocacion({ asignacion, alTerminar }: { asignacion: AsignacionRol; alTerminar: (mensaje: string) => void }) {
  const revocar = useRevocarRol();
  const [confirmando, setConfirmando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirmar() {
    setError(null);
    try {
      await revocar.mutateAsync(asignacion.id ?? "");
      alTerminar(`Se revocó el rol ${describirAsignacion(asignacion)}.`);
    } catch (problema) {
      setError(problema instanceof Error ? problema.message : "No se pudo revocar el rol.");
      setConfirmando(false);
    }
  }

  if (!confirmando) {
    return (
      <>
        {error && <Alerta>{error}</Alerta>}
        <button type="button" className="secundario" onClick={() => setConfirmando(true)}>
          Revocar
        </button>
      </>
    );
  }
  return (
    <div className="acciones" role="group" aria-label={`Confirmar revocación de ${describirAsignacion(asignacion)}`}>
      <span>¿Revocar este rol? La asignación se conserva como revocada.</span>
      <button type="button" className="peligro" disabled={revocar.isPending} onClick={() => void confirmar()}>
        Sí, revocar
      </button>
      <button type="button" className="secundario" onClick={() => setConfirmando(false)}>
        Cancelar
      </button>
    </div>
  );
}

export function GestionRoles({ usuario }: { usuario: UsuarioAdmin }) {
  const { sesion } = useSesion();
  const asignar = useAsignarRol(usuario.id ?? "");
  const facultades = useCatalogo<Facultad>("facultades");
  const escuelas = useCatalogo<Escuela>("escuelas");
  const [error, setError] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const formulario = useForm<Datos>({
    resolver: resolverZod(esquema),
    defaultValues: { rol: "", facultad_id: "", escuela_id: "", codigo_estudiante: "" },
  });
  const rol = useWatch({ control: formulario.control, name: "rol" }) as Rol | "";
  const { errors, isSubmitting } = formulario.formState;

  const pideFacultad = rol !== "" && (CON_FACULTAD.includes(rol) || (DOCENTES.includes(rol) && !usuario.ficha_docente));
  const pideEscuela = rol !== "" && CON_ESCUELA.includes(rol);
  const pideCodigo = rol === "ESTUDIANTE" && !usuario.ficha_estudiante;
  const asignaciones = usuario.asignaciones ?? [];
  const esPropio = usuario.id === sesion?.usuario?.id;

  const enviar = formulario.handleSubmit(async (datos) => {
    setError(null);
    setAviso(null);
    const cuerpo: AsignacionNueva = { rol: datos.rol as Rol };
    if (pideFacultad) cuerpo.facultad_id = datos.facultad_id ? Number(datos.facultad_id) : null;
    if (pideEscuela) cuerpo.escuela_id = datos.escuela_id ? Number(datos.escuela_id) : null;
    if (pideCodigo) cuerpo.codigo_estudiante = datos.codigo_estudiante || null;
    try {
      const asignacion = await asignar.mutateAsync(cuerpo);
      formulario.reset();
      setAviso(`Se asignó el rol ${describirAsignacion(asignacion)}.`);
    } catch (problema) {
      setError(aplicarErroresServidor(problema, CAMPOS, formulario.setError));
    }
  });

  return (
    <section id="gestion-roles" className="panel-lateral" aria-labelledby="titulo-roles">
      <h2 id="titulo-roles">Roles de {nombreCompleto(usuario)}</h2>
      {aviso && <Aviso>{aviso}</Aviso>}

      {(usuario.ficha_estudiante || usuario.ficha_docente) && (
        <>
          <h3>Fichas</h3>
          <ul>
            {usuario.ficha_estudiante && (
              <li>
                Estudiante: código {usuario.ficha_estudiante.codigo}, {usuario.ficha_estudiante.escuela_nombre}{" "}
                <span className="etiqueta etiqueta--pendiente">Registrada a mano · no verificada</span>
              </li>
            )}
            {usuario.ficha_docente && (
              <li>
                Docente: {usuario.ficha_docente.facultad_nombre}{" "}
                <span className="etiqueta etiqueta--pendiente">Registrada a mano · no verificada</span>
              </li>
            )}
          </ul>
        </>
      )}

      <h3>Asignaciones</h3>
      {asignaciones.length === 0 ? (
        <p>Este usuario aún no tiene roles; no podrá trabajar hasta tener uno.</p>
      ) : (
        <ul className="lista-roles">
          {asignaciones.map((asignacion) => (
            <li key={asignacion.id}>
              <span className={asignacion.vigente ? "" : "etiqueta--revocada"}>
                {describirAsignacion(asignacion)}
                {!asignacion.vigente && " (revocada)"}
                {esPropio && asignacion.rol === "ADMINISTRADOR" && asignacion.vigente && " (su propio rol)"}
              </span>
              {asignacion.vigente && <Revocacion asignacion={asignacion} alTerminar={setAviso} />}
            </li>
          ))}
        </ul>
      )}

      <h3>Asignar un rol</h3>
      {error && <Alerta>{error}</Alerta>}
      <form onSubmit={enviar} noValidate>
        <div className="rejilla-campos">
          <CampoSeleccion etiqueta="Rol" registro={formulario.register("rol")} error={errors.rol?.message}>
            <option value="">Elija un rol</option>
            {ROLES.map((valor) => (
              <option key={valor} value={valor}>
                {NOMBRE_ROL[valor]}
              </option>
            ))}
          </CampoSeleccion>
          {pideFacultad && (
            <CampoSeleccion
              etiqueta={DOCENTES.includes(rol as Rol) ? "Facultad del docente" : "Facultad"}
              registro={formulario.register("facultad_id")}
              error={errors.facultad_id?.message}
              ayuda={DOCENTES.includes(rol as Rol) ? "Se registra en la ficha del docente, sin verificar." : undefined}
            >
              <option value="">Elija una facultad</option>
              {(facultades.data ?? [])
                .filter((f) => f.activa)
                .map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.nombre}
                  </option>
                ))}
            </CampoSeleccion>
          )}
          {pideEscuela && (
            <CampoSeleccion etiqueta="Escuela profesional" registro={formulario.register("escuela_id")} error={errors.escuela_id?.message}>
              <option value="">Elija una escuela</option>
              {(escuelas.data ?? [])
                .filter((e) => e.activa)
                .map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.nombre}
                  </option>
                ))}
            </CampoSeleccion>
          )}
          {pideCodigo && (
            <CampoTexto
              etiqueta="Código de estudiante"
              ayuda="Se registra a mano y queda sin verificar con el registro académico."
              registro={formulario.register("codigo_estudiante")}
              error={errors.codigo_estudiante?.message}
            />
          )}
        </div>
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Asignando…" : "Asignar rol"}
        </button>
      </form>
    </section>
  );
}
