"""Acumulación de resultados (enteros) y cálculo de indicadores.

``AcumuladorResultados`` guarda solo **enteros**. Así la consolidación es exacta
y no depende del orden en que lleguen los lotes, y la equivalencia entre modos
se comprueba con ``==``. Los promedios y porcentajes se calculan al final, en
``Indicadores``, a partir de esos enteros.

Sin dependencias de GUI: lo usan los procesos trabajadores.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Iterable, Mapping

if TYPE_CHECKING:
    from distribucion.configuracion import CasoDistribucion
    from distribucion.modelo import ResultadoJornada


@dataclass(slots=True)
class AcumuladorVehiculo:
    """Contadores enteros de un vehículo."""

    puntuales: int = 0
    tardias: int = 0
    suma_retraso_min: int = 0


@dataclass(slots=True)
class AcumuladorResultados:
    """Contadores enteros de un conjunto de jornadas: un lote o la ejecución entera.

    Atributos:
        dias: jornadas completas acumuladas.
        entregas_puntuales, entregas_tardias: conteos de entregas.
        jornadas_puntuales: días sin ninguna entrega tardía.
        suma_retraso_min: suma de retrasos (las entregas puntuales suman 0).
        suma_costo_usd: suma de costos diarios.
        incidentes: tramos con incidente.
        suma_ids: suma de los ``id_dia``. Si están todos los días de 0 a N - 1
            exactamente una vez, vale ``N(N - 1)/2``; sirve para detectar
            duplicados y faltantes.
        por_vehiculo: ``vehiculo_id → AcumuladorVehiculo``, en el orden del JSON.

    Dos acumuladores con los mismos días dan ``==`` sin importar el reparto en
    lotes ni el modo de ejecución.
    """

    dias: int = 0
    entregas_puntuales: int = 0
    entregas_tardias: int = 0
    jornadas_puntuales: int = 0
    suma_retraso_min: int = 0
    suma_costo_usd: int = 0
    incidentes: int = 0
    suma_ids: int = 0
    por_vehiculo: dict[str, AcumuladorVehiculo] = field(default_factory=dict)

    @classmethod
    def nuevo(cls, ids_vehiculos: Iterable[str]) -> AcumuladorResultados:
        """Acumulador en cero con una entrada por vehículo.

        Hace falta crear las entradas por vehículo desde el inicio para que los
        indicadores por ruta existan aunque haya 0 días.
        """
        raise NotImplementedError("Fase 1")

    @property
    def entregas(self) -> int:
        """Total de entregas: ``entregas_puntuales + entregas_tardias``."""
        raise NotImplementedError("Fase 1")

    def agregar(self, jornada: ResultadoJornada) -> None:
        """Suma una jornada a los contadores, incluido ``suma_ids += jornada.id_dia``."""
        raise NotImplementedError("Fase 1")

    def combinar(self, otro: AcumuladorResultados) -> None:
        """Suma en este acumulador (en el lugar) los contadores de ``otro``.

        Raises:
            ValueError: si los vehículos de ambos acumuladores no coinciden.
        """
        raise NotImplementedError("Fase 1")

    def a_dict(self) -> dict[str, Any]:
        """Diccionario de tipos simples para enviarlo por la cola de resultados."""
        raise NotImplementedError("Fase 1")

    @classmethod
    def desde_dict(cls, datos: Mapping[str, Any]) -> AcumuladorResultados:
        """Inverso de ``a_dict``."""
        raise NotImplementedError("Fase 1")


@dataclass(frozen=True, slots=True)
class IndicadoresVehiculo:
    """Resultados de una ruta. ``None`` significa «sin datos»."""

    vehiculo_id: str
    pct_puntual: float | None
    tardias: int
    retraso_promedio_min: float | None


@dataclass(frozen=True)
class Indicadores:
    """Indicadores de la sección 5 de la guía. ``None`` significa «sin datos».

    Atributos:
        dias_completados: días con los que se calcularon.
        pct_entregas_puntuales: ``100 × puntuales / (entregas_por_dia × días)``.
        pct_jornadas_puntuales: ``100 × jornadas_puntuales / días``.
        retraso_promedio_min: ``suma_retraso / (entregas_por_dia × días)``.
        costo_promedio_usd: ``suma_costo / días``.
        por_vehiculo: un ``IndicadoresVehiculo`` por ruta, en el orden del JSON.
        meta_pct: la meta del JSON en porcentaje (``meta_jornadas_puntuales × 100``).
        cumple_meta: ``True`` o ``False`` solo si la ejecución terminó
            COMPLETADA con días > 0; en otro caso ``None`` (no concluyente).
    """

    dias_completados: int
    pct_entregas_puntuales: float | None
    pct_jornadas_puntuales: float | None
    retraso_promedio_min: float | None
    costo_promedio_usd: float | None
    por_vehiculo: tuple[IndicadoresVehiculo, ...]
    meta_pct: float
    cumple_meta: bool | None

    @classmethod
    def desde_acumulador(
        cls, acumulador: AcumuladorResultados, caso: CasoDistribucion, completada: bool
    ) -> Indicadores:
        """Calcula los indicadores a partir de los enteros, sin dividir entre cero.

        ``entregas_por_dia`` y la meta salen del caso (no hay un 12 fijo). Si
        ``acumulador.dias == 0``, todos los promedios y porcentajes son ``None``.
        La meta se cumple si ``pct_jornadas_puntuales >= meta × 100``, y solo se
        evalúa con ``completada=True``. Nunca se concluye con una ejecución
        cancelada o fallida.
        """
        raise NotImplementedError("Fase 1")
