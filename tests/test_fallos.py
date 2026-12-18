"""Prueba 7: excepción y salida abrupta producen FALLIDA y cierran los procesos."""

from __future__ import annotations

from dataclasses import replace
import multiprocessing
import time

import psutil
import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import EstadoEjecucion
from distribucion.multiproceso import EjecucionMultiproceso
from distribucion.trabajador import fallo_desde_entorno
from tests.utilidades import ejecutar_sin_gui


@pytest.mark.parametrize("texto", ["excepcion:2", "salida:2"])
def test_fallo_de_trabajador_no_deja_procesos(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, texto: str
) -> None:
    fallo = fallo_desde_entorno(texto)
    ejecucion = EjecucionMultiproceso(
        caso, replace(parametros, dias=1000, tamano_lote=10, trabajadores=2), fallo
    )
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.FALLIDA
    assert ejecucion.errores
    assert ejecucion.resumen().indicadores.cumple_meta is None
    assert ejecucion.pids_terminados_a_la_fuerza == []
    assert multiprocessing.active_children() == []
    assert all(not psutil.pid_exists(pid) for pid in ejecucion.pids)
    assert ejecucion.monitor is not None
    if texto.startswith("excepcion"):
        assert any("Fallo simulado" in error for error in ejecucion.errores)
        assert any("Traceback" in linea for linea in ejecucion.extraer_registro())
    else:
        assert any(t.exitcode == 3 for t in ejecucion.monitor.trabajadores)
        assert any("código 3" in error for error in ejecucion.errores)


def test_muerte_con_el_candado_del_evento_no_congela_al_principal(
    caso: CasoDistribucion, parametros: ParametrosEjecucion,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un trabajador muerto dentro de ``is_set()`` deja tomado el candado del evento.

    Para que no dependa del azar, la prueba toma ese candado y no lo suelta: el
    trabajador restante queda bloqueado y ``evento.set()`` no volvería nunca.
    El principal debe detectar la muerte, vencer el plazo y cerrar de emergencia.
    """
    monkeypatch.setattr("distribucion.multiproceso.TIMEOUT_CIERRE_S", 0.5)
    ejecucion = EjecucionMultiproceso(
        caso, replace(parametros, dias=2_000_000, tamano_lote=100, trabajadores=2)
    )
    ejecucion.iniciar()
    limite = time.perf_counter() + 30
    while ejecucion.monitor is not None and len(ejecucion.monitor.registros_lotes) < 3:
        assert time.perf_counter() < limite
        ejecucion.sondear()
        time.sleep(ejecucion.intervalo_sondeo_ms / 1000)
    assert ejecucion._evento_cancelar is not None
    assert ejecucion._evento_cancelar._cond.acquire(timeout=5)
    ejecucion._procesos[0].kill()
    assert ejecutar_sin_gui(ejecucion, timeout=15) is EstadoEjecucion.FALLIDA
    assert any("terminó inesperadamente" in error for error in ejecucion.errores)
    assert ejecucion.pids_terminados_a_la_fuerza == [ejecucion.pids[1]]
    assert any("Cierre de emergencia" in linea for linea in ejecucion.extraer_registro())
    assert multiprocessing.active_children() == []
    assert all(not psutil.pid_exists(pid) for pid in ejecucion.pids)


@pytest.mark.parametrize("texto", ["", "excepcion:2", "salida:0"])
def test_fallo_desde_entorno_valido(texto: str) -> None:
    resultado = fallo_desde_entorno(texto)
    if texto == "":
        assert resultado is None
    else:
        assert resultado is not None
        assert resultado["lote"] == int(texto.split(":")[1])


@pytest.mark.parametrize("texto", ["otro:2", "excepcion:-1", "excepcion", "salida:x"])
def test_fallo_desde_entorno_invalido(texto: str) -> None:
    with pytest.raises(ValueError):
        fallo_desde_entorno(texto)
