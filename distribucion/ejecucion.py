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
import os
import time
from typing import Final
from uuid import uuid4

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.constantes import METODO_INICIO, TIMEOUT_CIERRE_S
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
    fecha = instante if instante is not None else datetime.now()
    sufijo_modo = "sec" if modo is ModoEjecucion.SECUENCIAL else f"mp{trabajadores}"
    return f"{fecha:%Y%m%d-%H%M%S-%f}-{sufijo_modo}-{uuid4().hex[:8]}"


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
        self.caso = caso
        self.parametros = parametros
        self._estado = EstadoEjecucion.PREPARADA
        self._acumulador = AcumuladorResultados.nuevo(caso.ids_vehiculos)
        self._errores: list[str] = []
        self._registro: list[str] = []
        self._t0: float | None = None
        self._t_fin: float | None = None
        self._fecha_hora: str | None = None
        self._id_ejecucion: str | None = None
        self._pid_principal = os.getpid()

    def _registrar(self, mensaje: str) -> None:
        """Agrega una línea con hora local para la pestaña Registro."""
        self._registro.append(f"{datetime.now():%H:%M:%S} {mensaje}")

    def _comenzar(self) -> None:
        """Inicia metadatos y reloj antes de preparar el trabajo."""
        if self._estado is not EstadoEjecucion.PREPARADA:
            raise RuntimeError("la ejecución ya se inició")
        self._t0 = time.perf_counter()
        instante = datetime.now().astimezone()
        self._fecha_hora = instante.isoformat(timespec="seconds")
        self._id_ejecucion = generar_id_ejecucion(self.modo, self.trabajadores, instante)
        self._estado = EstadoEjecucion.EN_CURSO
        self._registrar(f"Inicio {self.modo.value}; PID principal {self._pid_principal}")

    def _finalizar(self, estado: EstadoEjecucion) -> None:
        """Fija el estado terminal y detiene el reloj una sola vez."""
        if estado not in ESTADOS_TERMINALES:
            raise ValueError("el estado de cierre debe ser terminal")
        if self._t_fin is None:
            self._t_fin = time.perf_counter()
        self._estado = estado
        self._registrar(f"Fin {self.modo.value}: {estado.value}; {self.dias_completados} días")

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
        return self._estado

    @property
    def terminada(self) -> bool:
        """``True`` si el estado está en ``ESTADOS_TERMINALES``."""
        return self._estado in ESTADOS_TERMINALES

    @property
    def dias_completados(self) -> int:
        """Jornadas completas consolidadas hasta ahora (``acumulador.dias``)."""
        return self._acumulador.dias

    @property
    def progreso(self) -> float:
        """Fracción completada, de 0 a 1: ``dias_completados / parametros.dias``."""
        return self.dias_completados / self.parametros.dias

    @property
    def segundos(self) -> float:
        """Tiempo transcurrido.

        Es ``t_fin - t0`` si ya terminó, ``perf_counter() - t0`` si está en
        curso y 0 si no empezó.
        """
        if self._t0 is None:
            return 0.0
        instante = self._t_fin if self._t_fin is not None else time.perf_counter()
        return max(0.0, instante - self._t0)

    @property
    def t0(self) -> float | None:
        """``perf_counter()`` al iniciar, o ``None``."""
        return self._t0

    @property
    def t_fin(self) -> float | None:
        """``perf_counter()`` al terminar, o ``None``."""
        return self._t_fin

    @property
    def acumulador(self) -> AcumuladorResultados:
        """Acumulador global consolidado (enteros)."""
        return self._acumulador

    @property
    def errores(self) -> list[str]:
        """Mensajes de error comprensibles (copia)."""
        return self._errores.copy()

    def extraer_registro(self) -> list[str]:
        """Devuelve las líneas nuevas para la pestaña Registro y las vacía.

        Cada línea ya trae la hora (``HH:MM:SS``) y los PID que correspondan.
        """
        lineas = self._registro.copy()
        self._registro.clear()
        return lineas

    def resumen(self) -> ResumenEjecucion:
        """Resumen de la ejecución.

        Raises:
            RuntimeError: si todavía no llegó a un estado terminal.
        """
        if not self.terminada or self._fecha_hora is None or self._id_ejecucion is None:
            raise RuntimeError("la ejecución todavía no ha terminado")
        pids: tuple[int, ...] = ()
        arranque: float | None = None
        utilizacion: float | None = None
        if self.modo is ModoEjecucion.MULTIPROCESO:
            pids = tuple(self.pids)  # type: ignore[attr-defined]
            monitor = self.monitor  # type: ignore[attr-defined]
            if monitor is not None:
                datos_gantt = monitor.resumen()
                arranque = datos_gantt.arranque_promedio_s
                utilizacion = datos_gantt.utilizacion_promedio
        return ResumenEjecucion(
            id_ejecucion=self._id_ejecucion,
            fecha_hora=self._fecha_hora,
            modo=self.modo,
            trabajadores=self.trabajadores,
            parametros=self.parametros,
            estado=self._estado,
            dias_completados=self.dias_completados,
            segundos=self.segundos,
            acumulador=self._acumulador,
            indicadores=Indicadores.desde_acumulador(
                self._acumulador, self.caso, self._estado is EstadoEjecucion.COMPLETADA
            ),
            errores=tuple(self._errores),
            pid_principal=self._pid_principal,
            pids_trabajadores=pids,
            metodo_inicio=(
                METODO_INICIO if self.modo is ModoEjecucion.MULTIPROCESO else "no aplica"
            ),
            intervalo_sondeo_ms=self.intervalo_sondeo_ms,
            arranque_promedio_s=arranque,
            utilizacion_promedio=utilizacion,
        )
