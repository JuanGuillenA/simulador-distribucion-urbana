"""Función de entrada de los procesos trabajadores (sin GUI).

``trabajador_main`` está a nivel de módulo porque, con ``spawn``, el objetivo de
un proceso tiene que ser importable y sus argumentos serializables. Este módulo
no importa tkinter ni matplotlib, así los hijos arrancan rápido.

Protocolo de mensajes: ver ``distribucion.mensajes``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from multiprocessing.queues import Queue
    from multiprocessing.synchronize import Event

# --------------------------------------------------------------------------
# Inyección de fallos (solo para pruebas y capturas de evidencia)
# --------------------------------------------------------------------------

#: Modo ``excepcion``: lanza ``RuntimeError("Fallo simulado")``.
FALLO_EXCEPCION: Final[str] = "excepcion"

#: Modo ``salida_abrupta``: ``os._exit(CODIGO_SALIDA_ABRUPTA)``.
FALLO_SALIDA_ABRUPTA: Final[str] = "salida_abrupta"

#: Código de salida de un fallo abrupto; el principal lo detecta con ``exitcode``.
CODIGO_SALIDA_ABRUPTA: Final[int] = 3


def fallo_desde_entorno(valor: str | None) -> dict[str, Any] | None:
    """Interpreta la variable de entorno ``P04_FALLO``.

    - ``None`` o ``""`` → ``None`` (sin fallos; es el caso normal).
    - ``"excepcion:2"`` → ``{"modo": "excepcion", "trabajador": 0, "lote": 2}``.
    - ``"salida:2"`` → ``{"modo": "salida_abrupta", "trabajador": 0, "lote": 2}``.

    Raises:
        ValueError: si el valor no tiene uno de esos formatos.
    """
    raise NotImplementedError("Fase 3")


def trabajador_main(
    id_trab: int,
    caso_dict: dict[str, Any],
    params_dict: dict[str, Any],
    cola_tareas: Queue[Any],
    cola_resultados: Queue[Any],
    evento_cancelar: Event,
    fallo: dict[str, Any] | None = None,
) -> None:
    """Bucle de un proceso trabajador (instrucciones, sección 5).

    1. Envía ``listo`` y crea su ``SimuladorJornada.desde_dict(caso_dict, params_dict)``.
    2. Toma tareas con ``cola_tareas.get(timeout=TIMEOUT_TAREA_TRABAJADOR_S)``,
       así nunca queda bloqueado indefinidamente. Si vence el plazo y el evento
       está activo, sale con motivo ``"cancelado"``.
    3. Con el centinela (``None``), sale con motivo ``"centinela"``. Si el
       evento está activo, descarta los lotes pendientes.
    4. Por cada lote: envía ``lote_inicio``; genera **localmente** los datos de
       cada día (``Random(semilla + id_dia)``) y consulta ``evento_cancelar``
       **entre jornadas**. Si se activa, corta y marca ``parcial=True`` (solo
       cuentan días completos). Al final envía **un** ``lote_fin`` con el
       acumulador del lote.
    5. Antes de salir envía ``salida``. Si hay una excepción, envía ``error``
       con el traceback y termina con ``sys.exit(1)``.

    ``fallo`` (pruebas y evidencias): ``{"modo", "trabajador", "lote"}``. Hay
    que decidir y documentar en la Fase 3 la semántica exacta: si dispara solo
    en el trabajador ``fallo["trabajador"]`` al tomar el lote
    ``id_lote == fallo["lote"]``, o en cualquier trabajador que tome ese lote.
    Con reparto dinámico ese lote puede tocarle a otro trabajador, así que la
    prueba debe ser determinista.
    """
    raise NotImplementedError("Fase 3")
