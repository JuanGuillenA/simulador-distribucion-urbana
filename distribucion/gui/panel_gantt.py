"""Pestaña «Gantt»: línea de tiempo de los trabajadores (novedad).

``crear_figura_gantt`` arma la figura solo con matplotlib (``Figure``, sin
pyplot ni Tk), así que se puede guardar como PNG aunque no haya ventana. El
panel muestra una vista compacta con ``FigureCanvasTkAgg`` y abre una ventana
amplia con ``NavigationToolbar2Tk`` (zoom).
Se dibuja **después** de detener el cronómetro, para no alterar la medición.
"""

from __future__ import annotations

from importlib import import_module
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import TYPE_CHECKING, Final, Iterator

if TYPE_CHECKING:
    from matplotlib.figure import Figure

from distribucion.gui.ayuda import activar_ayuda
from distribucion.gui.componentes import BotonRedondeado, Icono
from distribucion.gui.estilo import AZUL, px
from distribucion.monitor import MonitorProcesos, ResumenGantt


#: Partes de matplotlib que usa el Gantt, en el orden en que dependen unas de otras.
MODULOS_GANTT: Final[tuple[str, ...]] = (
    "numpy", "matplotlib", "matplotlib.font_manager", "matplotlib.text",
    "matplotlib.backend_bases", "matplotlib.axes", "matplotlib.projections",
    "matplotlib.figure", "matplotlib.backends.backend_tkagg",
)


def precargar_matplotlib() -> Iterator[None]:
    """Importa matplotlib de a un módulo por paso.

    Importarlo de una vez congela la ventana cerca de un segundo. Quien la usa
    devuelve el control a Tk entre un paso y el siguiente.
    """
    for nombre in MODULOS_GANTT:
        import_module(nombre)
        yield


def crear_figura_gantt(
    monitor: MonitorProcesos, titulo: str = "", compacto: bool = False
) -> Figure:
    """Construye el Gantt de una ejecución multiproceso.

    - Eje Y: un carril por trabajador (``"Trabajador i · PID"``). Eje X:
      segundos desde ``t0``.
    - Barra gris ``[t_creacion, t_listo]`` para el arranque (spawn + imports).
    - Barras por lote ``[t_inicio, t_fin]``: azul si el lote está completo,
      naranja si es parcial y rojo si hubo error. Se usa ``broken_barh``
      porque puede haber miles de lotes.
    - Marca en ``t_salida`` y línea vertical en el ``t_fin`` total.
    """
    from matplotlib.figure import Figure
    from matplotlib.patches import Patch

    figura = Figure(figsize=(10, 2.2 if compacto else 4.0), dpi=100, facecolor="white")
    eje = figura.add_subplot(111)
    colores = {"completo": "#007AFF", "parcial": "#F59E0B", "error": "#E34B4B"}
    trabajadores = monitor.trabajadores
    for fila, trabajador in enumerate(trabajadores):
        if trabajador.t_creacion is not None and trabajador.t_listo is not None:
            inicio = max(0.0, trabajador.t_creacion - monitor.t0)
            duracion = max(0.0, trabajador.t_listo - trabajador.t_creacion)
            eje.broken_barh([(inicio, duracion)], (fila - 0.32, 0.64),
                            facecolors="#C7C7CC")
        registros = [lote for lote in monitor.registros_lotes
                     if lote.trabajador == trabajador.id_trabajador]
        for estado, color in colores.items():
            intervalos = [
                (max(0.0, lote.t_inicio - monitor.t0),
                 max(0.0001, lote.t_fin - lote.t_inicio))
                for lote in registros if lote.estado == estado
            ]
            if intervalos:
                eje.broken_barh(intervalos, (fila - 0.32, 0.64), facecolors=color)
        if trabajador.t_salida is not None:
            eje.plot(trabajador.t_salida - monitor.t0, fila, marker="|",
                     markersize=18, color="#1D1D1F")
    if monitor.t_fin is not None:
        eje.axvline(monitor.t_fin - monitor.t0, color="#575B66", linestyle="--",
                    linewidth=1, label="Fin total")
        eje.set_xlim(0, max(0.05, (monitor.t_fin - monitor.t0) * 1.03))
    eje.set_yticks(range(len(trabajadores)))
    eje.set_yticklabels([f"Trabajador {t.id_trabajador} · PID {t.pid or '—'}"
                         for t in trabajadores])
    eje.set_ylim(-0.7, max(0.7, len(trabajadores) - 0.3))
    if not compacto:
        eje.set_xlabel("Segundos desde el inicio")
        eje.set_title(titulo or "Actividad de trabajadores", loc="left", pad=16)
    eje.grid(axis="x", color="#E5E5EA", linewidth=0.7)
    eje.set_axisbelow(True)
    for borde in eje.spines.values():
        borde.set_visible(False)
    if not compacto:
        eje.legend(handles=[
            Patch(facecolor="#C7C7CC", label="Arranque"),
            Patch(facecolor="#007AFF", label="Lote completo"),
            Patch(facecolor="#F59E0B", label="Lote parcial"),
            Patch(facecolor="#E34B4B", label="Error"),
        ], loc="upper right", frameon=False, ncol=4, fontsize=8)
    figura.tight_layout()
    return figura


