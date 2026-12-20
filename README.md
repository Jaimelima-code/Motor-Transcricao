# Motor de transcrição

Transforme áudios e vídeos em texto e legendas no seu computador, sem precisar de chave de API.

**[⬇ Baixar o motor em ZIP](https://github.com/Jaimelima-code/Motor-Transcricao/archive/refs/heads/main.zip)** · [Ver relatório](motor/Relatorio%201.md)

## Como usar no Windows

1. Instale o [Python 3.12 de 64 bits](https://www.python.org/downloads/windows/) e marque **Add python.exe to PATH**.
2. Extraia o ZIP em `C:\Motor` e abra a pasta **motor** dentro da pasta extraída.
3. Abra **PREPARAR.bat** e confirme com **S**. Faça isso só na primeira vez, com internet. O modelo ocupa cerca de 3,1 GB.
4. Abra **INICIAR.bat**, digite **1** e escolha seu áudio ou vídeo.

Use a opção **4** para abrir os resultados. O arquivo **TXT** contém o texto e o **SRT** contém as legendas.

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
