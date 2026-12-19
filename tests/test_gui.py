"""La ventana ejecuta ambos modos y guarda resultados sin medir la presentación."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys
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
from distribucion.gui.paneles import TarjetaTardias
from distribucion.resultados import IndicadoresVehiculo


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

        # Empezar no debe mover nada: recolocar la pantalla congelaba la ventana.
        assert app.panel_controles._cancelar.winfo_manager() == "grid"
        assert app.panel_controles._cancelar.instate(["disabled"])
        app.panel_controles.establecer_en_curso(True)
        app.update_idletasks()
        assert app.panel_controles._cancelar.instate(["!disabled"])
        assert configuracion.winfo_reqheight() == alto_inicial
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
            lienzo = app.vista_resumen._lienzo
            assert app.vista_resumen.contenido.winfo_width() <= lienzo.winfo_width()
            assert app.panel_controles._secuencial.winfo_ismapped()
            assert app.panel_controles._paralelo.winfo_ismapped()
    finally:
        app._al_cerrar_ventana()


@pytest.mark.skipif(sys.platform != "darwin", reason="⌘Q solo existe en macOS")
def test_salir_con_cmd_q_usa_el_cierre_ordenado(monkeypatch: pytest.MonkeyPatch) -> None:
    """«Salir» del menú de macOS no pasa por WM_DELETE_WINDOW; debe cerrar igual."""
    llamadas: list[bool] = []
    original = AplicacionDistribucion._al_cerrar_ventana
    monkeypatch.setattr(
        AplicacionDistribucion, "_al_cerrar_ventana", lambda _app: llamadas.append(True)
    )
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        app.tk.call("::tk::mac::Quit")
        assert llamadas == [True]
    finally:
        original(app)


def _redirigir_resultados(monkeypatch: pytest.MonkeyPatch, carpeta: Path) -> None:
    import distribucion.gui.app as modulo

    monkeypatch.setattr(modulo, "RUTA_EXPERIMENTOS_CSV", carpeta / "experimentos.csv")
    monkeypatch.setattr(modulo, "RUTA_ENTORNO_JSON", carpeta / "entorno.json")
    monkeypatch.setattr(modulo, "DIR_GANTT", carpeta / "gantt")
    monkeypatch.setattr(modulo, "DIR_LOTES", carpeta / "lotes")


def test_el_guardado_devuelve_el_control_a_la_ventana(
    caso: CasoDistribucion, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Entre los pasos del guardado Tk atiende eventos, y no se puede ejecutar otra vez."""
    _redirigir_resultados(monkeypatch, tmp_path)
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        app.panel_parametros.establecer_valores(
            replace(caso.parametros_por_defecto(), dias=23, tamano_lote=10)
        )
        app.panel_controles._paralelo.invoke()
        limite = time.perf_counter() + 20
        pasos = 0
        while not app._resumen_guardado:
            assert time.perf_counter() < limite
            app.dooneevent()
            if app._guardado is not None:
                pasos += 1
                assert app.panel_controles._paralelo.instate(["disabled"])
                assert app.panel_controles._cancelar.instate(["disabled"])
                ejecucion = app._ejecucion
                app.iniciar_ejecucion(ejecucion.modo)  # type: ignore[union-attr]
                assert app._ejecucion is ejecucion
        assert pasos >= 3
        assert app.panel_controles._paralelo.instate(["!disabled"])
    finally:
        app._al_cerrar_ventana()


