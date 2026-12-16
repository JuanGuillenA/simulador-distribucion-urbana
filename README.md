# simulador-distribucion-urbana
Simulador Monte Carlo de cumplimiento y costos para operaciones de distribución urbana, con ejecución paralela por procesos y monitoreo de trabajadores en tiempo real.

## Requisitos (provisional; el README completo se escribe en la Fase 6)

- **Python 3.14.x**. Los dos integrantes usan la misma versión menor porque `randint` puede cambiar entre versiones de Python.
- **Tk** para ese Python. En macOS con Homebrew: `brew install python-tk@3.14`. En Windows viene con el instalador de python.org.

```bash
python3.14 -m venv .venv            # Windows: py -3.14 -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest -v
```
