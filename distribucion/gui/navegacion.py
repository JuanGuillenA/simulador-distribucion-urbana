"""Navegación lateral y área desplazable del panel principal."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk
from typing import Callable

from PIL import ImageTk

from distribucion.gui.componentes import Icono, imagen_icono
from distribucion.gui.dibujo import superficie
from distribucion.gui.estilo import FONDO, FUENTE_SISTEMA, NAVY, px


class ElementoNavegacion(tk.Canvas):
    """Fila del menú con icono de línea y selección redondeada."""

    def __init__(
        self, maestro: tk.Misc, texto: str, icono: str,
        comando: Callable[[], None],
    ) -> None:
        super().__init__(
            maestro, bg=NAVY, height=px(maestro, 31), highlightthickness=0,
            borderwidth=0, cursor="hand2", takefocus=True,
        )
        self._texto = texto
        self._icono = icono
        self._comando = comando
        self._seleccionado = False
        self.bind("<Configure>", self._dibujar)
        self.bind("<Button-1>", lambda _evento: self._comando())
        self.bind("<Return>", lambda _evento: self._comando())
        self.bind("<space>", lambda _evento: self._comando())
        self.bind("<FocusIn>", self._dibujar)
        self.bind("<FocusOut>", self._dibujar)

    def seleccionar(self, activo: bool) -> None:
        if self._seleccionado == activo:
            return
        self._seleccionado = activo
        self._dibujar()

    def _dibujar(self, _evento: tk.Event | None = None) -> None:
        self.delete("all")
        ancho, alto = self.winfo_width(), self.winfo_height()
        if ancho <= 1 or alto <= 1:
            return
        if self._seleccionado or self.focus_get() is self:
            self._fondo = ImageTk.PhotoImage(
                superficie(ancho, alto, px(self, 7), "#263D5D"), master=self,
            )
            self.create_image(0, 0, anchor="nw", image=self._fondo)
        color = "#5DA9FF" if self._seleccionado else "#9BB0CA"
        lado = px(self, 16)
        self._imagen = ImageTk.PhotoImage(imagen_icono(self._icono, color, lado), master=self)
        self.create_image(px(self, 8), (alto - lado) // 2, anchor="nw", image=self._imagen)
        self.create_text(
            px(self, 30), alto // 2, text=self._texto, anchor="w",
            fill="white" if self._seleccionado else "#DBE6F5",
            font=(FUENTE_SISTEMA, 9),
        )


class BarraLateral(ttk.Frame):
    """Permite cambiar de sección y muestra el estado general."""

    SECCIONES = (
        ("resumen", "Ejecución", "resumen"),
        ("procesos", "Procesos", "procesos"),
        ("gantt", "Gantt", "gantt"),
        ("comparacion", "Comparación", "comparacion"),
        ("registro", "Registro", "registro"),
    )

    def __init__(
        self, maestro: ttk.Widget, al_navegar: Callable[[str], None],
        al_mostrar_entorno: Callable[[], None],
    ) -> None:
        super().__init__(
            maestro, style="Sidebar.TFrame", width=px(maestro, 172),
            padding=(px(maestro, 8), px(maestro, 12)),
        )
        self.pack_propagate(False)
        self._botones: dict[str, ElementoNavegacion] = {}
        ttk.Label(self, text="SIMULACIÓN", style="NavHeading.TLabel").pack(
            anchor="w", pady=(0, 10)
        )
        for clave, texto, icono in self.SECCIONES:
            boton = ElementoNavegacion(
                self, texto, icono, lambda destino=clave: al_navegar(destino)
            )
            boton.pack(fill="x", pady=(0, px(self, 13)))
            self._botones[clave] = boton
        self._estado = tk.StringVar(self, value="Sistema listo")
        estado = ttk.Frame(self, style="Sidebar.TFrame")
        estado.pack(side="bottom", fill="x", pady=(8, 0))
        Icono(estado, "estado", "#1DCA92", fondo=NAVY, tamano=15).pack(
            side="left", padx=(0, 5)
        )
        # Con width=1 el texto no cambia el tamaño pedido ni recoloca la ventana.
        ttk.Label(estado, textvariable=self._estado, style="NavStatus.TLabel", width=1).pack(
            side="left", fill="x", expand=True
        )
        ElementoNavegacion(
            self, "Entorno", "entorno", al_mostrar_entorno
        ).pack(side="bottom", fill="x", pady=2)
        ttk.Label(self, text="SISTEMA", style="NavHeading.TLabel").pack(
            side="bottom", anchor="w", pady=(0, 5)
        )
        ttk.Frame(self, style="Sidebar.TFrame").pack(fill="both", expand=True)
        self.seleccionar("resumen")

    def seleccionar(self, clave: str) -> None:
        for nombre, boton in self._botones.items():
            boton.seleccionar(nombre == clave)

    def mostrar_estado(self, estado: str) -> None:
        if self._estado.get() != estado:
            self._estado.set(estado)


class VistaDesplazable(ttk.Frame):
    """Contenedor con desplazamiento vertical para pantallas pequeñas.

    Desde Tk 8.7, ``<MouseWheel>`` usa 120 unidades por muesca en todos los
    sistemas (antes, en macOS, 1 por línea). Desde Tk 9, el panel táctil envía
    ``<TouchpadScroll>``, con el desplazamiento vertical en los 16 bits bajos.
    """

    def __init__(self, maestro: ttk.Widget) -> None:
        super().__init__(maestro, style="App.TFrame")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._lienzo = tk.Canvas(
            self, background=FONDO, highlightthickness=0, borderwidth=0,
            width=1, height=1, yscrollincrement=1,
        )
        self._barra = ttk.Scrollbar(
            self, orient="vertical", command=self._lienzo.yview, style="Slim.Vertical.TScrollbar",
        )
        self._lienzo.configure(yscrollcommand=self._mostrar_barra)
        self._lienzo.grid(row=0, column=0, sticky="nsew")
        margen = px(self, 11)
        self.contenido = ttk.Frame(self._lienzo, style="App.TFrame", padding=margen)
        self._ventana = self._lienzo.create_window(
            (0, 0), window=self.contenido, anchor="nw"
        )
        self._ancho_contenido = 0
        self._posicion_contenido = -1
        self._desplazamiento: tuple[int, int] | None = None
        self._barra_visible = False
        self.contenido.bind("<Configure>", self._actualizar_desplazamiento)
        self._lienzo.bind("<Configure>", self._ajustar_ancho)
        self._activa = False
        self._pixeles_pendientes = 0.0
        self._temporizador_rueda: str | None = None
        self.bind_all("<MouseWheel>", self._al_girar_rueda, add="+")
        if tk.TkVersion >= 9:
            self.bind_all("<TouchpadScroll>", self._al_deslizar, add="+")

    def _actualizar_desplazamiento(self, _evento: tk.Event) -> None:
        tamano = (self._lienzo.winfo_width(), self.contenido.winfo_height())
        if tamano != self._desplazamiento:
            self._desplazamiento = tamano
            self._lienzo.configure(scrollregion=(0, 0, *tamano))

    def _ajustar_ancho(self, evento: tk.Event) -> None:
        ancho = min(max(1, evento.width - 2 * px(self, 12)), px(self, 1040))
        posicion = (evento.width - ancho) // 2
        if ancho != self._ancho_contenido:
            self._ancho_contenido = ancho
            self._lienzo.itemconfigure(self._ventana, width=ancho)
        if posicion != self._posicion_contenido:
            self._posicion_contenido = posicion
            self._lienzo.coords(self._ventana, posicion, 0)
        self._actualizar_desplazamiento(evento)

    def _mostrar_barra(self, inicio: str, fin: str) -> None:
        self._barra.set(inicio, fin)
        visible = float(inicio) > 0 or float(fin) < 1
        if visible and not self._barra_visible:
            self._barra.place(relx=1, relheight=1, anchor="ne")
        elif not visible and self._barra_visible:
            self._barra.place_forget()
        self._barra_visible = visible

    def _al_girar_rueda(self, evento: tk.Event) -> None:
        unidades = 120 if sys.platform == "win32" or tk.TkVersion >= 8.7 else 1
        self._desplazar(evento, -evento.delta / unidades * px(self, 40))

    def _al_deslizar(self, evento: tk.Event) -> None:
        vertical = evento.delta & 0xFFFF
        self._desplazar(evento, -(vertical - 0x10000 if vertical >= 0x8000 else vertical))

    def _desplazar(self, evento: tk.Event, pixeles: float) -> None:
        """Acumula el movimiento y lo aplica junto: el panel táctil envía ráfagas de eventos."""
        if not self._activa:
            return
        widget = self.winfo_containing(evento.x_root, evento.y_root)
        while widget is not None and widget is not self:
            widget = widget.master
        if widget is not self:
            return
        self._pixeles_pendientes += pixeles
        if self._temporizador_rueda is None:
            self._temporizador_rueda = self.after(15, self._aplicar_desplazamiento)

    def _aplicar_desplazamiento(self) -> None:
        self._temporizador_rueda = None
        pixeles = int(self._pixeles_pendientes)
        self._pixeles_pendientes -= pixeles
        if pixeles:
            self._lienzo.yview_scroll(pixeles, "units")

    def activar(self, activo: bool) -> None:
        self._activa = activo

    def volver_arriba(self) -> None:
        self._lienzo.yview_moveto(0)
