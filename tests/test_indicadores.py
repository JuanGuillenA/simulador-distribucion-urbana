"""Prueba 9 · Indicadores y acumulador.

- Con 0 días, los indicadores son «sin datos» (``None``) sin ``ZeroDivisionError``.
- La meta solo se evalúa con ejecuciones completadas, y el límite exacto
  (p. ej. 95 de 100 con meta 0,95) cuenta como cumplido.
- El acumulador consolida por lotes igual que día por día, sin importar el
  orden, y viaja como diccionario sin perder nada.
"""

from __future__ import annotations

import dataclasses
import math
import pickle
from typing import Any

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.lotes import generar_lotes
from distribucion.modelo import SimuladorJornada
from distribucion.resultados import AcumuladorResultados, AcumuladorVehiculo, Indicadores
from tests.utilidades import simular_dias

# --------------------------------------------------------------------------
# Indicadores
# --------------------------------------------------------------------------


def _cerca(a: float | None, b: float) -> bool:
    return a is not None and math.isclose(a, b, rel_tol=0, abs_tol=1e-9)


@pytest.mark.parametrize("completada", [True, False])
def test_cero_dias_sin_datos(caso: CasoDistribucion, completada: bool) -> None:
    vacio = AcumuladorResultados.nuevo(caso.ids_vehiculos)
    indicadores = Indicadores.desde_acumulador(vacio, caso, completada=completada)
    assert indicadores.dias_completados == 0
    assert indicadores.pct_entregas_puntuales is None
    assert indicadores.pct_jornadas_puntuales is None
    assert indicadores.retraso_promedio_min is None
    assert indicadores.costo_promedio_usd is None
    assert indicadores.cumple_meta is None
    assert [(v.vehiculo_id, v.pct_puntual, v.tardias, v.retraso_promedio_min)
            for v in indicadores.por_vehiculo] == [("V1", None, 0, None), ("V2", None, 0, None)]


def test_cero_dias_sin_vehiculos_en_el_acumulador(caso: CasoDistribucion) -> None:
    """Aunque el acumulador no tenga entradas por vehículo, hay una fila por ruta."""
    indicadores = Indicadores.desde_acumulador(AcumuladorResultados(), caso, completada=True)
    assert len(indicadores.por_vehiculo) == caso.numero_vehiculos


def test_formulas_de_la_guia(caso: CasoDistribucion, parametros: ParametrosEjecucion) -> None:
    acumulador = simular_dias(caso, dataclasses.replace(parametros, dias=23))
    indicadores = Indicadores.desde_acumulador(acumulador, caso, completada=True)

    assert _cerca(indicadores.pct_entregas_puntuales, 100 * 271 / (12 * 23))
    assert _cerca(indicadores.pct_jornadas_puntuales, 100 * 18 / 23)
    assert _cerca(indicadores.retraso_promedio_min, 92 / (12 * 23))
    assert _cerca(indicadores.costo_promedio_usd, 2835 / 23)
    v1, v2 = indicadores.por_vehiculo
    assert _cerca(v1.pct_puntual, 100.0) and v1.tardias == 0
    assert _cerca(v2.pct_puntual, 100 * 133 / (6 * 23)) and v2.tardias == 5
    assert _cerca(v2.retraso_promedio_min, 92 / (6 * 23))
    assert indicadores.meta_pct == pytest.approx(95.0)


def test_otro_caso_sin_valores_fijos(datos_caso: dict[str, Any]) -> None:
    """Con otra cantidad de paradas y otros costos, todo sale del JSON (no hay un 12 fijo)."""
    datos_caso["rutas"][1]["paradas"] = datos_caso["rutas"][1]["paradas"][:4]  # V2: 4 paradas
    datos_caso["costo_vehiculo_usd"] = 50
    datos_caso["penalizacion_entrega_tardia_usd"] = 7
    caso = CasoDistribucion.desde_dict(datos_caso)
    params = dataclasses.replace(caso.parametros_por_defecto(), dias=200)
    acumulador = simular_dias(caso, params)
    indicadores = Indicadores.desde_acumulador(acumulador, caso, completada=True)

    assert caso.entregas_por_dia == 10
    assert acumulador.entregas == 10 * 200
    assert acumulador.suma_costo_usd == 50 * 2 * 200 + 7 * acumulador.entregas_tardias
    assert _cerca(indicadores.pct_entregas_puntuales,
                  100 * acumulador.entregas_puntuales / (10 * 200))
    assert _cerca(indicadores.retraso_promedio_min, acumulador.suma_retraso_min / (10 * 200))
    v2 = indicadores.por_vehiculo[1]
    assert _cerca(v2.pct_puntual, 100 * acumulador.por_vehiculo["V2"].puntuales / (4 * 200))


