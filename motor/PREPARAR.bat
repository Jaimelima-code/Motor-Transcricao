@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
echo ONDA - Preparar Faster-Whisper
echo Instala dependencias em .venv e baixa o modelo Large V3 (3,09 GB).
echo Nao envia audios. Nao usa chave de API. Requer Python 3.12 64 bits.
echo.
choice /c SN /m "Autoriza a instalacao local e o download"
if errorlevel 2 exit /b 0
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -m venv .venv
if errorlevel 1 goto fallback
goto deps
:fallback
python -c "import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 1)"
if errorlevel 1 goto needpython
python -m venv .venv
if errorlevel 1 goto fail
:deps
".venv\Scripts\python.exe" -c "import struct,sys;sys.exit(0 if struct.calcsize('P')==8 and sys.version_info[:2]==(3,12) else 1)"
if errorlevel 1 goto needpython
".venv\Scripts\python.exe" -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip freeze > dependencias_instaladas.txt
".venv\Scripts\python.exe" motor.py preparar-modelo
if errorlevel 1 goto fail
echo.
echo Preparacao concluida. Abra INICIAR.bat.
pause
exit /b 0
:needpython
echo Instale Python 3.12 64 bits pelo site oficial python.org.
echo Caso exista uma .venv de outra versao, remova apenas essa pasta antes de tentar novamente.
pause
exit /b 1
:fail
echo Preparacao falhou. Verifique a mensagem acima. Nenhum motor inferior foi selecionado.
pause
exit /b 1
