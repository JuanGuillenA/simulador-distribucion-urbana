"""Monitor de procesos en vivo y registro temporal de lotes (novedad).

Solo guarda datos; no tiene widgets. Lo alimenta ``EjecucionMultiproceso`` con
los mensajes ``listo``, ``lote_inicio``, ``lote_fin``, ``error`` y ``salida``.
Lo leen la tabla en vivo (``gui/panel_monitor.py``) y el Gantt
(``gui/panel_gantt.py``).

Todas las marcas de tiempo son ``perf_counter()`` absolutas (el mismo reloj en
todos los procesos). Para mostrarlas se restan de ``t0``.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import time
from typing import Any, Final

from distribucion.mensajes import (
    MOTIVO_CANCELADO, TIPO_ERROR, TIPO_LISTO, TIPO_LOTE_FIN, TIPO_LOTE_INICIO,
    TIPO_SALIDA,
)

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
        if self.estado == ESTADO_PROCESANDO and self.lote_actual is not None:
            return f"procesando lote {self.lote_actual}"
        return self.estado

    def tiempo_activo_s(self, t_actual: float) -> float | None:
        """Segundos desde ``t_creacion`` hasta ``t_salida``, o hasta ``t_actual`` si sigue vivo."""
        if self.t_creacion is None:
            return None
        return max(0.0, (self.t_salida if self.t_salida is not None else t_actual)
                   - self.t_creacion)

    def dias_por_segundo(self, t_actual: float) -> float | None:
        """``dias_completados / tiempo_activo_s``; ``None`` si aún no hay tiempo."""
        activo = self.tiempo_activo_s(t_actual)
        return self.dias_completados / activo if activo else None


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
        self._t0 = t0
        self._t_fin: float | None = None
        self._pid_principal = pid_principal
        self._lotes_despachados = 0
        self._trabajadores = [EstadoTrabajador(i) for i in range(num_trabajadores)]
        self._registros_lotes: list[RegistroLote] = []
        self._inicio_por_lote: dict[tuple[int, int], float] = {}

    def registrar_creacion(self, id_trabajador: int, pid: int, t_creacion: float) -> None:
        """Anota el PID y el ``perf_counter`` del ``start()`` de un trabajador."""
        estado = self._trabajadores[id_trabajador]
        estado.pid = pid
        estado.t_creacion = t_creacion

    def registrar_despacho(self, cantidad: int) -> None:
        """Suma lotes enviados a ``cola_tareas`` (fila del proceso principal)."""
        self._lotes_despachados += cantidad

    def procesar_mensaje(self, mensaje: dict[str, Any]) -> None:
        """Actualiza estados y registros con un mensaje del protocolo."""
        tipo = mensaje["tipo"]
        id_trab = mensaje["trabajador"]
        estado = self._trabajadores[id_trab]
        if tipo == TIPO_LISTO:
            estado.pid = mensaje["pid"]
            estado.t_listo = mensaje["t"]
            estado.estado = ESTADO_LISTO
        elif tipo == TIPO_LOTE_INICIO:
            id_lote = mensaje["id_lote"]
            estado.estado = ESTADO_PROCESANDO
            estado.lote_actual = id_lote
            self._inicio_por_lote[id_trab, id_lote] = mensaje["t"]
        elif tipo == TIPO_LOTE_FIN:
            id_lote = mensaje["id_lote"]
            t_inicio = mensaje["t_inicio"]
            t_fin = mensaje["t_fin"]
            estado.estado = ESTADO_ESPERANDO
            estado.lote_actual = None
            estado.lotes_completados += 1
            estado.dias_completados += mensaje["dias"]
            estado.tiempo_computo_s += max(0.0, t_fin - t_inicio)
            self._registros_lotes.append(RegistroLote(
                id_lote=id_lote, trabajador=id_trab, pid=mensaje["pid"],
                inicio=mensaje["inicio"], fin=mensaje["fin_real"],
                dias=mensaje["dias"],
                estado=LOTE_PARCIAL if mensaje["parcial"] else LOTE_COMPLETO,
                t_inicio=t_inicio, t_fin=t_fin,
            ))
            self._inicio_por_lote.pop((id_trab, id_lote), None)
        elif tipo == TIPO_ERROR:
            estado.estado = ESTADO_ERROR
            id_lote = mensaje.get("id_lote")
            if id_lote is not None:
                t_inicio = self._inicio_por_lote.pop(
                    (id_trab, id_lote), time.perf_counter()
                )
                t_fin = time.perf_counter()
                self._registros_lotes.append(RegistroLote(
                    id_lote=id_lote, trabajador=id_trab, pid=mensaje["pid"],
                    inicio=mensaje.get("inicio", 0), fin=mensaje.get("inicio", 0),
                    dias=0, estado=LOTE_ERROR, t_inicio=t_inicio, t_fin=t_fin,
                ))
            estado.lote_actual = None
        elif tipo == TIPO_SALIDA:
            estado.t_salida = mensaje["t"]
            estado.motivo_salida = mensaje["motivo"]
            estado.lote_actual = None
            estado.estado = (
                ESTADO_CANCELADO if mensaje["motivo"] == MOTIVO_CANCELADO
                else ESTADO_FINALIZADO
            )
        else:
            raise ValueError(f"tipo de mensaje desconocido: {tipo!r}")

    def registrar_exitcode(self, id_trabajador: int, exitcode: int | None) -> None:
        """Anota el ``exitcode`` después del ``join()``."""
        estado = self._trabajadores[id_trabajador]
        estado.exitcode = exitcode
        if exitcode != 0 or estado.t_salida is None:
            estado.estado = ESTADO_ERROR
            if estado.lote_actual is not None:
                id_lote = estado.lote_actual
                t_inicio = self._inicio_por_lote.pop(
                    (id_trabajador, id_lote), time.perf_counter()
                )
                self._registros_lotes.append(RegistroLote(
                    id_lote=id_lote, trabajador=id_trabajador, pid=estado.pid or 0,
                    inicio=0, fin=0, dias=0, estado=LOTE_ERROR,
                    t_inicio=t_inicio, t_fin=time.perf_counter(),
                ))
                estado.lote_actual = None

    def registrar_fin(self, t_fin: float) -> None:
        """Anota el ``t_fin`` total de la ejecución (línea vertical del Gantt)."""
        self._t_fin = t_fin

    @property
    def t0(self) -> float:
        """Origen de la línea de tiempo."""
        return self._t0

    @property
    def t_fin(self) -> float | None:
        """Fin total de la ejecución, o ``None`` si no terminó."""
        return self._t_fin

    @property
    def pid_principal(self) -> int:
        """PID del proceso principal (su fila en el monitor)."""
        return self._pid_principal

    @property
    def lotes_despachados(self) -> int:
        """Lotes enviados a ``cola_tareas`` hasta ahora."""
        return self._lotes_despachados

    @property
    def trabajadores(self) -> list[EstadoTrabajador]:
        """Estados de los trabajadores, ordenados por id."""
        return self._trabajadores.copy()

    @property
    def registros_lotes(self) -> list[RegistroLote]:
        """Lotes terminados (completos, parciales o con error), en orden de llegada."""
        return self._registros_lotes.copy()

    def resumen(self) -> ResumenGantt:
        """Calcula arranque, utilización, balance de carga y tiempo de coordinación y cierre."""
        arranques = [
            t.t_listo - t.t_creacion for t in self._trabajadores
            if t.t_listo is not None and t.t_creacion is not None
        ]
        duracion = self._t_fin - self._t0 if self._t_fin is not None else 0.0
        utilizacion_por_trabajador = {
            t.id_trabajador: t.tiempo_computo_s / duracion if duracion > 0 else 0.0
            for t in self._trabajadores
        }
        utilizaciones = list(utilizacion_por_trabajador.values())
        ultimo_lote = max((lote.t_fin for lote in self._registros_lotes), default=None)
        return ResumenGantt(
            arranque_promedio_s=sum(arranques) / len(arranques) if arranques else None,
            utilizacion_por_trabajador=utilizacion_por_trabajador,
            utilizacion_promedio=(
                sum(utilizaciones) / len(utilizaciones) if utilizaciones and duracion > 0
                else None
            ),
            lotes_por_trabajador={
                t.id_trabajador: t.lotes_completados for t in self._trabajadores
            },
            coordinacion_cierre_s=(
                max(0.0, self._t_fin - ultimo_lote)
                if self._t_fin is not None and ultimo_lote is not None else None
            ),
        )

    def exportar_lotes_csv(self, ruta: Path) -> None:
        """Escribe la línea de tiempo en CSV con las columnas ``COLUMNAS_CSV_LOTES``."""
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with ruta.open("w", newline="", encoding="utf-8") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_CSV_LOTES)
            escritor.writeheader()
            for lote in self._registros_lotes:
                escritor.writerow({
                    "id_lote": lote.id_lote, "trabajador": lote.trabajador,
                    "pid": lote.pid, "inicio": lote.inicio, "fin": lote.fin,
                    "dias": lote.dias, "estado": lote.estado,
                    "t_inicio": lote.t_inicio - self._t0,
                    "t_fin": lote.t_fin - self._t0,
                })
