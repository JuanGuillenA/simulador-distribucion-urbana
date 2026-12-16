"""Acumulación de resultados (enteros) y cálculo de indicadores.

``AcumuladorResultados`` guarda solo **enteros**. Así la consolidación es exacta
y no depende del orden en que lleguen los lotes, y la equivalencia entre modos
se comprueba con ``==``. Los promedios y porcentajes se calculan al final, en
``Indicadores``, a partir de esos enteros.

Sin dependencias de GUI: lo usan los procesos trabajadores.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import TYPE_CHECKING, Any, Final, Iterable, Mapping

if TYPE_CHECKING:
    from distribucion.configuracion import CasoDistribucion
    from distribucion.modelo import ResultadoJornada

#: Contadores globales de ``AcumuladorResultados`` (todos enteros).
CAMPOS_ACUMULADOR: Final[tuple[str, ...]] = (
    "dias", "entregas_puntuales", "entregas_tardias", "jornadas_puntuales",
    "suma_retraso_min", "suma_costo_usd", "incidentes", "suma_ids",
)

#: Contadores de ``AcumuladorVehiculo`` (todos enteros).
CAMPOS_VEHICULO: Final[tuple[str, ...]] = ("puntuales", "tardias", "suma_retraso_min")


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
        return cls(por_vehiculo={vid: AcumuladorVehiculo() for vid in ids_vehiculos})

    @property
    def entregas(self) -> int:
        """Total de entregas: ``entregas_puntuales + entregas_tardias``."""
        return self.entregas_puntuales + self.entregas_tardias

    def agregar(self, jornada: ResultadoJornada) -> None:
        """Suma una jornada a los contadores, incluido ``suma_ids += jornada.id_dia``.

        Si un vehículo de la jornada no tiene entrada, se crea.
        """
        self.dias += 1
        self.entregas_puntuales += jornada.entregas_puntuales
        self.entregas_tardias += jornada.entregas_tardias
        if jornada.entregas_tardias == 0:
            self.jornadas_puntuales += 1
        self.suma_retraso_min += jornada.suma_retraso_min
        self.suma_costo_usd += jornada.costo_usd
        self.incidentes += jornada.incidentes
        self.suma_ids += jornada.id_dia
        por_vehiculo = self.por_vehiculo
        for resultado in jornada.por_vehiculo:
            acumulado = por_vehiculo.get(resultado.vehiculo_id)
            if acumulado is None:
                acumulado = por_vehiculo[resultado.vehiculo_id] = AcumuladorVehiculo()
            acumulado.puntuales += resultado.puntuales
            acumulado.tardias += resultado.tardias
            acumulado.suma_retraso_min += resultado.suma_retraso_min

    def combinar(self, otro: AcumuladorResultados) -> None:
        """Suma en este acumulador (en el lugar) los contadores de ``otro``.

        Si uno de los dos todavía no tiene vehículos (p. ej. ``AcumuladorResultados()``
        sin jornadas), se toman los del otro.

        Raises:
            ValueError: si ambos tienen vehículos y no son los mismos.
        """
        if (
            self.por_vehiculo
            and otro.por_vehiculo
            and self.por_vehiculo.keys() != otro.por_vehiculo.keys()
        ):
            raise ValueError(
                "no se pueden combinar acumuladores con vehículos distintos: "
                f"{list(self.por_vehiculo)} y {list(otro.por_vehiculo)}"
            )
        for campo in CAMPOS_ACUMULADOR:
            setattr(self, campo, getattr(self, campo) + getattr(otro, campo))
        for vehiculo_id, acumulado_otro in otro.por_vehiculo.items():
            destino = self.por_vehiculo.setdefault(vehiculo_id, AcumuladorVehiculo())
            destino.puntuales += acumulado_otro.puntuales
            destino.tardias += acumulado_otro.tardias
            destino.suma_retraso_min += acumulado_otro.suma_retraso_min

    def a_dict(self) -> dict[str, Any]:
        """Diccionario de tipos simples para enviarlo por la cola de resultados."""
        datos: dict[str, Any] = {campo: getattr(self, campo) for campo in CAMPOS_ACUMULADOR}
        datos["por_vehiculo"] = {
            vehiculo_id: {campo: getattr(acumulado, campo) for campo in CAMPOS_VEHICULO}
            for vehiculo_id, acumulado in self.por_vehiculo.items()
        }
        return datos

    @classmethod
    def desde_dict(cls, datos: Mapping[str, Any]) -> AcumuladorResultados:
        """Inverso de ``a_dict``.

        Raises:
            ValueError: si falta un contador o no es entero.
        """

        def entero(origen: Mapping[str, Any], campo: str) -> int:
            valor = origen.get(campo)
            if not isinstance(valor, int) or isinstance(valor, bool):
                raise ValueError(f"acumulador inválido: {campo!r} = {valor!r}")
            return valor

        por_vehiculo_datos = datos.get("por_vehiculo")
        if not isinstance(por_vehiculo_datos, Mapping):
            raise ValueError("acumulador inválido: falta 'por_vehiculo'")
        return cls(
            **{campo: entero(datos, campo) for campo in CAMPOS_ACUMULADOR},
            por_vehiculo={
                vehiculo_id: AcumuladorVehiculo(
                    **{campo: entero(valores, campo) for campo in CAMPOS_VEHICULO}
                )
                for vehiculo_id, valores in por_vehiculo_datos.items()
            },
        )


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

        La comparación con la meta se hace con fracciones exactas
        (``jornadas_puntuales / días >= meta``), para que un caso justo en el
        límite (p. ej. 95 de 100 con meta 0,95) no dependa del redondeo de
        ``float``.
        """
        dias = acumulador.dias
        hay_datos = dias > 0
        entregas_posibles = caso.entregas_por_dia * dias

        por_vehiculo: list[IndicadoresVehiculo] = []
        for ruta in caso.rutas:
            acumulado = acumulador.por_vehiculo.get(ruta.vehiculo_id, AcumuladorVehiculo())
            entregas_vehiculo = len(ruta.paradas) * dias
            por_vehiculo.append(
                IndicadoresVehiculo(
                    vehiculo_id=ruta.vehiculo_id,
                    pct_puntual=(
                        100 * acumulado.puntuales / entregas_vehiculo if hay_datos else None
                    ),
                    tardias=acumulado.tardias,
                    retraso_promedio_min=(
                        acumulado.suma_retraso_min / entregas_vehiculo if hay_datos else None
                    ),
                )
            )

        cumple_meta: bool | None = None
        if completada and hay_datos:
            cumple_meta = Fraction(acumulador.jornadas_puntuales, dias) >= caso.meta_exacta

        return cls(
            dias_completados=dias,
            pct_entregas_puntuales=(
                100 * acumulador.entregas_puntuales / entregas_posibles if hay_datos else None
            ),
            pct_jornadas_puntuales=(
                100 * acumulador.jornadas_puntuales / dias if hay_datos else None
            ),
            retraso_promedio_min=(
                acumulador.suma_retraso_min / entregas_posibles if hay_datos else None
            ),
            costo_promedio_usd=acumulador.suma_costo_usd / dias if hay_datos else None,
            por_vehiculo=tuple(por_vehiculo),
            meta_pct=caso.meta_jornadas_puntuales * 100,
            cumple_meta=cumple_meta,
        )
