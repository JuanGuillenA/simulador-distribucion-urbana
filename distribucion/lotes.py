"""Partición de los N días en lotes de identificadores.

Ambos modos recorren los mismos lotes: el secuencial los consolida uno por uno
y el multiproceso los reparte entre los trabajadores.
"""

from __future__ import annotations

from typing import Any, NamedTuple


class Lote(NamedTuple):
    """Lote con los días ``[inicio, fin)`` (``fin`` exclusivo), identificado por ``id_lote``.

    Es una tupla, así que ``Lote(0, 0, 10) == (0, 0, 10)``.
    """

    id_lote: int
    inicio: int
    fin: int

    @property
    def dias(self) -> int:
        """Cantidad de días del lote: ``fin - inicio``."""
        raise NotImplementedError("Fase 1")

    def a_mensaje(self) -> dict[str, Any]:
        """Mensaje para ``cola_tareas``: ``{"tipo": "lote", "id_lote", "inicio", "fin"}``.

        El tipo es ``mensajes.TIPO_LOTE``.
        """
        raise NotImplementedError("Fase 1")


def generar_lotes(n: int, tamano: int) -> list[Lote]:
    """Divide los días de 0 a ``n - 1`` en lotes consecutivos de ``tamano`` días.

    Los ``id_lote`` empiezan en 0 y el último lote puede ser menor. Ejemplo:
    ``generar_lotes(23, 10) == [(0, 0, 10), (1, 10, 20), (2, 20, 23)]``.

    Raises:
        ValueError: si ``n < 1`` o ``tamano < 1``.
    """
    raise NotImplementedError("Fase 1")
