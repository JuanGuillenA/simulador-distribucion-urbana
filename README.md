# Simulador de distribución urbana

Práctica de laboratorio 04 de Computación Paralela, Universidad Politécnica Salesiana.

**Integrantes:** Juan Alberto Guillén y Ariel David Solano Rivera.
**Commit evaluado:** `[[DATO: hash del commit final]]`

Una distribuidora ficticia de Cuenca reparte pedidos a 12 restaurantes con dos vehículos. Esta
aplicación simula miles de jornadas (método Monte Carlo) para estimar cuántas entregas llegan
antes de las 12:00, cuánto cuesta el reparto y si se alcanza la meta del 95 % de jornadas
completamente puntuales. La misma simulación se ejecuta en modo **secuencial** y
**multiproceso** (`multiprocessing`) para comparar resultados y tiempos.

## Requisitos

- **Python 3.14.x.** Use la misma versión en todas las comparaciones: la secuencia de `randint`
  puede cambiar entre versiones.
- **Tk** para ese Python. En macOS con Homebrew: `brew install python-tk@3.14`. En Windows viene
  con el instalador de python.org.
- Las dependencias y sus versiones están en [requirements.txt](requirements.txt).

Desarrollado en macOS 26.5.1 (Tk 9.1) y Windows (Tk 9.0). Las mediciones se hacen solo en macOS.

## Instalación

**macOS**

```bash
git clone https://github.com/JuanGuillenA/simulador-distribucion-urbana.git
cd simulador-distribucion-urbana
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/JuanGuillenA/simulador-distribucion-urbana.git
cd simulador-distribucion-urbana
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Si PowerShell bloquea la activación, ejecute una vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Uso

```bash
python main.py
```

1. La ventana carga `caso_distribucion.json`. Con *Cambiar archivo* puede elegir otro.
2. Ajuste los parámetros si lo necesita: jornadas, semilla, trabajadores, tamaño de lote,
   probabilidad de incidente y demora.
3. Pulse *Secuencial* o *Multiproceso*. *Cancelar ejecución* detiene el cálculo y conserva las
   jornadas completas.
4. Revise los resultados en cada sección:

| Sección | Contenido |
|---|---|
| Ejecución | Parámetros, progreso, indicadores, entregas tardías por ruta y evaluación de la meta |
| Procesos | PID, estado, lotes, jornadas y código de salida de cada trabajador |
| Gantt | Qué lote calculó cada trabajador y en qué momento |
| Comparación | Tiempo, aceleramiento, eficiencia e igualdad de resultados entre modos |
| Registro | Mensajes de la ejecución y detalle de los errores |

Cada ejecución agrega una fila a `resultados/experimentos.csv` y actualiza
`resultados/entorno.json`. En multiproceso también guarda el Gantt (`resultados/gantt/`) y el
tiempo de cada lote (`resultados/lotes/`).

## Pruebas

```bash
python -m pytest -v
```

Deben pasar todas. Algunas abren la ventana durante unos segundos. La relación entre las pruebas
y lo que pide la guía, junto con los procedimientos manuales, está en
[docs/validacion.md](docs/validacion.md).

## Procedimiento de las 18 ejecuciones

Se hacen todas en el mismo equipo (el Mac de Juan), desde la ventana y de una en una.

### Antes de empezar

1. Haga commit del código. No lo cambie hasta terminar las 18 ejecuciones.
2. Conecte el cargador, desactive el modo de bajo consumo y cierre las demás aplicaciones.
3. En la terminal, con el entorno virtual activado:

   ```bash
   python -V                          # Python 3.14.11
   echo "[$P04_FALLO]"                # debe mostrar []
   ls resultados/experimentos.csv     # no debe existir todavía
   python main.py
   ```

4. Deje la ventana con su tamaño inicial y en la sección **Ejecución**. Mostrar otra sección
   durante una ejecución agrega trabajo a la ventana y altera el tiempo.
5. Haga un calentamiento: escriba `1000` en *Jornadas* y pulse *Multiproceso*. El análisis
   ignora esta ejecución.

### Las tres rondas

Deje los demás valores como están: semilla 2026, lote 100, probabilidad 10 % y demora de
20 min. Haga esta ronda **tres veces**, en este orden:

| Paso | Jornadas | Trabajadores | Botón |
|---|---|---|---|
| 1 | 10000 | no aplica | Secuencial |
| 2 | 10000 | 1 | Multiproceso |
| 3 | 10000 | 2 | Multiproceso |
| 4 | 100000 | no aplica | Secuencial |
| 5 | 100000 | 1 | Multiproceso |
| 6 | 100000 | 2 | Multiproceso |

- Antes de cada paso, espere unos 5 segundos desde que terminó el anterior. No use el equipo
  mientras calcula.
- Se alternan los modos, en lugar de repetir tres veces el mismo, para que el calentamiento del
  procesador afecte a todos por igual.
- Cada ejecución debe terminar en «Simulación completada». Si cancela una, repítala: las
  canceladas no cuentan.
- En la tercera ronda, tome las capturas `comparacion_10000.png` (después del paso 3) y
  `comparacion_100000.png` (después del paso 6). La sección *Comparación* se vacía al cambiar
  las jornadas. Vuelva a *Ejecución* antes de continuar.

### Análisis

```bash
python -m analisis.resumen_experimentos
```

Comprueba que haya 3 repeticiones de cada combinación, que todas sean del mismo entorno y que
los indicadores enteros coincidan. Después genera:

- `resultados/resumen_tiempos.csv` y `resultados/resumen_tiempos.md`: tiempos, rendimiento, S y E;
- `resultados/graficas/`: tiempos, aceleramiento, eficiencia y desglose del tiempo.

Si falta alguna ejecución, dice cuál y no genera nada, así que también sirve para ver el avance.
Si sobra una, muestra los identificadores. En ese caso borre del CSV la **última** que hizo, no
la que dio el peor tiempo.

### Qué se mide

El tiempo se toma con `perf_counter()` en la aplicación con ventana. Empieza antes de preparar
los lotes y crear los procesos, y termina después de consolidar y cerrar procesos y colas. No
incluye cargar el JSON, guardar archivos ni dibujar el Gantt. La frecuencia de actualización es
la misma en todas las pruebas:

| Intervalo | Valor |
|---|---|
| Consulta de las colas en multiproceso | 20 ms |
| Bloque de cálculo en secuencial | 30 ms, con 1 ms entre bloques |
| Actualización de la ventana | 100 ms como máximo |

## Estructura del proyecto

```
main.py                     Punto de entrada
caso_distribucion.json      Datos del caso (rutas, horarios y costos)
distribucion/
  configuracion.py          Lectura y validación del JSON y de los parámetros
  modelo.py                 Simulación de una jornada (la misma en ambos modos)
  resultados.py             Totales enteros e indicadores
  lotes.py                  División de las jornadas en lotes
  ejecucion.py              Interfaz común de los dos modos
  secuencial.py             Modo secuencial
  multiproceso.py           Coordinador: procesos, colas, evento y cierre
  trabajador.py             Función que ejecuta cada proceso trabajador
  mensajes.py               Tipos de mensaje entre procesos
  monitor.py                Estado de los trabajadores y tiempos por lote
  experimentos.py           CSV, datos del equipo y comparación de modos
  constantes.py             Intervalos, plazos y rutas de archivos
  gui/                      Ventana y paneles (Tkinter)
