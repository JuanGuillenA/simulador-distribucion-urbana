"""Colores y estilos de la interfaz de escritorio."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from PIL import ImageTk

from distribucion.gui.dibujo import superficie


FONDO = "#EFF4F8"
BLANCO = "#FFFFFF"
TEXTO = "#172033"
SECUNDARIO = "#515D6B"
AZUL = "#245DE8"
BORDE = "#C8D4E5"
NAVY = "#111C2F"
NARANJA = "#F47230"  # entregas tardías
NARANJA_SUAVE = "#FFF5EE"
NARANJA_PISTA = "#FADCCB"
FUENTE_SISTEMA = "Helvetica Neue" if sys.platform == "darwin" else "Segoe UI"


def px(widget: tk.Misc, medida: int) -> int:
    """Convierte una medida lógica de 96 dpi a píxeles de Tk."""
    return round(medida * widget.winfo_fpixels("1i") / 96)


def _estilos_redondeados(raiz: tk.Tk, estilo: ttk.Style) -> None:
    """Usa imágenes de bordes elásticos y deja el texto y foco a cargo de ttk."""
    radio = px(raiz, 8)
    tamano = 2 * radio + 3
    grosor = max(1, px(raiz, 1))
    fotos: list[ImageTk.PhotoImage] = []

    def imagen(fondo: str, borde: str) -> str:
        foto = ImageTk.PhotoImage(
            superficie(tamano, tamano, radio, fondo, borde, grosor), master=raiz
        )
        fotos.append(foto)
        return str(foto)

    deshabilitado = imagen("#F1F4F8", "#DBE3EE")
    estilo.element_create(
        "Urban.field", "image", imagen(BLANCO, BORDE),
        ("disabled", deshabilitado), ("focus", imagen(BLANCO, AZUL)),
        border=radio, sticky="nsew",
    )
    estilo.layout("Field.TEntry", [
        ("Urban.field", {"sticky": "nsew", "children": [
            ("Entry.padding", {"sticky": "nsew", "children": [
                ("Entry.textarea", {"sticky": "nsew"}),
            ]}),
        ]}),
    ])
    estilo.configure(
        "Field.TEntry", padding=(px(raiz, 9), px(raiz, 8)),
        background=BLANCO, foreground=TEXTO, insertcolor=TEXTO,
    )
    estilo.map("Field.TEntry", foreground=[("disabled", SECUNDARIO)])
    for variante, relleno, texto, borde, activo in (
        ("primario", AZUL, BLANCO, AZUL, "#1C4FCF"),
        ("secundario", BLANCO, AZUL, AZUL, "#EAF1FF"),
        ("peligro", "#FFF1F0", "#AE261D", "#F3BEB9", "#FFE3E0"),
        ("sutil", BLANCO, TEXTO, BORDE, "#F2F6FC"),
    ):
        elemento = f"Urban.{variante}"
        nombre = f"{variante}.Rounded.TButton"
        estilo.element_create(
            elemento, "image", imagen(relleno, borde),
            ("disabled", deshabilitado), ("pressed", imagen(activo, borde)),
            ("active", imagen(activo, borde)), ("focus", imagen(activo, AZUL)),
            border=radio, sticky="nsew",
        )
        estilo.layout(nombre, [(elemento, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.label", {"sticky": "nsew"}),
            ]}),
        ]})])
        estilo.configure(nombre, background=BLANCO, foreground=texto, anchor="center",
                         font=(FUENTE_SISTEMA, 9, "bold" if variante == "primario" else "normal"))
        # El fondo se ve en las esquinas; el de «clam» es gris y cambia con el estado.
        estilo.map(nombre, background=[("disabled", BLANCO), ("active", BLANCO)],
                   foreground=[("disabled", SECUNDARIO)])
    # Tk identifica las imágenes por nombre, por lo que deben vivir con la raíz.
    raiz._imagenes_estilo_urban = fotos


def aplicar_estilo(raiz: tk.Tk) -> None:
    """Aplica una paleta clara con navegación oscura y controles legibles."""
    fuente = FUENTE_SISTEMA
    raiz.configure(bg=FONDO)
    estilo = ttk.Style(raiz)
    estilo.theme_use("clam")
    for nombre, fondo in (
        ("App", FONDO), ("Card", BLANCO), ("Metric", BLANCO),
        ("Sidebar", NAVY), ("Topbar", NAVY), ("Late", NARANJA_SUAVE),
    ):
        estilo.configure(f"{nombre}.TFrame", background=fondo)
    for nombre, fondo, color, tamano, peso in (
        ("Title", FONDO, TEXTO, 13, "bold"),
        ("Subtitle", FONDO, SECUNDARIO, 10, "normal"),
        ("Section", BLANCO, TEXTO, 11, "bold"),
        ("FieldLabel", BLANCO, SECUNDARIO, 9, "normal"),
        ("Hint", BLANCO, SECUNDARIO, 9, "normal"),
        ("Path", BLANCO, TEXTO, 9, "normal"),
        ("Eyebrow", BLANCO, SECUNDARIO, 8, "bold"),
        ("ProgressTitle", BLANCO, TEXTO, 10, "bold"),
        ("Time", BLANCO, SECUNDARIO, 9, "normal"),
        ("MetricLabel", BLANCO, SECUNDARIO, 9, "normal"),
        ("MetricValue", BLANCO, TEXTO, 14, "bold"),
        ("Verdict", BLANCO, TEXTO, 10, "bold"),
        ("LateName", NARANJA_SUAVE, TEXTO, 10, "bold"),
        ("LateValue", NARANJA_SUAVE, TEXTO, 18, "bold"),
        ("LateHint", NARANJA_SUAVE, SECUNDARIO, 9, "normal"),
        ("NavHeading", NAVY, "#8CA3C3", 8, "bold"),
        ("NavStatus", NAVY, "#A8E5C2", 9, "normal"),
    ):
        estilo.configure(
            f"{nombre}.TLabel", background=fondo, foreground=color,
            font=(fuente, tamano, peso),
        )
    _estilos_redondeados(raiz, estilo)
    estilo.layout("Slim.Vertical.TScrollbar", [
        ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            ("Vertical.Scrollbar.thumb", {"expand": True, "sticky": "ns"}),
        ]}),
    ])
    estilo.configure(
        "Slim.Vertical.TScrollbar", width=px(raiz, 7), gripcount=0,
        background="#B4C2D4", troughcolor=FONDO, bordercolor=FONDO,
        lightcolor="#B4C2D4", darkcolor="#B4C2D4",
    )
    for nombre, fondo, color, borde in (
        ("Primary", AZUL, BLANCO, AZUL),
        ("Secondary", BLANCO, AZUL, AZUL),
        ("Danger", "#FEF2F2", "#B42318", "#FECACA"),
        ("Subtle", BLANCO, TEXTO, BORDE),
    ):
        estilo.configure(
            f"{nombre}.TButton", background=fondo, foreground=color,
            bordercolor=borde, padding=(10, 7), font=(fuente, 9, "bold"),
        )
        estilo.map(
            f"{nombre}.TButton",
            background=[("disabled", "#E8EDF4"), ("active", "#E8F0FF")],
            foreground=[("disabled", "#9AA8BA")],
        )
    estilo.configure(
        "Data.Treeview", background=BLANCO, fieldbackground=BLANCO,
        foreground=TEXTO, rowheight=30, borderwidth=0, font=(fuente, 9),
    )
    estilo.configure(
        "Data.Treeview.Heading", background="#EDF3FA", foreground=SECUNDARIO,
        relief="flat", padding=(8, 8), font=(fuente, 9, "bold"),
    )
    estilo.map(
        "Data.Treeview", background=[("selected", "#DBEAFE")],
        foreground=[("selected", TEXTO)],
    )
