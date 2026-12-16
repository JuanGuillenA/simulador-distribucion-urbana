# Bitácora del proyecto · Práctica 04

> Los dos asistentes leen este archivo al empezar cada sesión. Al cerrar una fase o parte, agregar una entrada en **Registro de fases** y actualizar la tabla **Estado de las fases**.

## Integrantes

| Integrante | Asistente |
|---|---|
| Juan Alberto Guillén | Claude Code |
| Ariel David Solano Rivera | ChatGPT/Codex |

En el informe y en los documentos, usar estos nombres donde las instrucciones dicen «[compañero]».

## Cómo empezar una sesión

1. En GitHub Desktop: *Fetch origin* y *Pull origin*.
2. Abrir el asistente en la carpeta del repositorio y decirle, por ejemplo:
   `Lee instrucciones_P04.md. Soy <nombre completo>. Haz la Fase N.`
3. El asistente lee esta bitácora, trabaja solo en esa fase, corre `python -m pytest -v` y agrega su entrada al **Registro de fases**. Los commits los hace cada integrante desde GitHub Desktop.

## Entorno acordado

- **Python 3.14.x en ambas computadoras** (misma versión menor, porque `randint` puede cambiar entre versiones). Equipo de medición: Python 3.14.11 (Homebrew) con Tcl/Tk 9.1.0 (`python-tk@3.14`).
  - Se comprobó con un script desechable que Python 3.14.4 y 3.14.11 reproducen **exactamente** los valores de referencia de `test_referencia.py` (N = 23 y N = 10 000, obtenidos con 3.13).
  - Se comprobó que Tk 9.1 funciona con matplotlib 3.11.2: se creó una ventana con `FigureCanvasTkAgg`, `NavigationToolbar2Tk` y `broken_barh`.
- Dependencias fijadas en `requirements.txt`: matplotlib 3.11.2, psutil 7.2.2 y pytest 9.2.0. No cambiarlas sin avisar.
- Tk en macOS con Homebrew: `brew install python-tk@3.14`. En Windows viene con el instalador de python.org (marcar «tcl/tk and IDLE»).
- Equipo de medición: Mac de Juan, macOS 26.5.1, Intel Core i5-1038NG7 @ 2.00 GHz (4 núcleos físicos, 8 lógicos), 16 GB de RAM.
- Cada integrante crea su propio `.venv` (no se sube):
  - macOS: `python3.14 -m venv .venv && source .venv/bin/activate`
  - Windows (PowerShell): `py -3.14 -m venv .venv` y luego `.venv\Scripts\Activate.ps1`. Si PowerShell bloquea el script, ejecutar una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. En cmd: `.venv\Scripts\activate.bat`.
  - Después: `python -m pip install -r requirements.txt` y `python -m pytest -v`
- Comprobar Tk: `python -c "import tkinter; print(tkinter.TkVersion)"`.
- Con una copia recién bajada (tras la Fase 1) deben pasar **192 pruebas** y no debe saltarse ninguna. Si alguna se salta por falta de Tk, instalar Tk antes de seguir.
- Para ver qué falta de una fase: `grep -rn 'NotImplementedError("Fase 2")' distribucion tests` (macOS) o `Select-String -Path distribucion\*.py,distribucion\gui\*.py,tests\*.py -Pattern 'Fase 2"'` (PowerShell).

## Estado de las fases

| Fase | Contenido | Estado | Integrante | Fecha |
|---|---|---|---|---|
| 0 | Estructura, venv, requirements, .gitignore, esqueleto y bitácora | ✅ Hecha | Juan Alberto Guillén | 2026-12-16 |
| 1 | Configuración, modelo, acumulador, indicadores y lotes + pruebas 1, 2, 5, 8 y 9 | ✅ Hecha | Juan Alberto Guillén | 2026-12-16 |
| 2 | `EjecucionSecuencial` (y la base `Ejecucion`) + prueba con los valores de referencia | Pendiente | | |
| 3 | `trabajador_main`, `EjecucionMultiproceso` y `MonitorProcesos` + pruebas 3, 4, 6 y 7 | Pendiente | | |
| 4 | GUI completa, CSV de experimentos y entorno | Pendiente | | |
| 5 | `analisis/resumen_experimentos.py`, `docs/validacion.md` y el procedimiento de las 18 ejecuciones | Pendiente | | |
| 6 | README, diagramas y borrador del informe | Pendiente | | |

