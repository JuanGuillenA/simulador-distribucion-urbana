# Diagramas

El primer diagrama muestra las clases que simulan y coordinan. El segundo, la interfaz y el
registro de experimentos. El tercero, los mensajes entre procesos. GitHub los dibuja
directamente. Solo aparecen los atributos y métodos principales de cada clase.

## 1. Simulación y coordinación

```mermaid
classDiagram
    direction TB

    class CasoDistribucion {
        +minuto_salida: int
        +minuto_limite: int
        +costo_vehiculo_usd: int
        +meta_jornadas_puntuales: float
        +rutas: tuple~Ruta~
        +desde_archivo(ruta)$ CasoDistribucion
        +desde_dict(datos)$ CasoDistribucion
        +a_dict() dict
        +parametros_por_defecto() ParametrosEjecucion
    }
    class Ruta {
        +vehiculo_id: str
        +paradas: tuple~Parada~
    }
    class Parada {
        +cliente_id: str
        +origen_id: str
        +viaje_min_minutos: int
        +viaje_max_minutos: int
    }
    class ParametrosEjecucion {
        +dias: int
        +semilla: int
        +trabajadores: int
        +tamano_lote: int
        +probabilidad: float
        +demora: int
        +desde_textos(...)$ ParametrosEjecucion
        +clave_comparacion() tuple
    }
    class SimuladorJornada {
        +simular(id_dia, rng, detallado) ResultadoJornada
    }
    class ResultadoJornada {
        +id_dia: int
        +entregas_puntuales: int
        +entregas_tardias: int
        +suma_retraso_min: int
        +costo_usd: int
        +completamente_puntual: bool
    }
    class AcumuladorResultados {
        +dias: int
        +jornadas_puntuales: int
        +suma_costo_usd: int
        +suma_ids: int
        +agregar(jornada)
        +combinar(otro)
        +a_dict() dict
        +desde_dict(datos)$ AcumuladorResultados
    }
    class AcumuladorVehiculo {
        +puntuales: int
        +tardias: int
        +suma_retraso_min: int
    }
    class Indicadores {
        +pct_entregas_puntuales: float
        +pct_jornadas_puntuales: float
        +retraso_promedio_min: float
        +costo_promedio_usd: float
        +cumple_meta: bool
        +desde_acumulador(acumulador, caso, completada)$ Indicadores
    }
    class Lote {
        +id_lote: int
        +inicio: int
        +fin: int
        +a_mensaje() dict
    }
    class Ejecucion {
        <<abstract>>
        +estado: EstadoEjecucion
        +progreso: float
        +segundos: float
        +iniciar()*
        +sondear()* bool
        +cancelar()*
        +cerrar(timeout)* list~int~
        +resumen() ResumenEjecucion
    }
    class EjecucionSecuencial
    class EjecucionMultiproceso {
        +pids: list~int~
        +monitor: MonitorProcesos
        -_despachar()
        -_drenar_resultados()
        -_vigilar_procesos()
        -_detener_por_error(motivo)
        -_finalizar()
    }
    class trabajador_main {
        <<function>>
        procesa lotes en otro proceso
    }
    class MonitorProcesos {
        +procesar_mensaje(mensaje)
        +resumen() ResumenGantt
        +exportar_lotes_csv(ruta)
    }
    class EstadoTrabajador {
        +pid: int
        +estado: str
        +lotes_completados: int
        +exitcode: int
    }
    class RegistroLote {
        +id_lote: int
        +trabajador: int
        +t_inicio: float
        +t_fin: float
    }

    CasoDistribucion "1" *-- "1..*" Ruta
    Ruta "1" *-- "1..*" Parada
    SimuladorJornada --> CasoDistribucion
    SimuladorJornada --> ParametrosEjecucion
    SimuladorJornada ..> ResultadoJornada : crea
    AcumuladorResultados ..> ResultadoJornada : suma
    AcumuladorResultados "1" *-- "1..*" AcumuladorVehiculo
    Indicadores ..> AcumuladorResultados : calcula con
    Ejecucion --> CasoDistribucion
    Ejecucion --> ParametrosEjecucion
    Ejecucion *-- AcumuladorResultados
    Ejecucion <|-- EjecucionSecuencial
    Ejecucion <|-- EjecucionMultiproceso
    EjecucionSecuencial *-- Lote
    EjecucionSecuencial *-- SimuladorJornada
    EjecucionMultiproceso *-- Lote
    EjecucionMultiproceso *-- MonitorProcesos
    EjecucionMultiproceso ..> trabajador_main : lanza con Process
    trabajador_main ..> SimuladorJornada : usa
    trabajador_main ..> AcumuladorResultados : uno por lote
    MonitorProcesos *-- EstadoTrabajador
    MonitorProcesos *-- RegistroLote
```

