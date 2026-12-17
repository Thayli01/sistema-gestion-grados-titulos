// Panel principal por rol activo: saludo, cifras reales de la API según las acciones del rol
// (expedientes del estudiante, bandeja y vencidos de los responsables, pendientes de recepción
// de Mesa de Partes, usuarios del administrador), accesos rápidos a las secciones del menú que
// el rol puede abrir y lo que puede hacer con este rol.

import { useQueries, useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { api, type ExpedienteResumen } from "../../api/cliente";
import { opcionesDelRol } from "../../app/menu";
import { perfilDe, rutaPendiente } from "../../app/perfiles";
import { useSesion } from "../../app/sesion";
import { EncabezadoPagina } from "../../compartido/EncabezadoPagina";
import { describirAsignacion, NOMBRE_ACCION } from "../../compartido/etiquetas";
import { Icono } from "../../compartido/Icono";

interface Pagina {
  total?: number;
  resultados?: ExpedienteResumen[];
}

function Cifra({ nombre, valor, cargando, error, ruta }: {
  nombre: string;
  valor: number | undefined;
  cargando: boolean;
  error: boolean;
  ruta: string;
}) {
  return (
    <li>
      <Link className="cifra cifra--enlace" to={ruta}>
        <span className="cifra__valor">{cargando ? "…" : error ? "—" : (valor ?? 0)}</span>
        <span className="cifra__nombre">{nombre}</span>
        {error && <span className="visualmente-oculto"> (no disponible en este momento)</span>}
      </Link>
    </li>
  );
}

export function Panel() {
  const { sesion, puede } = useSesion();
  const rolId = sesion?.rol_activo?.id;
  const esEstudiante = puede("CREAR_EXPEDIENTE");
  const verExpedientes = puede("CONSULTAR_EXPEDIENTE");
  const verRecepcion = puede("REGISTRAR_RECEPCION_FISICA");
  const verUsuarios = puede("ADMINISTRAR_USUARIOS");

  const bandeja = useQuery({
    queryKey: ["panel", rolId, "bandeja"],
    queryFn: () => api.get<Pagina>("/expedientes"),
    enabled: verExpedientes,
  });
  const vencidos = useQuery({
    queryKey: ["panel", rolId, "vencidos"],
    queryFn: () => api.get<Pagina>("/expedientes", { vencidos: true }),
    enabled: verExpedientes && !esEstudiante,
  });
  const pendientes = useQuery({
    queryKey: ["panel", rolId, "pendientes"],
    queryFn: () => api.get<ExpedienteResumen[]>("/mesa-partes/pendientes"),
    enabled: verRecepcion,
  });
  // Pendientes de las etapas del rol: una consulta por estado; el backend aplica el ámbito.
  const perfil = perfilDe(sesion?.rol_activo?.rol);
  const listaPendientes = verExpedientes ? (perfil?.pendientes ?? []) : [];
  const pendientesEtapa = useQueries({
    queries: listaPendientes.map((p) => ({
      queryKey: ["panel", rolId, "pendiente", p.clave],
      queryFn: () => api.get<Pagina>("/expedientes", { estado: p.estado, ...(p.procedimiento ? { procedimiento: p.procedimiento } : {}) }),
    })),
  });
  const usuarios = useQuery({
    queryKey: ["panel", rolId, "usuarios"],
    queryFn: () => api.get<Pagina>("/admin/usuarios"),
    enabled: verUsuarios,
  });

  const enCurso = (bandeja.data?.resultados ?? []).filter((e) => !e.cerrado_en).length;
  const accesos = opcionesDelRol(puede, sesion?.rol_activo?.rol).filter((o) => o.ruta !== "/");
  const nombre = sesion?.usuario?.nombre_completo ?? "";

  return (
    <>
      <EncabezadoPagina titulo="Panel principal" descripcion={`Bienvenido(a), ${nombre}. Trabaja como ${describirAsignacion(sesion?.rol_activo)}.`} />

      {perfil && (
        <section aria-labelledby="perfil-rol" className="seccion">
          <h2 id="perfil-rol">{perfil.titulo}</h2>
          <p>{perfil.descripcion}</p>
          {perfil.aviso && <p className="campo__ayuda" role="note"><strong>Nota:</strong> {perfil.aviso}</p>}
        </section>
      )}

      {listaPendientes.length > 0 && (
        <section aria-labelledby="pendientes-etapa" className="seccion">
          <h2 id="pendientes-etapa">Pendientes de su etapa</h2>
          <ul className="resumen-cifras">
            {listaPendientes.map((p, i) => {
              const consulta = pendientesEtapa[i];
              return (
                <Cifra key={p.clave} nombre={p.nombre} valor={consulta?.data?.total} cargando={consulta?.isPending ?? true} error={consulta?.isError ?? false} ruta={rutaPendiente(p)} />
              );
            })}
          </ul>
        </section>
      )}

      {(verExpedientes || verRecepcion || verUsuarios) && (
        <section aria-labelledby="resumen">
          <h2 id="resumen">Resumen</h2>
          <ul className="resumen-cifras">
            {esEstudiante && (
              <>
                <Cifra nombre="Mis expedientes" valor={bandeja.data?.total} cargando={bandeja.isPending} error={bandeja.isError} ruta="/mis-tramites" />
                <Cifra nombre="En curso" valor={enCurso} cargando={bandeja.isPending} error={bandeja.isError} ruta="/mis-tramites" />
              </>
            )}
            {verExpedientes && !esEstudiante && (
              <>
                <Cifra nombre="Expedientes en su bandeja" valor={bandeja.data?.total} cargando={bandeja.isPending} error={bandeja.isError} ruta="/bandeja" />
                <Cifra nombre="Con etapa vencida" valor={vencidos.data?.total} cargando={vencidos.isPending} error={vencidos.isError} ruta="/bandeja?vencidos=1" />
              </>
            )}
            {verRecepcion && (
              <Cifra nombre="Pendientes de recepción física" valor={pendientes.data?.length} cargando={pendientes.isPending} error={pendientes.isError} ruta="/mesa-partes" />
            )}
            {verUsuarios && (
              <Cifra nombre="Usuarios registrados" valor={usuarios.data?.total} cargando={usuarios.isPending} error={usuarios.isError} ruta="/administracion/usuarios" />
            )}
          </ul>
          {verExpedientes && !esEstudiante && <p className="campo__ayuda">Una etapa vencida no cambia el estado del expediente.</p>}
        </section>
      )}

      {accesos.length > 0 && (
        <section aria-labelledby="accesos" className="seccion">
          <h2 id="accesos">Accesos</h2>
          <ul className="accesos">
            {accesos.map((opcion) => (
              <li key={opcion.ruta}>
                <Link className="tarjeta acceso-rapido" to={opcion.ruta}>
                  <span className="acceso-rapido__icono">
                    <Icono nombre={opcion.icono} />
                  </span>
                  {opcion.texto}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="permisos" className="seccion">
        <h2 id="permisos">Lo que puede hacer con este rol</h2>
        <ul className="permisos">
          {(sesion?.acciones ?? []).map((accion) => (
            <li key={accion} className="etiqueta estado--tramite">
              {NOMBRE_ACCION[accion]}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
