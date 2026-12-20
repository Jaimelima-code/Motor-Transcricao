@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
chcp 65001 >nul
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" goto falta
if not exist "modelos\large-v3\model.bin" goto falta
echo Teste local do Whisper Large V3. Este passo pode levar horas.
echo Vai instalar a dependencia de teste e baixar as bases publicas se necessario.
echo Reserve ao menos 5 GB adicionais. Confira os termos das bases no README.
choice /c AXS /m "A para 100 audios, X para 1000, S para sair"
if errorlevel 3 exit /b 0
if errorlevel 2 (set "N=0") else (set "N=20")
"%PY%" -m pip --isolated --disable-pip-version-check install --only-binary=:all: -r requirements-testes.txt
if errorlevel 1 goto erro
"%PY%" baixar_base.py
if errorlevel 1 goto erro
"%PY%" benchmark.py dados\ptbr\base.csv --por-grupo %N% --threads 7
if errorlevel 1 goto erro
echo Relatorio em resultados\teste
pause
exit /b 0
:falta
echo Abra PREPARAR.bat primeiro.
pause
exit /b 1
:erro
echo Falha. Verifique as mensagens acima e repita para retomar.
pause
exit /b 1
