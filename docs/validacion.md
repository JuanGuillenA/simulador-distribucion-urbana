# Validación

Comprobaciones de la sección 7 de la guía. La primera parte está automatizada; la
segunda son procedimientos para repetir a mano en la ventana, con su captura.

Los mensajes y valores citados son los que mostró la aplicación en el equipo de medición
(macOS, Python 3.14.11, Tk 9.1) el 2026-12-18.

## 1. Pruebas automatizadas

```bash
python -m pytest -v
```

Resultado en el equipo de medición: **253 pruebas pasan**, ninguna se salta. En Windows se
salta una, la de ⌘Q, que solo existe en macOS.

| Validación de la guía | Qué se comprueba | Archivo |
|---|---|---|
| 1. Ruta manual | Reloj, retraso y penalización, con una entrega a las 12:00 y otra posterior | `tests/test_jornada_manual.py` |
| 2. Equivalencia | Secuencial y multiproceso con 1 y 2 trabajadores dan los mismos enteros | `tests/test_equivalencia.py`, `tests/test_referencia.py` |
| 3. Lote no divisible | 23 días en lotes de 10: 23 jornadas y 276 entregas, sin duplicados ni faltantes | `tests/test_lotes.py` |
| 4. Probabilidades 0 y 1 | 0 incidentes y 12 por jornada; siempre 36 sorteos por día | `tests/test_probabilidades.py` |
| 4. Cancelación y cierre | Se conservan las jornadas completas y no queda ningún proceso vivo | `tests/test_cancelacion_cierre.py` |
| 4. Entrada inválida | Cada error del JSON y de los parámetros indica su campo | `tests/test_validacion.py` |
| Fallos de trabajadores | Excepción, salida abrupta y muerte repentina terminan en «fallida» | `tests/test_fallos.py` |

### Cómo se controló la ruta manual

La prueba no usa azar. `RngGuion` (en `tests/utilidades.py`) sustituye al generador, devuelve
los valores de la tabla en orden y comprueba que cada sorteo pida el rango del JSON. Los
parámetros son los predeterminados: probabilidad 0,10 y demora de 20 min.

| Vehículo | Cliente | Viaje | Sorteo | Incidente | Descarga | Hora de fin | Estado | Retraso |
|---|---|---|---|---|---|---|---|---|
| V1 | R01 | 25 | 0,05 | sí (+20) | 17 | 09:02 | puntual | 0 |
| V1 | R02 | 20 | 0,50 | no | 17 | 09:39 | puntual | 0 |
| V1 | R03 | 25 | 0,05 | sí (+20) | 17 | 10:41 | puntual | 0 |
| V1 | R04 | 20 | 0,90 | no | 17 | 11:18 | puntual | 0 |
| V1 | R05 | 25 | 0,10 | no (0,10 no es menor que 0,10) | 17 | **12:00** | **puntual** | 0 |
| V1 | R06 | 10 | 0,99 | no | 10 | **12:20** | **tardía** | 20 |
| V2 | R07 a R12 | mínimos | 0,99 | no | 10 | 08:30 a 10:25 | puntuales | 0 |

Resultado: 11 entregas puntuales, 1 tardía, 20 min de retraso y un costo de
120 + 15 = **135 USD**. La jornada no cuenta como completamente puntual.

### Valores de la equivalencia

Con 10 000 días y semilla 2026, los tres modos dan exactamente estos enteros. Las medias se
comparan con una tolerancia absoluta de 10⁻⁹.

| Total | V1 | V2 |
|---|---|---|
| 118 416 puntuales y 1 584 tardías | 59 522 y 478 | 58 894 y 1 106 |
| 17 842 min de retraso | 4 898 | 12 944 |
| 8 500 jornadas puntuales, 11 939 incidentes y 1 223 760 USD | | |

## 2. Procedimientos en la ventana

Las pruebas automatizadas ya cubren las cuatro validaciones de la guía. Estos procedimientos
agregan evidencia visual. Si falta tiempo, dé prioridad a V1, V2 y V4.

Hágalos **después** de las 18 mediciones. Las filas que agregan a `experimentos.csv` no entran
en el análisis, porque quedan canceladas, fallidas o con otra configuración. No complete aquí
ninguna ejecución de 10 000 o 100 000 jornadas con los valores predeterminados: contaría como
una cuarta repetición.

Guarde las capturas en `resultados/capturas/` con el nombre indicado. Para capturar una
ventana en macOS: ⌘⇧4, barra espaciadora y clic.

### Cómo ver los procesos

En otra terminal, antes y después de cada prueba:

```bash
ps -ax | grep -i "[p]ython"
```

En Windows (PowerShell): `Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" | Select ProcessId, CommandLine`

Durante una ejecución aparecen `main.py` y una línea con `spawn_main` por cada trabajador. En
macOS también aparece `resource_tracker`: es un auxiliar de Python que sigue abierto mientras
la ventana esté abierta. **No es un trabajador**.

