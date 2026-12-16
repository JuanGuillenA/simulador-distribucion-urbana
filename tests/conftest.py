"""Fixtures compartidos: el caso original de la guía y sus parámetros por defecto."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from distribucion.configuracion import CasoDistribucion, ParametrosEjecucion

RUTA_CASO = Path(__file__).resolve().parent.parent / "caso_distribucion.json"


@pytest.fixture
def datos_caso() -> dict[str, Any]:
    """El JSON original como diccionario (copia nueva en cada prueba, se puede modificar)."""
    return json.loads(RUTA_CASO.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def caso() -> CasoDistribucion:
    """El caso original validado (inmutable)."""
    return CasoDistribucion.desde_archivo(RUTA_CASO)


@pytest.fixture(scope="session")
def parametros(caso: CasoDistribucion) -> ParametrosEjecucion:
    """Parámetros por defecto del JSON: 10 000 días, semilla 2026, p = 0,10, demora 20."""
    return caso.parametros_por_defecto()
