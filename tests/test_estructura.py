"""Fase 0: el esqueleto respeta la arquitectura acordada (instrucciones, sección 4).

Estas pruebas siguen valiendo en las fases siguientes. Protegen:

- los nombres públicos que comparten los dos integrantes (y sus asistentes);
- la firma de ``trabajador_main`` (contrato con ``spawn``);
- que el código que reimportan los procesos no cargue tkinter ni matplotlib.
"""

from __future__ import annotations

import importlib
import inspect
import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

#: Nombres públicos que deben existir en cada módulo sin GUI.
NOMBRES_PUBLICOS: dict[str, tuple[str, ...]] = {
    "distribucion.constantes": (
        "INTERVALO_SONDEO_MP_MS", "INTERVALO_SONDEO_SECUENCIAL_MS",
        "PRESUPUESTO_PASO_SECUENCIAL_MS", "DIAS_ENTRE_LECTURAS_RELOJ",
        "INTERVALO_REFRESCO_UI_MS", "COLCHON_MINIMO_LOTES", "COLCHON_LOTES_POR_TRABAJADOR",
        "MAX_LOTES_DESPACHO_POR_SONDEO", "MAX_MENSAJES_POR_SONDEO", "METODO_INICIO",
        "VARIABLE_ENTORNO_FALLO", "RUTA_CASO_POR_DEFECTO", "TEXTO_SIN_DATOS",
    ),
    "distribucion.mensajes": (
        "TIPO_LOTE", "TIPO_LISTO", "TIPO_LOTE_INICIO", "TIPO_LOTE_FIN", "TIPO_ERROR",
        "TIPO_SALIDA", "MOTIVO_CENTINELA", "MOTIVO_CANCELADO", "CENTINELA",
    ),
    "distribucion.configuracion": (
        "Parada", "Ruta", "CasoDistribucion", "ParametrosEjecucion", "ErrorConfiguracion",
        "ErrorArchivoCaso", "ErrorFormatoJSON", "ErrorValidacionCaso", "ErrorParametro",
        "hora_a_minutos", "minutos_a_hora", "ETIQUETAS_PARAMETROS",
    ),
    "distribucion.modelo": (
        "SimuladorJornada", "ResultadoJornada", "ResultadoVehiculo", "DetalleEntrega",
        "GeneradorAleatorio",
    ),
    "distribucion.resultados": (
        "AcumuladorResultados", "AcumuladorVehiculo", "Indicadores", "IndicadoresVehiculo",
    ),
    "distribucion.lotes": ("Lote", "generar_lotes"),
    "distribucion.ejecucion": (
        "Ejecucion", "EstadoEjecucion", "ESTADOS_TERMINALES", "ModoEjecucion",
        "ResumenEjecucion", "generar_id_ejecucion",
    ),
    "distribucion.secuencial": ("EjecucionSecuencial",),
    "distribucion.trabajador": (
        "trabajador_main", "fallo_desde_entorno", "FALLO_EXCEPCION", "FALLO_SALIDA_ABRUPTA",
        "CODIGO_SALIDA_ABRUPTA",
    ),
    "distribucion.multiproceso": ("EjecucionMultiproceso",),
    "distribucion.monitor": (
        "MonitorProcesos", "EstadoTrabajador", "RegistroLote", "ResumenGantt",
        "COLUMNAS_CSV_LOTES",
    ),
    "distribucion.experimentos": (
        "RegistroExperimentos", "InfoEntorno", "ComparacionModos", "FilaComparacion",
        "COLUMNAS_INICIALES", "COLUMNAS_FINALES",
    ),
}

#: Nombres públicos de los módulos de la GUI (necesitan tkinter).
NOMBRES_PUBLICOS_GUI: dict[str, tuple[str, ...]] = {
    "distribucion.gui.app": ("AplicacionDistribucion",),
    "distribucion.gui.paneles": (
        "PanelParametros", "PanelControles", "PanelProgreso", "PanelResultados",
        "PanelComparacion", "PanelRegistro", "formatear_porcentaje",
    ),
    "distribucion.gui.panel_monitor": ("PanelMonitor", "COLUMNAS_MONITOR"),
    "distribucion.gui.panel_gantt": ("PanelGantt", "crear_figura_gantt", "guardar_figura"),
}

