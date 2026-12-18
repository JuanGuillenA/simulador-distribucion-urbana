"""Ventana principal de la aplicación (instrucciones, sección 6).

Solo el proceso principal toca widgets y nada de la GUI viaja a los procesos.
La ventana sondea la ``Ejecucion`` activa con ``after()`` y refresca los widgets
como máximo cada ``INTERVALO_REFRESCO_UI_MS``.
"""

from __future__ import annotations

import os
import tkinter as tk
from pathlib import Path
import time
from tkinter import filedialog, messagebox, ttk
from typing import Iterator

from distribucion.configuracion import CasoDistribucion, ErrorConfiguracion, ParametrosEjecucion
from distribucion.constantes import (
    DIR_GANTT, DIR_LOTES, INTERVALO_REFRESCO_UI_MS, PAUSA_ENTRE_PASOS_MS,
    RUTA_CASO_POR_DEFECTO, RUTA_ENTORNO_JSON, RUTA_EXPERIMENTOS_CSV, VARIABLE_ENTORNO_FALLO,
)
from distribucion.ejecucion import Ejecucion, EstadoEjecucion, ModoEjecucion
from distribucion.experimentos import ComparacionModos, InfoEntorno, RegistroExperimentos
from distribucion.gui.ayuda import mostrar_ayuda
from distribucion.gui.componentes import Icono, TarjetaRedondeada
from distribucion.gui.estilo import FUENTE_SISTEMA, NAVY, aplicar_estilo, px
from distribucion.gui.panel_gantt import (
    PanelGantt, crear_figura_gantt, guardar_figura, precargar_matplotlib,
)
from distribucion.gui.panel_monitor import PanelMonitor
from distribucion.gui.navegacion import BarraLateral, VistaDesplazable
from distribucion.gui.paneles import (
    PanelComparacion, PanelControles, PanelParametros, PanelProgreso,
    PanelRegistro, PanelResultados,
)
from distribucion.multiproceso import EjecucionMultiproceso
from distribucion.secuencial import EjecucionSecuencial
from distribucion.trabajador import fallo_desde_entorno


