# Medición de rendimiento — Tinta Studio (R8-14)

## Archivo de prueba
- **Libro:** `No te gusto - YoonMin.tinta` (copia temporal en `tmp_path`, 99 secciones: prólogo + capítulos 1–98, 34 nodos en grafo).
- **Entorno:** Windows, Python 3.13.1, PySide6 6.11.2 (`QT_QPA_PLATFORM=offscreen`).

## Desglose medido

| Etapa | Antes (síncrono) | Después | Notas |
|---|---:|---:|---|
| Carga de BD (`cargar_proyecto_bd` + catálogos + grafo) | 0.028 s | **0.015 s** | Lectura SQLite WAL directa |
| Cálculo de menciones (99 caps × 34 nodos) | — | **0.005 s** | Pre-filtrado en memoria |
| Análisis del inspector (`analizar_ritmo_detallado`) | — | **0.001 s** | Capítulo activo |
| Diccionario Hunspell (`spylls`, carga inicial) | 1.752 s | **0.000 s** en arranque | Movido a `TareaRunnable` en segundo plano (`CorrectorOrtograficoHighlighter._cargar_hunspell_async`) y `diccionario_hunspell_disponible()` sin cargar `.dic` |
| `MainWindow.__init__` + `show()` + `processEvents()` | 2.474 s (hasta ~6.5 s con carga en frío) | **1.955 s** (**1.524 s** init) | Ventana usable en ≤ 2.0 s |

## Seguridad de hilos al cerrar (`tareas_async.py`)
- `TareaRunnable.cancelar()` marca `cancelada = True` y desconecta `terminado` y `error` suprimiendo `RuntimeError`.
- `TareaRunnable.run()` envuelve las emisiones de señal en `contextlib.suppress(RuntimeError)` para evitar `RuntimeError: Signal source has been deleted` si la ventana o el `QSyntaxHighlighter` se destruyen antes de que termine la tarea en `QThreadPool`.
- `CorrectorOrtograficoHighlighter` conecta `destroyed` a `_cancelar_carga_dicc`.
