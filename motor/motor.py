from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

USAR_REVISAO = True
ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "modelos" / "large-v3"
REPO = "Systran/faster-whisper-large-v3"
REVISION = "edaa852ec7e145841d8ffdb056a99866b5f0a478"
MODEL_SHA256 = "69f74147e3334731bc3a76048724833325d2ec74642fb52620eda87352e3d4f1"
REQUIRED = ("config.json", "model.bin", "preprocessor_config.json", "tokenizer.json", "vocabulary.json")
VERSION = "1.2.1"  # versão exigida do faster-whisper (não é a versão deste motor)
VERSAO_MOTOR = "1.3.0-candidata"
THREADS = min(8, max(1, (os.cpu_count() or 2) // 2))
EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".webm", ".flac", ".ogg", ".aac", ".mov", ".mkv"}

# ---------------------------------------------------------------------------
# Perfis de comportamento (ver README, seção "Perfis e reversão").
# "original" reproduz exatamente a versão 1.2.1 distribuída. "candidata" liga
# as melhorias. Cada chave pode ser desligada isoladamente em perfil.json ou
# pela variável MOTOR_AJUSTES, por exemplo: MOTOR_AJUSTES="janelas_longas=0".
# ---------------------------------------------------------------------------
PERFIS = {
    "original": {
        "vad_acima_s": 8,             # filtro de voz só acima desta duração
        "prompt_coloquial": False,    # contexto coloquial PT-BR na primeira leitura (experimental)
        "dupla_coloquial_ate_s": 0,   # 2ª leitura com contexto coloquial em falas até N s (0 = desligada)
        "gatilho_ampliado": False,    # releitura também quando falta palavra sobre voz detectada
        "selecao_cobertura": False,   # seleção por cobertura temporal + confiança local
        "janelas_longas": False,      # releitura local de trechos duvidosos acima de 30 s
        "horarios_seguros": False,    # SRT/JSON dentro da duração e em ordem
    },
    "candidata": {
        "vad_acima_s": 8,
        "prompt_coloquial": False,
        "dupla_coloquial_ate_s": 8,
        "gatilho_ampliado": True,
        "selecao_cobertura": True,
        "janelas_longas": True,
        "horarios_seguros": True,
    },
}
PERFIL_PADRAO = "candidata"
PERFIL_ARQUIVO = ROOT / "perfil.json"

def _valor(texto, modelo):
    if isinstance(modelo, bool):
        return str(texto).strip().casefold() in ("1", "true", "sim", "yes", "on")
    if isinstance(modelo, (int, float)):
        return type(modelo)(float(texto))
    return str(texto)

def carregar_perfil():
    """Perfil ativo: MOTOR_PERFIL > perfil.json > PERFIL_PADRAO, com ajustes por chave."""
    nome, ajustes = PERFIL_PADRAO, {}
    if PERFIL_ARQUIVO.is_file():
        try:
            data = json.loads(PERFIL_ARQUIVO.read_text(encoding="utf-8-sig"))
            nome = data.get("perfil", nome)
            ajustes.update(data.get("ajustes") or {})
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"perfil.json inválido: {exc}") from exc
    nome = os.environ.get("MOTOR_PERFIL", nome).strip() or PERFIL_PADRAO
    if nome not in PERFIS:
        raise RuntimeError(f"Perfil desconhecido: {nome}. Use: {', '.join(PERFIS)}")
    for item in filter(None, os.environ.get("MOTOR_AJUSTES", "").split(",")):
        chave, _, valor = item.partition("=")
        ajustes[chave.strip()] = valor
    cfg = dict(PERFIS[nome])
    for chave, valor in ajustes.items():
        if chave not in cfg:
            raise RuntimeError(f"Ajuste desconhecido: {chave}")
        cfg[chave] = valor if type(valor) is type(cfg[chave]) else _valor(valor, cfg[chave])
    cfg["perfil"] = nome
    return cfg

CFG = carregar_perfil()

def definir_perfil(nome):
    """Grava perfil.json; vale para o menu, os atalhos e benchmark.py."""
    if nome not in PERFIS:
        raise SystemExit(f"Perfil desconhecido: {nome}. Use: {', '.join(PERFIS)}")
    save_json(PERFIL_ARQUIVO, {"perfil": nome, "ajustes": {}})
    global CFG
    CFG = carregar_perfil()
    print(f"Perfil ativo: {CFG['perfil']}")
    print(json.dumps(CFG, ensure_ascii=False, indent=2))

def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def now():
    return datetime.now(timezone.utc).isoformat()

def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    os.replace(tmp, path)

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def model_files_ok(path=None):
    path=path or MODEL_DIR
    path = Path(path)
    missing = [f for f in REQUIRED if not (path / f).is_file() or (path / f).stat().st_size == 0]
    if missing:
        raise RuntimeError("Modelo incompleto. Execute PREPARAR.bat. Faltam: " + ", ".join(missing))
    actual = digest(path / "model.bin")
    if actual != MODEL_SHA256:
        raise RuntimeError("SHA-256 dos pesos não confere. Não execute este modelo.")
    for name in REQUIRED:
        if name.endswith(".json"):
            read_json(path / name)
    return actual

