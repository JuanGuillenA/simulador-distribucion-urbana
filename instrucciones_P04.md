# Práctica 04 · Computación Paralela — Simulación de distribución urbana con multiprocessing

Eres el asistente de programación de uno de los dos integrantes de esta práctica. Somos una pareja que trabaja en el mismo repositorio de GitHub, cada uno en su computadora y con su propio asistente (uno usa Claude Code y el otro ChatGPT/Codex); los dos leen este mismo archivo. Vamos a construir, por fases, una aplicación en Python con interfaz Tkinter que simula miles de jornadas de reparto (Monte Carlo) y las ejecuta en modo secuencial y en modo multiproceso.

## 0. Reglas de trabajo

1. **Antes de escribir código**, lee completos `Practica_Unidad_4.pdf` (guía oficial del docente), `caso_distribucion.json` y, si existe, `docs/avance.md` (bitácora del proyecto). La guía es la autoridad: si algo de este documento la contradice, sigue la guía y avísame.
2. **Git: no hagas commits ni push** (ni `git add`, `git commit`, `git push`, `git pull`, ni ramas). Cada integrante hace sus commits desde GitHub Desktop con su propia cuenta. Al empezar, recuérdame hacer *Fetch origin* y *Pull origin*; al terminar, avísame que es momento de hacer commit y *Push origin*, y sugiéreme un mensaje.
3. Trabaja **por fases** (sección 12). Haz **solo** la fase o parte que te indique ("haz la Fase 2" o "haz la Fase 1, parte: validación del JSON"). No rehagas fases anteriores ni cambies sus interfaces. Si encuentras un error en algo ya hecho, corrígelo de forma mínima y anótalo en la bitácora.
4. **Respeta los nombres** de archivos, clases y métodos de la sección 4 y lo que ya exista en el código. Es lo que permite que dos asistentes distintos trabajen sobre la misma base sin chocar.
5. Al cerrar cada fase o parte: ejecuta `python -m pytest -v` (deben pasar **todas** las pruebas, también las de fases anteriores), actualiza `docs/avance.md` (fase, integrante que la hizo —te lo digo yo—, archivos tocados, decisiones, pruebas que pasan y pendientes) y resume en pocas líneas qué hiciste y qué debo probar a mano. Luego espera mis instrucciones.
6. Código en español (nombres, comentarios, docstrings y mensajes de la GUI), con anotaciones de tipo y PEP 8. Ningún valor del caso (rutas, rangos, costos, horarios, número de vehículos o de entregas) va como constante en la lógica: todo sale del JSON.
7. Dependencias permitidas: biblioteca estándar, `tkinter`, `matplotlib` (Gantt y gráficas), `psutil` (información del entorno y verificación de procesos) y `pytest`. Las versiones fijadas en `requirements.txt` no se cambian sin avisar.
8. **Prohibido**: `Pool`, `ProcessPoolExecutor`/`concurrent.futures`, joblib u otras bibliotecas de paralelismo; trabajadores con `threading`; `sleep()` para representar viajes o descargas o para generar carga; `terminate()` como forma normal de cancelar; `Queue.empty()`/`qsize()` para decidir que el trabajo terminó.
9. No inventes resultados ni tiempos. Las cifras del informe saldrán de las ejecuciones que se hagan en el equipo de medición.

## 1. Entorno

- **Equipo de medición** (las 18 ejecuciones se hacen solo ahí): Mac de Juan, macOS, Intel Core i5-1038NG7 (4 núcleos físicos, 8 lógicos), 16 GB de RAM.
- Los dos integrantes programan en su propia computadora (macOS o Windows) y usan **la misma versión menor de Python** (≥ 3.12), anotada en el README y en la bitácora, porque `randint` puede cambiar entre versiones.
- Comprueba `python -c "import tkinter; print(tkinter.TkVersion)"`. En macOS con Homebrew, si falla, dime el comando `brew install python-tk@3.XX` que corresponde; en Windows, Tk viene con el instalador de python.org.
- Cada integrante crea su propio entorno virtual `.venv` (no se sube). `.gitignore` con venv, `__pycache__`, `.pytest_cache`, etc. Los CSV y gráficas de `resultados/` sí se suben.
- `InfoEntorno` y las instrucciones del README deben funcionar en macOS y en Windows.

