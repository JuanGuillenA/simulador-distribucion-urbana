"""Carga y validación del caso (JSON) y de los parámetros de la GUI.

- ``Parada``, ``Ruta`` y ``CasoDistribucion``: el caso de ``caso_distribucion.json``
  ya validado e inmutable. Los atributos siguen las claves del JSON.
- ``ParametrosEjecucion``: las 6 entradas de la GUI, ya validadas.
- ``ErrorConfiguracion`` y sus subclases indican el campo que falló, para que la
  GUI muestre un mensaje comprensible.

Sin dependencias de GUI: este módulo lo importan los procesos trabajadores.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from fractions import Fraction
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

_PATRON_HORA: Final[re.Pattern[str]] = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")
_PATRON_ENTERO: Final[re.Pattern[str]] = re.compile(r"[+-]?[0-9]+")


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
    coincidencia = _PATRON_HORA.fullmatch(texto) if isinstance(texto, str) else None
    if coincidencia is None:
        raise ErrorValidacionCaso(
            f"debe ser una hora con formato HH:MM entre 00:00 y 23:59; se recibió {texto!r}",
            campo,
        )
    return int(coincidencia.group(1)) * 60 + int(coincidencia.group(2))


def minutos_a_hora(minutos: int) -> str:
    """Convierte minutos desde medianoche a ``"HH:MM"`` (solo para mostrar).

    Ejemplos: ``740 → "12:20"``. No da la vuelta al día: ``1500 → "25:00"``.

    Raises:
        ValueError: si ``minutos`` es negativo.
    """
    if minutos < 0:
        raise ValueError(f"los minutos no pueden ser negativos: {minutos}")
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


# --------------------------------------------------------------------------
# Ayudantes de validación del JSON
# --------------------------------------------------------------------------


def _es_entero(valor: Any) -> bool:
    """``True`` para ``int`` (``bool`` no cuenta como entero)."""
    return isinstance(valor, int) and not isinstance(valor, bool)


def _es_real(valor: Any) -> bool:
    """``True`` para ``int`` o ``float`` finitos (``bool`` no cuenta)."""
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
    )


def _obtener(datos: Mapping[str, Any], clave: str, prefijo: str) -> Any:
    if clave not in datos:
        raise ErrorValidacionCaso("falta esta clave obligatoria", prefijo + clave)
    return datos[clave]


def _entero_caso(datos: Mapping[str, Any], clave: str, prefijo: str, minimo: int) -> int:
    valor = _obtener(datos, clave, prefijo)
    if not _es_entero(valor):
        raise ErrorValidacionCaso(
            f"debe ser un número entero; se recibió {valor!r}", prefijo + clave
        )
    if valor < minimo:
        raise ErrorValidacionCaso(
            f"debe ser mayor o igual a {minimo}; se recibió {valor}", prefijo + clave
        )
    return valor


def _real_caso(datos: Mapping[str, Any], clave: str, minimo: float, maximo: float) -> float:
    valor = _obtener(datos, clave, "")
    if not _es_real(valor) or not minimo <= valor <= maximo:
        raise ErrorValidacionCaso(
            f"debe ser un número entre {minimo} y {maximo}; se recibió {valor!r}", clave
        )
    return float(valor)


def _texto_caso(datos: Mapping[str, Any], clave: str, prefijo: str) -> str:
    valor = _obtener(datos, clave, prefijo)
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorValidacionCaso(
            f"debe ser un texto no vacío; se recibió {valor!r}", prefijo + clave
        )
    return valor.strip()


def _rango_caso(
    datos: Mapping[str, Any], clave_min: str, clave_max: str, prefijo: str
) -> tuple[int, int]:
    minimo = _entero_caso(datos, clave_min, prefijo, 0)
    maximo = _entero_caso(datos, clave_max, prefijo, 0)
    if minimo > maximo:
        raise ErrorValidacionCaso(
            f"el mínimo ({minimo}) no puede ser mayor que el máximo "
            f"{clave_max} ({maximo})",
            prefijo + clave_min,
        )
    return minimo, maximo


def _validar_rutas(datos: Mapping[str, Any]) -> tuple[Ruta, ...]:
    rutas_json = _obtener(datos, "rutas", "")
    if not isinstance(rutas_json, list) or not rutas_json:
        raise ErrorValidacionCaso("debe ser una lista con al menos una ruta", "rutas")

    rutas: list[Ruta] = []
    vehiculos_vistos: set[str] = set()
    clientes_vistos: set[str] = set()
    for i, ruta_json in enumerate(rutas_json):
        prefijo_ruta = f"rutas[{i}]."
        if not isinstance(ruta_json, dict):
            raise ErrorValidacionCaso("cada ruta debe ser un objeto", f"rutas[{i}]")
        vehiculo_id = _texto_caso(ruta_json, "vehiculo_id", prefijo_ruta)
        if vehiculo_id in vehiculos_vistos:
            raise ErrorValidacionCaso(
                f"el vehículo {vehiculo_id!r} está repetido", prefijo_ruta + "vehiculo_id"
            )
        vehiculos_vistos.add(vehiculo_id)

        paradas_json = _obtener(ruta_json, "paradas", prefijo_ruta)
        if not isinstance(paradas_json, list) or not paradas_json:
            raise ErrorValidacionCaso(
                f"la ruta de {vehiculo_id} debe tener al menos una parada",
                prefijo_ruta + "paradas",
            )

        paradas: list[Parada] = []
        for j, parada_json in enumerate(paradas_json):
            prefijo = f"{prefijo_ruta}paradas[{j}]."
            if not isinstance(parada_json, dict):
                raise ErrorValidacionCaso(
                    "cada parada debe ser un objeto", f"{prefijo_ruta}paradas[{j}]"
                )
            cliente_id = _texto_caso(parada_json, "cliente_id", prefijo)
            if cliente_id in clientes_vistos:
                raise ErrorValidacionCaso(
                    f"el cliente {cliente_id!r} está repetido (cada cliente se visita una vez)",
                    prefijo + "cliente_id",
                )
            clientes_vistos.add(cliente_id)
            origen_id = _texto_caso(parada_json, "origen_id", prefijo)
            if paradas and origen_id != paradas[-1].cliente_id:
                raise ErrorValidacionCaso(
                    f"debe ser {paradas[-1].cliente_id!r}, el cliente de la parada "
                    f"anterior; se recibió {origen_id!r}",
                    prefijo + "origen_id",
                )
            viaje_min, viaje_max = _rango_caso(
                parada_json, "viaje_min_minutos", "viaje_max_minutos", prefijo
            )
            paradas.append(Parada(cliente_id, origen_id, viaje_min, viaje_max))
        rutas.append(Ruta(vehiculo_id, tuple(paradas)))
    return tuple(rutas)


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

        Acepta la marca BOM que agregan algunos editores de Windows.

        Raises:
            ErrorArchivoCaso: el archivo no existe o no se puede leer.
            ErrorFormatoJSON: la sintaxis JSON es inválida.
            ErrorValidacionCaso: estructura, tipo o rango inválido (ver ``desde_dict``).
        """
        ruta = Path(ruta)
        try:
            texto = ruta.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            raise ErrorArchivoCaso(f"no se encontró el archivo {ruta}") from None
        except UnicodeDecodeError:
            raise ErrorFormatoJSON(f"el archivo {ruta} no está codificado en UTF-8") from None
        except OSError as error:
            raise ErrorArchivoCaso(
                f"no se pudo leer el archivo {ruta}: {error.strerror or error}"
            ) from None
        try:
            datos = json.loads(texto)
        except json.JSONDecodeError as error:
            raise ErrorFormatoJSON(
                f"el archivo {ruta.name} no es JSON válido (línea {error.lineno}, "
                f"columna {error.colno}): {error.msg}"
            ) from None
        return cls.desde_dict(datos, ruta_archivo=str(ruta))

    @classmethod
    def desde_dict(
        cls, datos: Mapping[str, Any], ruta_archivo: str | None = None
    ) -> CasoDistribucion:
        """Valida un diccionario con la estructura del JSON y crea el caso.

        Reglas:

        - La raíz es un objeto. Todas las claves del JSON de la guía son
          obligatorias, salvo ``descripcion``; las desconocidas se ignoran.
        - Enteros (``bool`` no cuenta como entero): minutos de viaje, descarga y
          demora, costos, ``dias``, ``semilla_base``, ``trabajadores`` y
          ``tamano_lote``. Reales (int o float finitos, no bool):
          ``probabilidad_incidente`` y ``meta_jornadas_puntuales``. Textos no
          vacíos: ids y horas.
        - Horas ``"HH:MM"`` válidas y ``hora_limite`` posterior a ``hora_salida``.
        - Minutos ≥ 0 y mínimo ≤ máximo, en la descarga y en cada viaje.
        - ``0 ≤ probabilidad_incidente ≤ 1``, ``0 ≤ meta_jornadas_puntuales ≤ 1``,
          costos ≥ 0, ``dias ≥ 1``, ``semilla_base ≥ 0``, ``trabajadores ≥ 1`` y
          ``tamano_lote ≥ 1``.
        - ``rutas`` es una lista no vacía. Cada ruta tiene un ``vehiculo_id``
          único y una lista no vacía de ``paradas``. Cada ``cliente_id`` es
          único en todo el caso.
        - Las paradas forman una cadena: desde la segunda, ``origen_id`` debe
          ser el ``cliente_id`` de la parada anterior. Así, el orden del
          arreglo y los tramos del JSON no se contradicen.

        Raises:
            ErrorValidacionCaso: con ``campo`` igual a la ruta del dato, p. ej.
                ``"rutas[1].paradas[0].viaje_max_minutos"``.
        """
        if not isinstance(datos, Mapping):
            raise ErrorValidacionCaso("la raíz del JSON debe ser un objeto { … }", "(raíz)")

        descripcion = datos.get("descripcion", "")
        if not isinstance(descripcion, str):
            raise ErrorValidacionCaso(
                f"debe ser un texto; se recibió {descripcion!r}", "descripcion"
            )
        hora_salida = _texto_caso(datos, "hora_salida", "")
        hora_limite = _texto_caso(datos, "hora_limite", "")
        minuto_salida = hora_a_minutos(hora_salida, "hora_salida")
        minuto_limite = hora_a_minutos(hora_limite, "hora_limite")
        if minuto_limite <= minuto_salida:
            raise ErrorValidacionCaso(
                f"debe ser posterior a la hora de salida ({hora_salida}); "
                f"se recibió {hora_limite}",
                "hora_limite",
            )
        descarga_min, descarga_max = _rango_caso(
            datos, "descarga_min_minutos", "descarga_max_minutos", ""
        )
        probabilidad = _real_caso(datos, "probabilidad_incidente", 0, 1)
        demora = _entero_caso(datos, "demora_incidente_minutos", "", 0)
        costo_vehiculo = _entero_caso(datos, "costo_vehiculo_usd", "", 0)
        penalizacion = _entero_caso(datos, "penalizacion_entrega_tardia_usd", "", 0)
        meta = _real_caso(datos, "meta_jornadas_puntuales", 0, 1)
        dias = _entero_caso(datos, "dias", "", 1)
        semilla_base = _entero_caso(datos, "semilla_base", "", 0)
        trabajadores = _entero_caso(datos, "trabajadores", "", 1)
        tamano_lote = _entero_caso(datos, "tamano_lote", "", 1)
        rutas = _validar_rutas(datos)

        return cls(
            descripcion=descripcion,
            hora_salida=hora_salida,
            hora_limite=hora_limite,
            minuto_salida=minuto_salida,
            minuto_limite=minuto_limite,
            descarga_min_minutos=descarga_min,
            descarga_max_minutos=descarga_max,
            probabilidad_incidente=probabilidad,
            demora_incidente_minutos=demora,
            costo_vehiculo_usd=costo_vehiculo,
            penalizacion_entrega_tardia_usd=penalizacion,
            meta_jornadas_puntuales=meta,
            dias=dias,
            semilla_base=semilla_base,
            trabajadores=trabajadores,
            tamano_lote=tamano_lote,
            rutas=rutas,
            ruta_archivo=ruta_archivo,
        )

    def a_dict(self) -> dict[str, Any]:
        """Diccionario serializable con la misma estructura del JSON.

        Es lo que se envía a los procesos (spawn). Cumple que
        ``CasoDistribucion.desde_dict(caso.a_dict())`` equivale a ``caso``
        (salvo ``ruta_archivo``).
        """
        return {
            "descripcion": self.descripcion,
            "hora_salida": self.hora_salida,
            "hora_limite": self.hora_limite,
            "descarga_min_minutos": self.descarga_min_minutos,
            "descarga_max_minutos": self.descarga_max_minutos,
            "probabilidad_incidente": self.probabilidad_incidente,
            "demora_incidente_minutos": self.demora_incidente_minutos,
            "costo_vehiculo_usd": self.costo_vehiculo_usd,
            "penalizacion_entrega_tardia_usd": self.penalizacion_entrega_tardia_usd,
            "meta_jornadas_puntuales": self.meta_jornadas_puntuales,
            "dias": self.dias,
            "semilla_base": self.semilla_base,
            "trabajadores": self.trabajadores,
            "tamano_lote": self.tamano_lote,
            "rutas": [
                {
                    "vehiculo_id": ruta.vehiculo_id,
                    "paradas": [
                        {
                            "cliente_id": parada.cliente_id,
                            "origen_id": parada.origen_id,
                            "viaje_min_minutos": parada.viaje_min_minutos,
                            "viaje_max_minutos": parada.viaje_max_minutos,
                        }
                        for parada in ruta.paradas
                    ],
                }
                for ruta in self.rutas
            ],
        }

    @property
    def entregas_por_dia(self) -> int:
        """Total de paradas de todas las rutas (12 en el caso de la guía, pero no es fijo)."""
        return sum(len(ruta.paradas) for ruta in self.rutas)

    @property
    def numero_vehiculos(self) -> int:
        """Cantidad de rutas (una por vehículo)."""
        return len(self.rutas)

    @property
    def ids_vehiculos(self) -> tuple[str, ...]:
        """``vehiculo_id`` de cada ruta, en el orden del JSON."""
        return tuple(ruta.vehiculo_id for ruta in self.rutas)

    @property
    def meta_exacta(self) -> Fraction:
        """La meta como fracción decimal exacta (``0.95 → 19/20``).

        Sirve para evaluar la meta sin errores de redondeo de ``float``.
        """
        return Fraction(repr(self.meta_jornadas_puntuales))

    def parametros_por_defecto(self) -> ParametrosEjecucion:
        """Valores iniciales de la GUI tomados del JSON.

        Son días, semilla, trabajadores, lote, probabilidad y demora.
        """
        return ParametrosEjecucion(
            dias=self.dias,
            semilla=self.semilla_base,
            trabajadores=self.trabajadores,
            tamano_lote=self.tamano_lote,
            probabilidad=self.probabilidad_incidente,
            demora=self.demora_incidente_minutos,
        )


