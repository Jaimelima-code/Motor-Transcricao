# Acerto do Whisper Large V3 em português brasileiro · versão 1.3.0-candidata

**19/12/2026 · 100 áudios de desenvolvimento · 1.368 palavras de referência · 10 min 14 s de áudio · Windows · CPU INT8 · 7 threads**

Nos mesmos 100 áudios, o acerto por palavra passou de **87,21% na versão 1.2.1 para 88,74% na 1.3.0**, uma diferença de **+1,53 p.p.** Os erros caíram de **175 para 154** (−12%). As omissões caíram de 66 para 55. Os alertas críticos de valores e negações passaram de 9 para 8. O intervalo pareado de 95% da diferença vai de **+0,28 a +3,03 p.p.** e não inclui zero.

> **Ressalva importante.** Esses 100 áudios foram usados para escolher os ajustes, então o número é uma estimativa otimista. O ganho real só fica confirmado na reserva de 900 arquivos, avaliada de forma independente (ver [GUIA_TECNICO.md](../GUIA_TECNICO.md)). O modelo e os pesos são os mesmos da 1.2.1.

![Gráfico de acerto, 1.2.1 × 1.3.0](assertividade_v1.3.png)

Os mesmos dados em texto:

```
Acerto por palavra (100 áudios de desenvolvimento)
1.2.1 primeira leitura        86,77%  ████████████████████████████████████████████▍
1.2.1 com revisão (anterior)  87,21%  ████████████████████████████████████████████▋
1.3.0 sem leitura dupla       87,79%  ████████████████████████████████████████████▉
1.3.0 candidata (recomendada) 88,74%  █████████████████████████████████████████████▍
```

## Resumo em números

| Medida | 1.2.1 com revisão | 1.3.0 candidata | Diferença |
|---|---:|---:|---:|
| **Acerto geral** (cada palavra pesa igual) | **87,21%** | **88,74%** | **+1,53 p.p.** |
| Erro por palavra (WER) | 12,79% | 11,26% | −1,53 p.p. |
| Erro por caractere (CER) | 6,25% | 5,71% | −0,54 p.p. |
| Média das cinco bases (cada base pesa igual) | 82,30% | 84,17% | +1,87 p.p. |
| Média por arquivo (cada áudio pesa igual) | 80,00% | 80,41% | +0,41 p.p. |
| Frases exatas após normalização | 36 de 100 | 41 de 100 | +5 |
| Trocas de palavra | 84 | 78 | −6 |
| Omissões | 66 | 55 | −11 |
| Inserções | 25 | 21 | −4 |
| **Total de erros** | **175** | **154** | **−21** |
| Trechos com divergência crítica (valores e negações) | 9 | 8 | −1 |
| Áudios que melhoraram / pioraram | — | 15 / 9 | 76 iguais |

Faixas de 95% com 5.000 reamostragens pareadas dentro de cada base:

| | De | Até |
|---|---:|---:|
| 1.2.1 | 84,56% | 89,66% |
| 1.3.0 | 86,36% | 91,02% |
| Diferença | +0,28 p.p. | +3,03 p.p. |

## Por base e por duração

| Base | Áudios | Palavras | 1.2.1 | 1.3.0 | Diferença | Melhores / piores | Omissões |
|---|---:|---:|---:|---:|---:|---:|---:|
| SP2010 · São Paulo | 20 | 144 | 82,64% | 88,19% | **+5,56 p.p.** | 6 / 3 | 10 → 6 |
| C-ORAL · Minas Gerais | 20 | 258 | 75,58% | 79,84% | **+4,26 p.p.** | 5 / 1 | 26 → 21 |
| NURC · Recife | 20 | 79 | 68,35% | 67,09% | −1,27 p.p. | 0 / 1 | 5 → 6 |
| TEDx · falas preparadas | 20 | 388 | 88,14% | 88,92% | +0,77 p.p. | 4 / 4 | 25 → 21 |
| FLEURS · leitura | 20 | 499 | 96,79% | 96,79% | 0,00 | 0 / 0 | 0 → 1 |

