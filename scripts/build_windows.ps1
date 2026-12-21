# ============================================================
#  Compila Tinta Studio y genera el instalador.
#  Uso (desde la raíz del proyecto, en PowerShell):
#      .\scripts\build_windows.ps1
#  Opcional:  -SoloCarpeta   (no genera el instalador)
# ============================================================
param([switch]$SoloCarpeta)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

# 1. Versión única: sale de src/version.py
$version = (Select-String -Path "src\version.py" -Pattern '__version__\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
Write-Host "Tinta Studio $version" -ForegroundColor Cyan

# 2. Entorno limpio de compilación (solo requirements.txt + PyInstaller)
$py = ".\.venv-build\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Creando entorno .venv-build..."
    python -m venv .venv-build
}
& $py -m pip install --upgrade pip | Out-Null
& $py -m pip install -r requirements.txt "pyinstaller>=6.11"
if ($LASTEXITCODE -ne 0) { throw "Falló la instalación de dependencias." }
& $py -m pip install --no-deps "rapidocr-onnxruntime>=1.2.0"
if ($LASTEXITCODE -ne 0) { throw "Falló la instalación de rapidocr-onnxruntime." }
# Red de seguridad: si opencv-python apareció, desinstalarlo y reinstalar opencv-python-headless.
if (& $py -m pip list | Select-String -SimpleMatch "opencv-python ") {
    & $py -m pip uninstall -y opencv-python | Out-Null
    & $py -m pip install --force-reinstall --no-deps "opencv-python-headless>=4.8.0" | Out-Null
}
if (& $py -m pip list | Select-String -SimpleMatch "opencv-python ") {
    throw "Hay opencv-python instalado en .venv-build; debe ser solo opencv-python-headless."
}
$cvVer = & $py -c "import cv2; print(cv2.__version__)"
if ($LASTEXITCODE -ne 0 -or -not $cvVer) { throw "No se pudo importar cv2 en .venv-build." }
Write-Host "OpenCV headless verificado: $cvVer" -ForegroundColor Gray

# 3. Carpeta del programa
if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist\Tinta Studio") { Remove-Item "dist\Tinta Studio" -Recurse -Force }
& $py -m PyInstaller --noconfirm tinta.spec
if ($LASTEXITCODE -ne 0) { throw "Falló PyInstaller." }
$carpeta = "dist\Tinta Studio"
$mb = [math]::Round(((Get-ChildItem $carpeta -Recurse | Measure-Object Length -Sum).Sum / 1MB), 1)
Write-Host "Carpeta lista: $carpeta ($mb MB)" -ForegroundColor Green

# 3b. Autoprueba del ejecutable compilado
$autopruebaLog = "dist\autoprueba.txt"
if (Test-Path $autopruebaLog) { Remove-Item $autopruebaLog -Force }
$proc = Start-Process -FilePath "$carpeta\Tinta Studio.exe" -ArgumentList "--autoprueba" -Wait -PassThru
if (Test-Path $autopruebaLog) {
    Get-Content $autopruebaLog
}
if ($proc.ExitCode -ne 0) { throw "Falló la autoprueba del ejecutable (código $($proc.ExitCode))." }
if ($SoloCarpeta) { exit 0 }

# 4. Instalador con Inno Setup 6
$iscc = (Get-Command "ISCC.exe" -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    foreach ($c in @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe")) {
        if (Test-Path $c) { $iscc = $c; break }
    }
}
if (-not $iscc) { throw "No se encontró Inno Setup 6 (ISCC.exe). Instálalo desde https://jrsoftware.org/isdl.php" }
& $iscc "/DMyAppVersion=$version" "installer\TintaStudio.iss"
if ($LASTEXITCODE -ne 0) { throw "Falló Inno Setup." }
$setup = "dist\instalador\TintaStudio-$version-Setup.exe"
$smb = [math]::Round((Get-Item $setup).Length / 1MB, 1)
Write-Host "Instalador listo: $setup ($smb MB)" -ForegroundColor Green
