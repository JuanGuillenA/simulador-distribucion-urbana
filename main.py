"""Punto de entrada de la aplicación: ``python main.py``.

La GUI se importa dentro de ``main()``. Con el método de inicio ``spawn`` cada
trabajador reimporta este módulo (como ``__mp_main__``); por eso aquí, a nivel
de módulo, no se importa tkinter, matplotlib ni nada de ``distribucion.gui``:
los hijos arrancan más rápido y no cargan la interfaz.
"""

from __future__ import annotations

import sys


def _activar_dpi_de_windows() -> None:
    """Deja que Windows entregue píxeles físicos a Tk antes de crear la ventana."""
    if sys.platform != "win32":
        return
    from ctypes import c_void_p, windll
    from ctypes.wintypes import BOOL

    try:
        configurar = windll.user32.SetProcessDpiAwarenessContext
    except AttributeError:
        windll.user32.SetProcessDPIAware()
    else:
        configurar.argtypes = (c_void_p,)
        configurar.restype = BOOL
        configurar(c_void_p(-4))  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2


def main() -> None:
    """Abre la ventana principal de la aplicación."""
    _activar_dpi_de_windows()
    from distribucion.gui.app import AplicacionDistribucion  # import diferido (spawn)

    aplicacion = AplicacionDistribucion()
    aplicacion.mainloop()


if __name__ == "__main__":
    main()