| Duração | Áudios | Palavras | 1.2.1 | 1.3.0 | Diferença | Melhores / piores |
|---|---:|---:|---:|---:|---:|---:|
| Menos de 2 s | 34 | 132 | 68,94% | 68,94% | 0,00 | 1 / 4 |
| 2 a 8 s | 37 | 480 | 82,50% | 86,88% | **+4,38 p.p.** | 14 / 5 |
| Acima de 8 s | 29 | 756 | 93,39% | 93,39% | 0,00 | 0 / 0 |

- **O ganho se concentra na fala espontânea de 2 a 8 s.** É ali que o Whisper mais "limpava" a fala, apagando "né", "é", repetições e "pra".
- **Respostas abaixo de 2 s não melhoraram:** uma melhorou e quatro pioraram, com saldo zero. Esse é o ponto mais fraco e o próximo alvo.
- **NURC teve uma piora de 1 palavra em 79.** Com amostra tão pequena, isso não permite conclusão.
- **Acima de 8 s não houve diferença nos 100 áudios curtos.** A releitura local para gravações longas foi medida à parte (abaixo).

## O que mudou no motor e por quê

Analisamos os erros da 1.2.1 nesses 100 áudios. As palavras mais omitidas foram "né" (9), "é" (6), "e" (6) e "que" (6), além de artigos e repetições. O Whisper também escrevia "para" onde a pessoa disse "pra". A primeira leitura "limpa" a fala, e o critério antigo de escolha (+0,04 de confiança média) favorecia justamente as respostas curtas que tinham omitido palavras.

| # | Melhoria (chave em `perfil.json`) | O que faz | Efeito medido |
|---|---|---|---|
| 1 | **Leitura dupla protegida** (`dupla_coloquial_ate_s=8`) | Em falas de até 8 s, faz uma 2ª leitura com contexto coloquial ("né, tá, pra, hum"). Usa essa leitura só se tiver os mesmos valores e negações da leitura neutra, não entrar em laço e não puser palavras fora da voz | Responsável pela maior parte do ganho: de 87,79% para 88,74% |
| 2 | **Seleção por cobertura** (`selecao_cobertura`) | Mede quanto da voz detectada (Silero VAD, já incluso) tem palavra transcrita e aceita a releitura que recupera fala sem pôr texto no silêncio | Junto com o item 3: de 87,06% para 87,79% na mesma execução |
| 3 | **Gatilho por cobertura** (`gatilho_ampliado`) | Relê áudios de até 30 s quando menos de 85% da voz tem palavra | Ver item 2 |
| 4 | **Releitura local em gravações longas** (`janelas_longas`) | Acima de 30 s, relê só os trechos duvidosos, com 3 s de contexto nas bordas e horários absolutos | Áudio longo montado: 184 → 177 erros (tabela abaixo) |
| 5 | **Horários seguros** (`horarios_seguros`) | Mantém o SRT e o JSON em ordem e dentro da duração | Confiabilidade; não muda o texto |

**Por que a leitura coloquial não é aplicada direto, sem a trava.** Testada sozinha, ela reduziu as omissões, mas **inventou "não" em dois trechos** e piorou falas preparadas do TEDx. A trava compara valores e negações entre as duas leituras e, se houver diferença, mantém a leitura neutra. Na simulação com as mesmas leituras, essa trava evitou o alerta crítico a mais que o contexto sem trava provocava.

**Testado e descartado:**

| Ideia | Resultado | Decisão |
|---|---|---|
| Desligar o filtro de voz em áudios de 8 a 30 s | 177 → 181 erros | Descartada |
| Fallback de temperatura | Nenhum áudio acionou; sem efeito | Descartada |
| Votação palavra a palavra entre três leituras | 171 erros, com 3× o custo | Descartada |

## Gravações longas

