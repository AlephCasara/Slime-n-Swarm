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
