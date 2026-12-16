"""Prueba 5 · Probabilidades extremas (guía, sección 7, validación 4).

Con p = 0 no hay incidentes y con p = 1 todos los tramos lo tienen. En ambos
casos se hacen siempre los 3 sorteos por parada (36 por día en el caso de la
guía), así la secuencia de viajes y descargas de un día no cambia con p.
"""

from __future__ import annotations

import dataclasses

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.modelo import SimuladorJornada
from tests.utilidades import RngRegistrador, simular_dias

DIAS = 500


def _con_probabilidad(parametros: ParametrosEjecucion, p: float) -> ParametrosEjecucion:
    return dataclasses.replace(parametros, dias=DIAS, probabilidad=p)


def test_probabilidad_cero_sin_incidentes(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    acumulador = simular_dias(caso, _con_probabilidad(parametros, 0.0))
    assert acumulador.incidentes == 0
    assert acumulador.dias == DIAS


def test_probabilidad_uno_incidente_en_cada_tramo(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    acumulador = simular_dias(caso, _con_probabilidad(parametros, 1.0))
    assert caso.entregas_por_dia == 12
    assert acumulador.incidentes == 12 * DIAS


@pytest.mark.parametrize("p", [0.0, 1.0])
def test_siempre_36_sorteos_por_dia(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, p: float
) -> None:
    params = _con_probabilidad(parametros, p)
    simulador = SimuladorJornada(caso, params)
    for id_dia in range(20):
        rng = RngRegistrador(params.semilla + id_dia)
        simulador.simular(id_dia, rng=rng)
        assert len(rng.llamadas) == 3 * caso.entregas_por_dia == 36
        assert [m for m, _, _ in rng.llamadas] == ["randint", "random", "randint"] * 12


def test_viajes_y_descargas_no_dependen_de_p(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    """Mismo día con p = 0 y p = 1: mismos viajes y descargas; solo cambian las demoras.

    Con p = 1, la k-ésima entrega de cada vehículo termina ``k × demora`` minutos
    más tarde que con p = 0.
    """
    sin = SimuladorJornada(caso, _con_probabilidad(parametros, 0.0))
    con = SimuladorJornada(caso, _con_probabilidad(parametros, 1.0))
    for id_dia in range(20):
        detalle_sin = sin.simular(id_dia, detallado=True).detalle
        detalle_con = con.simular(id_dia, detallado=True).detalle
        assert [(e.viaje, e.descarga) for e in detalle_sin] == [
            (e.viaje, e.descarga) for e in detalle_con
        ]
        k = 0
        for anterior, entrega_sin, entrega_con in zip(
            (None, *detalle_sin), detalle_sin, detalle_con
        ):
            k = 1 if anterior is None or anterior.vehiculo_id != entrega_sin.vehiculo_id else k + 1
            assert entrega_con.hora_fin - entrega_sin.hora_fin == k * parametros.demora
