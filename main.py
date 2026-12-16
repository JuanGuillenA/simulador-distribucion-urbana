"""Punto de entrada de la aplicación: ``python main.py``.

La GUI se importa dentro de ``main()``. Con el método de inicio ``spawn`` cada
trabajador reimporta este módulo (como ``__mp_main__``); por eso aquí, a nivel
de módulo, no se importa tkinter, matplotlib ni nada de ``distribucion.gui``:
los hijos arrancan más rápido y no cargan la interfaz.
"""

from __future__ import annotations


def main() -> None:
    """Abre la ventana principal de la aplicación."""
    from distribucion.gui.app import AplicacionDistribucion  # import diferido (spawn)

    aplicacion = AplicacionDistribucion()
    aplicacion.mainloop()


if __name__ == "__main__":
    main()
