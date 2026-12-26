# Quando vale a pena mudar de método

**Decisão — manter a base simples como referência sequencial.** A política com detector reduziu a perda média frente a seis controles, mas ficou atrás da própria base. As inspeções custaram 0,63 ponto e os disparos 0,31. Dos 2,69 pontos de diferença, cerca de 1,76 já se perderam nas ações. A regra com detector também não passou nas exigências por cenário e por mudança de distribuição do [protocolo](protocolo-r2.md).

A unidade de perda é um sucesso esperado. A cada passo, subtrair a média da ação escolhida da maior média permitida. Somar os 320 passos e cobrar os custos de monitoramento. Para interpretar o veto completo, contabilizamos zero recompensa e zero perda de **ação** no passo. O detector ainda pode processar o passado e pagar pelo trabalho, mesmo sem ação disponível. Em 160 trajetórias de veto, houve 309 inspeções e oito disparos nesses passos. Excluir apenas essa cobrança reduziria a perda da política em 0,048625 por trajetória desse cenário. Nenhum veto foi violado.

## Placar principal

A base usa retorno médio sobre entregas e reduz exploração conforme a contagem de tentativas. Ela aprende com novos dados, mas não troca de regime. Venceu o desenvolvimento em 32 sementes e foi fixada como referência. Os 160 blocos de teste são novos. Ganho positivo favorece o detector. A coluna de incerteza usa diferenças pareadas por bloco e o multiplicador de 2,70 definido para os sete contrastes principais. O diagnóstico de corte sem aumento de exploração fica fora dessa família de comparações.

| Controle | Perda média | Ganho do detector | Banda aproximada | Blocos ganhos / perdidos |
|---|---:|---:|---:|---:|
| Base | 41,59 | −2,69 | −3,46 a −1,93 | 30 / 130 |
| Reinício periódico | 49,24 | +4,96 | +4,23 a +5,70 | 152 / 8 |
| Janela de 80 | 49,35 | +5,07 | +4,49 a +5,65 | 152 / 8 |
| UCB | 50,78 | +6,50 | +5,78 a +7,23 | 155 / 5 |
| Thompson | 52,08 | +7,80 | +6,84 a +8,76 | 152 / 8 |
| Gulosa | 67,07 | +22,79 | +19,97 a +25,62 | 159 / 1 |
| Uniforme | 86,97 | +42,69 | +41,92 a +43,46 | 160 / 0 |

A perda do detector foi **44,28**. O corte sozinho produziu 43,81. No décimo de blocos com maiores perdas de cada política, as médias foram 49,48 com detector e 50,00 na base. Essa pequena inversão de ordem é descritiva, sem critério prévio de promoção por cauda.

## O efeito da distribuição

| Ambiente | Base | Detector | Só corte | UCB | Thompson | Ganho sobre a base |
|---|---:|---:|---:|---:|---:|---:|
| Estável | 8,52 | 11,47 | 10,93 | 35,15 | 10,46 | −2,96 |
| Nulo | 0 | 1,09 | 1,07 | 0 | 0 | −1,09 |
| Recompensa rara | 7,56 | 8,23 | 8,23 | 8,49 | 6,56 | −0,67 |
| Inversão única | 35,31 | 24,81 | 23,47 | 42,24 | 71,73 | +10,50 |
| Deriva gradual | 28,15 | 25,06 | 22,97 | 34,53 | 41,52 | +3,10 |
| Inversão a cada 40 passos | 58,79 | 91,49 | 91,47 | 55,90 | 104,27 | −32,70 |
| Melhor opção lenta | 12,28 | 13,57 | 13,38 | 35,81 | 16,89 | −1,29 |
| Pior opção lenta | 12,81 | 17,87 | 17,95 | 53,55 | 16,60 | −5,06 |
| Interrupção e inversão | 23,67 | 20,98 | 20,26 | 65,97 | 52,08 | +2,70 |
| Censura seletiva | 98,99 | 100,54 | 100,23 | 71,22 | 90,78 | −1,55 |
| Indicador invertido | 201,62 | 200,08 | 200,72 | 179,64 | 199,09 | +1,54 |
| Vetos | 11,33 | 16,18 | 15,07 | 26,92 | 14,96 | −4,85 |

Com pesos iguais, retirar apenas o ciclo de 40 passos deixa o ganho médio perto de +0,03. Esse diagnóstico posterior mede concentração. Ao quadruplicar o peso de ciclos, censura e indicador invertido, conforme previsto, o ganho cai a −6,21. Sem custos adicionais ficou em −1,76 no conjunto original e com preços quintuplicados em −6,45. O [JSON](../reports/sequential.json) conserva também a recompensa realizada, distinta da perda esperada.

## Contraexemplos e mecanismo

- **A adaptação pode perseguir o regime anterior.** Na semente 74014, com ciclos de 40 passos, o detector fez sete cortes. Os últimos cinco ocorreram nos passos 120, 160, 200, 240 e 280. Em cada um preservou justamente os 40 passos anteriores à inversão. A perda bruta foi 109,30 contra 34,45 da base, acrescida de 1,92 de custo. O [seguimento](periods.md) testa fase aleatória e retirada desses dados.
- **Atraso pode cegar o detector.** Com atraso de 45, nenhum resultado do braço lento está disponível dentro dos 40 passos recentes de origem. Falta de disparo nesse braço não é evidência de estabilidade.
- **O indicador pode premiar o erro.** Com o sinal invertido, a política uniforme teve perda média de 111,95, contra 200,08 do detector. Resolver a censura do [exemplo de identificabilidade](identifiability.md) exigiria informação lateral. Na censura seletiva deste ensaio, a própria frequência das ausências pode informar, portanto aquela impossibilidade não se transfere automaticamente.
- **Comparações estritas importam.** Antes da medição final, um teste de limite revelou um disparo espúrio com 32/40 contra 24/40. A diferença é exatamente 0,20. O controlador agora compara produtos inteiros. [Um oráculo por reconstrução](../tests/test_replay_controller.py) confere 5.120 decisões e suas permutações de rótulos. Uma [verificação posterior para Thompson](../tests/test_thompson.py) confere as 24 permutações em uma trajetória de 320 passos com atrasos, censura e vetos.

O código implementa versões específicas de [amostragem de Thompson](https://arxiv.org/abs/1707.02038) e de regras de exploração com memória finita. Os estudos de [retornos atrasados](https://proceedings.mlr.press/v28/joulani13.html) e [UCB não estacionário](https://arxiv.org/abs/0805.3415) motivam os controles. Nenhuma garantia desses trabalhos é atribuída ao detector. Não se estimou vantagem em produção, transferência para outros domínios ou eficácia de instruções de linguagem.
