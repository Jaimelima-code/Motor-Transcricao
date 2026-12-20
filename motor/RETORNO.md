# Retorno da implementação · 1.3.0-candidata

**19/12/2026 · Windows 11 · Python 3.12.10 · CPU INT8 · mesmos pesos Large V3**

## Resumo

- A configuração recomendada é o perfil `candidata`, que é o padrão. No `benchmark.py` sem alterações, nos 100 áudios de desenvolvimento, o acerto por palavra passou de **87,21% para 88,74%** (+1,53 p.p.; faixa pareada de 95%: +0,28 a +3,03). Os erros passaram de 175 para 154 e as omissões de 66 para 55. Os trechos com divergência crítica passaram de 9 para 8.
- O relatório completo, com gráfico, está em [RESULTADOS_V1.3.md](RESULTADOS_V1.3.md).
- A diferença foi medida nos **mesmos 100 áudios usados para escolher os ajustes**. É uma estimativa otimista. Só a reserva de 900 arquivos, avaliada de forma independente, pode confirmar o ganho.
- Nenhum modelo, LLM, API ou dependência nova foi incluído.
- O perfil `original` reproduz a 1.2.1. A saída é idêntica em 36 combinações simuladas de duração, confiança e texto, exceto pelo tempo de execução.

**Testar a recomendada** (na pasta `motor`, com o ambiente da 1.2.1 e os 100 de desenvolvimento):

```sh
python benchmark.py /caminho/desenvolvimento.csv --por-grupo 0 --threads 7
```

**Reverter para a 1.2.1** (vale para o menu, os atalhos e o benchmark):

```sh
python motor.py perfil original
```

Para voltar à candidata, use `python motor.py perfil candidata`. No Windows, use `.venv\Scripts\python.exe` no lugar de `python`.

## Arquivos alterados

| Arquivo | Situação |
|---|---|
| `motor/motor.py` | Alterado (perfis, leitura dupla protegida, cobertura, gatilho, janelas longas, horários, divergências com horário, download arquivo a arquivo) |
| `motor/RESULTADOS_V1.3.md`, `assertividade_v1.3.png`, `assertividade_v1.3.svg` | Novos (resultado e gráfico desta versão) |
| `motor/preparar.sh`, `iniciar.sh`, `testar.sh` | Novos (macOS e Linux) |
| `README.md`, `.gitignore`, `.gitattributes` na raiz | Novos (repositório GitHub) |
| `motor/README.md` | Alterado (novidades, perfis, reversão, testes) |
| `motor/.gitignore` | Arquivos novos liberados |
| `motor/testes_melhorias.py` | Novo (24 testes) |
| `motor/CHANGELOG.md` | Novo |
| `motor/RETORNO.md` | Novo (este arquivo) |
| `SHA256_CANDIDATA.txt` | Novo (hashes da versão candidata, para comparar arquivo por arquivo) |
| Demais arquivos | Idênticos aos listados em `SHA256_ORIGINAL.txt` |

Ficaram intocados `benchmark.py`, `amostras.py`, `fontes.json`, `comparar.py`, `relatorio.py`, `baixar_base.py`, `validar.py`, os `.bat` e o histórico: `RESULTADOS.md`, `metricas.json`, `amostras_avaliadas.csv` e `assertividade.png`. Esse histórico **descreve a versão 1.2.1**.

## Diagnóstico e hipóteses

Na leitura de base, os 100 de desenvolvimento somaram 65 omissões. As mais frequentes foram "né" (9), "é" (6), "e" (6), "que" (6), artigos e repetições. "Pra" virou "para" 5 vezes e "a" 4 vezes. A primeira leitura limpa a fala espontânea. Além disso, a seleção anterior exigia +0,04 de confiança média, o que favorece respostas curtas que omitiram palavras.

Hipóteses, em ordem de impacto esperado:

1. **Seleção cega à omissão.** A média de confiança não vê fala sem palavra. Medir quanto da voz detectada (Silero VAD, já embutido no faster-whisper) fica coberto pelas palavras permite aceitar a releitura que recupera trechos e recusar a que inventa texto no silêncio. **Implementada e ligada.**
2. **Releitura não acionada.** A 1.2.1 só relê por confiança baixa ou alerta em trecho curto. Uma leitura confiante que pulou um pedaço nunca era relida. **Gatilho por cobertura (<85%) implementado e ligado.**
3. **Gravações longas sem revisão.** Acima de 30 s, nada era relido. **Janelas locais com contexto implementadas e ligadas.** O efeito foi validado só em áudio longo montado com os clipes de desenvolvimento. Não há validação em reunião real.

4. **A primeira leitura limpa a fala espontânea.** O contexto coloquial recupera "né", "pra" e repetições, mas sozinho inventou negações. **Uma leitura dupla protegida em falas de até 8 s foi implementada e ligada.** A versão coloquial só é usada quando concorda com a neutra em valores e negações e não tem laço nem palavras fora da voz. Esse foi o maior ganho medido.

