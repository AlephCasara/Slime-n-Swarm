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

## Por que nenhum histórico basta sem auditoria

No instante inicial, a política tem a mesma informação nos dois mundos. Se os históricos até t têm a mesma distribuição, o algoritmo, inclusive seu sorteio privado, gera a mesma lei de ações condicionais ao histórico. Para qualquer escolha, a próxima observação tem probabilidades 1/4, 1/4 e 1/2, respectivamente para sucesso, falha e ausência. Por indução, o histórico e as ações têm a mesma distribuição sob ambos os mundos em qualquer horizonte fixo. O argumento também vale para um seletor que troca de procedimento em função do histórico.

Se N representa o número esperado de escolhas do braço zero, o arrependimento no mundo zero vale 0,3(T − N). No mundo um vale 0,3N. A soma é 0,3T e o pior dos dois é pelo menos 0,15T. Sortear cada braço com chance 1/2 atinge a igualdade. Alternar também a atinge se T é par. A afirmação exige escolher um braço em cada rodada e não ter informação lateral sobre o mundo. Observar a remuneração total ao longo da execução, por exemplo, mudaria o modelo.

Em três rodadas há 1 + 3 + 9 nós em cada árvore de escolhas, um por histórico de observações até a rodada corrente. Enumerar 2¹³ = 8.192 árvores cobre as políticas determinísticas, pois as ações anteriores ficam determinadas por esse histórico. A [enumeração](../slime/identifiability.py) confirmou soma de 9/10 em cada árvore e mínimo do pior arrependimento de 9/20, atingido por 256 árvores. A generalização a todos os horizontes e sorteios vem da prova.

## Como o controlador decide se paga

Com auditoria fiel, um sucesso oculto vota pelo braço escolhido. Uma falha oculta vota pelo outro. O voto indica o melhor braço com probabilidade 4/5, qualquer que seja a escolha. Sob uma distribuição inicial uniforme, depois de d votos líquidos pelo braço zero, as chances relativas desse mundo são 4ᵈ para 1. É possível separar a escolha do braço da decisão de auditar, pois a frequência das ausências e a confiabilidade de um voto não dependem do braço. Escolher o braço mais provável maximiza o ganho imediato sem sacrificar oportunidades futuras de informação.

O planejador calcula o valor ótimo para cada tripla de rodadas restantes, auditorias disponíveis e saldo de votos. Após uma ausência, compara a continuação sem novas informações com o valor médio das duas continuações após o voto, descontando a taxa. Empate preserva a cota. Fora de uma ausência, nenhum voto chega. Uma auditoria na última rodada não permite usar o resultado. O avaliador propaga a distribuição de estados em cada mundo separadamente, com probabilidade real de voto correto igual a 0,8 − 0,6ε. A estratégia calculada não recebe ε. A avaliação sempre verifica a simetria dos dois mundos nos horizontes pares.

A política ótima para a distribuição inicial uniforme também minimiza o pior arrependimento nominal neste modelo. O pior valor de qualquer política não pode superar, em utilidade, a sua média nos dois mundos. O plano maximiza essa média e, por simetria, produz o mesmo valor nos dois. A conclusão exige a família conhecida de mundos e o canal de auditoria fiel.

## Extensão posterior à primeira execução

O placar principal encontrou 15 vitórias e 45 empates em 60 células nominais. Ver o caso de T = 8, K = 4, c = 1/10, com diferença inferior a 0,0001 ponto, motivou dois controles exploratórios. Manteremos os quatro comparadores originais para o placar prévio.

1. Adicionar uma regra com uma única auditoria na primeira ausência cujo ganho esperado cubra o preço. A partir de crenças uniformes, um voto permite ganhar em média 0,3 × (0,8 − 0,5) = 0,09 ponto adicional por rodada futura, sob o modelo nominal. A nova regra paga apenas se 0,09 vezes o número de rodadas futuras exceder c. Verificar equivalência de valor com a programação dinâmica para K = 1.
2. Quantificar quantos ganhos nominais persistem se cada estado da programação dinâmica custar, a mais que a regra concorrente, 0,0001, 0,001 ou 0,01 ponto. Os preços foram examinados depois da primeira execução. São hipóteses de sensibilidade, sem conversão de segundos em pontos.

