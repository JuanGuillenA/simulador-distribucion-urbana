"""Prueba 3: los procesos producen los mismos enteros que la referencia secuencial."""

from __future__ import annotations

from dataclasses import replace
import math

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import EstadoEjecucion
from distribucion.multiproceso import EjecucionMultiproceso
from distribucion.secuencial import EjecucionSecuencial
from tests.utilidades import ejecutar_sin_gui


def test_equivalencia_10000_dias(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    secuencial = EjecucionSecuencial(caso, parametros)
    assert ejecutar_sin_gui(secuencial) is EstadoEjecucion.COMPLETADA
    esperado = secuencial.resumen()
    for trabajadores, tamano_lote in ((1, 100), (2, 100), (2, 7)):
        configuracion = replace(
            parametros, trabajadores=trabajadores, tamano_lote=tamano_lote
        )
        paralelo = EjecucionMultiproceso(caso, configuracion)
        assert ejecutar_sin_gui(paralelo) is EstadoEjecucion.COMPLETADA
        obtenido = paralelo.resumen()
        assert obtenido.acumulador == esperado.acumulador
        for nombre in (
            "pct_entregas_puntuales", "pct_jornadas_puntuales",
            "retraso_promedio_min", "costo_promedio_usd",
        ):
            valor_esperado = getattr(esperado.indicadores, nombre)
            valor_obtenido = getattr(obtenido.indicadores, nombre)
            assert math.isclose(valor_obtenido, valor_esperado, rel_tol=0, abs_tol=1e-9)
        assert len(obtenido.pids_trabajadores) == trabajadores
        assert obtenido.metodo_inicio == "spawn"
        assert obtenido.arranque_promedio_s is not None
        assert obtenido.utilizacion_promedio is not None
