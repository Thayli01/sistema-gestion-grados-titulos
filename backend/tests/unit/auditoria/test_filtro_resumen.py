"""Filtro central del resumen de auditoría (T016; research R10)."""

import pytest

from modulos.auditoria.aplicacion.filtro import filtrar_resumen


@pytest.mark.parametrize(
    "clave",
    [
        # contraseñas, claves, tokens, sesión y CSRF
        "password", "clave", "contraseña", "nueva_contrasena", "token", "access_token",
        "secret_key", "sessionid", "id_sesion", "csrftoken", "X-CSRFToken", "cookie",
        "Authorization",
        # direcciones IP
        "ip", "direccion_ip", "REMOTE_ADDR", "HTTP_X_FORWARDED_FOR",
        # contenido de documentos y texto libre
        "contenido", "texto", "observacion_texto",
        # datos personales del estudiante
        "dni", "nombres", "apellido_paterno", "apellido_materno", "correo", "email",
        "telefono", "direccion", "fecha_nacimiento",
    ],
)
def test_excluye_claves_sensibles(clave: str) -> None:
    assert filtrar_resumen({clave: "valor", "estado": "EN_COMISION"}) == {"estado": "EN_COMISION"}


@pytest.mark.parametrize("ip", ["192.168.1.10", "10.0.0.1:8000", "2001:db8::1", "::1"])
def test_excluye_valores_con_forma_de_direccion_ip(ip: str) -> None:
    assert filtrar_resumen({"origen": ip, "accion": "LOGIN"}) == {"accion": "LOGIN"}


def test_excluye_binarios_y_textos_largos() -> None:
    resumen = {"archivo": b"%PDF-1.7", "comentario": "x" * 201, "codigo": "BAC_RECIBO_PAGO"}
    assert filtrar_resumen(resumen) == {"codigo": "BAC_RECIBO_PAGO"}


def test_filtra_a_cualquier_profundidad() -> None:
    resumen = {
        "estado": {"antes": "EN_ESCUELA", "despues": "EN_COMISION"},
        "estudiante": {"id": "6f1c", "dni": "12345678", "nombres": "Ana"},
        "lista": [{"token": "abc", "rol": "ESTUDIANTE"}, "10.1.1.1", "OK"],
    }
    assert filtrar_resumen(resumen) == {
        "estado": {"antes": "EN_ESCUELA", "despues": "EN_COMISION"},
        "estudiante": {"id": "6f1c"},
        "lista": [{"rol": "ESTUDIANTE"}, "OK"],
    }


def test_conserva_codigos_identificadores_y_valores_no_sensibles() -> None:
    resumen = {"tipo": "DICTAMEN_COMISION", "descripcion_codigo": "Art. 11", "ronda": 2,
               "favorable": True, "subproceso_id": "8e2a-ficticio", "vacio": None}
    assert filtrar_resumen(resumen) == resumen
