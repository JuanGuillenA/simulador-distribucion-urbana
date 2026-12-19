"""Tarjetas de configuración, seguimiento, resultados y comparación."""

from __future__ import annotations

import tkinter as tk
from decimal import Decimal, InvalidOperation
from tkinter import ttk
from typing import Callable

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.constantes import TEXTO_SIN_DATOS
from distribucion.ejecucion import EstadoEjecucion, ResumenEjecucion
from distribucion.experimentos import FilaComparacion, texto_trabajadores
from distribucion.gui.ayuda import activar_ayuda
from distribucion.gui.componentes import BarraRedondeada, BotonRedondeado, Icono, TarjetaRedondeada
from distribucion.gui.estilo import (
    AZUL, BLANCO, FUENTE_SISTEMA, NARANJA, NARANJA_PISTA, NARANJA_SUAVE, SECUNDARIO, TEXTO, px,
)
from distribucion.resultados import IndicadoresVehiculo


def formatear_porcentaje(valor: float | None) -> str:
    """Porcentaje con dos decimales o «sin datos»."""
    return TEXTO_SIN_DATOS if valor is None else f"{valor:.2f} %".replace(".", ",")


def _numero(valor: float | None, decimales: int = 2, sufijo: str = "") -> str:
    if valor is None:
        return TEXTO_SIN_DATOS
    return f"{valor:,.{decimales}f}".replace(",", " ").replace(".", ",") + sufijo


