"""La ventana ejecuta ambos modos y guarda resultados sin medir la presentación."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import time
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

import pytest

from distribucion.configuracion import CasoDistribucion
from distribucion.gui.app import AplicacionDistribucion
from distribucion.gui.componentes import TarjetaRedondeada
from distribucion.gui.dibujo import superficie
from distribucion.gui.estilo import px


def _esperar_ventana(app: AplicacionDistribucion, timeout: float = 20) -> None:
    limite = time.perf_counter() + timeout
    while not app._resumen_guardado:
        assert time.perf_counter() < limite, "la ventana no terminó la ejecución"
        app.update()
        time.sleep(0.01)
    app.update()


def test_gui_secuencial_y_multiproceso(
    caso: CasoDistribucion, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import distribucion.gui.app as modulo

    monkeypatch.setattr(modulo, "RUTA_EXPERIMENTOS_CSV", tmp_path / "experimentos.csv")
    monkeypatch.setattr(modulo, "RUTA_ENTORNO_JSON", tmp_path / "entorno.json")
    monkeypatch.setattr(modulo, "DIR_GANTT", tmp_path / "gantt")
    monkeypatch.setattr(modulo, "DIR_LOTES", tmp_path / "lotes")
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        app.panel_parametros.establecer_valores(replace(
            caso.parametros_por_defecto(), dias=23, tamano_lote=10,
            trabajadores=2,
        ))
        app.panel_controles._secuencial.invoke()
        assert app.panel_controles._paralelo.instate(["disabled"])
        _esperar_ventana(app)
        assert app._ejecucion is not None and app._ejecucion.terminada
        assert app.panel_progreso._titulo.get() == "Simulación completada"
        assert app.panel_resultados._valores["costo"].get().startswith("$")
        assert app._registro_experimentos is not None
        assert len(app._registro_experimentos.leer()) == 1
        costo_anterior = app.panel_resultados._valores["costo"].get()
        app.mostrar_vista("procesos")
        app.panel_controles._paralelo.invoke()
        assert app._vista_actual == "procesos"
        assert app.panel_resultados._valores["costo"].get() == costo_anterior
        assert app.panel_resultados._metadatos.get().startswith("Ejecución anterior · ")
        _esperar_ventana(app)
        assert app._vista_actual == "procesos"
        assert app.panel_gantt._vista_previa_pendiente
        assert not app.panel_gantt._contenedor.winfo_children()
        app.mostrar_vista("gantt")
        assert not app.panel_gantt._vista_previa_pendiente
        assert app.panel_gantt._contenedor.winfo_children()
        assert len(app._registro_experimentos.leer()) == 2
        assert len(app._comparacion.filas()) == 2
        assert app._comparacion.filas()[1].acumulador_identico is True
        assert len(list((tmp_path / "gantt").glob("*.png"))) == 1
        assert len(list((tmp_path / "lotes").glob("*.csv"))) == 1
        assert (tmp_path / "entorno.json").exists()
    finally:
        app._al_cerrar_ventana()


def test_navegacion_y_ayuda_por_clic() -> None:
    """El menú cambia de sección y la ayuda explica el campo seleccionado."""
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        for vista in ("procesos", "gantt", "comparacion", "registro"):
            app.mostrar_vista(vista)
            assert app._vista_actual == vista
            panel = app._vistas[vista]
            assert panel.master.grid_slaves() == [panel]
            assert not app.vista_resumen.winfo_manager()
        app.mostrar_vista("resumen")
        assert app._vista_actual == "resumen"
        assert app.barra_lateral._botones["resumen"]._texto == "Ejecución"
        assert app.vista_resumen.master.grid_slaves() == [app.vista_resumen]
        assert app.panel_parametros._variables["dias"].get() == "10 000"
        assert app.panel_parametros._variables["probabilidad"].get() == "10 %"
        assert app.panel_parametros._variables["demora"].get() == "20 min"
        assert app.panel_parametros.leer_textos()["probabilidad"] == "0.1"
        def recorrer(widget: tk.Misc) -> list[tk.Misc]:
            return [widget, *(hijo for child in widget.winfo_children()
                              for hijo in recorrer(child))]

        titulos = [
            widget for widget in recorrer(app.panel_parametros)
            if isinstance(widget, ttk.Label) and widget.cget("text") == "Configuración"
        ]
        assert len(titulos) == 1
        titulos[0].event_generate("<Button-1>")
        ventanas = [widget for widget in recorrer(app) if isinstance(widget, tk.Toplevel)]
        assert len(ventanas) == 1
        assert ventanas[0].title() == "Configuración"
        ventanas[0].destroy()
    finally:
        app._al_cerrar_ventana()


def test_borde_redondeado_continuo() -> None:
    """El botón secundario conserva el borde completo y suaviza las esquinas."""
    fondo = superficie(150, 36, 8, "#FFFFFF", "#245DE8")
    azul = (36, 93, 232, 255)
    assert all(fondo.getpixel(punto) == azul for punto in (
        (75, 0), (149, 18), (75, 35), (0, 18),
    ))
    assert fondo.getpixel((75, 18)) == (255, 255, 255, 255)
    alfas = fondo.getchannel("A").getcolors()
    assert alfas and any(0 < alfa < 255 for _, alfa in alfas)


def test_resumen_reserva_espacio_para_las_tarjetas_al_arrancar() -> None:
    """Los campos y botones reciben altura aunque la ventana aún no se muestre."""
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        app.update_idletasks()
        tarjetas = [
            widget for contenedor in (app.vista_resumen.contenido, app.panel_resultados)
            for widget in contenedor.winfo_children()
            if isinstance(widget, TarjetaRedondeada)
        ]
        assert len(tarjetas) == 7
        for tarjeta in tarjetas:
            assert tarjeta.winfo_reqheight() > tarjeta.interior.winfo_reqheight()
        configuracion = tarjetas[0]
        alto_inicial = configuracion.winfo_reqheight()
        alto_controles = app.panel_parametros.winfo_reqheight()
        alto_controles += app.panel_controles.winfo_reqheight()
        assert alto_inicial > alto_controles

        app.panel_controles.establecer_en_curso(True)
        app.update_idletasks()
        assert configuracion.winfo_reqheight() > alto_inicial
    finally:
        app._al_cerrar_ventana()


def test_la_ejecucion_se_adapta_al_ancho_disponible() -> None:
    """El formulario y las métricas cambian de columnas sin cortar contenido."""
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        for ancho_logico, columnas_parametros, columnas_metricas in (
            (300, 1, 1), (420, 2, 1), (714, 3, 2), (1200, 3, 2),
        ):
            evento = SimpleNamespace(width=px(app, ancho_logico), height=px(app, 700))
            app.vista_resumen._ajustar_ancho(evento)
            app._ajustar_paneles(evento)
            app.update_idletasks()
            assert app.panel_parametros._columnas_actuales == columnas_parametros
            assert app.panel_resultados._columnas_actuales == columnas_metricas
            assert all(
                int(celda.grid_info()["column"]) < columnas_parametros
                for celda in app.panel_parametros._celdas
            )
            assert all(
                int(tarjeta.grid_info()["column"]) < columnas_metricas
                for tarjeta in app.panel_resultados._tarjetas_metricas
            )
        assert app.vista_resumen._ancho_contenido == px(app, 1040)
    finally:
        app._al_cerrar_ventana()


def test_cada_pantalla_se_muestra_al_volver_a_ejecucion() -> None:
    """Comprueba el mapeo real; grid_slaves no detecta vistas invisibles."""
    app = AplicacionDistribucion()
    app.geometry("715x820+20000+20000")
    try:
        app.update()
        for clave in ("procesos", "gantt", "comparacion", "registro", "resumen"):
            app.mostrar_vista(clave)
            app.update()
            assert app._vistas[clave].winfo_ismapped()
            assert sum(vista.winfo_ismapped() for vista in app._vistas.values()) == 1
        for ancho, alto in ((600, 600), (715, 820), (1200, 900)):
            app.geometry(f"{ancho}x{alto}+20000+20000")
            app.update()
            assert app.vista_resumen.winfo_ismapped()
            assert app.vista_resumen.contenido.winfo_width() <= app.vista_resumen._lienzo.winfo_width()
            assert app.panel_controles._secuencial.winfo_ismapped()
            assert app.panel_controles._paralelo.winfo_ismapped()
    finally:
        app._al_cerrar_ventana()
