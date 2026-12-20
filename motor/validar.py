from pathlib import Path
from tempfile import TemporaryDirectory
import random,unittest
import motor as m
import benchmark as b
class Testes(unittest.TestCase):
    def test_edicoes(self):
        self.assertEqual(m.edits('abc','abd'),(1,1,0,0))
        self.assertEqual(m.edits('abc','ac'),(1,0,1,0))
        self.assertEqual(m.edits('abc','abbc'),(1,0,0,1))
    def test_cer(self):
        rng=random.Random(19)
        for _ in range(1000):
            a,b1=[rng.choices('aêáb cã123',k=rng.randrange(25)) for _ in range(2)]
            self.assertEqual(m.char_distance(a,b1),m.edits(a,b1)[0])
    def test_negacao(self):
        self.assertTrue(m.metrics('não autorizei','autorizei')['divergencia_critica_heuristica'])
    def test_acentos(self):
        self.assertTrue(m.metrics('VOCÊ!','voce\u0302')['exato'])
        self.assertFalse(m.metrics('não','nao')['exato'])
    def test_vazio(self):
        self.assertIsNone(m.metrics('','um'))
        self.assertEqual(m.metrics('oi','')['wer'],1)
        self.assertIsNone(m.summary([])['assertividade_pct'])
    def test_ponderado(self):
        self.assertAlmostEqual(m.summary([dict(metricas=m.metrics('a b c','a b c')),dict(metricas=m.metrics('a','b'))])['assertividade_pct'],75)
    def test_negativo(self):
        self.assertEqual(m.summary([dict(metricas=m.metrics('a','a b c'))])['assertividade_pct'],-100)
    def test_repeticao(self):
        self.assertEqual(m.loop_score('sim sim sim',2),0)
        self.assertTrue(m.loop_score('a gente '*14,2))
        raw=dict(texto='a gente '*14,duracao_s=2)
        alt=dict(texto='a gente vai',duracao_s=2)
        self.assertIs(m.choose(raw,alt),alt)
        self.assertIs(m.choose(raw,dict(texto='',duracao_s=2)),raw)
    def test_abstencao(self):
        raw=dict(texto="a gente "*50,duracao_s=1)
        alt=dict(texto="",duracao_s=1)
        self.assertIs(m.choose(raw,alt),alt)
        self.assertEqual(m.metrics("uma palavra",alt["texto"])["delecoes"],2)
    def test_legendas(self):
        self.assertEqual(m.timecode(3599.9999),'01:00:00,000')
        self.assertIn('00:00:02,000',m.subtitles([dict(inicio_s=0,fim_s=2,texto='Olá')]))
    def test_base(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            clip=root/'a.wav'
            clip.write_bytes(b'aa')
            csv=root/'base.csv'
            head='id;arquivo;sha256;referencia;grupo\n'
            line='x;a.wav;'+m.digest(clip)+';oi;teste\n'
            csv.write_text(head+line)
            self.assertEqual(len(b.read_base(csv)),1)
            for bad in (line+line,line.replace('a.wav','../a.wav'),line.replace('oi',''),line.replace(m.digest(clip),'xxx')):
                csv.write_text(head+bad)
                with self.assertRaises(ValueError):b.read_base(csv)
    def test_modelo(self):
        self.assertEqual(m.MODEL_DIR.name,'large-v3')
        self.assertEqual(m.REPO,'Systran/faster-whisper-large-v3')
        self.assertNotIn('PROFILES',vars(m))
    def test_numeros_criticos(self):
        for a,b1 in [('paguei 100 reais','paguei 200 reais'),('não vou pagar','vou pagar')]:
            r=dict(texto=a,duracao_s=2)
            z=dict(texto=b1,duracao_s=2)
            self.assertIs(m.selecionar(r,z),r)
    def test_escolha(self):
        def result(t,p):
            return dict(texto=t,duracao_s=3,segmentos=[dict(palavras=[dict(probabilidade_modelo=p)])])
        r=result('tudo be',.52)
        self.assertTrue(m.revisar(r))
        self.assertIs(m.selecionar(r,result('tudo bem',.51)),r)
        z=result('tudo bem',.86)
        self.assertIs(m.selecionar(r,z),z)
        self.assertIs(m.selecionar(r,result('obrigado por assistir',.99)),r)
        self.assertFalse(m.revisar(dict(r,duracao_s=31)))
    def test_pareado(self):
        items=[]
        for ref,orig,alt in [('a b','a','a b'),('a','b','b')]:
            row=dict(id='exemplo',grupo='teste',sha256='x',referencia=ref)
            raw=dict(texto=orig,duracao_s=1)
            items.append(b.score(row,dict(base_v3=raw,texto=alt)))
        out=b.paired(items)
        self.assertAlmostEqual(out['original']['acerto'],100/3)
        self.assertAlmostEqual(out['delta_pp'],100/3)
        self.assertAlmostEqual(out['candidata']['media_trechos'],50)
        self.assertEqual(b.bootstrap([items],100),b.bootstrap([items],100))
    def test_omissoes(self):
        r=dict(id='1',grupo='teste',sha256='x',referencia='o primeiro teste')
        s=b.score(r,dict(texto='',duracao_s=2))
        self.assertEqual(s['omissoes_candidata'],3)
        self.assertEqual(b.paired([s])['candidata']['acerto'],0)
if __name__=='__main__':unittest.main()