class PanelParametros(ttk.Frame):
    """Seis entradas en dos filas de tres, como en la referencia visual."""

    CAMPOS = (
        ("dias", "Jornadas",
         "Número de días que se simularán. Cada jornada incluye todas las rutas."),
        ("semilla", "Semilla", "Número que permite repetir el mismo escenario aleatorio."),
        ("trabajadores", "Trabajadores", "Procesos que calculan jornadas en modo multiproceso."),
        ("tamano_lote", "Tamaño de lote",
         "Cantidad de jornadas que se envía junta a un trabajador."),
        ("probabilidad", "Prob. de incidente",
         "Probabilidad de retraso en cada entrega: 0,10 equivale a 10 %."),
        ("demora", "Demora", "Minutos adicionales cuando ocurre un incidente."),
    )

    def __init__(self, maestro: ttk.Widget, al_cargar_json: Callable[[], None]) -> None:
        super().__init__(maestro, style="Card.TFrame")
        self._variables = {nombre: tk.StringVar(self) for nombre, _, _ in self.CAMPOS}
        self._entradas: dict[str, ttk.Entry] = {}
        self._ruta = tk.StringVar(self, value="Sin archivo cargado")
        self._modo_secuencial = False
        self._trabajadores_previos = "2"
        self._columnas_actuales = 3
        self._celdas: list[ttk.Frame] = []
        encabezado = ttk.Frame(self, style="Card.TFrame")
        self._encabezado = encabezado
        encabezado.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        icono_configuracion = Icono(encabezado, "configuracion", AZUL, tamano=18)
        icono_configuracion.pack(side="left", padx=(0, 6))
        titulo_configuracion = ttk.Label(
            encabezado, text="Configuración", style="Section.TLabel"
        )
        titulo_configuracion.pack(side="left")
        explicacion_configuracion = (
            "Define el escenario que vas a simular. Puedes cambiar estos valores "
            "antes de iniciar cada ejecución."
        )
        for widget in (icono_configuracion, titulo_configuracion):
            activar_ayuda(widget, "Configuración", explicacion_configuracion)
        for columna in range(3):
            self.columnconfigure(columna, weight=1, uniform="parametros")
        for indice, (nombre, etiqueta, explicacion) in enumerate(self.CAMPOS):
            celda = ttk.Frame(self, style="Card.TFrame")
            espacio = px(self, 8) if indice % 3 else 0
            celda.grid(
                row=1 + indice // 3, column=indice % 3,
                sticky="ew", padx=(espacio, 0), pady=(0, px(self, 8)),
            )
            self._celdas.append(celda)
            rotulo = ttk.Frame(celda, style="Card.TFrame")
            rotulo.pack(fill="x")
            texto_etiqueta = ttk.Label(
                rotulo, text=etiqueta, style="FieldLabel.TLabel"
            )
            texto_etiqueta.pack(side="left")
            activar_ayuda(texto_etiqueta, etiqueta, explicacion)
            entrada = ttk.Entry(
                celda, textvariable=self._variables[nombre], width=9,
                font=(FUENTE_SISTEMA, 9), style="Field.TEntry",
            )
            entrada.pack(fill="x", pady=(px(self, 5), 0))
            self._entradas[nombre] = entrada
        pie = ttk.Frame(self, style="Card.TFrame")
        self._pie = pie
        pie.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(3, 0))
        Icono(pie, "registro", SECUNDARIO, tamano=15).pack(
            side="left", padx=(0, 5)
        )
        self._boton_json = BotonRedondeado(
            pie, "Cambiar archivo", al_cargar_json, variante="sutil", alto=24,
        )
        self._boton_json.pack(side="right", padx=(8, 0))
        ttk.Label(pie, textvariable=self._ruta, style="Path.TLabel").pack(
            side="left", fill="x", expand=True
        )

    def ajustar_columnas(self, ancho: int) -> None:
        """Reordena las entradas cuando el área central se estrecha."""
        columnas = 1 if ancho < px(self, 310) else 2 if ancho < px(self, 480) else 3
        if columnas == self._columnas_actuales:
            return
        self._columnas_actuales = columnas
        for indice in range(3):
            self.columnconfigure(
                indice, weight=1 if indice < columnas else 0,
                uniform="parametros" if indice < columnas else "",
            )
        for indice, celda in enumerate(self._celdas):
            celda.grid_configure(
                row=1 + indice // columnas, column=indice % columnas,
                padx=(px(self, 8) if indice % columnas else 0, 0),
            )
        self._encabezado.grid_configure(columnspan=columnas)
        self._pie.grid_configure(row=1 + (len(self._celdas) + columnas - 1) // columnas,
                                 columnspan=columnas)

    def establecer_valores(self, parametros: ParametrosEjecucion) -> None:
        for nombre, variable in self._variables.items():
            valor = getattr(parametros, nombre)
            if nombre == "dias":
                variable.set(f"{valor:,}".replace(",", " "))
            elif nombre == "probabilidad":
                porcentaje = (Decimal(str(valor)) * 100).normalize()
                variable.set(f"{porcentaje:f} %")
            elif nombre == "demora":
                variable.set(f"{valor} min")
            else:
                variable.set(str(valor))
        self._trabajadores_previos = str(parametros.trabajadores)

    def leer_textos(self) -> dict[str, str]:
        textos = {nombre: variable.get().strip() for nombre, variable in self._variables.items()}
        for nombre in ("dias", "semilla", "trabajadores", "tamano_lote"):
            textos[nombre] = textos[nombre].replace(" ", "")
        textos["demora"] = textos["demora"].lower().removesuffix("min").strip()
        probabilidad = textos["probabilidad"]
        if probabilidad.endswith("%"):
            try:
                textos["probabilidad"] = str(
                    Decimal(probabilidad[:-1].strip().replace(",", ".")) / 100
                )
            except (InvalidOperation, ValueError):
                pass
        return textos

    def mostrar_ruta_json(self, ruta: str) -> None:
        self._ruta.set(ruta)

    def mostrar_modo(self, secuencial: bool) -> None:
        if secuencial and not self._modo_secuencial:
            self._trabajadores_previos = self._variables["trabajadores"].get()
            self._variables["trabajadores"].set("no aplica")
        elif not secuencial and self._modo_secuencial:
            self._variables["trabajadores"].set(self._trabajadores_previos)
        self._modo_secuencial = secuencial

    def habilitar(self, activo: bool) -> None:
        estado = "normal" if activo else "disabled"
        for entrada in self._entradas.values():
            entrada.configure(state=estado)
        self._boton_json.establecer_estado(activo)