def guardar_figura(figura: Figure, ruta: Path) -> None:
    """Guarda la figura como PNG (crea la carpeta si no existe)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(ruta, dpi=150, facecolor="white", bbox_inches="tight")


class PanelGantt(ttk.Frame):
    """Gantt embebido, resumen y botones «Ampliar gráfico» y «Guardar PNG»."""

    def __init__(self, maestro: ttk.Widget) -> None:
        """Crea el área del lienzo, el resumen y los botones."""
        super().__init__(maestro, style="Card.TFrame", padding=12)
        self._cabecera = ttk.Frame(self, style="Card.TFrame")
        self._cabecera.pack(fill="x")
        self._cabecera.columnconfigure(0, weight=1)
        self._titulo = ttk.Frame(self._cabecera, style="Card.TFrame")
        self._titulo.grid(row=0, column=0, sticky="w")
        dibujo = Icono(self._titulo, "gantt", AZUL, tamano=19)
        dibujo.pack(side="left", padx=(0, 6))
        titulo = ttk.Label(
            self._titulo, text="Línea de tiempo de procesos",
            style="Section.TLabel",
        )
        titulo.pack(side="left")
        explicacion = (
            "Cada fila es un trabajador. Gris es el tiempo de arranque; azul, "
            "lotes terminados; naranja, lotes parciales; rojo, errores. "
            "El eje horizontal muestra segundos desde el inicio."
        )
        for widget in (dibujo, titulo):
            activar_ayuda(widget, "Diagrama de Gantt", explicacion)
        self._acciones = ttk.Frame(self._cabecera, style="Card.TFrame")
        self._acciones.grid(row=0, column=1, sticky="e")
        self._boton_guardar = BotonRedondeado(
            self._acciones, "Guardar PNG", self.guardar_png,
            variante="sutil", alto=28,
        )
        self._boton_guardar.establecer_estado(False)
        self._boton_guardar.pack(side="right")
        self._boton_ampliar = BotonRedondeado(
            self._acciones, "Ampliar gráfico", self.ampliar_grafico,
            variante="sutil", alto=28,
        )
        self._boton_ampliar.establecer_estado(False)
        self._boton_ampliar.pack(side="right", padx=(0, 8))
        self._aviso = tk.StringVar(self, value="El Gantt aparecerá al terminar una ejecución.")
        self._resumen = tk.StringVar(self, value="")
        self._rotulo_aviso = ttk.Label(self, textvariable=self._aviso, style="Hint.TLabel")
        self._rotulo_aviso.pack(anchor="w", pady=(8, 4))
        self._rotulo_resumen = ttk.Label(self, textvariable=self._resumen, style="Hint.TLabel")
        self._rotulo_resumen.pack(anchor="w", pady=(0, 4))
        self._cabecera.bind("<Configure>", self._ajustar_cabecera)
        self._contenedor = ttk.Frame(self, style="Card.TFrame")
        self._contenedor.pack(fill="both", expand=True)
        self._figura: Figure | None = None
        self._monitor: MonitorProcesos | None = None
        self._ventana_ampliada: tk.Toplevel | None = None
        self._vista_previa_pendiente = False

    def _ajustar_cabecera(self, evento: tk.Event) -> None:
        margen = px(self, 8)
        minimo = self._titulo.winfo_reqwidth() + self._acciones.winfo_reqwidth() + margen
        if evento.width < minimo:
            self._acciones.grid_configure(row=1, column=0, pady=(margen, 0))
        else:
            self._acciones.grid_configure(row=0, column=1, pady=0)
        for rotulo in (self._rotulo_aviso, self._rotulo_resumen):
            rotulo.configure(wraplength=evento.width)

    def mostrar(
        self, figura: Figure, resumen: ResumenGantt, monitor: MonitorProcesos
    ) -> None:
        """Muestra la figura y el resumen.

        El resumen incluye arranque promedio, utilización y lotes por
        trabajador, y el tiempo de coordinación y cierre.
        """
        self.limpiar()
        self._figura = figura
        self._monitor = monitor
        self._vista_previa_pendiente = True
        self._boton_guardar.establecer_estado(True)
        self._boton_ampliar.establecer_estado(True)
        self._aviso.set(
            "Gris: arranque · Azul: lote · Naranja: parcial · Rojo: error. "
            "Tiempo en segundos."
        )
        lotes = ", ".join(
            f"T{identificador}: {cantidad} lotes"
            for identificador, cantidad in sorted(resumen.lotes_por_trabajador.items())
        )
        arranque = (f"{resumen.arranque_promedio_s:.3f} s"
                    if resumen.arranque_promedio_s is not None else "sin datos")
        utilizacion = (f"{100 * resumen.utilizacion_promedio:.1f} %"
                       if resumen.utilizacion_promedio is not None else "sin datos")
        cierre = (f"{resumen.coordinacion_cierre_s:.3f} s"
                  if resumen.coordinacion_cierre_s is not None else "sin datos")
        self._resumen.set(
            f"Arranque promedio: {arranque} · Utilización: {utilizacion} · "
            f"Coordinación y cierre: {cierre} · {lotes}"
        )

    def activar(self) -> None:
        """Dibuja la vista previa solo cuando se visita esta pestaña."""
        if not self._vista_previa_pendiente or self._monitor is None:
            return
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

        vista_previa = crear_figura_gantt(self._monitor, compacto=True)
        lienzo = FigureCanvasTkAgg(vista_previa, master=self._contenedor)
        lienzo.draw()
        lienzo.get_tk_widget().configure(height=180)
        lienzo.get_tk_widget().pack(fill="both", expand=True)
        self._vista_previa_pendiente = False

    def marcar_anterior(self) -> None:
        if self._figura is not None and not self._aviso.get().startswith("Ejecución anterior · "):
            self._aviso.set(f"Ejecución anterior · {self._aviso.get()}")

    def mostrar_no_aplica(self, pid_principal: int) -> None:
        """Modo secuencial: muestra «No aplica: un solo proceso (PID …)»."""
        self.limpiar()
        self._aviso.set(f"No aplica: un solo proceso (PID {pid_principal}).")

    def guardar_png(self) -> None:
        """Botón «Guardar PNG»: pide la ruta con ``filedialog`` y guarda la figura actual."""
        if self._figura is None:
            return
        nombre = filedialog.asksaveasfilename(
            parent=self, title="Guardar diagrama de Gantt", defaultextension=".png",
            filetypes=[("Imagen PNG", "*.png")],
        )
        if nombre:
            guardar_figura(self._figura, Path(nombre))

    def ampliar_grafico(self) -> None:
        """Abre la gráfica completa con zoom y desplazamiento en otra ventana."""
        if self._monitor is None:
            return
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

        if self._ventana_ampliada is not None and self._ventana_ampliada.winfo_exists():
            self._ventana_ampliada.lift()
            return
        ventana = tk.Toplevel(self)
        ventana.title("Gantt · Distribución urbana")
        ventana.geometry("1050x600")
        ventana.configure(background="white")
        self._ventana_ampliada = ventana
        figura = crear_figura_gantt(self._monitor, "Ejecución multiproceso")
        lienzo = FigureCanvasTkAgg(figura, master=ventana)
        barra = NavigationToolbar2Tk(lienzo, ventana, pack_toolbar=False)
        barra.update()
        barra.pack(side="bottom", fill="x")
        lienzo.get_tk_widget().pack(side="top", fill="both", expand=True)
        lienzo.draw()

    def limpiar(self) -> None:
        """Quita la figura y el resumen."""
        if self._ventana_ampliada is not None and self._ventana_ampliada.winfo_exists():
            self._ventana_ampliada.destroy()
        self._ventana_ampliada = None
        for widget in self._contenedor.winfo_children():
            widget.destroy()
        self._figura = None
        self._monitor = None
        self._vista_previa_pendiente = False
        self._boton_guardar.establecer_estado(False)
        self._boton_ampliar.establecer_estado(False)
        self._aviso.set("El Gantt aparecerá al terminar una ejecución.")
        self._resumen.set("")
