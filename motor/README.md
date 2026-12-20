# Transcrição local em português brasileiro

Esta edição usa apenas o Whisper Large V3, com os mesmos pesos verificados por SHA-256. A versão **1.3.0-candidata** acrescenta quatro melhorias ligadas por padrão no perfil `candidata`:

1. **Leitura dupla em falas curtas (até 8 s).** Uma segunda leitura usa contexto coloquial, que preserva "né, tá, pra" e repetições. Ela só é usada se concordar com a leitura neutra em valores e negações, não entrar em laço e não puser palavras fora da voz detectada.
2. **Seleção por cobertura.** A releitura que recupera palavras sobre voz detectada pode substituir uma primeira leitura que omitiu trechos. A trava de valores, negações e repetições continua valendo.
3. **Gatilho por cobertura.** Um áudio de até 30 s é relido quando parte da voz ficou sem palavra transcrita.
4. **Releitura local em gravações longas.** Acima de 30 s, só os trechos duvidosos são relidos, com contexto nas bordas e horários absolutos.

Nos 100 áudios de desenvolvimento, o acerto subiu de 87,21% para 88,74%, e as omissões caíram de 66 para 55. Também entraram horários seguros no SRT e no JSON e a indicação dos horários quando há divergência de valor ou negação. O perfil `original` reproduz exatamente a versão 1.2.1. Medições, limites e comandos estão em [RETORNO.md](RETORNO.md). As mudanças estão em [CHANGELOG.md](CHANGELOG.md).

O histórico medido da versão 1.2.1 continua em [RESULTADOS.md](RESULTADOS.md) e na [planilha por áudio](amostras_avaliadas.csv). O índice dessa versão em 100 áudios curtos foi de 87,28%.

![Acerto por palavra, 1.2.1 × 1.3.0](assertividade_v1.3.png)

Resultado desta versão: [RESULTADOS_V1.3.md](RESULTADOS_V1.3.md). O gráfico da 1.2.1 continua em `assertividade.png`.

## Comece no Windows

1. Instale o Python 3.12 de 64 bits e extraia o ZIP em uma pasta nova com permissão de escrita.
2. Abra `PREPARAR.bat` e confirme a instalação. O programa cria um ambiente isolado e baixa o [Large V3](https://huggingface.co/Systran/faster-whisper-large-v3), cerca de 3,09 GB, com verificação por SHA-256.
3. Abra `INICIAR.bat`. Use 1 para escolher um ou mais arquivos, 2 para informar caminhos, 3 para diagnóstico ou 4 para abrir os resultados. Experimente WAV, MP3, M4A ou MP4.
4. Em `resultados`, veja o texto em TXT, as legendas em SRT e os detalhes em JSON. Consulte `.revisao.txt` para localizar palavras duvidosas e pontos sensíveis. Quando houver uma releitura automática, confira as versões em `.comparacao.txt`.

Para nomes próprios e termos específicos, crie `vocabulario.txt` em UTF-8 junto ao programa, um termo por linha. O menu lê até 600 caracteres de sugestões. Confira nomes, valores e negações no áudio. O programa não identifica quem falou.

A transcrição é local e dispensa chave de API. A instalação e a obtenção das bases de teste exigem internet. Preserve os originais, os resultados e o vocabulário em ambiente privado. Para compartilhar, distribua o ZIP limpo. A inferência foi testada em Linux. No Windows, a resolução das dependências foi verificada sem executar os atalhos.

## Comece no macOS ou Linux

```sh
sh preparar.sh               # cria .venv, instala dependências fixas e baixa o modelo
sh iniciar.sh                # menu
sh iniciar.sh fala.m4a       # transcrição direta
sh testar.sh 20              # teste com 100 áudios públicos (0 = 1.000)
```

Requer Python 3.12 de 64 bits. No macOS, `brew install python@3.12 python-tk@3.12`. Existem binários das dependências fixas para Mac Apple Silicon, Mac Intel e Linux x86-64 e ARM64. Neste ciclo, só a disponibilidade dos binários foi conferida nesses sistemas. A execução foi testada no Windows.

## Terminal

Com um ambiente virtual ativo, na pasta do projeto, execute

```sh
python -m pip install -r requirements.txt
python motor.py preparar-modelo
python motor.py transcrever "fala.wav" "fala2.mp4"
python validar.py
python testes_melhorias.py
```

## Perfis e reversão

| Comando | Efeito |
|---|---|
| `python motor.py perfil` | Mostra o perfil ativo e as chaves |
| `python motor.py perfil original` | Volta ao comportamento da 1.2.1 (grava `perfil.json`) |
| `python motor.py perfil candidata` | Usa as melhorias (padrão sem `perfil.json`) |

No Windows, dentro da pasta, use `.venv\Scripts\python.exe motor.py perfil original`. O perfil vale para o menu, os atalhos e `benchmark.py`. A variável `MOTOR_PERFIL` tem precedência sobre o arquivo. Para desligar uma única melhoria, use `MOTOR_AJUSTES`, por exemplo `set MOTOR_AJUSTES=janelas_longas=0,selecao_cobertura=0`. Se preferir, edite `perfil.json`:

```json
{"perfil": "candidata", "ajustes": {"janelas_longas": false}}
```

| Chave | Candidata | O que faz |
|---|---|---|
| `dupla_coloquial_ate_s` | 8 | Leitura dupla protegida em falas até N s (0 desliga) |
| `selecao_cobertura` | ligada | Aceita a releitura que cobre mais voz detectada, sem palavras no silêncio |
| `gatilho_ampliado` | ligado | Relê até 30 s quando menos de 85% da voz tem palavra |
| `janelas_longas` | ligada | Relê trechos duvidosos acima de 30 s, limitado a 25% da duração |
| `horarios_seguros` | ligado | Mantém os horários em ordem e dentro da duração |
| `prompt_coloquial` | desligado | Experimental. Contexto coloquial sem trava em toda primeira leitura (não recomendado) |
| `vad_acima_s` | 8 | Filtro de voz da primeira leitura acima desta duração |

Use `--vocabulario` para aplicar sugestões ou `--sem-revisao` para conservar a primeira leitura. A revisão automática só avalia arquivos de até 30 segundos com sinais de dificuldade. Para uma gravação longa, `--reler` permite salvar uma alternativa sem filtro de voz se houver alertas e o filtro tiver sido usado. Essa alternativa fica separada da transcrição principal.

## Repetir o teste

Abra `TESTAR.bat` e escolha A para 100 áudios ou X para 1.000. Reserve pelo menos 5 GB adicionais e várias horas para o teste completo em CPU. Consulte os termos do [CORAA v1.1](https://huggingface.co/datasets/Racoci/CORAA-v1.1) e do [FLEURS](https://huggingface.co/datasets/google/fleurs) antes do uso. O ZIP não inclui gravações nem pesos.

```sh
python -m pip install -r requirements-testes.txt
python baixar_base.py
python benchmark.py dados/ptbr/base.csv --por-grupo 20 --threads 7
```

Use `--por-grupo 0` para todos os arquivos. O cache leva o perfil em conta. Mesmo assim, use uma pasta de programa limpa para cada variante. O teste compara as estratégias no mesmo áudio, reaproveita leituras salvas e calcula intervalos com 5.000 reamostragens. Abra `resultados/teste/resumo.md` e `comparacao.svg` na mesma pasta. Mantenha o cache privado. A rodada de 1.000 inclui os 100 desta edição. Para uma validação independente, separe os 900 restantes antes de fazer novos ajustes.