class PanelControles(ttk.Frame):
    """Acciones principales del simulador.

    «Cancelar» está siempre a la vista y solo se habilita durante una ejecución.
    Mostrarlo y ocultarlo recolocaba toda la pantalla en cada clic: la ventana
    dejaba de responder y ese tiempo entraba en la medición.
    """

    def __init__(
        self, maestro: ttk.Widget, al_ejecutar_secuencial: Callable[[], None],
        al_ejecutar_multiproceso: Callable[[], None], al_cancelar: Callable[[], None],
    ) -> None:
        super().__init__(maestro, style="Card.TFrame")
        self._permitido = True
        self._en_curso = False
        self._columnas_actuales = 2
        self.columnconfigure(0, weight=1, uniform="acciones")
        self.columnconfigure(1, weight=1, uniform="acciones")
        self._secuencial = BotonRedondeado(
            self, "Secuencial", al_ejecutar_secuencial,
            variante="secundario", ejecutar=True,
        )
        self._paralelo = BotonRedondeado(
            self, "Multiproceso", al_ejecutar_multiproceso, ejecutar=True,
        )
        self._cancelar = BotonRedondeado(
            self, "Cancelar ejecución", al_cancelar, variante="peligro",
        )
        self._secuencial.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self._paralelo.grid(row=0, column=1, sticky="ew", padx=(5, 0))
        self._cancelar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(7, 0))
        self._aplicar_estado()

    def _aplicar_estado(self) -> None:
        inicio = self._permitido and not self._en_curso
        self._secuencial.establecer_estado(inicio)
        self._paralelo.establecer_estado(inicio)
        self._cancelar.establecer_estado(self._en_curso)

    def establecer_en_curso(self, en_curso: bool) -> None:
        self._en_curso = en_curso
        self._aplicar_estado()

    def habilitar_ejecucion(self, activo: bool) -> None:
        self._permitido = activo
        self._aplicar_estado()

    def deshabilitar_cancelar(self) -> None:
        self._cancelar.establecer_estado(False)

    def ajustar_columnas(self, ancho: int) -> None:
        columnas = 1 if ancho < px(self, 300) else 2
        if columnas == self._columnas_actuales:
            return
        self._columnas_actuales = columnas
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1 if columnas == 2 else 0)
        self._paralelo.grid_configure(
            row=0 if columnas == 2 else 1, column=1 if columnas == 2 else 0,
            padx=(5, 0) if columnas == 2 else (0, 0),
            pady=(0, 0) if columnas == 2 else (7, 0),
        )
        self._secuencial.grid_configure(padx=(0, 5) if columnas == 2 else (0, 0))
        self._cancelar.grid_configure(
            row=1 if columnas == 2 else 2,
            columnspan=2 if columnas == 2 else 1,
        )


class PanelProgreso(ttk.Frame):
    """Estado, avance y tiempo de la ejecución.

    Los textos que cambian durante la ejecución tienen ancho fijo: si la
    etiqueta cambia de tamaño, Tk recoloca y repinta toda la pantalla, y ese
    tiempo entraría en la medición.
    """

    def __init__(self, maestro: ttk.Widget) -> None:
        super().__init__(maestro, style="Card.TFrame", padding=(5, 6))
        self.columnconfigure(0, weight=1)
        self._titulo = tk.StringVar(self, value="Sistema listo")
        self._detalle = tk.StringVar(self, value="Elige un modo para comenzar")
        self._tiempo = tk.StringVar(self, value="0,00 s")
        self._porcentaje = tk.StringVar(self, value="0 %")
        encabezado = ttk.Frame(self, style="Card.TFrame")
        encabezado.grid(row=0, column=0, sticky="ew")
        titulo = ttk.Label(
            encabezado, textvariable=self._titulo, style="ProgressTitle.TLabel", width=28,
        )
        titulo.pack(side="left")
        activar_ayuda(
            titulo, "Seguimiento",
            "Muestra cuántas jornadas terminaron y el tiempo de cálculo. "
            "El porcentaje avanza hasta completar todas las jornadas.",
        )
        tk.Label(
            encabezado, textvariable=self._porcentaje, bg=BLANCO, fg=AZUL,
            font=(FUENTE_SISTEMA, 9, "bold"), width=6, anchor="e",
        ).pack(side="right")
        self._barra = BarraRedondeada(self)
        self._barra.grid(row=1, column=0, sticky="ew", pady=(7, 5))
        pie = ttk.Frame(self, style="Card.TFrame")
        pie.grid(row=2, column=0, sticky="ew")
        ttk.Label(
            pie, textvariable=self._tiempo, style="Time.TLabel", width=12, anchor="e",
        ).pack(side="right")
        # width=1 no pide espacio propio; fill y expand le dan todo el que sobra.
        ttk.Label(pie, textvariable=self._detalle, style="Hint.TLabel", width=1).pack(
            side="left", fill="x", expand=True
        )

    def actualizar(
        self, dias_completados: int, dias_totales: int, estado: str, modo: str,
        trabajadores: str, segundos: float,
    ) -> None:
        porcentaje = 100 * dias_completados / dias_totales if dias_totales else 0
        nombre_estado = {
            "en_curso": "en ejecución", "cancelando": "cancelándose",
            "completada": "completada", "cancelada": "cancelada",
            "fallida": "fallida", "cerrando": "cerrándose",
        }.get(estado, estado)
        titulo = f"Simulación {nombre_estado}"
        completos, totales = _numero(dias_completados, 0), _numero(dias_totales, 0)
        detalle_modo = modo.capitalize()
        if trabajadores != "no aplica":
            detalle_modo += f" · {texto_trabajadores(int(trabajadores))}"
        detalle = f"{completos} / {totales} jornadas · {detalle_modo}"
        for variable, valor in (
            (self._titulo, titulo), (self._detalle, detalle),
            (self._tiempo, _numero(segundos, 2, " s")),
            (self._porcentaje, f"{porcentaje:.0f} %"),
        ):
            if variable.get() != valor:
                variable.set(valor)
        self._barra.establecer(porcentaje)

    def reiniciar(self) -> None:
        self._barra.establecer(0)
        self._titulo.set("Sistema listo")
        self._detalle.set("Elige un modo para comenzar")
        self._tiempo.set("0,00 s")
        self._porcentaje.set("0 %")