### Lista de procedimientos

**V1. Cancelar una ejecución** · captura `v1_cancelada.png`

1. Escriba 2000000 en *Jornadas* y pulse *Multiproceso*.
2. Después de uno o dos segundos, pulse *Cancelar ejecución*.
3. Esperado: «Simulación cancelada», una cantidad de jornadas mayor que 0 y menor que
   2 000 000, y «No concluyente: ejecución cancelada».
4. En *Procesos*, los dos trabajadores figuran como «cancelado» con `exitcode` 0. En `ps` ya no
   hay líneas con `spawn_main`.

**V2. Cerrar la ventana con trabajadores activos** · captura `v2_cierre.png` (la terminal)

1. Repita el paso 1 de V1 y ejecute `ps` para ver los trabajadores.
2. Cierre la ventana con el botón rojo mientras calcula.
3. Esperado: la terminal muestra `Cierre de ventana: 0 procesos activos (trabajadores: …)` con
   los dos PID, y `ps` ya no los muestra.

**V3. Salir con ⌘Q (solo macOS)** · captura `v3_cmd_q.png` (la terminal)

Igual que V2, pero saliendo con ⌘Q. El resultado esperado es el mismo.

**V4. Entrada inválida** · captura `v4_entrada_invalida.png`

Cambie un campo, pulse *Multiproceso* y compruebe el aviso. No debe empezar ninguna ejecución.

| Campo | Valor | Aviso esperado |
|---|---|---|
| Jornadas | `0` | «días: debe ser un número entero mayor o igual a 1; se recibió 0» |
| Tamaño de lote | `2,5` | «tamaño de lote: debe ser un número entero, sin decimales; se recibió '2,5'» |
| Prob. de incidente | `1,5` | «probabilidad de incidente: debe ser un número entre 0 y 1…» |
| Demora | `-3` | «demora por incidente: debe ser un número entero mayor o igual a 0; se recibió -3» |

**V5. JSON ausente** · captura `v5_json_ausente.png`

```bash
mv caso_distribucion.json caso_distribucion.bak
python main.py
mv caso_distribucion.bak caso_distribucion.json    # al terminar, siempre
```

Esperado: «no se encontró el archivo …/caso_distribucion.json», y los botones de ejecutar
deshabilitados.

**V6. JSON inválido** · captura `v6_json_invalido.png`

1. Cree una copia con un mínimo mayor que el máximo:

   ```bash
   python -c "import json; d = json.load(open('caso_distribucion.json', encoding='utf-8')); d['rutas'][0]['paradas'][0]['viaje_min_minutos'] = 99; json.dump(d, open('resultados/caso_malo.json', 'w'))"
   ```

2. Cárguela con *Cambiar archivo*.
3. Esperado: «rutas[0].paradas[0].viaje_min_minutos: el mínimo (99) no puede ser mayor que el
   máximo viaje_max_minutos (25)».
4. Borre la copia: `rm resultados/caso_malo.json`.

**V7. Excepción en un trabajador** · captura `v7_excepcion.png`

1. Abra la aplicación con `P04_FALLO=excepcion:2 python main.py`.
   En PowerShell: `$env:P04_FALLO = "excepcion:2"; python main.py`.
2. Pulse *Multiproceso*.
3. Esperado: aviso «Trabajador … falló: Fallo simulado», «Simulación fallida» y «No concluyente:
   ejecución fallida». El *traceback* está en *Registro*.

**V8. Salida abrupta de un trabajador** · captura `v8_salida_abrupta.png`

1. Igual que V7, con `P04_FALLO=salida:2 python main.py`.
2. Esperado: «El trabajador … terminó inesperadamente con código 3» y «Simulación fallida».
   Puede mostrar casi todas las jornadas, porque el otro trabajador termina los lotes ya
   repartidos. Aun así, la ejecución nunca figura como completada.

**V9. Probabilidades 0 y 1, y lote no divisible** · captura `v9_probabilidades.png`

| Jornadas | Lote | Prob. | Esperado |
|---|---|---|---|
| 1000 | 100 | `0` | 100,00 % de jornadas puntuales, $120,00; 0 en la columna `incidentes` del CSV |
| 1000 | 100 | `1` | 0,00 % de jornadas puntuales, $179,96; 12000 incidentes |
| 23 | 10 | `0,10` | 23 jornadas, 78,26 % de jornadas puntuales, $123,26; 30 incidentes |

### Registro de resultados

Complete la tabla al hacer cada procedimiento.

| Procedimiento | Fecha | ¿Salió lo esperado? | Observaciones |
|---|---|---|---|
| V1. Cancelar | | | |
| V2. Cerrar la ventana | | | |
| V3. ⌘Q | | | |
| V4. Entrada inválida | | | |
| V5. JSON ausente | | | |
| V6. JSON inválido | | | |
| V7. Excepción | | | |
| V8. Salida abrupta | | | |
| V9. Probabilidades y 23/10 | | | |
