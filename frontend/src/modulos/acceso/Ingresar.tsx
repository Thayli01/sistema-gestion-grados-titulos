// Inicio de sesión (T054): DNI o correo y clave. Primera fase de la modernización visual: solo
// cambia la presentación; la autenticación (sesión del servidor, CSRF, roles) sigue igual.

import { useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, useLocation } from "react-router";
import { z } from "zod";

import { useSesion } from "../../app/sesion";
import { Icono } from "../../compartido/Icono";
import { Alerta, CampoTexto } from "../../compartido/formulario/Campos";
import { aplicarErroresServidor } from "../../compartido/formulario/erroresServidor";
import { resolverZod } from "../../compartido/formulario/resolverZod";
import { IlustracionGraduacion } from "./IlustracionGraduacion";

const esquema = z.object({
  usuario: z.string().trim().min(1, "Escriba su DNI o su correo."),
  clave: z.string().min(1, "Escriba su clave."),
});
type Datos = z.infer<typeof esquema>;

export function Ingresar() {
  const { sesion, iniciar } = useSesion();
  const ubicacion = useLocation();
  // Al iniciar sesión vuelve a la página que se pidió, si había una.
  const destino = (ubicacion.state as { desde?: string } | null)?.desde ?? "/";
  const [error, setError] = useState<string | null>(null);
  const [claveVisible, setClaveVisible] = useState(false);
  const formulario = useForm<Datos>({ resolver: resolverZod(esquema), defaultValues: { usuario: "", clave: "" } });
  const { errors, isSubmitting } = formulario.formState;

  if (sesion) {
    return <Navigate to={destino} replace />;
  }

  const enviar = formulario.handleSubmit(async (datos) => {
    setError(null);
    try {
      await iniciar(datos.usuario, datos.clave);
    } catch (problema) {
      formulario.setValue("clave", "");
      setClaveVisible(false);
      setError(aplicarErroresServidor(problema, ["usuario", "clave"], formulario.setError));
    }
  });

  return (
    <main id="contenido" className="ingreso">
      <section className="ingreso__portada" aria-label="Universidad Nacional de San Cristóbal de Huamanga">
        <div className="ingreso__institucion">
          <span className="marca__sello ingreso__sello" aria-hidden="true">
            UNSCH
          </span>
          <p>
            Universidad Nacional de
            <br />
            San Cristóbal de Huamanga
          </p>
        </div>
        <IlustracionGraduacion className="ingreso__ilustracion" />
        <div className="ingreso__lema">
          <h1>Sistema de Gestión de Grados y Títulos</h1>
          <p>Registre y siga sus trámites de grado académico y título profesional.</p>
        </div>
      </section>

      <section className="ingreso__panel">
        <div className="ingreso__tarjeta">
          <span className="ingreso__distintivo" aria-hidden="true">
            <Icono nombre="birrete" />
          </span>
          <h2>Iniciar sesión</h2>
          <p className="ingreso__indicacion">Ingrese con su DNI o su correo electrónico.</p>
          {error && <Alerta>{error}</Alerta>}
          <form onSubmit={enviar} noValidate>
            <CampoTexto
              etiqueta="DNI o correo"
              autoComplete="username"
              inicio={<Icono nombre="persona" />}
              registro={formulario.register("usuario")}
              error={errors.usuario?.message}
            />
            <CampoTexto
              etiqueta="Clave"
              type={claveVisible ? "text" : "password"}
              autoComplete="current-password"
              inicio={<Icono nombre="candado" />}
              final={
                <button
                  type="button"
                  className="campo__accion"
                  aria-label="Mostrar clave"
                  aria-pressed={claveVisible}
                  onClick={() => setClaveVisible((visible) => !visible)}
                >
                  <Icono nombre={claveVisible ? "ojoOculto" : "ojo"} />
                </button>
              }
              registro={formulario.register("clave")}
              error={errors.clave?.message}
            />
            <button type="submit" className="ingreso__enviar" disabled={isSubmitting}>
              {isSubmitting ? "Ingresando…" : "Ingresar"}
            </button>
          </form>
          <p className="ingreso__nota">
            El acceso es solo para usuarios registrados por la universidad. Si no puede ingresar, comuníquese con el
            administrador del sistema.
          </p>
        </div>
      </section>
    </main>
  );
}