Não há gravação longa com referência pública. Para testar, os clipes de desenvolvimento de cada base foram concatenados com 1,2 s de silêncio entre eles. A comparação é entre a primeira leitura e a releitura local, no mesmo processo.

| Áudio montado | Duração | Erros antes | Erros depois | Janelas relidas | Trocadas |
|---|---:|---:|---:|---:|---:|
| SP2010 | 75 s | 32 | 30 | 1 | 1 |
| C-ORAL | 116 s | 63 | 63 | 1 | 0 |
| NURC | 52 s | 16 | 15 | 1 | 1 |
| TEDx | 193 s | 45 | 45 | 3 | 0 |
| FLEURS | 298 s | 28 | 24 | 2 | 2 |
| **Total** | **734 s** | **184** | **177** | **8** | **4** |

Nenhum áudio piorou, e os horários ficaram em ordem. A releitura local custou +27% de CPU. **Isso não é uma reunião real:** não há sobreposição de vozes nem conversa contínua. Valide com uma gravação longa autorizada antes de afirmar ganho em reuniões.

## Custo em CPU

| Versão | Tempo de inferência para 614 s de áudio | Fator em relação à duração |
|---|---:|---:|
| 1.2.1 | 2.195 s | 3,6× |
| 1.3.0 sem leitura dupla | 2.344 s | 3,8× |
| 1.3.0 candidata | 3.566 s | 5,8× |

Áudios curtos custam caro em CPU, porque o Whisper sempre processa uma janela de 30 s. A leitura dupla acrescenta uma leitura em cada fala de até 8 s. Em gravações longas, o fator cai para cerca de 1× (0,82× na primeira leitura e 1,04× com as janelas locais). Para priorizar velocidade em falas curtas, use `MOTOR_AJUSTES=dupla_coloquial_ate_s=0`.

## Como o teste foi feito

1. **Áudios.** `baixar_base.py` montou as 1.000 gravações públicas (CORAA v1.1 e FLEURS), com os hashes de `fontes.json` conferidos. Ficaram só os 100 hashes listados em `amostras_avaliadas.csv`. Os 900 reservados foram **apagados sem transcrição e sem leitura das referências**.
2. **Execução.** As duas versões rodaram com `python benchmark.py desenvolvimento.csv --por-grupo 0 --threads 7`, sem alterar `benchmark.py`, em pastas de programa separadas e com os mesmos pesos (SHA-256 `69f74147…d4f1`).
3. **Comparação.** `python comparar.py comparar` alinhou os áudios por SHA-256 e calculou as faixas pareadas com 5.000 reamostragens.
4. **Índice.** O índice é 100 × (1 − WER). A normalização é a original: ignora caixa e pontuação, preserva acentos e não converte números por extenso. Respostas vazias contam como omissão.
5. **Ambiente.** Faster-Whisper 1.2.1, CTranslate2 4.9.4, PyAV 18.1.1, Python 3.12.10, Windows 11.
6. **Variação entre execuções.** Em execuções separadas com o mesmo código, 5 dos 100 áudios tiveram uma primeira leitura um pouco diferente: 86,77% contra 87,06%, cerca de 0,3 p.p. Por isso também comparamos dentro da mesma execução. Ali, a primeira leitura teve 87,06% e a saída final 88,74%, uma diferença de +1,68 p.p., com faixa de +0,38 a +3,20.

## Limites

- Os 100 áudios guiaram as escolhas. Na reserva de 900, o ganho tende a ser menor.
- O teste não mede reuniões reais, separação de locutores nem exatidão de atas.
- As diferenças por base têm poucas palavras. NURC, por exemplo, tem 79 palavras, e uma palavra vale 1,3 p.p.
- O alerta crítico é heurístico. Ele procura números, moedas e algumas negações, mas não verifica o sentido.
- O histórico da 1.2.1 continua em [RESULTADOS.md](RESULTADOS.md), sem alteração.
