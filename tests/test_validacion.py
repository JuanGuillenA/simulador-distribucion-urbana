"""Prueba 8 · Validación del JSON y de las entradas de la GUI.

Cada error debe ser del tipo correcto e indicar el campo, para que la GUI
muestre un mensaje comprensible.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import pytest

from distribucion.configuracion import (
    ETIQUETAS_PARAMETROS,
    CasoDistribucion,
    ErrorArchivoCaso,
    ErrorFormatoJSON,
    ErrorParametro,
    ErrorValidacionCaso,
    ParametrosEjecucion,
    hora_a_minutos,
    minutos_a_hora,
)

Modificador = Callable[[dict[str, Any]], None]


def _validar(datos: dict[str, Any], modificar: Modificador) -> ErrorValidacionCaso:
    modificar(datos)
    with pytest.raises(ErrorValidacionCaso) as info:
        CasoDistribucion.desde_dict(datos)
    return info.value


# --------------------------------------------------------------------------
# JSON válido
# --------------------------------------------------------------------------


def test_json_original_es_valido(caso: CasoDistribucion) -> None:
    assert (caso.minuto_salida, caso.minuto_limite) == (480, 720)
    assert caso.ids_vehiculos == ("V1", "V2")
    assert caso.numero_vehiculos == 2
    assert caso.entregas_por_dia == 12
    assert [len(ruta.paradas) for ruta in caso.rutas] == [6, 6]
    assert caso.rutas[1].paradas[0].cliente_id == "R07"
    assert caso.parametros_por_defecto() == ParametrosEjecucion(10_000, 2026, 2, 100, 0.1, 20)
    assert caso.ruta_archivo is not None and caso.ruta_archivo.endswith("caso_distribucion.json")


def test_a_dict_ida_y_vuelta(caso: CasoDistribucion, datos_caso: dict[str, Any]) -> None:
    assert caso.a_dict() == datos_caso
    assert json.loads(json.dumps(caso.a_dict())) == caso.a_dict()  # serializable
    copia = CasoDistribucion.desde_dict(caso.a_dict())
    assert copia == CasoDistribucion.desde_dict(datos_caso)


def test_json_con_bom_de_windows(tmp_path: Path, datos_caso: dict[str, Any]) -> None:
    ruta = tmp_path / "caso_bom.json"
    ruta.write_text(json.dumps(datos_caso), encoding="utf-8-sig")
    assert CasoDistribucion.desde_archivo(ruta).entregas_por_dia == 12


def test_descripcion_es_opcional(datos_caso: dict[str, Any]) -> None:
    del datos_caso["descripcion"]
    assert CasoDistribucion.desde_dict(datos_caso).descripcion == ""


# --------------------------------------------------------------------------
# Archivo y sintaxis
# --------------------------------------------------------------------------


def test_json_ausente(tmp_path: Path) -> None:
    with pytest.raises(ErrorArchivoCaso, match="no se encontró"):
        CasoDistribucion.desde_archivo(tmp_path / "no_existe.json")


def test_ruta_es_una_carpeta(tmp_path: Path) -> None:
    with pytest.raises(ErrorArchivoCaso):
        CasoDistribucion.desde_archivo(tmp_path)


def test_sintaxis_invalida(tmp_path: Path) -> None:
    ruta = tmp_path / "roto.json"
    ruta.write_text('{\n  "hora_salida": "08:00",,\n}', encoding="utf-8")
    with pytest.raises(ErrorFormatoJSON, match=r"línea 2"):
        CasoDistribucion.desde_archivo(ruta)


def test_raiz_no_es_objeto(tmp_path: Path) -> None:
    ruta = tmp_path / "lista.json"
    ruta.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ErrorValidacionCaso) as info:
        CasoDistribucion.desde_archivo(ruta)
    assert info.value.campo == "(raíz)"


# --------------------------------------------------------------------------
# Estructura, tipos y rangos (el error indica el campo)
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "clave",
    ["hora_salida", "hora_limite", "descarga_min_minutos", "descarga_max_minutos",
     "probabilidad_incidente", "demora_incidente_minutos", "costo_vehiculo_usd",
     "penalizacion_entrega_tardia_usd", "meta_jornadas_puntuales", "dias", "semilla_base",
     "trabajadores", "tamano_lote", "rutas"],
)
def test_clave_faltante(datos_caso: dict[str, Any], clave: str) -> None:
    error = _validar(datos_caso, lambda d: d.pop(clave))
    assert error.campo == clave
    assert "falta" in error.mensaje


@pytest.mark.parametrize(
    ("modificar", "campo"),
    [
        (lambda d: d["rutas"][0]["paradas"][1].pop("viaje_max_minutos"),
         "rutas[0].paradas[1].viaje_max_minutos"),
        (lambda d: d["rutas"][1].pop("vehiculo_id"), "rutas[1].vehiculo_id"),
        (lambda d: d["rutas"][1]["paradas"][3].pop("cliente_id"),
         "rutas[1].paradas[3].cliente_id"),
    ],
)
def test_clave_faltante_anidada(datos_caso: dict[str, Any], modificar: Modificador,
                                campo: str) -> None:
    assert _validar(datos_caso, modificar).campo == campo


def test_minimo_mayor_que_maximo_en_descarga(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d.update(descarga_min_minutos=25))
    assert error.campo == "descarga_min_minutos"
    assert "mínimo" in error.mensaje


def test_minimo_mayor_que_maximo_en_viaje(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d["rutas"][1]["paradas"][2].update(
        viaje_min_minutos=30))
    assert error.campo == "rutas[1].paradas[2].viaje_min_minutos"


@pytest.mark.parametrize("valor", [1.5, -0.1, "0.1", True, None, float("nan")])
def test_probabilidad_fuera_de_rango_o_tipo(datos_caso: dict[str, Any], valor: Any) -> None:
    error = _validar(datos_caso, lambda d: d.update(probabilidad_incidente=valor))
    assert error.campo == "probabilidad_incidente"


@pytest.mark.parametrize("valor", [1.01, -0.5])
def test_meta_fuera_de_rango(datos_caso: dict[str, Any], valor: float) -> None:
    error = _validar(datos_caso, lambda d: d.update(meta_jornadas_puntuales=valor))
    assert error.campo == "meta_jornadas_puntuales"


def test_ruta_sin_paradas(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d["rutas"][0].update(paradas=[]))
    assert error.campo == "rutas[0].paradas"


def test_sin_rutas(datos_caso: dict[str, Any]) -> None:
    assert _validar(datos_caso, lambda d: d.update(rutas=[])).campo == "rutas"


def test_cliente_duplicado(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d["rutas"][1]["paradas"][0].update(cliente_id="R01"))
    assert error.campo == "rutas[1].paradas[0].cliente_id"
    assert "repetido" in error.mensaje


def test_vehiculo_duplicado(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d["rutas"][1].update(vehiculo_id="V1"))
    assert error.campo == "rutas[1].vehiculo_id"


def test_cadena_de_origenes_rota(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d["rutas"][0]["paradas"][2].update(origen_id="R07"))
    assert error.campo == "rutas[0].paradas[2].origen_id"


@pytest.mark.parametrize("hora", ["25:00", "8:00", "08:60", "08h00", "", 800])
def test_hora_invalida(datos_caso: dict[str, Any], hora: Any) -> None:
    assert _validar(datos_caso, lambda d: d.update(hora_salida=hora)).campo == "hora_salida"


@pytest.mark.parametrize("hora_limite", ["08:00", "07:59"])
def test_limite_no_posterior_a_salida(datos_caso: dict[str, Any], hora_limite: str) -> None:
    error = _validar(datos_caso, lambda d: d.update(hora_limite=hora_limite))
    assert error.campo == "hora_limite"


@pytest.mark.parametrize(
    ("clave", "valor"),
    [("dias", 0), ("dias", 1.5), ("dias", True), ("dias", "10000"), ("semilla_base", -1),
     ("trabajadores", 0), ("tamano_lote", 0), ("demora_incidente_minutos", -1),
     ("costo_vehiculo_usd", -60), ("penalizacion_entrega_tardia_usd", 15.5)],
)
def test_entero_invalido(datos_caso: dict[str, Any], clave: str, valor: Any) -> None:
    assert _validar(datos_caso, lambda d: d.update({clave: valor})).campo == clave


def test_viaje_negativo(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d["rutas"][0]["paradas"][0].update(
        viaje_min_minutos=-5))
    assert error.campo == "rutas[0].paradas[0].viaje_min_minutos"


def test_error_muestra_campo_y_mensaje(datos_caso: dict[str, Any]) -> None:
    error = _validar(datos_caso, lambda d: d.update(descarga_min_minutos=25))
    assert str(error).startswith("descarga_min_minutos: ")


# --------------------------------------------------------------------------
# Horas
# --------------------------------------------------------------------------


def test_conversion_de_horas() -> None:
    assert hora_a_minutos("08:00") == 480
    assert hora_a_minutos("12:00") == 720
    assert hora_a_minutos("23:59") == 1439
    assert minutos_a_hora(480) == "08:00"
    assert minutos_a_hora(740) == "12:20"
    assert minutos_a_hora(1500) == "25:00"
    with pytest.raises(ValueError):
        minutos_a_hora(-1)


# --------------------------------------------------------------------------
# Parámetros de la GUI
# --------------------------------------------------------------------------

TEXTOS_VALIDOS: dict[str, str] = {
    "dias": "10000", "semilla": "2026", "trabajadores": "2", "tamano_lote": "100",
    "probabilidad": "0.10", "demora": "20",
}


def test_parametros_validos() -> None:
    params = ParametrosEjecucion.desde_textos(**TEXTOS_VALIDOS)
    assert params == ParametrosEjecucion(10_000, 2026, 2, 100, 0.10, 20)
    assert isinstance(params.probabilidad, float)


@pytest.mark.parametrize("texto", ["0,10", "0.10", " 0,1 ", "0.1"])
def test_probabilidad_con_coma_o_punto(texto: str) -> None:
    params = ParametrosEjecucion.desde_textos(**{**TEXTOS_VALIDOS, "probabilidad": texto})
    assert params.probabilidad == 0.10


@pytest.mark.parametrize("texto", ["0", "1", "1,0", "0.0"])
def test_probabilidad_en_los_extremos(texto: str) -> None:
    params = ParametrosEjecucion.desde_textos(**{**TEXTOS_VALIDOS, "probabilidad": texto})
    assert params.probabilidad in (0.0, 1.0)


def test_espacios_se_ignoran() -> None:
    params = ParametrosEjecucion.desde_textos(**{**TEXTOS_VALIDOS, "dias": "  23 "})
    assert params.dias == 23


def test_trabajadores_no_aplica_en_secuencial() -> None:
    params = ParametrosEjecucion.desde_textos(**{**TEXTOS_VALIDOS, "trabajadores": None})
    assert params.trabajadores == 0


@pytest.mark.parametrize(
    ("campo", "texto"),
    [
        ("dias", "0"), ("dias", "-5"), ("dias", "abc"), ("dias", "1.5"), ("dias", ""),
        ("dias", "1e3"),
        ("semilla", "-1"), ("semilla", "2,5"), ("semilla", " "),
        ("trabajadores", "0"), ("trabajadores", "dos"), ("trabajadores", "1.0"),
        ("tamano_lote", "0"), ("tamano_lote", "x"),
        ("probabilidad", "1.5"), ("probabilidad", "-0.1"), ("probabilidad", "abc"),
        ("probabilidad", "nan"), ("probabilidad", "inf"), ("probabilidad", ""),
        ("probabilidad", "0,1,0"), ("probabilidad", "10%"),
        ("demora", "-1"), ("demora", "2.5"), ("demora", "veinte"),
    ],
)
def test_parametro_invalido_indica_el_campo(campo: str, texto: str) -> None:
    with pytest.raises(ErrorParametro) as info:
        ParametrosEjecucion.desde_textos(**{**TEXTOS_VALIDOS, campo: texto})
    etiqueta = ETIQUETAS_PARAMETROS[campo]
    assert info.value.campo == etiqueta
    assert str(info.value).startswith(f"{etiqueta}: ")


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("dias", True), ("dias", 0), ("semilla", -1), ("trabajadores", -1),
     ("tamano_lote", 2.0), ("probabilidad", float("nan")), ("probabilidad", 2),
     ("probabilidad", True), ("demora", -3)],
)
def test_construccion_directa_tambien_valida(campo: str, valor: Any) -> None:
    valores = {"dias": 10, "semilla": 0, "trabajadores": 1, "tamano_lote": 5,
               "probabilidad": 0.5, "demora": 0}
    with pytest.raises(ErrorParametro) as info:
        ParametrosEjecucion(**{**valores, campo: valor})
    assert info.value.campo == ETIQUETAS_PARAMETROS[campo]


def test_parametros_a_dict_ida_y_vuelta() -> None:
    params = ParametrosEjecucion(23, 2026, 2, 10, 0.1, 20)
    assert ParametrosEjecucion.desde_dict(params.a_dict()) == params
    datos = params.a_dict()
    del datos["demora"]
    with pytest.raises(ErrorParametro):
        ParametrosEjecucion.desde_dict(datos)


def test_clave_comparacion_ignora_trabajadores() -> None:
    uno = ParametrosEjecucion(10_000, 2026, 1, 100, 0.1, 20)
    dos = ParametrosEjecucion(10_000, 2026, 2, 100, 0.1, 20)
    secuencial = ParametrosEjecucion(10_000, 2026, 0, 100, 0.1, 20)
    assert uno.clave_comparacion() == dos.clave_comparacion() == secuencial.clave_comparacion()
    assert ParametrosEjecucion(10_000, 2027, 1, 100, 0.1, 20).clave_comparacion() != (
        uno.clave_comparacion()
    )
