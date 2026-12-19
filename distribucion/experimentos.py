"""Registro de experimentos (CSV), información del entorno y comparación de modos.

- ``RegistroExperimentos``: agrega una fila a ``resultados/experimentos.csv``
  al terminar cada ejecución, cualquiera que sea su estado.
- ``InfoEntorno``: datos del equipo para ``resultados/entorno.json`` y para el
  diálogo «Entorno».
- ``ComparacionModos``: datos de la pestaña Comparación (S = Ts/Tp, E = S/p e
  igualdad de acumuladores). Está fuera de la GUI para poder probarla.

Este módulo no carga tkinter ni matplotlib a nivel de módulo. La versión de
matplotlib se consulta sin importar el paquete gráfico.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any, Final, Sequence

from distribucion.constantes import METODO_INICIO
from distribucion.ejecucion import EstadoEjecucion, ModoEjecucion, ResumenEjecucion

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
        matplotlib se consulta sin cargar el paquete gráfico.
        """
        import tkinter

        import psutil

        modelo_cpu = platform.processor() or platform.uname().processor
        if sys.platform == "darwin":
            consulta = subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                capture_output=True, text=True, check=False,
            )
            if consulta.returncode == 0 and consulta.stdout.strip():
                modelo_cpu = consulta.stdout.strip()
        return cls(
            sistema_operativo=platform.system(),
            version_so=platform.version(),
            arquitectura=platform.machine(),
            modelo_cpu=modelo_cpu or "no disponible",
            nucleos_fisicos=psutil.cpu_count(logical=False),
            nucleos_logicos=psutil.cpu_count(logical=True),
            ram_gb=round(psutil.virtual_memory().total / (1024 ** 3), 2),
            python=platform.python_version(),
            tk=str(tkinter.TkVersion),
            matplotlib=version("matplotlib"),
            metodo_inicio=METODO_INICIO,
        )

    def a_dict(self) -> dict[str, Any]:
        """Diccionario serializable en JSON."""
        return {
            "sistema_operativo": self.sistema_operativo,
            "version_so": self.version_so,
            "arquitectura": self.arquitectura,
            "modelo_cpu": self.modelo_cpu,
            "nucleos_fisicos": self.nucleos_fisicos,
            "nucleos_logicos": self.nucleos_logicos,
            "ram_gb": self.ram_gb,
            "python": self.python,
            "tk": self.tk,
            "matplotlib": self.matplotlib,
            "metodo_inicio": self.metodo_inicio,
        }

    def guardar_json(self, ruta: Path) -> None:
        """Escribe ``a_dict()`` en ``ruta`` (UTF-8, con sangría)."""
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(
            json.dumps(self.a_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


class RegistroExperimentos:
    """Escribe una fila en ``resultados/experimentos.csv`` por cada ejecución terminada."""

    def __init__(self, ruta_csv: Path, ids_vehiculos: Sequence[str]) -> None:
        """Prepara el registro.

        El encabezado depende de los vehículos del JSON (ver ``columnas``).
        """
        self.ruta_csv = ruta_csv
        self.ids_vehiculos = tuple(ids_vehiculos)

    def columnas(self) -> list[str]:
        """Encabezado completo.

        Es ``COLUMNAS_INICIALES``, luego las columnas por vehículo y al final
        ``COLUMNAS_FINALES``.
        """
        columnas = list(COLUMNAS_INICIALES)
        for vehiculo in self.ids_vehiculos:
            columnas.extend(f"{vehiculo}{sufijo}" for sufijo in SUFIJOS_VEHICULO)
        return columnas + list(COLUMNAS_FINALES)

    @staticmethod
    def _clave_resumen(resumen: ResumenEjecucion) -> tuple[str, ...]:
        p = resumen.parametros
        return (
            str(p.dias), resumen.modo.value, str(resumen.trabajadores),
            str(p.tamano_lote), str(p.semilla), str(p.probabilidad), str(p.demora),
        )

    @staticmethod
    def _clave_fila(fila: dict[str, str]) -> tuple[str, ...]:
        return tuple(fila[nombre] for nombre in (
            "tamano", "modo", "trabajadores", "lote", "semilla", "probabilidad", "demora",
        ))

    def siguiente_repeticion(self, resumen: ResumenEjecucion) -> int:
        """Número de repetición de una ejecución COMPLETADA (1, 2, 3…).

        Cuenta las filas completadas que ya están en el CSV con la misma
        configuración (tamaño, modo, trabajadores, lote, semilla, probabilidad y
        demora) y suma 1. Las filas canceladas o fallidas no cuentan; para
        ellas se puede guardar 0.
        """
        if resumen.estado is not EstadoEjecucion.COMPLETADA:
            return 0
        clave = self._clave_resumen(resumen)
        repeticiones = [
            int(fila["repeticion"]) for fila in self.leer()
            if fila["estado"] == EstadoEjecucion.COMPLETADA.value
            and self._clave_fila(fila) == clave
        ]
        return max(repeticiones, default=0) + 1

    def registrar(self, resumen: ResumenEjecucion, entorno: InfoEntorno) -> dict[str, str]:
        """Agrega la fila de ``resumen`` (crea el archivo con encabezado si no existe).

        Returns:
            La fila escrita.
        """
        repeticion = self.siguiente_repeticion(resumen)
        p = resumen.parametros
        a = resumen.acumulador
        i = resumen.indicadores

        def texto(valor: object) -> str:
            return "" if valor is None else str(valor)

        fila = {
            "id_ejecucion": resumen.id_ejecucion,
            "fecha_hora": resumen.fecha_hora,
            "tamano": str(p.dias),
            "modo": resumen.modo.value,
            "trabajadores": str(resumen.trabajadores),
            "lote": str(p.tamano_lote),
            "semilla": str(p.semilla),
            "probabilidad": str(p.probabilidad),
            "demora": str(p.demora),
            "repeticion": str(repeticion),
            "dias_completados": str(resumen.dias_completados),
            "segundos": str(resumen.segundos),
            "estado": resumen.estado.value,
            "entregas_puntuales": str(a.entregas_puntuales),
            "entregas_tardias": str(a.entregas_tardias),
            "jornadas_puntuales": str(a.jornadas_puntuales),
            "suma_retraso_min": str(a.suma_retraso_min),
            "suma_costo_usd": str(a.suma_costo_usd),
            "incidentes": str(a.incidentes),
            "pct_entregas_puntuales": texto(i.pct_entregas_puntuales),
            "pct_jornadas_puntuales": texto(i.pct_jornadas_puntuales),
            "retraso_promedio_min": texto(i.retraso_promedio_min),
            "costo_promedio_usd": texto(i.costo_promedio_usd),
            "cumple_meta": texto(i.cumple_meta),
            "arranque_promedio_s": texto(resumen.arranque_promedio_s),
            "utilizacion_promedio": texto(resumen.utilizacion_promedio),
            "python": entorno.python,
            "tk": entorno.tk,
            "metodo_inicio": resumen.metodo_inicio,
            "intervalo_sondeo_ms": str(resumen.intervalo_sondeo_ms),
        }
        por_vehiculo = {v.vehiculo_id: v for v in i.por_vehiculo}
        for vehiculo in self.ids_vehiculos:
            indicador = por_vehiculo.get(vehiculo)
            fila[f"{vehiculo}_pct_puntual"] = texto(
                indicador.pct_puntual if indicador is not None else None
            )
            fila[f"{vehiculo}_tardias"] = texto(
                indicador.tardias if indicador is not None else None
            )
        columnas = self.columnas()
        self.ruta_csv.parent.mkdir(parents=True, exist_ok=True)
        existe = self.ruta_csv.exists()
        if existe:
            with self.ruta_csv.open(newline="", encoding="utf-8-sig") as archivo:
                encabezado = next(csv.reader(archivo), None)
            if encabezado != columnas:
                raise ValueError("el CSV existente tiene columnas incompatibles con este caso")
        with self.ruta_csv.open("a", newline="", encoding="utf-8") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=columnas)
            if not existe:
                escritor.writeheader()
            escritor.writerow(fila)
        return {columna: fila[columna] for columna in columnas}

    def leer(self) -> list[dict[str, str]]:
        """Filas actuales del CSV (lista vacía si no existe)."""
        if not self.ruta_csv.exists():
            return []
        with self.ruta_csv.open(newline="", encoding="utf-8-sig") as archivo:
            lector = csv.DictReader(archivo)
            if lector.fieldnames != self.columnas():
                raise ValueError("el CSV existente tiene columnas incompatibles con este caso")
            return list(lector)


def texto_trabajadores(cantidad: int) -> str:
    """«1 trabajador», «2 trabajadores» o, en secuencial (0), «sin trabajadores»."""
    if cantidad == 0:
        return "sin trabajadores"
    return f"{cantidad} trabajador" + ("" if cantidad == 1 else "es")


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
        self._clave: tuple[int, int, int, float, int] | None = None
        self._secuencial: ResumenEjecucion | None = None
        self._paralelos: dict[int, ResumenEjecucion] = {}

    def registrar(self, resumen: ResumenEjecucion) -> None:
        """Guarda ``resumen`` si está COMPLETADA (reemplaza el anterior del mismo modo y p)."""
        if resumen.estado is not EstadoEjecucion.COMPLETADA:
            return
        clave = resumen.parametros.clave_comparacion()
        if self._clave != clave:
            self.limpiar()
            self._clave = clave
        if resumen.modo is ModoEjecucion.SECUENCIAL:
            self._secuencial = resumen
        else:
            self._paralelos[resumen.trabajadores] = resumen

    def filas(self) -> list[FilaComparacion]:
        """Filas para mostrar: secuencial primero y luego multiproceso por p creciente.

        Calcula ``S = Ts / Tp``, ``E = S / p`` y si los acumuladores enteros
        son idénticos al secuencial (✓/✗).
        """
        resultados = (
            ([self._secuencial] if self._secuencial is not None else [])
            + [self._paralelos[p] for p in sorted(self._paralelos)]
        )
        filas: list[FilaComparacion] = []
        for resumen in resultados:
            segundos = resumen.segundos
            secuencial = self._secuencial
            es_paralelo = resumen.modo is ModoEjecucion.MULTIPROCESO
            aceleramiento = (
                secuencial.segundos / segundos
                if es_paralelo and secuencial is not None and segundos > 0 else None
            )
            filas.append(FilaComparacion(
                etiqueta=(
                    f"Multiproceso · {texto_trabajadores(resumen.trabajadores)}"
                    if es_paralelo else "Secuencial"
                ),
                modo=resumen.modo,
                trabajadores=resumen.trabajadores,
                segundos=segundos,
                rendimiento_dias_s=(resumen.dias_completados / segundos if segundos > 0 else 0),
                aceleramiento=aceleramiento,
                eficiencia=(
                    aceleramiento / resumen.trabajadores
                    if aceleramiento is not None and resumen.trabajadores > 0 else None
                ),
                acumulador_identico=(
                    resumen.acumulador == secuencial.acumulador
                    if es_paralelo and secuencial is not None else None
                ),
            ))
        return filas

    def limpiar(self) -> None:
        """Olvida todos los resultados guardados."""
        self._clave = None
        self._secuencial = None
        self._paralelos.clear()
