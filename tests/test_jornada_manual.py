"""Prueba 1 · Comprobación manual de una jornada (guía, sección 7, validación 1).

**Cómo se controlaron los valores.** No se buscó una semilla que produjera el
caso: se inyectó en ``SimuladorJornada.simular`` un generador controlado
(``RngGuion``, en ``tests/utilidades.py``). Devuelve exactamente los valores de
viaje, ``u`` y descarga de la tabla de abajo, comprueba que cada ``randint``
reciba el rango correcto del JSON y registra cada llamada para verificar el
orden de los sorteos. El resto de los datos son los valores predeterminados del
JSON: probabilidad 0,10, demora 20, descarga de 10 a 20, salida 08:00 y límite
12:00.

| Veh. | Cliente | Viaje | u    | ¿Incidente?          | Descarga | Hora fin | Estado  | Retraso |
|------|---------|-------|------|----------------------|----------|----------|---------|---------|
| V1   | R01     | 25    | 0,05 | sí (+20)             | 17       | 09:02    | puntual | 0       |
| V1   | R02     | 20    | 0,50 | no                   | 17       | 09:39    | puntual | 0       |
| V1   | R03     | 25    | 0,05 | sí (+20)             | 17       | 10:41    | puntual | 0       |
| V1   | R04     | 20    | 0,90 | no                   | 17       | 11:18    | puntual | 0       |
| V1   | R05     | 25    | 0,10 | no (0,10 no es <)    | 17       | 12:00    | puntual | 0       |
| V1   | R06     | 10    | 0,99 | no                   | 10       | 12:20    | tardía  | 20      |
| V2   | R07…R12 | mín.  | 0,99 | no                   | 10       | 08:30…   | puntual | 0       |

Esperado: 11 puntuales, 1 tardía, 20 min de retraso, costo 120 + 15 = 135 USD,
jornada no completamente puntual y 36 llamadas al generador.
"""

from __future__ import annotations

import dataclasses
import random

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion, minutos_a_hora
from distribucion.modelo import SimuladorJornada
from tests.utilidades import RngGuion

#: Guion de la tabla: (viaje, u, descarga) por parada, en el orden del JSON.
GUION_TABLA: list[tuple[int, float, int]] = [
    (25, 0.05, 17), (20, 0.50, 17), (25, 0.05, 17), (20, 0.90, 17), (25, 0.10, 17),
    (10, 0.99, 10),
    (20, 0.99, 10), (15, 0.99, 10), (10, 0.99, 10), (15, 0.99, 10), (10, 0.99, 10),
    (15, 0.99, 10),
]

#: Resultado esperado por parada: (vehículo, cliente, incidente, hora fin, puntual, retraso).
ESPERADO_TABLA: list[tuple[str, str, bool, str, bool, int]] = [
    ("V1", "R01", True, "09:02", True, 0),
    ("V1", "R02", False, "09:39", True, 0),
    ("V1", "R03", True, "10:41", True, 0),
    ("V1", "R04", False, "11:18", True, 0),
    ("V1", "R05", False, "12:00", True, 0),
    ("V1", "R06", False, "12:20", False, 20),
    ("V2", "R07", False, "08:30", True, 0),
    ("V2", "R08", False, "08:55", True, 0),
    ("V2", "R09", False, "09:15", True, 0),
    ("V2", "R10", False, "09:40", True, 0),
    ("V2", "R11", False, "10:00", True, 0),
    ("V2", "R12", False, "10:25", True, 0),
]


def _guion_plano(paradas: list[tuple[int, float, int]]) -> list[float]:
    return [valor for parada in paradas for valor in parada]


@pytest.fixture
def jornada_tabla(caso: CasoDistribucion, parametros: ParametrosEjecucion):
    """Simula la jornada de la tabla y devuelve ``(resultado, rng)``."""
    rng = RngGuion(_guion_plano(GUION_TABLA))
    resultado = SimuladorJornada(caso, parametros).simular(0, rng=rng, detallado=True)
    return resultado, rng


