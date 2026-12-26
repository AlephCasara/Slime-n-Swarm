# Quando expandir uma consulta de um passo

## Diagnóstico posterior à rodada

Uma revisão do [planejador](../slime/decision.py) encontrou um gasto evitável no modo `myopic`. Cada consulta que assumia a liderança provisória já tinha sua continuação expandida. A comparação seguinte continuava usando a pontuação de um passo, independentemente do valor da árvore recém-construída. Se uma consulta melhor surgisse mais tarde, as expansões anteriores podiam consumir o orçamento antes de alcançar a vencedora.

O novo modo `rank_first` calcula a mesma pontuação para cada candidata admissível. Mantém apenas a melhor até o fim da varredura, preservando o desempate por ordem de entrada. Só então expande os ramos da consulta escolhida. Na ausência de uma consulta estritamente melhor, encerra a investigação. Sem teto, os dois procedimentos têm a mesma escolha imediata porque a continuação não altera a pontuação comparada. Aplicar esse argumento recursivamente aos ramos da escolha vencedora preserva o plano inteiro, pois cada consulta sai do conjunto disponível.

Esse ajuste não detecta informação complementar. Quando nenhuma consulta melhora a decisão isoladamente, ambos os modos podem perder para o planejamento completo. Também não elimina dependência da ordem em empates reais.

## Desenho

Reutilizamos as 768 instâncias, os 128 blocos de sementes, os seis geradores, os 32 estados de orçamento, os custos de seleção e o preço primário de 0,01 da [comparação de portfólio](portfolio.md). Esta é uma auditoria dos mesmos dados. Não há amostra nova. Primeiro comparamos as árvores completas sem teto. Depois repetimos a medição sob o teto, substituindo a implementação somente quando o método de um passo é escolhido. A substituição também vale para a referência de um passo. Invertendo apenas a ordem das consultas, repetimos as duas verificações.

O [relatório](../reports/ranking.json) mantém as chaves de política históricas. Dentro de `rank_first`, a coluna `myopic` identifica a política de um passo executada com expansão adiada. Os campos `mean_search_units` excluem a seleção. O valor líquido `mean_net` cobra tanto busca quanto seleção. Para medir a construção de árvore sem teto, o relatório usa a política de um passo sem custo de roteamento.

## Resultados

**Sem teto, as 768 árvores coincidiram integralmente**, incluindo decisões, custos, probabilidades e subárvores. Na ordem inversa, as mesmas 768 comparações também coincidiram. A média de trabalho na ordem original caiu de 20,39714 para 15,79818 unidades, com economia em 74 instâncias e empate nas demais.

| Política sob teto, ordem original | Trabalho antes | Trabalho depois | Utilidade líquida antes | Utilidade líquida depois | Esgotamentos antes → depois |
|---|---:|---:|---:|---:|---:|
| Um passo | 20,28776 | 15,79818 | 5,17368 | 5,22270 | 3 → 0 |
| Por tamanho | 33,33594 | 28,89323 | 5,63412 | 5,68268 | 3 → 0 |
| Adaptativa | 31,87240 | 27,42969 | 5,62876 | 5,67731 | 3 → 0 |

A política por tamanho acionou o método de um passo 454 vezes. A adaptativa o acionou 372 vezes. As duas produziram **o mesmo plano em 768 de 768 casos** ao preço primário, tanto antes quanto depois da troca de implementação. Em ambas, 71 casos melhoraram em utilidade líquida, sem derrotas e com ganho médio de 0,04856 ponto no conjunto.

O veredito sobre o seletor permanece. A diferença líquida da adaptativa contra a seleção por tamanho ficou em −0,00536, com banda de −0,00811 a −0,00262. Na mistura reponderada, ficou em −0,01268. A política adaptativa não passou nos mesmos critérios do estudo anterior. A economia de trabalho beneficia ambos os métodos e não demonstra valor incremental da adaptação.

### Inversão da ordem

Inverter a ordem alterou o trabalho em 102 instâncias da política de um passo original. Sob teto, afetou o valor do plano em seis. Houve três esgotamentos em cada ordem, em problemas diferentes. Com expansão adiada, a inversão não alterou o trabalho nem o valor da política de um passo em nenhuma das 768 instâncias. Alterou a árvore em 16, compatível com os desempates. Nos seletores corrigidos, a ordem ainda mudou o trabalho em 39 instâncias de `size` e 37 de `adaptive`, que também podem acionar a busca com poda. Nenhuma dessas mudanças alterou o valor do plano antes de descontar a computação.

### Reprodução da falha observada

Em `noisy` com semente 63098, a busca antiga sem teto usou 34 estados e 174 unidades para escolher `q3`. Com uma reserva para retorno à ação imediata, os 31 estados de busca disponíveis não bastaram. A ação imediata `accept` rendeu 4 pontos antes do custo computacional. Inverter a ordem colocou `q3` em primeiro lugar. O método corrigido usou nove estados e 50 unidades nas duas ordens e obteve valor 103257/20000, ou 5,16285 pontos antes do custo.

```python
from fractions import Fraction
from slime import portfolio, ranking

problem = portfolio.instance(63098, "noisy")
for fn in (portfolio.run, ranking.run):
    out = fn(problem, Fraction(1, 100), "size")
    print(out.requested, out.exhausted, out.plan.first, out.states, out.net)
```

A interface [ranking.run](../slime/ranking.py) usa a mesma cobrança de `portfolio.run` e escolhe `size` por padrão. Para usar o seletor completo, passe `policy="adaptive"`. A árvore diretamente no novo modo é obtida por `solve(problem, "rank_first")`. Execute `python3 -m unittest tests.test_ranking` para os [testes](../tests/test_ranking.py) e `python3 -m slime.ranking` para reconstruir o relatório.
