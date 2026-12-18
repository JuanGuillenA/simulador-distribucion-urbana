"""Ayudantes compartidos por las pruebas (sin GUI)."""

from __future__ import annotations

import random
import time
from typing import Sequence

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import Ejecucion, EstadoEjecucion
from distribucion.modelo import SimuladorJornada
from distribucion.resultados import AcumuladorResultados

#: Una llamada registrada: ``(método, argumentos, valor devuelto)``.
Llamada = tuple[str, tuple[int, ...], float]


def simular_dias(caso: CasoDistribucion, parametros: ParametrosEjecucion) -> AcumuladorResultados:
    """Simula los días ``0 .. parametros.dias - 1`` en orden y los acumula.

    No usa lotes ni procesos: es la forma más directa de obtener el resultado.
    """
    simulador = SimuladorJornada(caso, parametros)
    acumulador = AcumuladorResultados.nuevo(caso.ids_vehiculos)
    for id_dia in range(parametros.dias):
        acumulador.agregar(simulador.simular(id_dia))
    return acumulador


class RngGuion:
    """Generador **controlado** para la prueba manual: devuelve valores fijos de un guion.

    Así se documenta cómo se controlaron los valores (guía, validación 1): en
    lugar de buscar una semilla que produzca el caso deseado, se le dan al
    simulador exactamente los valores de viaje, ``u`` y descarga de la tabla.

    - Devuelve los valores de ``guion`` en orden, uno por llamada.
    - ``randint(a, b)`` comprueba que el valor esté en ``[a, b]``: así se
      verifica que el simulador pide el rango correcto de cada tramo.
    - ``random()`` comprueba que el valor esté en ``[0, 1)``.
    - Registra cada llamada en ``llamadas`` para comprobar el orden de los
      sorteos (randint → random → randint por parada).
    """

    def __init__(self, guion: Sequence[float]) -> None:
        self._guion = list(guion)
        self.llamadas: list[Llamada] = []

    def _siguiente(self, metodo: str, argumentos: tuple[int, ...]) -> float:
        if len(self.llamadas) >= len(self._guion):
            raise AssertionError(f"el guion se agotó en la llamada {metodo}{argumentos}")
        valor = self._guion[len(self.llamadas)]
        self.llamadas.append((metodo, argumentos, valor))
        return valor

    def randint(self, a: int, b: int) -> int:
        valor = self._siguiente("randint", (a, b))
        if not isinstance(valor, int) or not a <= valor <= b:
            raise AssertionError(f"guion inválido: randint({a}, {b}) no puede devolver {valor!r}")
        return valor

    def random(self) -> float:
        valor = self._siguiente("random", ())
        if not isinstance(valor, float) or not 0.0 <= valor < 1.0:
            raise AssertionError(f"guion inválido: random() no puede devolver {valor!r}")
        return valor

    @property
    def agotado(self) -> bool:
        """``True`` si se usaron todos los valores del guion."""
        return len(self.llamadas) == len(self._guion)


class RngRegistrador:
    """Envuelve un ``random.Random`` real y registra cada llamada (para contar sorteos)."""

    def __init__(self, semilla: int) -> None:
        self._rng = random.Random(semilla)
        self.llamadas: list[Llamada] = []

    def randint(self, a: int, b: int) -> int:
        valor = self._rng.randint(a, b)
        self.llamadas.append(("randint", (a, b), valor))
        return valor

    def random(self) -> float:
        valor = self._rng.random()
        self.llamadas.append(("random", (), valor))
        return valor


def ejecutar_sin_gui(ejecucion: Ejecucion, timeout: float = 60.0) -> EstadoEjecucion:
    """Ejecuta ``ejecucion`` sin GUI hasta que llegue a un estado terminal.

    Si está PREPARADA la inicia y luego llama a ``sondear()`` en bucle,
    esperando ``ejecucion.intervalo_sondeo_ms`` entre llamadas (en las pruebas
    sí se puede esperar entre sondeos). Si vence ``timeout``, llama a
    ``ejecucion.cerrar()`` para no dejar procesos vivos y lanza ``TimeoutError``.

    Returns:
        El estado final.
    """
    limite = time.perf_counter() + timeout
    if ejecucion.estado is EstadoEjecucion.PREPARADA:
        ejecucion.iniciar()
    while not ejecucion.terminada:
        if time.perf_counter() >= limite:
            ejecucion.cerrar()
            raise TimeoutError(f"la ejecución excedió {timeout} segundos")
        if not ejecucion.sondear():
            break
        time.sleep(ejecucion.intervalo_sondeo_ms / 1000)
    return ejecucion.estado