## Convenciones del esqueleto (Fase 0)

- Todo método o función con lógica tiene el cuerpo `raise NotImplementedError("Fase N")`, donde N es la fase que lo completa. Para encontrar lo que falta: `grep -rn 'NotImplementedError("Fase 1")' distribucion tests analisis`.
- Lo que **ya está definido**: constantes, enums, campos de las dataclasses, clases de error, protocolo de mensajes, nombres y firmas públicas. Si una fase necesita cambiar algo de esto, que lo anote aquí y se lo diga al compañero. `tests/test_estructura.py` protege los nombres públicos.
- `main.py` ya está completo: solo conecta la GUI y la importa dentro de `main()` (requisito de spawn).
- Estilo: código, comentarios y mensajes en español, anotaciones de tipo y PEP 8 con líneas de hasta 99 caracteres (PEP 8 permite hasta 99 si el equipo lo acuerda).

## Qué completa cada fase

| Archivo | Clases y funciones | Fase |
|---|---|---|
| `distribucion/configuracion.py` | `hora_a_minutos`, `minutos_a_hora`, `CasoDistribucion` (carga, validación, `a_dict`, propiedades), `ParametrosEjecucion` (validación, `desde_textos`, `a_dict`/`desde_dict`, `clave_comparacion`) | 1 ✅ |
| `distribucion/modelo.py` | `SimuladorJornada`, `ResultadoJornada.completamente_puntual` | 1 ✅ |
| `distribucion/resultados.py` | `AcumuladorResultados`, `Indicadores.desde_acumulador` | 1 ✅ |
| `distribucion/lotes.py` | `Lote.dias`, `Lote.a_mensaje`, `generar_lotes` | 1 ✅ |
| `distribucion/ejecucion.py` | Base `Ejecucion` (estado común y propiedades), `generar_id_ejecucion` | 2 |
| `distribucion/secuencial.py` | `EjecucionSecuencial` | 2 |
| `tests/utilidades.py` | `ejecutar_sin_gui` | 2 |
| `distribucion/trabajador.py` | `trabajador_main`, `fallo_desde_entorno` | 3 |
| `distribucion/multiproceso.py` | `EjecucionMultiproceso` | 3 |
| `distribucion/monitor.py` | `MonitorProcesos`, `EstadoTrabajador` (métodos) | 3 |
| `distribucion/experimentos.py` | `InfoEntorno`, `RegistroExperimentos`, `ComparacionModos` | 4 |
| `distribucion/gui/*.py` | `AplicacionDistribucion` y paneles, Gantt | 4 |
| `analisis/resumen_experimentos.py` | Todo el script | 5 |
| `README.md`, `docs/diagrama_clases.md`, `docs/informe_borrador.md` | Documentación | 6 |
| `docs/validacion.md` | Procedimientos manuales | 5 |

## Registro de fases

### Fase 0 · Estructura inicial del proyecto

- **Integrante:** Juan Alberto Guillén (Claude Code). **Fecha:** 2026-12-16.
- **Lecturas:** `Practica_Unidad_4.pdf` (completo), `caso_distribucion.json` e `instrucciones_P04.md`. No hay contradicciones entre la guía y las instrucciones.
- **Archivos creados:**
  - `.gitignore`, `requirements.txt`, `pytest.ini`, `main.py`
  - `distribucion/`: `__init__.py`, `constantes.py`, `mensajes.py`, `configuracion.py`, `modelo.py`, `resultados.py`, `lotes.py`, `ejecucion.py`, `secuencial.py`, `trabajador.py`, `multiproceso.py`, `monitor.py` y `experimentos.py`
  - `distribucion/gui/`: `__init__.py`, `app.py`, `paneles.py`, `panel_monitor.py` y `panel_gantt.py`
  - `analisis/`: `__init__.py` y `resumen_experimentos.py`
  - `tests/`: `__init__.py`, `utilidades.py` y `test_estructura.py`
  - `resultados/{gantt,lotes,graficas,capturas}/.gitkeep`
  - `docs/avance.md`
  - `README.md`: sección provisional de requisitos
