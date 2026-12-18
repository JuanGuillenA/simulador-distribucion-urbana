"""Ejecución secuencial: la referencia de corrección y de rendimiento.

No crea procesos. Para que la GUI no se congele, cada ``sondear()`` calcula
días durante un presupuesto corto (``PRESUPUESTO_PASO_SECUENCIAL_MS``) y
devuelve el control; la GUI lo vuelve a llamar con
``after(INTERVALO_SONDEO_SECUENCIAL_MS)``.
"""

from __future__ import annotations

import time
import traceback

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.constantes import (
    DIAS_ENTRE_LECTURAS_RELOJ,
    INTERVALO_SONDEO_SECUENCIAL_MS,
    PRESUPUESTO_PASO_SECUENCIAL_MS,
    TIMEOUT_CIERRE_S,
)
from distribucion.ejecucion import Ejecucion, EstadoEjecucion, ModoEjecucion
from distribucion.lotes import Lote, generar_lotes
from distribucion.modelo import SimuladorJornada
from distribucion.resultados import AcumuladorResultados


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
        super().__init__(caso, parametros)
        self._lotes: list[Lote] = []
        self._indice_lote = 0
        self._proximo_dia = 0
        self._parcial: AcumuladorResultados | None = None
        self._simulador: SimuladorJornada | None = None

    def iniciar(self) -> None:
        """Inicia el cronómetro y prepara lotes y simulador (ver ``Ejecucion.iniciar``)."""
        self._comenzar()
        try:
            self._lotes = generar_lotes(self.parametros.dias, self.parametros.tamano_lote)
            self._simulador = SimuladorJornada(self.caso, self.parametros)
            self._registrar(f"Preparados {len(self._lotes)} lotes")
        except Exception as exc:
            self._errores.append(f"No se pudo preparar la ejecución: {exc}")
            self._registrar(traceback.format_exc().rstrip())
            self._finalizar(EstadoEjecucion.FALLIDA)

    def _consolidar_parcial(self) -> None:
        """Combina los días completos del lote en curso, si existen."""
        if self._parcial is not None:
            self._acumulador.combinar(self._parcial)
            self._parcial = None

    def _verificar_y_finalizar(self) -> None:
        """Exige el número y la suma de identificadores esperados."""
        dias = self.parametros.dias
        suma_esperada = dias * (dias - 1) // 2
        if self.dias_completados != dias or self._acumulador.suma_ids != suma_esperada:
            mensaje = (
                "La ejecución secuencial no completó exactamente los días esperados: "
                f"días {self.dias_completados}/{dias}, "
                f"suma de identificadores {self._acumulador.suma_ids}/{suma_esperada}"
            )
            self._errores.append(mensaje)
            self._registrar(mensaje)
            self._finalizar(EstadoEjecucion.FALLIDA)
            return
        self._finalizar(EstadoEjecucion.COMPLETADA)

    def sondear(self) -> bool:
        """Calcula días durante un presupuesto corto (ver ``Ejecucion.sondear``)."""
        if self.estado is EstadoEjecucion.PREPARADA:
            raise RuntimeError("inicie la ejecución antes de sondearla")
        if self.terminada:
            return False
        if self.estado is EstadoEjecucion.CANCELANDO:
            self._consolidar_parcial()
            self._finalizar(EstadoEjecucion.CANCELADA)
            return False

        inicio_paso = time.perf_counter()
        dias_desde_revision = 0
        try:
            assert self._simulador is not None
            while self._indice_lote < len(self._lotes):
                lote = self._lotes[self._indice_lote]
                if self._parcial is None:
                    self._parcial = AcumuladorResultados.nuevo(self.caso.ids_vehiculos)
                    self._proximo_dia = lote.inicio
                self._parcial.agregar(self._simulador.simular(self._proximo_dia))
                self._proximo_dia += 1
                dias_desde_revision += 1
                if self._proximo_dia == lote.fin:
                    self._consolidar_parcial()
                    self._indice_lote += 1
                if self._indice_lote == len(self._lotes):
                    self._verificar_y_finalizar()
                    return False
                if dias_desde_revision >= DIAS_ENTRE_LECTURAS_RELOJ:
                    dias_desde_revision = 0
                    transcurrido_ms = (time.perf_counter() - inicio_paso) * 1000
                    if transcurrido_ms >= PRESUPUESTO_PASO_SECUENCIAL_MS:
                        return True
        except Exception as exc:
            self._consolidar_parcial()
            self._errores.append(f"Falló la ejecución secuencial: {exc}")
            self._registrar(traceback.format_exc().rstrip())
            self._finalizar(EstadoEjecucion.FALLIDA)
            return False
        self._verificar_y_finalizar()
        return False

    def cancelar(self) -> None:
        """Marca la cancelación; se aplica en el siguiente ``sondear()``."""
        if self.estado is EstadoEjecucion.EN_CURSO:
            self._estado = EstadoEjecucion.CANCELANDO
            self._registrar("Cancelación solicitada")

    def cerrar(self, timeout: float = TIMEOUT_CIERRE_S) -> list[int]:
        """Cancela si está en curso. Sin procesos, siempre devuelve ``[]``."""
        if self.estado is EstadoEjecucion.EN_CURSO:
            self.cancelar()
        if self.estado is EstadoEjecucion.CANCELANDO:
            self.sondear()
        return []

    @property
    def intervalo_sondeo_ms(self) -> int:
        """``INTERVALO_SONDEO_SECUENCIAL_MS``."""
        return INTERVALO_SONDEO_SECUENCIAL_MS

    @property
    def trabajadores(self) -> int:
        """Siempre 0 (no aplica)."""
        return 0
