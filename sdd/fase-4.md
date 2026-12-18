# Especificación · Fase 4: interfaz y registro

## Alcance

Completar `distribucion/experimentos.py` y `distribucion/gui/`. Conectar las
ejecuciones de las fases 2 y 3 sin modificar el modelo ni el protocolo.

## Experiencia de uso

- Jerarquía clara: marca, menú lateral y pantalla de Ejecución con configuración,
  acciones, progreso, indicadores y rendimiento por ruta. Las demás secciones
  se abren desde el menú lateral sin perder los datos de la simulación.
- Apariencia sobria inspirada en aplicaciones de Apple: fondo gris claro,
  superficies blancas, tipografía del sistema, espacios amplios, azul para la
  acción principal y estados expresados con texto además de color.
- Los seis parámetros se muestran con etiquetas comprensibles y los valores
  del JSON. El usuario puede cargar otro JSON; un error indica qué corregir.
- No hay ejecuciones superpuestas. Durante el cálculo se bloquean parámetros
  y botones de inicio. Cancelar y cerrar usan el mecanismo cooperativo.
- La interfaz permanece en el proceso principal, sondea con `after()` y
  actualiza widgets como máximo cada 100 ms. El monitor y el Gantt solo leen
  datos del coordinador; el Gantt se dibuja después de detener el cronómetro.
- Al iniciar otra simulación, los indicadores anteriores siguen visibles y se
  identifican como anteriores hasta que lleguen los nuevos. El cambio de estado
  no modifica la pestaña seleccionada ni su posición de desplazamiento.
- El monitor actualiza sus filas existentes solo cuando se consulta su pestaña.
  La vista previa del Gantt se dibuja cuando se abre esa pestaña; el PNG se
  guarda al finalizar la ejecución.
- El Gantt presenta una vista compacta en su sección y un botón para ampliar
  el gráfico con zoom y desplazamiento en una ventana independiente.
- Los títulos e iconos de cada sección y los nombres de parámetros e
  indicadores abren explicaciones breves al hacer clic. El icono de ajustes
  muestra una guía rápida. La ayuda no añade controles visibles a las tarjetas.
- La presentación usa tarjetas y botones redondeados, iconos de línea dibujados
  por la aplicación, menú azul oscuro y métricas en una cuadrícula de dos por
  dos. Los valores del formulario se muestran con espacios, porcentaje y
  minutos, pero se normalizan a los valores originales antes de ejecutar.
- Ejecución se desplaza verticalmente si la altura de la pantalla no permite
  mostrar todas las tarjetas a la vez. El contenido aprovecha el ancho disponible
  hasta 1040 píxeles lógicos; formulario y métricas reducen sus columnas cuando
  la ventana se estrecha. El menú muestra una sola vista en el área central.
- Los controles y los iconos se dibujan a la densidad de la pantalla con bordes
  suavizados. En Windows, la aplicación configura el DPI antes de crear la ventana.

## Datos y resultados

- Resultados: porcentajes, promedios, rutas, meta y metadatos. Con cero días
  se muestra «sin datos»; una ejecución cancelada o fallida no concluye la meta.
- Comparación: conserva el último resultado completo por modo y número de
  trabajadores para una misma configuración. Calcula días/s, S y E; una
  ejecución cancelada o fallida no entra en la comparación.
- Registro: una fila CSV por ejecución terminada. Solo las filas completadas
  aumentan el número de repetición. Si el CSV existente tiene un encabezado
  incompatible, se informa el error sin sobrescribirlo.
- Entorno: JSON con sistema, CPU, núcleos, RAM y versiones. Gantt: PNG y CSV
  de lotes con un nombre basado en `id_ejecucion`.

## Criterios de aceptación

1. Secuencial y multiproceso se pueden iniciar, observar, cancelar y cerrar
   desde Tk sin bloquear la ventana ni dejar procesos vivos.
2. El CSV contiene las columnas acordadas, valores del JSON y repeticiones
   correctas; no inventa tiempos ni resultados.
3. La comparación muestra igualdad exacta de acumuladores para ejecuciones
   equivalentes y calcula S y E correctamente.
4. El monitor muestra el proceso principal y cada trabajador con PID, estado,
   días, lotes y código de salida. El Gantt contiene arranque, lotes y cierre.
5. Los archivos de salida se generan fuera del intervalo medido. Los errores
   de entrada o de trabajadores se comunican con claridad.
6. La suite completa pasa en Python 3.14 y se revisa visualmente la ventana.
7. Cada sección queda realmente visible al seleccionarla y Ejecución vuelve a
   mostrarse después de visitar otra sección; los controles siguen accesibles
   al cambiar el tamaño de la ventana.