## 2. Lo que dicen los enlaces del docente y cómo lo aplicamos

- **multiprocessing**: `ctx = multiprocessing.get_context("spawn")` y crear `Process`, ambas `Queue` y el `Event` desde ese mismo `ctx` (objetos de contextos distintos pueden ser incompatibles). Con spawn, el objetivo del proceso debe ser una función importable a nivel de módulo y sus argumentos serializables (pickle); el arranque va protegido con `if __name__ == "__main__":`.
- Un proceso que puso datos en una Queue no termina hasta que su hilo alimentador los pasa a la tubería: **hay que drenar la cola de resultados antes de `join()`**, o puede haber interbloqueo.
- `qsize()` y `empty()` no son fiables con concurrencia. `Queue.get(timeout=...)` lanza `queue.Empty` (se importa de `queue`, no de `multiprocessing`).
- `terminate()` no ejecuta `finally` ni manejadores de salida y puede corromper colas: solo como emergencia y registrado.
- `exitcode`: `None` mientras corre, `0` normal, `1` excepción no capturada, `N` con `sys.exit(N)`, `-N` si lo mató la señal N. `join(timeout)` devuelve `None` tanto si terminó como si venció el plazo: revisar `exitcode`/`is_alive()` después.
- **random**: `random.Random(semilla)` crea generadores independientes; `randint(a, b)` incluye ambos extremos. Entre versiones de Python solo se garantiza la secuencia de `random()`, no la de `randint`. Por eso se mantiene la misma versión de Python en todas las comparaciones y se registra.
- **time**: `perf_counter()` es monotónico y de alta resolución; solo vale la **diferencia** entre dos lecturas; incluye el tiempo dormido y **es el mismo reloj para todos los procesos**. Por eso podemos comparar las marcas de tiempo de los trabajadores con las del principal en el Gantt.

## 3. Reglas del modelo (no negociables)

- Tiempo en minutos desde medianoche: salida = `hora_salida` (08:00 → 480), límite = `hora_limite` (12:00 → 720).
- El día `id_dia` ∈ [0, N−1] usa `rng = random.Random(semilla_base + id_dia)`. La semilla nunca depende del PID, del trabajador ni del lote.
- Recorrer las rutas en el orden del JSON (V1 y luego V2); en cada una, las paradas en su orden. El reloj de cada vehículo arranca en la hora de salida.
- En cada parada, exactamente en este orden y siempre los tres sorteos (aunque la probabilidad sea 0 o 1):
  1. `viaje = rng.randint(viaje_min, viaje_max)`
  2. `u = rng.random()`; hay incidente si `u < probabilidad` (comparación estricta)
  3. `descarga = rng.randint(descarga_min, descarga_max)`
- `reloj += viaje + (demora si hubo incidente) + descarga`. Es puntual si `reloj <= limite`; `retraso = max(0, reloj − limite)`. La ruta continúa aunque se pase del límite.
- Costo diario = `costo_vehiculo_usd × número de vehículos + penalizacion_entrega_tardia_usd × entregas tardías`.
- Jornada completamente puntual = 0 entregas tardías.
- Acumuladores enteros: días, entregas puntuales, entregas tardías, jornadas puntuales, suma de retrasos, suma de costos, incidentes, `suma_ids` (suma de los `id_dia`, para detectar duplicados y faltantes) y, por vehículo: puntuales, tardías y suma de retrasos.
- Los indicadores (sección 5 de la guía) se calculan al final a partir de los enteros. Si `dias_completados == 0`, mostrar «sin datos» sin dividir entre cero. Las entregas por día son la suma de paradas del JSON (12), no un 12 fijo.
- Meta: se cumple si `% jornadas puntuales >= meta_jornadas_puntuales × 100`. Solo se concluye con ejecuciones **completadas**, nunca con canceladas o fallidas.
- Nada de `sleep()`: la carga de CPU sale únicamente de calcular escenarios.

## 4. Arquitectura propuesta

Puedes ajustarla, pero justifica los cambios: el diseño se evalúa.

