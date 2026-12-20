"""Seletor nativo do Windows para o atalho da raiz."""
import os
import subprocess
from argparse import Namespace
import motor

def main():
    script = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$picker = New-Object System.Windows.Forms.OpenFileDialog
$picker.Title = 'Escolha seus arquivos de audio ou video'
$picker.Multiselect = $true
$picker.Filter = 'Audio e video|*.mp3;*.wav;*.m4a;*.mp4;*.webm;*.flac;*.ogg;*.aac;*.mov;*.mkv|Todos|*.*'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
if ($picker.ShowDialog() -eq 'OK') { $picker.FileNames }
$picker.Dispose()
"""
    result = subprocess.run(['powershell.exe','-NoProfile','-STA','-Command',script],
                            stdout=subprocess.PIPE,encoding='utf-8-sig',check=True)
    files = result.stdout.splitlines()
    if not files:
        return 0
    print('Transcrevendo. Aguarde a pasta de resultados abrir.', flush=True)
    errors = motor.batch(files, Namespace(device='cpu',threads=motor.THREADS,
                          sem_vad=False,vocabulario=True,reler=False))
    folder = motor.ROOT / 'resultados'
    if folder.is_dir():
        os.startfile(str(folder))
    return 1 if errors else 0

if __name__ == '__main__':
    raise SystemExit(main())
