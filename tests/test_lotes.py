"""Prueba 4 · Lotes (guía, sección 7, validación 3).

Fase 1: partición pura con ``generar_lotes``. La Fase 3 agrega aquí la
ejecución multiproceso 23/10 con 2 trabajadores (23 jornadas, 276 entregas,
``suma_ids`` 253 y cada lote una sola vez).
"""

from __future__ import annotations

import csv
from dataclasses import replace
from pathlib import Path

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import EstadoEjecucion
from distribucion.lotes import Lote, generar_lotes
from distribucion.multiproceso import EjecucionMultiproceso
from tests.utilidades import ejecutar_sin_gui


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


def test_multiproceso_23_dias_en_lotes_de_10(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, tmp_path: Path
) -> None:
    configuracion = replace(parametros, dias=23, tamano_lote=10, trabajadores=2)
    ejecucion = EjecucionMultiproceso(caso, configuracion)
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.COMPLETADA
    assert ejecucion.acumulador.dias == 23
    assert ejecucion.acumulador.entregas == caso.entregas_por_dia * 23
    assert ejecucion.acumulador.suma_ids == 253
    assert ejecucion.monitor is not None
    assert sorted(lote.id_lote for lote in ejecucion.monitor.registros_lotes) == [0, 1, 2]
    ruta_csv = tmp_path / "lotes.csv"
    ejecucion.monitor.exportar_lotes_csv(ruta_csv)
    with ruta_csv.open(newline="", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    assert sorted(int(fila["id_lote"]) for fila in filas) == [0, 1, 2]
    assert sum(int(fila["dias"]) for fila in filas) == 23
    assert all(float(fila["t_fin"]) >= float(fila["t_inicio"]) >= 0 for fila in filas)


@pytest.mark.parametrize(("dias", "tamano_lote"), [(5, 10), (3, 1)])
def test_multiproceso_lotes_extremos(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, dias: int,
    tamano_lote: int,
) -> None:
    configuracion = replace(
        parametros, dias=dias, tamano_lote=tamano_lote, trabajadores=2
    )
    ejecucion = EjecucionMultiproceso(caso, configuracion)
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.COMPLETADA
    assert ejecucion.acumulador.dias == dias
    assert ejecucion.acumulador.suma_ids == dias * (dias - 1) // 2
    assert ejecucion.monitor is not None
    assert len(ejecucion.monitor.registros_lotes) == len(generar_lotes(dias, tamano_lote))