```
main.py                        # punto de entrada; importa la GUI dentro de main()
caso_distribucion.json
requirements.txt
README.md
distribucion/
  __init__.py
  constantes.py                # intervalos de sondeo/refresco y colchón de lotes (documentados)
  configuracion.py             # Parada, Ruta, CasoDistribucion (carga y validación del JSON), ParametrosEjecucion, errores
  modelo.py                    # SimuladorJornada, ResultadoJornada
  resultados.py                # AcumuladorResultados, Indicadores
  lotes.py                     # Lote, generar_lotes()
  ejecucion.py                 # Ejecucion (base abstracta), EstadoEjecucion, ResumenEjecucion
  secuencial.py                # EjecucionSecuencial
  trabajador.py                # trabajador_main(): función de entrada de los procesos (sin GUI)
  multiproceso.py              # EjecucionMultiproceso (coordinador)
  monitor.py                   # MonitorProcesos, EstadoTrabajador, RegistroLote (novedad, sin widgets)
  experimentos.py              # RegistroExperimentos (CSV), InfoEntorno
  gui/
    app.py                     # AplicacionDistribucion (Tk)
    paneles.py                 # parámetros, progreso, resultados, comparación, registro
    panel_monitor.py           # tabla en vivo de procesos (novedad)
    panel_gantt.py             # diagrama de Gantt con matplotlib/TkAgg (novedad)
analisis/
  resumen_experimentos.py      # tabla y gráficas de las 18 ejecuciones
tests/
resultados/                    # experimentos.csv, entorno.json, gantt/, lotes/, graficas/, capturas/
docs/                          # diagrama_clases.md, validacion.md, informe_borrador.md
```

| Clase / función | Responsabilidad |
|---|---|
| `CasoDistribucion` | Leer y validar el JSON: estructura, tipos, rangos, horas HH:MM, límite > salida, mínimo ≤ máximo, clientes y vehículos únicos. `a_dict()` serializable para los procesos. Expone los valores por defecto (días, semilla, trabajadores, lote, probabilidad, demora). |
| `ParametrosEjecucion` | Validar las 6 entradas de la GUI: días int ≥ 1, semilla int ≥ 0, trabajadores int ≥ 1, lote int ≥ 1, probabilidad entre 0 y 1 (acepta `0,10` y `0.10`), demora int ≥ 0. El error indica el campo. |
| `SimuladorJornada` | Simular un día completo (ambos vehículos). `simular(id_dia, rng=None)`: si no recibe `rng`, crea `random.Random(semilla_base + id_dia)`. Permite inyectar un rng controlado (prueba manual) y un modo detallado que devuelve la hora de cada entrega. Sin dependencias de GUI. |
| `AcumuladorResultados` | Los enteros de la sección 3; `agregar(jornada)`, `combinar(otro)`, `a_dict()` / `desde_dict()`. |
| `Indicadores` | Porcentajes, promedios, resultados por ruta y evaluación de la meta; `None` significa «sin datos». |
| `generar_lotes(n, tamano)` | Lotes `(id_lote, inicio, fin)` con `fin` exclusivo; el último puede ser menor. |
| `Ejecucion` (abstracta) | Interfaz común que usa la GUI: `iniciar()`, `sondear()`, `cancelar()`, `cerrar(timeout)`, `estado`, `dias_completados`, `progreso`, `segundos`, `acumulador`, `errores`, `intervalo_sondeo_ms`. |
| `EjecucionSecuencial` | Sin procesos. Recorre los mismos lotes que el modo paralelo, con un acumulador por lote, y los consolida (consolidación equivalente). Cada `sondear()` calcula días hasta agotar un presupuesto corto (≈30 ms, revisando el reloj cada ~50 días) y devuelve el control; la GUI lo vuelve a llamar con `after()`. |
| `trabajador_main` | Función de módulo (requisito de spawn). Genera localmente los datos de sus jornadas. |
| `EjecucionMultiproceso` | Coordinador: procesos, colas, evento, despacho, consolidación, verificación y cierre. |
| `MonitorProcesos` | Estado en vivo de cada trabajador y registro temporal de lotes para el Gantt. |

Estados de una ejecución: `PREPARADA`, `EN_CURSO`, `CANCELANDO`, `COMPLETADA`, `CANCELADA`, `FALLIDA`.

## 5. Protocolo multiproceso

