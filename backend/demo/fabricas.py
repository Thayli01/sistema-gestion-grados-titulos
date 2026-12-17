"""Fábricas de datos ficticios de demostración (T052; Principio X).

Todo es inventado: DNI que empiezan por 9000, correos del dominio reservado `.test` y nombres
sin relación con personas reales. No se lee ningún archivo externo. Cada fábrica es idempotente:
busca por su clave natural (código, DNI o fecha) y solo crea lo que falta.

Las fichas de estudiante y docente se registran como en la administración: a mano, sin
verificar con el registro académico ni con el servicio de personal docente.
"""

import datetime
from dataclasses import dataclass

from modulos.catalogos.infraestructura.modelos import (
    AlcanceDiaNoLaborable,
    DiaNoLaborable,
    EscuelaProfesional,
    Facultad,
)
from modulos.identidad.infraestructura.modelos import (
    AsignacionRol,
    Docente,
    Estudiante,
    Rol,
    Usuario,
)

DOMINIO = "demo.test"


@dataclass(frozen=True)
class CuentaDemo:
    dni: str
    usuario: str  # parte local del correo
    nombres: str
    roles: tuple[Rol, ...]


# Una cuenta por rol; la de Mesa de Partes también es Personal administrativo (FR-026b).
CUENTAS = (
    CuentaDemo("90000001", "administrador", "Adela", (Rol.ADMINISTRADOR,)),
    CuentaDemo("90000002", "estudiante", "Esteban", (Rol.ESTUDIANTE,)),
    CuentaDemo("90000003", "director", "Diana", (Rol.DIRECTOR_ESCUELA,)),
    CuentaDemo("90000004", "comision", "Carlos", (Rol.COMISION_DICTAMINADORA,)),
    CuentaDemo("90000005", "decano", "Delia", (Rol.DECANO,)),
    CuentaDemo("90000006", "asesor", "Arturo", (Rol.ASESOR,)),
    CuentaDemo("90000007", "jurado", "Julia", (Rol.JURADO,)),
    CuentaDemo(
        "90000008", "mesa.personal", "Marta", (Rol.MESA_PARTES, Rol.PERSONAL_ADMINISTRATIVO)
    ),
    CuentaDemo("90000009", "unidad.cgt", "Ulises", (Rol.UNIDAD_CGT,)),
)

# Apellidos ficticios de todas las cuentas de demostración (estas, las de bachiller y las de
# titulación), por DNI. Son combinaciones comunes inventadas, sin relación con personas reales.
APELLIDOS = {
    "90000001": ("Quispe", "Huamán"),
    "90000002": ("Rojas", "Cárdenas"),
    "90000003": ("Mendoza", "Palomino"),
    "90000004": ("Gutiérrez", "Ayala"),
    "90000005": ("Flores", "Bendezú"),
    "90000006": ("Vargas", "Contreras"),
    "90000007": ("Salazar", "Pariona"),
    "90000008": ("Torres", "Medina"),
    "90000009": ("Navarro", "Prado"),
    "90000010": ("Castillo", "Huamaní"),
    "90000011": ("Ramos", "Ccahuana"),
    "90000012": ("Paredes", "Llamocca"),
    "90000013": ("Huamán", "Soto"),
    "90000014": ("Ortiz", "Janampa"),
    "90000015": ("Chávez", "Gamboa"),
    "90000016": ("Aguilar", "Tineo"),
    "90000020": ("Morales", "Cisneros"),
    "90000021": ("Romero", "Galindo"),
    "90000022": ("Espinoza", "Bautista"),
    "90000023": ("León", "Valdivia"),
    "90000025": ("Silva", "Arango"),
    "90000026": ("Valer", "Huaytalla"),
}


def apellidos(dni: str) -> dict[str, str]:
    """Apellidos de la cuenta de demostración con ese DNI, listos para `create_user`."""
    paterno, materno = APELLIDOS[dni]
    return {"apellido_paterno": paterno, "apellido_materno": materno}


CODIGO_ESTUDIANTE = "DEMO-0001"

DESCRIPCION_DIA = "Día no laborable institucional"
DIAS_NO_LABORABLES = (
    (datetime.date(2027, 3, 15), DESCRIPCION_DIA),
    (datetime.date(2027, 5, 20), DESCRIPCION_DIA),
)

NOMBRE_FACULTAD = "Facultad de Ingeniería"
NOMBRE_ESCUELA_SISTEMAS = "Escuela Profesional de Ingeniería de Sistemas"
NOMBRE_ESCUELA_CIVIL = "Escuela Profesional de Ingeniería Civil"


@dataclass(frozen=True)
class CatalogoDemo:
    facultad: Facultad
    escuela_grupal: EscuelaProfesional
    escuela_individual: EscuelaProfesional


def crear_catalogo() -> CatalogoDemo:
    facultad, _ = Facultad.objects.get_or_create(
        codigo="DEMO-FI", defaults={"nombre": NOMBRE_FACULTAD}
    )
    grupal, _ = EscuelaProfesional.objects.get_or_create(
        codigo="DEMO-SIS",
        defaults={
            "facultad": facultad,
            "nombre": NOMBRE_ESCUELA_SISTEMAS,
            "permite_tesis_grupal": True,
        },
    )
    individual, _ = EscuelaProfesional.objects.get_or_create(
        codigo="DEMO-CIV",
        defaults={
            "facultad": facultad,
            "nombre": NOMBRE_ESCUELA_CIVIL,
            "permite_tesis_grupal": False,
        },
    )
    return CatalogoDemo(facultad, grupal, individual)


