# Histórico de mudanças

## 1.3.0-candidata · 19/12/2026

Mesmo modelo, mesma revisão e mesmo SHA-256 dos pesos (Systran/faster-whisper-large-v3 `edaa852e…`, `69f74147…`). Nenhum modelo, serviço remoto ou dependência foi adicionado.

### Adicionado
- **Perfis** `original` e `candidata` em `motor.py`. O perfil `original` reproduz a versão 1.2.1. Troque com `python motor.py perfil original` ou `python motor.py perfil candidata`. A troca grava `perfil.json`, e esse arquivo vale para o menu, os atalhos e `benchmark.py`. A variável `MOTOR_PERFIL` tem precedência, e `MOTOR_AJUSTES` liga ou desliga chaves isoladas.
- **Leitura dupla protegida em falas curtas** (`dupla_coloquial_ate_s=8`, ligada).
  - Áudios de até 8 s recebem uma segunda leitura com contexto coloquial ("né, tá, pra, hum").
  - A segunda leitura é usada só se tiver os mesmos valores e negações da leitura neutra, sem laço, sem palavras fora da voz detectada e sem crescer demais.
  - A versão escolhida e a alternativa ficam no JSON e em `.coloquial.txt`.
- **Atalhos para macOS e Linux** (`preparar.sh`, `iniciar.sh`, `testar.sh`), README de raiz para o GitHub, `.gitattributes` com fins de linha por sistema e `.gitignore` de raiz.
- **`RESULTADOS_V1.3.md` e `assertividade_v1.3.png`/`.svg`**, com o resultado desta versão.
- **Seleção por cobertura temporal** (`selecao_cobertura`, ligada).
  - A releitura mais longa é aceita quando cobre pelo menos 10 p.p. a mais da voz detectada pelo Silero VAD, que já vem embutido no faster-whisper.
  - As palavras novas precisam cair sobre voz, não sobre silêncio.
  - A confiança média pode ficar até 0,05 abaixo da primeira leitura, com piso de 0,55.
  - Continuam valendo todas as travas anteriores: valores, negações, repetição, extensão e frases típicas de alucinação.
- **Gatilho por cobertura** (`gatilho_ampliado`, ligado). Relê áudios de até 30 s quando menos de 85% da voz detectada tem palavra transcrita.
- **Horários seguros** (`horarios_seguros`, ligado). Segmentos e palavras ficam dentro de [0, duração], com fim ≥ início e em ordem. Vale para TXT, JSON e SRT.
- **Horários em divergências críticas.** Quando duas leituras discordam sobre valor ou negação, `.revisao.txt` mostra os horários dos trechos. O texto original continua mantido.
- **Releitura local em gravações longas** (`janelas_longas`, ligada). Relê só os segmentos com alerta e a voz descoberta acima de 30 s, com 3 s de contexto real em cada borda. Só o núcleo pode ser trocado, os horários são absolutos e o custo fica limitado a 25% da duração. O registro vai em `releituras_locais` no JSON.
- **Contexto coloquial sem trava** (`prompt_coloquial`, desligado; experimental). Aplica o contexto em toda primeira leitura. Não é recomendado: inseriu "não" em dois trechos de desenvolvimento.
- **`testes_melhorias.py`**, com 24 testes sem modelo e sem áudio real (7 exigem o faster-whisper instalado). Cobrem perfis, cobertura, travas críticas, horários, janelas longas, caminho Unicode, áudio vazio, arquivo corrompido no lote, falha da releitura e equivalência entre menu e benchmark.
- Os campos `perfil` e `versao_motor` entram na configuração gravada. Assim, o cache de `benchmark.py` muda automaticamente com o perfil.

### Alterado
- A revisão agora tem uma rota única. `ajustar()` é usada por `transcribe()`, que atende o menu e o terminal, e por `benchmark.py`.
- O áudio decodificado fica em memória entre leituras do mesmo arquivo. Só o último arquivo é guardado.

### Sem mudança
- O avaliador, a normalização, as referências e as funções de pontuação.
- `benchmark.py`, `amostras.py`, `fontes.json`, `relatorio.py`, `baixar_base.py` e os atalhos `.bat`.
- `validar.py`, com os 16 testes originais.
- O histórico de 19/12/2026 (`RESULTADOS.md`, `metricas.json`, `amostras_avaliadas.csv`, `assertividade.png`). Ele se refere à versão 1.2.1.

## 1.2.1 · histórico original
Versão distribuída anteriormente. Seus arquivos estão identificados por `SHA256_ORIGINAL.txt` na raiz do pacote.
