"""Testes das melhorias (sem modelo e sem áudio real). Rode: python -B testes_melhorias.py

Usa apenas exemplos fictícios. Um modelo falso substitui o Whisper para
verificar a rota de execução, a equivalência menu × benchmark e as travas."""
import importlib.util, json, os, unittest, wave
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

import motor as m


def palavra(t, a, b, p=.9):
    return {"inicio_s": a, "fim_s": b, "texto": " " + t, "probabilidade_modelo": p}


def leitura(texto, dur, ws=None, alertas=None):
    ws = ws or []
    seg = {"inicio_s": ws[0]["inicio_s"] if ws else 0, "fim_s": ws[-1]["fim_s"] if ws else dur,
           "texto": texto, "avg_logprob": -.2, "compression_ratio": 1.2, "no_speech_prob": .01,
           "palavras": ws, "alertas": alertas or []}
    return {"texto": texto, "segmentos": [seg], "alertas": [], "duracao_s": dur, "tempo_s": 1.0, "opcoes": {}}


class FakeSeg(SimpleNamespace):
    pass


class FakeModel:
    """Devolve sempre o mesmo texto com palavras espaçadas de 0,4 s."""
    def __init__(self, texto="tudo bem com você", prob=.9):
        self.texto, self.prob, self.chamadas = texto, prob, []

    def transcribe(self, audio, **opts):
        self.chamadas.append(opts)
        ws = [SimpleNamespace(start=.1 + .4 * i, end=.4 + .4 * i, word=" " + t, probability=self.prob)
              for i, t in enumerate(self.texto.split())]
        seg = FakeSeg(start=ws[0].start, end=ws[-1].end, text=" " + self.texto, avg_logprob=-.2,
                      compression_ratio=1.1, no_speech_prob=.01, words=ws)
        return iter([seg]), SimpleNamespace(duration_after_vad=len(audio) / 16000)


def wav(path, segundos=2.0):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"\x00\x00" * int(16000 * segundos))


class Perfis(unittest.TestCase):
    def test_original_reproduz_opcoes(self):
        orig = m.opcoes(10, cfg=m.PERFIS["original"] | {"perfil": "original"})
        self.assertEqual(orig["beam_size"], 5)
        self.assertTrue(orig["vad_filter"])
        self.assertNotIn("initial_prompt", orig)
        curto = m.opcoes(5, cfg=m.PERFIS["original"])
        self.assertFalse(curto["vad_filter"])
        ref = m.opcoes(5, refine=True, cfg=m.PERFIS["original"])
        self.assertEqual((ref["beam_size"], ref["no_repeat_ngram_size"], ref["initial_prompt"]), (6, 5, m.PROMPT_REFINO))

    def test_perfis_tem_mesmas_chaves(self):
        self.assertEqual(set(m.PERFIS["original"]), set(m.PERFIS["candidata"]))
        self.assertFalse(any(v for k, v in m.PERFIS["original"].items() if isinstance(v, bool)))

    def test_ambiente_e_ajustes(self):
        with mock.patch.dict(os.environ, {"MOTOR_PERFIL": "original", "MOTOR_AJUSTES": "horarios_seguros=1,vad_acima_s=30"}):
            cfg = m.carregar_perfil()
        self.assertEqual(cfg["perfil"], "original")
        self.assertIs(cfg["horarios_seguros"], True)
        self.assertEqual(cfg["vad_acima_s"], 30)
        with mock.patch.dict(os.environ, {"MOTOR_AJUSTES": "inexistente=1"}):
            with self.assertRaises(RuntimeError):
                m.carregar_perfil()
        with mock.patch.dict(os.environ, {"MOTOR_PERFIL": "turbo"}):
            with self.assertRaises(RuntimeError):
                m.carregar_perfil()

    def test_arquivo_perfil(self):
        with TemporaryDirectory() as d:
            arq = Path(d) / "perfil.json"
            with mock.patch.object(m, "PERFIL_ARQUIVO", arq), mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("MOTOR_PERFIL", None); os.environ.pop("MOTOR_AJUSTES", None)
                antigo = m.CFG
                try:
                    m.definir_perfil("original")
                    self.assertEqual(json.loads(arq.read_text(encoding="utf-8"))["perfil"], "original")
                    self.assertEqual(m.CFG["perfil"], "original")
                    arq.write_text("{quebrado", encoding="utf-8")
                    with self.assertRaises(RuntimeError):
                        m.carregar_perfil()
                finally:
                    m.CFG = antigo


