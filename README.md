# Motor de transcrição em português brasileiro

[**Baixar o motor em ZIP**](https://github.com/Jaimelima-code/Motor-Transcricao/archive/refs/heads/main.zip) · [Relatório de assertividade](motor/Relatorio%201.md)

Transcreva áudio e vídeo no computador com Whisper Large V3. A instalação baixa o modelo uma vez. A transcrição funciona localmente.

## Instalação

São necessários Python 3.12 de 64 bits, cerca de 4 GB livres para o modelo e internet só na instalação.

### Windows

1. Instale o Python 3.12 de [python.org](https://www.python.org/downloads/) e marque "Add python.exe to PATH".
2. Baixe este repositório (Code → Download ZIP) e extraia em uma pasta de **caminho curto**, como `C:\Motor`. Caminhos muito longos quebram o onnxruntime no Windows.
3. Na pasta `motor`, abra `PREPARAR.bat`. Ele instala as dependências e baixa o modelo.
4. Abra `INICIAR.bat` para escolher os arquivos.

### macOS e Linux

```sh
# macOS: brew install python@3.12        Ubuntu/Debian: sudo apt install python3.12 python3.12-venv
cd motor
sh preparar.sh                 # instala em .venv e baixa o modelo (3,09 GB)
sh iniciar.sh                  # abre o menu
sh iniciar.sh reuniao.m4a      # ou transcreve direto um ou mais arquivos
```

O seletor de arquivos do menu usa o tkinter. Se ele não abrir, por exemplo em um Python do Homebrew sem `python-tk`, use a opção 2 e cole o caminho, ou passe os arquivos direto para `iniciar.sh`.

## Uso

Os resultados ficam em `motor/resultados`:

| Arquivo | Conteúdo |
|---|---|
| `.txt` | Texto corrido |
| `.srt` | Legendas com horários |
| `.json` | Detalhes, palavras, horários e leituras alternativas |
| `.revisao.txt` | Palavras duvidosas, valores, negações e horários a conferir |
| `.comparacao.txt` / `.coloquial.txt` | Leituras alternativas, quando houver |

Para nomes próprios e siglas, crie `motor/vocabulario.txt` em UTF-8, com um termo por linha.

No terminal, com a `.venv` ativa e dentro de `motor`:

```sh
python motor.py transcrever "fala.wav" "video.mp4"
python motor.py transcrever "fala.wav" --vocabulario --device cuda
python motor.py perfil original      # volta ao comportamento da versão 1.2.1
python motor.py perfil candidata     # usa as melhorias (padrão)
```

Confira sempre nomes, valores e negações no áudio original. O programa não identifica quem falou.

## Testes

```sh
cd motor
python -B validar.py            # 16 testes do avaliador original
python -B testes_melhorias.py   # 24 testes das melhorias (sem modelo e sem áudio real)
```

Para repetir a medição de acerto com as bases públicas, use `TESTAR.bat` ou `sh testar.sh 20`. Veja a seção "Repetir o teste" em [motor/README.md](motor/README.md).

## Estrutura

| Caminho | Função |
|---|---|
| `motor/motor.py` | Motor, menu, perfis e exportação |
| `motor/benchmark.py`, `amostras.py`, `baixar_base.py`, `relatorio.py` | Medição reprodutível com as bases públicas |
| `motor/*.bat`, `motor/*.sh` | Atalhos para Windows e para macOS e Linux |
| `motor/RESULTADOS_V1.3.md` | Resultado desta versão, com gráfico |
| `motor/RETORNO.md`, `motor/CHANGELOG.md` | O que mudou, como reproduzir e como reverter |
| `motor/RESULTADOS.md` | Histórico da versão 1.2.1, preservado |
| `GUIA_TECNICO.md`, `comparar.py`, `SHA256_*.txt` | Avaliação independente e conferência arquivo por arquivo |

## Privacidade

- A transcrição não usa a rede.
- Só `preparar` (modelo e dependências) e `testar` (bases públicas) baixam arquivos.
- Nenhum áudio, texto ou metadado é enviado.
- O `.gitignore` impede publicar modelos, áudios, resultados, vocabulário e preferências locais.

## Licenças e créditos

- O código do Whisper é da OpenAI e os pesos convertidos para CTranslate2 são da Systran, ambos sob licença MIT. O motor de inferência é o [faster-whisper](https://github.com/SYSTRAN/faster-whisper), também MIT.
- As bases de teste [CORAA v1.1](https://huggingface.co/datasets/Racoci/CORAA-v1.1) e [FLEURS](https://huggingface.co/datasets/google/fleurs) não fazem parte do repositório. Elas têm termos próprios.

## Desempenho

A versão 1.3.0 candidata registrou **88,74% de acerto por palavra** nos 100 áudios usados no desenvolvimento. A validação independente nos 900 restantes está pendente.

![Resultados](motor/assertividade_v1.3.png)
