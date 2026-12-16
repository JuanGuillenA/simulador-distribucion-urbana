"""Registro de experimentos (CSV), información del entorno y comparación de modos.

- ``RegistroExperimentos``: agrega una fila a ``resultados/experimentos.csv``
  al terminar cada ejecución, cualquiera que sea su estado.
- ``InfoEntorno``: datos del equipo para ``resultados/entorno.json`` y para el
  diálogo «Entorno».
- ``ComparacionModos``: datos de la pestaña Comparación (S = Ts/Tp, E = S/p e
  igualdad de acumuladores). Está fuera de la GUI para poder probarla.

Este módulo no importa tkinter ni matplotlib a nivel de módulo. Las versiones
de Tk y matplotlib se consultan dentro de ``InfoEntorno.recolectar()``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Sequence

from distribucion.ejecucion import ModoEjecucion, ResumenEjecucion

#: Columnas del CSV antes de las columnas por vehículo.
COLUMNAS_INICIALES: Final[tuple[str, ...]] = (
    "id_ejecucion", "fecha_hora", "tamano", "modo", "trabajadores", "lote", "semilla",
    "probabilidad", "demora", "repeticion", "dias_completados", "segundos", "estado",
    "entregas_puntuales", "entregas_tardias", "jornadas_puntuales", "suma_retraso_min",
    "suma_costo_usd", "incidentes", "pct_entregas_puntuales", "pct_jornadas_puntuales",
    "retraso_promedio_min", "costo_promedio_usd",
)

#: Sufijos de las columnas por vehículo: ``<vehiculo_id>_pct_puntual`` y
#: ``<vehiculo_id>_tardias``, por cada vehículo del JSON y en su orden.
SUFIJOS_VEHICULO: Final[tuple[str, ...]] = ("_pct_puntual", "_tardias")

#: Columnas del CSV después de las columnas por vehículo.
COLUMNAS_FINALES: Final[tuple[str, ...]] = (
    "cumple_meta", "arranque_promedio_s", "utilizacion_promedio", "python", "tk",
    "metodo_inicio", "intervalo_sondeo_ms",
)


@dataclass(frozen=True)
class InfoEntorno:
    """Datos del equipo y del software en que se mide (guía, sección 8)."""

    sistema_operativo: str
    version_so: str
    arquitectura: str
    modelo_cpu: str
    nucleos_fisicos: int | None
    nucleos_logicos: int | None
    ram_gb: float | None
    python: str
    tk: str
    matplotlib: str
    metodo_inicio: str

    @classmethod
    def recolectar(cls) -> InfoEntorno:
        """Consulta el entorno actual; debe funcionar en macOS y en Windows.

        En macOS el modelo de CPU sale de ``sysctl -n machdep.cpu.brand_string``.
        Los núcleos y la RAM salen de ``psutil``. Las versiones de Tk y
        matplotlib se importan aquí dentro, no a nivel de módulo.
        """
        raise NotImplementedError("Fase 4")

    def a_dict(self) -> dict[str, Any]:
        """Diccionario serializable en JSON."""
        raise NotImplementedError("Fase 4")

    def guardar_json(self, ruta: Path) -> None:
        """Escribe ``a_dict()`` en ``ruta`` (UTF-8, con sangría)."""
        raise NotImplementedError("Fase 4")


class RegistroExperimentos:
    """Escribe una fila en ``resultados/experimentos.csv`` por cada ejecución terminada."""

    def __init__(self, ruta_csv: Path, ids_vehiculos: Sequence[str]) -> None:
        """Prepara el registro.

        El encabezado depende de los vehículos del JSON (ver ``columnas``).
        """
        raise NotImplementedError("Fase 4")

    def columnas(self) -> list[str]:
        """Encabezado completo.

        Es ``COLUMNAS_INICIALES``, luego las columnas por vehículo y al final
        ``COLUMNAS_FINALES``.
        """
        raise NotImplementedError("Fase 4")

    def siguiente_repeticion(self, resumen: ResumenEjecucion) -> int:
        """Número de repetición de una ejecución COMPLETADA (1, 2, 3…).

        Cuenta las filas completadas que ya están en el CSV con la misma
        configuración (tamaño, modo, trabajadores, lote, semilla, probabilidad y
        demora) y suma 1. Las filas canceladas o fallidas no cuentan; para
        ellas se puede guardar 0.
        """
        raise NotImplementedError("Fase 4")

    def registrar(self, resumen: ResumenEjecucion, entorno: InfoEntorno) -> dict[str, str]:
        """Agrega la fila de ``resumen`` (crea el archivo con encabezado si no existe).

        Returns:
            La fila escrita.
        """
        raise NotImplementedError("Fase 4")

    def leer(self) -> list[dict[str, str]]:
        """Filas actuales del CSV (lista vacía si no existe)."""
        raise NotImplementedError("Fase 4")


@dataclass(frozen=True)
class FilaComparacion:
    """Una fila de la pestaña Comparación.

    ``aceleramiento`` y ``eficiencia`` son ``None`` en la fila secuencial o si
    falta el resultado secuencial. ``acumulador_identico`` compara con el
    secuencial y es ``None`` si este falta.
    """

    etiqueta: str
    modo: ModoEjecucion
    trabajadores: int
    segundos: float
    rendimiento_dias_s: float
    aceleramiento: float | None
    eficiencia: float | None
    acumulador_identico: bool | None


class ComparacionModos:
    """Último resultado COMPLETADO de cada modo, para una misma configuración.

    Guarda un resultado por modo: el secuencial y uno por cada número de
    trabajadores p. Las ejecuciones canceladas o fallidas no se guardan (no
    sirven para calcular aceleramiento). Si llega un resultado con otra
    ``clave_comparacion()``, se descarta lo anterior.
    """

    def __init__(self) -> None:
        """Comparación vacía."""
        raise NotImplementedError("Fase 4")

    def registrar(self, resumen: ResumenEjecucion) -> None:
        """Guarda ``resumen`` si está COMPLETADA (reemplaza el anterior del mismo modo y p)."""
        raise NotImplementedError("Fase 4")

    def filas(self) -> list[FilaComparacion]:
        """Filas para mostrar: secuencial primero y luego multiproceso por p creciente.

        Calcula ``S = Ts / Tp``, ``E = S / p`` y si los acumuladores enteros
        son idénticos al secuencial (✓/✗).
        """
        raise NotImplementedError("Fase 4")

    def limpiar(self) -> None:
        """Olvida todos los resultados guardados."""
        raise NotImplementedError("Fase 4")
