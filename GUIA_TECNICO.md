# Guia de avaliação

Sem áudio, execute `python -B motor/validar.py` e os testes novos. O pacote não inclui pesos nem gravações. Se houver recursos e permissão para baixar as bases públicas, confira as condições indicadas no README. O preparo integral baixa também a reserva. Deixe a separação com o avaliador se não puder isolar o material de desenvolvimento.

Para o avaliador, na raiz deste pacote original, após preparar os dados com `baixar_base.py` na pasta motor, use

```sh
python comparar.py separar motor/dados/ptbr/base.csv
```

O utilitário cruza hashes com o CSV original e grava dois manifestos junto aos áudios. Apenas os 100 de desenvolvimento podem orientar ajustes. Entregue ao desenvolvedor somente esse manifesto e as gravações correspondentes, se permitido. Mantenha os outros 900 isolados. A separação é por arquivo, não garante locutores distintos.

Após congelar o código novo, revise o ZIP, confira os hashes do avaliador e rode em pastas separadas. Use os mesmos pesos, CPU INT8, sete threads, sem vocabulário e com a mesma base absoluta em cada execução. A partir de cada diretório de programa, execute

```sh
python benchmark.py /caminho/para/reserva.csv --por-grupo 0 --threads 7
```

Na raiz original, passe o CSV gerado em cada execução, na ordem antiga e nova. Substitua os caminhos pelos reais.

```sh
python comparar.py comparar /caminho/para/reserva.csv antes/amostras_avaliadas.csv depois/amostras_avaliadas.csv saida_reserva
```

O comparador alinha por SHA-256, exige cobertura igual, usa as duas saídas finais e exporta CSV e JSON. Os campos de releitura e troca referem-se à versão nova. Ele valida contagens, sem recalcular transcrições. Preserve a pontuação original e confira os arquivos de execução. Em caso de falha de inferência, contabilize e investigue antes de comparar. Não descarte pares difíceis.

Reporte WER, CER, médias por trecho e grupo, erros críticos, tempos e intervalo pareado de 95% com 5.000 reamostragens. Mostre regressões e casos de empate. Se a faixa incluir zero, descreva o ganho como inconclusivo. Investigue qualquer aumento de erros críticos antes de recomendar a mudança. Separe os resultados dos 100 já vistos e dos 900 reservados. Uma média conjunta é apenas descritiva.
