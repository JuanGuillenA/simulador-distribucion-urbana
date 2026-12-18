"""Constantes de ejecución documentadas (no son datos del caso).

Aquí solo van intervalos de sondeo y refresco, límites del despacho de lotes y
rutas de archivos de salida. Ningún valor del caso de distribución (rutas,
rangos, costos, horarios, número de vehículos o de entregas) va aquí: todo eso
sale del JSON.

Los mismos valores se usan en todas las ejecuciones, incluidas las 18 de
medición, para que la carga de la GUI sea igual en todas (guía, sección 8).
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

# --------------------------------------------------------------------------
# Sondeo y refresco de la GUI
# --------------------------------------------------------------------------

#: Cada cuánto la GUI llama a ``EjecucionMultiproceso.sondear()`` con ``after()``.
INTERVALO_SONDEO_MP_MS: Final[int] = 20

#: Espera entre pasos del modo secuencial (``after(1)``): devuelve el control al
#: bucle de Tk entre bloques de cálculo para que la ventana no se congele.
INTERVALO_SONDEO_SECUENCIAL_MS: Final[int] = 1

#: Presupuesto de tiempo de cada ``EjecucionSecuencial.sondear()``.
PRESUPUESTO_PASO_SECUENCIAL_MS: Final[int] = 30

#: El modo secuencial revisa el reloj cada tantos días (leerlo en cada día
#: agregaría costo sin beneficio).
DIAS_ENTRE_LECTURAS_RELOJ: Final[int] = 50

#: Frecuencia máxima de actualización de widgets (progreso, tiempo, monitor).
INTERVALO_REFRESCO_UI_MS: Final[int] = 100

#: Espera entre los pasos largos que se hacen fuera de la medición (guardar los
#: resultados e importar matplotlib), para que la ventana responda entre ellos.
PAUSA_ENTRE_PASOS_MS: Final[int] = 10

# --------------------------------------------------------------------------
# Despacho y cierre multiproceso
# --------------------------------------------------------------------------

#: Colchón de lotes pendientes en ``cola_tareas``:
#: ``max(COLCHON_MINIMO_LOTES, COLCHON_LOTES_POR_TRABAJADOR × trabajadores)``.
#: Un lote de 100 días tarda del orden de 1–3 ms; con sondeo cada 20 ms, un
#: colchón pequeño dejaría a los trabajadores ociosos entre sondeos (el Gantt
#: lo mostraría como huecos).
COLCHON_MINIMO_LOTES: Final[int] = 10
COLCHON_LOTES_POR_TRABAJADOR: Final[int] = 50

#: Máximo de lotes que se ponen en la cola en una sola llamada a ``sondear()``,
#: para no congelar la GUI.
MAX_LOTES_DESPACHO_POR_SONDEO: Final[int] = 500

#: Máximo de mensajes que se drenan de ``cola_resultados`` por ``sondear()``.
MAX_MENSAJES_POR_SONDEO: Final[int] = 1000

#: Timeout de ``cola_tareas.get()`` en el trabajador: nunca queda bloqueado
#: indefinidamente y, al vencer, revisa el evento de cancelación.
TIMEOUT_TAREA_TRABAJADOR_S: Final[float] = 0.1

#: Plazo por defecto de ``Ejecucion.cerrar()`` (cierre de la ventana).
TIMEOUT_CIERRE_S: Final[float] = 5.0

#: Plazo de cada ``join()`` cuando el trabajador ya envió ``salida`` o ``error``.
TIMEOUT_JOIN_S: Final[float] = 2.0

#: Método de inicio de procesos (obligatorio por la guía).
METODO_INICIO: Final[str] = "spawn"

#: Variable de entorno que activa la inyección de fallos desde la GUI
#: (``excepcion:<lote>`` o ``salida:<lote>``). Sin ella, no hay fallos.
VARIABLE_ENTORNO_FALLO: Final[str] = "P04_FALLO"

# --------------------------------------------------------------------------
# Rutas de archivos
# --------------------------------------------------------------------------

RAIZ_PROYECTO: Final[Path] = Path(__file__).resolve().parent.parent
RUTA_CASO_POR_DEFECTO: Final[Path] = RAIZ_PROYECTO / "caso_distribucion.json"
DIR_RESULTADOS: Final[Path] = RAIZ_PROYECTO / "resultados"
RUTA_EXPERIMENTOS_CSV: Final[Path] = DIR_RESULTADOS / "experimentos.csv"
RUTA_ENTORNO_JSON: Final[Path] = DIR_RESULTADOS / "entorno.json"
DIR_GANTT: Final[Path] = DIR_RESULTADOS / "gantt"
DIR_LOTES: Final[Path] = DIR_RESULTADOS / "lotes"
DIR_GRAFICAS: Final[Path] = DIR_RESULTADOS / "graficas"
DIR_CAPTURAS: Final[Path] = DIR_RESULTADOS / "capturas"

# --------------------------------------------------------------------------
# Presentación
# --------------------------------------------------------------------------

#: Texto para un indicador que no se puede calcular (0 días completados).
TEXTO_SIN_DATOS: Final[str] = "sin datos"