Testadas e **não adotadas**:

| Variante | Resultado nos 100 de desenvolvimento (só primeira leitura) | Decisão |
|---|---|---|
| Contexto coloquial sem trava na primeira leitura | 177 → 170 erros. Omissões 65 → 57, inserções 26 → 30. 21 arquivos melhores e 17 piores. TEDx 45 → 54. Inseriu "não" em 2 trechos (+1 divergência crítica) | Substituída pela leitura dupla protegida; continua opcional e desligada (`prompt_coloquial`) |
| Filtro de voz desligado em 8–30 s | 177 → 181 | Mantido o filtro acima de 8 s |
| Fallback de temperatura (0; 0,2; 0,4; 0,6) | Nenhum clipe falhou os limiares; resultado idêntico | Não incluído |
| Votação por palavra entre três leituras | 171 erros, contra 167 da seleção por cobertura e 3× o custo | Descartada |

A pesquisa externa (issues do faster-whisper e do whisper.cpp, artigos sobre disfluência, CORAA e Careless Whisper) apontou na mesma direção.

- Fillers somem pelo treino, não por `suppress_tokens`.
- O decodificador pode encerrar cedo e pular fala.
- Prompts recuperam fillers, mas podem causar laços e inserções.

As medições acima confirmaram esses riscos neste conjunto.

## Resultados reais

### Benchmark oficial (`benchmark.py` sem alterações, 100 de desenvolvimento, 7 threads)

| Execução | Primeira leitura | Saída final | Erros finais | Tempo de inferência (614 s de áudio) |
|---|---:|---:|---:|---:|
| 1.2.1 (pasta original) | 86,77% | **87,21%** | 175 | 2.195 s |
| 1.3.0 sem leitura dupla (intermediária) | 87,06% | 87,79% | 167 | 2.344 s |
| **1.3.0 candidata (final)** | 87,06% | **88,74%** | **154** | 3.566 s |

Pelo `comparar.py` oficial (1.2.1 contra a final, pareado por SHA-256):

- A diferença foi de +1,53 p.p., com faixa de 95% de +0,28 a +3,03.
- 15 áudios melhoraram e 9 pioraram.
- As omissões passaram de 66 para 55, as trocas de 84 para 78 e as inserções de 25 para 21.
- Os alertas críticos passaram de 9 para 8.
- As frases exatas passaram de 36 para 41.

Por duração:

| Duração | Diferença | Áudios melhores / piores |
|---|---:|---:|
| Menos de 2 s | 0,00 p.p. | 1 / 4 |
| 2 a 8 s | +4,38 p.p. | 14 / 5 |
| Acima de 8 s | 0,00 p.p. | 0 / 0 |

Por base:

| Base | Diferença |
|---|---:|
| SP2010 | +5,56 p.p. |
| C-ORAL | +4,26 p.p. |
| NURC | −1,27 p.p. (1 palavra em 79) |
| TEDx | +0,77 p.p. |
| FLEURS | 0 |

A primeira leitura variou entre execuções separadas: 5 dos 100 áudios, ou 86,77% contra 87,06%, com o mesmo código de decodificação. Dentro da mesma execução, a 1.3.0 foi de 87,06% para 88,74%, uma diferença de +1,68 p.p. com faixa de +0,38 a +3,20.

### Simulação offline da seleção (mesmas leituras em cache, 100 de desenvolvimento)

| Configuração | Acerto | Erros | Omissões | Releituras | Trocas | Melhores / piores |
|---|---:|---:|---:|---:|---:|---:|
| Original (1.2.1) | 87,43% | 172 | 66 | 36 | 3 | 2 / 1 |
| Seleção por cobertura | 87,57% | 170 | 65 | 36 | 4 | 3 / 1 |
| Cobertura + gatilho (candidata) | 87,79% | 167 | 62 | 41 | 5 | 4 / 1 |

Variei o ganho de cobertura (0,05 a 0,15) e a margem de confiança (0 a 0,10). Nenhuma combinação ficou abaixo da original. Os valores adotados (0,10 e 0,05) ficam no meio da grade, não no melhor ponto.

### Gravações longas (clipes de desenvolvimento concatenados por conjunto, 1,2 s de silêncio entre eles)

| Áudio | Duração | Erros antes | Erros depois | Janelas | Trocadas |
|---|---:|---:|---:|---:|---:|
| SP2010 | 75 s | 32 | 30 | 1 | 1 |
| C-ORAL | 116 s | 63 | 63 | 1 | 0 |
| NURC | 52 s | 16 | 15 | 1 | 1 |
| TEDx | 193 s | 45 | 45 | 3 | 0 |
| FLEURS | 298 s | 28 | 24 | 2 | 2 |
| **Total** | **734 s** | **184** | **177** | **8** | **4** |

