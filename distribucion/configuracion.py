"""Carga y validación del caso (JSON) y de los parámetros de la GUI.

- ``Parada``, ``Ruta`` y ``CasoDistribucion``: el caso de ``caso_distribucion.json``
  ya validado e inmutable. Los atributos siguen las claves del JSON.
- ``ParametrosEjecucion``: las 6 entradas de la GUI, ya validadas.
- ``ErrorConfiguracion`` y sus subclases indican el campo que falló, para que la
  GUI muestre un mensaje comprensible.

Sin dependencias de GUI: este módulo lo importan los procesos trabajadores.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Mapping

#: Etiqueta que ve el usuario para cada parámetro de la GUI. Se usa como
#: ``campo`` en ``ErrorParametro`` para indicar qué entrada es inválida.
ETIQUETAS_PARAMETROS: Final[dict[str, str]] = {
    "dias": "días",
    "semilla": "semilla",
    "trabajadores": "trabajadores",
    "tamano_lote": "tamaño de lote",
    "probabilidad": "probabilidad de incidente",
    "demora": "demora por incidente",
}


# --------------------------------------------------------------------------
# Errores
# --------------------------------------------------------------------------


class ErrorConfiguracion(Exception):
    """Error de configuración que indica el campo que lo causó.

    Atributos:
        mensaje: descripción comprensible para el usuario.
        campo: campo con problema, p. ej. ``"rutas[1].paradas[0].viaje_max_minutos"``
            en el JSON o ``"días"`` en la GUI; ``None`` si no aplica.
    """

    def __init__(self, mensaje: str, campo: str | None = None) -> None:
        self.mensaje = mensaje
        self.campo = campo
        super().__init__(f"{campo}: {mensaje}" if campo else mensaje)


class ErrorArchivoCaso(ErrorConfiguracion):
    """El archivo JSON no existe o no se puede leer."""


class ErrorFormatoJSON(ErrorConfiguracion):
    """El archivo no es JSON válido; el mensaje indica línea y columna."""


class ErrorValidacionCaso(ErrorConfiguracion):
    """El JSON es válido, pero falta una clave o un valor tiene tipo o rango inválido."""


class ErrorParametro(ErrorConfiguracion):
    """Entrada inválida de la GUI; ``campo`` es su etiqueta (``ETIQUETAS_PARAMETROS``)."""


# --------------------------------------------------------------------------
# Horas
# --------------------------------------------------------------------------


def hora_a_minutos(texto: str, campo: str = "hora") -> int:
    """Convierte ``"HH:MM"`` (00:00 a 23:59) a minutos desde medianoche.

    Ejemplo: ``hora_a_minutos("08:00") == 480``.

    Raises:
        ErrorValidacionCaso: si el texto no es una hora ``HH:MM`` válida; el
            error lleva ``campo``.
    """
    raise NotImplementedError("Fase 1")


def minutos_a_hora(minutos: int) -> str:
    """Convierte minutos desde medianoche a ``"HH:MM"`` (solo para mostrar).

    Ejemplos: ``740 → "12:20"``. No da la vuelta al día: ``1500 → "25:00"``.
    """
    raise NotImplementedError("Fase 1")


# --------------------------------------------------------------------------
# Caso de distribución
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Parada:
    """Entrega a un cliente: tramo ``origen_id → cliente_id`` y su rango de viaje.

    El rango ``[viaje_min_minutos, viaje_max_minutos]`` incluye ambos extremos.
    """

    cliente_id: str
    origen_id: str
    viaje_min_minutos: int
    viaje_max_minutos: int


@dataclass(frozen=True, slots=True)
class Ruta:
    """Ruta de un vehículo con sus paradas en el orden del JSON."""

    vehiculo_id: str
    paradas: tuple[Parada, ...]


@dataclass(frozen=True)
class CasoDistribucion:
    """Caso de distribución validado e inmutable.

    Se construye con ``desde_archivo`` o ``desde_dict``, que validan todo. No hay
    que construirlo a mano con datos sin validar. Los atributos siguen las claves
    del JSON y, además, guarda las horas en minutos desde medianoche
    (``minuto_salida`` y ``minuto_limite``).

    ``dias``, ``semilla_base``, ``trabajadores``, ``tamano_lote``,
    ``probabilidad_incidente`` y ``demora_incidente_minutos`` son los valores
    por defecto de la GUI (ver ``parametros_por_defecto``). La simulación usa
    los de ``ParametrosEjecucion``, que el usuario puede cambiar.
    """

    descripcion: str
    hora_salida: str
    hora_limite: str
    minuto_salida: int
    minuto_limite: int
    descarga_min_minutos: int
    descarga_max_minutos: int
    probabilidad_incidente: float
    demora_incidente_minutos: int
    costo_vehiculo_usd: int
    penalizacion_entrega_tardia_usd: int
    meta_jornadas_puntuales: float
    dias: int
    semilla_base: int
    trabajadores: int
    tamano_lote: int
    rutas: tuple[Ruta, ...]
    ruta_archivo: str | None = None

    @classmethod
    def desde_archivo(cls, ruta: str | Path) -> CasoDistribucion:
        """Lee (en UTF-8) y valida un archivo JSON del caso.

        Raises:
            ErrorArchivoCaso: el archivo no existe o no se puede leer.
            ErrorFormatoJSON: la sintaxis JSON es inválida.
            ErrorValidacionCaso: estructura, tipo o rango inválido (ver ``desde_dict``).
        """
        raise NotImplementedError("Fase 1")

    @classmethod
    def desde_dict(
        cls, datos: Mapping[str, Any], ruta_archivo: str | None = None
    ) -> CasoDistribucion:
        """Valida un diccionario con la estructura del JSON y crea el caso.

        Reglas:

        - La raíz es un objeto. Todas las claves del JSON de la guía son
          obligatorias; las desconocidas se ignoran.
        - Enteros (``bool`` no cuenta como entero): minutos de viaje, descarga y
          demora, costos, ``dias``, ``semilla_base``, ``trabajadores`` y
          ``tamano_lote``. Reales (int o float, no bool): ``probabilidad_incidente``
          y ``meta_jornadas_puntuales``. Textos no vacíos: ids y horas.
        - Horas ``"HH:MM"`` válidas y ``hora_limite`` posterior a ``hora_salida``.
        - Minutos ≥ 0 y mínimo ≤ máximo, en la descarga y en cada viaje.
        - ``0 ≤ probabilidad_incidente ≤ 1``, ``0 ≤ meta_jornadas_puntuales ≤ 1``,
          costos ≥ 0, ``dias ≥ 1``, ``semilla_base ≥ 0``, ``trabajadores ≥ 1`` y
          ``tamano_lote ≥ 1``.
        - ``rutas`` es una lista no vacía. Cada ruta tiene un ``vehiculo_id``
          único y una lista no vacía de ``paradas``. Cada ``cliente_id`` es
          único en todo el caso.

        Raises:
            ErrorValidacionCaso: con ``campo`` igual a la ruta del dato, p. ej.
                ``"rutas[1].paradas[0].viaje_max_minutos"``.
        """
        raise NotImplementedError("Fase 1")

    def a_dict(self) -> dict[str, Any]:
        """Diccionario serializable con la misma estructura del JSON.

        Es lo que se envía a los procesos (spawn). Cumple que
        ``CasoDistribucion.desde_dict(caso.a_dict())`` equivale a ``caso``
        (salvo ``ruta_archivo``).
        """
        raise NotImplementedError("Fase 1")

    @property
    def entregas_por_dia(self) -> int:
        """Total de paradas de todas las rutas (12 en el caso de la guía, pero no es fijo)."""
        raise NotImplementedError("Fase 1")

    @property
    def numero_vehiculos(self) -> int:
        """Cantidad de rutas (una por vehículo)."""
        raise NotImplementedError("Fase 1")

    @property
    def ids_vehiculos(self) -> tuple[str, ...]:
        """``vehiculo_id`` de cada ruta, en el orden del JSON."""
        raise NotImplementedError("Fase 1")

    def parametros_por_defecto(self) -> ParametrosEjecucion:
        """Valores iniciales de la GUI tomados del JSON.

        Son días, semilla, trabajadores, lote, probabilidad y demora.
        """
        raise NotImplementedError("Fase 1")


# --------------------------------------------------------------------------
# Parámetros de una ejecución
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ParametrosEjecucion:
    """Parámetros de una ejecución (las 6 entradas de la GUI), ya validados.

    Atributos:
        dias: N, entero ≥ 1.
        semilla: semilla base, entero ≥ 0. El día ``i`` usa ``Random(semilla + i)``.
        trabajadores: entero ≥ 1 en multiproceso; ``0`` significa «no aplica»
            (secuencial).
        tamano_lote: entero ≥ 1.
        probabilidad: probabilidad de incidente por tramo, ``0 ≤ p ≤ 1``.
        demora: minutos enteros ≥ 0 que agrega un incidente.
    """

    dias: int
    semilla: int
    trabajadores: int
    tamano_lote: int
    probabilidad: float
    demora: int

    def __post_init__(self) -> None:
        """Valida tipos y rangos (``bool`` no cuenta como entero).

        Raises:
            ErrorParametro: con ``campo`` igual a la etiqueta del parámetro
                (``ETIQUETAS_PARAMETROS``).
        """
        raise NotImplementedError("Fase 1")

    @classmethod
    def desde_textos(
        cls,
        dias: str,
        semilla: str,
        trabajadores: str | None,
        tamano_lote: str,
        probabilidad: str,
        demora: str,
    ) -> ParametrosEjecucion:
        """Convierte y valida los textos de los campos de la GUI.

        - Se ignoran los espacios al inicio y al final.
        - Enteros sin decimales: ``"1.5"`` es inválido.
        - La probabilidad acepta coma o punto decimal (``"0,10"`` y ``"0.10"``)
          y rechaza ``nan`` e ``inf``.
        - ``trabajadores=None`` indica modo secuencial: no se valida el campo y
          se guarda ``0`` («no aplica»).

        Raises:
            ErrorParametro: indicando el campo, p. ej. «días: debe ser un entero ≥ 1».
        """
        raise NotImplementedError("Fase 1")

    def a_dict(self) -> dict[str, Any]:
        """Diccionario serializable, que es lo que reciben los procesos."""
        raise NotImplementedError("Fase 1")

    @classmethod
    def desde_dict(cls, datos: Mapping[str, Any]) -> ParametrosEjecucion:
        """Inverso de ``a_dict``. Valida con ``__post_init__``."""
        raise NotImplementedError("Fase 1")

    def clave_comparacion(self) -> tuple[int, int, int, float, int]:
        """Devuelve ``(dias, semilla, tamano_lote, probabilidad, demora)``.

        Dos ejecuciones se comparan (pestaña Comparación) si tienen la misma
        clave. El número de trabajadores no forma parte de ella.
        """
        raise NotImplementedError("Fase 1")