- **Decisiones (cambios o agregados a la arquitectura de la sección 4):**
  1. **`distribucion/mensajes.py` (nuevo):** el protocolo de mensajes (tipos y motivos) en un módulo sin dependencias. Así el productor (`trabajador`) y los consumidores (`multiproceso`, `monitor`) usan los mismos nombres, sin importaciones circulares.
  2. **Clases auxiliares de datos:** `ResultadoVehiculo` y `DetalleEntrega` (modelo), `AcumuladorVehiculo` e `IndicadoresVehiculo` (resultados), `RegistroLote`, `EstadoTrabajador` y `ResumenGantt` (monitor). Son registros pequeños con tipos explícitos en lugar de diccionarios sueltos.
  3. **`GeneradorAleatorio` (Protocol):** tipa el `rng` inyectable de `simular()`. `random.Random` y el `RngGuion` de las pruebas lo cumplen.
  4. **`simular(id_dia, rng=None, detallado=False)`:** el modo detallado es un argumento opcional que llena `ResultadoJornada.detalle`.
  5. **`sondear()` devuelve `bool`** (`True` si hay que volver a llamarlo). La GUI y `ejecutar_sin_gui` no necesitan revisar el estado aparte.
  6. **`Ejecucion.extraer_registro()`:** las ejecuciones acumulan las líneas para la pestaña Registro y la GUI las recoge. Ninguna clase de ejecución toca widgets.
  7. **`ParametrosEjecucion.trabajadores = 0`** significa «no aplica» (secuencial), igual que en el CSV. `desde_textos(trabajadores=None)` no valida ese campo.
  8. **`ComparacionModos` en `experimentos.py`:** el cálculo de S, E y la igualdad de acumuladores queda fuera de la GUI para poder probarlo.
  9. **`crear_figura_gantt` separado de `PanelGantt`:** la figura se arma solo con matplotlib, así que se puede guardar como PNG sin ventana.
  10. **`experimentos.py` no importa tkinter ni matplotlib a nivel de módulo:** las versiones se consultan dentro de `InfoEntorno.recolectar()`. La prueba de estructura lo exige.
  11. **Configuración experimental del análisis:** la semilla, el lote, la probabilidad y la demora se toman de los valores por defecto del JSON original, sin repetirlos como constantes. N ∈ {10 000, 100 000} y los modos son el diseño del experimento.
  12. **`pytest.ini`** con `pythonpath = .` y **`tests/` como paquete**, para importar `tests.utilidades`.
- **Pruebas:** `python -m pytest -v` → **21 pasan** (Python 3.14.11, Tk 9.1.0). `tests/test_estructura.py` comprueba:
  - los nombres públicos de cada módulo;
  - la firma de `trabajador_main`;
  - los 6 estados de la ejecución;
  - que `Ejecucion` sea abstracta y que ambas subclases la implementen;
  - que `main`, `trabajador`, `modelo` y los demás módulos sin GUI no carguen tkinter ni matplotlib.
- **Pendientes:**
  - [x] Juan: instalar Tk (`brew install python-tk@3.14`). Hecho: Tk 9.1.0 y 21 pruebas que pasan. Homebrew actualizó Python a 3.14.11 y el `.venv` lo usa automáticamente.
  - [ ] Juan: no actualizar `python@3.14` con Homebrew mientras se hacen las 18 mediciones, para que todas usen la misma versión.
  - [ ] Compañero: instalar Python 3.14.x con Tk, crear su `.venv` e instalar `requirements.txt`.
  - [ ] Fase 3: decidir la semántica exacta de `fallo["trabajador"]` y `fallo["lote"]` con reparto dinámico (ver el docstring de `trabajador_main`).
  - [ ] Decidir si `instrucciones_P04.md` y `Practica_Unidad_4.pdf` se suben al repositorio. No están en `.gitignore`.

### Fase 1 · Modelo de simulación y validación del JSON

