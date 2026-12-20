"""Teste PT-BR local com referências externas, checkpoints e resultados pareados."""
import argparse
import csv
from pathlib import Path
from collections import defaultdict
import motor as m

def read_base(file):
    root=file.resolve().parent
    seen=set()
    names=set()
    with file.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f,delimiter=';'))
    if not rows: raise ValueError('Base vazia')
    for row in rows:
        p=(root/row['arquivo']).resolve()
        if not p.is_relative_to(root) or p.suffix.lower() not in m.EXTENSIONS:
            raise ValueError('Arquivo fora da base ou formato inválido')
        sha=m.digest(p)
        if sha!=row['sha256'] or sha in seen or row['id'] in names:
            raise ValueError('Hash divergente ou duplicata: '+row['id'])
        if not m.tokens(row['referencia']): raise ValueError('Referência vazia')
        row['path']=p
        seen.add(sha)
        names.add(row['id'])
    return rows

import random
from statistics import mean

def score(row,result):
    raw=result.get('base_v3',result)
    ref=row['referencia']
    def count(data):
        v=m.metrics(ref,data['texto'])
        return [v[k] for k in ('erros_palavras','substituicoes','delecoes','insercoes',
                               'erros_caracteres','divergencia_critica_heuristica')]
    report={k:row.get(k,'') for k in ('id','sha256','grupo','sotaque','estilo')}
    report.update(segundos=raw['duracao_s'],palavras=len(m.tokens(ref)),
                  caracteres=len(''.join(m.tokens(ref))),releitura=int('revisao_v3' in result),
                  troca=int(raw['texto']!=result['texto']))
    for label,x in [('original',raw),('candidata',result)]:
        for k,val in zip(('erros','sub','omissoes','insercoes','erros_car','critica'),count(x)):
            report[k+'_'+label]=int(val)
    return report

def stats(rows,tag):
    def total(key):return sum(x[key+'_'+tag] for x in rows)
    errors=total('erros')
    n=sum(x['palavras'] for x in rows)
    return dict(n=len(rows),palavras=n,erros=errors,substituicoes=total('sub'),
                omissoes=total('omissoes'),insercoes=total('insercoes'),
                criticas=total('critica'),acerto=100*(n-errors)/n,wer_pct=100*errors/n,
                cer_pct=100*total('erros_car')/sum(x['caracteres'] for x in rows),
                exatas=sum(x['erros_'+tag]==0 for x in rows),
                media_trechos=100*mean(1-x['erros_'+tag]/x['palavras'] for x in rows))

def paired(rows):
    orig=stats(rows,'original')
    cand=stats(rows,'candidata')
    return dict(original=orig,candidata=cand,delta_pp=cand['acerto']-orig['acerto'],
                segundos=round(sum(r['segundos'] for r in rows),3),
                releituras=sum(x['releitura'] for x in rows),trocas=sum(x['troca'] for x in rows),
                melhoraram=sum(x['erros_original']>x['erros_candidata'] for x in rows),
                pioraram=sum(x['erros_original']<x['erros_candidata'] for x in rows))

def bootstrap(groups,reps=5000):
    rng=random.Random(20261219)
    values=[[],[],[]]
    for _ in range(reps):
        n=a=b=0
        for group in groups:
            for x in rng.choices(group,k=len(group)):
                n+=x['palavras']
                a+=x['erros_original']
                b+=x['erros_candidata']
        for dst,v in zip(values,((n-a)*100/n,(n-b)*100/n,(a-b)*100/n)):dst.append(v)
    for items in values:items.sort()
    return {k:[v[int(.025*reps)],v[int(.975*reps)-1]] for k,v in zip(('original','candidata','delta_pp'),values)}

def summarize(rows):
    if not rows: raise ValueError("Lote sem amostras")
    groups=defaultdict(list)
    durations=defaultdict(list)
    for r in rows:
        groups[r['grupo']].append(r)
        t=r['segundos']
        durations['<2s' if t<2 else '2 a 8s' if t<=8 else '>8s'].append(r)
    ret=paired(rows)
    ret['grupos']={k:paired(v) for k,v in groups.items()}
    ret['duracoes']={k:paired(v) for k,v in durations.items()}
    ret['media_grupos']={k:mean(group[k]['acerto'] for group in ret['grupos'].values())
                          for k in ('original','candidata')}
    ret['faixa95']=bootstrap(list(groups.values()))
    return ret

def export(rows,dest):
    dest.mkdir(parents=True,exist_ok=True)
    result=summarize(rows)
    m.save_json(dest/'metricas.json',result)
    with (dest/'amostras_avaliadas.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],delimiter=';')
        w.writeheader()
        for row in rows:
            w.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for k,v in row.items()})
    return result

def main():
    p=argparse.ArgumentParser(description='Teste pareado local do Large V3')
    p.add_argument('base',type=Path)
    p.add_argument('--por-grupo',type=int,default=20,help='20 por conjunto ou 0 para todos')
    p.add_argument('--threads',type=int,default=m.THREADS)
    p.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    a=p.parse_args()
    if not 1<=a.threads<=64 or a.por_grupo<0:p.error('Quantidade inválida')
    counts=defaultdict(int)
    chosen=[]
    for row in read_base(a.base):
        if not a.por_grupo or counts[row['grupo']]<a.por_grupo:chosen.append(row)
        counts[row['grupo']]+=1
    model,cfg=m.load_model(a.device,a.threads)
    out=m.ROOT/'resultados'/'teste'
    key=m.hashlib.sha256((m.digest(m.ROOT/'motor.py')+m.json.dumps(cfg,sort_keys=True)).encode()).hexdigest()
    cache=out/'cache'/key
    results=[]
    for i,row in enumerate(chosen,1):
        file=cache/(row['sha256']+'.json')
        if file.exists():r=m.read_json(file)
        else:
            raw=m.primeira(model,row['path'])
            if 'erro_releitura' in raw:raise RuntimeError(raw['erro_releitura'])
            r=m.ajustar(model,row['path'],raw)
            m.save_json(file,r)
        results.append(score(row,r))
        print(f'{i}/{len(chosen)}',flush=True)
    dest=out/m.run_id()
    result=export(results,dest)
    from relatorio import generate
    generate(dest)
    m.save_json(dest/'execucao.json',dict(config=cfg,base=m.digest(a.base),motor=m.digest(m.ROOT/'motor.py')))
    print(dest)
    for k in ('original','candidata'):print(k,round(result[k]['acerto'],2),'%')

if __name__=='__main__':main()
