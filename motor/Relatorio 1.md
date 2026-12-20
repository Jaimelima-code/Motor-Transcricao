# Relatório de assertividade

O Whisper Large V3 alcançou **88,74% de acerto por palavra** nos 100 áudios de desenvolvimento em português brasileiro.

![Acerto por duração da fala](assertividade_v1.3.png)

| Duração | Áudios | Acerto por palavra |
|---|---:|---:|
| Menos de 2 segundos | 34 | 68,94% |
| De 2 a 8 segundos | 37 | 86,88% |
| Mais de 8 segundos | 29 | 93,39% |

## Como calculamos

Comparamos a transcrição com 1.368 palavras de referência das bases CORAA e FLEURS. Contamos 78 trocas, 55 palavras omitidas e 21 inserções. Descontando esses 154 erros do total de palavras, o índice foi de **88,74%**.

A versão anterior teve 175 erros na mesma comparação. A nova versão reduziu esse total em **12%**. Os áudios serviram para ajustar o motor, então o resultado pode variar em outras gravações.

[Voltar ao download e às instruções](../README.md)