def test_se_usan_los_valores_predeterminados(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    assert parametros.probabilidad == 0.10
    assert parametros.demora == 20
    assert (caso.descarga_min_minutos, caso.descarga_max_minutos) == (10, 20)
    assert (caso.hora_salida, caso.hora_limite) == ("08:00", "12:00")
    assert (caso.costo_vehiculo_usd, caso.penalizacion_entrega_tardia_usd) == (60, 15)


@pytest.mark.parametrize("indice", range(len(ESPERADO_TABLA)))
def test_cada_entrega_de_la_tabla(jornada_tabla, indice: int) -> None:
    resultado, _ = jornada_tabla
    entrega = resultado.detalle[indice]
    vehiculo, cliente, incidente, hora, puntual, retraso = ESPERADO_TABLA[indice]
    assert (entrega.vehiculo_id, entrega.cliente_id) == (vehiculo, cliente)
    assert entrega.incidente is incidente
    assert minutos_a_hora(entrega.hora_fin) == hora
    assert entrega.puntual is puntual
    assert entrega.retraso == retraso


def test_totales_de_la_jornada(jornada_tabla) -> None:
    resultado, _ = jornada_tabla
    assert resultado.entregas_puntuales == 11
    assert resultado.entregas_tardias == 1
    assert resultado.suma_retraso_min == 20
    assert resultado.costo_usd == 135  # 60 × 2 vehículos + 15 × 1 tardía
    assert resultado.incidentes == 2
    assert resultado.completamente_puntual is False
    por_vehiculo = {r.vehiculo_id: (r.puntuales, r.tardias, r.suma_retraso_min)
                    for r in resultado.por_vehiculo}
    assert por_vehiculo == {"V1": (5, 1, 20), "V2": (6, 0, 0)}


def test_limite_inclusivo_y_comparacion_estricta(jornada_tabla) -> None:
    """R05 termina justo a las 12:00 (puntual) y u = 0,10 no es incidente con p = 0,10."""
    resultado, _ = jornada_tabla
    r05 = resultado.detalle[4]
    assert r05.u == 0.10 and r05.incidente is False
    assert r05.hora_fin == 720 and r05.puntual is True


def test_orden_y_cantidad_de_sorteos(jornada_tabla, caso: CasoDistribucion) -> None:
    _, rng = jornada_tabla
    assert rng.agotado
    assert len(rng.llamadas) == 36
    assert [metodo for metodo, _, _ in rng.llamadas] == ["randint", "random", "randint"] * 12
    paradas = [parada for ruta in caso.rutas for parada in ruta.paradas]
    for k, parada in enumerate(paradas):
        viaje, u, descarga = rng.llamadas[3 * k: 3 * k + 3]
        assert viaje[1] == (parada.viaje_min_minutos, parada.viaje_max_minutos)
        assert u[1] == ()
        assert descarga[1] == (caso.descarga_min_minutos, caso.descarga_max_minutos)


def test_ejemplo_de_la_guia(caso: CasoDistribucion, parametros: ParametrosEjecucion) -> None:
    """Viajar 18, sin incidente y descargar 12 → 08:30; la segunda parada parte de las 08:30."""
    # Primera parada del ejemplo; el resto, con el viaje mínimo de cada tramo y sin incidentes.
    resto_v1 = [(v, 0.99, 10) for v in (10, 15, 10, 15, 10)]  # R02…R06
    v2 = [(v, 0.99, 10) for v in (20, 15, 10, 15, 10, 15)]  # R07…R12
    simulador = SimuladorJornada(caso, parametros)
    guion = _guion_plano([(18, 0.50, 12), *resto_v1, *v2])
    resultado = simulador.simular(0, rng=RngGuion(guion), detallado=True)
    assert minutos_a_hora(resultado.detalle[0].hora_fin) == "08:30"
    assert minutos_a_hora(resultado.detalle[1].hora_fin) == "08:50"  # 08:30 + 10 + 10
    assert minutos_a_hora(resultado.detalle[6].hora_fin) == "08:30"  # V2 también sale a las 08:00

    # Un nuevo día vuelve a empezar a las 08:00: con el mismo guion, el mismo resultado.
    otro_dia = simulador.simular(1, rng=RngGuion(guion), detallado=True)
    assert [e.hora_fin for e in otro_dia.detalle] == [e.hora_fin for e in resultado.detalle]


def test_semilla_por_dia(caso: CasoDistribucion, parametros: ParametrosEjecucion) -> None:
    """``simular(5)`` con semilla 2026 equivale a inyectar ``random.Random(2031)``."""
    assert parametros.semilla == 2026
    simulador = SimuladorJornada(caso, parametros)
    assert simulador.simular(5) == simulador.simular(5, rng=random.Random(2031))


def test_modo_detallado_no_cambia_el_resultado(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    simulador = SimuladorJornada(caso, parametros)
    for id_dia in range(50):
        normal = simulador.simular(id_dia)
        detallado = simulador.simular(id_dia, detallado=True)
        assert normal.detalle is None
        assert len(detallado.detalle) == caso.entregas_por_dia
        assert dataclasses.replace(detallado, detalle=None) == normal


def test_desde_dict_equivale_al_constructor(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    """Lo que reciben los procesos (diccionarios) produce las mismas jornadas."""
    directo = SimuladorJornada(caso, parametros)
    desde_dict = SimuladorJornada.desde_dict(caso.a_dict(), parametros.a_dict())
    for id_dia in (0, 1, 999):
        assert desde_dict.simular(id_dia) == directo.simular(id_dia)
