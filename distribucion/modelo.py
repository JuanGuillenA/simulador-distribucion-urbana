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

import random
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
        return self.entregas_tardias == 0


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
        self.caso = caso
        self.parametros = parametros
        self._semilla = parametros.semilla
        self._probabilidad = parametros.probabilidad
        self._demora = parametros.demora
        self._salida = caso.minuto_salida
        self._limite = caso.minuto_limite
        self._descarga_min = caso.descarga_min_minutos
        self._descarga_max = caso.descarga_max_minutos
        self._costo_fijo = caso.costo_vehiculo_usd * caso.numero_vehiculos
        self._penalizacion = caso.penalizacion_entrega_tardia_usd
        # (vehiculo_id, ((cliente_id, viaje_min, viaje_max), ...)) en el orden del JSON.
        self._rutas: tuple[tuple[str, tuple[tuple[str, int, int], ...]], ...] = tuple(
            (
                ruta.vehiculo_id,
                tuple(
                    (parada.cliente_id, parada.viaje_min_minutos, parada.viaje_max_minutos)
                    for parada in ruta.paradas
                ),
            )
            for ruta in caso.rutas
        )

    @classmethod
    def desde_dict(
        cls, caso_dict: Mapping[str, Any], params_dict: Mapping[str, Any]
    ) -> SimuladorJornada:
        """Construye el simulador desde los diccionarios que reciben los procesos.

        Recibe ``CasoDistribucion.a_dict()`` y ``ParametrosEjecucion.a_dict()``.
        Vuelve a validar ambos (cuesta poco y se hace una vez por proceso).
        """
        return cls(
            CasoDistribucion.desde_dict(caso_dict),
            ParametrosEjecucion.desde_dict(params_dict),
        )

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
        if rng is None:
            rng = random.Random(self._semilla + id_dia)
        randint = rng.randint
        aleatorio = rng.random
        probabilidad = self._probabilidad
        demora = self._demora
        limite = self._limite
        descarga_min = self._descarga_min
        descarga_max = self._descarga_max
        detalle: list[DetalleEntrega] | None = [] if detallado else None

        puntuales_dia = tardias_dia = retraso_dia = incidentes = 0
        por_vehiculo: list[ResultadoVehiculo] = []
        for vehiculo_id, paradas in self._rutas:
            reloj = self._salida  # cada vehículo (y cada día) arranca a la hora de salida
            puntuales = tardias = retraso_vehiculo = 0
            for cliente_id, viaje_min, viaje_max in paradas:
                # Los tres sorteos, siempre y en este orden.
                viaje = randint(viaje_min, viaje_max)
                u = aleatorio()
                descarga = randint(descarga_min, descarga_max)

                incidente = u < probabilidad
                reloj += viaje + descarga
                if incidente:
                    reloj += demora
                    incidentes += 1
                if reloj <= limite:
                    puntuales += 1
                    retraso = 0
                else:
                    tardias += 1
                    retraso = reloj - limite
                    retraso_vehiculo += retraso
                if detalle is not None:
                    detalle.append(
                        DetalleEntrega(
                            vehiculo_id, cliente_id, viaje, u, incidente, descarga,
                            reloj, retraso == 0, retraso,
                        )
                    )
            por_vehiculo.append(
                ResultadoVehiculo(vehiculo_id, puntuales, tardias, retraso_vehiculo)
            )
            puntuales_dia += puntuales
            tardias_dia += tardias
            retraso_dia += retraso_vehiculo

        return ResultadoJornada(
            id_dia,
            puntuales_dia,
            tardias_dia,
            retraso_dia,
            self._costo_fijo + self._penalizacion * tardias_dia,
            incidentes,
            tuple(por_vehiculo),
            None if detalle is None else tuple(detalle),
        )
