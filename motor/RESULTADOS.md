# Acerto do Whisper Large V3 em português brasileiro

**19/12/2026 · 100 arquivos distintos · 1368 palavras de referência · 10 min e 14 s de áudio**

O índice por palavra foi de **86,77% na estratégia original e 87,28% com revisão**, uma variação de +0,51 p.p. A revisão melhorou o índice observado e foi ativada nesta edição. A faixa da diferença inclui zero. A amostra não demonstra um ganho consistente.

![Gráfico dos resultados](assertividade.png)

## Qual média usar?

| Medida | Original | Com revisão |
|---|---:|---:|
| Acerto geral, com o mesmo peso por palavra | 86,77% | 87,28% |
| Média das cinco bases, com o mesmo peso por conjunto | 80,86% | 82,41% |
| Média por arquivo, com o mesmo peso por trecho | 78,76% | 79,76% |
| Frases exatas após normalização | 35 de 100 | 36 de 100 |
| Erro por palavra (WER) | 13,23% | 12,72% |
| Erro por caractere (CER) | 6,38% | 6,12% |

Para estimar a proporção de erros ao transcrever um volume de texto semelhante, use o índice geral. Na média por arquivo, errar uma palavra em uma resposta de uma palavra pesa tanto quanto perder uma frase longa inteira. Os resultados variam com a seleção dos trechos.

## Por origem e duração

| Conjunto | Áudios | Palavras | Original | Com revisão | Diferença |
|---|---:|---:|---:|---:|---:|
| SP2010 · São Paulo | 20 | 144 | 81,25% | 82,64% | +1,39 p.p. |
| C-ORAL · Minas Gerais | 20 | 258 | 76,36% | 76,36% | +0,00 p.p. |
| NURC · Recife | 20 | 79 | 62,03% | 68,35% | +6,33 p.p. |
| TEDx · falas preparadas | 20 | 388 | 87,89% | 87,89% | +0,00 p.p. |
| FLEURS · leitura | 20 | 499 | 96,79% | 96,79% | +0,00 p.p. |
| **Geral** | 100 | 1368 | 86,77% | 87,28% | +0,51 p.p. |

| Duração | Áudios | Palavras | Original | Com revisão | Diferença |
|---|---:|---:|---:|---:|---:|
| Menos de 2 s | 34 | 132 | 64,39% | 68,18% | +3,79 p.p. |
| 2 a 8 s | 37 | 480 | 82,71% | 83,12% | +0,42 p.p. |
| Acima de 8 s | 29 | 756 | 93,25% | 93,25% | +0,00 p.p. |

A fala espontânea inclui pausas, cortes, hesitações e respostas muito curtas. O conjunto de Recife tem 16 trechos espontâneos e 4 preparados. São Paulo mistura leitura e conversa. As diferenças também refletem duração, ruído e critérios de transcrição. Não se pode isolar o efeito do sotaque por esta tabela.

## Por que mudou?

A segunda passagem foi acionada em 36 arquivos. O seletor alterou o texto em 4. Em 3 houve menos erros e em 1 houve mais. Nos outros 96, a contagem ficou igual. Os arquivos que não acionaram releitura mantêm a primeira saída nos dois lados do teste.

| Tipo de erro | Original | Com revisão |
|---|---:|---:|
| Substituições | 88 | 83 |
| Omissões | 66 | 66 |
| Inserções | 27 | 25 |
| Total | 181 | 174 |
| Trechos com divergência em termos críticos | 9 | 9 |

O último indicador procura diferenças em números, moedas e algumas negações. É um alerta heurístico e não verifica sentido ou autoria. O sistema bloqueia a substituição automática quando a segunda leitura muda esses termos em relação à primeira. Uma informação incorreta nas duas versões pode passar despercebida.

## Precisão da estimativa

- Estratégia original, faixa de 95% de 84,11% a 89,27%.
- Estratégia com revisão, faixa de 95% de 84,65% a 89,68%.
- Diferença pareada, faixa de 95% de -0,08 p.p. a +1,39 p.p.

Calculamos 5.000 reamostragens com reposição dentro de cada conjunto e mantivemos cada par original/revisão junto. A faixa entre os percentis 2,5 e 97,5 é exploratória. Há arquivos que podem compartilhar locutor, contexto ou frase. O teste não equivale a 100 participantes independentes.

## Como o teste foi feito

1. A base contém 1.000 gravações novas em relação aos 1.750 arquivos do estudo anterior, verificadas por SHA-256. Esta rodada processou as primeiras 20 de cada conjunto, 100 no total. A checagem dos sinais decodificados confirmou 100 áudios distintos. Houve 99 textos de referência distintos. A duração variou de 0,55 s a 19,32 s, com mediana de 4,32 s.
2. A seleção no [CORAA v1.1](https://huggingface.co/datasets/Racoci/CORAA-v1.1) usa português brasileiro, partições 0, 2 e 4 de teste, posições 251 a 450 por conjunto na ordenação por MD5 do caminho. Para Recife, a nova seleção usa a partição 2. O [FLEURS](https://huggingface.co/datasets/google/fleurs) usa os registros 501 a 700 do arquivo de teste pt_br com referência. As referências são as publicadas pelos responsáveis das bases.
3. A execução foi local em Linux, com rede bloqueada no processo de avaliação, CPU INT8, sete threads, Faster-Whisper 1.2.1, PyAV 18.1.1 e CTranslate2 4.9.4. Ambos os lados usam os mesmos pesos Large V3. A primeira passagem usa beam 5, temperatura zero, português, horários por palavra e filtro de voz em áudios acima de oito segundos. O tratamento anterior de repetições permanece ativo.
4. A candidata reprocessa arquivos de até 30 segundos quando a primeira passagem está vazia, tem confiança média baixa ou apresenta alertas em trechos curtos. Adiciona 350 ms de silêncio antes e 500 ms depois, ajusta os horários de volta e usa beam 6 com contexto genérico em português brasileiro. A referência não entra na seleção. A versão alternativa precisa melhorar o indicador médio de confiança em pelo menos 0,04, respeitar limites de extensão e passar por verificações de conteúdo crítico e repetição.
5. O índice é 100 × (1 − WER). WER soma substituições, omissões e inserções e divide pelas palavras de referência. Muitas inserções podem gerar índice negativo. O CER considera os caracteres sem espaços. A normalização ignora caixa e pontuação comum, preserva acentos e não converte numerais por extenso. Respostas vazias contam como omissões.

**Limites.** O antigo piloto de 25 arquivos usou outra seleção e não serve como comparação direta. A nova média não mede reuniões completas, separação de locutores ou exatidão de atas. Expanda a medição para os 1.000 arquivos com o comando do README. Os resultados por áudio estão em `amostras_avaliadas.csv`, sem reproduzir a fala.