def test_cerrar_durante_el_guardado_no_pierde_resultados(
    caso: CasoDistribucion, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _redirigir_resultados(monkeypatch, tmp_path)
    app = AplicacionDistribucion()
    app.withdraw()
    app.panel_parametros.establecer_valores(
        replace(caso.parametros_por_defecto(), dias=23, tamano_lote=10)
    )
    app.panel_controles._paralelo.invoke()
    limite = time.perf_counter() + 20
    while app._guardado is None:
        assert time.perf_counter() < limite
        app.dooneevent()
    assert not (tmp_path / "experimentos.csv").exists()
    app._al_cerrar_ventana()
    assert len((tmp_path / "experimentos.csv").read_text(encoding="utf-8").splitlines()) == 2
    assert len(list((tmp_path / "gantt").glob("*.png"))) == 1
    assert len(list((tmp_path / "lotes").glob("*.csv"))) == 1


@pytest.mark.skipif(tk.TkVersion < 9, reason="unidades y evento táctil de Tk 9")
def test_rueda_y_panel_tactil_desplazan_poco_a_poco() -> None:
    app = AplicacionDistribucion()
    app.geometry("715x520+20000+20000")
    try:
        app.update()
        vista = app.vista_resumen
        lienzo = vista._lienzo
        punto = {"x_root": 0, "y_root": 0}
        vista.winfo_containing = lambda *_args: lienzo  # type: ignore[method-assign]

        def posicion() -> float:
            vista._aplicar_desplazamiento()
            return lienzo.canvasy(0)

        vista._al_girar_rueda(SimpleNamespace(**punto, delta=-120))
        assert posicion() == px(app, 40)
        vista._al_girar_rueda(SimpleNamespace(**punto, delta=120))
        assert posicion() == 0
        vista._al_deslizar(SimpleNamespace(**punto, delta=0xFFFF & -30))
        assert posicion() == 30
        vista._al_deslizar(SimpleNamespace(**punto, delta=12))
        assert posicion() == 18
    finally:
        app._al_cerrar_ventana()


def test_los_textos_que_cambian_al_ejecutar_no_recolocan_la_pantalla() -> None:
    """Si una etiqueta cambia de tamaño, Tk repinta todo y ese tiempo se mide."""
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        tamanos = set()
        for dias, texto in ((10, "10 de 10 jornadas"), (2_000_000, (
            "2 000 000 de 2 000 000 jornadas · Multiproceso · 12 trabajadores · "
            "lote 1000 · semilla 20262026 · 123,456 s · 2 vehículos"
        ))):
            app.panel_resultados._metadatos.set(texto)
            for anterior in (False, True):
                if anterior:
                    app.panel_resultados.marcar_anterior()
                app.panel_progreso.actualizar(
                    dias, dias, "en_curso" if anterior else "cancelada", "multiproceso", "12",
                    dias / 1000,
                )
                app.barra_lateral.mostrar_estado("Simulación en curso" if anterior else "Fallida")
                app.update_idletasks()
                contenido = app.vista_resumen.contenido
                tamanos.add((
                    contenido.winfo_reqwidth(), contenido.winfo_reqheight(),
                    app.barra_lateral.winfo_reqwidth(),
                ))
        assert len(tamanos) == 1
    finally:
        app._al_cerrar_ventana()


def _textos(widget: tk.Misc) -> list[str]:
    propios = [str(widget.cget("text"))] if isinstance(widget, ttk.Label) else []
    return propios + [texto for hijo in widget.winfo_children() for texto in _textos(hijo)]


def _tarjetas_tardias(app: AplicacionDistribucion) -> list[TarjetaTardias]:
    return [
        tarjeta for grupo in app.panel_resultados._rutas.winfo_children()
        for tarjeta in grupo.winfo_children() if isinstance(tarjeta, TarjetaTardias)
    ]


@pytest.mark.parametrize(("tardias", "puntual", "esperado"), [
    ((478, 1106), 99.0, (("478", "30,18 % del total"), ("1 106", "69,82 % del total"))),
    ((0, 0), 100.0, (("0", "Todas llegaron a tiempo"), ("0", "Todas llegaron a tiempo"))),
    ((0, 0), None, (("—", "sin datos"), ("—", "sin datos"))),
])
def test_las_tardias_de_cada_ruta_estan_a_la_vista(
    tardias: tuple[int, int], puntual: float | None, esperado: tuple[tuple[str, str], ...]
) -> None:
    """La guía pide mostrar el número de entregas tardías de V1 y V2."""
    app = AplicacionDistribucion()
    app.withdraw()
    try:
        app.panel_resultados._mostrar_rutas(tuple(
            IndicadoresVehiculo(nombre, puntual, cantidad, None)
            for nombre, cantidad in zip(("V1", "V2"), tardias)
        ))
        tarjetas = _tarjetas_tardias(app)
        assert len(tarjetas) == 2
        for nombre, tarjeta, (cantidad, pie) in zip(("V1", "V2"), tarjetas, esperado):
            assert _textos(tarjeta) == [f"Ruta {nombre}", cantidad, pie]
    finally:
        app._al_cerrar_ventana()


def test_los_resultados_caben_en_la_ventana_angosta() -> None:
    """Con una sola columna, las tarjetas usan todo el ancho (antes se aplastaban)."""
    app = AplicacionDistribucion()
    try:
        app.panel_resultados._mostrar_rutas((
            IndicadoresVehiculo("V1", 99.2, 4915, 0.08),
            IndicadoresVehiculo("V2", 98.16, 11041, 0.2),
        ))
        for ancho, columnas in ((714, 2), (580, 1), (714, 2)):
            app.geometry(f"{px(app, ancho)}x{px(app, 820)}+20000+20000")
            app.update()
            panel = app.panel_resultados
            assert panel._columnas_actuales == columnas
            assert panel._tarjeta_rutas.winfo_width() == panel.winfo_width()
            for metrica in panel._tarjetas_metricas:
                assert metrica.winfo_width() >= panel.winfo_width() // columnas - px(app, 4)
            for tarjeta in _tarjetas_tardias(app):
                assert tarjeta.winfo_ismapped()
                assert tarjeta.winfo_width() >= tarjeta.interior.winfo_reqwidth()
    finally:
        app._al_cerrar_ventana()
