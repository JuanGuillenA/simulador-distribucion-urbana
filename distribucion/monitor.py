"""Monitor de procesos en vivo y registro temporal de lotes (novedad).

Solo guarda datos; no tiene widgets. Lo alimenta ``EjecucionMultiproceso`` con
los mensajes ``listo``, ``lote_inicio``, ``lote_fin``, ``error`` y ``salida``.
Lo leen la tabla en vivo (``gui/panel_monitor.py``) y el Gantt
(``gui/panel_gantt.py``).

Todas las marcas de tiempo son ``perf_counter()`` absolutas (el mismo reloj en
todos los procesos). Para mostrarlas se restan de ``t0``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

# Estados de un trabajador en la tabla en vivo.
ESTADO_INICIANDO: Final[str] = "iniciando"
ESTADO_LISTO: Final[str] = "listo"
ESTADO_PROCESANDO: Final[str] = "procesando"  # se muestra «procesando lote k»
ESTADO_ESPERANDO: Final[str] = "esperando"
ESTADO_FINALIZADO: Final[str] = "finalizado"
ESTADO_CANCELADO: Final[str] = "cancelado"
ESTADO_ERROR: Final[str] = "error"

# Estado de un lote en el Gantt y en ``resultados/lotes/<id>.csv``.
LOTE_COMPLETO: Final[str] = "completo"  # barra azul
LOTE_PARCIAL: Final[str] = "parcial"  # barra naranja (cortado por cancelación)
LOTE_ERROR: Final[str] = "error"  # barra roja

#: Columnas de ``resultados/lotes/<id_ejecucion>.csv``.
COLUMNAS_CSV_LOTES: Final[tuple[str, ...]] = (
    "id_lote", "trabajador", "pid", "inicio", "fin", "dias", "estado", "t_inicio", "t_fin",
)


@dataclass(slots=True)
class EstadoTrabajador:
    """Estado en vivo de un trabajador (una fila del monitor)."""

    id_trabajador: int
    pid: int | None = None
    estado: str = ESTADO_INICIANDO
    lote_actual: int | None = None
    lotes_completados: int = 0
    dias_completados: int = 0
    tiempo_computo_s: float = 0.0
    t_creacion: float | None = None
    t_listo: float | None = None
    t_salida: float | None = None
    motivo_salida: str | None = None
    exitcode: int | None = None

    def texto_estado(self) -> str:
        """Texto para la tabla, p. ej. ``"procesando lote 7"`` o ``"finalizado"``."""
        raise NotImplementedError("Fase 3")

    def tiempo_activo_s(self, t_actual: float) -> float | None:
        """Segundos desde ``t_creacion`` hasta ``t_salida``, o hasta ``t_actual`` si sigue vivo."""
        raise NotImplementedError("Fase 3")

    def dias_por_segundo(self, t_actual: float) -> float | None:
        """``dias_completados / tiempo_activo_s``; ``None`` si aún no hay tiempo."""
        raise NotImplementedError("Fase 3")


@dataclass(frozen=True, slots=True)
class RegistroLote:
    """Un lote en la línea de tiempo: una barra del Gantt y una fila del CSV de lotes.

    ``fin`` es el ``fin_real`` exclusivo (menor que el planificado si fue parcial).
    """

    id_lote: int
    trabajador: int
    pid: int
    inicio: int
    fin: int
    dias: int
    estado: str
    t_inicio: float
    t_fin: float


@dataclass(frozen=True)
class ResumenGantt:
    """Resumen que se muestra bajo el Gantt (sirve para la pregunta 4 del análisis).

    Atributos:
        arranque_promedio_s: promedio de ``t_listo - t_creacion`` (spawn + imports).
        utilizacion_por_trabajador: ``id → cómputo / (t_fin - t0)`` de la ejecución.
        utilizacion_promedio: promedio de las anteriores.
        lotes_por_trabajador: ``id → lotes procesados`` (balance de carga).
        coordinacion_cierre_s: tiempo desde el último ``lote_fin`` hasta ``t_fin``.
    """

    arranque_promedio_s: float | None
    utilizacion_por_trabajador: dict[int, float]
    utilizacion_promedio: float | None
    lotes_por_trabajador: dict[int, int]
    coordinacion_cierre_s: float | None


class MonitorProcesos:
    """Estado en vivo de cada trabajador y registro temporal de lotes."""

    def __init__(self, t0: float, pid_principal: int, num_trabajadores: int) -> None:
        """Crea un ``EstadoTrabajador`` por trabajador, en estado «iniciando»."""
        raise NotImplementedError("Fase 3")

    def registrar_creacion(self, id_trabajador: int, pid: int, t_creacion: float) -> None:
        """Anota el PID y el ``perf_counter`` del ``start()`` de un trabajador."""
        raise NotImplementedError("Fase 3")

    def registrar_despacho(self, cantidad: int) -> None:
        """Suma lotes enviados a ``cola_tareas`` (fila del proceso principal)."""
        raise NotImplementedError("Fase 3")

    def procesar_mensaje(self, mensaje: dict[str, Any]) -> None:
        """Actualiza estados y registros con un mensaje del protocolo."""
        raise NotImplementedError("Fase 3")

    def registrar_exitcode(self, id_trabajador: int, exitcode: int | None) -> None:
        """Anota el ``exitcode`` después del ``join()``."""
        raise NotImplementedError("Fase 3")

    def registrar_fin(self, t_fin: float) -> None:
        """Anota el ``t_fin`` total de la ejecución (línea vertical del Gantt)."""
        raise NotImplementedError("Fase 3")

    @property
    def t0(self) -> float:
        """Origen de la línea de tiempo."""
        raise NotImplementedError("Fase 3")

    @property
    def t_fin(self) -> float | None:
        """Fin total de la ejecución, o ``None`` si no terminó."""
        raise NotImplementedError("Fase 3")

    @property
    def pid_principal(self) -> int:
        """PID del proceso principal (su fila en el monitor)."""
        raise NotImplementedError("Fase 3")

    @property
    def lotes_despachados(self) -> int:
        """Lotes enviados a ``cola_tareas`` hasta ahora."""
        raise NotImplementedError("Fase 3")

    @property
    def trabajadores(self) -> list[EstadoTrabajador]:
        """Estados de los trabajadores, ordenados por id."""
        raise NotImplementedError("Fase 3")

    @property
    def registros_lotes(self) -> list[RegistroLote]:
        """Lotes terminados (completos, parciales o con error), en orden de llegada."""
        raise NotImplementedError("Fase 3")

    def resumen(self) -> ResumenGantt:
        """Calcula arranque, utilización, balance de carga y tiempo de coordinación y cierre."""
        raise NotImplementedError("Fase 3")

    def exportar_lotes_csv(self, ruta: Path) -> None:
        """Escribe la línea de tiempo en CSV con las columnas ``COLUMNAS_CSV_LOTES``."""
        raise NotImplementedError("Fase 3")
