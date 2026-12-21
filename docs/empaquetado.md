# Empaquetado de Tinta Studio para Windows

Este documento describe cómo generar la distribución empaquetada de **Tinta Studio** en Windows usando **PyInstaller** en modo carpeta (`COLLECT`).

## 1. Requisitos previos

1. Usar un **entorno virtual limpio** (por ejemplo `.venv-build`) instalado con `requirements.txt` **e instalar `rapidocr-onnxruntime` aparte con `--no-deps`**, para evitar que `pip` instale `opencv-python` (versión completa con Qt5) encima de `opencv-python-headless` (ambos comparten la carpeta `cv2/`):
   ```powershell
   python -m venv .venv-build
   .\.venv-build\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv-build\Scripts\python.exe -m pip install --no-deps "rapidocr-onnxruntime>=1.2.0"
   ```
2. Verificar que **solo** esté instalado `opencv-python-headless` (sin `opencv-python`, para evitar duplicar Qt5/FFmpeg junto a PySide6):
   ```powershell
   .\.venv-build\Scripts\python.exe -m pip list | Select-String "opencv"
   ```
3. Instalar **PyInstaller ≥ 6.11** (compatible con Python 3.13) en el entorno de compilación:
   ```powershell
   .\.venv-build\Scripts\python.exe -m pip install "pyinstaller>=6.11"
   ```
4. Instalar **Inno Setup 6.3 o superior** (`https://jrsoftware.org/isdl.php`) para generar el instalador `Setup.exe`.

## 2. Generación del paquete y del instalador

Ejecutar desde la raíz del proyecto (`tinta-studio/`):

```powershell
.\scripts\build_windows.ps1
```

Este script crea `.venv-build` si no existe, compila `tinta.spec` con PyInstaller (`dist/Tinta Studio/`) y genera el instalador único `dist/instalador/TintaStudio-1.0.0-Setup.exe` con Inno Setup 6 (`-SoloCarpeta` omite el instalador).

> **Nota legal (Qt / PySide6 LGPL-3.0):** `tinta.spec` usa modo **carpeta** (`COLLECT`) y no `--onefile` para permitir al usuario final sustituir las bibliotecas dinámicas de Qt/PySide6 conforme a la licencia LGPL-3.0. Además incluye `LICENSE`, `licenses/` y `docs/manual/` dentro del paquete (`sys._MEIPASS`).
>
> **Nota antivirus (`upx=False`):** UPX está desactivado en `EXE` y `COLLECT` para evitar falsos positivos de antivirus y posibles corrupciones de DLL de Qt.
>
> **Nota para futuro MSIX (Microsoft Store):** para la revisión gramatical opcional en línea (`LanguageTool`) se deberá declarar la capacidad `internetClient` en el manifiesto MSIX.

## 3. Verificación en una máquina Windows sin Python

Instalar desde `dist/instalador/TintaStudio-1.0.0-Setup.exe` en Windows Sandbox o en un equipo Windows limpio sin Python instalado y comprobar:

1. **Inicio y doble clic en `.tinta`:** abrir `Tinta Studio` desde el menú Inicio y también haciendo **doble clic sobre un archivo `.tinta`** (comprobar que abre el manuscrito directamente sin pasar por el lanzador); crear un manuscrito nuevo, escribir texto, guardar y reabrirlo.
2. **Menú contextual en español:** hacer clic derecho en el editor y verificar que las acciones nativas salen en español (*Deshacer*, *Cortar*, *Copiar*…).
3. **Corrector ortográfico y gramatical:** activar el corrector y comprobar que subraya; activar la revisión gramatical en línea y verificar una revisión real contra LanguageTool por HTTPS desde el `.exe`.
4. **Temas persistentes:** importar un tema `.json`, reiniciar la aplicación y comprobar que se conserva.
5. **Exportación:** exportar a `.docx` y `.epub` y verificar que los archivos se abren correctamente.
6. **OCR:** en la versión **instalada**, abrir **Herramientas → Digitalizar cuaderno (OCR)…** y reconocer una foto real de un cuaderno.
7. **Manual:** abrir **Ayuda → Manual de usuario** y comprobar que se abre `docs/manual/index.html`.
8. **Acerca de y licencias:** abrir **Ayuda → Acerca de Tinta Studio…** y **Licencias de terceros…**, comprobando versión (`1.0.0`), autora, licencia MIT y textos completos de terceros.
9. **Desinstalación segura:** desinstalar desde **Configuración → Aplicaciones** y comprobar que los libros `.tinta`, respaldos `.zip` y `~/.tinta_studio` permanecen intactos.

## 4. Registro de tamaños finales

Generado ejecutando `.\scripts\build_windows.ps1`:

- Carpeta `dist/Tinta Studio/`: **394,87 MB**
- Instalador `dist/instalador/TintaStudio-1.0.0-Setup.exe`: **123,49 MB**
