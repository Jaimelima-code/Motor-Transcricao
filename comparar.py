"""Executar com o motor original, fora da pasta da versão a avaliar."""
import argparse, csv, sys, json
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'motor'))
import benchmark as b

def ler(p):
    with open(p,encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f,delimiter=';'))
    if len({r['sha256'] for r in rows})!=len(rows): raise ValueError('Áudio repetido')
    return {r['sha256']:r for r in rows}

def separar(base):
    todos=ler(base)
    dev=ler(ROOT/'motor/amostras_avaliadas.csv')
    if len(todos)!=1000 or len(dev)!=100 or not dev.keys()<=todos.keys():
        raise ValueError('Base diferente da esperada')
    for nome,flag,n in [('desenvolvimento',True,20),('reserva',False,180)]:
        rows=[r for k,r in todos.items() if (k in dev)==flag]
        counts=Counter(r['grupo'] for r in rows)
        if len(counts)!=5 or set(counts.values())!={n}:raise ValueError('Divisão inválida')
        out=base.with_name(nome+'.csv')
        with out.open('w',newline='',encoding='utf8') as f:
            w=csv.DictWriter(f,fieldnames=rows[0],delimiter=';')
            w.writeheader()
            w.writerows(rows)
        print(out,len(rows))

def comparar(base,antes,depois,dest):
    gold=ler(base)
    a,c=ler(antes),ler(depois)
    if not gold or gold.keys()!=a.keys() or a.keys()!=c.keys():raise ValueError('Pares incompletos')
    rows=[]
    for k,g in gold.items():
        x,y=a[k],c[k]
        if any(g[t]!=x[t] or x[t]!=y[t] for t in ('grupo','id')):raise ValueError('Identificação divergente')
        words=b.m.tokens(g['referencia'])
        row={t:g[t] for t in ('id','sha256','grupo')}
        row.update(palavras=len(words),caracteres=len(''.join(words)),segundos=float(x['segundos']))
        for side,data in [('original',x),('candidata',y)]:
            if any(row[t]!=int(data[t]) for t in ('palavras','caracteres')) or float(data['segundos'])!=row['segundos']:
                raise ValueError('Referência ou duração divergente')
            for t in ('erros','sub','omissoes','insercoes','erros_car','critica'):
                row[t+'_'+side]=int(data[t+'_candidata'])
            if row['erros_'+side]!=sum(row[t+'_'+side] for t in ('sub','omissoes','insercoes')):
                raise ValueError('Contagem inconsistente')
        row.update(releitura=int(y['releitura']),troca=int(y['troca']))
        rows.append(row)
    out=b.export(rows,dest)
    print(json.dumps({k:out[k] for k in ['original','candidata','delta_pp','faixa95']},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest='cmd',required=True)
    s.add_parser('separar').add_argument('base',type=Path)
    q=s.add_parser('comparar')
    for key in ('base','antes','depois','dest'):q.add_argument(key,type=Path)
    a=p.parse_args()
    if a.cmd=='separar':separar(a.base)
    else:comparar(a.base,a.antes,a.depois,a.dest)
