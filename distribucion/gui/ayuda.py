"""Explicaciones breves accesibles desde los iconos de información."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from distribucion.gui.estilo import BLANCO, FUENTE_SISTEMA, SECUNDARIO, TEXTO


def mostrar_ayuda(maestro: tk.Misc, titulo: str, explicacion: str) -> None:
    """Abre una ventana pequeña con una definición en lenguaje sencillo."""
    ventana = tk.Toplevel(maestro)
    ventana.title(titulo)
    ventana.resizable(False, False)
    ventana.configure(background=BLANCO)
    ventana.transient(maestro.winfo_toplevel())
    ventana.grab_set()
    contenido = ttk.Frame(ventana, style="Card.TFrame", padding=20)
    contenido.pack(fill="both", expand=True)
    tk.Label(
        contenido, text=titulo, bg=BLANCO, fg=TEXTO,
        font=(FUENTE_SISTEMA, 12, "bold"), anchor="w",
    ).pack(fill="x")
    tk.Label(
        contenido, text=explicacion, bg=BLANCO, fg=SECUNDARIO,
        font=(FUENTE_SISTEMA, 10), wraplength=320, justify="left", anchor="w",
    ).pack(fill="x", pady=(10, 16))
    ttk.Button(
        contenido, text="Entendido", style="Primary.TButton",
        command=ventana.destroy,
    ).pack(anchor="e")
    ventana.update_idletasks()
    ancho = max(360, ventana.winfo_reqwidth())
    alto = ventana.winfo_reqheight()
    raiz = maestro.winfo_toplevel()
    x = raiz.winfo_rootx() + (raiz.winfo_width() - ancho) // 2
    y = raiz.winfo_rooty() + (raiz.winfo_height() - alto) // 2
    ventana.geometry(f"{ancho}x{alto}+{x}+{y}")
    ventana.focus_set()


def activar_ayuda(widget: tk.Misc, titulo: str, explicacion: str) -> None:
    """Hace que un título o icono abra su explicación sin añadir otro control."""
    widget.configure(cursor="hand2")
    widget.bind(
        "<Button-1>", lambda _evento: mostrar_ayuda(widget, titulo, explicacion)
    )
