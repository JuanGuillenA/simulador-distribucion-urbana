"""Función de entrada de los procesos trabajadores (sin GUI).

``trabajador_main`` está a nivel de módulo porque, con ``spawn``, el objetivo de
un proceso tiene que ser importable y sus argumentos serializables. Este módulo
no importa tkinter ni matplotlib, así los hijos arrancan rápido.

Protocolo de mensajes: ver ``distribucion.mensajes``.
"""

from __future__ import annotations

import os
from queue import Empty
import re
import sys
import time
import traceback
from typing import TYPE_CHECKING, Any, Final

from distribucion.constantes import TIMEOUT_TAREA_TRABAJADOR_S
from distribucion.mensajes import (
    MOTIVO_CANCELADO, MOTIVO_CENTINELA, TIPO_ERROR, TIPO_LISTO, TIPO_LOTE,
    TIPO_LOTE_FIN, TIPO_LOTE_INICIO, TIPO_SALIDA,
)
from distribucion.modelo import SimuladorJornada
from distribucion.resultados import AcumuladorResultados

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
    if valor is None or valor == "":
        return None
    coincidencia = re.fullmatch(r"(excepcion|salida):([0-9]+)", valor)
    if coincidencia is None:
        raise ValueError("P04_FALLO debe tener el formato 'excepcion:<lote>' o 'salida:<lote>'")
    modo = FALLO_EXCEPCION if coincidencia.group(1) == "excepcion" else FALLO_SALIDA_ABRUPTA
    return {"modo": modo, "trabajador": 0, "lote": int(coincidencia.group(2))}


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

    ``fallo`` se activa por ID de lote en cualquier trabajador que lo tome.
    ``trabajador`` se conserva por compatibilidad, sin restringir el disparo.
    """
    pid = os.getpid()
    id_lote_actual: int | None = None
    inicio_actual = 0
    fin_actual = 0
    cola_resultados.put({"tipo": TIPO_LISTO, "trabajador": id_trab, "pid": pid,
                         "t": time.perf_counter()})
    try:
        simulador = SimuladorJornada.desde_dict(caso_dict, params_dict)
        lotes = 0
        dias = 0
        motivo = MOTIVO_CENTINELA
        while True:
            try:
                tarea = cola_tareas.get(timeout=TIMEOUT_TAREA_TRABAJADOR_S)
            except Empty:
                if evento_cancelar.is_set():
                    motivo = MOTIVO_CANCELADO
                    break
                continue
            if tarea is None:
                if evento_cancelar.is_set():
                    motivo = MOTIVO_CANCELADO
                break
            if evento_cancelar.is_set():
                motivo = MOTIVO_CANCELADO
                break
            if not isinstance(tarea, dict) or tarea.get("tipo") != TIPO_LOTE:
                raise ValueError(f"tarea inválida: {tarea!r}")
            id_lote_actual = tarea["id_lote"]
            inicio_actual = tarea["inicio"]
            fin_actual = tarea["fin"]
            if not all(isinstance(v, int) for v in
                       (id_lote_actual, inicio_actual, fin_actual)):
                raise ValueError(f"lote inválido: {tarea!r}")
            t_inicio = time.perf_counter()
            cola_resultados.put({"tipo": TIPO_LOTE_INICIO, "trabajador": id_trab,
                                 "pid": pid, "id_lote": id_lote_actual, "t": t_inicio})
            if fallo is not None and id_lote_actual == fallo.get("lote"):
                if fallo.get("modo") == FALLO_EXCEPCION:
                    raise RuntimeError("Fallo simulado")
                if fallo.get("modo") == FALLO_SALIDA_ABRUPTA:
                    # Vaciar antes la cola: si el hilo alimentador muere a mitad de
                    # un envío deja tomado su candado y bloquea a los demás.
                    cola_resultados.close()
                    cola_resultados.join_thread()
                    os._exit(CODIGO_SALIDA_ABRUPTA)
            parcial = AcumuladorResultados.nuevo(simulador.caso.ids_vehiculos)
            fin_real = inicio_actual
            for id_dia in range(inicio_actual, fin_actual):
                if evento_cancelar.is_set():
                    motivo = MOTIVO_CANCELADO
                    break
                parcial.agregar(simulador.simular(id_dia))
                fin_real = id_dia + 1
            t_fin = time.perf_counter()
            cola_resultados.put({
                "tipo": TIPO_LOTE_FIN, "trabajador": id_trab, "pid": pid,
                "id_lote": id_lote_actual, "inicio": inicio_actual,
                "fin_real": fin_real, "dias": parcial.dias,
                "parcial": fin_real < fin_actual, "acumulador": parcial.a_dict(),
                "t_inicio": t_inicio, "t_fin": t_fin,
            })
            lotes += 1
            dias += parcial.dias
            id_lote_actual = None
            if motivo == MOTIVO_CANCELADO:
                break
        cola_resultados.put({
            "tipo": TIPO_SALIDA, "trabajador": id_trab, "pid": pid,
            "lotes": lotes, "dias": dias, "motivo": motivo,
            "t": time.perf_counter(),
        })
    except Exception as exc:
        cola_resultados.put({
            "tipo": TIPO_ERROR, "trabajador": id_trab, "pid": pid,
            "id_lote": id_lote_actual, "inicio": inicio_actual,
            "fin": fin_actual, "mensaje": str(exc),
            "traceback": traceback.format_exc(),
        })
        cola_resultados.close()
        cola_resultados.join_thread()
        sys.exit(1)
    cola_resultados.close()
    cola_resultados.join_thread()
