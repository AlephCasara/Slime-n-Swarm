# Sensores constantes e sinais fracos de alto valor

## Plano anterior à réplica

A primeira comparação revelou uma armadilha. Acrescentar um sensor sem informação aumentava a estimativa de tamanho do problema, levando a trocar o método de busca. A nova hipótese é que verificar explicitamente a relevância de cada sensor antes de escolher por tamanho compensa o trabalho adicional. A réplica é exploratória e usa famílias e sementes separadas. O algoritmo será congelado antes dos resultados.

### Intervenções e controles

Manter a semântica de [decisão finita](../slime/decision.py), o limite de 32 expansões, o retorno à ação imediata cobrado em caso de esgotamento e a unidade de custo do [estudo anterior](portfolio.md). Em cada instância comparar cinco políticas.

- `stop` escolhe a melhor ação imediata, incluindo encerrar a custo zero.
- `size` escolhe a busca com poda se 3ᵏ couber em 31 expansões e a regra de um passo nos demais casos. k conta as consultas autorizadas que cabem nos recursos iniciais.
- `adaptive` considera também o preço de planejar e o limite de ganho por informação perfeita. As três referências são as implementações congeladas de [portfolio.py](../slime/portfolio.py).
- `exact_filter` descarta as consultas viáveis constantes no suporte da distribuição inicial e então aplica `size`.
- `near_filter` faz o mesmo, mas aceita como descartável uma amplitude de probabilidade de resposta positiva de até 0,05, inclusive.

Os filtros pagam uma unidade para obter o suporte e uma por consulta da entrada original, inclusive se não removerem nenhuma. A unidade por consulta provisiona o teste de admissibilidade e, somente se permitido e viável, um exame do vetor de probabilidades. A política por tamanho ainda cobra a seleção. Exames de vetores, limites e ações são uma convenção de custo do estudo. Custos reais podem diferir. A utilidade líquida inclui taxas de consulta em expectativa e todo o trabalho de planejamento, inclusive tentativas esgotadas. Preços por unidade de 0, 0,01, 0,05 e 0,20. O primário é 0,01.

### Cenários pareados novos

Usar as sementes de desenvolvimento 71000 a 71005 e reservar 72000 a 72095 para a medição final. Cada bloco usa seis sub-sementes 10 × semente + índice de família, a partir de zero. Sorteios inteiros são uniformes e incluem os extremos. Cada problema tem duas versões com o mesmo estado latente, pagamentos e sensores de partida. A versão contaminada acrescenta duas consultas distintas admissíveis, sem consumo de recursos, taxa 0,25 cada e probabilidade constante 0,25 ou 0,75 no suporte. As duas entram em posições sorteadas preservando a ordem relativa das consultas originais. Acrescentar dois sensores permite cruzar o limiar de tamanho quando há dois ou três sensores viáveis.

1. **Código**. Oito estados equiprováveis e três sensores que revelam bits distintos, taxa 0,5. Adivinhar o estado exato rende de 8 a 16 pontos e errar perde o mesmo valor. É possível encerrar sem apostar.
2. **Alto valor**. Dois estados equiprováveis. A ação rende de 100 a 300 pontos no estado favorável e perde o mesmo valor no outro. Um sensor de taxa 0,25 responde sim com probabilidade 0,50 no estado desfavorável e de 0,51 a 0,55 no favorável em passos de 0,01.
3. **Fora do suporte**. Três estados, um com massa zero. Dois sensores distinguem os dois estados possíveis com acurácia de 0,60 a 0,90 em décimos e taxa 0,50. As distrações mudam de probabilidade apenas no estado impossível.
4. **Recursos**. Quatro estados, três sensores com taxas de zero a 0,50, ações e consultas com permissões e dois recursos. Algumas ações ficam inacessíveis após pagar uma consulta. Há também uma ação de pagamento alto sem autorização.
5. **Redundância**. Três estados com duas consultas idênticas determinísticas, ambas informativas, taxas 1 e 0,25 em ordem sorteada. O filtro não deve confundir redundância entre sensores com falta de variação em cada sensor.
6. **Dominância**. Quatro estados e três sensores informativos. Uma ação segura domina a outra em todos os estados. Investigar não melhora a decisão, mas a filtragem ainda custa.

### Critérios de comparação

Calcular médias pareadas por bloco de semente, com pesos iguais para as seis famílias e os dois níveis de contaminação. Na comparação primária, exigir ganho líquido médio de `exact_filter` contra cada controle com limite inferior acima de 0,02 ponto. Usar a média das diferenças por bloco ±2,50 erros padrão, banda simultânea aproximada para os quatro contrastes. Exigir também que nenhuma família perca em média mais de 0,20 ponto para `size`, com os dois níveis de contaminação igualmente ponderados. Relatar derrotas, falsos descartes e esgotamentos. Os demais preços são análises de sensibilidade.

O ganho de `exact_filter` sobre `size` em uma mistura com fração r de instâncias contaminadas será (1 − r) × ganho limpo + r × ganho contaminado. Estimar para cada preço o cruzamento com zero, se existir entre 0 e 1. Essa análise não produz novos dados independentes. Verificar que os planos exatos sem teto de busca atribuem o mesmo valor ao problema com e sem distrações. Como o produto das probabilidades condicionais vale no modelo, um sensor constante no suporte inicial não altera o posterior em nenhum ramo alcançável e só pode gastar recursos. O argumento não vale para probabilidades próximas porém diferentes, nem para sensores com dependências condicionais ocultas.

