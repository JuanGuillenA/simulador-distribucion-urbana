# simulador-distribucion-urbana
Simulador Monte Carlo de cumplimiento y costos para operaciones de distribución urbana, con ejecución paralela por procesos y monitoreo de trabajadores en tiempo real.

## Requisitos (provisional; el README completo se escribe en la Fase 6)

- **Python 3.14.x**. Los dos integrantes usan la misma versión menor porque `randint` puede cambiar entre versiones de Python.
- **Tk** para ese Python. En macOS con Homebrew: `brew install python-tk@3.14`. En Windows viene con el instalador de python.org.

```bash
python3.14 -m venv .venv            # Windows: py -3.14 -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest -v
```

## Ejecutar la aplicación

```bash
python main.py
```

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
- En la tercera ronda, capture *Comparación* después del paso 3 y después del paso 6. Esa
  sección se vacía al cambiar las jornadas. Vuelva a *Ejecución* antes de continuar.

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

## Validación

Las pruebas automatizadas y los procedimientos manuales están en
[docs/validacion.md](docs/validacion.md).
