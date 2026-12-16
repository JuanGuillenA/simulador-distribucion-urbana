"""Ejecución secuencial: la referencia de corrección y de rendimiento.

No crea procesos. Para que la GUI no se congele, cada ``sondear()`` calcula
días durante un presupuesto corto (``PRESUPUESTO_PASO_SECUENCIAL_MS``) y
devuelve el control; la GUI lo vuelve a llamar con
``after(INTERVALO_SONDEO_SECUENCIAL_MS)``.
"""

from __future__ import annotations

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.constantes import TIMEOUT_CIERRE_S
from distribucion.ejecucion import Ejecucion, ModoEjecucion


class EjecucionSecuencial(Ejecucion):
    """Ejecuta los N días en el proceso principal, consolidando por lotes.

    Recorre los mismos lotes que el modo multiproceso (``generar_lotes``), con
    un ``AcumuladorResultados`` por lote que se combina en el global al cerrar
    cada lote. Así la preparación, el cálculo y la consolidación son
    equivalentes a las del modo paralelo, y el tiempo medido es comparable.

    - ``iniciar()``: ``t0 = perf_counter()``; luego crea los lotes y el
      ``SimuladorJornada``.
    - ``sondear()``: simula días hasta agotar el presupuesto, revisando el
      reloj cada ``DIAS_ENTRE_LECTURAS_RELOJ`` días. Al acabar el último lote
      verifica ``dias == N`` y ``suma_ids == N(N-1)/2``, toma ``t_fin`` y queda
      COMPLETADA (o FALLIDA si la verificación no cuadra).
    - ``cancelar()``: en el siguiente ``sondear()`` combina el lote en curso
      (solo días completos), toma ``t_fin`` y queda CANCELADA.
    """

    modo = ModoEjecucion.SECUENCIAL

    def __init__(self, caso: CasoDistribucion, parametros: ParametrosEjecucion) -> None:
        """Prepara la ejecución. ``parametros.trabajadores`` se ignora (no aplica)."""
        raise NotImplementedError("Fase 2")

    def iniciar(self) -> None:
        """Inicia el cronómetro y prepara lotes y simulador (ver ``Ejecucion.iniciar``)."""
        raise NotImplementedError("Fase 2")

    def sondear(self) -> bool:
        """Calcula días durante un presupuesto corto (ver ``Ejecucion.sondear``)."""
        raise NotImplementedError("Fase 2")

    def cancelar(self) -> None:
        """Marca la cancelación; se aplica en el siguiente ``sondear()``."""
        raise NotImplementedError("Fase 2")

    def cerrar(self, timeout: float = TIMEOUT_CIERRE_S) -> list[int]:
        """Cancela si está en curso. Sin procesos, siempre devuelve ``[]``."""
        raise NotImplementedError("Fase 2")

    @property
    def intervalo_sondeo_ms(self) -> int:
        """``INTERVALO_SONDEO_SECUENCIAL_MS``."""
        raise NotImplementedError("Fase 2")

    @property
    def trabajadores(self) -> int:
        """Siempre 0 (no aplica)."""
        raise NotImplementedError("Fase 2")