**Inicio** (`iniciar()`): `t0 = perf_counter()` **antes** de preparar lotes y crear procesos. `ctx = get_context("spawn")`; `cola_tareas`, `cola_resultados` y `evento_cancelar` salen del mismo `ctx`. Crear `p` procesos `ctx.Process(target=trabajador_main, args=(id, caso_dict, params_dict, cola_tareas, cola_resultados, evento_cancelar, fallo), name=f"Trabajador-{id}")`, no daemon; registrar `pid` y `t_creacion` (perf_counter al hacer `start()`).

Mensajes (diccionarios con tipos simples y un campo `"tipo"`):

- Principal → trabajador: `{"tipo": "lote", "id_lote", "inicio", "fin"}`; el centinela es `None`.
- Trabajador → principal:
  - `listo`: `trabajador, pid, t`
  - `lote_inicio`: `trabajador, pid, id_lote, t`
  - `lote_fin`: `trabajador, pid, id_lote, inicio, fin_real, dias, parcial, acumulador (dict), t_inicio, t_fin`
  - `error`: `trabajador, pid, id_lote, mensaje, traceback`
  - `salida`: `trabajador, pid, lotes, dias, motivo ("centinela" | "cancelado"), t`

**Trabajador** (esqueleto):

```python
def trabajador_main(id_trab, caso_dict, params_dict, cola_tareas, cola_resultados, evento_cancelar, fallo=None):
    pid = os.getpid()
    cola_resultados.put({"tipo": "listo", "trabajador": id_trab, "pid": pid, "t": time.perf_counter()})
    try:
        simulador = SimuladorJornada.desde_dict(caso_dict, params_dict)
        lotes = dias = 0
        motivo = "centinela"
        while True:
            try:
                tarea = cola_tareas.get(timeout=0.1)   # nunca queda bloqueado indefinidamente
            except queue.Empty:
                if evento_cancelar.is_set():
                    motivo = "cancelado"
                    break
                continue
            if tarea is None:                           # centinela
                break
            if evento_cancelar.is_set():                # descartar lotes pendientes tras cancelar
                continue
            # (punto de inyección de fallos para las pruebas)
            # simular los días del lote consultando evento_cancelar ENTRE jornadas;
            # si se activa, cortar y marcar parcial=True (solo cuentan días completos)
            # enviar UN mensaje lote_fin con el acumulador del lote
        cola_resultados.put({"tipo": "salida", ...})
    except Exception:
        cola_resultados.put({"tipo": "error", ..., "traceback": traceback.format_exc()})
        sys.exit(1)
```

**Sondeo** (`sondear()`; la GUI lo llama con `after(INTERVALO_SONDEO_MP_MS)`, 20 ms):

1. *Despacho incremental*: mientras no se haya cancelado, mantener en `cola_tareas` un colchón de lotes pendientes (por ejemplo `max(10, 50 × trabajadores)`), despachando como máximo unos 500 por llamada para no congelar la GUI. Un lote de 100 días tarda del orden de 1–3 ms, así que un colchón pequeño dejaría a los trabajadores ociosos entre sondeos (el Gantt lo mostraría como huecos). Al despachar el último lote, enviar un centinela por trabajador.
2. *Drenar resultados* con `get_nowait()` hasta `queue.Empty` o un máximo de unos 1000 mensajes por llamada; actualizar el monitor y combinar en el acumulador global.
3. *Verificar lotes*: cada `id_lote` se acepta una sola vez (un duplicado es error). Contar los días completados.
4. *Vigilar procesos*: un trabajador que ya no está vivo y del que no llegó `salida` ni `error` después de volver a drenar la cola en el siguiente sondeo es una salida inesperada. Registrar su `exitcode` con un mensaje claro, por ejemplo «El trabajador 2 (PID 4567) terminó inesperadamente con código 3».
5. *Error* (mensaje de error o salida inesperada): dejar de despachar, activar el evento, enviar centinelas y seguir drenando hasta que todos salgan.
6. *Fin*: cuando todos los trabajadores enviaron `salida` (o murieron), hacer `join(timeout)` de cada uno, drenar lo que quede en `cola_tareas`, `close()` y `join_thread()` de ambas colas, registrar los `exitcode` y **recién entonces** tomar `t_fin = perf_counter()`.
   - `COMPLETADA` solo si no hubo errores ni cancelación, todos los lotes llegaron exactamente una vez, `acumulador.dias == N`, `suma_ids == N(N−1)/2` y todos los `exitcode == 0`.
   - `CANCELADA` si se pidió cancelar y no hubo errores; se muestran los días efectivamente completados.
   - `FALLIDA` en cualquier otro caso. Una ejecución fallida nunca se muestra como completa.

