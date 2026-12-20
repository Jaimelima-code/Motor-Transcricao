"""Baixa exclusivamente os cinco arquivos públicos usados no estudo."""
from pathlib import Path
from urllib.request import urlopen
from shutil import copyfileobj
import motor
from amostras import build
def main():
    root=motor.ROOT/'dados'
    root.mkdir(exist_ok=True)
    files=motor.read_json(motor.ROOT/'fontes.json')
    for name,info in files.items():
        path=root/name
        if path.exists() and motor.digest(path)==info['sha256']:continue
        print('Baixando',name,flush=True)
        tmp=path.with_suffix('.tmp')
        with urlopen(info['url'],timeout=180) as src, tmp.open('wb') as dest:
            copyfileobj(src,dest)
        if motor.digest(tmp)!=info['sha256']:raise ValueError('Arquivo divergente: '+name)
        tmp.replace(path)
    build(root,root/'ptbr')
if __name__=='__main__':main()
