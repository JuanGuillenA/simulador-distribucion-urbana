"""Ayudantes compartidos por las pruebas (sin GUI)."""

from __future__ import annotations

from distribucion.ejecucion import Ejecucion, EstadoEjecucion


def ejecutar_sin_gui(ejecucion: Ejecucion, timeout: float = 60.0) -> EstadoEjecucion:
    """Ejecuta ``ejecucion`` sin GUI hasta que llegue a un estado terminal.

    Si está PREPARADA la inicia y luego llama a ``sondear()`` en bucle,
    esperando ``ejecucion.intervalo_sondeo_ms`` entre llamadas (en las pruebas
    sí se puede esperar entre sondeos). Si vence ``timeout``, llama a
    ``ejecucion.cerrar()`` para no dejar procesos vivos y lanza ``TimeoutError``.

    Returns:
        El estado final.
    """
    raise NotImplementedError("Fase 2")