def crear_dias_no_laborables() -> int:
    creados = 0
    for fecha, descripcion in DIAS_NO_LABORABLES:
        _, nuevo = DiaNoLaborable.objects.get_or_create(
            fecha=fecha,
            defaults={"descripcion": descripcion, "alcance": AlcanceDiaNoLaborable.INSTITUCIONAL},
        )
        creados += int(nuevo)
    return creados


def _ambito(rol: Rol, catalogo: CatalogoDemo) -> dict[str, object]:
    if rol in (
        Rol.DECANO,
        Rol.MESA_PARTES,
        Rol.PERSONAL_ADMINISTRATIVO,
        Rol.COMISION_DICTAMINADORA,
    ):
        return {"facultad": catalogo.facultad}
    if rol in (Rol.DIRECTOR_ESCUELA, Rol.ESTUDIANTE):
        return {"escuela": catalogo.escuela_grupal}
    return {}


def crear_cuentas(catalogo: CatalogoDemo, clave: str) -> int:
    """Crea las cuentas que falten y fija la clave de demostración en todas."""
    creadas = 0
    for cuenta in CUENTAS:
        usuario = Usuario.objects.filter(dni=cuenta.dni).first()
        if usuario is None:
            usuario = Usuario.objects.create_user(
                dni=cuenta.dni,
                password=clave,
                correo=f"{cuenta.usuario}@{DOMINIO}",
                nombres=cuenta.nombres,
                **apellidos(cuenta.dni),
            )
            creadas += 1
        else:
            usuario.set_password(clave)
            usuario.save(update_fields=["password"])
        for rol in cuenta.roles:
            AsignacionRol.objects.get_or_create(
                usuario=usuario, rol=rol, vigente=True, **_ambito(rol, catalogo)
            )
            if rol is Rol.ESTUDIANTE:
                Estudiante.objects.get_or_create(
                    usuario=usuario,
                    defaults={"codigo": CODIGO_ESTUDIANTE, "escuela": catalogo.escuela_grupal},
                )
            if rol in (Rol.ASESOR, Rol.JURADO):
                Docente.objects.get_or_create(
                    usuario=usuario, defaults={"facultad": catalogo.facultad}
                )
    return creadas


# Textos de cargas anteriores que decían «Demo» o «(demostración)». Solo se reemplazan si la fila
# conserva exactamente el texto anterior: no toca lo que un administrador haya editado ni datos
# ajenos a la demostración (las claves son DNI 9000…, códigos DEMO-… y fechas de la demostración).
APELLIDOS_ANTERIORES = ("Demo", "Ficticia")
NOMBRES_ANTERIORES = {
    "DEMO-FI": "Facultad de Ingeniería (demostración)",
    "DEMO-SIS": "Escuela de Sistemas (demostración)",
    "DEMO-CIV": "Escuela de Civil (demostración)",
}
DESCRIPCION_DIA_ANTERIOR = "Día no laborable de demostración"


def actualizar_textos_anteriores() -> int:
    """Pone los nombres y descripciones actuales en los datos de cargas anteriores. Idempotente.

    Guarda fila por fila (`save`) para que la caché de catálogos se invalide con sus señales.
    No cambia claves, relaciones, estados ni fechas: solo apellidos, nombres y descripciones.
    """
    cambiados = 0
    paterno_anterior, materno_anterior = APELLIDOS_ANTERIORES
    for dni, (paterno, materno) in APELLIDOS.items():
        usuario = Usuario.objects.filter(
            dni=dni, apellido_paterno=paterno_anterior, apellido_materno=materno_anterior
        ).first()
        if usuario is not None:
            usuario.apellido_paterno, usuario.apellido_materno = paterno, materno
            usuario.save(update_fields=["apellido_paterno", "apellido_materno"])
            cambiados += 1
    nuevos = {
        "DEMO-FI": NOMBRE_FACULTAD,
        "DEMO-SIS": NOMBRE_ESCUELA_SISTEMAS,
        "DEMO-CIV": NOMBRE_ESCUELA_CIVIL,
    }
    for codigo, anterior in NOMBRES_ANTERIORES.items():
        modelo = Facultad if codigo == "DEMO-FI" else EscuelaProfesional
        fila = modelo.objects.filter(codigo=codigo, nombre=anterior).first()
        if fila is not None:
            fila.nombre = nuevos[codigo]
            fila.save(update_fields=["nombre"])
            cambiados += 1
    for fecha, descripcion in DIAS_NO_LABORABLES:
        dia = DiaNoLaborable.objects.filter(
            fecha=fecha, descripcion=DESCRIPCION_DIA_ANTERIOR
        ).first()
        if dia is not None:
            dia.descripcion = descripcion
            dia.save(update_fields=["descripcion"])
            cambiados += 1
    return cambiados
