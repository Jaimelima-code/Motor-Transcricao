# Motor de transcrição

**[⬇ Baixar o motor](https://github.com/Jaimelima-code/Motor-Transcricao/archive/refs/heads/main.zip)** · [Ver relatório](motor/Relatorio%201.md)

### Windows 10 ou 11 · 64 bits (x64)

1. **Extraia o ZIP** e dê dois cliques em **TRANSCREVER.bat**.
2. Escolha seu áudio ou vídeo. Quando terminar, a pasta abre sozinha.

Abra o **TXT** para ler o texto ou o **SRT** para usar as legendas.

Na primeira vez, mantenha a internet ligada. O atalho usa [uv](https://github.com/astral-sh/uv) para preparar o Python automaticamente e baixa o modelo de 3,1 GB. Nas próximas vezes, abra o mesmo atalho. A transcrição acontece no seu computador.

<details>
<summary><b>Uso macOS ou Linux</b></summary>

Com Python 3.12 de 64 bits instalado, abra o terminal na pasta extraída e execute

```sh
cd motor
sh preparar.sh
sh iniciar.sh
```

Nas próximas vezes, basta executar `sh iniciar.sh` na pasta `motor`. Se o seletor de arquivos não abrir, escolha **2** e cole o caminho do arquivo.

</details>

## Quanto o motor acerta?

![88,74% de acerto por palavra em 100 áudios. Menos de 2 segundos, 68,94%. De 2 a 8 segundos, 86,88%. Mais de 8 segundos, 93,39%.](motor/assertividade_v1.3.svg)

O resultado vem dos 100 áudios usados para ajustar o Whisper Large V3. Falas curtas deram mais trabalho. Confira nomes, números e negações no áudio original.