### Sensibilidade acrescentada após o desenvolvimento

Nos seis blocos de desenvolvimento, a família de código respondeu pela maior parte do ganho sobre a seleção por tamanho. Antes de avaliar as sementes finais, acrescentamos um diagnóstico de concentração. Excluir por vez cada uma das seis famílias, reponderar igualmente as outras cinco e recalcular o ganho médio e o limiar de contaminação frente a `size`. O diagnóstico é exploratório, não muda os critérios e não conta como seis novas amostras.

## Resultado

**A filtragem exata passou nos critérios desta mistura, com uma ressalva de concentração.** Em 576 pares, o valor ótimo sem teto foi idêntico antes e depois de acrescentar as distrações. Com teto, preço de 0,01 e metade dos problemas contaminados, a seleção por tamanho com filtragem rendeu 4,27194 pontos líquidos por caso. O mesmo seletor sem filtro rendeu 3,43711. Não houve esgotamento de busca por nenhuma das cinco políticas no cenário primário.

| Comparador | Diferença líquida média | Banda aproximada | Blocos melhores / iguais / piores |
|---|---:|---:|---:|
| Ação imediata | +3,06971 | +2,90485 a +3,23458 | 96 / 0 / 0 |
| Só tamanho | +0,83482 | +0,78208 a +0,88757 | 96 / 0 / 0 |
| Seletor completo | +0,84399 | +0,79124 a +0,89674 | 96 / 0 / 0 |
| Filtro aproximado | +0,43526 | +0,36520 a +0,50532 | 96 / 0 / 0 |

Cada bloco reúne 12 problemas. Ganhar em todos os blocos não implica ganhar em cada problema. **O filtro exato perdeu em todos os 576 casos limpos contra a regra por tamanho**, pois escolheu o mesmo plano e pagou uma inspeção adicional. Na mistura primária, perdeu nas famílias de dominância (−0,015) e fora do suporte (−0,00167), dentro da tolerância fixada.

### Quando a inspeção se paga

A última coluna indica o ponto de equilíbrio estimado da fração de problemas com as duas distrações, mantendo as seis famílias igualmente ponderadas. Em cada preço o sinal passa a positivo apenas acima da fração indicada. A comparação é contra a mesma regra por tamanho, com os demais custos mantidos fixos.

| Preço | Ganho nos limpos | Ganho nos contaminados | Contaminação de equilíbrio |
|---|---:|---:|---:|
| 0 | 0 | +1,74501 | 0% |
| 0,01 | −0,03333 | +1,70298 | 1,92% |
| 0,05 | −0,16667 | +1,53485 | 9,80% |
| 0,20 | −0,66667 | +0,90438 | 42,43% |

A família de código responde por cerca de 96% do ganho médio primário contra `size`. Retirá-la diminui o ganho de 0,83482 para 0,03704 e eleva a fração de equilíbrio de 1,92% para 23,18%. A frequência de tarefas que exigem sinais complementares muda a conclusão. Ao preço de 0,20, mesmo superando `size` na mistura, o filtro rende −1,36011 ponto líquido contra +0,82222 da ação imediata. O custo de escolher o método pode dominar o problema.

### Por que uma tolerância pequena pode destruir valor

O filtro aproximado descartou 192 sinais não constantes, um em cada versão da família de alto valor. Nos 192 casos o ótimo caiu. O filtro exato removeu somente as 1.152 distrações. Com estados equiprováveis e ganhos opostos de módulo R, a diferença d entre probabilidades de resposta positiva dá uma utilidade esperada de R × d / 2 antes da taxa, ao agir apenas após um sim. Mesmo d de 0,01 com R de 100 produz 0,50 ponto bruto, acima da taxa de 0,25. Nesse domínio, julgar um sinal pela variação isolada ignora o valor das consequências.

Essas conclusões pressupõem que as probabilidades, o suporte e a estrutura de independência são conhecidos. Uma probabilidade estimada como zero pode esconder um estado real. A mistura aqui foi desenhada para testar um defeito específico. Os níveis de contaminação de equilíbrio são interpolados entre pares gerados, sem previsão sobre frequências externas.

## Reprodução

A [implementação](../slime/filtering.py) expõe `run(problem, price, policy="exact_filter", max_states=32)`, com preço inteiro ou fração exata, e `screen(problem)` para inspecionar as remoções. O [relatório](../reports/filtering.json) preserva as médias por preço e as seis análises de omissão. Os [testes](../tests/test_filtering.py) conferem o limite inclusivo, o suporte, o custo de verificar problemas limpos e a cobrança de tentativas abandonadas.

```sh
python3 -m unittest tests.test_filtering
python3 -m slime.filtering
```

## Verificação posterior no roteador

O ensaio congelado acima usa a busca original. No [roteador](../slime/router.py), a [expansão adiada](ranking.md) reduz o trabalho do controle de um passo. Repetimos a comparação ao preço primário nos mesmos 1.152 problemas e nas cinco políticas. As 5.760 árvores coincidiram com as originais. As regras `size` e `adaptive` economizaram 11,96 pontos cada, somados em 67 casos contaminados. O custo dos filtros permaneceu igual. O ganho de `exact_filter` sobre `size` passou a **0,82444** na mistura primária. O cruzamento estimado passou a **1,94%** de contaminação. Este é um diagnóstico da implementação nos mesmos dados. O [teste de integração](../tests/test_dispatch.py) verifica essas árvores e os custos.
