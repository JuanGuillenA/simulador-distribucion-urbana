"""Ejecución multiproceso: el coordinador del proceso principal.

Implementa el protocolo de la sección 5 de las instrucciones con
``multiprocessing.get_context("spawn")``: ``Process`` explícitos, una cola de
tareas, una cola de resultados y un ``Event`` de cancelación, todos del mismo
contexto. No usa ``Pool``, ``concurrent.futures`` ni hilos como trabajadores.

Reglas clave:

- Se drena la cola de resultados **antes** de ``join()``, porque si no puede
  haber un interbloqueo con el hilo alimentador de la cola.
- El fin nunca se decide con ``Queue.empty()`` ni ``qsize()``, sino con los
  mensajes ``salida`` y el estado de los procesos.
- ``terminate()`` solo se usa como emergencia y queda registrado: si vence el
  plazo de ``cerrar()``, o si un trabajador murió de golpe y los demás no salen.
  Un proceso que muere así puede dejar tomado un candado de las colas o del
  evento, y entonces los otros ya no pueden terminar por su cuenta.
"""

from __future__ import annotations

import multiprocessing
from queue import Empty
import time
import traceback
from typing import TYPE_CHECKING, Any

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.constantes import (
    COLCHON_LOTES_POR_TRABAJADOR, COLCHON_MINIMO_LOTES, INTERVALO_SONDEO_MP_MS,
    MAX_LOTES_DESPACHO_POR_SONDEO, MAX_MENSAJES_POR_SONDEO, METODO_INICIO,
    TIMEOUT_CIERRE_S, TIMEOUT_JOIN_S,
)
from distribucion.ejecucion import Ejecucion, EstadoEjecucion, ModoEjecucion
from distribucion.lotes import Lote, generar_lotes
from distribucion.mensajes import (
    CENTINELA, TIPO_ERROR, TIPO_LISTO, TIPO_LOTE_FIN, TIPO_LOTE_INICIO, TIPO_SALIDA,
)
from distribucion.monitor import MonitorProcesos
from distribucion.resultados import AcumuladorResultados
from distribucion.trabajador import (
    FALLO_EXCEPCION, FALLO_SALIDA_ABRUPTA, trabajador_main,
)

if TYPE_CHECKING:
    from multiprocessing.context import BaseContext
    from multiprocessing.process import BaseProcess
    from multiprocessing.queues import Queue
    from multiprocessing.synchronize import Event


