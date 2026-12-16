"""Partición de los N días en lotes de identificadores.

Ambos modos recorren los mismos lotes: el secuencial los consolida uno por uno
y el multiproceso los reparte entre los trabajadores.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from distribucion.mensajes import TIPO_LOTE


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
        return self.fin - self.inicio

    def a_mensaje(self) -> dict[str, Any]:
        """Mensaje para ``cola_tareas``: ``{"tipo": "lote", "id_lote", "inicio", "fin"}``.

        El tipo es ``mensajes.TIPO_LOTE``.
        """
        return {"tipo": TIPO_LOTE, "id_lote": self.id_lote, "inicio": self.inicio, "fin": self.fin}


def generar_lotes(n: int, tamano: int) -> list[Lote]:
    """Divide los días de 0 a ``n - 1`` en lotes consecutivos de ``tamano`` días.

    Los ``id_lote`` empiezan en 0 y el último lote puede ser menor. Ejemplo:
    ``generar_lotes(23, 10) == [(0, 0, 10), (1, 10, 20), (2, 20, 23)]``.

    Raises:
        ValueError: si ``n < 1`` o ``tamano < 1``.
    """
    for nombre, valor in (("n", n), ("tamano", tamano)):
        if not isinstance(valor, int) or isinstance(valor, bool) or valor < 1:
            raise ValueError(f"{nombre} debe ser un entero ≥ 1; se recibió {valor!r}")
    return [
        Lote(id_lote, inicio, min(inicio + tamano, n))
        for id_lote, inicio in enumerate(range(0, n, tamano))
    ]