def prepare_model():
    # Único comando que usa a rede: baixa arquivos públicos, não lê nenhum áudio.
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["HF_HUB_OFFLINE"] = "0"
    os.environ["HF_ENDPOINT"] = "https://huggingface.co"
    from huggingface_hub import snapshot_download
    try:
        model_files_ok()
        print("Modelo local já verificado.")
        return
    except (OSError, ValueError, RuntimeError):
        pass
    print("Baixando",REPO,". Nenhum áudio será enviado.",flush=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    try:
        snapshot_download(repo_id=REPO, revision=REVISION, local_dir=str(MODEL_DIR),
                          allow_patterns=list(REQUIRED), token=False, max_workers=2)
    except Exception as exc:
        # A listagem do repositório pode responder 429. Baixa arquivo a arquivo
        # pela mesma revisão fixa; o SHA-256 é conferido logo abaixo.
        print("Listagem indisponível (",type(exc).__name__,"). Baixando arquivo a arquivo.",flush=True)
        from huggingface_hub import hf_hub_download
        for name in REQUIRED:
            hf_hub_download(repo_id=REPO, filename=name, revision=REVISION,
                            local_dir=str(MODEL_DIR), token=False)
    actual = model_files_ok()
    save_json(MODEL_DIR / "origem.json", {"repo": REPO, "revision": REVISION, "sha256": actual,
                                         "arquivos_sha256": {f: digest(MODEL_DIR/f) for f in REQUIRED},
                                         "verificado_em": now()})
    print("Modelo instalado e SHA-256 confirmado.")

def offline():
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"

def tokens(text):
    text = unicodedata.normalize("NFC", text).casefold()
    # Preserva acentos, negações e números. Não transforma palavras em números.
    return re.findall(r"[+-]?\d+(?:[.,]\d+)*|[^\W\d_]+", text, re.UNICODE)

def edits(ref, hyp):
    # Distância Levenshtein, desempate determinístico; memória O(len(hyp)).
    prev = [(j, 0, 0, j) for j in range(len(hyp)+1)]  # total, substituições, deleções, inserções
    for i, a in enumerate(ref, 1):
        cur = [(i, 0, i, 0)]
        for j, b in enumerate(hyp, 1):
            if a == b:
                cur.append(prev[j-1])
                continue
            v = prev[j-1]; sub = (v[0]+1, v[1]+1, v[2], v[3])
            v = prev[j]; delete = (v[0]+1, v[1], v[2]+1, v[3])
            v = cur[j-1]; insert = (v[0]+1, v[1], v[2], v[3]+1)
            cur.append(min((sub, delete, insert), key=lambda x: x[0]))
        prev = cur
    return prev[-1]

CRITICAL = re.compile(r"(?:r\$|us\$|€|\$|[+-]?\d+(?:[.,]\d+)*%?|%|(?<!\w)(?:não|nunca|nem|sem|zero|dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez|cem|mil|milhão|milhões|reais|dólares|centavos)(?!\w))", re.I)
def critical_signature(text):
    return CRITICAL.findall(unicodedata.normalize("NFC", text).casefold())

def char_distance(a,b):
    # Levenshtein bit-paralelo para o CER; o WER continua com alinhamento explícito.
    if len(a)>len(b): a,b=b,a
    if not a: return len(b)
    masks={}
    for i,ch in enumerate(a): masks[ch]=masks.get(ch,0)|(1<<i)
    score=len(a)
    top=1<<(score-1)
    pos,neg=-1,0
    for ch in b:
        eq=masks.get(ch,0)
        x=eq|neg
        d=(((eq&pos)+pos)^pos)|eq
        plus=neg|~(d|pos)
        minus=pos&d
        score+=bool(plus&top)-bool(minus&top)
        plus=(plus<<1)|1
        pos=(minus<<1)|~(x|plus)
        neg=plus&x
    return score

def metrics(ref, hyp):
    if not isinstance(ref, str) or not tokens(ref):
        return None
    a, b = tokens(ref), tokens(hyp)
    total, sub, delete, insert = edits(a,b)
    chars_a, chars_b = list("".join(a)), list("".join(b))
    ce = char_distance(chars_a, chars_b)
    return {"erros_palavras":total,"palavras_referencia":len(a),"wer":total/len(a),
            "substituicoes":sub,"delecoes":delete,"insercoes":insert,
            "erros_caracteres":ce,"caracteres_referencia":len(chars_a),"cer":ce/len(chars_a),
            "exato":total==0,"divergencia_critica_heuristica":critical_signature(ref)!=critical_signature(hyp)}

def summary(rows):
    valid = [r["metricas"] for r in rows if r.get("metricas") is not None]
    good = [r for r in rows if r.get("estado")=="concluido"]
    n = sum(r["palavras_referencia"] for r in valid)
    c = sum(r["caracteres_referencia"] for r in valid)
    err=sum(r["erros_palavras"] for r in valid)
    return {"assertividade_pct":100*(n-err)/n if n else None,
            "substituicoes":sum(r["substituicoes"] for r in valid),
            "delecoes":sum(r["delecoes"] for r in valid),
            "insercoes":sum(r["insercoes"] for r in valid),
            "previstos":len(rows),"inferencias_concluidas":len(good),
            "erros_execucao":sum(r.get("estado")=="falha" for r in rows),
            "avaliados_com_referencia":len(valid),"palavras_referencia":n,
            "erros_palavras":sum(r["erros_palavras"] for r in valid),
            "wer":sum(r["erros_palavras"] for r in valid)/n if n else None,
            "cer":sum(r["erros_caracteres"] for r in valid)/c if c else None,
            "frases_exatas":sum(r["exato"] for r in valid),
            "divergencias_criticas_heuristicas":sum(r["divergencia_critica_heuristica"] for r in valid),
            "tempo_inferencia_s":round(sum(r["tempo_s"] for r in good),3) if good and all("tempo_s" in r for r in good) else None,
            "duracao_audio_s":round(sum(r.get("duracao_s",0) for r in good),3)}

def flag_text(text, seconds):
    t = tokens(text)
    flags = []
    if not t:
        flags.append("texto_vazio")
    if seconds > 0 and len(text)/seconds > 24:
        flags.append("volume_textual_atipico")
    # Detecta laços curtos, incluindo palavra repetida e frases repetidas.
    for size in range(1, min(16,len(t)//3)+1):
        if any(t[i:i+size]==t[i+size:i+2*size]==t[i+2*size:i+3*size]
               for i in range(len(t)-3*size+1)):
            # Três palavras iguais podem ser fala real. Apenas sinalizar.
            flags.append("repeticao_consecutiva")
            break
    return flags

def serial(value):
    if value is None:
        return None
    f = float(value)
    return f if math.isfinite(f) else None

def load_model(device="cpu", threads=THREADS, workers=1):
    import onnxruntime as ort
    ort.disable_telemetry_events()
    offline()
    h = model_files_ok()
    from faster_whisper import WhisperModel
    if importlib.metadata.version("av")!="18.1.1":
        raise RuntimeError("Este pacote foi validado com av==18.1.1. Reinstale requirements.txt.")
    current = importlib.metadata.version("faster-whisper")
    if current != VERSION:
        raise RuntimeError(f"Versão esperada {VERSION}; instalada {current}. Execute PREPARAR.bat.")
    compute = "int8" if device == "cpu" else "float16"
    print(f"Carregando {MODEL_DIR.name} | {device} | {compute} | {threads} threads",flush=True)
    model = WhisperModel(str(MODEL_DIR), device=device, compute_type=compute,
                         cpu_threads=threads, num_workers=workers, local_files_only=True)
    return model, {"motor":"faster-whisper","versao":current,
                   "ctranslate2":importlib.metadata.version("ctranslate2"),
                   "repo":REPO,"revision":REVISION,"sha256":h,"device":device,
                   "compute_type":compute,"threads":threads,"python":platform.python_version(),
                   "sistema":platform.system(),"lingua":"pt","task":"transcribe",
                   "perfil":dict(CFG),"versao_motor":VERSAO_MOTOR}

def loop_score(text, seconds):
    """Exige repetição longa ou densidade incompatível com fala comum."""
    t=tokens(text)
    if not t: return 0
    score=0
    for k in range(1,min(13,len(t)//5+1)):
        seq=0
        for i in range(k,len(t)):
            seq=seq+1 if t[i]==t[i-k] else 0
            if seq>=4*k and seq+k>=10:
                score=max(score,seq+k)
    if len(t)>max(12,seconds*7) and "repeticao_consecutiva" in flag_text(text,seconds):
        score=max(score,len(t))
    return score

def choose(raw, retry):
    if not tokens(retry["texto"]):
        # Se a única alternativa é um laço extremo, sinalizar ausência de fala
        # legível. A leitura original segue integral no JSON.
        if loop_score(raw["texto"],raw["duracao_s"])>0 and len(tokens(raw["texto"]))>max(40,8*raw["duracao_s"]):
            return retry
        return raw
    if loop_score(retry["texto"],retry["duracao_s"])>=loop_score(raw["texto"],raw["duracao_s"]): return raw
    return retry

def primeira(model,path,*,vad=True,hotwords=None,progress=False):
    raw=decode(model,path,vad=vad,hotwords=hotwords,progress=progress)
    if not loop_score(raw["texto"],raw["duracao_s"]):return raw
    try:
        alt=decode(model,path,vad=vad,hotwords=hotwords,progress=progress,retry=True)
    except Exception as err:
        raw["alertas"].append("falha_releitura")
        raw["erro_releitura"]=str(err)
        return raw
    best=choose(raw,alt)
    return {**best,"leitura_original":raw,"leitura_protegida":alt,
            "selecionada":"original" if best is raw else "protegida",
            "tempo_s":raw["tempo_s"]+alt["tempo_s"],
            "alertas":best["alertas"]+["repeticao_detectada_conferir"]}

PROMPT_REFINO = "Conversa em português do Brasil, com pausas e hesitações."
# Estilo, não instrução: o Whisper imita a grafia do contexto (né, tá, pra, hum).
# Experimental: nos 100 de desenvolvimento reduziu omissões, mas inseriu "não"
# em dois trechos e piorou falas preparadas. Desligado por padrão.
PROMPT_COLOQUIAL = "Então, é... tipo, eu acho que, né, a gente tá, hum, pra ver isso aí. Ah, sim, sim."
_AUDIO = {}

def carregar_audio(path):
    """Decodifica com PyAV em memória (nenhuma chamada HTTP) e guarda só o último arquivo."""
    path=Path(path).resolve()
    if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
        raise ValueError("Arquivo de áudio ou vídeo inválido.")
    st=path.stat()
    key=(str(path),st.st_mtime_ns,st.st_size)
    if _AUDIO.get("chave")!=key:
        from faster_whisper.audio import decode_audio
        audio=decode_audio(str(path), sampling_rate=16000)
        _AUDIO.clear()
        _AUDIO.update(chave=key,audio=audio)
    return _AUDIO["audio"]

def opcoes(seconds,*,vad=True,hotwords=None,retry=False,refine=False,cfg=None):
    cfg=cfg or CFG
    opts = {"language":"pt","task":"transcribe","beam_size":5,"temperature":0.0,
            "condition_on_previous_text":False,"word_timestamps":True,
            "vad_filter":bool(vad and seconds>cfg["vad_acima_s"]),
            "vad_parameters":{"min_silence_duration_ms":500,"speech_pad_ms":400},
            "compression_ratio_threshold":2.4,"log_prob_threshold":-1.0,
            "no_speech_threshold":0.6,"hallucination_silence_threshold":2.0}
    if cfg["prompt_coloquial"] and not refine:
        opts["initial_prompt"]=PROMPT_COLOQUIAL
    if refine:
        opts.update(beam_size=6,no_repeat_ngram_size=5,vad_filter=False,initial_prompt=PROMPT_REFINO)
    if retry:
        opts.update(no_repeat_ngram_size=4,beam_size=3,repetition_penalty=1.12)
        if seconds<=25:
            opts["max_new_tokens"]=min(360,round(14*seconds+24))
    if hotwords:
        opts["hotwords"]=hotwords
    return opts

def decode(model, path, *, vad=True, hotwords=None, progress=False,retry=False,refine=False,
           trecho=None, opts_extra=None):
    """Uma leitura completa. `trecho=(inicio,fim)` lê só essa janela e devolve horários absolutos."""
    start=time.monotonic()
    audio = carregar_audio(path)
    total = len(audio)/16000
    if total <= 0:
        raise ValueError("Áudio vazio.")
    offset=0.0
    if trecho is not None:
        a=max(0,int(trecho[0]*16000)); b=min(len(audio),int(trecho[1]*16000))
        if b-a<1600: raise ValueError("Trecho curto demais para releitura.")
        audio=audio[a:b]; offset=a/16000
    seconds=len(audio)/16000
    opts=opcoes(seconds,vad=vad,hotwords=hotwords,retry=retry,refine=refine)
    if opts_extra: opts.update(opts_extra)
    shift=0.0
    if refine:
        import numpy as np
        audio=np.pad(audio,(5600,8000))
        shift=.35
    gen, info = model.transcribe(audio, **opts)
    segments=[]
    for seg in gen:  # Consume o gerador; é aqui que ocorre a inferência real.
        row={"inicio_s":serial(seg.start),"fim_s":serial(seg.end),"texto":seg.text.strip(),
             "avg_logprob":serial(seg.avg_logprob),"compression_ratio":serial(seg.compression_ratio),
             "no_speech_prob":serial(seg.no_speech_prob),"palavras":[]}
        for w in (seg.words or []):
            row["palavras"].append({"inicio_s":serial(w.start),"fim_s":serial(w.end),
                                     "texto":w.word,"probabilidade_modelo":serial(w.probability)})
        if refine or offset:
            for item in [row]+row["palavras"]:
                for key in ("inicio_s","fim_s"):
                    if item[key] is not None:
                        item[key]=round(min(offset+seconds,max(offset,item[key]-shift+offset)),3)
        row["alertas"]=flag_text(row["texto"],max(.1,seg.end-seg.start))
        if row["avg_logprob"] is not None and row["avg_logprob"] < -1:
            row["alertas"].append("logprob_baixo")
        if row["compression_ratio"] is not None and row["compression_ratio"] > 2.4:
            row["alertas"].append("compressao_atipica")
        if any(w["probabilidade_modelo"] is not None and w["probabilidade_modelo"]<0.45 for w in row["palavras"]):
            row["alertas"].append("conferir_palavras")
        segments.append(row)
        if progress:
            print(f"  {min(100,100*seg.end/seconds):5.1f}% | {seg.end:.1f}s/{seconds:.1f}s",flush=True)
    text=" ".join(s["texto"] for s in segments if s["texto"]).strip()
    alerts=flag_text(text,seconds)
    if any(s["alertas"] for s in segments):
        alerts.append("trechos_para_revisao")
    return {"texto":text,"segmentos":segments,"alertas":alerts,"duracao_s":round(seconds,3),
            "tempo_s":round(time.monotonic()-start,3),"opcoes":opts,
            "duracao_apos_vad_s":serial(getattr(info,"duration_after_vad",None))}

def confianca(result):
    words=[w["probabilidade_modelo"] for seg in result["segmentos"]
           for w in seg["palavras"] if w["probabilidade_modelo"] is not None]
    return sum(words)/len(words) if words else 0.0

def palavras(result):
    return [w for seg in result.get("segmentos",[]) for w in seg.get("palavras",[])
            if w.get("inicio_s") is not None and w.get("fim_s") is not None]

def regioes_fala(audio, threshold=.5):
    """Regiões com voz pelo Silero VAD embutido no faster-whisper (sem dependência nova)."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    opts=VadOptions(threshold=threshold,min_speech_duration_ms=120,min_silence_duration_ms=300,speech_pad_ms=60)
    return [(round(c["start"]/16000,3),round(c["end"]/16000,3)) for c in get_speech_timestamps(audio,opts)]

def cobertura(result, regioes, folga=.2):
    """Fração da voz detectada que está sob alguma palavra transcrita (0 a 1).

    Uma leitura que omite um trecho de fala deixa voz descoberta; a média de
    confiança não enxerga isso. Retorna None se não houver voz detectada."""
    total=sum(b-a for a,b in regioes)
    if total<=0: return None
    spans=sorted((w["inicio_s"]-folga,w["fim_s"]+folga) for w in palavras(result))
    coberto=0.0
    for a,b in regioes:
        for x,y in spans:
            if y<=a: continue
            if x>=b: break
            coberto+=max(0,min(b,y)-max(a,x))
            a=max(a,min(b,y))
            if a>=b: break
    return min(1.0,coberto/total)

def prob_minima(result):
    ps=[w["probabilidade_modelo"] for w in palavras(result) if w.get("probabilidade_modelo") is not None]
    return min(ps) if ps else 0.0

def revisar(raw):
    if raw["duracao_s"]>30 or raw.get("leitura_original"):return False
    if CFG["gatilho_ampliado"] and raw.get("fala_vad"):
        c=cobertura(raw,raw["fala_vad"])
        if c is not None and c<GATILHO_COBERTURA:return True
    return (not tokens(raw["texto"]) or confianca(raw)<0.72 or
            (raw["duracao_s"]<2 and confianca(raw)<0.87) or
            ("trechos_para_revisao" in raw["alertas"] and raw["duracao_s"]<5))

GATILHO_COBERTURA=.85  # perfil gatilho_ampliado: releitura se < 85% da voz tem palavras

def selecionar(raw,alt):
    orig,novo=tokens(raw["texto"]),tokens(alt["texto"])
    if not novo or novo==orig: return raw
    if critical_signature(raw["texto"])!=critical_signature(alt["texto"]):return raw
    if loop_score(alt["texto"],alt["duracao_s"]):return raw
    if len(novo)>max(4,6*raw["duracao_s"]) or len(novo)<len(orig)*.6:return raw
    if len(novo)>len(orig)+max(3,len(orig)//2):return raw
    v=" ".join(novo)
    if any(bad in v for bad in ("legendas pela","obrigado por assistir","inscreva se","pausas e hesitações","conversa em português")):return raw
    if confianca(alt)>=max(.55,confianca(raw)+.04):return alt
    if CFG["selecao_cobertura"] and recupera_fala(raw,alt):return alt
    return raw

# Limiares da seleção por cobertura (perfil: selecao_cobertura).
COB_GANHO=.10      # a releitura precisa cobrir +10 p.p. da voz detectada
COB_MARGEM=.05     # e pode ter confiança média até 0,05 abaixo da primeira
COB_MINIMA=.55     # piso absoluto de confiança média

def recupera_fala(raw,alt):
    """Aceita releitura mais longa só se as palavras novas caem sobre voz detectada.

    Evita o viés da média de confiança, que favorece respostas curtas que
    omitiram palavras, sem aceitar texto inventado no silêncio."""
    reg=raw.get("fala_vad") or alt.get("fala_vad")
    if not reg:return False
    if len(tokens(alt["texto"]))<=len(tokens(raw["texto"])):return False
    c0,c1=cobertura(raw,reg),cobertura(alt,reg)
    if c0 is None or c1 is None or c1<c0+COB_GANHO:return False
    fora=lambda r:sum(1 for w in palavras(r) if not any(a-.3<=(w["inicio_s"]+w["fim_s"])/2<=b+.3 for a,b in reg))
    if fora(alt)>fora(raw):return False
    return confianca(alt)>=max(COB_MINIMA,confianca(raw)-COB_MARGEM)

def escolher_coloquial(neutra,coloquial,regioes):
    """Prefere a leitura coloquial (mantém né, tá, pra, repetições) só se for segura.

    Volta à neutra quando as duas discordam em valor ou negação, quando a
    coloquial repete em laço, põe palavras fora da voz detectada ou cresce
    demais. Nos 100 de desenvolvimento, o contexto coloquial sozinho inseriu
    "não" em dois trechos; esta trava devolve a leitura neutra nesses casos."""
    if not tokens(coloquial["texto"]):return neutra
    if critical_signature(neutra["texto"])!=critical_signature(coloquial["texto"]):return neutra
    if loop_score(coloquial["texto"],coloquial["duracao_s"]):return neutra
    n,c=len(tokens(neutra["texto"])),len(tokens(coloquial["texto"]))
    if c>n+max(3,n//2):return neutra
    if regioes:
        fora=lambda r:sum(1 for w in palavras(r) if not any(a-.3<=(w["inicio_s"]+w["fim_s"])/2<=b+.3 for a,b in regioes))
        if fora(coloquial)>fora(neutra):return neutra
    return coloquial

def _ajustar_curto(model,path,raw,hotwords=None):
    if CFG["selecao_cobertura"] or CFG["gatilho_ampliado"] or CFG["dupla_coloquial_ate_s"]:
        if raw["duracao_s"]<=30 and "fala_vad" not in raw:
            raw["fala_vad"]=regioes_fala(carregar_audio(path))
    base=raw
    if (CFG["dupla_coloquial_ate_s"] and raw["duracao_s"]<=CFG["dupla_coloquial_ate_s"]
            and not raw.get("leitura_original") and not CFG["prompt_coloquial"]):
        col=decode(model,path,hotwords=hotwords,opts_extra={"initial_prompt":PROMPT_COLOQUIAL})
        escolhida=escolher_coloquial(raw,col,raw.get("fala_vad"))
        if escolhida is col:
            raw={**col,"fala_vad":base.get("fala_vad"),"tempo_s":base["tempo_s"]+col["tempo_s"]}
        else:
            raw={**base,"tempo_s":base["tempo_s"]+col["tempo_s"]}
        raw["leitura_coloquial"]={"texto":col["texto"],"usada":escolhida is col,"tempo_s":col["tempo_s"]}
    if not revisar(raw):
        return raw if raw is base else {**raw,"base_v3":base}
    alt=decode(model,path,hotwords=hotwords,refine=True)
    if "fala_vad" in raw: alt["fala_vad"]=raw["fala_vad"]
    best=selecionar(raw,alt)
    extra={} if raw is base else {"leitura_escolhida_antes_revisao":raw["texto"]}
    return {**best,**extra,"base_v3":base,"revisao_v3":alt,
            "selecionada":"base" if best is raw else "revisao",
            "tempo_s":raw["tempo_s"]+alt["tempo_s"],
            "alertas":best["alertas"]+["conferir_releitura"]}

def ajustar(model,path,raw,hotwords=None):
    """Rota única de revisão, usada pelo menu (transcribe) e por benchmark.py."""
    out=_ajustar_curto(model,path,raw,hotwords)
    if CFG["janelas_longas"] and raw["duracao_s"]>30:
        try:
            out=revisar_longo(model,path,out,hotwords)
        except Exception as exc:
            out={**out,"erro_releitura_local":str(exc),"alertas":out["alertas"]+["falha_releitura_local"]}
        if out is not raw: out.setdefault("base_v3",raw)
    if CFG["horarios_seguros"]: out=horarios_seguros(out)
    return out

FRASES_SUSPEITAS=("legendas pela","obrigado por assistir","inscreva se","pausas e hesitações","conversa em português")

def _media(ws):
    ps=[w["probabilidade_modelo"] for w in ws if w.get("probabilidade_modelo") is not None]
    return sum(ps)/len(ps) if ps else 0.0

def _texto(ws):
    return "".join(w["texto"] for w in ws).strip()

def regioes_duvidosas(result, regioes=(), contexto=3.0, max_fracao=.25):
    """Núcleos a reler: segmentos com alerta e voz descoberta (> 1 s) entre palavras.

    Devolve [(inicio, fim)] em horários absolutos, unidos quando próximos e
    limitados a `max_fracao` da duração total para conter o custo em CPU."""
    total=result["duracao_s"]
    alvos=[]
    for seg in result["segmentos"]:
        if seg["inicio_s"] is None or seg["fim_s"] is None: continue
        if {"logprob_baixo","compressao_atipica","conferir_palavras","repeticao_consecutiva"} & set(seg["alertas"]):
            alvos.append([seg["inicio_s"],seg["fim_s"]])
    ws=palavras(result)
    for a,b in regioes:
        dentro=[w for w in ws if w["fim_s"]>a and w["inicio_s"]<b]
        cob=sum(max(0,min(b,w["fim_s"]+.2)-max(a,w["inicio_s"]-.2)) for w in dentro)
        if (b-a)-cob>1.0:
            alvos.append([a,b])
    alvos.sort()
    unidos=[]
    for a,b in alvos:
        if unidos and a-unidos[-1][1]<contexto: unidos[-1][1]=max(unidos[-1][1],b)
        else: unidos.append([a,b])
    escolhidos,usado=[],0.0
    for a,b in sorted(unidos,key=lambda r:r[0]-r[1]):  # maiores primeiro
        custo=b-a+2*contexto
        if b-a>25 or usado+custo>max_fracao*total: continue
        escolhidos.append((round(max(0,a),3),round(min(total,b),3)))
        usado+=custo
    return sorted(escolhidos)

def aceitar_nucleo(antes, depois, duracao):
    """Mesmas travas da seleção curta, aplicadas a um núcleo de janela local."""
    t0,t1=_texto(antes),_texto(depois)
    orig,novo=tokens(t0),tokens(t1)
    if not novo or novo==orig: return False
    if critical_signature(t0)!=critical_signature(t1): return False
    if loop_score(t1,duracao): return False
    if len(novo)>max(4,6*duracao) or len(novo)<len(orig)*.8: return False
    if any(bad in " ".join(novo) for bad in FRASES_SUSPEITAS): return False
    if not orig: return _media(depois)>=.6
    return _media(depois)>=max(.55,_media(antes)+.04)

def revisar_longo(model,path,raw,hotwords=None,contexto=3.0):
    """Releitura local para gravações acima de 30 s (perfil: janelas_longas).

    Cada região duvidosa é relida com `contexto` segundos de áudio real nas
    bordas; só as palavras cujo centro cai no núcleo podem substituir as
    originais. Horários continuam absolutos. Falha em uma janela conserva o
    texto original daquele trecho."""
    audio=carregar_audio(path)
    regioes=regioes_fala(audio)
    nucleos=regioes_duvidosas(raw,regioes,contexto)
    if not nucleos: return raw
    segs=[dict(s,palavras=list(s["palavras"])) for s in raw["segmentos"]]
    log,gasto=[],0.0
    for a,b in nucleos:
        try:
            alt=decode(model,path,vad=False,hotwords=hotwords,trecho=(max(0,a-contexto),min(raw["duracao_s"],b+contexto)),
                       opts_extra={"hallucination_silence_threshold":None})
        except Exception as exc:
            log.append({"inicio_s":a,"fim_s":b,"estado":"falha","erro":str(exc)}); continue
        gasto+=alt["tempo_s"]
        meio=lambda w:(w["inicio_s"]+w["fim_s"])/2
        novos=[w for w in palavras(alt) if a<=meio(w)<=b]
        afetados=[s for s in segs if s["inicio_s"] is not None and s["fim_s"] is not None
                  and s["fim_s"]>a and s["inicio_s"]<b]
        antes=[w for s in afetados for w in s["palavras"] if a<=meio(w)<=b]
        ok=aceitar_nucleo(antes,novos,b-a)
        log.append({"inicio_s":a,"fim_s":b,"estado":"trocado" if ok else "mantido",
                    "antes":_texto(antes),"depois":_texto(novos)})
        if not ok: continue
        for s in afetados:
            s["palavras"]=[w for w in s["palavras"] if not a<=meio(w)<=b]
            s["texto"]=_texto(s["palavras"])
            if s["palavras"]:  # o segmento parcial passa a cobrir só o que restou
                s["inicio_s"],s["fim_s"]=s["palavras"][0]["inicio_s"],s["palavras"][-1]["fim_s"]
        segs.append({"inicio_s":novos[0]["inicio_s"],"fim_s":novos[-1]["fim_s"],"texto":_texto(novos),
                     "avg_logprob":None,"compression_ratio":None,"no_speech_prob":None,
                     "palavras":novos,"alertas":["releitura_local"]})
    segs=[s for s in segs if s["texto"]]
    segs.sort(key=lambda s:(s["inicio_s"] if s["inicio_s"] is not None else 0))
    texto=" ".join(s["texto"] for s in segs if s["texto"]).strip()
    trocas=sum(x["estado"]=="trocado" for x in log)
    alertas=raw["alertas"]+(["releitura_local"] if trocas else [])+(["falha_releitura_local"] if any(x["estado"]=="falha" for x in log) else [])
    return {**raw,"texto":texto,"segmentos":segs,"alertas":alertas,"base_longa":raw,
            "releituras_locais":log,"tempo_s":round(raw["tempo_s"]+gasto,3)}

def horarios_seguros(result):
    """Mantém segmentos e palavras em ordem, dentro de [0, duração] e com fim >= início."""
    total=result.get("duracao_s") or 0
    def fix(x):
        for k in ("inicio_s","fim_s"):
            if x.get(k) is not None: x[k]=round(min(total,max(0.0,x[k])),3)
        if x.get("inicio_s") is not None and x.get("fim_s") is not None and x["fim_s"]<x["inicio_s"]:
            x["fim_s"]=x["inicio_s"]
    for s in result.get("segmentos",[]):
        fix(s)
        for w in s.get("palavras",[]): fix(w)
    result["segmentos"]=sorted(result.get("segmentos",[]),key=lambda s:(s["inicio_s"] is None, s["inicio_s"] or 0))
    return result

def transcribe(model,path,*,vad=True,hotwords=None,progress=False):
    raw=primeira(model,path,vad=vad,hotwords=hotwords,progress=progress)
    if not USAR_REVISAO: return raw
    try:return ajustar(model,path,raw,hotwords)
    except Exception as exc:
        out={**raw,"erro_releitura":str(exc),"alertas":raw["alertas"]+["falha_releitura"]}
        return horarios_seguros(out) if CFG["horarios_seguros"] else out

def check_manifest(base=ROOT):
    base=Path(base).resolve()
    data=read_json(base/"manifesto.json")
    seen=set()
    for r in data["amostras"]:
        path=(base/r["arquivo"]).resolve()
        if not path.is_relative_to(base) or not path.is_file():
            raise ValueError("Amostra fora da pasta ou ausente: "+r["id"])
        if r["id"] in seen or digest(path)!=r["sha256"]:
            raise ValueError("ID duplicado ou hash incompatível: "+r["id"])
        seen.add(r["id"])
    return data["amostras"]

def reviewed_refs(rows, path=ROOT/"referencias_humanas.csv"):
    allowed={r["id"]:r["sha256"] for r in rows if r["grupo"]=="humano"}
    result={}
    if not Path(path).exists():
        return result
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,delimiter=";"):
            if r["revisada"].strip().casefold() not in ("sim","yes","true","1"):
                continue
            key=r["id"]
            if key not in allowed or r["sha256"]!=allowed[key] or key in result:
                raise ValueError("Referência humana inválida ou duplicada: "+key)
            if not tokens(r["referencia"]):
                raise ValueError("Referência revisada vazia: "+key)
            result[key]=r["referencia"].strip()
    return result

def run_id():
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")

def benchmark(args):
    rows=check_manifest()
    refs=reviewed_refs(rows)
    selected=[r for r in rows if args.grupo=="todos" or args.grupo==r["grupo"]]
    path=ROOT/"resultados"/f"avaliacao_{run_id()}.json"
    report={"criado_em":now(),"estado":"iniciando","inferencia_real":False,"modelo":None,
            "observacao":"WER sintético não representa precisão humana. 50 trechos humanos sobrepostos de 2 gravações. Nenhuma referência gerada automaticamente.",
            "resultados":[{"id":r["id"],"grupo":r["grupo"],"condicao":r["condicao"],"sha256":r["sha256"],
                           "estado":"pendente","metricas":None} for r in selected]}
    def persist():
        report["resumo"]={g:summary([r for r in report["resultados"] if r["grupo"]==g])
                          for g in ("sintetico","humano")}
        save_json(path,report)
    persist()
    try:
        model, cfg=load_model(args.device,args.threads)
        report["modelo"]=cfg;report["estado"]="executando";persist()
        for i,(r,out) in enumerate(zip(selected,report["resultados"]),1):
            print(f"[{i}/{len(selected)}] {r['id']} ",flush=True)
            try:
                result=transcribe(model,ROOT/r["arquivo"],vad=not args.sem_vad)
                ref=r["referencia"] if r["grupo"]=="sintetico" else refs.get(r["id"])
                out.update(result,estado="concluido",referencia=ref,metricas=metrics(ref,result["texto"]))
                report["inferencia_real"]=True
            except Exception as e:
                out.update(estado="falha",erro=f"{type(e).__name__}: {e}")
            persist()
        report["estado"]="concluido" if all(r["estado"]=="concluido" for r in report["resultados"]) else "concluido_com_falhas"
    except KeyboardInterrupt:
        report["estado"]="interrompido";raise
    except Exception as e:
        report["estado"]="bloqueado";report["erro"]=f"{type(e).__name__}: {e}";raise
    finally:
        report["finalizado_em"]=now();persist()
        print(f"\nRelatório local: {path}",flush=True)
        for g,r in report["resumo"].items():
            wer="não medido" if r["wer"] is None else f"{100*r['wer']:.2f}%"
            print(f"{g}: {r['inferencias_concluidas']}/{r['previstos']} inferências; WER {wer}; {r['avaliados_com_referencia']} referências.")
    return report["estado"]=="concluido"

def rescore(report_path):
    rows=check_manifest()
    original={r["id"]:r for r in rows}
    refs=reviewed_refs(rows)
    report=read_json(report_path)
    if not report.get("inferencia_real") or (report.get("modelo") or {}).get("sha256")!=MODEL_SHA256:
        raise ValueError("Relatório não corresponde a uma inferência do Large V3 deste pacote.")
    seen=set()
    for row in report["resultados"]:
        key=row["id"]
        if key not in original or key in seen or row["sha256"]!=original[key]["sha256"]:
            raise ValueError("Relatório não corresponde ao manifesto: "+key)
        seen.add(key)
        if row["estado"]!="concluido":
            continue
        ref=original[key]["referencia"] if original[key]["grupo"]=="sintetico" else refs.get(key)
        row["referencia"]=ref
        row["metricas"]=metrics(ref,row["texto"])
    report["resumo"]={g:summary([r for r in report["resultados"] if r["grupo"]==g])
                      for g in ("sintetico","humano")}
    report["reavaliado_em"]=now()
    out=ROOT/"resultados"/f"reavaliacao_{run_id()}.json"
    save_json(out,report)
    print(f"Relatório reavaliado sem nova inferência: {out}")
    return out

def timecode(seconds):
    h,rs=divmod(max(0,round(seconds*1000)),3600000)
    m,rs=divmod(rs,60000)
    s,ms=divmod(rs,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def subtitles(rows):
    lines=[]
    for row in rows:
        if not row["texto"] or row["inicio_s"] is None or row["fim_s"] is None: continue
        start=timecode(row["inicio_s"])
        end=timecode(max(row["inicio_s"]+0.002,row["fim_s"]))
        lines.append(f'{len(lines)+1}\n{start} --> {end}\n{row["texto"]}\n')
    return "\n".join(lines)

def horarios_criticos(a,b):
    """Segmentos (início, fim) cujos valores ou negações não aparecem na outra leitura."""
    from collections import Counter
    out=[]
    for x,y in ((a,b),(b,a)):
        resto=Counter(critical_signature(y["texto"]))
        for seg in x.get("segmentos",[]):
            falta=Counter(critical_signature(seg["texto"]))-resto
            if falta and seg.get("inicio_s") is not None:
                out.append((seg["inicio_s"],seg.get("fim_s") or seg["inicio_s"]))
    return sorted(set(out))

def export(out,result):
    out.with_suffix(".srt").write_text(subtitles(result["segmentos"]),encoding="utf-8-sig")
    flags=[]
    for r in result["segmentos"]:
        labels=list(r["alertas"])
        if critical_signature(r["texto"]):labels.append("verificar valores ou negações")
        if labels:
            flags.append(f'{timecode(r["inicio_s"] or 0)}  {", ".join(labels)}  |  {r["texto"]}')
            for w in r.get("palavras",[]):
                conf=w.get("probabilidade_modelo")
                if conf is not None and conf<.45:
                    flags.append(f'  {timecode(w.get("inicio_s") or 0)}  conferir  {w["texto"].strip()}')
    if "revisao_v3" in result and critical_signature(result["base_v3"]["texto"])!=critical_signature(result["revisao_v3"]["texto"]):
        trechos=horarios_criticos(result["base_v3"],result["revisao_v3"])
        onde=(" Horários: "+"; ".join(f"{timecode(a)} a {timecode(b)}" for a,b in trechos)) if trechos else ""
        flags.insert(0,"Divergência de termo crítico entre as leituras. Confira o áudio original."+onde)
    for item in result.get("releituras_locais",[]):
        if item.get("estado")!="mantido": 
            flags.append(f'{timecode(item["inicio_s"])} a {timecode(item["fim_s"])}  releitura local {item["estado"]}')
    out.with_suffix(".revisao.txt").write_text("\n".join(result["alertas"]+flags),encoding="utf-8")
    if "revisao_v3" in result:
        note="Resultado usado no TXT e SRT — "+result["selecionada"]+"\n\nPrimeira leitura\n"+result["base_v3"]["texto"]+"\n\nReleitura\n"+result["revisao_v3"]["texto"]
        out.with_suffix(".comparacao.txt").write_text(note,encoding="utf8")
    if "leitura_coloquial" in result:
        lc=result["leitura_coloquial"]
        out.with_suffix(".coloquial.txt").write_text(("Usada" if lc["usada"] else "Não usada (trava de segurança)")+"\n\n"+lc["texto"],encoding="utf-8")
    if "segunda_leitura" in result:
        out.with_suffix(".alternativa.txt").write_text(result["segunda_leitura"]["texto"],encoding="utf-8")

def transcribe_file(args,loaded=None):
    model,cfg=loaded or load_model(args.device,args.threads)
    hotwords=None
    if args.vocabulario and (ROOT/"vocabulario.txt").is_file():
        terms=[x.strip() for x in (ROOT/"vocabulario.txt").read_text(encoding="utf-8-sig").splitlines()
               if x.strip() and not x.lstrip().startswith("#")]
        hotwords=", ".join(terms)[:600] if terms else None
    path=Path(args.arquivo).expanduser().resolve()
    original_hash=digest(path)
    result=transcribe(model,path,vad=not args.sem_vad,hotwords=hotwords,progress=True)
    if result["alertas"] and args.reler and result["opcoes"]["vad_filter"]:
        print("Alertas encontrados; executando segunda leitura sem VAD.")
        try:
            # A segunda leitura fica separada. Não presume que texto diferente seja melhor.
            result["segunda_leitura"]=transcribe(model,path,vad=False,hotwords=hotwords,progress=True)
        except Exception as e:
            result["falha_segunda_leitura"]=str(e)
    stem=re.sub(r"[^a-zA-Z0-9_-]+","_",path.stem).strip("_")[:42]
    out=ROOT/"resultados"/f"transcricao_{stem}_{run_id()}"
    payload={"inferencia_real":True,"modelo":cfg,"arquivo":path.name,"sha256":original_hash,
             "criado_em":now(),**result}
    save_json(out.with_suffix(".json"),payload)
    export(out,result)
    out.with_suffix(".txt").write_text(result["texto"],encoding="utf-8")
    print(f"\nTXT: {out.with_suffix('.txt')}\nJSON: {out.with_suffix('.json')}")
    if result["alertas"]: print("Alertas: "+", ".join(result["alertas"]))

def diagnose():
    rows=check_manifest() if (ROOT/"manifesto.json").exists() else []
    refs=reviewed_refs(rows)
    data={"python":sys.version,"sistema":platform.platform(),"cpu_threads_sugeridos":THREADS,
          "amostras_verificadas":len(rows),"referencias_humanas_revisadas":len(refs),
          "dependencias":{},"modelo_pronto":False,"inferencia_real":False}
    for pkg in ("faster-whisper","ctranslate2","av","onnxruntime","huggingface-hub"):
        try:data["dependencias"][pkg]=importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:data["dependencias"][pkg]=None
    try:data["modelo_sha256"]=model_files_ok();data["modelo_pronto"]=True
    except Exception as e:data["modelo_erro"]=str(e)
    print(json.dumps(data,ensure_ascii=False,indent=2))
    return data

def batch(paths,options):
    if not paths: return []
    loaded=load_model(options.device,options.threads)
    failures=[]
    for n,path in enumerate(paths,1):
        print(f"[{n}/{len(paths)}] {Path(path).name}",flush=True)
        try:
            options.arquivo=path
            transcribe_file(options,loaded)
        except Exception as exc:
            print("Falha:",exc)
            failures.append(str(path))
    print(f"Finalizados {len(paths)-len(failures)} de {len(paths)}.")
    return failures

def menu():
    while True:
        print(f"\nTRANSCRIÇÃO LOCAL   |   PT-BR   |   {MODEL_DIR.name}   |   perfil {CFG['perfil']}\n"
              "1. Escolher áudios e vídeos\n2. Colar caminho de um arquivo\n"
              "3. Diagnóstico\n4. Abrir pasta de resultados\n0. Sair")
        opt=input("> ").strip()
        if opt=="0":return
        try:
            if opt in ("1","2"):
                if opt=="1":
                    import tkinter as tk
                    from tkinter.filedialog import askopenfilenames
                    w=tk.Tk()
                    w.withdraw()
                    try:
                        paths=askopenfilenames(parent=w,title="Escolher gravações locais",
                           filetypes=[("Áudio e vídeo"," ".join("*"+x for x in sorted(EXTENSIONS))),("Todos","*.*")])
                    finally:w.destroy()
                else:
                    path=input("Arquivo: ").strip().strip('"')
                    paths=[path] if path else []
                batch(paths,argparse.Namespace(device="cpu",threads=THREADS,sem_vad=False,
                                                vocabulario=True,reler=False))
            elif opt=="3":diagnose()
            elif opt=="4":
                dest=ROOT/"resultados"
                dest.mkdir(exist_ok=True)
                if os.name=="nt": os.startfile(dest)
                else:print(dest)
            else:print("Opção inválida.")
        except Exception as exc:print("Falha:",exc,"Use a opção 2 se o seletor não abrir.")

def main():
    global USAR_REVISAO
    parser=argparse.ArgumentParser(description="Onda | validação local Faster-Whisper")
    sub=parser.add_subparsers(dest="cmd",required=True)
    sub.add_parser("preparar-modelo")
    sub.add_parser("diagnostico")
    sub.add_parser("menu")
    pf=sub.add_parser("perfil",help="Mostrar ou gravar o perfil (original ou candidata)")
    pf.add_argument("nome",nargs="?",choices=sorted(PERFIS))
    r=sub.add_parser("reavaliar");r.add_argument("relatorio")
    b=sub.add_parser("avaliar");b.add_argument("--grupo",choices=["todos","sintetico","humano"],default="todos")
    t=sub.add_parser("transcrever");t.add_argument("arquivos",nargs="+")
    t.add_argument("--sem-revisao",action="store_true",help="Desativar revisão de trechos curtos com os mesmos pesos")
    t.add_argument("--vocabulario",action="store_true")
    t.add_argument("--reler",action="store_true")
    for p in (b,t):
        p.add_argument("--device",choices=["cpu","cuda"],default="cpu")
        p.add_argument("--threads",type=int,default=THREADS)
        p.add_argument("--sem-vad",action="store_true")
    a=parser.parse_args()
    if getattr(a,"sem_revisao",False):USAR_REVISAO=False
    if hasattr(a,"threads") and not 1<=a.threads<=64:
        parser.error("--threads deve estar entre 1 e 64")
    if a.cmd=="preparar-modelo":prepare_model()
    elif a.cmd=="diagnostico":diagnose()
    elif a.cmd=="menu":menu()
    elif a.cmd=="perfil":
        if a.nome:definir_perfil(a.nome)
        else:print(json.dumps(CFG,ensure_ascii=False,indent=2))
    elif a.cmd=="avaliar":
        if not benchmark(a):raise SystemExit(2)
    elif a.cmd=="reavaliar":rescore(a.relatorio)
    elif a.cmd=="transcrever":
        if batch(a.arquivos,a):raise SystemExit(2)

if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:
        print("\nInterrompido. Resultados de avaliação já gravados foram preservados.",file=sys.stderr)
        raise SystemExit(130)
    except Exception as e:
        print(f"\nFalha: {type(e).__name__}: {e}",file=sys.stderr)
        raise SystemExit(1)