class TarjetaTardias(TarjetaRedondeada):
    """Entregas tardías de una ruta y su parte del total de tardías."""

    def __init__(
        self, maestro: tk.Misc, nombre: str, tardias: int, total: int, hay_datos: bool
    ) -> None:
        super().__init__(
            maestro, fondo=BLANCO, color=NARANJA_SUAVE, radio=10, margen=9, estilo="Late.TFrame",
        )
        parte = 100 * tardias / total if total else 0.0
        if not hay_datos:
            pie = TEXTO_SIN_DATOS
        elif total == 0:
            pie = "Todas llegaron a tiempo"
        else:
            pie = f"{formatear_porcentaje(parte)} del total"
        ttk.Label(self.interior, text=f"Ruta {nombre}", style="LateName.TLabel").pack(anchor="w")
        ttk.Label(
            self.interior, text=_numero(tardias, 0) if hay_datos else "—",
            style="LateValue.TLabel",
        ).pack(anchor="w", pady=(1, 4))
        barra = BarraRedondeada(self.interior, NARANJA, NARANJA_PISTA, NARANJA_SUAVE)
        barra.establecer(parte)
        barra.pack(fill="x")
        ttk.Label(self.interior, text=pie, style="LateHint.TLabel").pack(
            anchor="w", pady=(4, 0)
        )


