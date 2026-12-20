#!/usr/bin/env sh
# Teste local do Large V3 no macOS ou Linux. Pode levar horas em CPU.
# Uso: ./testar.sh 20   (20 por conjunto, 100 áudios)   |   ./testar.sh 0   (todos os 1.000)
set -eu
cd "$(dirname "$0")"
export PYTHONUTF8=1
N="${1:-20}"
[ -x .venv/bin/python ] && [ -f modelos/large-v3/model.bin ] || { echo "Execute ./preparar.sh primeiro."; exit 1; }
echo "Vai instalar a dependência de teste e baixar as bases públicas se necessário (reserve 5 GB). Confira os termos das bases no README."
.venv/bin/python -m pip --isolated --disable-pip-version-check install --only-binary=:all: -r requirements-testes.txt
.venv/bin/python baixar_base.py
.venv/bin/python benchmark.py dados/ptbr/base.csv --por-grupo "$N" --threads "${THREADS:-7}"
echo "Relatório em resultados/teste"
