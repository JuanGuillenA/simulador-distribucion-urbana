# Especificación · Fase 3: ejecución multiproceso

## Alcance

Completar `trabajador_main`, `fallo_desde_entorno`, `EjecucionMultiproceso` y
`MonitorProcesos`. Conservar la interfaz pública y el protocolo de mensajes
definidos en el esqueleto. La GUI y la exportación automática son de la fase 4.

## Contratos observables

- `iniciar()` toma `t0` antes de crear lotes y procesos. Todo objeto de
  multiprocessing sale de un único contexto `spawn`. Cada trabajador recibe
  datos serializables y simula jornadas completas con el modelo de la fase 1.
- El principal despacha lotes de forma incremental; los trabajadores envían
  mensajes por lote. El principal drena resultados antes de `join()`, acepta
  cada `id_lote` una vez y valida rango, días y suma de identificadores.
- La cancelación detiene el despacho, activa el evento y envía centinelas.
  Los trabajadores consultan el evento entre jornadas y reportan la parte
  completa de un lote en curso. El estado final es `CANCELADA` si no hubo error.
- Un mensaje `error`, una salida inesperada, un lote inválido, un código de
  salida distinto de cero o una verificación final fallida produce `FALLIDA`.
  Los errores comprensibles van a `errores` y los tracebacks al registro.
- El cierre normal deja procesos y colas cerrados. `terminate()` solo se usa si
  vence el plazo de `cerrar()` y queda registrado como emergencia.
- `MonitorProcesos` guarda estados por PID, marcas absolutas de
  `perf_counter()`, lotes y métricas para el Gantt, sin importar widgets.

## Decisión para la inyección de fallos

La condición determinista es el **ID del lote**: el fallo se dispara cuando
*cualquier* trabajador toma `fallo["lote"]`. El campo `"trabajador"` se conserva
en el diccionario por compatibilidad con el contrato, pero no restringe quién
ejecuta el fallo. Así el reparto dinámico no vuelve intermitentes las pruebas.
`fallo_desde_entorno("excepcion:2")` y `"salida:2"` siguen devolviendo
`"trabajador": 0` como indica su docstring.

## Criterios de aceptación

1. Los acumuladores enteros del modo secuencial y del multiproceso con uno y
   dos trabajadores son idénticos para 10 000 jornadas; las medias coinciden
   con tolerancia absoluta de `1e-9`.
2. Con 23 jornadas y lotes de 10 se registran 23 jornadas, 276 entregas y
   `suma_ids == 253`, con tres lotes aceptados una sola vez.
3. Cancelar y cerrar en plena ejecución conservan los días reportados, dejan
   todos los PID inactivos, sin `terminate()` en el camino normal.
4. Un fallo por excepción deja `FALLIDA` con traceback; una salida abrupta
   deja `FALLIDA` y registra el código 3. Ninguno deja procesos vivos.
5. El monitor produce datos y CSV de lotes coherentes, y `resumen()` incluye
   los PID, `spawn`, arranque y utilización cuando existen datos.
6. La suite completa de las fases anteriores sigue pasando con Python 3.14.