class PanelResultados(ttk.Frame):
    """Cuatro indicadores, meta, puntualidad y entregas tardías por ruta."""

    METRICAS = (
        ("entregas", "entregas", "#10B981", "Entregas puntuales",
         "Porcentaje de entregas que llegaron a tiempo, entre todas las entregas realizadas."),
        ("jornadas", "jornadas", "#3B82F6", "Jornadas puntuales",
         "Porcentaje de días en los que todas las entregas llegaron a tiempo."),
        ("retraso", "retraso", "#F59E0B", "Retraso por entrega",
         "Minutos de retraso promedio por entrega, contando también las puntuales."),
        ("costo", "costo", "#8B5CF6", "Costo diario",
         "Costo promedio de una jornada: vehículos más penalizaciones por entregas tardías."),
    )

    def __init__(self, maestro: ttk.Widget) -> None:
        super().__init__(maestro, style="App.TFrame")
        self._valores = {clave: tk.StringVar(self, value="—") for clave, *_ in self.METRICAS}
        self._columnas_actuales = 2
        self._tarjetas_metricas: list[TarjetaRedondeada] = []
        for columna in range(2):
            self.columnconfigure(columna, weight=1, uniform="metricas")
        for indice, (clave, icono, color, etiqueta, explicacion) in enumerate(self.METRICAS):
            tarjeta = TarjetaRedondeada(self)
            self._tarjetas_metricas.append(tarjeta)
            tarjeta.grid(
                row=indice // 2, column=indice % 2, sticky="nsew",
                padx=(0 if indice % 2 == 0 else 3, 3 if indice % 2 == 0 else 0),
                pady=(0, 4),
            )
            cuerpo = ttk.Frame(tarjeta.interior, style="Card.TFrame", padding=(5, 4))
            cuerpo.pack(fill="both", expand=True)
            cabecera = ttk.Frame(cuerpo, style="Card.TFrame")
            cabecera.pack(fill="x")
            dibujo = Icono(cabecera, icono, color, tamano=17)
            dibujo.pack(side="left", padx=(0, 5))
            rotulo = ttk.Label(cabecera, text=etiqueta, style="MetricLabel.TLabel")
            rotulo.pack(side="left")
            for widget in (dibujo, rotulo):
                activar_ayuda(widget, etiqueta, explicacion)
            ttk.Label(
                cuerpo, textvariable=self._valores[clave], style="MetricValue.TLabel"
            ).pack(anchor="w", pady=(3, 0))
        tarjeta_rutas = TarjetaRedondeada(self)
        self._tarjeta_rutas = tarjeta_rutas
        tarjeta_rutas.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(px(self, 7), 0))
        cuerpo_rutas = ttk.Frame(
            tarjeta_rutas.interior, style="Card.TFrame", padding=(5, 4)
        )
        cuerpo_rutas.pack(fill="both", expand=True)
        cuerpo_rutas.columnconfigure(0, weight=1)
        encabezado = ttk.Frame(cuerpo_rutas, style="Card.TFrame")
        encabezado.grid(row=0, column=0, sticky="ew")
        titulo_rutas = ttk.Label(
            encabezado, text="Rendimiento por ruta", style="Section.TLabel"
        )
        titulo_rutas.pack(side="left")
        activar_ayuda(
            titulo_rutas, "Rendimiento por ruta",
            "Cada barra muestra el porcentaje de entregas puntuales de un vehículo. "
            "Las tarjetas comparan cuántas entregas tardías tuvo cada ruta. "
            "Haz clic en una ruta para ver también su retraso promedio.",
        )
        self._rutas = ttk.Frame(cuerpo_rutas, style="Card.TFrame")
        self._rutas.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self._meta = tk.StringVar(self, value="Ejecuta una simulación para ver resultados")
        ttk.Label(
            cuerpo_rutas, textvariable=self._meta, style="Verdict.TLabel",
        ).grid(row=2, column=0, sticky="ew", pady=(9, 0))
        self._metadatos = tk.StringVar(self, value="")
        # Tamaño fijo (tk.Label admite alto en líneas): este texto cambia justo al
        # empezar otra ejecución, y recolocar la pantalla retrasaba el cálculo.
        metadatos = tk.Label(
            cuerpo_rutas, textvariable=self._metadatos, bg=BLANCO, fg=SECUNDARIO,
            font=(FUENTE_SISTEMA, 9), width=1, height=3, anchor="nw", justify="left",
        )
        metadatos.grid(row=3, column=0, sticky="ew", pady=(5, 0))
        metadatos.bind(
            "<Configure>", lambda evento: metadatos.configure(wraplength=evento.width)
        )
        self._mostrar_rutas(())

    def ajustar_columnas(self, ancho: int) -> None:
        columnas = 1 if ancho < px(self, 390) else 2
        if columnas == self._columnas_actuales:
            return
        self._columnas_actuales = columnas
        # Con «uniform», la segunda columna vacía reservaba tanto ancho como la primera.
        self.columnconfigure(
            1, weight=columnas - 1, uniform="metricas" if columnas == 2 else ""
        )
        for indice, tarjeta in enumerate(self._tarjetas_metricas):
            tarjeta.grid_configure(
                row=indice // columnas, column=indice % columnas,
                padx=(0, 3) if columnas == 2 and indice % 2 == 0 else
                     ((3, 0) if columnas == 2 else (0, 0)),
            )
        self._tarjeta_rutas.grid_configure(
            row=(len(self._tarjetas_metricas) + columnas - 1) // columnas,
            columnspan=columnas,
        )

    def _mostrar_rutas(self, rutas: tuple[IndicadoresVehiculo, ...]) -> None:
        for widget in self._rutas.winfo_children():
            widget.destroy()
        if not rutas:
            ttk.Label(
                self._rutas, text="Todavía no hay rutas simuladas.", style="Hint.TLabel"
            ).pack(anchor="w")
            return
        ttk.Label(self._rutas, text="Entregas puntuales", style="Hint.TLabel").pack(anchor="w")
        for ruta in rutas:
            nombre, puntualidad = ruta.vehiculo_id, ruta.pct_puntual
            fila = ttk.Frame(self._rutas, style="Card.TFrame")
            fila.pack(fill="x", pady=2)
            fila.columnconfigure(1, weight=1)
            rotulo = ttk.Label(fila, text=nombre, style="Hint.TLabel", width=8)
            rotulo.grid(row=0, column=0, sticky="w", padx=(0, 5))
            barra = BarraRedondeada(fila, "#377EF4")
            barra.establecer(puntualidad or 0)
            barra.grid(row=0, column=1, sticky="ew")
            valor = ttk.Label(
                fila, text=formatear_porcentaje(puntualidad),
                style="Hint.TLabel", width=9, anchor="e",
            )
            valor.grid(row=0, column=2, sticky="e")
            for widget in (rotulo, barra, valor):
                activar_ayuda(
                    widget, f"Ruta {nombre}",
                    f"Entregas puntuales: {formatear_porcentaje(puntualidad)}. "
                    f"Entregas tardías: {_numero(ruta.tardias, 0)}. "
                    f"Retraso promedio por entrega: "
                    f"{_numero(ruta.retraso_promedio_min, 2, ' min')}.",
                )
        ttk.Label(self._rutas, text="Entregas tardías", style="Hint.TLabel").pack(
            anchor="w", pady=(px(self, 7), px(self, 3))
        )
        tardias = ttk.Frame(self._rutas, style="Card.TFrame")
        tardias.pack(fill="x")
        total = sum(ruta.tardias for ruta in rutas)
        separacion = px(self, 4)
        for columna, ruta in enumerate(rutas):
            tardias.columnconfigure(columna, weight=1, uniform="tardias")
            TarjetaTardias(
                tardias, ruta.vehiculo_id, ruta.tardias, total, ruta.pct_puntual is not None
            ).grid(
                row=0, column=columna, sticky="nsew",
                padx=(separacion if columna else 0,
                      separacion if columna < len(rutas) - 1 else 0),
            )

    def mostrar(self, resumen: ResumenEjecucion, caso: CasoDistribucion) -> None:
        indicadores = resumen.indicadores
        self._valores["entregas"].set(formatear_porcentaje(
            indicadores.pct_entregas_puntuales
        ))
        self._valores["jornadas"].set(formatear_porcentaje(
            indicadores.pct_jornadas_puntuales
        ))
        self._valores["retraso"].set(_numero(indicadores.retraso_promedio_min, 2, " min"))
        costo = indicadores.costo_promedio_usd
        self._valores["costo"].set(
            TEXTO_SIN_DATOS if costo is None else "$" + _numero(costo)
        )
        if resumen.estado is not EstadoEjecucion.COMPLETADA:
            veredicto = f"No concluyente: ejecución {resumen.estado.value}"
        elif indicadores.cumple_meta:
            veredicto = f"Meta alcanzada · objetivo {formatear_porcentaje(indicadores.meta_pct)}"
        else:
            veredicto = (
                f"Meta no alcanzada · objetivo {formatear_porcentaje(indicadores.meta_pct)}"
            )
        self._meta.set(veredicto)
        self._mostrar_rutas(indicadores.por_vehiculo)
        p = resumen.parametros
        self._metadatos.set(
            f"{_numero(resumen.dias_completados, 0)} de {_numero(p.dias, 0)} jornadas · "
            f"{resumen.modo.value.capitalize()} · "
            f"{texto_trabajadores(resumen.trabajadores)} · "
            f"lote {p.tamano_lote} · semilla {p.semilla} · "
            f"{_numero(resumen.segundos, 3, ' s')} · {caso.numero_vehiculos} vehículos"
        )

    def limpiar(self) -> None:
        for valor in self._valores.values():
            valor.set("—")
        self._meta.set("Ejecuta una simulación para ver resultados")
        self._metadatos.set("")
        self._mostrar_rutas(())

    def marcar_anterior(self) -> None:
        """Identifica los indicadores visibles mientras comienza otra ejecución."""
        metadatos = self._metadatos.get()
        if metadatos and not metadatos.startswith("Ejecución anterior · "):
            self._metadatos.set(f"Ejecución anterior · {metadatos}")


