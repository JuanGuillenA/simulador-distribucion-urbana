"""Pestaña «Monitor de procesos»: tabla en vivo de los trabajadores (novedad).

Usa un ``ttk.Treeview`` con una fila por trabajador y una fila para el proceso
principal. Los datos salen de ``MonitorProcesos``; este panel no guarda estado
propio.
"""

from __future__ import annotations

from tkinter import ttk
from typing import Final

from distribucion.monitor import MonitorProcesos

#: Columnas de la tabla.
COLUMNAS_MONITOR: Final[tuple[str, ...]] = (
    "ID", "PID", "Estado", "Lotes", "Días", "Días/s", "Tiempo activo (s)", "exitcode",
)


class PanelMonitor(ttk.Frame):
    """Tabla en vivo de procesos."""

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea el ``Treeview`` con ``COLUMNAS_MONITOR``."""
        raise NotImplementedError("Fase 4")

    def actualizar(self, monitor: MonitorProcesos, t_actual: float) -> None:
        """Refresca las filas (la GUI lo llama como máximo cada ``INTERVALO_REFRESCO_UI_MS``)."""
        raise NotImplementedError("Fase 4")

    def mostrar_no_aplica(self, pid_principal: int) -> None:
        """Modo secuencial: solo el proceso principal y el aviso «No aplica: un solo proceso»."""
        raise NotImplementedError("Fase 4")

    def limpiar(self) -> None:
        """Borra todas las filas."""
        raise NotImplementedError("Fase 4")