def test_un_solo_vehiculo(datos_caso: dict[str, Any]) -> None:
    datos_caso["rutas"] = datos_caso["rutas"][:1]
    caso = CasoDistribucion.desde_dict(datos_caso)
    acumulador = simular_dias(caso, dataclasses.replace(caso.parametros_por_defecto(), dias=100))
    assert list(acumulador.por_vehiculo) == ["V1"]
    assert acumulador.entregas == 6 * 100
    assert acumulador.suma_costo_usd == 60 * 1 * 100 + 15 * acumulador.entregas_tardias


def test_meta_solo_con_ejecucion_completada(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    acumulador = simular_dias(caso, dataclasses.replace(parametros, dias=23))
    assert Indicadores.desde_acumulador(acumulador, caso, completada=False).cumple_meta is None
    assert Indicadores.desde_acumulador(acumulador, caso, completada=True).cumple_meta is False


def _acumulador_con_jornadas(puntuales: int, dias: int) -> AcumuladorResultados:
    return AcumuladorResultados(dias=dias, jornadas_puntuales=puntuales,
                                entregas_puntuales=12 * dias)


@pytest.mark.parametrize(("jornadas", "cumple"), [(95, True), (96, True), (94, False)])
def test_meta_en_el_limite(caso: CasoDistribucion, jornadas: int, cumple: bool) -> None:
    indicadores = Indicadores.desde_acumulador(
        _acumulador_con_jornadas(jornadas, 100), caso, completada=True
    )
    assert indicadores.cumple_meta is cumple


def test_meta_sin_errores_de_redondeo(datos_caso: dict[str, Any]) -> None:
    """Con meta 0,07, ``0.07 * 100`` da 7.000000000000001 en float; 7 de 100 debe cumplir."""
    datos_caso["meta_jornadas_puntuales"] = 0.07
    caso = CasoDistribucion.desde_dict(datos_caso)
    indicadores = Indicadores.desde_acumulador(
        _acumulador_con_jornadas(7, 100), caso, completada=True
    )
    assert indicadores.cumple_meta is True


# --------------------------------------------------------------------------
# Acumulador
# --------------------------------------------------------------------------


def _acumular_por_lotes(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, tamano_lote: int
) -> list[AcumuladorResultados]:
    simulador = SimuladorJornada(caso, parametros)
    acumuladores = []
    for lote in generar_lotes(parametros.dias, tamano_lote):
        acumulador = AcumuladorResultados.nuevo(caso.ids_vehiculos)
        for id_dia in range(lote.inicio, lote.fin):
            acumulador.agregar(simulador.simular(id_dia))
        acumuladores.append(acumulador)
    return acumuladores


@pytest.mark.parametrize("tamano_lote", [1, 7, 10, 23, 100])
def test_combinar_lotes_igual_a_dia_por_dia(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, tamano_lote: int
) -> None:
    params = dataclasses.replace(parametros, dias=23)
    por_dia = simular_dias(caso, params)
    lotes = _acumular_por_lotes(caso, params, tamano_lote)

    en_orden = AcumuladorResultados.nuevo(caso.ids_vehiculos)
    for acumulador in lotes:
        en_orden.combinar(acumulador)
    al_reves = AcumuladorResultados()  # sin vehículos: los toma del primero que combine
    for acumulador in reversed(lotes):
        al_reves.combinar(acumulador)

    assert en_orden == por_dia
    assert al_reves == por_dia
    assert por_dia.suma_ids == 23 * 22 // 2
    assert por_dia.entregas == 276


def test_a_dict_ida_y_vuelta(caso: CasoDistribucion, parametros: ParametrosEjecucion) -> None:
    acumulador = simular_dias(caso, dataclasses.replace(parametros, dias=50))
    datos = acumulador.a_dict()
    assert AcumuladorResultados.desde_dict(datos) == acumulador
    assert pickle.loads(pickle.dumps(datos)) == datos
    assert all(type(v) is int for k, v in datos.items() if k != "por_vehiculo")


def test_desde_dict_rechaza_datos_incompletos() -> None:
    datos = AcumuladorResultados.nuevo(["V1"]).a_dict()
    del datos["suma_ids"]
    with pytest.raises(ValueError, match="suma_ids"):
        AcumuladorResultados.desde_dict(datos)


def test_combinar_vehiculos_distintos_es_error() -> None:
    uno = AcumuladorResultados.nuevo(["V1", "V2"])
    otro = AcumuladorResultados.nuevo(["V1", "V3"])
    with pytest.raises(ValueError):
        uno.combinar(otro)


def test_agregar_cuenta_jornadas_puntuales(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    simulador = SimuladorJornada(caso, parametros)
    acumulador = AcumuladorResultados.nuevo(caso.ids_vehiculos)
    jornadas = [simulador.simular(d) for d in range(23)]
    for jornada in jornadas:
        acumulador.agregar(jornada)
    assert acumulador.jornadas_puntuales == sum(j.completamente_puntual for j in jornadas)
    assert acumulador.por_vehiculo["V1"] == AcumuladorVehiculo(138, 0, 0)
