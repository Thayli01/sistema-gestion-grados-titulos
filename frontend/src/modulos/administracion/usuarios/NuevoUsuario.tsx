// Alta de usuario (T081, T082): el administrador escribe la clave inicial. La API la valida y
// solo guarda su hash; nunca la devuelve (decisión del 2026-12-13).

import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { EncabezadoPagina } from "../../../compartido/EncabezadoPagina";
import { Alerta, CampoTexto } from "../../../compartido/formulario/Campos";
import { Icono } from "../../../compartido/Icono";
import { aplicarErroresServidor } from "../../../compartido/formulario/erroresServidor";
import { resolverZod } from "../../../compartido/formulario/resolverZod";
import { useCrearUsuario } from "./consultas";

const esquema = z
  .object({
    dni: z.string().trim().regex(/^[0-9]{8}$/, "El DNI debe tener 8 dígitos."),
    nombres: z.string().trim().min(1, "Escriba los nombres."),
    apellido_paterno: z.string().trim().min(1, "Escriba el apellido paterno."),
    apellido_materno: z.string().trim().min(1, "Escriba el apellido materno."),
    correo: z.string().trim().email("Escriba un correo válido."),
    clave: z.string().min(8, "La clave debe tener al menos 8 caracteres."),
    confirmacion: z.string(),
  })
  .refine((datos) => datos.clave === datos.confirmacion, {
    path: ["confirmacion"],
    message: "Las claves no coinciden.",
  });
type Datos = z.infer<typeof esquema>;
const CAMPOS = ["dni", "nombres", "apellido_paterno", "apellido_materno", "correo", "clave"] as const;

export function NuevoUsuario() {
  const crear = useCrearUsuario();
  const navegar = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const formulario = useForm<Datos>({
    resolver: resolverZod(esquema),
    defaultValues: { dni: "", nombres: "", apellido_paterno: "", apellido_materno: "", correo: "", clave: "", confirmacion: "" },
  });
  const { errors, isSubmitting } = formulario.formState;

  const enviar = formulario.handleSubmit(async (valores) => {
    const { dni, nombres, apellido_paterno, apellido_materno, correo, clave } = valores;
    const datos = { dni, nombres, apellido_paterno, apellido_materno, correo, clave };
    setError(null);
    try {
      const usuario = await crear.mutateAsync(datos);
      await navegar(`/administracion/usuarios?seleccion=${usuario.id ?? ""}&buscar=${datos.dni}`, {
        state: { aviso: "Usuario creado. Ahora asígnele sus roles." },
      });
    } catch (problema) {
      formulario.resetField("clave");
      formulario.resetField("confirmacion");
      setError(aplicarErroresServidor(problema, CAMPOS, formulario.setError));
    }
  });

  return (
    <>
      <Link className="volver" to="/administracion/usuarios">
        <Icono nombre="flecha" />
        Volver a usuarios
      </Link>
      <EncabezadoPagina titulo="Nuevo usuario" descripcion="La cuenta se crea sin roles; asígnelos después desde la lista de usuarios." />
      {error && <Alerta>{error}</Alerta>}
      <form onSubmit={enviar} noValidate className="tarjeta">
        <div className="rejilla-campos">
          <CampoTexto etiqueta="DNI" inputMode="numeric" maxLength={8} registro={formulario.register("dni")} error={errors.dni?.message} />
          <CampoTexto etiqueta="Correo" type="email" registro={formulario.register("correo")} error={errors.correo?.message} />
          <CampoTexto etiqueta="Nombres" registro={formulario.register("nombres")} error={errors.nombres?.message} />
          <CampoTexto etiqueta="Apellido paterno" registro={formulario.register("apellido_paterno")} error={errors.apellido_paterno?.message} />
          <CampoTexto etiqueta="Apellido materno" registro={formulario.register("apellido_materno")} error={errors.apellido_materno?.message} />
        </div>
        <div className="rejilla-campos">
          <CampoTexto
            etiqueta="Clave inicial"
            type="password"
            autoComplete="new-password"
            ayuda="Al menos 8 caracteres; no puede parecerse al DNI, nombres o correo ni ser solo números."
            registro={formulario.register("clave")}
            error={errors.clave?.message}
          />
          <CampoTexto
            etiqueta="Repita la clave inicial"
            type="password"
            autoComplete="new-password"
            registro={formulario.register("confirmacion")}
            error={errors.confirmacion?.message}
          />
        </div>
        <div className="acciones">
          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Guardando…" : "Crear usuario"}
          </button>
          <Link className="boton secundario" to="/administracion/usuarios">
            Cancelar
          </Link>
        </div>
      </form>
    </>
  );
}