# --------------------------------------------------------------------------
# Parámetros de una ejecución
# --------------------------------------------------------------------------


def _validar_entero_parametro(valor: Any, nombre: str, minimo: int) -> None:
    if not _es_entero(valor) or valor < minimo:
        raise ErrorParametro(
            f"debe ser un número entero mayor o igual a {minimo}; se recibió {valor!r}",
            ETIQUETAS_PARAMETROS[nombre],
        )


def _leer_entero(texto: str | None, nombre: str, minimo: int) -> int:
    etiqueta = ETIQUETAS_PARAMETROS[nombre]
    limpio = texto.strip() if isinstance(texto, str) else ""
    if not limpio:
        raise ErrorParametro(
            f"es obligatorio; escribe un número entero mayor o igual a {minimo}", etiqueta
        )
    if _PATRON_ENTERO.fullmatch(limpio) is None:
        raise ErrorParametro(
            f"debe ser un número entero, sin decimales; se recibió {limpio!r}", etiqueta
        )
    valor = int(limpio)
    if valor < minimo:
        raise ErrorParametro(
            f"debe ser un número entero mayor o igual a {minimo}; se recibió {valor}", etiqueta
        )
    return valor


def _leer_probabilidad(texto: str | None) -> float:
    etiqueta = ETIQUETAS_PARAMETROS["probabilidad"]
    limpio = texto.strip() if isinstance(texto, str) else ""
    if not limpio:
        raise ErrorParametro("es obligatoria; escribe un número entre 0 y 1", etiqueta)
    try:
        valor = float(limpio.replace(",", "."))
    except ValueError:
        valor = math.nan
    if not math.isfinite(valor) or not 0 <= valor <= 1:
        raise ErrorParametro(
            f"debe ser un número entre 0 y 1 (p. ej. 0,10 o 0.10); se recibió {limpio!r}",
            etiqueta,
        )
    return valor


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

        Guarda la probabilidad como ``float`` (``0`` → ``0.0``).

        Raises:
            ErrorParametro: con ``campo`` igual a la etiqueta del parámetro
                (``ETIQUETAS_PARAMETROS``).
        """
        _validar_entero_parametro(self.dias, "dias", 1)
        _validar_entero_parametro(self.semilla, "semilla", 0)
        _validar_entero_parametro(self.trabajadores, "trabajadores", 0)
        _validar_entero_parametro(self.tamano_lote, "tamano_lote", 1)
        if not _es_real(self.probabilidad) or not 0 <= self.probabilidad <= 1:
            raise ErrorParametro(
                f"debe ser un número entre 0 y 1; se recibió {self.probabilidad!r}",
                ETIQUETAS_PARAMETROS["probabilidad"],
            )
        object.__setattr__(self, "probabilidad", float(self.probabilidad))
        _validar_entero_parametro(self.demora, "demora", 0)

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
          se guarda ``0`` («no aplica»). Si se da, debe ser un entero ≥ 1.

        Los campos se revisan en el orden de la GUI y se informa el primero
        que falle.

        Raises:
            ErrorParametro: indicando el campo, p. ej. «días: debe ser un número
                entero mayor o igual a 1; se recibió 0».
        """
        return cls(
            dias=_leer_entero(dias, "dias", 1),
            semilla=_leer_entero(semilla, "semilla", 0),
            trabajadores=(
                0 if trabajadores is None else _leer_entero(trabajadores, "trabajadores", 1)
            ),
            tamano_lote=_leer_entero(tamano_lote, "tamano_lote", 1),
            probabilidad=_leer_probabilidad(probabilidad),
            demora=_leer_entero(demora, "demora", 0),
        )

    def a_dict(self) -> dict[str, Any]:
        """Diccionario serializable, que es lo que reciben los procesos."""
        return {
            "dias": self.dias,
            "semilla": self.semilla,
            "trabajadores": self.trabajadores,
            "tamano_lote": self.tamano_lote,
            "probabilidad": self.probabilidad,
            "demora": self.demora,
        }

    @classmethod
    def desde_dict(cls, datos: Mapping[str, Any]) -> ParametrosEjecucion:
        """Inverso de ``a_dict``. Valida con ``__post_init__``.

        Raises:
            ErrorParametro: si falta un parámetro o es inválido.
        """
        valores: dict[str, Any] = {}
        for nombre, etiqueta in ETIQUETAS_PARAMETROS.items():
            if nombre not in datos:
                raise ErrorParametro("falta este parámetro", etiqueta)
            valores[nombre] = datos[nombre]
        return cls(**valores)

    def clave_comparacion(self) -> tuple[int, int, int, float, int]:
        """Devuelve ``(dias, semilla, tamano_lote, probabilidad, demora)``.

        Dos ejecuciones se comparan (pestaña Comparación) si tienen la misma
        clave. El número de trabajadores no forma parte de ella.
        """
        return (self.dias, self.semilla, self.tamano_lote, self.probabilidad, self.demora)
