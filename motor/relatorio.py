"""Relatório local sem emitir URLs remotas ou incorporar texto de referência."""
from html import escape
from pathlib import Path
import json,sys

def pct(n):
    return f'{n:.2f}'.replace('.',',')+'%'

def generate(path):
    folder=Path(path)
    m=json.loads((folder/'metricas.json').read_text(encoding='utf-8'))
    original=m['original']
    candidate=m['candidata']
    groups=m['grupos']
    rows=[('Geral',m),*groups.items()]
    height=104+len(rows)*66
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}">',
           '<rect width="100%" height="100%" fill="#fafbf9"/>',
           '<g font-family="Arial,sans-serif" fill="#123733">',
           '<text x="28" y="35" font-size="21" font-weight="bold">Whisper Large V3 · Acerto por palavra</text>',
           '<text x="28" y="62" font-size="14">Cinza indica a leitura original. Verde indica a estratégia de revisão. Barras a partir de 0%.</text>']
    doc=['# Teste local do Whisper Large V3','',
         f'{original["n"]} arquivos · {original["palavras"]} palavras. Acerto por palavra = 100 × (1 − WER).',
         '', '![Resultados](comparacao.svg)','',
         '| Conjunto | Áudios | Palavras | Original | Revisão |',
         '|---|---:|---:|---:|---:|']
    for i,(label,r) in enumerate(rows):
        y=85+i*66
        label=' '.join(label.split())[:25]
        parts.append(f'<text x="28" y="{y+25}" font-size="15">{escape(label)}</text>')
        for j,key in enumerate(['original','candidata']):
            v=r[key]['acerto']
            color=['#61738b','#006950'][j]
            parts.append(f'<rect x="270" y="{y+20*j}" width="{max(0,v)*4.8}" height="14" fill="{color}"/>')
            parts.append(f'<text x="780" y="{y+13+20*j}" fill="{color}" font-size="15">{pct(v)}</text>')
        title=escape(label).replace('|','/').replace('[','(').replace(']',')')
        doc.append(f'| {title} | {r["original"]["n"]} | {r["original"]["palavras"]} | {pct(r["original"]["acerto"])} | {pct(r["candidata"]["acerto"])} |')
    doc.extend(['',f'A revisão reduziu erros em {m["melhoraram"]} arquivos e aumentou em {m["pioraram"]}.',
        '',f'A média simples dos conjuntos foi de {pct(m["media_grupos"]["original"])} na primeira estratégia e {pct(m["media_grupos"]["candidata"])} após revisão.',
        '', 'O índice geral pondera por palavra. Inserções podem levar a índices negativos. O teste não mede identificação de pessoas.'])
    (folder/'comparacao.svg').write_text(''.join(parts+['</g></svg>']),encoding='utf-8')
    (folder/'resumo.md').write_text('\n'.join(doc)+'\n',encoding='utf-8')
if __name__=='__main__':generate(sys.argv[1])
