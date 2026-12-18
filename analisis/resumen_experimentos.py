"""Tabla y gráficas de las 18 ejecuciones experimentales (guía, sección 8).

Uso::

    python -m analisis.resumen_experimentos

Lee ``resultados/experimentos.csv`` y toma solo las filas COMPLETADAS con la
configuración experimental. Comprueba que haya 3 repeticiones por cada
combinación de N y modo (18 filas) y genera ``resultados/resumen_tiempos.csv``,
``resultados/resumen_tiempos.md`` y las gráficas de ``resultados/graficas/``.

Si faltan ejecuciones no genera nada: indica cuáles faltan y termina con
código 1. Sirve para revisar el avance mientras se hacen las mediciones.

La configuración experimental (semilla, lote, probabilidad y demora) se toma
de los valores por defecto del JSON original, que son los que fija la guía. Los
tamaños y los modos son el diseño del experimento.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from typing import TYPE_CHECKING, Any, Callable, Final, Sequence

from distribucion.configuracion import CasoDistribucion, ErrorConfiguracion, ParametrosEjecucion
from distribucion.constantes import (
    DIR_RESULTADOS, RUTA_CASO_POR_DEFECTO, RUTA_EXPERIMENTOS_CSV,
)
from distribucion.ejecucion import EstadoEjecucion, ModoEjecucion

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure

#: Tamaños N del experimento (guía, sección 8).
TAMANOS_EXPERIMENTO: Final[tuple[int, ...]] = (10_000, 100_000)

#: Modos del experimento como ``(modo, trabajadores)``; 0 = no aplica.
MODOS_EXPERIMENTO: Final[tuple[tuple[str, int], ...]] = (
    ("secuencial", 0),
    ("multiproceso", 1),
    ("multiproceso", 2),
)

#: Repeticiones por combinación de tamaño y modo.
REPETICIONES: Final[int] = 3

#: Columnas enteras que deben coincidir en todas las filas de un mismo N. Se
#: suman las columnas ``<vehículo>_tardias``, que dependen del JSON.
COLUMNAS_ENTERAS: Final[tuple[str, ...]] = (
    "dias_completados", "entregas_puntuales", "entregas_tardias", "jornadas_puntuales",
    "suma_retraso_min", "suma_costo_usd", "incidentes",
)

#: Colores por modo, iguales en todas las gráficas, y por parte del desglose.
COLORES_MODO: Final[dict[tuple[str, int], str]] = {
    ("secuencial", 0): "#257de0",
    ("multiproceso", 1): "#f47230",
    ("multiproceso", 2): "#00b894",
}
COLORES_DESGLOSE: Final[tuple[str, ...]] = ("#f2a600", "#6a4ce2", "#ee7fac")
TINTA: Final[str] = "#191919"
TINTA_SECUNDARIA: Final[str] = "#666666"
REJILLA: Final[str] = "#e6e6e6"

#: Fondo blanco de los valores, para que la rejilla no los cruce.
FONDO_TEXTO: Final[dict[str, Any]] = {"facecolor": "white", "edgecolor": "none", "pad": 1.5}


@dataclass(frozen=True)
class FilaResumen:
    """Tiempos de una combinación (N, modo, p) y sus métricas.

    ``rendimiento = N / promedio``, ``S = Ts / Tp`` y ``E = S / p``. ``S`` y
    ``E`` son ``None`` en la fila secuencial. No se asume que ``S > 1``.
    """

    tamano: int
    modo: str
    trabajadores: int
    tiempos: tuple[float, ...]
    promedio: float
    minimo: float
    maximo: float
    rendimiento_dias_s: float
    aceleramiento: float | None
    eficiencia: float | None


@dataclass(frozen=True)
class Desglose:
    """En qué se va el tiempo de una combinación multiproceso (promedio por trabajador).

    - ``arranque_s``: de ``start()`` al mensaje ``listo`` (spawn e importaciones).
    - ``computo_s``: tiempo simulando lotes (``utilización × segundos``).
    - ``coordinacion_s``: el resto hasta el tiempo total. Reúne crear los
      procesos, esperar en las colas, los sondeos de la GUI, consolidar y cerrar.
    """

    tamano: int
    trabajadores: int
    arranque_s: float
    computo_s: float
    coordinacion_s: float


# --------------------------------------------------------------------------
# Lectura y verificación
# --------------------------------------------------------------------------


def leer_experimentos(ruta: Path) -> list[dict[str, str]]:
    """Lee el CSV de experimentos.

    Raises:
        FileNotFoundError: si todavía no existe.
        ValueError: si le faltan columnas.
    """
    if not ruta.exists():
        raise FileNotFoundError(f"no existe {ruta}; haga primero las ejecuciones desde la GUI")
    with ruta.open(newline="", encoding="utf-8-sig") as archivo:
        lector = csv.DictReader(archivo)
        necesarias = {
            "id_ejecucion", "tamano", "modo", "trabajadores", "lote", "semilla", "probabilidad",
            "demora", "repeticion", "segundos", "estado", "arranque_promedio_s",
            "utilizacion_promedio", "python", "tk", *COLUMNAS_ENTERAS,
        }
        faltantes = sorted(necesarias - set(lector.fieldnames or ()))
        if faltantes:
            raise ValueError(f"al CSV le faltan columnas: {', '.join(faltantes)}")
        return list(lector)


def filtrar_experimentales(
    filas: Sequence[dict[str, str]], referencia: ParametrosEjecucion
) -> list[dict[str, str]]:
    """Filas COMPLETADAS con la semilla, el lote, la probabilidad y la demora de ``referencia``.

    También descarta los tamaños y los modos que no son parte del diseño (por
    ejemplo, las ejecuciones de validación con 23 jornadas).
    """
    return [
        fila for fila in filas
        if fila["estado"] == EstadoEjecucion.COMPLETADA.value
        and int(fila["semilla"]) == referencia.semilla
        and int(fila["lote"]) == referencia.tamano_lote
        and float(fila["probabilidad"]) == referencia.probabilidad
        and int(fila["demora"]) == referencia.demora
        and int(fila["tamano"]) in TAMANOS_EXPERIMENTO
        and _modo(fila) in MODOS_EXPERIMENTO
    ]


def verificar_repeticiones(filas: Sequence[dict[str, str]]) -> None:
    """Comprueba que haya ``REPETICIONES`` filas por cada (N, modo, p) del experimento.

    Raises:
        ValueError: indicando qué combinaciones faltan o sobran.
    """
    problemas: list[str] = []
    for tamano in TAMANOS_EXPERIMENTO:
        for modo in MODOS_EXPERIMENTO:
            grupo = _grupo(filas, tamano, modo)
            if len(grupo) == REPETICIONES:
                continue
            detalle = f"N = {_entero(tamano)}, {_etiqueta(modo)}: {len(grupo)} de {REPETICIONES}"
            if len(grupo) > REPETICIONES:
                ids = ", ".join(fila["id_ejecucion"] for fila in grupo)
                detalle += f" (sobran {len(grupo) - REPETICIONES}; están {ids})"
            problemas.append(detalle)
    if problemas:
        raise ValueError(
            "las repeticiones no están completas:\n  - " + "\n  - ".join(problemas)
        )


def verificar_entorno(filas: Sequence[dict[str, str]]) -> None:
    """Comprueba que todas las filas tengan la misma versión de Python y de Tk.

    Los tiempos solo se comparan si salen del mismo equipo. Versiones distintas
    delatan que se mezclaron ejecuciones de otra computadora.

    Raises:
        ValueError: si hay más de una combinación de versiones.
    """
    versiones = sorted({(fila["python"], fila["tk"]) for fila in filas})
    if len(versiones) > 1:
        texto = "; ".join(f"Python {python} con Tk {tk}" for python, tk in versiones)
        raise ValueError(f"hay ejecuciones de entornos distintos: {texto}")


def verificar_indicadores(filas: Sequence[dict[str, str]]) -> dict[int, bool]:
    """Indica, por cada N, si los indicadores enteros coinciden en todas sus filas."""
    resultado: dict[int, bool] = {}
    for tamano in sorted({int(fila["tamano"]) for fila in filas}):
        grupo = [fila for fila in filas if int(fila["tamano"]) == tamano]
        columnas = [
            columna for columna in grupo[0]
            if columna in COLUMNAS_ENTERAS or columna.endswith("_tardias")
        ]
        resultado[tamano] = len({
            tuple(int(fila[columna]) for columna in columnas) for fila in grupo
        }) == 1
    return resultado


# --------------------------------------------------------------------------
# Cálculo
# --------------------------------------------------------------------------


def calcular_resumen(filas: Sequence[dict[str, str]]) -> list[FilaResumen]:
    """Agrupa por (N, modo, p) y calcula tiempos, rendimiento, S y E."""
    resumen: list[FilaResumen] = []
    for tamano in TAMANOS_EXPERIMENTO:
        promedio_secuencial: float | None = None
        for modo in MODOS_EXPERIMENTO:
            grupo = _grupo(filas, tamano, modo)
            if not grupo:
                continue
            tiempos = tuple(float(fila["segundos"]) for fila in grupo)
            promedio = sum(tiempos) / len(tiempos)
            nombre, trabajadores = modo
            aceleramiento: float | None = None
            if nombre == ModoEjecucion.SECUENCIAL.value:
                promedio_secuencial = promedio
            elif promedio_secuencial is not None:
                aceleramiento = promedio_secuencial / promedio
            resumen.append(FilaResumen(
                tamano=tamano, modo=nombre, trabajadores=trabajadores, tiempos=tiempos,
                promedio=promedio, minimo=min(tiempos), maximo=max(tiempos),
                rendimiento_dias_s=tamano / promedio,
                aceleramiento=aceleramiento,
                eficiencia=None if aceleramiento is None else aceleramiento / trabajadores,
            ))
    return resumen


def calcular_desglose(filas: Sequence[dict[str, str]]) -> list[Desglose]:
    """Promedia arranque, cómputo y coordinación de cada combinación multiproceso."""
    desgloses: list[Desglose] = []
    for tamano in TAMANOS_EXPERIMENTO:
        for modo in MODOS_EXPERIMENTO:
            grupo = [
                fila for fila in _grupo(filas, tamano, modo)
                if fila["arranque_promedio_s"] and fila["utilizacion_promedio"]
            ]
            if modo[1] == 0 or not grupo:
                continue
            n = len(grupo)
            total = sum(float(fila["segundos"]) for fila in grupo) / n
            arranque = sum(float(fila["arranque_promedio_s"]) for fila in grupo) / n
            computo = sum(
                float(fila["utilizacion_promedio"]) * float(fila["segundos"]) for fila in grupo
            ) / n
            desgloses.append(Desglose(
                tamano, modo[1], arranque, computo, max(0.0, total - arranque - computo)
            ))
    return desgloses


# --------------------------------------------------------------------------
# Salida
# --------------------------------------------------------------------------


def escribir_resumen(
    resumen: Sequence[FilaResumen], ruta_csv: Path, ruta_md: Path,
    filas: Sequence[dict[str, str]] = (), entorno: dict[str, Any] | None = None,
) -> None:
    """Escribe ``resumen_tiempos.csv`` y ``resumen_tiempos.md``.

    Con ``filas``, el Markdown agrega la comprobación de indicadores, los
    indicadores empresariales y el desglose del tiempo. Con ``entorno``, el
    equipo en que se midió.
    """
    ruta_csv.parent.mkdir(parents=True, exist_ok=True)
    ruta_md.parent.mkdir(parents=True, exist_ok=True)
    nombres_tiempos = [f"t{i}_s" for i in range(1, REPETICIONES + 1)]
    with ruta_csv.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow([
            "tamano", "modo", "trabajadores", *nombres_tiempos, "promedio_s", "minimo_s",
            "maximo_s", "rendimiento_dias_s", "aceleramiento", "eficiencia",
        ])
        for f in resumen:
            escritor.writerow([
                f.tamano, f.modo, f.trabajadores, *f.tiempos, f.promedio, f.minimo, f.maximo,
                f.rendimiento_dias_s, _o_vacio(f.aceleramiento), _o_vacio(f.eficiencia),
            ])

    partes = [
        "# Resumen de las ejecuciones experimentales\n\n"
        "Archivo generado por `python -m analisis.resumen_experimentos`; no editar a mano.\n"
    ]
    if entorno:
        partes.append(
            f"**Equipo:** {entorno['modelo_cpu']}, {entorno['nucleos_fisicos']} núcleos físicos "
            f"y {entorno['nucleos_logicos']} lógicos, {_decimal(entorno['ram_gb'], 1)} GB de RAM; "
            f"{entorno['sistema_operativo']}; Python {entorno['python']}, Tk {entorno['tk']}, "
            f"inicio de procesos `{entorno['metodo_inicio']}`.\n"
        )
    partes.append("## Tiempos, aceleramiento y eficiencia\n\n" + _tabla(
        ["N", "Modo", *(f"t{i} (s)" for i in range(1, REPETICIONES + 1)), "Promedio (s)",
         "Mín. (s)", "Máx. (s)", "Rendimiento (días/s)", "S = Ts/Tp", "E = S/p"],
        [[
            _entero(f.tamano), _etiqueta((f.modo, f.trabajadores)),
            *(_decimal(t, 3) for t in f.tiempos), _decimal(f.promedio, 3), _decimal(f.minimo, 3),
            _decimal(f.maximo, 3), _entero(f.rendimiento_dias_s), _decimal(f.aceleramiento, 2),
            _decimal(f.eficiencia, 2),
        ] for f in resumen],
    ))
    if filas:
        partes.append(_seccion_desglose(filas))
        partes.append(_seccion_indicadores(filas))
    ruta_md.write_text("\n".join(partes), encoding="utf-8")


def _seccion_desglose(filas: Sequence[dict[str, str]]) -> str:
    return (
        "## En qué se va el tiempo multiproceso\n\n"
        "Promedio por trabajador. «Coordinación» es lo que no es arranque ni cómputo: crear los "
        "procesos, esperar en las colas, sondeos de la GUI, consolidar y cerrar.\n\n"
    ) + _tabla(
        ["N", "Trabajadores", "Arranque (s)", "Cómputo (s)", "Coordinación (s)"],
        [[
            _entero(d.tamano), str(d.trabajadores), _decimal(d.arranque_s, 3),
            _decimal(d.computo_s, 3), _decimal(d.coordinacion_s, 3),
        ] for d in calcular_desglose(filas)],
    )


def _seccion_indicadores(filas: Sequence[dict[str, str]]) -> str:
    iguales = verificar_indicadores(filas)
    comprobacion = "\n".join(
        f"- N = {_entero(tamano)}: "
        + ("todos los indicadores enteros coinciden en sus "
           f"{sum(int(fila['tamano']) == tamano for fila in filas)} ejecuciones ✓"
           if coincide else "**hay indicadores enteros distintos ✗**")
        for tamano, coincide in iguales.items()
    )
    vehiculos = [
        columna.removesuffix("_pct_puntual") for columna in filas[0]
        if columna.endswith("_pct_puntual")
    ]
    tabla: list[list[str]] = []
    for tamano in iguales:
        fila = next(fila for fila in filas if int(fila["tamano"]) == tamano)
        tabla.append([
            _entero(tamano), _decimal(float(fila["pct_entregas_puntuales"]), 2),
            _decimal(float(fila["pct_jornadas_puntuales"]), 2),
            _decimal(float(fila["retraso_promedio_min"]), 4),
            _decimal(float(fila["costo_promedio_usd"]), 2),
            *(f"{_decimal(float(fila[f'{v}_pct_puntual']), 2)} % · "
              f"{_entero(int(fila[f'{v}_tardias']))}" for v in vehiculos),
            "sí" if fila["cumple_meta"] == "True" else "no",
        ])
    return f"## Indicadores empresariales\n\n{comprobacion}\n\n" + _tabla(
        ["N", "Entregas puntuales (%)", "Jornadas puntuales (%)", "Retraso por entrega (min)",
         "Costo diario (USD)", *(f"{v}: puntuales · tardías" for v in vehiculos),
         "¿Cumple la meta?"],
        tabla,
    )


def generar_graficas(
    resumen: Sequence[FilaResumen], filas: Sequence[dict[str, str]], directorio: Path
) -> list[Path]:
    """Genera las gráficas de tiempos, aceleramiento, eficiencia y desglose.

    - Tiempos: promedio con barras de mínimo a máximo.
    - Aceleramiento y eficiencia.
    - Desglose arranque / cómputo / coordinación, a partir de los datos del monitor.

    Returns:
        Rutas de los PNG generados.
    """
    directorio.mkdir(parents=True, exist_ok=True)
    paralelas = [f for f in resumen if f.aceleramiento is not None]
    figuras = {
        "tiempos.png": _figura_barras(
            resumen, "Tiempo por modo (promedio de 3; la línea va del mínimo al máximo)",
            "Segundos", lambda f: f.promedio, lambda v: f"{_decimal(v, 2)} s",
            intervalo=True, misma_escala=False,
        ),
        "aceleramiento.png": _figura_barras(
            paralelas, "Aceleramiento frente al modo secuencial (S = Ts / Tp)",
            "S", lambda f: f.aceleramiento or 0.0, lambda v: _decimal(v, 2),
            referencia="S = 1 (igual que el secuencial)",
        ),
        "eficiencia.png": _figura_barras(
            paralelas, "Eficiencia por trabajador (E = S / p)",
            "E", lambda f: f.eficiencia or 0.0, lambda v: _decimal(v, 2),
            referencia="E = 1 (aprovechamiento total)",
        ),
        "desglose.png": _figura_desglose(calcular_desglose(filas)),
    }
    rutas: list[Path] = []
    for nombre, figura in figuras.items():
        ruta = directorio / nombre
        figura.savefig(ruta, dpi=200, facecolor="white", bbox_inches="tight")
        rutas.append(ruta)
    return rutas


def _figura_base(titulo: str, paneles: int, misma_escala: bool) -> tuple[Figure, list[Axes]]:
    """Una figura con un panel por cada N, sin pyplot para no depender de una ventana."""
    from matplotlib.figure import Figure

    figura = Figure(figsize=(8.4, 3.9), facecolor="white", layout="constrained")
    figura.get_layout_engine().set(wspace=0.08)
    ejes = figura.subplots(1, paneles, squeeze=False, sharey=misma_escala)[0]
    figura.suptitle(titulo, x=0.01, ha="left", fontsize=11.5, fontweight="bold", color=TINTA)
    for eje in ejes:
        for borde in ("top", "right", "left"):
            eje.spines[borde].set_visible(False)
        eje.spines["bottom"].set_color(TINTA_SECUNDARIA)
        eje.tick_params(colors=TINTA_SECUNDARIA, length=0, labelsize=9)
        eje.set_axisbelow(True)
    return figura, list(ejes)


def _figura_barras(
    resumen: Sequence[FilaResumen], titulo: str, eje_y: str,
    valor: Callable[[FilaResumen], float], texto: Callable[[float], str],
    intervalo: bool = False, misma_escala: bool = True, referencia: str | None = None,
) -> Figure:
    """Barras por modo, con un panel por N y el valor sobre cada barra."""
    from matplotlib.ticker import FuncFormatter

    tamanos = sorted({f.tamano for f in resumen})
    figura, ejes = _figura_base(titulo, len(tamanos), misma_escala)
    tope_comun = max([valor(f) for f in resumen] + ([1.0] if referencia else []))
    for eje, tamano in zip(ejes, tamanos):
        grupo = [f for f in resumen if f.tamano == tamano]
        tope = tope_comun if misma_escala else max(
            f.maximo if intervalo else valor(f) for f in grupo
        )
        for x, f in enumerate(grupo):
            alto = valor(f)
            eje.bar(x, alto, width=0.42, color=COLORES_MODO[f.modo, f.trabajadores])
            cima = alto
            if intervalo:
                eje.vlines(x, f.minimo, f.maximo, color=TINTA, linewidth=1.5)
                eje.hlines((f.minimo, f.maximo), x - 0.06, x + 0.06, color=TINTA, linewidth=1.5)
                cima = f.maximo
            # Una etiqueta pegada a la línea de referencia no se lee: se sube.
            if referencia and 0.9 < cima < 1.0:
                cima = 1.0
            eje.text(x, cima + tope * 0.025, texto(alto), ha="center", va="bottom",
                     fontsize=10, color=TINTA, bbox=FONDO_TEXTO)
        if referencia:
            eje.axhline(1, color=TINTA_SECUNDARIA, linewidth=1.5, linestyle=(0, (6, 4)), zorder=2)
        eje.set_title(f"N = {_entero(tamano)} jornadas", loc="left", fontsize=10, color=TINTA)
        eje.set_xticks(
            range(len(grupo)), [_etiqueta((f.modo, f.trabajadores), corta=True) for f in grupo]
        )
        eje.set_xlim(-0.6, len(grupo) - 0.4)
        eje.set_ylim(0, tope * 1.16)
        eje.grid(axis="y", color=REJILLA, linewidth=1)
        eje.yaxis.set_major_formatter(FuncFormatter(lambda v, _pos: f"{v:g}".replace(".", ",")))
    ejes[0].set_ylabel(eje_y, color=TINTA_SECUNDARIA, fontsize=9)
    if referencia:
        figura.text(0.01, -0.01, f"Línea discontinua: {referencia}.", ha="left", va="top",
                    fontsize=9, color=TINTA_SECUNDARIA)
    return figura


def _figura_desglose(desgloses: Sequence[Desglose]) -> Figure:
    """Barras horizontales apiladas: arranque, cómputo y coordinación."""
    from matplotlib.ticker import FuncFormatter

    tamanos = sorted({d.tamano for d in desgloses})
    figura, ejes = _figura_base(
        "En qué se va el tiempo multiproceso (promedio por trabajador)", max(1, len(tamanos)),
        False,
    )
    figura.set_figheight(2.9)
    partes = ("Arranque (spawn e importaciones)", "Cómputo", "Coordinación y cierre")
    for eje, tamano in zip(ejes, tamanos):
        grupo = [d for d in desgloses if d.tamano == tamano]
        tope = max(d.arranque_s + d.computo_s + d.coordinacion_s for d in grupo)
        for y, d in enumerate(grupo):
            inicio = 0.0
            for parte, color, segundos in zip(
                partes, COLORES_DESGLOSE, (d.arranque_s, d.computo_s, d.coordinacion_s)
            ):
                eje.barh(y, segundos, left=inicio, height=0.42, color=color, edgecolor="white",
                         linewidth=1.5, label=parte if y == 0 else None)
                if segundos > tope * 0.13:  # solo si el texto cabe dentro
                    eje.text(inicio + segundos / 2, y, _decimal(segundos, 2), ha="center",
                             va="center", fontsize=9,
                             color="white" if parte == "Cómputo" else TINTA)
                inicio += segundos
            eje.text(inicio + tope * 0.02, y, f"{_decimal(inicio, 2)} s", ha="left",
                     va="center", fontsize=10, color=TINTA, bbox=FONDO_TEXTO)
        eje.set_title(f"N = {_entero(tamano)} jornadas", loc="left", fontsize=10, color=TINTA)
        eje.set_yticks(range(len(grupo)), [
            _etiqueta((ModoEjecucion.MULTIPROCESO.value, d.trabajadores), corta=True)
            for d in grupo
        ])
        eje.set_ylim(len(grupo) - 0.5, -0.5)
        eje.set_xlim(0, tope * 1.2)
        eje.set_xlabel("Segundos", color=TINTA_SECUNDARIA, fontsize=9)
        eje.grid(axis="x", color=REJILLA, linewidth=1)
        eje.xaxis.set_major_formatter(FuncFormatter(lambda v, _pos: f"{v:g}".replace(".", ",")))
    if tamanos:
        marcas, nombres = ejes[0].get_legend_handles_labels()
        figura.legend(marcas, nombres, loc="outside lower left", ncol=3, frameon=False,
                      fontsize=9, labelcolor=TINTA)
    return figura


# --------------------------------------------------------------------------
# Auxiliares
# --------------------------------------------------------------------------


def _modo(fila: dict[str, str]) -> tuple[str, int]:
    return fila["modo"], int(fila["trabajadores"])


def _grupo(
    filas: Sequence[dict[str, str]], tamano: int, modo: tuple[str, int]
) -> list[dict[str, str]]:
    """Filas de una combinación, en orden de repetición."""
    return sorted(
        (fila for fila in filas if int(fila["tamano"]) == tamano and _modo(fila) == modo),
        key=lambda fila: int(fila["repeticion"]),
    )


def _etiqueta(modo: tuple[str, int], corta: bool = False) -> str:
    nombre, trabajadores = modo
    if trabajadores == 0:
        return nombre.capitalize()
    texto = f"{trabajadores} trabajador" + ("es" if trabajadores > 1 else "")
    return texto if corta else f"{nombre.capitalize()}, {texto}"


def _entero(valor: float) -> str:
    return f"{valor:,.0f}".replace(",", " ")


def _decimal(valor: float | None, decimales: int) -> str:
    return "—" if valor is None else f"{valor:.{decimales}f}".replace(".", ",")


def _o_vacio(valor: float | None) -> float | str:
    return "" if valor is None else valor


def _tabla(encabezado: Sequence[str], filas: Sequence[Sequence[str]]) -> str:
    lineas = [encabezado, ["---"] * len(encabezado), *filas]
    return "\n".join("| " + " | ".join(linea) + " |" for linea in lineas) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta todo el análisis. Devuelve 0 si salió bien y otro código si faltan datos."""
    analizador = argparse.ArgumentParser(
        prog="python -m analisis.resumen_experimentos",
        description="Tabla y gráficas de las 18 ejecuciones experimentales.",
    )
    analizador.add_argument("--csv", type=Path, default=RUTA_EXPERIMENTOS_CSV,
                            help="CSV de experimentos (por defecto, el de resultados/)")
    analizador.add_argument("--salida", type=Path, default=DIR_RESULTADOS,
                            help="carpeta donde se escriben la tabla y graficas/")
    opciones = analizador.parse_args(argv)
    try:
        referencia = CasoDistribucion.desde_archivo(RUTA_CASO_POR_DEFECTO).parametros_por_defecto()
        filas = filtrar_experimentales(leer_experimentos(opciones.csv), referencia)
        verificar_entorno(filas)
        verificar_repeticiones(filas)
        distintos = [n for n, coincide in verificar_indicadores(filas).items() if not coincide]
        if distintos:
            raise ValueError(
                "los indicadores enteros no coinciden entre modos para N = "
                + ", ".join(_entero(n) for n in distintos)
            )
        ruta_entorno = opciones.csv.parent / "entorno.json"
        entorno = (
            json.loads(ruta_entorno.read_text(encoding="utf-8")) if ruta_entorno.exists() else None
        )
        resumen = calcular_resumen(filas)
        ruta_csv = opciones.salida / "resumen_tiempos.csv"
        ruta_md = opciones.salida / "resumen_tiempos.md"
        escribir_resumen(resumen, ruta_csv, ruta_md, filas, entorno)
        graficas = generar_graficas(resumen, filas, opciones.salida / "graficas")
    except (OSError, ValueError, ErrorConfiguracion) as exc:
        print(f"No se generó el resumen: {exc}", file=sys.stderr)
        return 1
    print(f"{len(filas)} ejecuciones válidas; los indicadores enteros coinciden en cada N.")
    for ruta in (ruta_csv, ruta_md, *graficas):
        print(f"  {ruta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