## Resultados

O teste computa o arrependimento esperado exato em ambos os mundos. Cada célula compara o controlador à melhor regra simples **daquela célula**, escolhida retrospectivamente. Esse adversário é mais forte que qualquer uma das regras fixas no conjunto todo. O desempate é exato, sem tolerância numérica.

| Rótulos invertidos | Vitórias / empates / derrotas contra quatro regras | Com a quinta regra | Pior que alternar |
|---:|---:|---:|---:|
| 0% | 15 / 45 / 0 | 2 / 58 / 0 | 0 |
| 25% | 8 / 45 / 7 | 1 / 52 / 7 | 6 |
| 50% | 0 / 45 / 15 | 0 / 45 / 15 | 15 |
| 100% | 0 / 36 / 24 | 0 / 36 / 24 | 24 |

O acréscimo da regra de uma auditoria condicionada ao preço eliminou 13 das 15 vantagens nominais. Nos 60 casos por nível de erro há 15 com cota nula, em que nenhuma melhoria era possível. Com uma auditoria permitida e rótulo fiel, o ganho do primeiro voto decresce à medida que o horizonte encolhe. Comprar agora, se o ganho líquido for positivo, domina adiar a compra para uma ocasião futura incerta com ganho menor. O teste verifica que o plano e a regra de preço empatam em todas as células de cota um.

As duas vantagens nominais sobre o conjunto ampliado ocorreram em T = 32 e K = 4. A tabela separa a vantagem de ter **alguma** auditoria da vantagem adicional de planejar várias.

| Preço c | Arrependimento ao alternar | Melhor regra simples | Plano adaptativo | Auditorias esperadas do plano | Vantagem residual |
|---:|---:|---:|---:|---:|---:|
| 0,1 | 4,8 | 1,6152 | 1,5832 | 2,3200 | 0,0320 |
| 0,5 | 4,8 | 2,6000 | 2,5073 | 2,2375 | 0,0927 |

Em cada linha o plano avaliou 455 estados distintos, incluindo os terminais. Um custo **adicional total** de planejamento que atinja a vantagem residual esgota o ganho. No controle posterior, cobrar 0,0001 ponto por estado deixa uma única vitória e 59 derrotas. A 0,001 ou 0,01 ponto por estado são 60 derrotas. O cálculo supõe recomputação integral por execução e custo incremental apenas para o planejador. Um controlador que dispense o cálculo em cota nula ou reutilize planos pode pagar menos.

**Quebra por erro de medição.** Na segunda linha, inverter 25% dos rótulos eleva o arrependimento do plano para 4,1262 e o da melhor regra simples para 3,9500. Com 50% de inversões, o voto deixa de informar. Então o arrependimento esperado de qualquer dessas políticas simétricas é 0,15T mais as taxas. Com 100% de inversões, o voto ainda contém informação, mas o controlador confia no sentido errado. Em T = 32, K = 1 e c = 2, o arrependimento sobe a 9,4924 contra 4,8 da alternância.

**Limite do resultado.** A família de mundos, as marginais e a confiabilidade nominal foram fornecidas ao controlador. O exemplo estabelece uma impossibilidade sem informação lateral para essa família e quantifica um mecanismo de recuperação com custo. Não prova que todos os tipos de censura sejam irrecuperáveis. A latência da auditoria, o risco de intervenção, a evolução do ambiente e o desconhecimento do canal de observação continuam de fora.

## Reprodução

Na raiz, execute `python3 -m unittest tests.test_identifiability` e `python3 -m slime.identifiability`. O [relatório](../reports/identifiability.json) contém as 240 células em ordem de colunas declarada, com frações exatas. As vantagens positivas favorecem o plano. A [suíte](../tests/test_identifiability.py) inclui uma verificação independente que enumera resultados latentes, visibilidade, inversão e desempate em três rodadas, sem usar a redução para probabilidade de voto correto.
