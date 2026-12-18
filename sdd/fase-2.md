# Especificación · Fase 2: ejecución secuencial

## Alcance

Completar `Ejecucion`, `generar_id_ejecucion`, `EjecucionSecuencial` y el ayudante
`ejecutar_sin_gui`. Reutilizar `SimuladorJornada` y `generar_lotes` de la fase 1.
No cambiar la lógica de una jornada ni las interfaces públicas.

## Contratos observables

- Una ejecución empieza en `PREPARADA`, con acumulador vacío y cronómetro sin
  iniciar. `iniciar()` solo funciona una vez; toma `t0` antes de preparar lotes.
- `sondear()` procesa trabajo en el proceso principal durante un presupuesto de
  unos 30 ms, comprueba el reloj cada 50 días como máximo y devuelve `True`
  mientras haya trabajo. Devuelve `False` en un estado terminal. Cada lote usa
  su propio acumulador y se combina al completarse.
- `progreso` y `dias_completados` reflejan días consolidados. En una cancelación,
  se consolida también la parte completa del lote en curso.
- Una ejecución completa exige `dias == N` y `suma_ids == N(N-1)/2`. Si falla la
  verificación, el estado es `FALLIDA` y se registra el motivo. La cancelación
  termina como `CANCELADA` en el siguiente sondeo y no concluye la meta.
- `resumen()` solo funciona al terminar; contiene los parámetros, estado,
  cronómetro, PID principal, acumulador e indicadores. En secuencial, los
  trabajadores son 0, los PID de trabajadores están vacíos y el método de
  inicio es `no aplica`.
- `cerrar()` cancela una ejecución activa y devuelve `[]`. La ejecución no
  crea procesos ni colas.
- El ayudante de pruebas inicia si hace falta, sondea hasta el final y, si
  vence el plazo, cierra la ejecución antes de lanzar `TimeoutError`.

## Decisiones

- El ID de ejecución contiene fecha, hora, microsegundos, modo y un sufijo
  aleatorio corto. Así dos ejecuciones iniciadas en el mismo instante no pisan
  sus archivos.
- `fecha_hora` se captura al iniciar, en hora local ISO 8601.
- Los mensajes del registro incluyen hora local. Los detalles técnicos de una
  excepción se guardan allí; `errores` contiene un mensaje comprensible.

## Criterios de aceptación

1. Las pruebas existentes siguen pasando.
2. Con 23 días y lote 10, el acumulador coincide exactamente con la referencia
   de la fase 1; también con 10 000 días.
3. `sondear()` no resuelve una ejecución grande en un solo paso y permite
   consultar el avance entre pasos.
4. Cancelar conserva las jornadas completas, incluidos los días del lote
   parcial; el veredicto de la meta queda sin conclusión.
5. No se puede reiniciar una ejecución terminada y `resumen()` rechaza una
   ejecución activa.
6. Una falla de verificación produce `FALLIDA`, nunca `COMPLETADA`.
