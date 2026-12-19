"""Análisis de experimentos con un CSV inventado: aquí los tiempos no son mediciones."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from analisis.resumen_experimentos import (
    MODOS_EXPERIMENTO, REPETICIONES, TAMANOS_EXPERIMENTO, calcular_desglose, calcular_resumen,
    filtrar_experimentales, leer_experimentos, main, verificar_entorno, verificar_indicadores,
    verificar_repeticiones,
)
from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion
from distribucion.experimentos import RegistroExperimentos

#: Tiempos de ejemplo por (modo, trabajadores), elegidos para dar S y E exactos.
TIEMPOS = {
    ("secuencial", 0): (4.0, 3.0, 5.0),  # promedio 4
    ("multiproceso", 1): (5.0, 5.0, 5.0),  # S = 0,8: más lento que el secuencial
    ("multiproceso", 2): (2.0, 2.5, 3.0),  # S = 1,6; E = 0,8
}


def _filas(caso: CasoDistribucion) -> list[dict[str, str]]:
    columnas = RegistroExperimentos(Path("sin_usar.csv"), caso.ids_vehiculos).columnas()
    filas = []
    for tamano in TAMANOS_EXPERIMENTO:
        for modo, trabajadores in MODOS_EXPERIMENTO:
            for i in range(REPETICIONES):
                fila = dict.fromkeys(columnas, "0")
                fila.update({
                    "id_ejecucion": f"{tamano}-{modo}-{trabajadores}-{i + 1}",
                    "tamano": str(tamano), "modo": modo, "trabajadores": str(trabajadores),
                    "lote": "100", "semilla": "2026", "probabilidad": "0.1", "demora": "20",
                    "repeticion": str(i + 1), "dias_completados": str(tamano),
                    "segundos": str(TIEMPOS[modo, trabajadores][i]), "estado": "completada",
                    "entregas_puntuales": str(tamano * 11), "entregas_tardias": str(tamano),
                    "cumple_meta": "False", "python": "3.14.11", "tk": "9.1",
                    "arranque_promedio_s": "0.5" if trabajadores else "",
                    "utilizacion_promedio": "0.6" if trabajadores else "",
                })
                filas.append(fila)
    return filas


def _escribir(ruta: Path, filas: list[dict[str, str]]) -> None:
    with ruta.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)


def test_metricas_de_la_guia(caso: CasoDistribucion) -> None:
    resumen = {(f.tamano, f.modo, f.trabajadores): f for f in calcular_resumen(_filas(caso))}
    assert len(resumen) == 6
    secuencial = resumen[10_000, "secuencial", 0]
    assert secuencial.tiempos == (4.0, 3.0, 5.0)
    assert (secuencial.promedio, secuencial.minimo, secuencial.maximo) == (4.0, 3.0, 5.0)
    assert secuencial.rendimiento_dias_s == 2500
    assert secuencial.aceleramiento is None and secuencial.eficiencia is None
    # S < 1 es un resultado válido: no se asume que paralelizar acelera.
    assert resumen[10_000, "multiproceso", 1].aceleramiento == pytest.approx(0.8)
    assert resumen[100_000, "multiproceso", 2].aceleramiento == pytest.approx(1.6)
    assert resumen[100_000, "multiproceso", 2].eficiencia == pytest.approx(0.8)


def test_desglose_suma_el_tiempo_total(caso: CasoDistribucion) -> None:
    desgloses = calcular_desglose(_filas(caso))
    assert [(d.tamano, d.trabajadores) for d in desgloses] == [
        (10_000, 1), (10_000, 2), (100_000, 1), (100_000, 2),
    ]
    dos = desgloses[1]
    assert dos.arranque_s == pytest.approx(0.5)
    assert dos.computo_s == pytest.approx(1.5)
    assert dos.arranque_s + dos.computo_s + dos.coordinacion_s == pytest.approx(2.5)


@pytest.mark.parametrize("cambio", [
    {"estado": "cancelada"}, {"estado": "fallida"}, {"semilla": "7"}, {"lote": "1000"},
    {"probabilidad": "0.0"}, {"demora": "5"}, {"tamano": "23"}, {"trabajadores": "3"},
])
def test_filtro_descarta_lo_que_no_es_del_experimento(
    caso: CasoDistribucion, parametros: ParametrosEjecucion, cambio: dict[str, str]
) -> None:
    filas = _filas(caso)
    filas[-1].update(cambio)
    assert filtrar_experimentales(filas, parametros) == filas[:-1]


def test_repeticiones_faltantes_y_sobrantes(caso: CasoDistribucion) -> None:
    filas = _filas(caso)
    verificar_repeticiones(filas)
    with pytest.raises(ValueError, match=r"N = 100 000, Multiproceso, 2 trabajadores: 2 de 3"):
        verificar_repeticiones(filas[:-1])
    with pytest.raises(ValueError, match=r"Secuencial: 4 de 3 \(sobran 1"):
        verificar_repeticiones([*filas, {**filas[0], "repeticion": "4"}])


def test_detecta_indicadores_y_entornos_distintos(caso: CasoDistribucion) -> None:
    filas = _filas(caso)
    assert verificar_indicadores(filas) == {10_000: True, 100_000: True}
    verificar_entorno(filas)
    filas[-1]["V2_tardias"] = "1"
    assert verificar_indicadores(filas) == {10_000: True, 100_000: False}
    filas[0]["tk"] = "9.0"
    with pytest.raises(ValueError, match="entornos distintos"):
        verificar_entorno(filas)


def test_main_genera_tabla_y_graficas(
    caso: CasoDistribucion, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ruta = tmp_path / "experimentos.csv"
    _escribir(ruta, _filas(caso))
    assert main(["--csv", str(ruta), "--salida", str(tmp_path)]) == 0
    assert "18 ejecuciones válidas" in capsys.readouterr().out
    with (tmp_path / "resumen_tiempos.csv").open(newline="", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    assert len(filas) == 6
    assert [filas[0][f"t{i}_s"] for i in (1, 2, 3)] == ["4.0", "3.0", "5.0"]
    assert filas[0]["aceleramiento"] == "" and float(filas[2]["eficiencia"]) == 0.8
    texto = (tmp_path / "resumen_tiempos.md").read_text(encoding="utf-8")
    assert "| 100 000 | Multiproceso, 2 trabajadores | 2,000 | 2,500 | 3,000 | 2,500 |" in texto
    assert "coinciden en sus 9 ejecuciones" in texto
    assert {p.name for p in (tmp_path / "graficas").iterdir()} == {
        "tiempos.png", "aceleramiento.png", "eficiencia.png", "desglose.png",
    }


def test_main_sin_datos_suficientes_no_escribe_nada(
    caso: CasoDistribucion, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ruta = tmp_path / "experimentos.csv"
    assert main(["--csv", str(ruta), "--salida", str(tmp_path)]) == 1
    assert "no existe" in capsys.readouterr().err
    _escribir(ruta, _filas(caso)[:5])
    assert main(["--csv", str(ruta), "--salida", str(tmp_path)]) == 1
    assert "2 de 3" in capsys.readouterr().err
    assert [p.name for p in tmp_path.iterdir()] == ["experimentos.csv"]


def test_csv_sin_las_columnas_necesarias(tmp_path: Path) -> None:
    ruta = tmp_path / "experimentos.csv"
    ruta.write_text("tamano,modo\n10,secuencial\n", encoding="utf-8")
    with pytest.raises(ValueError, match="faltan columnas"):
        leer_experimentos(ruta)
