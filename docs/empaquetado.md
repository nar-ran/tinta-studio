# Empaquetado de Tinta Studio para Windows

Este documento describe cómo generar la distribución empaquetada de **Tinta Studio** en Windows usando **PyInstaller** en modo carpeta (`COLLECT`).

## 1. Requisitos previos

1. Usar un **entorno virtual limpio** (por ejemplo `.venv-build`) instalado **solo** con `requirements.txt`, **sin** `requirements-dev.txt`, para que `pytest` ni herramientas de desarrollo entren al paquete:
   ```powershell
   python -m venv .venv-build
   .\.venv-build\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Verificar que **solo** esté instalado `opencv-python-headless` (sin `opencv-python`, para evitar duplicar Qt5/FFmpeg junto a PySide6):
   ```powershell
   .\.venv-build\Scripts\python.exe -m pip list | Select-String "opencv"
   ```
3. Instalar **PyInstaller ≥ 6.11** (compatible con Python 3.13) en el entorno de compilación:
   ```powershell
   .\.venv-build\Scripts\python.exe -m pip install "pyinstaller>=6.11"
   ```

## 2. Generación del ejecutable

Ejecutar desde la raíz del proyecto (`tinta-studio/`):

```powershell
.\.venv-build\Scripts\pyinstaller.exe --noconfirm tinta.spec
```

> **Nota legal (Qt / PySide6 LGPL-3.0):** `tinta.spec` usa modo **carpeta** (`COLLECT`) y no `--onefile` para permitir al usuario final sustituir las bibliotecas dinámicas de Qt/PySide6 conforme a la licencia LGPL-3.0. Además incluye `LICENSE`, `licenses/` y `docs/manual/` dentro del paquete (`sys._MEIPASS`).
>
> **Nota antivirus (`upx=False`):** UPX está desactivado en `EXE` y `COLLECT` para evitar falsos positivos de antivirus y posibles corrupciones de DLL de Qt.
>
> **Nota para futuro MSIX (Microsoft Store):** para la revisión gramatical opcional en línea (`LanguageTool`) se deberá declarar la capacidad `internetClient` en el manifiesto MSIX.

La salida queda en `dist/Tinta Studio/Tinta Studio.exe`.

## 3. Verificación en una máquina Windows sin Python

Copiar la carpeta completa `dist/Tinta Studio/` a un equipo Windows sin Python instalado y comprobar:

1. **Inicio y proyecto:** abrir `Tinta Studio.exe`, crear un manuscrito nuevo, escribir texto, guardar y reabrir el `.tinta`.
2. **Menú contextual en español:** hacer clic derecho en el editor y verificar que las acciones nativas salen en español (*Deshacer*, *Cortar*, *Copiar*…).
3. **Corrector ortográfico y gramatical:** activar el corrector y comprobar que subraya; activar la revisión gramatical en línea y verificar una revisión real contra LanguageTool por HTTPS desde el `.exe`.
4. **Temas persistentes:** importar un tema `.json`, reiniciar la aplicación y comprobar que se conserva.
5. **Exportación:** exportar a `.docx` y `.epub` y verificar que los archivos se abren correctamente.
6. **OCR:** abrir **Herramientas → Digitalizar cuaderno (OCR)** y reconocer texto en una imagen.
7. **Manual:** abrir **Ayuda → Manual de usuario** y comprobar que se abre `docs/manual/index.html`.
8. **Acerca de y licencias:** abrir **Ayuda → Acerca de Tinta Studio…** y **Licencias de terceros…**, comprobando versión (`1.0.0`), autora, licencia MIT y textos completos de terceros.

## 4. Registro de tamaños finales

- Carpeta `dist/Tinta Studio/`: *(pendiente de anotar tras compilar)*
- Instalador: *(pendiente de anotar tras generar instalador)*