**Cancelar** (`cancelar()`): dejar de despachar, `evento_cancelar.set()`, enviar un centinela por trabajador y seguir sondeando hasta que salgan. Se recuperan los lotes parciales (solo jornadas completas).

**Cerrar** (`cerrar(timeout=5)`, lo usa el botón de cerrar la ventana): si hay ejecución activa, cancelar y sondear hasta que terminen o venza el plazo. Solo si alguno sigue vivo, `terminate()` + `join()` como emergencia, registrándolo en el log. Devuelve la lista de PID que sigan vivos (debe quedar vacía).

**Inyección de fallos** (solo para pruebas y capturas de evidencia): parámetro `fallo = {"modo": "excepcion" | "salida_abrupta", "trabajador": 0, "lote": 2}`. `excepcion` lanza `RuntimeError("Fallo simulado")`; `salida_abrupta` hace `os._exit(3)`. Desde la GUI solo se activa con la variable de entorno `P04_FALLO=excepcion:2` o `P04_FALLO=salida:2`; sin esa variable no existe.

**Spawn y GUI**: `main.py` importa la GUI dentro de `main()`, y `trabajador.py` y `modelo.py` no importan `tkinter` ni `matplotlib`, para que los hijos (que reimportan el módulo principal) arranquen rápido.

## 6. Interfaz gráfica (Tkinter + ttk)

- **Parámetros**: días, semilla, trabajadores, lote, probabilidad de incidente y demora, con los valores por defecto del JSON. Mostrar la ruta del JSON y un botón «Cargar JSON…» (validar antes de iniciar). En modo secuencial, trabajadores = «no aplica».
- **Controles**: «Ejecutar secuencial», «Ejecutar multiproceso» y «Cancelar». Durante una ejecución, los botones de ejecutar y los campos quedan deshabilitados y Cancelar habilitado. Sin ejecuciones superpuestas.
- **Seguimiento**: barra de progreso por días completados (`X / N días, %`), estado, modo, trabajadores y tiempo transcurrido. Refresco de widgets como máximo cada 100 ms (`INTERVALO_REFRESCO_UI_MS`), igual en todas las pruebas.
- **Pestañas** (`ttk.Notebook`):
  1. *Resultados*: indicadores de la sección 5 (porcentajes con 2 decimales, «sin datos» cuando corresponda), resultados por ruta, veredicto de la meta (o «no concluyente: ejecución cancelada/fallida») y metadatos (escenarios solicitados y completados, modo, procesos, lote, semilla, tiempo y estado).
  2. *Monitor de procesos* (novedad, sección 7).
  3. *Gantt* (novedad, sección 7).
  4. *Comparación*: guarda el último resultado de cada modo (secuencial y multiproceso con p trabajadores) para la misma configuración (N, semilla, lote, probabilidad, demora). Muestra tiempo, rendimiento (días/s), S = Ts/Tp, E = S/p y si los acumuladores enteros son idénticos (✓/✗).
  5. *Registro*: log con hora, PID del principal y de cada trabajador, errores, salidas y `exitcode`.
- **Errores** con `messagebox`: archivo ausente, JSON inválido (indicando el campo), entrada inválida (indicando el campo) y fallos de trabajadores. Mensajes comprensibles; el traceback va al Registro.
- **Cierre de la ventana** (`WM_DELETE_WINDOW`): si hay trabajadores activos, mostrar «Cerrando…», llamar a `ejecucion.cerrar()`, registrar cuántos procesos quedaron vivos (debe ser 0) y destruir la ventana.
- Solo el proceso principal toca widgets; nada de la GUI viaja a los procesos.

## 7. Novedad: monitor de procesos en vivo + diagrama de Gantt

Objetivo: hacer visible qué hace cada proceso y cuánto cuesta paralelizar (arranque con spawn, cómputo, espera y cierre), para sustentar la pregunta 4 del análisis.

