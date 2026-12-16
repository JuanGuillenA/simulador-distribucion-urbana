"""Prueba 4 · Lotes (guía, sección 7, validación 3).

Fase 1: partición pura con ``generar_lotes``. La Fase 3 agrega aquí la
ejecución multiproceso 23/10 con 2 trabajadores (23 jornadas, 276 entregas,
``suma_ids`` 253 y cada lote una sola vez).
"""

from __future__ import annotations

import pytest

from distribucion.lotes import Lote, generar_lotes


def test_23_dias_en_lotes_de_10() -> None:
    assert generar_lotes(23, 10) == [(0, 0, 10), (1, 10, 20), (2, 20, 23)]
    assert [lote.dias for lote in generar_lotes(23, 10)] == [10, 10, 3]


def test_n_menor_que_el_lote() -> None:
    assert generar_lotes(5, 10) == [(0, 0, 5)]


def test_lote_de_un_dia() -> None:
    assert generar_lotes(3, 1) == [(0, 0, 1), (1, 1, 2), (2, 2, 3)]


@pytest.mark.parametrize(("n", "tamano"), [(1, 1), (23, 10), (100, 100), (10_000, 100),
                                           (10_007, 7), (99, 1000)])
def test_cada_dia_exactamente_una_vez(n: int, tamano: int) -> None:
    lotes = generar_lotes(n, tamano)
    dias = [d for lote in lotes for d in range(lote.inicio, lote.fin)]
    assert dias == list(range(n))
    assert [lote.id_lote for lote in lotes] == list(range(len(lotes)))
    assert all(1 <= lote.dias <= tamano for lote in lotes)


@pytest.mark.parametrize(("n", "tamano"), [(0, 10), (10, 0), (-1, 5), (10, True), (2.5, 1)])
def test_argumentos_invalidos(n: object, tamano: object) -> None:
    with pytest.raises(ValueError):
        generar_lotes(n, tamano)  # type: ignore[arg-type]


def test_mensaje_de_lote() -> None:
    assert Lote(2, 20, 23).a_mensaje() == {"tipo": "lote", "id_lote": 2, "inicio": 20, "fin": 23}
