# Simulación de distribución urbana mediante multiprocessing

> **Borrador.** Antes de entregar, complete las marcas y borre esta nota.
> `[[DATO]]`: cifra que sale de las 18 ejecuciones. `[[PEGAR]]`: tabla o imagen ya generada.
> `[[CONFIRMAR]]`: frase que solo vale si las mediciones la respaldan.
> Los valores para 10 000 jornadas que aparecen sin marca son exactos: con la semilla 2026
> siempre salen iguales y las pruebas automatizadas los comprueban.

| | |
|---|---|
| **Carrera y asignatura** | Computación, Computación Paralela |
| **Práctica** | 04 |
| **Docente** | Ing. Gabriel Alejandro León Paredes, PhD. |
| **Integrantes** | Juan Alberto Guillén y Ariel David Solano Rivera |
| **Repositorio** | https://github.com/JuanGuillenA/simulador-distribucion-urbana |
| **Commit evaluado** | `[[DATO: hash]]` |

## 1. Introducción

Una distribuidora ficticia de alimentos de Cuenca atiende a 12 restaurantes con dos vehículos.
Todas las descargas deben terminar hasta las 12:00. Este trabajo estima, mediante simulación
Monte Carlo, qué porcentaje de entregas es puntual, con qué frecuencia se completa a tiempo toda
la distribución y cuánto cuesta cada jornada. También compara la misma simulación en modo
secuencial y multiproceso, para medir en qué condiciones conviene repartir el trabajo.

## 2. Descripción del modelo

Cada jornada es un escenario independiente. Los dos vehículos salen a las 08:00 y visitan seis
clientes cada uno, en el orden del archivo `caso_distribucion.json`. En cada parada se hacen tres
sorteos, siempre en este orden:

1. el viaje, un entero uniforme dentro del rango del tramo;
2. un número entre 0 y 1, que indica incidente si es menor que la probabilidad (0,10);
3. la descarga, un entero uniforme entre 10 y 20 minutos.

El reloj del vehículo suma el viaje, la descarga y, si hubo incidente, 20 minutos. La entrega es
puntual si termina a las 12:00 o antes. El costo diario es 120 USD más 15 USD por cada entrega
tardía.

El día `i` usa su propio generador, `random.Random(2026 + i)`. La semilla depende del día y no
del proceso que lo calcula, así que el resultado no cambia con el reparto del trabajo.

**Supuestos.** Los pedidos caben en los vehículos; no hay descansos, reposición ni retorno al
depósito. Los tiempos son didácticos y los incidentes son independientes entre sí.

## 3. Diseño orientado a objetos

`[[PEGAR: diagramas 1 y 2 de docs/diagrama_clases.md]]`

| Responsabilidad | Clases | Por qué están separadas |
|---|---|---|
| Configuración | `CasoDistribucion`, `Ruta`, `Parada`, `ParametrosEjecucion` | Los datos se validan una sola vez, antes de simular |
| Simulación | `SimuladorJornada`, `ResultadoJornada` | Es la única lógica de jornada y la usan ambos modos |
| Resultados | `AcumuladorResultados`, `Indicadores` | Los totales enteros se suman sin error de redondeo; los promedios se calculan al final |
| Coordinación | `Ejecucion`, `EjecucionSecuencial`, `EjecucionMultiproceso`, `trabajador_main` | Los dos modos ofrecen la misma interfaz a la ventana |
| Seguimiento y registro | `MonitorProcesos`, `RegistroExperimentos`, `ComparacionModos`, `InfoEntorno` | Guardan datos sin depender de widgets |
| Presentación | `AplicacionDistribucion` y sus paneles | Solo muestran datos y reciben acciones del usuario |

`trabajador_main` es una función y no un método porque `spawn` necesita importar por su nombre el
punto de entrada de cada proceso.

## 4. Flujo de procesos y mensajes

`[[PEGAR: diagrama 3 de docs/diagrama_clases.md]]`

El proceso principal crea los trabajadores con el contexto `spawn`, dos colas y un evento:

- **Cola de tareas:** lleva lotes identificados (`id_lote`, inicio y fin) y, al final, un
  centinela por trabajador.
- **Cola de resultados:** trae los totales de cada lote, los errores y las confirmaciones de
  salida.