**Monitor en vivo** (`ttk.Treeview`, una fila por trabajador más una del proceso principal): ID, PID, estado (`iniciando`, `listo`, `procesando lote k`, `esperando`, `finalizado`, `cancelado`, `error`), lotes completados, días completados, días/s, tiempo activo y `exitcode` al terminar. Se alimenta de `MonitorProcesos`, que solo guarda datos (sin widgets) y se actualiza con los mensajes `listo`, `lote_inicio`, `lote_fin`, `error` y `salida`.

**Gantt** (matplotlib embebido con `FigureCanvasTkAgg` y `NavigationToolbar2Tk` para hacer zoom). Se dibuja **después** de detener el cronómetro, para no alterar la medición:

- Eje Y: un carril por trabajador (`Trabajador i · PID`). Eje X: segundos desde `t0`.
- Barra gris de arranque `[t_creacion, t_listo]` (costo de spawn + imports), barras por lote `[t_inicio, t_fin]` (azul si está completo, naranja si es parcial por cancelación, rojo si hubo error), marca en `t_salida` y línea vertical en el `t_fin` total. Usar `broken_barh`, porque puede haber 1000 lotes.
- Resumen debajo del gráfico: arranque promedio, utilización por trabajador (tiempo de cómputo / tiempo total), lotes por trabajador (balance de carga) y tiempo de coordinación y cierre.
- Guardar automáticamente `resultados/gantt/<id_ejecucion>.png` y la línea de tiempo `resultados/lotes/<id_ejecucion>.csv` (id_lote, trabajador, pid, inicio, fin, dias, estado, t_inicio, t_fin), además de un botón «Guardar PNG».
- En modo secuencial, mostrar «No aplica: un solo proceso (PID …)».
- Agregar al CSV de experimentos `arranque_promedio_s` y `utilizacion_promedio` en las filas de multiproceso.

## 8. Pruebas automatizadas (pytest)

Incluye un ayudante `ejecutar_sin_gui(ejecucion, timeout)` que llame a `sondear()` en bucle (aquí sí se puede esperar entre sondeos) hasta que la ejecución termine.

1. **`test_jornada_manual.py`**: valores predeterminados (probabilidad 0,10, demora 20, descarga 10–20) y un rng controlado (`RngGuion`) que devuelve valores fijos y registra las llamadas; así queda documentado cómo se controlaron los valores. El caso, por parada (viaje, `u`, descarga):

   | Veh. | Cliente | Viaje | u | ¿Incidente? | Descarga | Hora fin | Estado | Retraso |
   |---|---|---|---|---|---|---|---|---|
   | V1 | R01 | 25 | 0,05 | sí (+20) | 17 | 09:02 | puntual | 0 |
   | V1 | R02 | 20 | 0,50 | no | 17 | 09:39 | puntual | 0 |
   | V1 | R03 | 25 | 0,05 | sí (+20) | 17 | 10:41 | puntual | 0 |
   | V1 | R04 | 20 | 0,90 | no | 17 | 11:18 | puntual | 0 |
   | V1 | R05 | 25 | 0,10 | **no** (0,10 no es < 0,10) | 17 | **12:00** | **puntual** (límite inclusivo) | 0 |
   | V1 | R06 | 10 | 0,99 | no | 10 | **12:20** | **tardía** | 20 |
   | V2 | R07…R12 | mínimos (20, 15, 10, 15, 10, 15) | 0,99 | no | 10 | 08:30 … 10:25 | puntuales | 0 |

   Esperado: 11 puntuales, 1 tardía, retraso total 20 min, costo 120 + 15 = **135 USD**, jornada no completamente puntual y 36 llamadas al rng en el orden randint → random → randint por parada. Además: el ejemplo de la guía (viaje 18, sin incidente, descarga 12 → 08:30), y que `simular(5)` con semilla 2026 da lo mismo que inyectar `random.Random(2031)`.
2. **`test_referencia.py`**: valores obtenidos con una implementación de referencia independiente en Python 3.13. Si no coinciden, revisa primero el orden de los sorteos.
   - N = 23, semilla 2026, p = 0,10, demora 20: puntuales 271, tardías 5, jornadas puntuales 18, suma de retrasos 92, suma de costos 2835, incidentes 30, suma_ids 253; V1 = 138 / 0 / 0 y V2 = 133 / 5 / 92 (puntuales / tardías / retraso).
   - N = 10 000, mismos parámetros: puntuales 118 416, tardías 1 584, jornadas puntuales 8 500, suma de retrasos 17 842, suma de costos 1 223 760, incidentes 11 939, suma_ids 49 995 000; V1 = 59 522 / 478 / 4 898 y V2 = 58 894 / 1 106 / 12 944 (85,00 % de jornadas puntuales, 98,68 % de entregas puntuales, costo promedio 122,376 USD).
