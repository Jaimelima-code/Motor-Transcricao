@echo off
setlocal
title Motor de Transcricao
cd /d "%~dp0motor" || goto erro
if not exist motor.py goto erro
set "PYTHONUTF8=1"
set "BASE=%LOCALAPPDATA%\MotorTranscricao"
set "UV_PYTHON_INSTALL_DIR=%BASE%\python"
set "UV=%BASE%\uv-0.14.0.exe"
set "PY=%BASE%\v13\Scripts\python.exe"
set "PATH=%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\WindowsPowerShell\v1.0;%PATH%"
if exist "%PY%" if exist "%BASE%\v13\pronto-v1" goto abrir
echo Preparando o motor pela primeira vez. Mantenha a internet ligada.
if not exist "%BASE%" mkdir "%BASE%"
if exist "%UV%" goto ambiente
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $d=Join-Path $env:BASE ([guid]::NewGuid().ToString()); New-Item -ItemType Directory -Path $d | Out-Null; try { $z=Join-Path $d 'uv.zip'; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip' -OutFile $z; if((Get-FileHash -LiteralPath $z -Algorithm SHA256).Hash -ne '4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f'){throw 'Download invalido'}; Expand-Archive -LiteralPath $z -DestinationPath $d; $exe=Get-ChildItem -LiteralPath $d -Recurse -Filter uv.exe | Select-Object -First 1; Move-Item -LiteralPath $exe.FullName -Destination $env:UV } finally {Remove-Item -LiteralPath $d -Recurse -Force}"
if errorlevel 1 goto erro
:ambiente
if exist "%PY%" goto pacotes
"%UV%" venv --managed-python --python 3.12 "%BASE%\v13"
if errorlevel 1 goto erro
:pacotes
"%UV%" pip install --python "%PY%" --only-binary :all: -r requirements.txt
if errorlevel 1 goto erro
"%PY%" -c "import faster_whisper, av, ctranslate2"
if errorlevel 1 goto erro
echo OK>"%BASE%\v13\pronto-v1"
:abrir
if exist ".modelo-pronto-v13" if exist "modelos\large-v3\model.bin" goto local
echo Preparando o Whisper Large V3. O download de 3,1 GB pode demorar.
"%PY%" motor.py preparar-modelo
if errorlevel 1 goto erro
echo OK>".modelo-pronto-v13"
:local
"%PY%" abrir.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo Nao foi possivel concluir. Extraia o ZIP inteiro em C:\Motor e confira a internet e o espaco livre.
pause
exit /b 1
