# Demonstração

O modo demonstração usa as três questões de `data/exemplo.json` e não precisa
do banco oficial do ENEM.

```bash
python main.py web --demo
```

A interface abre em `http://127.0.0.1:5000` com uma faixa avisando que os dados
são de exemplo. Dá para montar um simulado, responder, classificar o erro e ver
o relatório completo.

No terminal:

```bash
python main.py simulado --demo
```

## Vídeo

![Fluxo completo da demonstração](assets/demo.gif)

O vídeo tem 15 segundos e mostra, em ordem:

1. A home com o aviso de demonstração.
2. A montagem de um simulado de 3 questões.
3. Uma resposta com correção imediata.
4. O relatório final com 100% de acerto.

O MP4 original não é versionado; ele serve para publicar no LinkedIn. O GIF
versionado em `assets/demo.gif` é gerado a partir dele com FFmpeg.

## Capturas

| Arquivo | Conteúdo |
| --- | --- |
| `assets/home.png` | Home com o banner de demonstração |
| `assets/novo-simulado.png` | Formulário com 3 questões e filtros |
| `assets/questao.png` | Questão com alternativa selecionada |
| `assets/feedback.png` | Correção imediata e explicação |
| `assets/relatorio.png` | Relatório por área, nível e habilidade |
| `assets/banco.png` | Banco de questões no modo demo |
| `assets/social-preview.png` | Preview 1280×640 para o GitHub |

As capturas são feitas com o Chromium via Playwright em 1440×960. O GIF é
reduzido para 960 px de largura, 10 fps e 128 cores para ficar abaixo de 5 MB.

## Preview social

O GitHub usa `assets/social-preview.png` como imagem de compartilhamento do
repositório. Para atualizar, envie o arquivo em **Settings → Social preview**.