- Nenhum arquivo piorou. Os horários ficaram em ordem e dentro da duração.
- Custo em CPU (10 threads): a primeira leitura levou 603 s, ou 0,82× a duração. Com as janelas foram 764 s, ou 1,04×. **O aumento foi de 27%.**
- Não é uma reunião real. Não há sobreposição de vozes nem conversa contínua de vários minutos.

### Testes automáticos

- `python -B validar.py`: os 16 testes originais passam.
- `python -B testes_melhorias.py`: 24 testes passam. Sem o faster-whisper instalado, 7 são pulados.
- Verificado no ZIP extraído em pasta limpa.

## Ambiente

- Windows 11 Home 10.0.26300, CPU com 12 threads lógicas, sem GPU. CUDA não foi testado.
- Python 3.12.10, faster-whisper 1.2.1, ctranslate2 4.9.4, av 18.1.1, onnxruntime 1.32.0, numpy 2.5.5 e duckdb 2.0.1.
- Pesos `Systran/faster-whisper-large-v3` na revisão `edaa852ec7e145841d8ffdb056a99866b5f0a478`, SHA-256 `69f74147…d4f1` conferido.
- No Windows, a 1.2.1 reproduzida aqui teve 87,06% na primeira leitura (177 erros) e 87,43% após a revisão (172 erros). No Linux original foram 86,77% e 87,28%. A diferença vem da plataforma ou da CPU.

## Dados usados

- `baixar_base.py` montou as 1.000 gravações, com os hashes de `fontes.json` conferidos.
- Logo em seguida, um script separado manteve só os 100 hashes de `amostras_avaliadas.csv`. Os 900 reservados e as referências deles foram **apagados sem inferência e sem leitura**, junto com os parquets e o tar de origem.
- Nenhum ajuste usa nome de base, arquivo, hash, sotaque ou texto esperado. A análise de erros foi agregada (quais palavras faltam), sem regra por arquivo.

## Falhas e limitações

- Todos os números são dos 100 de desenvolvimento, que guiaram as escolhas. O ganho tende a ser menor na reserva.
- O custo em CPU nos áudios curtos subiu 62% (fator de 3,6× para 5,8× a duração), por causa da leitura dupla. Para priorizar velocidade, use `dupla_coloquial_ate_s=0`.
- Os scripts `.sh` e o uso em macOS e Linux não foram executados. Foi verificada apenas a sintaxe e a existência de binários das dependências fixas (Mac ARM e Intel, Linux x86-64 e ARM64, Python 3.12).
- A releitura local de gravações longas não foi validada em reunião real. Em reunião, sobreposição, ruído e vozes distantes podem mudar o efeito. Para desligar, use `MOTOR_AJUSTES=janelas_longas=0` ou `perfil.json`.
- CUDA e os atalhos `.bat` não foram executados nesta rodada. Os atalhos não foram alterados.
- `snapshot_download` recebeu HTTP 429 na listagem do repositório. Por isso, `preparar-modelo` agora baixa arquivo a arquivo pela mesma revisão fixa quando a listagem falha. O SHA-256 continua obrigatório.
- No Windows, caminhos muito longos quebram o onnxruntime dentro de `.venv`, com o erro "O nome do arquivo ou a extensão é muito grande". Extraia o ZIP em uma pasta de caminho curto, como `C:\Motor`.
- `benchmark.py` tem um cache que depende de `motor.py` e da configuração. A configuração agora inclui o perfil. Mesmo assim, use pastas de programa limpas para cada variante, como pede o guia.

## Reproduzir

1. Extraia o ZIP em uma pasta curta. Execute `PREPARAR.bat`, ou crie a `.venv` e instale `requirements.txt` e `requirements-testes.txt`.
2. Execute `python -B validar.py` e `python -B testes_melhorias.py`.
3. O avaliador separa os 100 de desenvolvimento e os 900 da reserva com `python comparar.py separar …`, conforme o guia.
4. Em duas pastas de programa, uma com a 1.2.1 e outra com esta versão, execute `python benchmark.py /caminho/reserva.csv --por-grupo 0 --threads 7`.
5. Compare com `python comparar.py comparar /caminho/reserva.csv antes/…/amostras_avaliadas.csv depois/…/amostras_avaliadas.csv saida_reserva`.
6. Para isolar cada melhoria, repita o passo 4 com `MOTOR_AJUSTES=dupla_coloquial_ate_s=0`, `selecao_cobertura=0`, `gatilho_ampliado=0` ou `janelas_longas=0`. A opção experimental entra com `MOTOR_AJUSTES=prompt_coloquial=1`. Vale testar também `dupla_coloquial_ate_s=8` contra uma faixa de 2 a 8 s: abaixo de 2 s, a leitura dupla teve saldo zero (1 áudio melhor e 4 piores).