`EjecucionSecuencial` y `trabajador_main` usan la misma clase `SimuladorJornada`. Por eso los dos
modos aplican las mismas reglas.

## 2. Interfaz y registro

```mermaid
classDiagram
    direction TB

    class AplicacionDistribucion {
        +cargar_json(ruta) bool
        +iniciar_ejecucion(modo)
        +cancelar_ejecucion()
        +mostrar_vista(clave)
        -_sondear()
        -_al_terminar()
        -_al_cerrar_ventana()
    }
    class PanelParametros {
        +leer_textos() dict
        +habilitar(activo)
    }
    class PanelControles {
        +establecer_en_curso(en_curso)
    }
    class PanelProgreso {
        +actualizar(...)
    }
    class PanelResultados {
        +mostrar(resumen, caso)
    }
    class TarjetaTardias
    class PanelMonitor {
        +actualizar(monitor, t_actual)
    }
    class PanelGantt {
        +mostrar(figura, resumen, monitor)
        +guardar_png()
    }
    class PanelComparacion {
        +mostrar(filas)
    }
    class PanelRegistro {
        +agregar(lineas)
    }
    class ComparacionModos {
        +registrar(resumen)
        +filas() list~FilaComparacion~
    }
    class RegistroExperimentos {
        +registrar(resumen, entorno) dict
        +leer() list~dict~
    }
    class InfoEntorno {
        +recolectar()$ InfoEntorno
        +guardar_json(ruta)
    }
    class ResumenEjecucion {
        +modo: ModoEjecucion
        +estado: EstadoEjecucion
        +segundos: float
        +acumulador: AcumuladorResultados
        +indicadores: Indicadores
    }
    class Ejecucion {
        <<abstract>>
    }

    AplicacionDistribucion *-- PanelParametros
    AplicacionDistribucion *-- PanelControles
    AplicacionDistribucion *-- PanelProgreso
    AplicacionDistribucion *-- PanelResultados
    AplicacionDistribucion *-- PanelMonitor
    AplicacionDistribucion *-- PanelGantt
    AplicacionDistribucion *-- PanelComparacion
    AplicacionDistribucion *-- PanelRegistro
    PanelResultados *-- TarjetaTardias
    AplicacionDistribucion --> Ejecucion : sondea con after()
    AplicacionDistribucion *-- ComparacionModos
    AplicacionDistribucion *-- RegistroExperimentos
    AplicacionDistribucion ..> InfoEntorno
    Ejecucion ..> ResumenEjecucion : crea
    ComparacionModos ..> ResumenEjecucion
    RegistroExperimentos ..> ResumenEjecucion
```

La ventana solo conoce la interfaz común `Ejecucion`. Ninguna clase de la simulación importa
Tkinter.

## 3. Flujo de procesos y mensajes

```mermaid
sequenceDiagram
    autonumber
    participant G as Ventana (Tk)
    participant C as EjecucionMultiproceso
    participant T as Cola de tareas
    participant W as Trabajadores (p procesos)
    participant R as Cola de resultados

    G->>C: iniciar()
    Note over C: empieza el cronómetro
    C->>W: Process.start() con spawn
    W->>R: listo (PID)

    loop cada 20 ms, con after()
        G->>C: sondear()
        C->>T: lotes (id, inicio, fin)
        T-->>W: get()
        W->>R: lote_inicio
        Note over W: simula cada día y consulta el Event entre días
        W->>R: lote_fin (totales del lote)
        R-->>C: get_nowait()
        Note over C: verifica el lote, consolida y revisa los procesos
        C-->>G: progreso
    end

    alt termina normalmente
        C->>T: un centinela por trabajador
    else el usuario cancela
        G->>C: cancelar()
        C->>W: Event.set()
        C->>T: un centinela por trabajador
        W->>R: lote_fin parcial (solo días completos)
    else falla un trabajador
        W->>R: error (traceback), o termina sin avisar
        Note over C: lo detecta por el mensaje o por el exitcode
        C->>W: Event.set() si es seguro
        C->>T: un centinela por trabajador
    end

    W->>R: salida (lotes, días, motivo)
    R-->>C: vacía la cola
    C->>W: join() y lectura de exitcode
    C->>T: close() y join_thread()
    C->>R: close() y join_thread()
    Note over C: se detiene el cronómetro
    C-->>G: completada, cancelada o fallida
```