3. **`test_equivalencia.py`**: N = 10 000, semilla 2026: secuencial frente a multiproceso con 1 y con 2 trabajadores (y 2 trabajadores con lote 7). Todos los acumuladores enteros idénticos (`==`); medias con `math.isclose(a, b, rel_tol=0, abs_tol=1e-9)` (tolerancia explícita y documentada).
4. **`test_lotes.py`**: `generar_lotes(23, 10)` → `[(0, 0, 10), (1, 10, 20), (2, 20, 23)]`; ejecución multiproceso 23/10 con 2 trabajadores → 23 jornadas, 276 entregas, `suma_ids` 253 y cada lote una sola vez. También N < lote y lote = 1.
5. **`test_probabilidades.py`**: p = 0 → 0 incidentes; p = 1 → 12 × N incidentes; en ambos casos 36 sorteos por día.
6. **`test_cancelacion_cierre.py`**: N grande (por ejemplo 2 000 000); cancelar tras recibir al menos 3 lotes → `CANCELADA`, 0 < días < N, días = suma de los lotes, `exitcode == 0` en todos, sin `terminate()`, `multiprocessing.active_children() == []` y `psutil.pid_exists(pid)` falso para cada PID. Repetir con `cerrar()` en plena ejecución (simula cerrar la ventana).
7. **`test_fallos.py`**: `excepcion` en el lote 2 → `FALLIDA`, mensaje con traceback y sin procesos vivos; `salida_abrupta` → `FALLIDA` detectada por `exitcode == 3`.
8. **`test_validacion.py`**: JSON ausente, sintaxis inválida, clave faltante, mínimo > máximo, probabilidad fuera de rango, ruta sin paradas, cliente duplicado y hora inválida; cada parámetro inválido de la GUI; `"0,10"` se acepta.
9. **`test_indicadores.py`**: con 0 días → «sin datos» sin `ZeroDivisionError`; la meta solo se evalúa con ejecuciones completadas.

Lo que no se puede automatizar en la GUI (cancelar con el botón, cerrar la ventana con trabajadores activos, entrada inválida, JSON ausente, fallo con `P04_FALLO`) va como procedimientos reproducibles en `docs/validacion.md`, indicando qué captura tomar y cómo comprobar en macOS que no quedan procesos vivos (`ps -ax | grep -i "[p]ython"` antes y después, junto con el registro de la app).

## 9. Medición y experimentos

- Cronómetro con `perf_counter()`. Multiproceso: desde antes de preparar y despachar lotes y de crear trabajadores, hasta después de consolidar y cerrar procesos y colas. Secuencial: preparación, cálculo y consolidación equivalentes. Excluir la carga del JSON, el CSV, el Gantt y la presentación.
- Constantes documentadas: sondeo multiproceso 20 ms, presupuesto por paso secuencial 30 ms con `after(1)` y refresco de widgets 100 ms.
- `resultados/experimentos.csv` (una fila al terminar cada ejecución, cualquiera que sea su estado): `id_ejecucion, fecha_hora, tamano, modo, trabajadores (0 = no aplica), lote, semilla, probabilidad, demora, repeticion, dias_completados, segundos, estado, entregas_puntuales, entregas_tardias, jornadas_puntuales, suma_retraso_min, suma_costo_usd, incidentes, pct_entregas_puntuales, pct_jornadas_puntuales, retraso_promedio_min, costo_promedio_usd, <vehículo>_pct_puntual y <vehículo>_tardias (por cada vehículo del JSON), cumple_meta, arranque_promedio_s, utilizacion_promedio, python, tk, metodo_inicio, intervalo_sondeo_ms`. La repetición se numera sola (1, 2, 3…) contando las filas completadas con la misma configuración.
- `InfoEntorno` → `resultados/entorno.json` y un diálogo «Entorno» en la GUI: sistema operativo, modelo de CPU (`sysctl -n machdep.cpu.brand_string` en macOS), núcleos físicos y lógicos, RAM, versiones de Python, Tk y matplotlib, y método de inicio.
- `analisis/resumen_experimentos.py`: lee el CSV, toma solo filas completadas con la configuración experimental (semilla 2026, lote 100, p 0,10, demora 20), verifica que haya 3 repeticiones por cada combinación de N ∈ {10 000, 100 000} y modo (secuencial, 1 trabajador, 2 trabajadores), es decir 18 filas, y genera `resultados/resumen_tiempos.csv` y `.md` con t1, t2, t3, promedio, mínimo, máximo, rendimiento = N / promedio, S = Ts/Tp y E = S/p, además de verificar que los indicadores enteros coinciden en cada N. Gráficas en `resultados/graficas/`: tiempos (promedio con barras mínimo–máximo), aceleramiento, eficiencia y desglose arranque/cómputo/coordinación a partir del monitor. No asumir que S > 1.
- Las 18 ejecuciones las hace Juan desde la GUI, una a la vez, en el equipo de medición. Escribe el procedimiento exacto en el README.

