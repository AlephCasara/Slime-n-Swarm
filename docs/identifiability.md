# O que o histórico não consegue identificar

## Plano fixado antes da execução

A pergunta é se um controlador que troca de ação em resposta ao histórico consegue identificar a melhor escolha quando a chance de observar um resultado depende do próprio resultado. Este é um teste de mecanismo no simulador. Os valores em pontos não representam dinheiro.

Há dois mundos fixos, 0 e 1, e dois braços. O índice do mundo indica qual braço é melhor. Cada rodada tem sorteios novos condicionalmente ao mundo e à escolha. A tabela dá as massas conjuntas do resultado real e da disponibilidade. Escolhe-se exatamente um braço por rodada.

| Braço | Sucesso visível | Falha visível | Sucesso oculto | Falha oculta | Média real |
|---|---:|---:|---:|---:|---:|
| Melhor | 5/20 | 5/20 | 8/20 | 2/20 | 13/20 |
| Pior | 5/20 | 5/20 | 2/20 | 8/20 | 7/20 |

O controlador recebe sucesso, falha ou ausência. A recompensa oculta soma pontos no avaliador, sem acesso direto pelo controlador. Depois de uma ausência, pode gastar uma auditoria para recuperar um rótulo antes da próxima rodada. Uma auditoria não consome rodada, custa c pontos e reduz o saldo em uma unidade. O protocolo fixa no máximo uma por ausência. Uma etiqueta auditada pode estar invertida com probabilidade ε, independentemente do resto. A troca não altera o resultado real.

**Desenho fechado.** Enumerar todas as árvores de ação determinísticas de três rodadas sem auditoria. Exigir que a soma dos arrependimentos esperados dos dois mundos seja 3/10 por rodada, e que o pior mundo custe pelo menos 3/20 por rodada. Comparar depois horizontes T em {2, 8, 32}, cotas K em {0, 1, 2, 4} e preços c em {0, 1/10, 1/2, 2, 5}. O cruzamento gera 60 células, incluindo cotas maiores que o horizonte. Repetir com ε em {0, 1/4, 1/2, 1}. A política assume relatórios fiéis em todos os cenários. Não reajustar parâmetros após a medição.

**Comparadores.** Alternar sem auditoria, auditar a primeira ausência útil, auditar todas as ausências úteis até a cota e auditar enquanto a diferença absoluta entre votos for menor que dois. Uma ausência é útil para a regra simples sempre que resta pelo menos uma rodada. Nos métodos com auditoria, decidir pela maioria dos votos, com sorteio justo em empate. O controlador usa programação dinâmica de horizonte finito para decidir se e quando pagar. Todos conhecem a família nominal dos mundos e desconhecem a identidade do melhor braço. Um oráculo que conhece o mundo define apenas o teto.

**Métrica primária.** Pior arrependimento esperado entre os mundos, igual ao valor do oráculo menos pontos reais esperados mais taxas esperadas de auditoria. A programação dinâmica deve empatar ou superar o melhor comparador simples por célula sob rótulos fiéis. Registrar todas as vitórias, empates e perdas. Medir a cota realmente usada e o preço adicional total de planejamento que zera o ganho sobre a melhor regra simples em cada célula. Sem precificar CPU como resultado do ambiente. A alegação de superioridade estrita em toda a grade cai com um empate. A robustez a erro de especificação cai com uma perda. Essas contagens descrevem células escolhidas, sem representação de prevalência ou incerteza amostral. Usar frações exatas em todos os cálculos.
