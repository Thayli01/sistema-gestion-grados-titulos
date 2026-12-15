"""Regla de alertas de plazo y caso de uso `RevisarPlazos` (T112; research R7)."""

from collections.abc import Iterator
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, date, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from modulos.plazos.aplicacion.revisar_plazos import EtapaConPlazo, RevisarPlazos
from modulos.plazos.dominio.alertas import (
    POR_VENCER,
    VENCIDO,
    alerta_debida,
    dias_habiles_restantes,
)
from modulos.plazos.dominio.calendario import CalendarioHabil

LIMA = ZoneInfo("America/Lima")
# Lunes 14 de diciembre de 2026, 10:00 en Lima; el miércoles 16 es no laborable (ficticio).
AHORA = datetime(2026, 12, 14, 10, tzinfo=LIMA)
CALENDARIO = CalendarioHabil([date(2026, 12, 16)])


def fin_del_dia(dia: date) -> datetime:
    return datetime(dia.year, dia.month, dia.day, 23, 59, 59, tzinfo=LIMA)


def test_dias_habiles_restantes_excluye_fines_de_semana_y_feriados() -> None:
    assert dias_habiles_restantes(CALENDARIO, date(2026, 12, 14), date(2026, 12, 15)) == 1
    # 15 (mar), 16 feriado, 17 (jue), 18 (vie), 19-20 fin de semana, 21 (lun)
    assert dias_habiles_restantes(CALENDARIO, date(2026, 12, 14), date(2026, 12, 21)) == 4


def test_alerta_segun_la_fecha() -> None:
    assert alerta_debida(fin_del_dia(date(2026, 12, 11)), False, AHORA, CALENDARIO) == VENCIDO
    assert alerta_debida(fin_del_dia(date(2026, 12, 14)), False, AHORA, CALENDARIO) == POR_VENCER
    # Dos días hábiles: martes 15 y jueves 17 (el 16 no se cuenta).
    assert alerta_debida(fin_del_dia(date(2026, 12, 17)), False, AHORA, CALENDARIO) == POR_VENCER
    assert alerta_debida(fin_del_dia(date(2026, 12, 18)), False, AHORA, CALENDARIO) is None
    assert alerta_debida(fin_del_dia(date(2026, 12, 18)), False, AHORA, CALENDARIO, 3) == (
        POR_VENCER
    )


def test_sin_vence_o_cerrada_no_hay_alerta() -> None:
    # Aspecto 3: la etapa sin evento de inicio validado no tiene `vence` ni alertas.
    assert alerta_debida(None, False, AHORA, CALENDARIO) is None
    assert alerta_debida(fin_del_dia(date(2026, 12, 1)), True, AHORA, CALENDARIO) is None


class RepoFalso:
    def __init__(self, etapas: list[EtapaConPlazo]) -> None:
        self.etapas = etapas
        self.alertas: dict[tuple[UUID, str], UUID] = {}
        self.notificaciones: set[tuple[UUID, UUID]] = set()
        self.falla_en: UUID | None = None

    def etapas_con_plazo(self) -> Iterator[EtapaConPlazo]:
        return iter(self.etapas)

    def transaccion(self) -> AbstractContextManager[object]:
        return nullcontext()

    def registrar_alerta(
        self, etapa: EtapaConPlazo, tipo: str, detectada_en: datetime
    ) -> UUID | None:
        if etapa.id == self.falla_en:
            raise RuntimeError("falla simulada")
        if (etapa.id, tipo) in self.alertas:
            return None
        self.alertas[(etapa.id, tipo)] = uuid4()
        return self.alertas[(etapa.id, tipo)]

    def destinatarios(self, etapa: EtapaConPlazo) -> list[UUID]:
        return [RESPONSABLE, ESTUDIANTE, ESTUDIANTE]

    def notificar(
        self, destinatario: UUID, alerta_id: UUID, tipo: str, mensaje: str,
        etapa: EtapaConPlazo,
    ) -> bool:
        if (destinatario, alerta_id) in self.notificaciones:
            return False
        self.notificaciones.add((destinatario, alerta_id))
        return True


RESPONSABLE, ESTUDIANTE = uuid4(), uuid4()


def etapa(vence: datetime | None) -> EtapaConPlazo:
    assert vence is not None
    return EtapaConPlazo(
        uuid4(), uuid4(), "BAC-2026-000001", "Comisión", "COMISION_DICTAMINADORA", vence, False
    )


def test_revisar_dos_veces_no_duplica_y_un_error_no_detiene_las_demas() -> None:
    vencida, por_vencer, lejana, con_error = (
        etapa(fin_del_dia(date(2026, 12, 10))), etapa(fin_del_dia(date(2026, 12, 15))),
        etapa(fin_del_dia(date(2026, 12, 31))), etapa(fin_del_dia(date(2026, 12, 1))),
    )
    repo = RepoFalso([vencida, con_error, por_vencer, lejana])
    repo.falla_en = con_error.id
    caso = RevisarPlazos(repo, CALENDARIO, lambda: AHORA, lambda d: d.isoformat())
    primero = caso.ejecutar()
    assert (primero.alertas_registradas, primero.notificaciones_creadas) == (2, 4)
    assert set(repo.alertas) == {(vencida.id, VENCIDO), (por_vencer.id, POR_VENCER)}
    assert primero.errores and "falla simulada" in primero.errores[0]
    segundo = caso.ejecutar()
    assert (segundo.alertas_registradas, segundo.notificaciones_creadas) == (0, 0)


def test_la_hora_utc_no_cambia_el_dia_de_lima() -> None:
    # 03:00 UTC del 15 sigue siendo el 14 en Lima.
    ahora = datetime(2026, 12, 15, 3, tzinfo=UTC)
    assert alerta_debida(fin_del_dia(date(2026, 12, 17)), False, ahora, CALENDARIO) == POR_VENCER
