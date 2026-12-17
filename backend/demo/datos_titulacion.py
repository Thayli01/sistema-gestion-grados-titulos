"""Datos de demostración de titulación por tesis (T109; Principio X). Todo es ficticio.

- Requisitos que la especificación nombra (titulacion.dominio.requisitos); el resto del Art. 15 y
  del Art. 73 queda pendiente de transcripción.
- Plazos: levantamiento del proyecto 07 d.h. (Art. 19); dictamen del jurado sobre el proyecto 15
  d.h. registrado **sin evento de inicio** (aspecto 3); remisión de la tesis al jurado 05 d.h. y
  dictamen 15 d.h. (Art. 25–26); 30 d.h. para sustentar (Art. 28); 15 d.h. para subsanar las
  observaciones de la sustentación (Art. 44); Comisión del título 05 d.h. (Art. 74).
- Cuentas: dos tesistas con grado de bachiller (Escuela de Sistemas, que admite tesis grupal), un
  egresado sin grado, y docentes cuya condición, categoría y antigüedad viven en el servicio
  simulado de personal docente.
"""

from demo.fabricas import CatalogoDemo, apellidos
from modulos.catalogos.infraestructura.modelos import ParametroPlazo, TipoRequisito, UnidadPlazo
from modulos.identidad.infraestructura.modelos import (
    AsignacionRol,
    Docente,
    Estudiante,
    Rol,
    Usuario,
)
from modulos.titulacion.dominio.procedimiento import PROCEDIMIENTO
from modulos.titulacion.dominio.requisitos import REQUISITOS

PLAZOS = (
    ("PROY_LEVANTAMIENTO", "Levantamiento de observaciones del proyecto", "Art. 19", 7),
    ("PROY_JURADO_DICTAMEN", "Dictamen del jurado sobre el proyecto (evento de inicio "
     "pendiente)", "Art. 18", 15),
    ("TESIS_REMISION", "Remisión de la tesis al jurado desde su recepción", "Art. 25", 5),
    ("TESIS_DICTAMEN", "Dictamen del jurado sobre la tesis", "Art. 26", 15),
    ("TESIS_SUSTENTAR", "Plazo para sustentar desde la aprobación de la tesis", "Art. 28", 30),
    ("SUST_SUBSANACION", "Subsanación de observaciones de la sustentación", "Art. 44", 15),
    ("TIT_COMISION", "Dictamen de la Comisión sobre el expediente de título", "Art. 74", 5),
)

# (DNI, nombre, código, rol o roles). Los docentes 90000006 (asesor) y 90000007 (jurado) son
# cuentas de fabricas.py; aquí el asesor recibe también el rol JURADO, porque integra el jurado.
TESISTAS = (
    ("90000020", "Tania", "DEMO-0020"),
    ("90000021", "Tomás", "DEMO-0021"),
    ("90000025", "Elena", "DEMO-0022"),  # sin grado de bachiller en el registro académico
    # Tesista DEMO independiente, con grado de bachiller y sin expedientes previos: para recorrer
    # la titulación completa desde el registro del proyecto sin tocar los demás expedientes.
    ("90000026", "Diana", "DEMO-0026"),
)
DOCENTES = (
    ("90000022", "Jorge", (Rol.JURADO,)),
    ("90000023", "Carmen", (Rol.ASESOR, Rol.JURADO)),  # contratado con 1 año: sin perfil
)


def crear_requisitos_titulacion() -> int:
    creados = 0
    for r in REQUISITOS:
        _, nuevo = TipoRequisito.objects.update_or_create(
            procedimiento=PROCEDIMIENTO, codigo=r.codigo, escuela=None,
            defaults={"subproceso": r.subproceso, "descripcion": r.descripcion,
                      "articulo": r.articulo, "tipo_dato": r.tipo_dato, "obligatorio": True,
                      "vigente": True},
        )
        creados += int(nuevo)
    return creados


def crear_plazos_titulacion() -> int:
    creados = 0
    for codigo, descripcion, articulo, dias in PLAZOS:
        _, nuevo = ParametroPlazo.objects.update_or_create(
            codigo=codigo, escuela=None,
            defaults={"descripcion": descripcion, "articulo": articulo, "cantidad": dias,
                      "unidad": UnidadPlazo.DIAS_HABILES},
        )
        creados += int(nuevo)
    return creados


def _usuario(dni: str, nombre: str, correo: str, clave: str) -> tuple[Usuario, bool]:
    usuario = Usuario.objects.filter(dni=dni).first()
    if usuario is not None:
        usuario.set_password(clave)
        usuario.save(update_fields=["password"])
        return usuario, False
    return Usuario.objects.create_user(
        dni=dni, password=clave, correo=correo, nombres=nombre, **apellidos(dni)
    ), True


def crear_cuentas_titulacion(catalogo: CatalogoDemo, clave: str) -> int:
    creadas = 0
    for dni, nombre, codigo in TESISTAS:
        usuario, nueva = _usuario(dni, nombre, f"tesista.{dni[-2:]}@demo.test", clave)
        creadas += int(nueva)
        AsignacionRol.objects.get_or_create(
            usuario=usuario, rol=Rol.ESTUDIANTE, escuela=catalogo.escuela_grupal, vigente=True
        )
        Estudiante.objects.get_or_create(
            usuario=usuario, defaults={"codigo": codigo, "escuela": catalogo.escuela_grupal}
        )
    for dni, nombre, roles in DOCENTES:
        usuario, nueva = _usuario(dni, nombre, f"docente.{dni[-2:]}@demo.test", clave)
        creadas += int(nueva)
        for rol in roles:
            AsignacionRol.objects.get_or_create(usuario=usuario, rol=rol, vigente=True)
        Docente.objects.get_or_create(usuario=usuario, defaults={"facultad": catalogo.facultad})
    asesor = Usuario.objects.get(dni="90000006")
    AsignacionRol.objects.get_or_create(usuario=asesor, rol=Rol.JURADO, vigente=True)
    return creadas
