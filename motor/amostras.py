"""Monta o recorte local dos conjuntos de teste publicados, sem transmitir gravações."""
from pathlib import Path
import csv, hashlib, tarfile, sys
def build(folder,dest):
    import duckdb
    root=Path(folder)
    dest=Path(dest)
    dest.mkdir(exist_ok=True,parents=True)
    rows=[]
    used=set()
    def add(name,data,text,group,accent,style):
        h=hashlib.sha256(data).hexdigest()
        if h in used: raise ValueError('Amostra repetida')
        used.add(h)
        path=dest/(h+'.wav')
        path.write_bytes(data)
        rows.append([name,path.name,h,text,group,accent,style])
    db=duckdb.connect(config={'threads':2,'memory_limit':'1GB'})
    for idx in (0,2,4):
        p=root/f'c{idx}.parquet'
        db.read_parquet(str(p)).create_view('cor',replace=True)
        q="""select file_path,text,dataset,accent,speech_style,audio.bytes from cor where file_path in (select file_path from cor
        where variety='pt_br' and length(trim(text))>0 and audio.bytes is not null
        qualify row_number() over(partition by dataset order by md5(file_path))between 251 and 450)
        order by dataset,md5(file_path)"""
        for name,txt,group,acc,style,data in db.sql(q).fetchall():
            if idx==4 and group=='NURC-Recife': continue
            add(name,data,txt,group,acc,style)
    refs={x[1]:x[2] for x in csv.reader((root/'test.tsv').open(encoding='utf8'),delimiter='\t')}
    with tarfile.open(root/'test.tar.gz','r|gz') as tar:
        count=0
        for item in tar:
            name=Path(item.name).name
            if item.isfile() and name in refs:
                count+=1
                if count<=500:continue
                add(name,tar.extractfile(item).read(),refs[name],'FLEURS','Não informado','Leitura')
                if count==700:break
    assert len(rows)==1000
    rows=[r for block in zip(*(rows[i:i+200] for i in range(0,1000,200))) for r in block]
    with (dest/'base.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(['id','arquivo','sha256','referencia','grupo','sotaque','estilo'])
        writer.writerows(rows)
    print(len(rows),'amostras')
if __name__=='__main__': build(*sys.argv[1:])