class AplicacionDistribucion(tk.Tk):
    """Ventana principal.

    La pantalla de ejecución reúne configuración, seguimiento y resultados. Una barra lateral
    abre Procesos, Gantt, Comparación, Registro y Entorno.

    Responsabilidades: validar el JSON y los parámetros antes de iniciar, crear
    la ``Ejecucion`` del modo elegido, sondearla sin bloquear el bucle de Tk,
    mostrar los resultados, guardar la fila del CSV, el Gantt y el CSV de
    lotes, y cerrar ordenadamente.

    Si la variable de entorno ``P04_FALLO`` está definida, se pasa a
    ``EjecucionMultiproceso`` el fallo de ``trabajador.fallo_desde_entorno``.
    Sin esa variable no existe ningún fallo inyectado.
    """

    def __init__(self, ruta_json: Path = RUTA_CASO_POR_DEFECTO) -> None:
        """Construye la ventana y carga el JSON inicial.

        Si el JSON falla, avisa con ``messagebox`` y deja los botones de
        ejecutar deshabilitados hasta cargar uno válido.
        """
        super().__init__()
        aplicar_estilo(self)
        self.title("UrbanFlow · Simulador de distribución urbana")
        ancho = min(px(self, 714), round(self.winfo_screenwidth() * 0.95))
        alto = min(px(self, 820), round(self.winfo_screenheight() * 0.89))
        self.geometry(f"{ancho}x{alto}")
        self.minsize(min(ancho, px(self, 580)), min(alto, px(self, 505)))
        self._ruta_json = Path(ruta_json)
        self._caso: CasoDistribucion | None = None
        self._ejecucion: Ejecucion | None = None
        self._comparacion = ComparacionModos()
        self._registro_experimentos: RegistroExperimentos | None = None
        self._ultimo_refresco = 0.0
        self._temporizador: str | None = None
        self._resumen_guardado = False
        self._guardado: Iterator[None] | None = None  # pasos de guardado pendientes
        self._precarga = precargar_matplotlib()
        self._temporizador_precarga: str | None = None
        self._cerrando = False

        cabecera = ttk.Frame(self, style="Topbar.TFrame", padding=(px(self, 11), px(self, 11)))
        cabecera.pack(fill="x")
        Icono(
            cabecera, "logo", "#5DA9FF", fondo=NAVY, tamano=23
        ).pack(side="left", padx=(0, 8))
        marca = ttk.Frame(cabecera, style="Topbar.TFrame")
        marca.pack(side="left")
        tk.Label(
            marca, text="UrbanFlow", bg=NAVY, fg="white",
            font=(FUENTE_SISTEMA, 11, "bold"),
        ).pack(anchor="w")
        tk.Label(
            marca, text="Simulador de distribución urbana", bg=NAVY,
            fg="#A8B9D0", font=(FUENTE_SISTEMA, 8),
        ).pack(anchor="w")
        ajustes = Icono(
            cabecera, "ajustes", "#CBD8EA", fondo=NAVY, tamano=16
        )
        ajustes.configure(cursor="hand2")
        ajustes.bind("<Button-1>", lambda _evento: self._mostrar_guia())
        ajustes.pack(side="right", padx=(0, 4))
        cuerpo = ttk.Frame(self, style="App.TFrame")
        cuerpo.pack(fill="both", expand=True)
        self.barra_lateral = BarraLateral(cuerpo, self.mostrar_vista, self.mostrar_entorno)
        self.barra_lateral.pack(side="left", fill="y")
        area = ttk.Frame(cuerpo, style="App.TFrame")
        area.pack(side="left", fill="both", expand=True)
        area.grid_rowconfigure(0, weight=1)
        area.grid_columnconfigure(0, weight=1)
        self.vista_resumen = VistaDesplazable(area)
        contenido = self.vista_resumen.contenido
        ttk.Label(contenido, text="Ejecución de la simulación", style="Title.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            contenido, text="Configura, ejecuta y analiza tus escenarios.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(px(self, 9), px(self, 10)))
        tarjeta_configuracion = TarjetaRedondeada(contenido)
        tarjeta_configuracion.pack(fill="x", pady=(0, px(self, 11)))
        interior_configuracion = ttk.Frame(
            tarjeta_configuracion.interior, style="Card.TFrame", padding=(5, 4)
        )
        interior_configuracion.pack(fill="both", expand=True)
        self.panel_parametros = PanelParametros(interior_configuracion, self._elegir_json)
        self.panel_parametros.pack(fill="x")
        self.panel_controles = PanelControles(
            interior_configuracion,
            lambda: self.iniciar_ejecucion(ModoEjecucion.SECUENCIAL),
            lambda: self.iniciar_ejecucion(ModoEjecucion.MULTIPROCESO),
            self.cancelar_ejecucion,
        )
        self.panel_controles.pack(fill="x", pady=(8, 0))
        tarjeta_progreso = TarjetaRedondeada(contenido)
        tarjeta_progreso.pack(fill="x", pady=(0, px(self, 11)))
        self.panel_progreso = PanelProgreso(tarjeta_progreso.interior)
        self.panel_progreso.pack(fill="x")
        self.panel_resultados = PanelResultados(contenido)
        self.panel_resultados.pack(fill="x")
        self.vista_resumen._lienzo.bind("<Configure>", self._ajustar_paneles, add="+")
        tarjetas_detalle: dict[str, TarjetaRedondeada] = {}
        for clave in ("procesos", "gantt", "comparacion", "registro"):
            tarjetas_detalle[clave] = TarjetaRedondeada(area, expandir=True)
        self.panel_monitor = PanelMonitor(tarjetas_detalle["procesos"].interior)
        self.panel_gantt = PanelGantt(tarjetas_detalle["gantt"].interior)
        self.panel_comparacion = PanelComparacion(
            tarjetas_detalle["comparacion"].interior
        )
        self.panel_registro = PanelRegistro(tarjetas_detalle["registro"].interior)
        for panel in (
            self.panel_monitor, self.panel_gantt,
            self.panel_comparacion, self.panel_registro,
        ):
            panel.pack(fill="both", expand=True)
        self._vistas: dict[str, tk.Widget] = {
            "resumen": self.vista_resumen,
            **tarjetas_detalle,
        }
        self._vista_actual: str | None = None
        self.mostrar_vista("resumen")
        self.protocol("WM_DELETE_WINDOW", self._al_cerrar_ventana)
        if self.tk.call("tk", "windowingsystem") == "aqua":
            # En macOS, ⌘Q y «Salir» no pasan por WM_DELETE_WINDOW: sin esto,
            # Tk termina el proceso y deja huérfanos a los trabajadores.
            self.createcommand("::tk::mac::Quit", self._al_cerrar_ventana)
        self.cargar_json(self._ruta_json)
        self._temporizador_precarga = self.after(PAUSA_ENTRE_PASOS_MS, self._avanzar_precarga)

    @property
    def _ocupada(self) -> bool:
        """``True`` desde que empieza una ejecución hasta que se guardan sus resultados."""
        return self._ejecucion is not None and not self._resumen_guardado

    def _avanzar_precarga(self) -> None:
        """Importa matplotlib por partes mientras la ventana está libre.

        Se detiene si empieza una ejecución, para no alterar la medición; lo que
        falte se importa al guardar el Gantt.
        """
        self._temporizador_precarga = None
        if self._ocupada or self._cerrando:
            return
        for _ in self._precarga:
            self._temporizador_precarga = self.after(
                PAUSA_ENTRE_PASOS_MS, self._avanzar_precarga
            )
            return

    def mostrar_vista(self, clave: str) -> None:
        """Abre una sección desde la barra lateral."""
        if clave == self._vista_actual:
            return
        vista = self._vistas[clave]
        if self._vista_actual is not None:
            self._vistas[self._vista_actual].grid_remove()
        margen = 0 if clave == "resumen" else px(self, 11)
        if clave == "resumen":
            # El lienzo solicita 1×1 al volver de otra sección; en Tk/Windows
            # puede quedar en grid sin recibir MapNotify. Darle el tamaño real
            # del área antes de mostrarlo evita la pantalla vacía.
            vista.configure(
                width=max(2, vista.master.winfo_width()),
                height=max(2, vista.master.winfo_height()),
            )
        vista.grid(row=0, column=0, sticky="nsew", padx=margen, pady=margen)
        self._vista_actual = clave
        self.vista_resumen.activar(clave == "resumen")
        self.barra_lateral.seleccionar(clave)
        if clave == "gantt":
            self.panel_gantt.activar()
        elif clave == "procesos" and isinstance(self._ejecucion, EjecucionMultiproceso):
            if self._ejecucion.monitor is not None:
                self.panel_monitor.actualizar(self._ejecucion.monitor, time.perf_counter())

    def _ajustar_paneles(self, evento: tk.Event) -> None:
        ancho = min(max(1, evento.width - 2 * px(self, 23)), px(self, 1018))
        self.panel_parametros.ajustar_columnas(ancho)
        self.panel_controles.ajustar_columnas(ancho)
        self.panel_resultados.ajustar_columnas(ancho)

    def _mostrar_guia(self) -> None:
        mostrar_ayuda(
            self, "Cómo usar UrbanFlow",
            "1. Revisa los valores y el archivo JSON. 2. Ejecuta el modo secuencial. "
            "3. Ejecuta multiproceso con los mismos valores. "
            "4. Abre Comparación para ver tiempos y comprobar que los resultados coinciden. "
            "Puedes hacer clic en el nombre de un campo, indicador o ruta para ver más detalles.",
        )

    def _elegir_json(self) -> None:
        ruta = filedialog.askopenfilename(
            parent=self, title="Cargar caso de distribución",
            filetypes=[("Archivos JSON", "*.json"), ("Todos los archivos", "*.*")],
        )
        if ruta:
            self.cargar_json(Path(ruta))

    def cargar_json(self, ruta: Path) -> bool:
        """Carga y valida un caso y rellena los parámetros con sus valores por defecto.

        Returns:
            ``True`` si el caso es válido. Si no, avisa indicando el campo.
        """
        if self._ocupada:
            return False
        self._caso = None
        self._registro_experimentos = None
        self._ruta_json = Path(ruta)
        try:
            caso = CasoDistribucion.desde_archivo(ruta)
        except ErrorConfiguracion as exc:
            self.panel_parametros.mostrar_ruta_json(f"Archivo no válido: {Path(ruta).name}")
            self.panel_controles.habilitar_ejecucion(False)
            self.barra_lateral.mostrar_estado("Revisa el archivo")
            messagebox.showerror("No se pudo cargar el JSON", str(exc), parent=self)
            return False
        self._caso = caso
        self.panel_parametros.establecer_valores(caso.parametros_por_defecto())
        self.panel_parametros.mostrar_ruta_json(Path(ruta).name)
        self.panel_controles.habilitar_ejecucion(True)
        self.barra_lateral.mostrar_estado("Sistema listo")
        self._registro_experimentos = RegistroExperimentos(
            RUTA_EXPERIMENTOS_CSV, caso.ids_vehiculos
        )
        self._comparacion.limpiar()
        self.panel_comparacion.mostrar([])
        return True

    def iniciar_ejecucion(self, modo: ModoEjecucion) -> None:
        """Valida los parámetros, crea la ejecución y empieza a sondearla.

        Deshabilita los campos y los botones de ejecutar y habilita Cancelar.
        No permite ejecuciones superpuestas.
        """
        if self._caso is None or self._ocupada:
            return
        textos = self.panel_parametros.leer_textos()
        try:
            parametros = ParametrosEjecucion.desde_textos(
                dias=textos["dias"], semilla=textos["semilla"],
                trabajadores=(None if modo is ModoEjecucion.SECUENCIAL
                              else textos["trabajadores"]),
                tamano_lote=textos["tamano_lote"],
                probabilidad=textos["probabilidad"], demora=textos["demora"],
            )
            fallo = (
                fallo_desde_entorno(os.environ.get(VARIABLE_ENTORNO_FALLO))
                if modo is ModoEjecucion.MULTIPROCESO else None
            )
        except (ErrorConfiguracion, ValueError) as exc:
            messagebox.showerror("Revisa los parámetros", str(exc), parent=self)
            return
        self._ejecucion = (
            EjecucionSecuencial(self._caso, parametros)
            if modo is ModoEjecucion.SECUENCIAL
            else EjecucionMultiproceso(self._caso, parametros, fallo)
        )
        self._resumen_guardado = False
        self._ultimo_refresco = 0.0
        self.panel_parametros.mostrar_modo(modo is ModoEjecucion.SECUENCIAL)
        self.panel_parametros.habilitar(False)
        self.panel_controles.establecer_en_curso(True)
        self.barra_lateral.mostrar_estado("Simulación en curso")
        self.panel_resultados.marcar_anterior()
        self.panel_monitor.limpiar()
        if modo is ModoEjecucion.MULTIPROCESO:
            self.panel_gantt.marcar_anterior()
        self.panel_registro.limpiar()
        self.panel_progreso.actualizar(
            0, parametros.dias, "en_curso", modo.value,
            str(parametros.trabajadores) if modo is ModoEjecucion.MULTIPROCESO else "no aplica",
            0.0,
        )
        if modo is ModoEjecucion.SECUENCIAL:
            self.panel_monitor.mostrar_no_aplica(os.getpid())
            self.panel_gantt.mostrar_no_aplica(os.getpid())
        self._ejecucion.iniciar()
        self._temporizador = self.after(0, self._sondear)

    def cancelar_ejecucion(self) -> None:
        """Botón «Cancelar»: pide la cancelación cooperativa y sigue sondeando."""
        if self._ejecucion is not None and not self._ejecucion.terminada:
            self._ejecucion.cancelar()
            self.panel_controles.deshabilitar_cancelar()

    def mostrar_entorno(self) -> None:
        """Diálogo «Entorno» con los datos de ``InfoEntorno`` (y guarda ``entorno.json``)."""
        try:
            entorno = InfoEntorno.recolectar()
            entorno.guardar_json(RUTA_ENTORNO_JSON)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Entorno", str(exc), parent=self)
            return
        messagebox.showinfo(
            "Entorno de ejecución",
            f"{entorno.sistema_operativo} {entorno.version_so}\n"
            f"CPU: {entorno.modelo_cpu}\n"
            f"Núcleos: {entorno.nucleos_fisicos} físicos / "
            f"{entorno.nucleos_logicos} lógicos\n"
            f"RAM: {entorno.ram_gb} GB\n"
            f"Python {entorno.python} · Tk {entorno.tk} · "
            f"matplotlib {entorno.matplotlib}\n"
            f"Inicio de procesos: {entorno.metodo_inicio}\n\n"
            f"Guardado en {RUTA_ENTORNO_JSON}",
            parent=self,
        )

    def _actualizar_visual(self, forzar: bool = False) -> None:
        ejecucion = self._ejecucion
        if ejecucion is None:
            return
        ahora = time.perf_counter()
        if not forzar and (ahora - self._ultimo_refresco) * 1000 < INTERVALO_REFRESCO_UI_MS:
            return
        self._ultimo_refresco = ahora
        self.panel_progreso.actualizar(
            ejecucion.dias_completados, ejecucion.parametros.dias,
            ejecucion.estado.value, ejecucion.modo.value,
            str(ejecucion.trabajadores) if ejecucion.trabajadores else "no aplica",
            ejecucion.segundos,
        )
        self.barra_lateral.mostrar_estado(ejecucion.estado.value.capitalize())
        self.panel_registro.agregar(ejecucion.extraer_registro())
        if (self._vista_actual == "procesos"
                and isinstance(ejecucion, EjecucionMultiproceso)
                and ejecucion.monitor is not None):
            self.panel_monitor.actualizar(ejecucion.monitor, ahora)

    def _sondear(self) -> None:
        """Ciclo ``after()``: llama a ``sondear()`` y refresca widgets como mucho cada 100 ms."""
        self._temporizador = None
        if self._ejecucion is None or self._cerrando:
            return
        continuar = self._ejecucion.sondear()
        self._actualizar_visual(forzar=not continuar)
        if continuar:
            self._temporizador = self.after(
                self._ejecucion.intervalo_sondeo_ms, self._sondear
            )
        else:
            self._al_terminar()

    def _al_terminar(self) -> None:
        """Muestra los resultados y empieza a guardarlos.

        El guardado (CSV, entorno y Gantt) se hace por pasos con ``after()``, ya
        detenido el cronómetro. Los controles se habilitan al final: antes
        parecían disponibles mientras la ventana todavía no podía responder.
        Al cerrar la ventana, los pasos que falten se completan de una vez.
        """
        ejecucion = self._ejecucion
        if ejecucion is None or not ejecucion.terminada or self._resumen_guardado:
            return
        if self._guardado is None:
            self._guardado = self._guardar_resultados(ejecucion)
        if self._cerrando:
            for _ in self._guardado:
                pass
        else:
            self._avanzar_guardado()

    def _avanzar_guardado(self) -> None:
        """Ejecuta un paso del guardado y devuelve el control a Tk."""
        self._temporizador = None
        if self._guardado is None:
            return
        for _ in self._guardado:
            self._temporizador = self.after(PAUSA_ENTRE_PASOS_MS, self._avanzar_guardado)
            return

    def _guardar_resultados(self, ejecucion: Ejecucion) -> Iterator[None]:
        """Pasos de ``_al_terminar``; cada ``yield`` deja que la ventana atienda al usuario."""
        self.panel_controles.deshabilitar_cancelar()
        self._actualizar_visual(forzar=True)
        resumen = ejecucion.resumen()
        assert self._caso is not None
        self.panel_resultados.mostrar(resumen, self._caso)
        self._comparacion.registrar(resumen)
        self.panel_comparacion.mostrar(self._comparacion.filas())
        self.barra_lateral.mostrar_estado("Guardando resultados…")
        yield
        errores_exportacion: list[str] = []
        try:
            entorno = InfoEntorno.recolectar()
            entorno.guardar_json(RUTA_ENTORNO_JSON)
            assert self._registro_experimentos is not None
            self._registro_experimentos.registrar(resumen, entorno)
        except (OSError, ValueError) as exc:
            errores_exportacion.append(f"No se pudo guardar el CSV o el entorno: {exc}")
        yield
        if isinstance(ejecucion, EjecucionMultiproceso) and ejecucion.monitor is not None:
            yield from self._precarga
            try:
                monitor = ejecucion.monitor
                monitor.exportar_lotes_csv(DIR_LOTES / f"{resumen.id_ejecucion}.csv")
                figura = crear_figura_gantt(monitor, "Ejecución multiproceso")
                yield
                guardar_figura(figura, DIR_GANTT / f"{resumen.id_ejecucion}.png")
                if not self._cerrando:
                    self.panel_gantt.mostrar(figura, monitor.resumen(), monitor)
            except (OSError, ValueError) as exc:
                errores_exportacion.append(f"No se pudo guardar el Gantt: {exc}")
        self.panel_registro.agregar(errores_exportacion)
        self.barra_lateral.mostrar_estado(resumen.estado.value.capitalize())
        if self._vista_actual == "gantt":
            self.panel_gantt.activar()
        self.panel_parametros.mostrar_modo(False)
        self.panel_parametros.habilitar(True)
        self.panel_controles.establecer_en_curso(False)
        self._guardado = None
        self._resumen_guardado = True
        if not self._cerrando and (resumen.errores or errores_exportacion):
            messagebox.showerror(
                "La ejecución terminó con avisos",
                "\n".join((*resumen.errores, *errores_exportacion)), parent=self,
            )

    def _al_cerrar_ventana(self) -> None:
        """Manejador de ``WM_DELETE_WINDOW``.

        Si hay trabajadores activos, muestra «Cerrando…» y llama a
        ``ejecucion.cerrar()``. Registra cuántos procesos quedaron vivos
        (debe ser 0) y destruye la ventana. Si faltaba guardar resultados,
        termina de guardarlos antes.
        """
        self._cerrando = True
        for temporizador in (self._temporizador, self._temporizador_precarga):
            if temporizador is not None:
                self.after_cancel(temporizador)
        self._temporizador = self._temporizador_precarga = None
        ejecucion = self._ejecucion
        if ejecucion is not None and not ejecucion.terminada:
            self.panel_progreso.actualizar(
                ejecucion.dias_completados, ejecucion.parametros.dias,
                "cerrando", ejecucion.modo.value, str(ejecucion.trabajadores),
                ejecucion.segundos,
            )
            self.update_idletasks()
            vivos = ejecucion.cerrar()
            self.panel_registro.agregar(ejecucion.extraer_registro())
            # El Registro desaparece con la ventana; la terminal conserva la evidencia.
            pids = ", ".join(str(pid) for pid in getattr(ejecucion, "pids", [])) or "ninguno"
            mensaje = f"Cierre de ventana: {len(vivos)} procesos activos (trabajadores: {pids})"
            self.panel_registro.agregar([mensaje])
            print(mensaje, flush=True)
        self._al_terminar()
        self.destroy()
