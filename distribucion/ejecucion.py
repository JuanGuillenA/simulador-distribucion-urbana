"""Interfaz común de una ejecución (secuencial o multiproceso) y sus tipos.

La GUI solo conoce ``Ejecucion``: no distingue el modo al sondear, cancelar o
cerrar. Uso típico desde Tk:

.. code-block:: python

    ejecucion.iniciar()

    def paso() -> None:
        if ejecucion.sondear():
            raiz.after(ejecucion.intervalo_sondeo_ms, paso)
        else:
            mostrar(ejecucion.resumen())

    paso()

Sin dependencias de GUI.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Final

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.constantes import TIMEOUT_CIERRE_S
from distribucion.resultados import AcumuladorResultados, Indicadores


class EstadoEjecucion(Enum):
    """Ciclo de vida: PREPARADA → EN_CURSO → (CANCELANDO →) estado terminal.

    Los estados terminales son COMPLETADA, CANCELADA y FALLIDA. El valor es el
    texto que se muestra en la GUI y se guarda en el CSV.
    """

    PREPARADA = "preparada"
    EN_CURSO = "en curso"
    CANCELANDO = "cancelando"
    COMPLETADA = "completada"
    CANCELADA = "cancelada"
    FALLIDA = "fallida"


#: Estados en los que la ejecución ya terminó y no hay que volver a sondear.
ESTADOS_TERMINALES: Final[frozenset[EstadoEjecucion]] = frozenset(
    {EstadoEjecucion.COMPLETADA, EstadoEjecucion.CANCELADA, EstadoEjecucion.FALLIDA}
)


class ModoEjecucion(Enum):
    """Modo de ejecución. El valor es el texto del CSV."""

    SECUENCIAL = "secuencial"
    MULTIPROCESO = "multiproceso"


@dataclass(frozen=True)
class ResumenEjecucion:
    """Datos de una ejecución terminada.

    Lo usan la pestaña Resultados, la pestaña Comparación y el CSV de
    experimentos.

    Atributos:
        id_ejecucion: identificador único (ver ``generar_id_ejecucion``).
        fecha_hora: inicio de la ejecución, ISO 8601 en hora local.
        modo: secuencial o multiproceso.
        trabajadores: trabajadores efectivos (0 = no aplica, secuencial).
        parametros: parámetros usados.
        estado: estado terminal.
        dias_completados: jornadas completas consolidadas.
        segundos: tiempo medido con ``perf_counter`` (ver instrucciones, sección 9).
        acumulador: enteros consolidados.
        indicadores: calculados a partir de ``acumulador``.
        errores: mensajes de error comprensibles. Los tracebacks van al Registro.
        pid_principal: PID del proceso principal.
        pids_trabajadores: PID de cada trabajador (vacío en secuencial).
        metodo_inicio: ``"spawn"`` en multiproceso, ``"no aplica"`` en secuencial.
        intervalo_sondeo_ms: intervalo con que la GUI llamó a ``sondear()``.
        arranque_promedio_s: promedio de ``t_listo - t_creacion`` (solo multiproceso).
        utilizacion_promedio: promedio de cómputo / tiempo total (solo multiproceso).
    """

    id_ejecucion: str
    fecha_hora: str
    modo: ModoEjecucion
    trabajadores: int
    parametros: ParametrosEjecucion
    estado: EstadoEjecucion
    dias_completados: int
    segundos: float
    acumulador: AcumuladorResultados
    indicadores: Indicadores
    errores: tuple[str, ...]
    pid_principal: int
    pids_trabajadores: tuple[int, ...]
    metodo_inicio: str
    intervalo_sondeo_ms: int
    arranque_promedio_s: float | None = None
    utilizacion_promedio: float | None = None


def generar_id_ejecucion(
    modo: ModoEjecucion, trabajadores: int, instante: datetime | None = None
) -> str:
    """Identificador legible y único, p. ej. ``"20261216-153045-123-mp2"`` o ``"…-sec"``.

    Se usa como nombre de ``resultados/gantt/<id>.png`` y
    ``resultados/lotes/<id>.csv``.
    """
    raise NotImplementedError("Fase 2")


class Ejecucion(ABC):
    """Interfaz común que usa la GUI para cualquier modo.

    Reglas para las subclases:

    - ``iniciar()`` toma ``t0 = perf_counter()`` **antes** de preparar lotes o
      crear procesos. ``t_fin`` se toma después de consolidar y, en
      multiproceso, de cerrar procesos y colas.
    - ``sondear()`` nunca bloquea mucho tiempo: hace un poco de trabajo y
      devuelve el control a Tk.
    - Ninguna clase de ejecución toca widgets. Los mensajes para la pestaña
      Registro se acumulan y la GUI los recoge con ``extraer_registro()``.
    """

    #: Modo de la subclase.
    modo: ModoEjecucion

    def __init__(self, caso: CasoDistribucion, parametros: ParametrosEjecucion) -> None:
        """Estado común inicial.

        Guarda ``caso`` y ``parametros``; deja el estado en PREPARADA, un
        acumulador vacío con los vehículos del caso, la lista de errores
        vacía, el cronómetro sin iniciar (``t0`` y ``t_fin`` en ``None``) y el
        registro pendiente vacío.
        """
        raise NotImplementedError("Fase 2")

    # ---- operaciones (cada modo las implementa) ----------------------------

    @abstractmethod
    def iniciar(self) -> None:
        """Pasa de PREPARADA a EN_CURSO e inicia el cronómetro.

        Raises:
            RuntimeError: si la ejecución no está PREPARADA (no hay reinicios).
        """

    @abstractmethod
    def sondear(self) -> bool:
        """Avanza la ejecución un paso corto, sin bloquear la GUI.

        Returns:
            ``True`` si hay que volver a llamarlo; ``False`` cuando la
            ejecución llegó a un estado terminal.
        """

    @abstractmethod
    def cancelar(self) -> None:
        """Pide una cancelación cooperativa.

        El estado pasa a CANCELANDO y luego a CANCELADA en un sondeo
        posterior. Conserva los días completos ya calculados. No hace nada si
        la ejecución ya terminó.
        """

    @abstractmethod
    def cerrar(self, timeout: float = TIMEOUT_CIERRE_S) -> list[int]:
        """Cierre ordenado (botón de cerrar ventana).

        Si la ejecución sigue activa, la cancela y sondea hasta que termine o
        venza ``timeout``.

        Returns:
            PID de los procesos que siguen vivos. Debe quedar vacía.
        """

    @property
    @abstractmethod
    def intervalo_sondeo_ms(self) -> int:
        """Milisegundos que la GUI espera entre llamadas a ``sondear()``."""

    @property
    @abstractmethod
    def trabajadores(self) -> int:
        """Número de procesos trabajadores (0 = no aplica)."""

    # ---- consultas comunes --------------------------------------------------

    @property
    def estado(self) -> EstadoEjecucion:
        """Estado actual."""
        raise NotImplementedError("Fase 2")

    @property
    def terminada(self) -> bool:
        """``True`` si el estado está en ``ESTADOS_TERMINALES``."""
        raise NotImplementedError("Fase 2")

    @property
    def dias_completados(self) -> int:
        """Jornadas completas consolidadas hasta ahora (``acumulador.dias``)."""
        raise NotImplementedError("Fase 2")

    @property
    def progreso(self) -> float:
        """Fracción completada, de 0 a 1: ``dias_completados / parametros.dias``."""
        raise NotImplementedError("Fase 2")

    @property
    def segundos(self) -> float:
        """Tiempo transcurrido.

        Es ``t_fin - t0`` si ya terminó, ``perf_counter() - t0`` si está en
        curso y 0 si no empezó.
        """
        raise NotImplementedError("Fase 2")

    @property
    def t0(self) -> float | None:
        """``perf_counter()`` al iniciar, o ``None``."""
        raise NotImplementedError("Fase 2")

    @property
    def t_fin(self) -> float | None:
        """``perf_counter()`` al terminar, o ``None``."""
        raise NotImplementedError("Fase 2")

    @property
    def acumulador(self) -> AcumuladorResultados:
        """Acumulador global consolidado (enteros)."""
        raise NotImplementedError("Fase 2")

    @property
    def errores(self) -> list[str]:
        """Mensajes de error comprensibles (copia)."""
        raise NotImplementedError("Fase 2")

    def extraer_registro(self) -> list[str]:
        """Devuelve las líneas nuevas para la pestaña Registro y las vacía.

        Cada línea ya trae la hora (``HH:MM:SS``) y los PID que correspondan.
        """
        raise NotImplementedError("Fase 2")

    def resumen(self) -> ResumenEjecucion:
        """Resumen de la ejecución.

        Raises:
            RuntimeError: si todavía no llegó a un estado terminal.
        """
        raise NotImplementedError("Fase 2")