class Cobertura(unittest.TestCase):
    def test_cobertura(self):
        r = leitura("a b", 4, [palavra("a", 0, .5), palavra("b", .5, 1.0)])
        self.assertAlmostEqual(m.cobertura(r, [(0, 1)]), 1.0)
        self.assertAlmostEqual(m.cobertura(r, [(0, 1), (2, 3)]), .5, places=2)
        self.assertIsNone(m.cobertura(r, []))
        self.assertEqual(m.cobertura(leitura("", 2), [(0, 1)]), 0)

    def test_selecao_cobertura_recupera_omissao(self):
        base = leitura("tudo", 2, [palavra("tudo", .1, .4, .95)])
        alt = leitura("tudo bem", 2, [palavra("tudo", .1, .4, .93), palavra("bem", .5, .9, .9)])
        base["fala_vad"] = alt["fala_vad"] = [(.1, .9)]
        with mock.patch.dict(m.CFG, {"selecao_cobertura": True}):
            self.assertIs(m.selecionar(base, alt), alt)
        with mock.patch.dict(m.CFG, {"selecao_cobertura": False}):
            self.assertIs(m.selecionar(base, alt), base)

    def test_selecao_nao_inventa_no_silencio(self):
        base = leitura("tudo", 2, [palavra("tudo", .1, .4, .95)])
        alt = leitura("tudo bem obrigado", 2, [palavra("tudo", .1, .4, .93), palavra("bem", 1.0, 1.3, .9), palavra("obrigado", 1.4, 1.9, .9)])
        base["fala_vad"] = alt["fala_vad"] = [(.1, .45)]  # voz só no começo
        with mock.patch.dict(m.CFG, {"selecao_cobertura": True}):
            self.assertIs(m.selecionar(base, alt), base)

    def test_selecao_mantem_travas_criticas(self):
        base = leitura("paguei 100 reais", 3, [palavra("paguei", 0, .5), palavra("100", .5, 1), palavra("reais", 1, 1.5)])
        alt = leitura("paguei 200 reais hoje", 3, [palavra("paguei", 0, .5, .99), palavra("200", .5, 1, .99),
                                                     palavra("reais", 1, 1.5, .99), palavra("hoje", 1.5, 2, .99)])
        base["fala_vad"] = alt["fala_vad"] = [(0, 2)]
        with mock.patch.dict(m.CFG, {"selecao_cobertura": True}):
            self.assertIs(m.selecionar(base, alt), base)
        neg = leitura("não autorizei", 2, [palavra("não", 0, .4), palavra("autorizei", .4, 1)])
        sem = leitura("autorizei sim", 2, [palavra("autorizei", .4, 1, .99), palavra("sim", 1, 1.3, .99)])
        neg["fala_vad"] = sem["fala_vad"] = [(0, 1.3)]
        with mock.patch.dict(m.CFG, {"selecao_cobertura": True}):
            self.assertIs(m.selecionar(neg, sem), neg)


class LeituraColoquial(unittest.TestCase):
    def test_prefere_coloquial_segura(self):
        n = leitura("eu acho que vai", 2, [palavra("eu", .1, .3), palavra("acho", .3, .6), palavra("que", .6, .8), palavra("vai", .8, 1.1)])
        c = leitura("é eu acho que vai né", 2, [palavra("é", .0, .1), palavra("eu", .1, .3), palavra("acho", .3, .6),
                                               palavra("que", .6, .8), palavra("vai", .8, 1.1), palavra("né", 1.1, 1.3)])
        self.assertIs(m.escolher_coloquial(n, c, [(0, 1.4)]), c)

    def test_volta_a_neutra_se_inventa_negacao(self):
        n = leitura("eu autorizei", 2, [palavra("eu", .1, .3), palavra("autorizei", .3, .9)])
        c = leitura("eu não autorizei", 2, [palavra("eu", .1, .3), palavra("não", .3, .5), palavra("autorizei", .5, .9)])
        self.assertIs(m.escolher_coloquial(n, c, [(0, 1)]), n)
        c2 = leitura("paguei 20", 2, [palavra("paguei", .1, .5), palavra("20", .5, .9)])
        n2 = leitura("paguei 30", 2, [palavra("paguei", .1, .5), palavra("30", .5, .9)])
        self.assertIs(m.escolher_coloquial(n2, c2, [(0, 1)]), n2)

    def test_volta_a_neutra_se_laco_ou_silencio(self):
        n = leitura("sim", 2, [palavra("sim", .1, .3)])
        self.assertIs(m.escolher_coloquial(n, leitura("a gente " * 14, 2), [(0, 2)]), n)
        c = leitura("sim tá bom", 2, [palavra("sim", .1, .3), palavra("tá", 1.5, 1.6), palavra("bom", 1.6, 1.9)])
        self.assertIs(m.escolher_coloquial(n, c, [(0, .4)]), n)
        self.assertIs(m.escolher_coloquial(n, leitura("", 2), [(0, .4)]), n)