class EjecucionMultiproceso(Ejecucion):
    """Coordina ``parametros.trabajadores`` procesos que simulan lotes de días.

    - ``iniciar()``: ``t0 = perf_counter()`` antes de preparar lotes y crear
      procesos. Crea las colas, el evento y los ``ctx.Process(target=trabajador_main,
      args=(id, caso_dict, params_dict, cola_tareas, cola_resultados,
      evento_cancelar, fallo), name=f"Trabajador-{id}")`` (no daemon). Registra
      ``pid`` y ``t_creacion`` en el monitor.
    - ``sondear()``: despacho incremental → drenar resultados → verificar lotes
      → vigilar procesos → finalizar (ver los métodos privados).
    - Estado final: COMPLETADA solo si no hubo errores ni cancelación, todos los
      lotes llegaron exactamente una vez, ``acumulador.dias == N``,
      ``suma_ids == N(N-1)/2`` y todos los ``exitcode == 0``. CANCELADA si se
      pidió cancelar y no hubo errores. FALLIDA en cualquier otro caso.
    """

    modo = ModoEjecucion.MULTIPROCESO

    def __init__(
        self,
        caso: CasoDistribucion,
        parametros: ParametrosEjecucion,
        fallo: dict[str, Any] | None = None,
    ) -> None:
        """Prepara la ejecución (todavía sin procesos).

        Args:
            caso: caso validado; se envía a los trabajadores como ``caso.a_dict()``.
            parametros: requiere ``trabajadores >= 1``.
            fallo: inyección de fallos para pruebas (ver ``trabajador_main``).
                ``None`` en uso normal.

        Raises:
            ValueError: si ``parametros.trabajadores < 1``.
        """
        if parametros.trabajadores < 1:
            raise ValueError("el modo multiproceso requiere al menos un trabajador")
        super().__init__(caso, parametros)
        if fallo is not None and (
            fallo.get("modo") not in (FALLO_EXCEPCION, FALLO_SALIDA_ABRUPTA)
            or not isinstance(fallo.get("lote"), int)
            or isinstance(fallo.get("lote"), bool)
            or fallo["lote"] < 0
        ):
            raise ValueError("la configuración de fallo es inválida")
        self._fallo = fallo
        self._contexto: BaseContext | None = None
        self._cola_tareas: Queue[Any] | None = None
        self._cola_resultados: Queue[Any] | None = None
        self._evento_cancelar: Event | None = None
        self._procesos: list[BaseProcess] = []
        self._monitor: MonitorProcesos | None = None
        self._lotes: list[Lote] = []
        self._siguiente_lote = 0
        self._lotes_recibidos: set[int] = set()
        self._salidas: set[int] = set()
        self._errores_trabajadores: set[int] = set()
        self._muertos_observados: set[int] = set()
        self._centinelas_enviados = False
        self._cancelacion_pedida = False
        self._fallo_detectado = False
        self._cierre_realizado = False
        self._limite_salida: float | None = None  # plazo tras una muerte inesperada
        self._pids_terminados_a_la_fuerza: list[int] = []

    # ---- interfaz Ejecucion ------------------------------------------------

    def iniciar(self) -> None:
        """Crea el contexto spawn, las colas, el evento y los procesos (ver la clase)."""
        self._comenzar()
        try:
            self._lotes = generar_lotes(self.parametros.dias, self.parametros.tamano_lote)
            self._contexto = multiprocessing.get_context(METODO_INICIO)
            self._cola_tareas = self._contexto.Queue()
            self._cola_resultados = self._contexto.Queue()
            self._evento_cancelar = self._contexto.Event()
            assert self.t0 is not None
            self._monitor = MonitorProcesos(self.t0, self._pid_principal, self.trabajadores)
            caso_dict = self.caso.a_dict()
            params_dict = self.parametros.a_dict()
            for id_trab in range(self.trabajadores):
                proceso = self._contexto.Process(
                    target=trabajador_main,
                    args=(id_trab, caso_dict, params_dict, self._cola_tareas,
                          self._cola_resultados, self._evento_cancelar, self._fallo),
                    name=f"Trabajador-{id_trab}",
                )
                proceso.daemon = False
                t_creacion = time.perf_counter()
                proceso.start()
                self._procesos.append(proceso)
                assert proceso.pid is not None
                self._monitor.registrar_creacion(id_trab, proceso.pid, t_creacion)
                self._registrar(f"Trabajador {id_trab} iniciado; PID {proceso.pid}")
            self._registrar(f"Preparados {len(self._lotes)} lotes con spawn")
        except Exception as exc:
            self._registrar(traceback.format_exc().rstrip())
            self._detener_por_error(f"No se pudo iniciar el modo multiproceso: {exc}")
            if not self._procesos:
                self._finalizar()

    def sondear(self) -> bool:
        """Un ciclo del coordinador, sin bloquear la GUI (``INTERVALO_SONDEO_MP_MS``)."""
        if self.estado is EstadoEjecucion.PREPARADA:
            raise RuntimeError("inicie la ejecución antes de sondearla")
        if self.terminada:
            return False
        try:
            if self.estado is EstadoEjecucion.EN_CURSO:
                self._despachar()
            self._drenar_resultados()
            self._vigilar_procesos()
            if self._limite_salida is not None and time.perf_counter() >= self._limite_salida:
                self._terminar_de_emergencia()
            if all(not proceso.is_alive() for proceso in self._procesos):
                self._drenar_resultados()
                if all(
                    i in self._salidas or i in self._errores_trabajadores
                    for i in range(len(self._procesos))
                ):
                    self._finalizar()
        except Exception as exc:
            self._registrar(traceback.format_exc().rstrip())
            self._detener_por_error(f"Falló la coordinación multiproceso: {exc}")
        return not self.terminada

    def cancelar(self) -> None:
        """Deja de despachar, activa el evento y envía un centinela por trabajador.

        Después se sigue sondeando hasta que todos salgan. Se recuperan los
        lotes parciales (solo jornadas completas).
        """
        if self.estado is not EstadoEjecucion.EN_CURSO:
            return
        self._cancelacion_pedida = True
        self._estado = EstadoEjecucion.CANCELANDO
        self._registrar("Cancelación solicitada")
        self._activar_evento()
        self._enviar_centinelas()

    def cerrar(self, timeout: float = TIMEOUT_CIERRE_S) -> list[int]:
        """Cancela si está activa y sondea hasta que todos salgan o venza ``timeout``.

        Solo si alguno sigue vivo usa ``terminate()`` y ``join()`` como
        emergencia y lo registra.

        Returns:
            PID que siguen vivos. Debe quedar vacía.
        """
        if self.estado is EstadoEjecucion.PREPARADA:
            return []
        if self.estado is EstadoEjecucion.EN_CURSO:
            self.cancelar()
        limite = time.perf_counter() + max(0.0, timeout)
        while not self.terminada and time.perf_counter() < limite:
            self.sondear()
            if not self.terminada:
                time.sleep(0.01)
        if not self.terminada:
            self._detener_por_error("Venció el plazo de cierre de los trabajadores")
            self._drenar_resultados()
            self._terminar_de_emergencia()
            self._drenar_resultados()
            self._finalizar()
        return [p.pid for p in self._procesos if p.is_alive() and p.pid is not None]

    @property
    def intervalo_sondeo_ms(self) -> int:
        """``INTERVALO_SONDEO_MP_MS``."""
        return INTERVALO_SONDEO_MP_MS

    @property
    def trabajadores(self) -> int:
        """``parametros.trabajadores``."""
        return self.parametros.trabajadores

    # ---- consultas propias -------------------------------------------------

    @property
    def monitor(self) -> MonitorProcesos | None:
        """Monitor de procesos (``None`` antes de ``iniciar()``)."""
        return self._monitor

    @property
    def pids(self) -> list[int]:
        """PID de los trabajadores creados, en orden de id."""
        return [p.pid for p in self._procesos if p.pid is not None]

    @property
    def pids_terminados_a_la_fuerza(self) -> list[int]:
        """PID a los que se aplicó ``terminate()``. En uso normal es ``[]``.

        Las pruebas lo usan para comprobar que se canceló «sin terminate()».
        """
        return self._pids_terminados_a_la_fuerza.copy()

    def _activar_evento(self) -> None:
        """Activa el evento, salvo que un trabajador haya muerto de golpe.

        ``Event`` protege su estado con un candado que cada trabajador toma al
        consultarlo. Si uno muere con él tomado, ``set()`` bloquearía la GUI
        para siempre. En ese caso bastan los centinelas y el plazo de
        ``_limite_salida``. Los códigos 0 y 1 son salidas ordenadas de Python,
        que sí sueltan los candados.
        """
        if self._evento_cancelar is None or any(
            proceso.exitcode not in (None, 0, 1) for proceso in self._procesos
        ):
            return
        self._evento_cancelar.set()

    def _terminar_de_emergencia(self) -> None:
        """``terminate()`` y ``join()`` a los trabajadores que sigan vivos (queda registrado)."""
        for id_trab, proceso in enumerate(self._procesos):
            if proceso.is_alive():
                assert proceso.pid is not None
                self._pids_terminados_a_la_fuerza.append(proceso.pid)
                self._errores_trabajadores.add(id_trab)
                self._registrar(f"Cierre de emergencia: terminate() al PID {proceso.pid}")
                proceso.terminate()
        for proceso in self._procesos:
            proceso.join(TIMEOUT_JOIN_S)

    def _enviar_centinelas(self) -> None:
        """Envía exactamente un centinela por trabajador configurado."""
        if self._centinelas_enviados or self._cola_tareas is None:
            return
        for _ in range(self.trabajadores):
            self._cola_tareas.put_nowait(CENTINELA)
        self._centinelas_enviados = True

    # ---- pasos internos del sondeo (instrucciones, sección 5) --------------

    def _despachar(self) -> None:
        """Paso 1. Mantiene el colchón de lotes en ``cola_tareas``.

        El colchón es ``max(COLCHON_MINIMO_LOTES, COLCHON_LOTES_POR_TRABAJADOR × p)``
        y se envían como máximo ``MAX_LOTES_DESPACHO_POR_SONDEO`` lotes por llamada.
        Tras el último lote, envía un centinela por trabajador.
        """
        assert self._cola_tareas is not None
        objetivo = max(COLCHON_MINIMO_LOTES, COLCHON_LOTES_POR_TRABAJADOR * self.trabajadores)
        pendientes = self._siguiente_lote - len(self._lotes_recibidos)
        enviados = 0
        while (
            pendientes < objetivo
            and enviados < MAX_LOTES_DESPACHO_POR_SONDEO
            and self._siguiente_lote < len(self._lotes)
        ):
            lote = self._lotes[self._siguiente_lote]
            self._cola_tareas.put_nowait(lote.a_mensaje())
            self._siguiente_lote += 1
            pendientes += 1
            enviados += 1
        if self._monitor is not None:
            self._monitor.registrar_despacho(enviados)
        if self._siguiente_lote == len(self._lotes):
            self._enviar_centinelas()

    def _drenar_resultados(self) -> None:
        """Paso 2. Drena con ``get_nowait()``.

        Se detiene con ``queue.Empty`` o al llegar a ``MAX_MENSAJES_POR_SONDEO`` mensajes.
        """
        if self._cola_resultados is None:
            return
        for _ in range(MAX_MENSAJES_POR_SONDEO):
            try:
                mensaje = self._cola_resultados.get_nowait()
            except Empty:
                break
            self._procesar_mensaje(mensaje)

    def _procesar_mensaje(self, mensaje: dict[str, Any]) -> None:
        """Pasos 2 y 3. Actualiza el monitor y consolida los ``lote_fin``.

        Cada ``id_lote`` se acepta una sola vez; un duplicado es error.
        """
        if not isinstance(mensaje, dict):
            self._detener_por_error(f"Mensaje de trabajador inválido: {mensaje!r}")
            return
        tipo = mensaje.get("tipo")
        id_trab = mensaje.get("trabajador")
        if not isinstance(id_trab, int) or not 0 <= id_trab < len(self._procesos):
            self._detener_por_error(f"Mensaje con trabajador inválido: {mensaje!r}")
            return
        if tipo == TIPO_LOTE_FIN:
            id_lote = mensaje.get("id_lote")
            if not isinstance(id_lote, int) or not 0 <= id_lote < len(self._lotes):
                self._detener_por_error(f"ID de lote inválido: {id_lote!r}")
                return
            if id_lote in self._lotes_recibidos:
                self._detener_por_error(f"Lote duplicado: {id_lote}")
                return
            lote = self._lotes[id_lote]
            parcial = AcumuladorResultados.desde_dict(mensaje["acumulador"])
            fin_real = mensaje["fin_real"]
            dias = mensaje["dias"]
            es_parcial = mensaje["parcial"]
            suma_esperada = (lote.inicio + fin_real - 1) * dias // 2
            if (
                mensaje["inicio"] != lote.inicio or not lote.inicio <= fin_real <= lote.fin
                or dias != fin_real - lote.inicio or parcial.dias != dias
                or parcial.suma_ids != suma_esperada
                or es_parcial != (fin_real < lote.fin)
                or (es_parcial and not self._evento_cancelar.is_set())
            ):
                self._detener_por_error(f"Resultado inválido para el lote {id_lote}")
                return
            self._lotes_recibidos.add(id_lote)
            self._acumulador.combinar(parcial)
            self._registrar(
                f"Lote {id_lote} recibido del trabajador {id_trab} "
                f"(PID {mensaje['pid']}): {dias} días"
            )
        elif tipo == TIPO_ERROR:
            self._errores_trabajadores.add(id_trab)
            if mensaje.get("traceback"):
                self._registrar(mensaje["traceback"].rstrip())
            self._detener_por_error(
                f"Trabajador {id_trab} (PID {mensaje.get('pid')}) falló: "
                f"{mensaje.get('mensaje', 'error desconocido')}"
            )
        elif tipo == TIPO_SALIDA:
            self._salidas.add(id_trab)
            self._registrar(
                f"Trabajador {id_trab} (PID {mensaje.get('pid')}) salió: "
                f"{mensaje.get('motivo')}"
            )
        elif tipo not in (TIPO_LISTO, TIPO_LOTE_INICIO):
            self._detener_por_error(f"Tipo de mensaje desconocido: {tipo!r}")
            return
        if self._monitor is not None:
            self._monitor.procesar_mensaje(mensaje)

    def _vigilar_procesos(self) -> None:
        """Paso 4. Detecta salidas inesperadas.

        Si un proceso ya no está vivo y no llegó su ``salida`` ni su ``error``,
        aun después de volver a drenar la cola, se registra el error, p. ej.
        «El trabajador 2 (PID 4567) terminó inesperadamente con código 3».
        Desde ahí los demás tienen ``TIMEOUT_CIERRE_S`` para salir solos.
        """
        for id_trab, proceso in enumerate(self._procesos):
            if proceso.is_alive() or proceso.exitcode is None:
                continue
            if id_trab in self._salidas or id_trab in self._errores_trabajadores:
                self._muertos_observados.discard(id_trab)
                continue
            if id_trab not in self._muertos_observados:
                self._muertos_observados.add(id_trab)
                continue
            self._errores_trabajadores.add(id_trab)
            if self._limite_salida is None:
                self._limite_salida = time.perf_counter() + TIMEOUT_CIERRE_S
            self._detener_por_error(
                f"El trabajador {id_trab} (PID {proceso.pid}) terminó "
                f"inesperadamente con código {proceso.exitcode}"
            )

    def _detener_por_error(self, motivo: str) -> None:
        """Paso 5. Deja de despachar, activa el evento, envía centinelas y sigue drenando."""
        if motivo not in self._errores:
            self._errores.append(motivo)
            self._registrar(motivo)
        self._fallo_detectado = True
        self._estado = EstadoEjecucion.CANCELANDO
        self._activar_evento()
        self._enviar_centinelas()

    def _finalizar(self) -> None:
        """Paso 6. Cierre ordenado y estado final.

        Hace ``join(timeout)`` de cada proceso, drena lo que quede en
        ``cola_tareas`` y llama a ``close()`` y ``join_thread()`` en ambas
        colas. Registra los ``exitcode`` y **recién entonces** toma ``t_fin``.
        Luego decide el estado final.
        """
        if self._cierre_realizado:
            return
        self._cierre_realizado = True
        for id_trab, proceso in enumerate(self._procesos):
            proceso.join(TIMEOUT_JOIN_S)
            if self._monitor is not None:
                self._monitor.registrar_exitcode(id_trab, proceso.exitcode)
            self._registrar(
                f"Trabajador {id_trab} (PID {proceso.pid}) terminó con "
                f"código {proceso.exitcode}"
            )
            if proceso.exitcode != 0:
                self._fallo_detectado = True
                mensaje = f"Trabajador {id_trab} terminó con código {proceso.exitcode}"
                if mensaje not in self._errores:
                    self._errores.append(mensaje)
        if self._cola_tareas is not None:
            while True:
                try:
                    self._cola_tareas.get_nowait()
                except Empty:
                    break
            self._cola_tareas.close()
            self._cola_tareas.join_thread()
        if self._cola_resultados is not None:
            self._cola_resultados.close()
            self._cola_resultados.join_thread()
        if not self._fallo_detectado and not self._cancelacion_pedida:
            dias = self.parametros.dias
            suma_esperada = dias * (dias - 1) // 2
            if (
                len(self._lotes_recibidos) != len(self._lotes)
                or self.dias_completados != dias
                or self._acumulador.suma_ids != suma_esperada
            ):
                self._fallo_detectado = True
                self._errores.append(
                    "La ejecución multiproceso terminó con lotes o jornadas faltantes"
                )
        estado = (
            EstadoEjecucion.FALLIDA if self._fallo_detectado else
            EstadoEjecucion.CANCELADA if self._cancelacion_pedida else
            EstadoEjecucion.COMPLETADA
        )
        super()._finalizar(estado)
        if self._monitor is not None and self.t_fin is not None:
            self._monitor.registrar_fin(self.t_fin)