- **Integrante:** Juan Alberto Guillén (Claude Code). **Fecha:** 2026-12-16.
- **Archivos completados** (ya no queda ningún `NotImplementedError("Fase 1")`): `distribucion/configuracion.py`, `distribucion/modelo.py`, `distribucion/resultados.py` y `distribucion/lotes.py`.
- **Pruebas nuevas:**

  | Archivo | Prueba de las instrucciones |
  |---|---|
  | `tests/test_jornada_manual.py` | 1 |
  | `tests/test_referencia.py` | 2 |
  | `tests/test_probabilidades.py` | 5 |
  | `tests/test_validacion.py` | 8 |
  | `tests/test_indicadores.py` | 9, más pruebas del acumulador |
  | `tests/test_lotes.py` | parte pura de la 4 |

  También se agregó `tests/conftest.py` (*fixtures* `caso`, `parametros` y `datos_caso`) y, en `tests/utilidades.py`, `RngGuion`, `RngRegistrador` y `simular_dias`.
- **Decisiones:**
  1. **Prueba manual con un generador controlado.** `RngGuion` devuelve los valores fijos de la tabla, comprueba que cada `randint` reciba el rango del JSON y registra el orden de los sorteos. Así queda documentado cómo se controlaron los valores (guía, validación 1). `docs/validacion.md` (Fase 5) puede citar el docstring de `test_jornada_manual.py`.
  2. **Cadena de orígenes.** Desde la segunda parada, `origen_id` debe ser el `cliente_id` de la parada anterior. Si el orden del arreglo y los tramos del JSON se contradicen, el error indica el campo. Las instrucciones no lo pedían; si el compañero prefiere quitarlo, basta con borrar ese bloque en `_validar_rutas` y su prueba.
  3. **`descripcion` es opcional** en el JSON (vale `""` si falta); el resto de las claves son obligatorias.
  4. **El JSON se lee como `utf-8-sig`**, para aceptar la marca BOM que agrega el Bloc de notas de Windows.
  5. **La meta se compara con fracciones exactas** (`CasoDistribucion.meta_exacta`, propiedad nueva). En `float`, `0.07 * 100` da 7.000000000000001 y una ejecución justo en el límite daría «no cumple». La regla sigue siendo `% jornadas puntuales >= meta × 100`.
  6. **`ParametrosEjecucion` se valida también al construirse** (`__post_init__`), no solo desde los textos de la GUI. `trabajadores = 0` solo es válido como «no aplica»; `desde_textos` exige ≥ 1 cuando se da el campo.
  7. **`AcumuladorResultados.combinar`** acepta un acumulador sin vehículos (p. ej. `AcumuladorResultados()`) y toma los del otro. Si ambos tienen vehículos distintos, lanza `ValueError`.
  8. **`IndicadoresVehiculo.retraso_promedio_min`** se calcula también por ruta (dato extra para el informe).
  9. **Rendimiento:** el modelo tarda unos 20 µs por día en el equipo de medición (≈ 2 ms por lote de 100 días), en línea con lo que suponen las instrucciones.
- **Pruebas:** `python -m pytest -v` → **192 pasan** (Python 3.14.11).
  - Los valores de referencia de N = 23 y N = 10 000 coinciden exactamente.
  - Chequeo de mutaciones hecho a mano en una copia del proyecto: se introdujeron 13 errores típicos y cada uno hizo fallar al menos una prueba. Entre ellos: `u <= p`, límite no inclusivo, sorteos en otro orden, sorteo omitido con p = 0 o 1, reloj sin reiniciar, meta estricta o en `float`, 12 entregas o 2 vehículos fijos, lote con `fin` inclusivo, coma decimal no aceptada y `bool` aceptado como entero.
- **Pendientes:**
  - [ ] Fase 2: la base `Ejecucion`, `EjecucionSecuencial`, `generar_id_ejecucion` y `ejecutar_sin_gui` (en `tests/utilidades.py`), más la prueba de referencia con `EjecucionSecuencial`.
  - [ ] Fase 3: agregar a `tests/test_lotes.py` la ejecución multiproceso 23/10 con 2 trabajadores.