- **Evento:** pide la cancelación. Cada trabajador lo consulta entre jornadas.

Cada trabajador toma un lote cuando termina el anterior. Así, si uno avanza más despacio, el otro
procesa más lotes. El principal verifica cada lote recibido y suma sus totales.

## 5. Entorno de medición

| Elemento | Valor |
|---|---|
| Sistema operativo | macOS 26.5.1 |
| CPU | Intel Core i5-1038NG7, 2,00 GHz |
| Núcleos | 4 físicos y 8 lógicos |
| RAM | 16 GB |
| Python y Tk | 3.14.11 y 9.1 |
| matplotlib | 3.11.2 |
| Inicio de procesos | `spawn` |

`[[CONFIRMAR con resultados/entorno.json]]`

## 6. Validaciones

| Validación | Resultado |
|---|---|
| Ruta manual con valores controlados | Una entrega termina a las 12:00 (puntual) y otra a las 12:20 (tardía, 20 min). Costo: 135 USD |
| Equivalencia con 10 000 jornadas | Secuencial, 1 y 2 trabajadores dan los mismos totales enteros. Las medias coinciden con una tolerancia absoluta de 10⁻⁹ |
| 23 jornadas en lotes de 10 | 23 jornadas y 276 entregas, sin duplicados ni faltantes |
| Probabilidades 0 y 1 | 0 incidentes y 12 por jornada |
| Cancelación y cierre con trabajadores activos | Se conservan las jornadas completas y no quedan procesos vivos |
| Entrada inválida | Cada error indica el campo y la ejecución no empieza |
| Fallo de un trabajador | La ejecución termina como «fallida», nunca como completa |

Para controlar la ruta manual, la prueba sustituye el generador aleatorio por uno que devuelve
valores fijos. La suite tiene 253 pruebas y todas pasan en el equipo de medición. El detalle está
en `docs/validacion.md`.

`[[PEGAR: capturas v1_cancelada.png y v2_cierre.png]]`

## 7. Experimentos

Se hicieron 18 ejecuciones desde la ventana, de una en una: tres repeticiones de cada modo para
10 000 y 100 000 jornadas. Todas usaron semilla 2026, lote 100, probabilidad 0,10 y demora de
20 min. Los modos se alternaron en tres rondas para repartir entre ellos el efecto de la
temperatura del procesador.

El tiempo se midió con `time.perf_counter()`. Incluye preparar los lotes, crear los procesos,
calcular, consolidar y cerrar procesos y colas. Excluye la carga del JSON, la exportación y las
gráficas. Corresponde a la aplicación con ventana: las colas se consultan cada 20 ms, el modo
secuencial calcula en bloques de 30 ms y la ventana se actualiza cada 100 ms como máximo.

`[[PEGAR: tabla de tiempos de resultados/resumen_tiempos.md]]`

`[[PEGAR: resultados/graficas/tiempos.png, aceleramiento.png, eficiencia.png y desglose.png]]`

Se usan rendimiento = N / tiempo promedio, S = Ts / Tp y E = S / p.

## 8. Indicadores empresariales

`[[PEGAR: tabla de indicadores de resultados/resumen_tiempos.md]]`

`[[PEGAR: captura ejecucion.png]]`

## 9. Análisis

### 9.1 ¿La operación alcanza la meta del 95 %?

**No.** Con 10 000 jornadas, el 85,00 % termina con las 12 entregas puntuales, 10 puntos por
debajo de la meta. El margen de error muestral es de unos ±0,7 puntos con 95 % de confianza, así
que la diferencia no se debe al azar. Con 100 000 jornadas el resultado es `[[DATO]]` %.

El 98,68 % de las entregas individuales sí es puntual. Ambas cifras son compatibles: basta una
entrega tardía entre las 12 para que la jornada deje de ser completamente puntual.

**V2 concentra más incumplimientos:** 1 106 entregas tardías frente a 478 de V1, el 69,8 % del
total. Sus tramos suman en promedio 115 minutos de viaje, contra 105 de V1. Con descargas e
incidentes, V2 termina en promedio hacia las 11:37 y V1 hacia las 11:27, por lo que V2 tiene
menos margen. Casi todas las tardías ocurren en la última parada: 1 081 de 1 106 en R12 y 473 de
478 en R06.