#: Módulos que no deben cargar tkinter ni matplotlib al importarse. Incluye
#: ``main``, que los hijos reimportan como ``__mp_main__`` con spawn.
MODULOS_SIN_GUI: tuple[str, ...] = (*NOMBRES_PUBLICOS, "main")


def _faltantes(modulo: str, nombres: tuple[str, ...]) -> list[str]:
    objeto = importlib.import_module(modulo)
    return [nombre for nombre in nombres if not hasattr(objeto, nombre)]


@pytest.mark.parametrize("modulo", list(NOMBRES_PUBLICOS))
def test_nombres_publicos(modulo: str) -> None:
    assert _faltantes(modulo, NOMBRES_PUBLICOS[modulo]) == []


@pytest.mark.parametrize("modulo", list(NOMBRES_PUBLICOS_GUI))
def test_nombres_publicos_gui(modulo: str) -> None:
    pytest.importorskip("tkinter", reason="Tk no está instalado para este Python")
    assert _faltantes(modulo, NOMBRES_PUBLICOS_GUI[modulo]) == []


def test_modulos_de_procesos_no_importan_gui() -> None:
    """Importa los módulos en un intérprete limpio y revisa ``sys.modules``."""
    codigo = (
        "import importlib, sys\n"
        "for nombre in sys.argv[1:]:\n"
        "    importlib.import_module(nombre)\n"
        "cargados = sorted({m.split('.')[0] for m in sys.modules}"
        " & {'tkinter', '_tkinter', 'matplotlib'})\n"
        "print(cargados)\n"
        "sys.exit(1 if cargados else 0)\n"
    )
    resultado = subprocess.run(
        [sys.executable, "-c", codigo, *MODULOS_SIN_GUI],
        cwd=RAIZ, capture_output=True, text=True, timeout=60,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_firma_trabajador_main() -> None:
    from distribucion.trabajador import trabajador_main

    parametros = list(inspect.signature(trabajador_main).parameters)
    assert parametros == [
        "id_trab", "caso_dict", "params_dict", "cola_tareas", "cola_resultados",
        "evento_cancelar", "fallo",
    ]


def test_estados_de_ejecucion() -> None:
    from distribucion.ejecucion import ESTADOS_TERMINALES, EstadoEjecucion

    assert [estado.name for estado in EstadoEjecucion] == [
        "PREPARADA", "EN_CURSO", "CANCELANDO", "COMPLETADA", "CANCELADA", "FALLIDA",
    ]
    assert ESTADOS_TERMINALES == {
        EstadoEjecucion.COMPLETADA, EstadoEjecucion.CANCELADA, EstadoEjecucion.FALLIDA,
    }


def test_interfaz_ejecucion() -> None:
    from distribucion.ejecucion import Ejecucion
    from distribucion.multiproceso import EjecucionMultiproceso
    from distribucion.secuencial import EjecucionSecuencial

    assert inspect.isabstract(Ejecucion)
    for nombre in (
        "iniciar", "sondear", "cancelar", "cerrar", "estado", "dias_completados",
        "progreso", "segundos", "acumulador", "errores", "intervalo_sondeo_ms",
    ):
        assert hasattr(Ejecucion, nombre), nombre
    for clase in (EjecucionSecuencial, EjecucionMultiproceso):
        assert issubclass(clase, Ejecucion)
        assert not inspect.isabstract(clase), clase.__name__


def test_caso_json_presente() -> None:
    datos = json.loads((RAIZ / "caso_distribucion.json").read_text(encoding="utf-8"))
    assert {"hora_salida", "hora_limite", "rutas"} <= datos.keys()
