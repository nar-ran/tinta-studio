# Empaquetado de Tinta Studio para Windows

Este documento describe cómo generar la distribución empaquetada de **Tinta Studio** en Windows usando **PyInstaller** en modo carpeta (`COLLECT`).

## 1. Requisitos previos

1. Entorno virtual con Python >= 3.11 y las dependencias de `requirements.txt`:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Verificar que **solo** esté instalado `opencv-python-headless` (sin `opencv-python`, para evitar duplicar Qt5/FFmpeg junto a PySide6):
   ```powershell
   .\.venv\Scripts\python.exe -m pip list | Select-String "opencv"
   ```
3. Instalar PyInstaller en el entorno de compilación:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install pyinstaller
   ```

## 2. Generación del ejecutable

Ejecutar desde la raíz del proyecto (`tinta-studio/`):

```powershell
.\.venv\Scripts\pyinstaller.exe --noconfirm tinta.spec
```

> **Nota legal (Qt / PySide6 LGPL-3.0):** `tinta.spec` usa modo **carpeta** (`COLLECT`) y no `--onefile` para permitir al usuario final sustituir las bibliotecas dinámicas de Qt/PySide6 conforme a la licencia LGPL-3.0. Además incluye `LICENSE`, `licenses/` y `docs/manual/` dentro del paquete (`sys._MEIPASS`).
>
> **Nota para futuro MSIX (Microsoft Store):** para la revisión gramatical opcional en línea (`LanguageTool`) se deberá declarar la capacidad `internetClient` en el manifiesto MSIX.

La salida queda en `dist/Tinta Studio/Tinta Studio.exe`.

## 3. Verificación en una máquina Windows sin Python

Copiar la carpeta completa `dist/Tinta Studio/` a un equipo Windows sin Python instalado y comprobar:

1. **Inicio y proyecto:** abrir `Tinta Studio.exe`, crear un manuscrito nuevo, escribir texto, guardar y reabrir el `.tinta`.
2. **Exportación:** exportar a `.docx` y `.epub` y verificar que los archivos se abren correctamente.
3. **OCR:** abrir **Herramientas → Digitalizar cuaderno (OCR)** y reconocer texto en una imagen.
4. **Manual:** abrir **Ayuda → Manual de usuario** y comprobar que se abre `docs/manual/index.html`.
5. **Acerca de y licencias:** abrir **Ayuda → Acerca de Tinta Studio…** y **Licencias de terceros…**, comprobando versión, autora, licencia MIT y textos completos de terceros.
