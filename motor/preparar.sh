#!/usr/bin/env sh
# Prepara o motor no macOS ou Linux: cria .venv, instala dependências fixas e baixa o Large V3 (3,09 GB).
# Não envia áudio. Não usa chave de API. Requer Python 3.12 de 64 bits.
set -eu
cd "$(dirname "$0")"
echo "Instala dependências em .venv e baixa o modelo Large V3 (3,09 GB), com verificação por SHA-256."
printf "Autoriza a instalação local e o download? [s/N] "
read -r resp
case "$resp" in s|S|sim|SIM) ;; *) exit 0 ;; esac
PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3.12 python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize("P")==8 else 1)'; then PY="$c"; break; fi
  done
fi
[ -n "$PY" ] || { echo "Instale Python 3.12 de 64 bits (python.org, Homebrew 'brew install python@3.12' ou o gerenciador da distribuição)."; exit 1; }
[ -x .venv/bin/python ] || "$PY" -m venv .venv
.venv/bin/python -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple --only-binary=:all: -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m pip freeze > dependencias_instaladas.txt
.venv/bin/python motor.py preparar-modelo
echo "Preparação concluída. Execute ./iniciar.sh"
