"""Alertas registradas de un expediente, para el detalle (T122; contrato `AlertaPlazo`)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Q

from .modelos import AlertaPlazo


def _texto(valor: object | None) -> str | None:
    return str(valor) if valor is not None else None


def alertas_del_expediente(expediente_id: UUID) -> list[dict[str, Any]]:
    alertas = (
        AlertaPlazo.objects.filter(
            Q(etapa__expediente_id=expediente_id) | Q(subproceso__expediente_id=expediente_id)
        )
        .select_related("etapa")
        .order_by("detectada_en")
    )
    return [
        {
            "tipo": a.tipo,
            "etapa": a.etapa.nombre if a.etapa else None,
            "subproceso": None,
            "subproceso_id": _texto(a.etapa.subproceso_id if a.etapa else a.subproceso_id),
            "vence": a.vence.isoformat(),
            "detectada_en": a.detectada_en.isoformat(),
        }
        for a in alertas
    ]


def alerta_por_etapa(etapa_ids: list[UUID], ahora: datetime) -> dict[UUID, str]:
    """Para la bandeja (T123): la alerta registrada de cada etapa abierta; VENCIDO prevalece
    sobre POR_VENCER. Es la misma que se notificó; no cambia ningún estado. Solo cuentan las
    detectadas hasta `ahora` (una fecha fijada de desarrollo pudo registrarlas "en el futuro")."""
    resultado: dict[UUID, str] = {}
    for etapa_id, tipo in AlertaPlazo.objects.filter(
        etapa_id__in=etapa_ids, detectada_en__lte=ahora
    ).values_list("etapa_id", "tipo"):
        if resultado.get(etapa_id) != "VENCIDO":
            resultado[etapa_id] = tipo
    return resultado