analisis/                   Tabla y gráficas de las 18 ejecuciones
tests/                      Pruebas automatizadas
resultados/                 Mediciones, gráficas, Gantt y capturas
docs/                       Diagramas, validación, informe y bitácora
sdd/                        Especificaciones de las fases 2 a 4
```

## Decisiones de diseño

- **Una sola lógica de jornada.** `SimuladorJornada` se usa en los dos modos y no depende de la
  ventana.
- **La semilla depende del día** (`semilla + id_dia`), no del proceso ni del lote. Por eso el
  resultado no cambia con el reparto.
- **Totales enteros.** Cada lote devuelve contadores enteros; los promedios se calculan al final.
  Así los modos se comparan con igualdad exacta.
- **Un mensaje con resultados por lote**, no por entrega, para reducir el costo de comunicación.
- **Cierre ordenado.** El principal vacía la cola de resultados antes de `join()` y no usa
  `empty()` ni `qsize()`. `terminate()` queda solo como emergencia y se registra.

Los diagramas de clases y de mensajes están en
[docs/diagrama_clases.md](docs/diagrama_clases.md).

## Capturas

Se guardan en `resultados/capturas/`:

| Archivo | Qué muestra |
|---|---|
| `ejecucion.png` | Sección *Ejecución* al terminar, con las entregas tardías por ruta |
| `procesos.png` | Sección *Procesos* con los PID y los códigos de salida |
| `gantt.png` | Sección *Gantt* con 2 trabajadores |
| `comparacion_10000.png`, `comparacion_100000.png` | Sección *Comparación* para cada tamaño |
| `v1_…` a `v9_…` | Procedimientos de [docs/validacion.md](docs/validacion.md) |