class Horarios(unittest.TestCase):
    def test_horarios_seguros(self):
        r = leitura("a b", 2, [palavra("a", -0.2, .5), palavra("b", 1.8, 2.6)])
        r["segmentos"].insert(0, {"inicio_s": 1.5, "fim_s": 1.0, "texto": "c", "palavras": [], "alertas": []})
        m.horarios_seguros(r)
        self.assertEqual([s["inicio_s"] for s in r["segmentos"]], sorted(s["inicio_s"] for s in r["segmentos"]))
        for s in r["segmentos"]:
            self.assertLessEqual(s["inicio_s"], s["fim_s"])
            self.assertLessEqual(s["fim_s"], 2)
            for w in s["palavras"]:
                self.assertGreaterEqual(w["inicio_s"], 0)
                self.assertLessEqual(w["fim_s"], 2)

    def test_srt_ordem(self):
        srt = m.subtitles([{"inicio_s": 0, "fim_s": 1, "texto": "um"}, {"inicio_s": 1, "fim_s": 2, "texto": "dois"}])
        self.assertTrue(srt.startswith("1\n00:00:00,000 --> 00:00:01,000"))
        self.assertIn("2\n00:00:01,000 --> 00:00:02,000\ndois", srt)

    def test_horarios_criticos(self):
        a = leitura("vou pagar 100", 3, [palavra("vou", 0, .3), palavra("pagar", .3, .6), palavra("100", .6, 1)])
        b = leitura("vou pagar 200", 3, [palavra("vou", 0, .3), palavra("pagar", .3, .6), palavra("200", .6, 1)])
        self.assertEqual(m.horarios_criticos(a, b), [(0, 1)])
        self.assertEqual(m.horarios_criticos(a, a), [])


class JanelasLongas(unittest.TestCase):
    def test_regioes_duvidosas_limita_custo(self):
        segs = []
        for i in range(20):
            segs.append({"inicio_s": 10.0 * i, "fim_s": 10.0 * i + 4, "texto": "x", "palavras": [], "alertas": ["logprob_baixo"]})
        r = {"duracao_s": 200, "segmentos": segs}
        nucleos = m.regioes_duvidosas(r, [], contexto=3, max_fracao=.25)
        custo = sum(b - a + 6 for a, b in nucleos)
        self.assertLessEqual(custo, 50 + 1e-9)
        self.assertTrue(nucleos)

    def test_regiao_descoberta_vira_alvo(self):
        r = leitura("oi", 60, [palavra("oi", 1, 1.3)])
        self.assertEqual(m.regioes_duvidosas(r, [(1, 1.3), (30, 33)]), [(30, 33)])

    def test_aceitar_nucleo(self):
        antes = [palavra("vou", 0, .3, .4), palavra("lá", .3, .6, .4)]
        depois = [palavra("vou", 0, .3, .9), palavra("lá", .3, .6, .9), palavra("amanhã", .6, 1, .9)]
        self.assertTrue(m.aceitar_nucleo(antes, depois, 1))
        self.assertFalse(m.aceitar_nucleo(antes, [palavra("não", 0, .3, .99)] + depois, 1))
        self.assertFalse(m.aceitar_nucleo([], [palavra("obrigado", 0, .3, .99), palavra("por", .3, .5, .99), palavra("assistir", .5, 1, .99)], 1))
        self.assertFalse(m.aceitar_nucleo(antes, [], 1))


PRECISA_FW = unittest.skipUnless(importlib.util.find_spec("faster_whisper"), "requer faster-whisper instalado (requirements.txt)")


