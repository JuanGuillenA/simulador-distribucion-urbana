"""Simulación de una jornada de reparto: la lógica que comparten ambos modos.

Reglas (guía, sección 2; instrucciones, sección 3). Ningún valor del caso va
fijo en el código:

1. El día ``id_dia`` usa ``rng = random.Random(semilla + id_dia)``. La semilla
   nunca depende del PID, del trabajador ni del lote.
2. Se recorren las rutas en el orden del JSON y, en cada una, sus paradas en
   orden. El reloj de cada vehículo arranca en la hora de salida.
3. En cada parada se hacen siempre los tres sorteos y en este orden, aunque la
   probabilidad sea 0 o 1:
   ``viaje = rng.randint(viaje_min, viaje_max)``;
   ``u = rng.random()``, con incidente si ``u < probabilidad`` (estricto);
   ``descarga = rng.randint(descarga_min, descarga_max)``.
4. ``reloj += viaje + (demora si hubo incidente) + descarga``. La entrega es
   puntual si ``reloj <= limite`` y ``retraso = max(0, reloj - limite)``. La
   ruta continúa aunque se pase del límite.
5. Costo del día = ``costo_vehiculo × vehículos + penalización × tardías``.

No importa tkinter ni matplotlib, porque lo reimportan los procesos trabajadores.
"""

from __future__ import annotations

import random  # noqa: F401  (lo usa simular() en la Fase 1)
from dataclasses import dataclass
from typing import Any, Mapping, Protocol

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion


class GeneradorAleatorio(Protocol):
    """Lo único que la simulación usa de un generador.

    ``random.Random`` lo cumple, y también el ``RngGuion`` de las pruebas, que
    devuelve valores fijos y registra las llamadas.
    """

    def randint(self, a: int, b: int) -> int:
        """Entero uniforme en ``[a, b]`` (incluye ambos extremos)."""
        ...

    def random(self) -> float:
        """Real uniforme en ``[0, 1)``."""
        ...


@dataclass(frozen=True, slots=True)
class DetalleEntrega:
    """Una entrega en modo detallado (prueba manual y depuración).

    ``hora_fin`` está en minutos desde medianoche y ``retraso`` vale 0 si la
    entrega es puntual.
    """

    vehiculo_id: str
    cliente_id: str
    viaje: int
    u: float
    incidente: bool
    descarga: int
    hora_fin: int
    puntual: bool
    retraso: int


@dataclass(frozen=True, slots=True)
class ResultadoVehiculo:
    """Totales de un vehículo en una jornada."""

    vehiculo_id: str
    puntuales: int
    tardias: int
    suma_retraso_min: int


@dataclass(frozen=True, slots=True)
class ResultadoJornada:
    """Resultado de un día simulado, con todas las rutas.

    Atributos:
        id_dia: identificador del escenario, de 0 a N - 1.
        entregas_puntuales, entregas_tardias: conteos del día.
        suma_retraso_min: suma de retrasos del día (0 por cada entrega puntual).
        costo_usd: ``costo_vehiculo × vehículos + penalización × tardías``.
        incidentes: tramos con incidente.
        por_vehiculo: un ``ResultadoVehiculo`` por ruta, en el orden del JSON.
        detalle: las entregas en orden si se pidió ``detallado=True``; si no, ``None``.
    """

    id_dia: int
    entregas_puntuales: int
    entregas_tardias: int
    suma_retraso_min: int
    costo_usd: int
    incidentes: int
    por_vehiculo: tuple[ResultadoVehiculo, ...]
    detalle: tuple[DetalleEntrega, ...] | None = None

    @property
    def completamente_puntual(self) -> bool:
        """``True`` si no hubo entregas tardías en el día."""
        raise NotImplementedError("Fase 1")


class SimuladorJornada:
    """Simula una jornada completa para un ``id_dia``.

    Es la única lógica de jornada del proyecto: la usan ``EjecucionSecuencial``
    y ``trabajador_main``, así ambos modos aplican la misma lógica. No depende de
    widgets.
    """

    def __init__(self, caso: CasoDistribucion, parametros: ParametrosEjecucion) -> None:
        """Prepara el simulador.

        Del caso toma las rutas, el horario, el rango de descarga y los costos.
        De los parámetros toma la semilla base, la probabilidad y la demora, que
        la GUI puede cambiar respecto del JSON. Conviene precalcular aquí
        estructuras simples (p. ej. tuplas ``(cliente_id, viaje_min, viaje_max)``
        por ruta) para que ``simular`` sea rápido.
        """
        raise NotImplementedError("Fase 1")

    @classmethod
    def desde_dict(
        cls, caso_dict: Mapping[str, Any], params_dict: Mapping[str, Any]
    ) -> SimuladorJornada:
        """Construye el simulador desde los diccionarios que reciben los procesos.

        Recibe ``CasoDistribucion.a_dict()`` y ``ParametrosEjecucion.a_dict()``.
        """
        raise NotImplementedError("Fase 1")

    def simular(
        self,
        id_dia: int,
        rng: GeneradorAleatorio | None = None,
        detallado: bool = False,
    ) -> ResultadoJornada:
        """Simula el día ``id_dia`` con las reglas del módulo.

        Args:
            id_dia: identificador del escenario (de 0 a N - 1).
            rng: generador a usar. Si es ``None``, se crea
                ``random.Random(semilla + id_dia)``. Inyectarlo sirve para la
                prueba manual con valores controlados.
            detallado: si es ``True``, el resultado incluye ``detalle`` con la
                hora de cada entrega.
        """
        raise NotImplementedError("Fase 1")