El costo promedio es de 122,38 USD, solo 2,38 USD sobre el costo fijo. El problema del plan es de
cumplimiento más que de costo.

**Limitaciones.** La conclusión vale bajo los supuestos del modelo. Los rangos son didácticos, los
incidentes son independientes y la probabilidad no cambia con la hora. En la práctica, la lluvia o
el tráfico afectarían a varios tramos a la vez.

### 9.2 ¿Por qué los escenarios son adecuados para paralelizarse?

Cada jornada tiene su propia semilla y no necesita datos de otra, así que pueden calcularse en
cualquier orden y en cualquier proceso. Conviene distinguir cuatro conceptos:

- **Vehículo:** parte del modelo. Los dos avanzan por separado dentro de la jornada, pero no
  equivalen a procesos.
- **Jornada:** la unidad independiente de cálculo.
- **Lote:** un grupo de jornadas (100 en los experimentos). Es la unidad que viaja por las colas.
- **Proceso:** quien calcula. Su cantidad es configurable y no depende del número de vehículos.

### 9.3 ¿Los modos generan los mismos resultados?

Sí. Los tres modos dan los mismos totales enteros. Con 10 000 jornadas: 118 416 entregas
puntuales, 1 584 tardías, 8 500 jornadas completamente puntuales, 17 842 minutos de retraso y
1 223 760 USD. Hay tres razones:

1. La semilla depende del día, no del proceso ni del lote.
2. Los sorteos siguen siempre el mismo orden, incluso con probabilidad 0 o 1.
3. Los totales son enteros, y su suma no depende del orden en que llegan los lotes.

Además, el principal comprueba que cada lote llegue una sola vez y que la suma de los
identificadores sea N(N − 1)/2, lo que revela duplicados y faltantes. En las 18 ejecuciones los
indicadores coincidieron para cada N `[[CONFIRMAR]]`.

### 9.4 ¿Cómo cambian el tiempo, el rendimiento, el aceleramiento y la eficiencia?

| N | Trabajadores | S | E |
|---|---|---|---|
| 10 000 | 1 | `[[DATO]]` | `[[DATO]]` |
| 10 000 | 2 | `[[DATO]]` | `[[DATO]]` |
| 100 000 | 1 | `[[DATO]]` | `[[DATO]]` |
| 100 000 | 2 | `[[DATO]]` | `[[DATO]]` |

El tiempo multiproceso se compone de un costo casi fijo y otro que se reparte:

- **Creación de procesos.** `spawn` inicia un intérprete nuevo e importa los módulos. Tarda
  `[[DATO]]` s por trabajador y no depende de N.
- **Cálculo.** Se divide entre los trabajadores.
- **Serialización y colas.** Cada lote genera un mensaje de tarea y dos de resultado. Con 10 000
  jornadas hay 100 lotes; con 100 000, hay 1 000. Enviar totales por lote evita un mensaje por
  cada entrega.
- **Consolidación y ventana.** El principal consulta las colas cada 20 ms mientras atiende la
  ventana, de modo que el final puede detectarse con ese retraso.

Con 10 000 jornadas el cálculo es corto y la creación de procesos pesa más que el ahorro: el modo
multiproceso resulta más lento `[[CONFIRMAR]]`. Con 100 000, el costo fijo se reparte entre diez
veces más trabajo y dos trabajadores superan al secuencial, con S = `[[DATO]]` `[[CONFIRMAR]]`.
Un solo trabajador no aporta ventaja, porque hace el mismo cálculo y añade la comunicación
`[[CONFIRMAR]]`.

La eficiencia queda por debajo de 1 porque la creación, los mensajes y la consolidación no se
reparten entre los trabajadores `[[CONFIRMAR]]`.

### 9.5 ¿Cómo se resuelven la cancelación, los errores y el cierre?

- **Cancelación.** El principal deja de enviar lotes, activa el evento y manda un centinela por
  trabajador. Cada trabajador termina la jornada en curso y devuelve las completas. El estado es
  «cancelada» y no se evalúa la meta ni el aceleramiento.
- **Errores.** Una excepción llega como mensaje con su detalle. Si un proceso muere sin avisar, el
  principal lo detecta por su código de salida. En ambos casos la ejecución queda «fallida».
