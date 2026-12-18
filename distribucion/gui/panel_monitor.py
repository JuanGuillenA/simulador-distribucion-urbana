"""Pestaña «Monitor de procesos»: tabla en vivo de los trabajadores (novedad).

Usa un ``ttk.Treeview`` con una fila por trabajador y una fila para el proceso
principal. Los datos salen de ``MonitorProcesos``; este panel no guarda estado
propio.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Final

from distribucion.gui.ayuda import activar_ayuda
from distribucion.gui.componentes import Icono
from distribucion.gui.estilo import AZUL
from distribucion.monitor import MonitorProcesos

#: Columnas de la tabla.
COLUMNAS_MONITOR: Final[tuple[str, ...]] = (
    "ID", "PID", "Estado", "Lotes", "Días", "Días/s", "Tiempo activo (s)", "exitcode",
)


class PanelMonitor(ttk.Frame):
    """Tabla en vivo de procesos."""

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea el ``Treeview`` con ``COLUMNAS_MONITOR``."""
        super().__init__(maestro, style="Card.TFrame", padding=16)
        encabezado = ttk.Frame(self, style="Card.TFrame")
        encabezado.pack(fill="x")
        dibujo = Icono(encabezado, "procesos", AZUL, tamano=19)
        dibujo.pack(side="left", padx=(0, 6))
        titulo = ttk.Label(
            encabezado, text="Actividad de procesos", style="Section.TLabel"
        )
        titulo.pack(side="left")
        explicacion = (
            "El principal coordina la simulación. Cada trabajador calcula lotes "
            "de jornadas. PID identifica el proceso y exitcode indica cómo terminó "
            "(0 significa cierre normal)."
        )
        for widget in (dibujo, titulo):
            activar_ayuda(widget, "Procesos", explicacion)
        self._aviso = tk.StringVar(self, value="Inicia una ejecución para ver los procesos.")
        ttk.Label(self, textvariable=self._aviso, style="Hint.TLabel").pack(
            anchor="w", pady=(4, 12)
        )
        zona_tabla = ttk.Frame(self, style="Card.TFrame")
        zona_tabla.pack(fill="both", expand=True)
        self._tabla = ttk.Treeview(
            zona_tabla, columns=COLUMNAS_MONITOR, show="headings", height=7,
            style="Data.Treeview",
        )
        anchos = (130, 95, 175, 80, 85, 110, 145, 85)
        for columna, ancho in zip(COLUMNAS_MONITOR, anchos):
            self._tabla.heading(columna, text=columna)
            self._tabla.column(columna, width=ancho, anchor="w", stretch=False)
        barra_horizontal = ttk.Scrollbar(
            zona_tabla, orient="horizontal", command=self._tabla.xview
        )
        self._tabla.configure(xscrollcommand=barra_horizontal.set)
        self._tabla.pack(fill="both", expand=True)
        barra_horizontal.pack(fill="x")

    def actualizar(self, monitor: MonitorProcesos, t_actual: float) -> None:
        """Refresca las filas (la GUI lo llama como máximo cada ``INTERVALO_REFRESCO_UI_MS``)."""
        aviso = "El proceso principal coordina lotes y consolida resultados."
        if self._aviso.get() != aviso:
            self._aviso.set(aviso)
        filas = [(
            "Principal", monitor.pid_principal,
            "finalizado" if monitor.t_fin is not None else "coordinando",
            monitor.lotes_despachados,
            sum(t.dias_completados for t in monitor.trabajadores),
            "—", f"{max(0.0, (monitor.t_fin or t_actual) - monitor.t0):.2f}", "—",
        )]
        for trabajador in monitor.trabajadores:
            velocidad = trabajador.dias_por_segundo(t_actual)
            activo = trabajador.tiempo_activo_s(t_actual)
            filas.append((
                f"Trabajador {trabajador.id_trabajador}", trabajador.pid or "—",
                trabajador.texto_estado(), trabajador.lotes_completados,
                trabajador.dias_completados,
                f"{velocidad:.1f}" if velocidad is not None else "—",
                f"{activo:.2f}" if activo is not None else "—",
                trabajador.exitcode if trabajador.exitcode is not None else "—",
            ))
        activos = set()
        for fila in filas:
            clave = str(fila[0])
            activos.add(clave)
            valores = tuple(str(valor) for valor in fila)
            if self._tabla.exists(clave):
                if self._tabla.item(clave, "values") != valores:
                    self._tabla.item(clave, values=fila)
            else:
                self._tabla.insert("", "end", iid=clave, values=fila)
        for clave in self._tabla.get_children():
            if clave not in activos:
                self._tabla.delete(clave)

    def mostrar_no_aplica(self, pid_principal: int) -> None:
        """Modo secuencial: solo el proceso principal y el aviso «No aplica: un solo proceso»."""
        self.limpiar()
        self._aviso.set(f"No aplica: un solo proceso (PID {pid_principal}).")
        self._tabla.insert("", "end", iid="Principal", values=(
            "Principal", pid_principal, "secuencial", "—", "—", "—", "—", "—",
        ))

    def limpiar(self) -> None:
        """Borra todas las filas."""
        self._tabla.delete(*self._tabla.get_children())
        self._aviso.set("Inicia una ejecución para ver los procesos.")