## 10. Documentación

- `README.md`: descripción, requisitos, instalación desde terminal (venv, `pip install -r requirements.txt`, Tk en macOS), ejecución (`python main.py`), pruebas (`python -m pytest -v`), procedimiento de experimentos y análisis, estructura del proyecto, decisiones de diseño, intervalos usados, un espacio para el **commit evaluado** (lo completo yo) y la lista de capturas.
- `docs/diagrama_clases.md`: diagrama de clases en Mermaid (`classDiagram`), coherente con el código, y un diagrama de secuencia del flujo de procesos y mensajes.
- `docs/informe_borrador.md`: esqueleto del informe técnico con las secciones de la guía (integrantes: Juan Alberto Guillén y [compañero]; modelo; diagrama de clases; flujo de procesos y mensajes; entorno; validaciones; tabla y gráfica de tiempos; indicadores; las 6 preguntas de análisis; aporte novedoso (monitor + Gantt); conclusiones; contribución de cada integrante), con marcadores `[[DATO]]` donde irán las cifras del CSV. Para la pregunta 6, incluir una alternativa considerada (por ejemplo, un solo objeto «Simulacion» que lo hiciera todo, o un proceso por vehículo) y por qué se descartó.

## 11. Criterios de calidad

- La misma lógica de jornada en ambos modos; ninguna clase del modelo importa tkinter.
- Mensajes por lote, nunca por viaje o descarga.
- Ningún camino del código deja procesos vivos ni colas abiertas.
- Errores comprensibles para el usuario en la GUI; los detalles técnicos van al Registro.

## 12. Fases

| Fase | Qué hacer | Commit sugerido |
|---|---|---|
| 0 | Leer la guía y el JSON, verificar Python y Tk, crear el venv, `requirements.txt`, `.gitignore` y el esqueleto de carpetas. Dejar en cada módulo las clases y firmas de métodos de la sección 4 con docstrings (cuerpos con `raise NotImplementedError`), para que la siguiente fase, la haga quien la haga, solo complete. Crear `docs/avance.md`. Mostrarme el plan y la lista de clases antes de seguir. | `Estructura inicial del proyecto` |
| 1 | Configuración, modelo, acumulador, indicadores y lotes + pruebas 1, 2, 5, 8 y 9. | `Modelo de simulacion y validacion del JSON` |
| 2 | `EjecucionSecuencial` + su prueba con los valores de referencia. | `Ejecucion secuencial` |
| 3 | `trabajador_main`, `EjecucionMultiproceso` y `MonitorProcesos` + pruebas 3, 4, 6 y 7. | `Ejecucion multiproceso con colas, evento y cierre` |
| 4 | GUI completa: parámetros, controles, progreso, resultados, comparación, registro, monitor, Gantt, CSV y entorno. Dime qué probar a mano. | `Interfaz grafica con monitor de procesos y Gantt` |
| 5 | `analisis/resumen_experimentos.py`, `docs/validacion.md` y el procedimiento de las 18 ejecuciones. | `Analisis de experimentos y procedimientos de validacion` |
| 6 | README, diagramas y borrador del informe. | `Documentacion y borrador del informe` |

Al empezar cada sesión: lee `docs/avance.md`. Si no existe, toca la Fase 0. Si existe, dime qué fases están hechas y pregúntame qué fase o parte vamos a hacer.
