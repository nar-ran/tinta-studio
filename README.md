<p align="center">
  <img src="assets/icons/app.png" alt="Logo de Tinta Studio" width="128">
</p>

<h1 align="center">Tinta Studio</h1>

<p align="center"><em>Un refugio para la creación literaria</em></p>

<p align="center">
  <img src="https://img.shields.io/badge/Versión-1.0.0-9A6B1E?style=for-the-badge" alt="Versión 1.0.0">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PySide6-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6 / Qt">
  <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge" alt="Windows 10 y 11">
  <img src="https://img.shields.io/badge/Licencia-MIT-blue?style=for-the-badge" alt="Licencia MIT">
</p>

**Tinta Studio** es una aplicación de escritorio para escribir, organizar y terminar libros. Funciona **sin conexión y sin cuentas**: cada libro es un único archivo `.tinta` que se guarda en tu computador.

<p align="center">
  <img src="docs/manual/img/02_manuscrito.png" alt="Ventana principal de Tinta Studio con un manuscrito abierto" width="900">
</p>

## Contenido

1. [Descargar](#descargar)
2. [Qué puedes hacer](#qué-puedes-hacer)
3. [Tus datos](#tus-datos)
4. [Documentación](#documentación)
5. [Para desarrolladores](#para-desarrolladores)
6. [Licencia](#licencia)

---

## Descargar

1. Descarga **`TintaStudio-1.0.0-Setup.exe`** desde [Releases](https://github.com/nar-ran/tinta-studio/releases).
2. Ábrelo y sigue el asistente. No necesitas instalar Python ni nada más.
3. Si Windows muestra «Windows protegió su PC», pulsa **Más información → Ejecutar de todas formas**. Aparece porque el programa todavía no tiene firma digital.

Requiere **Windows 10 u 11 de 64 bits**. Después de instalarlo, los archivos `.tinta` se abren con doble clic.

---

## Qué puedes hacer

Las funciones siguen el camino de un libro: escribirlo, revisarlo, construir su mundo, pasar a limpio tus cuadernos, publicarlo y darle a la app tu propio estilo.

### 1. Escribir

Una hoja de papel como la de un procesador de textos, pensada para novelas.

- Vista separada por páginas (A4, Carta…) o scroll continuo, con márgenes e interlineado configurables.
- Negrita, cursiva, alineación, estilos de párrafo, separador de escena `* * *`, raya de diálogo y comillas latinas.
- Una **fuente del libro** que se aplica a todo el manuscrito, títulos incluidos.
- Prólogo, capítulos numerados y epílogo; se reordenan arrastrándolos y cada uno tiene su estado (Borrador, Revisado, Final).
- Buscar y reemplazar, imágenes dentro del texto, papelera de capítulos y **modo Zen** (F11) para quedarte solo con la hoja.

### 2. Revisar y medir el avance

El panel derecho acompaña la escritura con información del capítulo y del libro.

- **Meta de palabras** según el tipo de obra (novela corta, novela, fantasía épica…) y avance del día.
- **Ritmo**: legibilidad (índice Fernández-Huerta) y tiempo de lectura.
- **Alertas** de palabras repetidas y muletillas.
- **Arcos narrativos**: incidente incitador, puntos de giro, clímax y resolución.
- **Diario** con tu racha de días y la franja horaria en la que más escribes.
- **Corrector ortográfico** y **sinónimos** en español e inglés, sin conexión.
- **Revisión gramatical opcional** con LanguageTool: viene apagada y solo envía texto cuando tú la pides (F7).

<p align="center">
  <img src="docs/manual/img/13_inspector_arcos.png" alt="Panel derecho con la meta, el ritmo, las alertas y los arcos narrativos" height="600">
</p>

### 3. Construir el mundo de la historia

La vista **Personajes** reúne a quienes aparecen en el libro y dónde ocurre todo.

- **Mapa interactivo** de personajes, lugares, facciones y objetos, conectados por sus relaciones.
- El mapa **cambia con cada capítulo**: muestra quién aparece, qué vínculos existen en ese momento y si alguien está vivo, fallecido o desaparecido.
- **Fichas** con rol, alias, rasgos, motivación, primera y última aparición, y aviso de **personajes olvidados**.
- **Línea de tiempo** con la fecha de cada capítulo, orden cronológico propio (para flashbacks) e hitos.
- Roles, tipos de vínculo y tipos de sección personalizables en la plantilla del proyecto.

<p align="center">
  <img src="docs/manual/img/04_personajes_mapa.png" alt="Mapa de personajes con sus relaciones y la ficha del personaje seleccionado" width="900">
</p>

### 4. Pasar a limpio tus cuadernos

Toma una foto de lo que escribiste a mano y conviértela en texto **sin conexión** (OCR con RapidOCR).

- Vista previa con las líneas detectadas y ajuste de contraste.
- Las palabras dudosas se marcan para revisarlas.
- El texto se inserta en el cursor, al final del capítulo o en un capítulo nuevo.

<p align="center">
  <img src="docs/manual/img/10_ocr.png" alt="Ventana de OCR con la foto de un cuaderno y el texto reconocido" width="900">
</p>

### 5. Exportar

- **Word (`.docx`)** con estilos de título, portada formal opcional, numeración de páginas y encabezado.
- **ePub** para lectores electrónicos.
- Eliges tipografía, interlineado, márgenes y qué capítulos incluir, por ejemplo solo los que están en estado Final.

### 6. Personalizar el aspecto

Incluye los temas Tinta, Pergamino, Bosque nocturno y Alto contraste. En la [galería de temas](https://nar-ran.github.io/tinta-studio/temas/index.html) hay más, hechos por la comunidad: algunos cambian solo los colores y otros transforman toda la interfaz, incluso con imágenes. Se importan desde *Preferencias → Apariencia*.

<p align="center">
  <img src="docs/readme/temas.jpg" alt="Ocho temas de la comunidad aplicados a Tinta Studio" width="900">
</p>

---

## Tus datos

- Todo se guarda en tu archivo `.tinta`. Nada sale de tu computador, salvo que actives la revisión gramatical en línea.
- **Guardado automático** y **respaldos** en `.zip`. Restaurar un respaldo nunca sobrescribe tu libro: crea una copia `_restaurado`.
- Antes de actualizar el formato de un libro antiguo, la app hace un respaldo automático.
- Desinstalar la app no borra tus libros, respaldos ni temas.

---

## Documentación

- [Manual de usuario](https://nar-ran.github.io/tinta-studio/manual/index.html): guía paso a paso de cada pantalla y preguntas frecuentes.
- [Galería de temas](https://nar-ran.github.io/tinta-studio/temas/index.html): descarga temas o envía el tuyo.
- [Reportar un problema o sugerir una mejora](https://github.com/nar-ran/tinta-studio/issues).

---

## Para desarrolladores

### Tecnologías

| Área | Herramienta |
| :--- | :--- |
| Lenguaje | [Python](https://www.python.org/) 3.13 |
| Interfaz | [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6), temas JSON y QSS, iconos de [QtAwesome](https://github.com/spyder-ide/qtawesome) |
| Datos | [SQLite](https://www.sqlite.org/), un archivo `.tinta` por libro |
| Mapa de personajes | [NetworkX](https://networkx.org/) |
| OCR | [RapidOCR](https://github.com/RapidAI/RapidOCR) con [ONNX Runtime](https://onnxruntime.ai/) y [OpenCV](https://opencv.org/) |
| Ortografía | [spylls](https://github.com/zverok/spylls) (Hunspell) con diccionarios es_ES y en_US |
| Exportación | [python-docx](https://python-docx.readthedocs.io/) para Word y un generador ePub propio |
| Gramática (opcional) | API pública de [LanguageTool](https://languagetool.org/) |
| Pruebas | [pytest](https://pytest.org/) y [pytest-qt](https://pytest-qt.readthedocs.io/) |
| Empaquetado | [PyInstaller](https://pyinstaller.org/) e [Inno Setup](https://jrsoftware.org/isinfo.php) |

### Ejecutar desde el código

```powershell
git clone https://github.com/nar-ran/tinta-studio.git
cd tinta-studio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install --no-deps "rapidocr-onnxruntime>=1.2.0"
pip install -r requirements-dev.txt
python main.py
```

RapidOCR se instala con `--no-deps` para que no instale `opencv-python` encima de `opencv-python-headless`.

### Pruebas

```bash
pytest
```

### Compilar el instalador

Requiere Windows e [Inno Setup 6](https://jrsoftware.org/isdl.php):

```powershell
.\scripts\build_windows.ps1
```

El script compila con PyInstaller en un entorno limpio, comprueba el ejecutable con una autoprueba y genera `dist\instalador\TintaStudio-<versión>-Setup.exe`. Más detalles en [`docs/empaquetado.md`](docs/empaquetado.md).

### Estructura del proyecto

```text
tinta-studio/
├── assets/          # Iconos, diccionarios, modelos y muestra de OCR, sinónimos
├── docs/            # Manual, sitio web, galería de temas y guía de empaquetado
├── installer/       # Script de Inno Setup
├── licenses/        # Licencias de los componentes de terceros
├── locales/         # Plantillas de traducción
├── scripts/         # build_windows.ps1
├── src/
│   ├── core/        # Lógica: modelo, temas, exportación, grafo, análisis, OCR, ortografía
│   ├── database/    # Conexión SQLite, migraciones y repositorio
│   └── ui/          # Ventanas, diálogos y widgets
├── tests/           # Pruebas automatizadas
├── main.py          # Punto de entrada
└── tinta.spec       # Configuración de PyInstaller
```

### Formato del archivo `.tinta`

Cada libro es una base de datos **SQLite 3** con `PRAGMA application_id = 1414090324` (`TINT`), claves foráneas activas, modo `WAL` y migraciones versionadas con `PRAGMA user_version`.

| Tabla | Contenido |
| :--- | :--- |
| `proyecto` | Título, autor o seudónimo, género y meta de palabras. |
| `documento` | Capítulos, prólogo, epílogo y secciones: título, contenido, notas, orden, estado y fecha de envío a la papelera. |
| `recurso` | Imágenes insertadas en el texto. |
| `personajes` | Personajes, lugares, facciones, objetos e hitos: categoría, rol, alias, atributos, estados por capítulo y posición en el mapa. |
| `relaciones_personajes` | Vínculos entre elementos del mapa: tipo, capítulo en que surgen, fuerza y notas. |
| `menciones` | Apariciones de cada personaje por capítulo (caché). |
| `catalogo` | Plantilla del proyecto: roles, tipos de vínculo y tipos de sección. |
| `diario` | Palabras al empezar y al terminar cada día, y franja horaria de escritura. |
| `configuracion` | Preferencias del libro (fuente, página, estructura, cronología…) en formato clave-valor. |

---

## Licencia

Tinta Studio se distribuye bajo la licencia [MIT](LICENSE): puedes usarlo, modificarlo y compartirlo libremente.

Los componentes de terceros (Qt/PySide6, RapidOCR, OpenCV, diccionarios, iconos y demás) conservan sus propias licencias. Están en la carpeta [`licenses/`](licenses) y en *Ayuda → Acerca de Tinta Studio…* dentro de la app.

Copyright (c) 2026 [nar-ran (Nikol)](https://github.com/nar-ran)
