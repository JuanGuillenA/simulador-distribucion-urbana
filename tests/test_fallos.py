"""Prueba 7: excepción y salida abrupta producen FALLIDA y cierran los procesos."""

from __future__ import annotations

from dataclasses import replace
import multiprocessing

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