@PRECISA_FW
class Rota(unittest.TestCase):
    """Menu (transcribe) e benchmark (primeira + ajustar) produzem o mesmo resultado."""
    def rodar(self, texto, prob):
        with TemporaryDirectory() as d:
            arq = Path(d) / "reunião çã.wav"  # caminho Unicode
            wav(arq, 1.5)
            m._AUDIO.clear()
            menu = m.transcribe(FakeModel(texto, prob), arq)
            m._AUDIO.clear()
            fm = FakeModel(texto, prob)
            raw = m.primeira(fm, arq)
            bench = m.ajustar(fm, arq, raw)
            return menu, bench

    def test_equivalencia_menu_benchmark(self):
        for prob in (.95, .5):  # sem e com releitura
            menu, bench = self.rodar("tudo bem com você", prob)
            for chave in ("texto", "segmentos", "alertas", "duracao_s"):
                self.assertEqual(menu[chave], bench[chave])
            self.assertEqual("revisao_v3" in menu, "revisao_v3" in bench)
            sem_tempo = lambda r: {k: v for k, v in (r.get("leitura_coloquial") or {}).items() if k != "tempo_s"}
            self.assertEqual(sem_tempo(menu), sem_tempo(bench))

    def test_longo_sem_regiao_duvidosa_serializa(self):
        with TemporaryDirectory() as d:
            arq = Path(d) / "longo.wav"; wav(arq, 35)
            m._AUDIO.clear()
            with mock.patch.dict(m.CFG, {"janelas_longas": True}):
                out = m.transcribe(FakeModel("tudo bem", .95), arq)
            json.dumps(out)  # sem referência circular
            self.assertEqual(out["texto"], "tudo bem")

    def test_falha_releitura_preserva_texto(self):
        with TemporaryDirectory() as d:
            arq = Path(d) / "a.wav"; wav(arq, 1.0)
            fm = FakeModel("oi", .3)
            m._AUDIO.clear()
            with mock.patch.object(m, "_ajustar_curto", side_effect=RuntimeError("falhou")):
                out = m.transcribe(fm, arq)
            self.assertEqual(out["texto"], "oi")
            self.assertIn("falha_releitura", out["alertas"])

    def test_arquivo_invalido_e_vazio(self):
        with TemporaryDirectory() as d:
            txt = Path(d) / "nota.txt"; txt.write_text("x")
            with self.assertRaises(ValueError):
                m.decode(FakeModel(), txt)
            vazio = Path(d) / "vazio.wav"; wav(vazio, 0)
            m._AUDIO.clear()
            with self.assertRaises(ValueError):
                m.decode(FakeModel(), vazio)

    def test_trecho_tem_horario_absoluto(self):
        with TemporaryDirectory() as d:
            arq = Path(d) / "longo.wav"; wav(arq, 40)
            m._AUDIO.clear()
            r = m.decode(FakeModel("um dois"), arq, trecho=(20, 25))
            self.assertAlmostEqual(r["segmentos"][0]["inicio_s"], 20.1, places=3)
            self.assertLessEqual(r["segmentos"][0]["fim_s"], 25)

    def test_lote_continua_apos_arquivo_corrompido(self):
        with TemporaryDirectory() as d:
            bom = Path(d) / "bom.wav"; wav(bom, 1)
            ruim = Path(d) / "ruim.wav"; ruim.write_bytes(b"RIFFxxxxWAVE")
            args = SimpleNamespace(device="cpu", threads=1, sem_vad=False, vocabulario=False, reler=False)
            feitos = []
            def falso(a, loaded=None):
                m._AUDIO.clear(); m.decode(FakeModel(), a.arquivo); feitos.append(a.arquivo)
            with mock.patch.object(m, "load_model", return_value=(FakeModel(), {})), \
                 mock.patch.object(m, "transcribe_file", side_effect=falso):
                falhas = m.batch([str(ruim), str(bom)], args)
            self.assertEqual(falhas, [str(ruim)])
            self.assertEqual(feitos, [str(bom)])


@PRECISA_FW
class Exportacao(unittest.TestCase):
    def test_txt_json_srt_coerentes(self):
        with TemporaryDirectory() as d:
            arq = Path(d) / "fala.wav"; wav(arq, 2)
            m._AUDIO.clear()
            r = m.transcribe(FakeModel("o valor é 10 reais", .95), arq)
            out = Path(d) / "saida"
            m.export(out, r)
            srt = out.with_suffix(".srt").read_text(encoding="utf-8-sig")
            self.assertIn("o valor é 10 reais", srt)
            rev = out.with_suffix(".revisao.txt").read_text(encoding="utf-8")
            self.assertIn("verificar valores ou negações", rev)


if __name__ == "__main__":
    unittest.main()
