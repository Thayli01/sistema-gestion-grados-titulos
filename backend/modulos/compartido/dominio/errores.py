"""Errores de dominio comunes (T023).

Python puro: no importa Django ni DRF (research R2). Cada error tiene un `codigo` estable que la
API devuelve en el formato `Problema` o `ProblemaValidacion` (contracts/api-sistema.yaml); la
traducción a HTTP la hace `compartido/api/excepciones.py` (T028).
"""


class ErrorDominio(Exception):
    """Base de los errores de dominio. `codigo` es estable; `mensaje` es claro para el usuario."""

    codigo_por_defecto = "ERROR_DOMINIO"

    def __init__(
        self,
        mensaje: str,
        *,
        codigo: str | None = None,
        campos: dict[str, list[str]] | None = None,
    ) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo or self.codigo_por_defecto
        self.campos = campos or {}


class ReglaNegocioViolada(ErrorDominio):
    """Los datos no cumplen una regla del procedimiento (p. ej. TIPO_NO_REGISTRADO)."""

    codigo_por_defecto = "REGLA_NEGOCIO_VIOLADA"


class RequisitoFaltante(ErrorDominio):
    """Falta un requisito para enviar o avanzar el expediente."""

    codigo_por_defecto = "REQUISITO_FALTANTE"


class TransicionNoPermitida(ErrorDominio):
    """La acción no está permitida en el estado actual (p. ej. MAXIMO_RONDAS_OBSERVACION)."""

    codigo_por_defecto = "TRANSICION_NO_PERMITIDA"


class AccesoDenegado(ErrorDominio):
    """El rol activo no tiene permiso o el recurso está fuera de su ámbito."""

    codigo_por_defecto = "ACCESO_DENEGADO"


class ServicioExternoNoDisponible(ErrorDominio):
    """Un servicio externo o el almacenamiento no respondió. No se pierde el expediente."""

    codigo_por_defecto = "SERVICIO_EXTERNO_NO_DISPONIBLE"


class ExpedienteOcupado(ErrorDominio):
    """Otra acción simultánea retiene el expediente más allá de DB_LOCK_TIMEOUT (research R19)."""

    codigo_por_defecto = "EXPEDIENTE_OCUPADO"


class NoAutenticado(ErrorDominio):
    """Sin sesión válida o credenciales incorrectas (p. ej. CREDENCIALES_INVALIDAS). El mensaje
    nunca indica si falló el usuario o la clave."""

    codigo_por_defecto = "NO_AUTENTICADO"


class NoEncontrado(ErrorDominio):
    """El recurso de la ruta no existe o no es visible para el usuario (NO_ENCONTRADO, 404)."""

    codigo_por_defecto = "NO_ENCONTRADO"


class Conflicto(ErrorDominio):
    """La acción choca con el estado guardado (409): p. ej. OBSERVACIONES_PENDIENTES,
    DECISION_DUPLICADA, RECEPCION_DUPLICADA, MANEJADOR_NO_REGISTRADO o
    PROCEDIMIENTO_NO_REGISTRADO (contracts/api-sistema.yaml, catálogo de códigos)."""

    codigo_por_defecto = "CONFLICTO"
