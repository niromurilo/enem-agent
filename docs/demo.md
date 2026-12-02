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

## Para o README e o vídeo

O GIF de apresentação deve mostrar, em até 30 segundos:

1. A home com o aviso de demonstração.
2. A montagem de um simulado de 3 questões.
3. Uma resposta com correção imediata.
4. O relatório final.

As capturas ficam em `docs/assets/` e são referenciadas no README.
