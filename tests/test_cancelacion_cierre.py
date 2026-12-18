"""Prueba 6: cancelación y cierre cooperativos, sin procesos huérfanos."""

from __future__ import annotations

from dataclasses import replace
import multiprocessing
import time

import psutil

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import EstadoEjecucion
from distribucion.multiproceso import EjecucionMultiproceso
from tests.utilidades import ejecutar_sin_gui


def _comprobar_procesos_cerrados(ejecucion: EjecucionMultiproceso) -> None:
    assert ejecucion.pids_terminados_a_la_fuerza == []
    assert ejecucion.monitor is not None
    assert all(t.exitcode == 0 for t in ejecucion.monitor.trabajadores)
    assert multiprocessing.active_children() == []
    assert all(not psutil.pid_exists(pid) for pid in ejecucion.pids)


def test_cancelar_tras_varios_lotes(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionMultiproceso(
        caso, replace(parametros, dias=2_000_000, tamano_lote=100, trabajadores=2)
    )
    ejecucion.iniciar()
    limite = time.perf_counter() + 30
    while ejecucion.monitor is not None and len(ejecucion.monitor.registros_lotes) < 3:
        assert time.perf_counter() < limite
        ejecucion.sondear()
        time.sleep(ejecucion.intervalo_sondeo_ms / 1000)
    ejecucion.cancelar()
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.CANCELADA
    assert 0 < ejecucion.dias_completados < ejecucion.parametros.dias
    assert ejecucion.monitor is not None
    assert ejecucion.dias_completados == sum(
        lote.dias for lote in ejecucion.monitor.registros_lotes
    )
    assert ejecucion.resumen().indicadores.cumple_meta is None
    _comprobar_procesos_cerrados(ejecucion)


def test_cerrar_con_trabajadores_activos(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionMultiproceso(
        caso, replace(parametros, dias=2_000_000, tamano_lote=100, trabajadores=2)
    )
    ejecucion.iniciar()
    ejecucion.sondear()  # despacha trabajo antes de simular el cierre de la ventana
    assert ejecucion.cerrar() == []
    assert ejecucion.estado is EstadoEjecucion.CANCELADA
    _comprobar_procesos_cerrados(ejecucion)


def test_cerrar_antes_de_iniciar_no_crea_procesos(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionMultiproceso(caso, parametros)
    assert ejecucion.cerrar() == []
    assert ejecucion.estado is EstadoEjecucion.PREPARADA
    assert ejecucion.pids == []


def test_cancelar_lote_en_curso_recupera_jornadas_completas(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionMultiproceso(
        caso, replace(parametros, dias=2_000_000, tamano_lote=1_000_000, trabajadores=2)
    )
    ejecucion.iniciar()
    limite = time.perf_counter() + 30
    while ejecucion.monitor is not None and not any(
        trabajador.lote_actual is not None for trabajador in ejecucion.monitor.trabajadores
    ):
        assert time.perf_counter() < limite
        ejecucion.sondear()
        time.sleep(ejecucion.intervalo_sondeo_ms / 1000)
    ejecucion.cancelar()
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.CANCELADA
    assert ejecucion.monitor is not None
    assert any(lote.estado == "parcial" for lote in ejecucion.monitor.registros_lotes)
    assert 0 < ejecucion.dias_completados < ejecucion.parametros.dias
    assert ejecucion.dias_completados == sum(
        lote.dias for lote in ejecucion.monitor.registros_lotes
    )
    _comprobar_procesos_cerrados(ejecucion)
