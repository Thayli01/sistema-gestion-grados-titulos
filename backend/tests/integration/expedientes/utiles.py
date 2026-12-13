"""Ayudas de las pruebas de integración del núcleo de expedientes."""

import io
from datetime import datetime
from typing import Any
from uuid import UUID

from rest_framework.test import APIClient

from modulos.expedientes.aplicacion.casos_uso import CasoExpediente
from modulos.expedientes.aplicacion.puertos import Actor
from modulos.expedientes.infraestructura import composicion
from modulos.identidad.infraestructura.modelos import Usuario
from modulos.identidad.infraestructura.sesion import RepositorioAsignacionesOrm

CLAVE = "Clave-de-prueba-123"
PDF = b"%PDF-1.4\n% documento ficticio de prueba\n"


def pdf(nombre: str = "documento.pdf") -> io.BytesIO:
    archivo = io.BytesIO(PDF)
    archivo.name = nombre
    return archivo


def actor(usuario: Usuario) -> Actor:
    asignaciones = RepositorioAsignacionesOrm().vigentes_de(usuario.pk)
    assert len(asignaciones) == 1
    return Actor(usuario.pk, asignaciones[0])


def caso[C: CasoExpediente](clase: type[C]) -> C:
    return composicion.caso(clase)


def cliente_de(usuario: Usuario) -> APIClient:
    cliente = APIClient()
    respuesta = cliente.post(
        "/api/v1/auth/login", {"usuario": usuario.dni, "clave": CLAVE}, format="json"
    )
    assert respuesta.status_code == 200, respuesta.content
    return cliente


def adjuntar(
    cliente: APIClient, expediente_id: UUID, clase: str = "REQUISITO", **campos: Any
) -> Any:
    datos = {"clase": clase, **campos}
    if "archivo" not in datos and campos.get("sin_archivo") is None:
        datos["archivo"] = pdf()
    datos.pop("sin_archivo", None)
    return cliente.post(f"/api/v1/expedientes/{expediente_id}/documentos", datos,
                        format="multipart")


def recibir(
    cliente: APIClient, expediente_id: UUID, numero: str, fecha: datetime, **extra: Any
) -> Any:
    return cliente.post(
        "/api/v1/mesa-partes/recepciones",
        {"expediente_id": str(expediente_id), "numero_expediente_oficial": numero,
         "fecha_oficial": fecha.isoformat(), "constancia": pdf("constancia.pdf"), **extra},
        format="multipart",
    )


def emitir(cliente: APIClient, expediente_id: UUID, clase: str = "DICTAMEN",
           numero: str = "DOC-001-2026", **extra: Any) -> str:
    respuesta = adjuntar(cliente, expediente_id, clase, numero=numero,
                         fecha_emision="2026-12-10", **extra)
    assert respuesta.status_code == 201, respuesta.content
    return str(respuesta.json()["id"])


def adjuntar_requisitos(expediente_id: UUID, estudiante: Usuario, *codigos: str,
                        subproceso_id: UUID | None = None) -> None:
    from modulos.expedientes.aplicacion.casos_uso import AdjuntarDocumento, ArchivoNuevo

    for codigo in codigos or ("REQ_SOLICITUD", "REQ_RECIBO"):
        caso(AdjuntarDocumento).ejecutar(
            actor(estudiante), expediente_id, "REQUISITO",
            archivo=ArchivoNuevo(pdf(f"{codigo}.pdf"), f"{codigo}.pdf"), tipo_requisito=codigo,
            subproceso_id=subproceso_id,
        )


def llevar_a_revision(expediente_id: UUID, estudiante: Usuario, mesa: Usuario,
                      fecha_oficial: datetime, numero: str = "OF-0001",
                      subproceso_id: UUID | None = None) -> None:
    """BORRADOR → PENDIENTE_RECEPCION → EN_REVISION con los casos de uso."""
    from modulos.expedientes.aplicacion.casos_uso import ArchivoNuevo, EnviarExpediente
    from modulos.expedientes.aplicacion.recepcion import RegistrarRecepcionFisica

    codigos = ("REQ_FASE_A",) if subproceso_id else ()
    adjuntar_requisitos(expediente_id, estudiante, *codigos, subproceso_id=subproceso_id)
    caso(EnviarExpediente).ejecutar(actor(estudiante), expediente_id, subproceso_id)
    caso(RegistrarRecepcionFisica).ejecutar(
        actor(mesa), expediente_id, numero, fecha_oficial,
        ArchivoNuevo(pdf("constancia.pdf"), "constancia.pdf"), subproceso_id,
    )


def llevar_a_comision(expediente_id: UUID, estudiante: Usuario, mesa: Usuario,
                      director: Usuario, fecha_oficial: datetime, numero: str = "OF-0001",
                      subproceso_id: UUID | None = None) -> None:
    from modulos.expedientes.aplicacion.casos_uso import EjecutarTransicion

    llevar_a_revision(expediente_id, estudiante, mesa, fecha_oficial, numero, subproceso_id)
    caso(EjecutarTransicion).ejecutar(actor(director), expediente_id, "DERIVAR", subproceso_id)
