"""Contratos de ciclo de vida, cancelación y verificación del modo secuencial."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
import os

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import EstadoEjecucion, ModoEjecucion, generar_id_ejecucion
from distribucion.modelo import GeneradorAleatorio, ResultadoJornada
from distribucion.secuencial import EjecucionSecuencial
from tests.utilidades import ejecutar_sin_gui


def test_ciclo_de_vida_y_resumen(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=23, tamano_lote=10))
    assert ejecucion.estado is EstadoEjecucion.PREPARADA
    assert ejecucion.t0 is None and ejecucion.t_fin is None
    assert ejecucion.segundos == 0
    with pytest.raises(RuntimeError):
        ejecucion.resumen()
    with pytest.raises(RuntimeError):
        ejecucion.sondear()

    ejecucion.iniciar()
    with pytest.raises(RuntimeError):
        ejecucion.iniciar()
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.COMPLETADA
    assert ejecucion.sondear() is False
    assert ejecucion.progreso == 1
    assert ejecucion.t0 is not None and ejecucion.t_fin is not None
    assert ejecucion.t_fin >= ejecucion.t0
    resumen = ejecucion.resumen()
    assert resumen.pid_principal == os.getpid()
    assert resumen.trabajadores == 0
    assert resumen.pids_trabajadores == ()
    assert resumen.metodo_inicio == "no aplica"
    assert resumen.segundos == ejecucion.segundos
    assert resumen.indicadores.cumple_meta is False
    assert ejecucion.cerrar() == []
    lineas = ejecucion.extraer_registro()
    assert any("Inicio secuencial" in linea for linea in lineas)
    assert any("Fin secuencial" in linea for linea in lineas)
    assert ejecucion.extraer_registro() == []


def test_cancelar_conserva_dias_del_lote_parcial(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, monkeypatch: pytest.MonkeyPatch
) -> None:
    import distribucion.secuencial as modulo

    monkeypatch.setattr(modulo, "PRESUPUESTO_PASO_SECUENCIAL_MS", 0)
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=1000, tamano_lote=1000))
    ejecucion.iniciar()
    assert ejecucion.sondear() is True
    assert ejecucion.dias_completados == 0  # todavía no se consolidó el lote
    ejecucion.cancelar()
    assert ejecucion.estado is EstadoEjecucion.CANCELANDO
    assert ejecucion.sondear() is False
    assert ejecucion.estado is EstadoEjecucion.CANCELADA
    assert ejecucion.dias_completados == 50
    assert ejecucion.acumulador.suma_ids == sum(range(50))
    assert ejecucion.resumen().indicadores.cumple_meta is None
    assert ejecucion.cerrar() == []


def test_verificacion_impide_completar_con_datos_incorrectos(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=23, tamano_lote=10))
    ejecucion.iniciar()
    ejecucion.acumulador.suma_ids = 1
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.FALLIDA
    assert ejecucion.errores and "suma de identificadores" in ejecucion.errores[0]
    assert ejecucion.resumen().indicadores.cumple_meta is None


def test_timeout_cierra_la_ejecucion(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=1000))
    with pytest.raises(TimeoutError):
        ejecutar_sin_gui(ejecucion, timeout=0)
    assert ejecucion.estado is EstadoEjecucion.CANCELADA


def test_cerrar_en_curso_cancela_sin_procesos(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=1000))
    ejecucion.iniciar()
    assert ejecucion.cerrar() == []
    assert ejecucion.estado is EstadoEjecucion.CANCELADA
    assert ejecucion.resumen().indicadores.cumple_meta is None


def test_error_durante_un_lote_conserva_dias_terminados(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, monkeypatch: pytest.MonkeyPatch
) -> None:
    from distribucion.modelo import SimuladorJornada

    simular_original = SimuladorJornada.simular

    def simular_con_fallo(
        self: SimuladorJornada,
        id_dia: int,
        rng: GeneradorAleatorio | None = None,
        detallado: bool = False,
    ) -> ResultadoJornada:
        if id_dia == 5:
            raise RuntimeError("fallo de prueba")
        return simular_original(self, id_dia, rng, detallado)

    monkeypatch.setattr(SimuladorJornada, "simular", simular_con_fallo)
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=23, tamano_lote=10))
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.FALLIDA
    assert ejecucion.dias_completados == 5
    assert "fallo de prueba" in ejecucion.errores[0]
    assert ejecucion.resumen().indicadores.cumple_meta is None


def test_ids_unicos_incluso_con_el_mismo_instante() -> None:
    instante = datetime(2026, 12, 17, 12, 0)
    primero = generar_id_ejecucion(ModoEjecucion.SECUENCIAL, 0, instante)
    segundo = generar_id_ejecucion(ModoEjecucion.SECUENCIAL, 0, instante)
    paralelo = generar_id_ejecucion(ModoEjecucion.MULTIPROCESO, 2, instante)
    assert primero != segundo
    assert primero.startswith("20261217-120000-") and "-sec-" in primero
    assert "-mp2-" in paralelo
