"""Protocolo de mensajes entre el proceso principal y los trabajadores.

Está en un módulo propio, sin dependencias, para que el productor
(``trabajador``) y los consumidores (``multiproceso``, ``monitor``) usen los
mismos nombres.

Todos los mensajes son diccionarios con tipos simples (serializables con
pickle) y un campo ``"tipo"``. Se envían **por lote**, nunca por viaje o descarga.

Principal → trabajador (``cola_tareas``):

- ``{"tipo": "lote", "id_lote": int, "inicio": int, "fin": int}``, con ``fin`` exclusivo.
- ``None``: centinela de fin de trabajo (se envía uno por trabajador).

Trabajador → principal (``cola_resultados``):

- ``listo``: ``trabajador, pid, t``
- ``lote_inicio``: ``trabajador, pid, id_lote, t``
- ``lote_fin``: ``trabajador, pid, id_lote, inicio, fin_real, dias, parcial,
  acumulador, t_inicio, t_fin``. ``acumulador`` es
  ``AcumuladorResultados.a_dict()`` del lote. ``parcial`` es ``True`` si se
  cortó por cancelación; solo cuentan días completos: ``fin_real - inicio == dias``.
- ``error``: ``trabajador, pid, id_lote`` (``None`` si fue fuera de un lote),
  ``mensaje, traceback``
- ``salida``: ``trabajador, pid, lotes, dias, motivo, t``, con ``motivo``
  ``"centinela"`` o ``"cancelado"``.

Las marcas ``t`` son ``time.perf_counter()``. Es el mismo reloj en todos los
procesos, así que se comparan con las del principal en el Gantt.
"""

from __future__ import annotations

from typing import Final

TIPO_LOTE: Final[str] = "lote"
TIPO_LISTO: Final[str] = "listo"
TIPO_LOTE_INICIO: Final[str] = "lote_inicio"
TIPO_LOTE_FIN: Final[str] = "lote_fin"
TIPO_ERROR: Final[str] = "error"
TIPO_SALIDA: Final[str] = "salida"

MOTIVO_CENTINELA: Final[str] = "centinela"
MOTIVO_CANCELADO: Final[str] = "cancelado"

#: Centinela de fin de trabajo en ``cola_tareas``.
CENTINELA: Final[None] = None
