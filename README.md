# SLIME · Controlador adaptativo de decisões

Laboratório de testes de decisão sob incerteza. A pergunta central é se alternar entre métodos conforme os resultados chegam compensa o custo da adaptação.

Esta edição pública reúne experimentos sintéticos reproduzíveis. O protocolo de cada teste especifica as informações disponíveis, o comparador, as condições de falha e os custos. A análise separa decisões pontuais, séries com retorno atrasado e situações em que os dados observados não identificam a melhor escolha.

## Escopo da segunda rodada

- Comparar uma política adaptativa com regras simples, incluindo uma política fixa escolhida em desenvolvimento.
- Cobrar o custo de monitorar e trocar de método. Medir também o resultado sem essa cobrança.
- Testar mudanças bruscas e graduais, atraso, sinais enganosos, perda seletiva de observações e cenários sem vantagem entre opções.
- Registrar resultados negativos e contraexemplos. Manter separadas as evidências exploratórias e as verificações em sementes novas.

O código será executável offline com Python e a biblioteca padrão. Não há execução de ações externas.
