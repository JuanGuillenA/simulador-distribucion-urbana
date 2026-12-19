"""Tarjetas redondeadas e iconos de línea usados por toda la interfaz."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from PIL import Image, ImageDraw, ImageTk

from distribucion.gui.dibujo import superficie
from distribucion.gui.estilo import AZUL, BLANCO, FONDO, px


def imagen_icono(nombre: str, color: str, tamano: int) -> Image.Image:
    """Traza los iconos a 4× y los reduce al tamaño físico de la pantalla."""
    imagen = Image.new("RGBA", (tamano * 4, tamano * 4))
    dibujo = ImageDraw.Draw(imagen)
    escala = tamano * 4 / 24

    def punto(a: float, b: float) -> tuple[int, int]:
        return round(a * escala), round(b * escala)

    def linea(*coordenadas: float, grosor: float = 1.8) -> None:
        puntos = [punto(coordenadas[i], coordenadas[i + 1])
                  for i in range(0, len(coordenadas), 2)]
        dibujo.line(puntos, fill=color, width=max(1, round(grosor * escala)), joint="curve")

    def caja(a: float, b: float, c: float, d: float, grosor: float = 1.8) -> None:
        dibujo.rounded_rectangle(
            (*punto(a, b), *punto(c, d)), radius=escala, outline=color,
            width=max(1, round(grosor * escala)),
        )

    def ovalo(a: float, b: float, c: float, d: float) -> None:
        dibujo.ellipse((*punto(a, b), *punto(c, d)), outline=color,
                       width=max(1, round(1.8 * escala)))

    if nombre == "logo":
        for cx, cy in ((7, 16), (17, 16), (12, 7)):
            linea(cx, cy - 5, cx + 5, cy - 2, cx + 5, cy + 3, cx, cy + 6,
                  cx - 5, cy + 3, cx - 5, cy - 2, cx, cy - 5)
            linea(cx - 5, cy - 2, cx, cy + 1, cx + 5, cy - 2)
            linea(cx, cy + 1, cx, cy + 6)
    elif nombre == "resumen":
        for a, b, c, d in ((3, 3, 10, 10), (14, 3, 21, 10),
                           (3, 14, 10, 21), (14, 14, 21, 21)):
            caja(a, b, c, d)
    elif nombre == "procesos":
        caja(6, 6, 18, 18)
        caja(10, 10, 14, 14, 1.3)
        for v in (9, 15):
            linea(v, 3, v, 6)
            linea(v, 18, v, 21)
            linea(3, v, 6, v)
            linea(18, v, 21, v)
    elif nombre == "gantt":
        linea(4, 3, 4, 21, 21, 21)
        linea(8, 7, 15, 7)
        linea(8, 12, 20, 12)
        linea(8, 17, 17, 17)
    elif nombre == "comparacion":
        linea(3, 20, 3, 16, 7, 16, 7, 20)
        linea(10, 20, 10, 12, 14, 12, 14, 20)
        linea(17, 20, 17, 8, 21, 8, 21, 20)
        linea(3, 12, 9, 8, 14, 10, 21, 3)
    elif nombre == "registro":
        linea(6, 3, 15, 3, 19, 7, 19, 21, 6, 21, 6, 3)
        linea(15, 3, 15, 7, 19, 7)
        linea(9, 11, 16, 11)
        linea(9, 15, 16, 15)
    elif nombre == "entorno":
        caja(3, 4, 21, 17)
        linea(12, 17, 12, 21)
        linea(8, 21, 16, 21)
    elif nombre == "estado":
        ovalo(3, 3, 21, 21)
        linea(8, 12, 11, 15, 16, 9)
    elif nombre == "ajustes":
        linea(10, 2, 14, 2, 15, 5, 17, 6, 20, 5, 22, 9, 20, 11, 20, 13,
              22, 15, 20, 19, 17, 18, 15, 19, 14, 22, 10, 22, 9, 19,
              7, 18, 4, 19, 2, 15, 4, 13, 4, 11, 2, 9, 4, 5, 7, 6, 9, 5, 10, 2)
        ovalo(9, 9, 15, 15)
    elif nombre == "configuracion":
        for v, centro in ((5, 8), (12, 16), (19, 10)):
            linea(3, v, centro - 2, v)
            linea(centro + 2, v, 21, v)
            linea(centro, v - 2, centro, v + 2)
    elif nombre == "entregas":
        linea(12, 2, 21, 7, 21, 17, 12, 22, 3, 17, 3, 7, 12, 2)
        linea(3, 7, 12, 12, 21, 7)
        linea(12, 12, 12, 22)
    elif nombre == "jornadas":
        caja(3, 5, 21, 21)
        linea(7, 2, 7, 8)
        linea(17, 2, 17, 8)
        linea(3, 10, 21, 10)
        linea(8, 15, 11, 18, 16, 13)
    elif nombre == "retraso":
        ovalo(3, 3, 21, 21)
        linea(12, 7, 12, 12, 9, 15)
    elif nombre == "costo":
        linea(4, 5, 18, 5, 18, 9)
        linea(4, 5, 4, 19, 20, 19, 20, 10, 4, 10)
        caja(15, 12, 21, 16, 1.2)
    elif nombre == "ejecutar":
        dibujo.rounded_rectangle((*punto(1, 1), *punto(22, 22)), radius=4 * escala, fill=color)
        dibujo.polygon((punto(8, 6), punto(18, 12), punto(8, 18)), fill=BLANCO)

    return imagen.resize((tamano, tamano), Image.Resampling.LANCZOS)


class Icono(tk.Canvas):
    """Icono de línea con fondo igual al contenedor."""

    def __init__(
        self, maestro: tk.Misc, nombre: str, color: str,
        fondo: str = BLANCO, tamano: int = 19,
    ) -> None:
        lado = px(maestro, tamano)
        super().__init__(
            maestro, width=lado, height=lado, bg=fondo,
            highlightthickness=0, borderwidth=0,
        )
        self._foto = ImageTk.PhotoImage(imagen_icono(nombre, color, lado), master=self)
        self.create_image(0, 0, image=self._foto, anchor="nw")


class TarjetaRedondeada(tk.Frame):
    """Superficie blanca redondeada con un frame interior adaptable."""

    def __init__(
        self, maestro: tk.Misc, fondo: str = FONDO,
        color: str = BLANCO, radio: int = 12, margen: int = 8, expandir: bool = False,
        estilo: str = "Card.TFrame",
    ) -> None:
        super().__init__(maestro, bg=fondo, highlightthickness=0, borderwidth=0)
        self._color = color
        self._radio = px(maestro, radio)
        self._tamano_dibujado: tuple[int, int] | None = None
        relleno = px(maestro, margen)
        self._lienzo = tk.Canvas(
            self, bg=fondo, highlightthickness=0, borderwidth=0, width=1, height=1,
        )
        self._lienzo.place(relwidth=1, relheight=1)
        self._fondo = self._lienzo.create_image(0, 0, anchor="nw")
        self._lienzo.bind("<Configure>", self._dibujar_fondo)

        # El contenido determina la altura desde el primer cálculo de geometría.
        # El lienzo solo pinta el fondo y no interviene en ese cálculo.
        self.interior = ttk.Frame(self, style=estilo)
        self.interior.pack(fill="both", expand=True, padx=relleno, pady=relleno)
        if expandir:
            self.pack_propagate(False)

    def _dibujar_fondo(self, evento: tk.Event) -> None:
        tamano = (evento.width, evento.height)
        if tamano == self._tamano_dibujado or min(tamano) < 2:
            return
        self._tamano_dibujado = tamano
        self._foto = ImageTk.PhotoImage(
            superficie(evento.width, evento.height, self._radio, self._color),
            master=self._lienzo,
        )
        self._lienzo.itemconfigure(self._fondo, image=self._foto)


class BotonRedondeado(ttk.Button):
    """Botón nativo con fondo redondeado y activación por teclado."""

    def __init__(
        self, maestro: tk.Misc, texto: str, comando: Callable[[], None],
        variante: str = "primario", alto: int = 32, ejecutar: bool = False,
    ) -> None:
        super().__init__(
            maestro, text=texto, command=comando, style=f"{variante}.Rounded.TButton",
            padding=(px(maestro, 9), px(maestro, (alto - 16) // 2)),
            cursor="hand2", takefocus=True,
        )
        if ejecutar:
            lado = px(maestro, 12)
            self._iconos = [
                ImageTk.PhotoImage(imagen_icono("ejecutar", color, lado), master=self)
                for color in ("#51A2F3", "#91A3B8")
            ]
            self.configure(
                text=f" {texto}", compound="left",
                image=(self._iconos[0], "disabled", self._iconos[1]),
            )
        self.bind("<Return>", lambda _evento: self.invoke())

    def establecer_estado(self, activo: bool) -> None:
        self.state(["!disabled"] if activo else ["disabled"])
        self.configure(cursor="hand2" if activo else "arrow")


class BarraRedondeada(tk.Canvas):
    """Barra delgada con extremos suaves y sin biseles del tema de Tk."""

    def __init__(
        self, maestro: tk.Misc, color: str = AZUL, pista: str = "#DFE6EF",
        fondo: str = BLANCO,
    ) -> None:
        super().__init__(
            maestro, width=1, height=px(maestro, 7), bg=fondo,
            highlightthickness=0, borderwidth=0,
        )
        self._color = color
        self._color_pista = pista
        self._valor = 0.0
        self._tamano_avance: tuple[int, int] | None = None
        self._pista = self.create_image(0, 0, anchor="nw")
        self._avance = self.create_image(0, 0, anchor="nw")
        self.bind("<Configure>", self._redimensionar)

    def establecer(self, porcentaje: float) -> None:
        valor = min(100.0, max(0.0, porcentaje))
        if valor == self._valor:
            return
        self._valor = valor
        self._dibujar_avance()

    def _redimensionar(self, evento: tk.Event) -> None:
        self._foto_pista = ImageTk.PhotoImage(
            superficie(evento.width, evento.height, evento.height // 2, self._color_pista),
            master=self,
        )
        self.itemconfigure(self._pista, image=self._foto_pista)
        self._dibujar_avance()

    def _dibujar_avance(self) -> None:
        ancho = round(self.winfo_width() * self._valor / 100)
        alto = self.winfo_height()
        if (ancho, alto) == self._tamano_avance:
            return
        self._tamano_avance = (ancho, alto)
        if ancho and alto > 1:
            self._foto_avance = ImageTk.PhotoImage(
                superficie(ancho, alto, alto // 2, self._color), master=self,
            )
            self.itemconfigure(self._avance, image=self._foto_avance)
        else:
            self.itemconfigure(self._avance, image="")