class PanelComparacion(ttk.Frame):
    """Tabla de tiempos, rendimiento y equivalencia."""

    def __init__(self, maestro: ttk.Widget) -> None:
        super().__init__(maestro, style="Card.TFrame", padding=16)
        encabezado = ttk.Frame(self, style="Card.TFrame")
        encabezado.pack(fill="x")
        dibujo = Icono(encabezado, "comparacion", AZUL, tamano=19)
        dibujo.pack(side="left", padx=(0, 6))
        titulo = ttk.Label(
            encabezado, text="Comparación de modos", style="Section.TLabel"
        )
        titulo.pack(side="left")
        explicacion = (
            "Compara ejecuciones completas con la misma configuración. "
            "Aceleramiento S = tiempo secuencial / tiempo multiproceso. "
            "Eficiencia E = S / número de trabajadores."
        )
        for widget in (dibujo, titulo):
            activar_ayuda(widget, "Comparación", explicacion)
        ttk.Label(
            self, text="Ejecuta ambos modos con los mismos valores para compararlos.",
            style="Hint.TLabel",
        ).pack(anchor="w", pady=(4, 12))
        columnas = ("modo", "tiempo", "rendimiento", "s", "e", "igual")
        zona_tabla = ttk.Frame(self, style="Card.TFrame")
        zona_tabla.pack(fill="both", expand=True)
        self._tabla = ttk.Treeview(
            zona_tabla, columns=columnas, show="headings", height=7,
            style="Data.Treeview"
        )
        for clave, titulo, ancho in (
            ("modo", "Modo", 210), ("tiempo", "Tiempo", 110),
            ("rendimiento", "Jornadas/s", 125), ("s", "Aceleramiento", 135),
            ("e", "Eficiencia", 110), ("igual", "Resultados iguales", 150),
        ):
            self._tabla.heading(clave, text=titulo)
            self._tabla.column(clave, width=ancho, anchor="w", stretch=False)
        barra_horizontal = ttk.Scrollbar(
            zona_tabla, orient="horizontal", command=self._tabla.xview
        )
        self._tabla.configure(xscrollcommand=barra_horizontal.set)
        self._tabla.pack(fill="both", expand=True)
        barra_horizontal.pack(fill="x")

    def mostrar(self, filas: list[FilaComparacion]) -> None:
        self._tabla.delete(*self._tabla.get_children())
        for fila in filas:
            igualdad = "—" if fila.acumulador_identico is None else (
                "Sí" if fila.acumulador_identico else "No"
            )
            self._tabla.insert("", "end", values=(
                fila.etiqueta, _numero(fila.segundos, 3, " s"),
                _numero(fila.rendimiento_dias_s, 1),
                _numero(fila.aceleramiento, 2), _numero(fila.eficiencia, 2), igualdad,
            ))


