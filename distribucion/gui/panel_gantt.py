"""Pestaña «Gantt»: línea de tiempo de los trabajadores (novedad).

``crear_figura_gantt`` arma la figura solo con matplotlib (``Figure``, sin
pyplot ni Tk), así que se puede guardar como PNG aunque no haya ventana. El
panel la embebe con ``FigureCanvasTkAgg`` y ``NavigationToolbar2Tk`` (zoom).
Se dibuja **después** de detener el cronómetro, para no alterar la medición.
"""

from __future__ import annotations

from pathlib import Path
from tkinter import ttk

from matplotlib.figure import Figure

from distribucion.monitor import MonitorProcesos, ResumenGantt


def crear_figura_gantt(monitor: MonitorProcesos, titulo: str = "") -> Figure:
    """Construye el Gantt de una ejecución multiproceso.

    - Eje Y: un carril por trabajador (``"Trabajador i · PID"``). Eje X:
      segundos desde ``t0``.
    - Barra gris ``[t_creacion, t_listo]`` para el arranque (spawn + imports).
    - Barras por lote ``[t_inicio, t_fin]``: azul si el lote está completo,
      naranja si es parcial y rojo si hubo error. Se usa ``broken_barh``
      porque puede haber miles de lotes.
    - Marca en ``t_salida`` y línea vertical en el ``t_fin`` total.
    """
    raise NotImplementedError("Fase 4")


def guardar_figura(figura: Figure, ruta: Path) -> None:
    """Guarda la figura como PNG (crea la carpeta si no existe)."""
    raise NotImplementedError("Fase 4")


class PanelGantt(ttk.Frame):
    """Gantt embebido, resumen debajo y botón «Guardar PNG»."""

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea el área del lienzo, la barra de navegación, el resumen y el botón."""
        raise NotImplementedError("Fase 4")

    def mostrar(self, figura: Figure, resumen: ResumenGantt) -> None:
        """Muestra la figura y el resumen.

        El resumen incluye arranque promedio, utilización y lotes por
        trabajador, y el tiempo de coordinación y cierre.
        """
        raise NotImplementedError("Fase 4")

    def mostrar_no_aplica(self, pid_principal: int) -> None:
        """Modo secuencial: muestra «No aplica: un solo proceso (PID …)»."""
        raise NotImplementedError("Fase 4")

    def guardar_png(self) -> None:
        """Botón «Guardar PNG»: pide la ruta con ``filedialog`` y guarda la figura actual."""
        raise NotImplementedError("Fase 4")

    def limpiar(self) -> None:
        """Quita la figura y el resumen."""
        raise NotImplementedError("Fase 4")
