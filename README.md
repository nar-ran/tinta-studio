# Tinta Studio

Entorno de escritura literaria y mapeo narrativo de personajes construido con Python y PySide6.

## Requisitos

- Python 3.11+
- Windows, macOS o Linux

## Instalación

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install --no-deps "rapidocr-onnxruntime>=1.2.0"
```
*(Se instala `rapidocr-onnxruntime` con `--no-deps` para evitar que arrastre `opencv-python` encima de `opencv-python-headless`.)*

Para desarrollo y pruebas:

```bash
pip install -r requirements-dev.txt
```

## Ejecución

```bash
python main.py
```

## Pruebas y verificación

```bash
pytest -v
ruff check src tests
```

## Estructura de carpetas

```text
tinta-studio/
├── assets/                 # Iconos, SVGs y diccionario local de sinónimos
├── locales/                # Plantillas de traducción (.ts)
├── src/
│   ├── core/               # Lógica de negocio (modelo, temas, exportación, grafo, análisis)
│   ├── database/           # Conexión SQLite, migraciones versionadas y repositorio
│   └── ui/                 # Ventanas, diálogos y widgets Qt
├── tests/                  # Suite de pruebas automatizadas (pytest / pytest-qt)
├── main.py                 # Punto de entrada de la aplicación
├── pyproject.toml          # Configuración de ruff y pytest
└── tinta.spec              # Script de empaquetado con PyInstaller
```

## Formato del archivo `.tinta`

Cada proyecto se almacena en un archivo **SQLite 3** autocontenido (`.tinta`) con `PRAGMA application_id = 1414090324` (`TINT`), `PRAGMA foreign_keys = ON`, `journal_mode = WAL` y migraciones versionadas mediante `PRAGMA user_version`:

- `proyecto`: metadatos de la obra (`id`, `titulo`, `autor`, `genero`, `meta_palabras`, `creado_en`).
- `documento`: capítulos, prólogos y epílogos (`id`, `tipo`, `titulo`, `contenido`, `notas`, `orden`, `eliminado_en`).
- `recurso`: imágenes embebidas dentro del proyecto (`id`, `nombre`, `mime`, `datos`).
- `configuracion`: preferencias tipográficas, idioma de corrección y configuración de página.
- `personajes` y `relaciones_personajes`: nodos y múltiples aristas evolutivas del grafo narrativo.
- `diario`: registro diario de palabras y franjas horarias de escritura.
