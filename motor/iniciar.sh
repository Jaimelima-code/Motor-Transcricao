#!/usr/bin/env sh
# Abre o menu de transcrição no macOS ou Linux.
set -eu
cd "$(dirname "$0")"
export PYTHONUTF8=1
if [ ! -x .venv/bin/python ] || [ ! -f modelos/large-v3/model.bin ]; then
  echo "Execute ./preparar.sh primeiro."; exit 1
fi
if [ "$#" -gt 0 ]; then
  exec .venv/bin/python motor.py transcrever "$@"   # ./iniciar.sh audio1.m4a audio2.mp4
fi
exec .venv/bin/python motor.py menu
