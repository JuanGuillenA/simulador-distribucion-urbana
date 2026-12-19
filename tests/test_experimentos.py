"""CSV, entorno y comparación: datos de la Fase 4 sin depender de widgets."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.ejecucion import EstadoEjecucion, ModoEjecucion
from distribucion.experimentos import (
    ComparacionModos, InfoEntorno, RegistroExperimentos, texto_trabajadores,
)
from distribucion.resultados import Indicadores
from distribucion.secuencial import EjecucionSecuencial
from tests.utilidades import ejecutar_sin_gui


def test_csv_repeticiones_y_estados(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, tmp_path: Path
) -> None:
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=23, tamano_lote=10))
    assert ejecutar_sin_gui(ejecucion) is EstadoEjecucion.COMPLETADA
    resumen = ejecucion.resumen()
    entorno = InfoEntorno.recolectar()
    registro = RegistroExperimentos(tmp_path / "experimentos.csv", caso.ids_vehiculos)
    primera = registro.registrar(resumen, entorno)
    segunda = registro.registrar(replace(resumen, id_ejecucion="otra"), entorno)
    cancelado = replace(
        resumen, id_ejecucion="cancelada", estado=EstadoEjecucion.CANCELADA,
        indicadores=Indicadores.desde_acumulador(resumen.acumulador, caso, completada=False),
    )
    tercera = registro.registrar(cancelado, entorno)
    assert [primera["repeticion"], segunda["repeticion"], tercera["repeticion"]] == [
        "1", "2", "0",
    ]
    assert len(registro.leer()) == 3
    assert primera["V1_tardias"] == "0"
    assert primera["V2_tardias"] == "5"
    assert tercera["cumple_meta"] == ""
    assert list(primera) == registro.columnas()
    ruta_entorno = tmp_path / "entorno.json"
    entorno.guardar_json(ruta_entorno)
    assert json.loads(ruta_entorno.read_text(encoding="utf-8"))["python"] == entorno.python


def test_csv_incompatible_no_se_sobrescribe(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, tmp_path: Path
) -> None:
    ruta = tmp_path / "experimentos.csv"
    ruta.write_text("otra_columna\nvalor\n", encoding="utf-8")
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=1))
    ejecutar_sin_gui(ejecucion)
    registro = RegistroExperimentos(ruta, caso.ids_vehiculos)
    with pytest.raises(ValueError, match="columnas incompatibles"):
        registro.registrar(ejecucion.resumen(), InfoEntorno.recolectar())
    assert ruta.read_text(encoding="utf-8") == "otra_columna\nvalor\n"


def test_comparacion_calcula_aceleramiento_y_eficiencia(
    caso: CasoDistribucion, parametros: ParametrosEjecucion
) -> None:
    ejecucion = EjecucionSecuencial(caso, replace(parametros, dias=23))
    ejecutar_sin_gui(ejecucion)
    secuencial = ejecucion.resumen()
    paralelo = replace(
        secuencial, modo=ModoEjecucion.MULTIPROCESO, trabajadores=2,
        segundos=secuencial.segundos / 2,
    )
    comparacion = ComparacionModos()
    comparacion.registrar(secuencial)
    comparacion.registrar(paralelo)
    filas = comparacion.filas()
    assert len(filas) == 2
    assert filas[0].modo is ModoEjecucion.SECUENCIAL
    assert filas[1].aceleramiento == pytest.approx(2)
    assert filas[1].eficiencia == pytest.approx(1)
    assert filas[1].acumulador_identico is True
    comparacion.registrar(replace(paralelo, estado=EstadoEjecucion.FALLIDA))
    assert comparacion.filas() == filas


def test_texto_de_trabajadores_en_singular_plural_y_secuencial() -> None:
    assert [texto_trabajadores(p) for p in (0, 1, 2)] == [
        "sin trabajadores", "1 trabajador", "2 trabajadores",
    ]
