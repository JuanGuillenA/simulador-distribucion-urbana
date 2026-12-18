"""Prueba 2 · Valores de una implementación de referencia independiente.

Los valores esperados se obtuvieron con una implementación de referencia en
Python 3.13 y se comprobaron también en 3.14.4 y 3.14.11 (ver docs/avance.md).
Si esta prueba falla, revisar primero el **orden de los sorteos**
(randint → random → randint por parada) y la versión de Python: entre versiones
solo se garantiza la secuencia de ``random()``, no la de ``randint``.

Aquí se usa el modelo directamente (sin lotes ni procesos). La Fase 2 repite
la comprobación con ``EjecucionSecuencial`` y la Fase 3 con multiproceso.
"""

from __future__ import annotations

import dataclasses
import math

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import EstadoEjecucion
from distribucion.resultados import AcumuladorResultados, AcumuladorVehiculo, Indicadores
from distribucion.secuencial import EjecucionSecuencial
from tests.utilidades import ejecutar_sin_gui, simular_dias


def _esperado(
    dias: int, puntuales: int, tardias: int, jornadas: int, retraso: int, costo: int,
    incidentes: int, suma_ids: int, v1: tuple[int, int, int], v2: tuple[int, int, int],
) -> AcumuladorResultados:
    return AcumuladorResultados(
        dias=dias, entregas_puntuales=puntuales, entregas_tardias=tardias,
        jornadas_puntuales=jornadas, suma_retraso_min=retraso, suma_costo_usd=costo,
        incidentes=incidentes, suma_ids=suma_ids,
        por_vehiculo={"V1": AcumuladorVehiculo(*v1), "V2": AcumuladorVehiculo(*v2)},
    )


#: N → acumulador esperado (semilla 2026, p = 0,10, demora 20).
REFERENCIA: dict[int, AcumuladorResultados] = {
    23: _esperado(23, 271, 5, 18, 92, 2835, 30, 253, (138, 0, 0), (133, 5, 92)),
    10_000: _esperado(
        10_000, 118_416, 1_584, 8_500, 17_842, 1_223_760, 11_939, 49_995_000,
        (59_522, 478, 4_898), (58_894, 1_106, 12_944),
    ),
}


@pytest.mark.parametrize("dias", list(REFERENCIA))
def test_acumulador_coincide_con_la_referencia(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, dias: int
) -> None:
    obtenido = simular_dias(caso, dataclasses.replace(parametros, dias=dias))
    assert obtenido == REFERENCIA[dias]


def test_indicadores_de_referencia_10000(caso: CasoDistribucion) -> None:
    indicadores = Indicadores.desde_acumulador(REFERENCIA[10_000], caso, completada=True)
    assert math.isclose(indicadores.pct_jornadas_puntuales, 85.00, abs_tol=1e-9)
    assert math.isclose(indicadores.pct_entregas_puntuales, 98.68, abs_tol=1e-9)
    assert math.isclose(indicadores.costo_promedio_usd, 122.376, abs_tol=1e-9)
    assert indicadores.cumple_meta is False  # 85 % < 95 %
    v1, v2 = indicadores.por_vehiculo
    assert (v1.vehiculo_id, v1.tardias, v2.vehiculo_id, v2.tardias) == ("V1", 478, "V2", 1106)


@pytest.mark.parametrize("dias", list(REFERENCIA))
def test_ejecucion_secuencial_coincide_con_referencia(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, dias: int
) -> None:
    ejecucion = EjecucionSecuencial(caso, dataclasses.replace(parametros, dias=dias))
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.COMPLETADA
    resumen = ejecucion.resumen()
    assert resumen.acumulador == REFERENCIA[dias]
    assert resumen.dias_completados == dias
    assert resumen.indicadores.cumple_meta is False