class PanelRegistro(ttk.Frame):
    """Registro de solo lectura con desplazamiento automático."""

    def __init__(self, maestro: ttk.Widget) -> None:
        super().__init__(maestro, style="Card.TFrame", padding=12)
        encabezado = ttk.Frame(self, style="Card.TFrame")
        encabezado.pack(fill="x", pady=(0, 8))
        dibujo = Icono(encabezado, "registro", AZUL, tamano=19)
        dibujo.pack(side="left", padx=(0, 6))
        titulo = ttk.Label(
            encabezado, text="Registro de eventos", style="Section.TLabel"
        )
        titulo.pack(side="left")
        explicacion = (
            "Aquí aparecen los eventos de la simulación: inicio, lotes, "
            "finalización y errores. Sirve para revisar qué ocurrió."
        )
        for widget in (dibujo, titulo):
            activar_ayuda(widget, "Registro", explicacion)
        self._texto = tk.Text(
            self, wrap="word", state="disabled", bg=BLANCO, fg=TEXTO,
            relief="flat", borderwidth=0, font=("Consolas", 10), padx=8, pady=8,
            insertbackground=SECUNDARIO,
        )
        barra = ttk.Scrollbar(self, orient="vertical", command=self._texto.yview)
        self._texto.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self._texto.pack(side="left", fill="both", expand=True)

    def agregar(self, lineas: list[str]) -> None:
        if not lineas:
            return
        self._texto.configure(state="normal")
        self._texto.insert("end", "\n".join(lineas) + "\n")
        self._texto.configure(state="disabled")
        self._texto.see("end")

    def limpiar(self) -> None:
        self._texto.configure(state="normal")
        self._texto.delete("1.0", "end")
        self._texto.configure(state="disabled")
