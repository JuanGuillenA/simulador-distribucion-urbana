"""Paneles de la ventana: parámetros, controles, progreso, resultados, comparación y registro.

Cada panel solo muestra datos y avisa con *callbacks*. La lógica (validar,
ejecutar, calcular) está fuera de la GUI.
"""

from __future__ import annotations

from tkinter import ttk
from typing import Callable

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import ResumenEjecucion
from distribucion.experimentos import FilaComparacion


def formatear_porcentaje(valor: float | None) -> str:
    """Porcentaje con 2 decimales (p. ej. «85,00 %») o «sin datos» si es ``None``."""
    raise NotImplementedError("Fase 4")


class PanelParametros(ttk.LabelFrame):
    """Las 6 entradas, la ruta del JSON y el botón «Cargar JSON…».

    En modo secuencial, el campo de trabajadores se muestra como «no aplica».
    """

    def __init__(self, maestro: ttk.Widget, al_cargar_json: Callable[[], None]) -> None:
        """Crea los campos y el botón «Cargar JSON…»."""
        raise NotImplementedError("Fase 4")

    def establecer_valores(self, parametros: ParametrosEjecucion) -> None:
        """Rellena los campos (al cargar un JSON)."""
        raise NotImplementedError("Fase 4")

    def leer_textos(self) -> dict[str, str]:
        """Textos de los campos con las claves de ``ParametrosEjecucion``.

        Se validan con ``ParametrosEjecucion.desde_textos``.
        """
        raise NotImplementedError("Fase 4")

    def mostrar_ruta_json(self, ruta: str) -> None:
        """Muestra la ruta del JSON cargado."""
        raise NotImplementedError("Fase 4")

    def habilitar(self, activo: bool) -> None:
        """Habilita o deshabilita los campos (se deshabilitan durante una ejecución)."""
        raise NotImplementedError("Fase 4")


class PanelControles(ttk.Frame):
    """Botones «Ejecutar secuencial», «Ejecutar multiproceso», «Cancelar» y «Entorno»."""

    def __init__(
        self,
        maestro: ttk.Widget,
        al_ejecutar_secuencial: Callable[[], None],
        al_ejecutar_multiproceso: Callable[[], None],
        al_cancelar: Callable[[], None],
        al_mostrar_entorno: Callable[[], None],
    ) -> None:
        """Crea los botones con sus *callbacks*."""
        raise NotImplementedError("Fase 4")

    def establecer_en_curso(self, en_curso: bool) -> None:
        """Durante una ejecución deshabilita los botones de ejecutar y habilita Cancelar."""
        raise NotImplementedError("Fase 4")

    def habilitar_ejecucion(self, activo: bool) -> None:
        """Habilita o deshabilita los botones de ejecutar (p. ej. sin JSON válido)."""
        raise NotImplementedError("Fase 4")


class PanelProgreso(ttk.LabelFrame):
    """Barra de progreso (``X / N días, %``), estado, modo, trabajadores y tiempo transcurrido."""

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea la barra y las etiquetas."""
        raise NotImplementedError("Fase 4")

    def actualizar(
        self,
        dias_completados: int,
        dias_totales: int,
        estado: str,
        modo: str,
        trabajadores: str,
        segundos: float,
    ) -> None:
        """Refresca la barra y las etiquetas.

        ``trabajadores`` es texto porque puede ser «no aplica».
        """
        raise NotImplementedError("Fase 4")

    def reiniciar(self) -> None:
        """Vuelve la barra a cero."""
        raise NotImplementedError("Fase 4")


class PanelResultados(ttk.Frame):
    """Pestaña «Resultados».

    Muestra los indicadores, los resultados por ruta, el veredicto de la meta
    y los metadatos de la ejecución.
    """

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea las etiquetas o tablas."""
        raise NotImplementedError("Fase 4")

    def mostrar(self, resumen: ResumenEjecucion, caso: CasoDistribucion) -> None:
        """Muestra los indicadores con 2 decimales (o «sin datos») y el veredicto.

        El veredicto es «no concluyente: ejecución cancelada/fallida» si no
        terminó COMPLETADA. También muestra los metadatos: escenarios
        solicitados y completados, modo, procesos, lote, semilla, tiempo y
        estado.
        """
        raise NotImplementedError("Fase 4")

    def limpiar(self) -> None:
        """Borra los resultados mostrados."""
        raise NotImplementedError("Fase 4")


class PanelComparacion(ttk.Frame):
    """Pestaña «Comparación».

    Columnas: tiempo, rendimiento (días/s), S, E e igualdad de acumuladores (✓/✗).
    """

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea la tabla."""
        raise NotImplementedError("Fase 4")

    def mostrar(self, filas: list[FilaComparacion]) -> None:
        """Reemplaza el contenido de la tabla."""
        raise NotImplementedError("Fase 4")


class PanelRegistro(ttk.Frame):
    """Pestaña «Registro».

    Es un log de solo lectura con la hora, los PID, los errores, las salidas
    y los ``exitcode``.
    """

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea el área de texto con barra de desplazamiento."""
        raise NotImplementedError("Fase 4")

    def agregar(self, lineas: list[str]) -> None:
        """Agrega líneas al final y desplaza la vista hasta abajo."""
        raise NotImplementedError("Fase 4")

    def limpiar(self) -> None:
        """Borra el contenido."""
        raise NotImplementedError("Fase 4")