- **Cierre.** Al cerrar la ventana se sigue el mismo camino que al cancelar y se comprueba que no
  queden procesos vivos.

Estas decisiones evitan bloqueos y resultados incompletos:

1. La cola de resultados se vacía antes de `join()`.
2. Los trabajadores esperan tareas con un plazo de 0,1 s, nunca de forma indefinida.
3. El final se decide por los mensajes de salida y el estado de los procesos, no con `empty()` ni
   `qsize()`.
4. `terminate()` solo se usa si un trabajador no sale dentro del plazo, y queda registrado.

Durante las pruebas apareció un caso poco común: si un trabajador muere de golpe mientras consulta
el evento, puede dejar tomado su candado interno y bloquear al principal. Por eso, tras una muerte
inesperada, el principal no toca el evento y recurre a los centinelas y al plazo de cierre.

### 9.6 ¿Qué responsabilidades se asignaron y qué alternativa se consideró?

Las responsabilidades están en la sección 3. Se consideró crear **un proceso por vehículo** y se
descartó por tres motivos:

1. Limita el paralelismo a dos procesos, aunque el equipo tenga más núcleos.
2. Cada jornada tarda unos 20 µs, demasiado poco para compensar el envío de mensajes.
3. V1 y V2 comparten el generador del día: los sorteos de V2 continúan los de V1. Separarlos
   obligaría a cambiar el orden de generación que fija la guía.

También se descartó una única clase que simulara, coordinara y dibujara. Habría mezclado la
ventana con el cálculo, y los trabajadores tendrían que importar Tkinter para usar el modelo.

## 10. Aporte adicional: monitor de procesos y diagrama de Gantt

La aplicación muestra en vivo el PID, el estado y los lotes de cada trabajador. Al terminar, un
diagrama de Gantt presenta el arranque y cada lote en una línea de tiempo. Se dibuja después de
detener el cronómetro para no alterar la medición. Permite ver el costo de creación y el
equilibrio de la carga, que explican los resultados de la sección 9.4.

`[[PEGAR: capturas procesos.png y gantt.png]]`

## 11. Conclusiones

1. El plan no alcanza la meta: el 85,00 % de las jornadas es completamente puntual, frente al 95 %
   requerido. V2 origina el 69,8 % de las entregas tardías.
2. Los dos modos dan resultados idénticos, porque la semilla depende del día y los totales son
   enteros.
3. El paralelismo conviene cuando el cálculo supera con claridad el costo de crear los procesos.
   En este equipo ocurrió con `[[DATO]]` jornadas, con S = `[[DATO]]` `[[CONFIRMAR]]`.
4. Separar la simulación de la coordinación y de la ventana permitió usar la misma lógica en ambos
   modos y probarla sin interfaz.

## 12. Recomendaciones

1. Evaluar primero cambios en V2, como adelantar su salida o reasignar R12. El efecto debe
   comprobarse con una nueva simulación.
2. Usar el modo secuencial para pocas jornadas y el multiproceso para cantidades grandes
   `[[CONFIRMAR]]`.
3. Sustituir los rangos didácticos por tiempos reales antes de tomar decisiones de operación.

## 13. Contribución de cada integrante

| Integrante | Contribución |
|---|---|
| Juan Alberto Guillén | Estructura del proyecto, validación del JSON, modelo de simulación, indicadores, análisis de experimentos, correcciones de cierre y fluidez, mediciones y documentación |
| Ariel David Solano Rivera | Ejecución secuencial, ejecución multiproceso, monitor de procesos, interfaz gráfica, diagrama de Gantt y registro en CSV |

**Herramientas de apoyo.** Se usaron asistentes de programación: Claude Code (Juan) y ChatGPT/Codex
(Ariel). `[[CONFIRMAR: los dos integrantes revisan esta sección]]`

## Referencias

- Python Software Foundation. *multiprocessing: Process-based parallelism*.
  https://docs.python.org/3.14/library/multiprocessing.html
- Python Software Foundation. *random: Generate pseudo-random numbers*.
  https://docs.python.org/3.14/library/random.html
- Python Software Foundation. *time.perf_counter*.
  https://docs.python.org/3.14/library/time.html#time.perf_counter
