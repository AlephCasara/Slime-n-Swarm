# Segunda rodada de red team

**O detector adaptativo não superou a própria base.** Ele ganhou de seis dos sete controles na média dos ambientes principais. A base, escolhida no desenvolvimento, teve perda menor em 130 dos 160 blocos reservados para teste. O resultado mais útil para o projeto foi localizar decisões específicas que podem ser simplificadas ou corrigidas.

## O que o SLIME controla

- Em uma sequência, escolhe uma ação elegível a cada instante. O método simples aprende as médias com os retornos recebidos e explora menos os braços já tentados. O detector pode esquecer o passado e voltar a explorar. A comparação isola o valor adicional dessa troca de memória.
- Em uma decisão pontual, escolhe entre agir agora, avaliar uma consulta de cada vez e planejar uma sequência de consultas. É possível cobrar separadamente os recursos consumidos pelo plano e o trabalho para construí-lo.
- Quando a visibilidade dos resultados depende do próprio desfecho, o histórico pode não identificar a melhor ação. Estudamos separadamente quanto vale comprar um dado auditado.

O [roteador](../slime/router.py) recebe a classe de tarefa, a existência de um objetivo definido e a validade da evidência do chamador. Ele não infere esses fatos de texto livre. A recomendação não executa uma ação externa. O nome SLIME identifica a implementação estudada aqui. Os ensaios não estabelecem desempenho em aplicações reais, eficácia de prompts ou fidelidade a um sistema biológico.

## Como tentar refutar os resultados

Na raiz do repositório, use Python 3.11 a 3.14 e a biblioteca padrão.

```sh
python3 -m slime.round2 demo --scenario pulse --seed 74014 --trace
python3 -m slime.round2 demo --scenario switch --seed 74014
python3 -m slime.round2 finite --seed 63000 --price 1/100
python3 -m slime.round2 finite --seed 63000 --price 1/100 --routed
python3 -m unittest discover -v
python3 -m slime.round2 verify --jobs 3
```

A primeira semente foi selecionada **depois** da medição por apresentar a maior derrota pareada observada. Nos últimos cinco disparos, o controlador conserva os 40 passos que acabam de ficar obsoletos. Custa 111,22 contra 34,45 da base. O segundo comando muda a duração do regime. O terceiro mostra o efeito de um sensor inútil. O quarto usa a implementação corrigida. O último comando recalcula os sete relatórios sem gravar resultados. Use `--jobs 1` para a execução em série. Os tempos de CPU ficam fora dessa comparação.

## O que cada estudo permite concluir

| Pergunta | Evidência medida | Alcance |
|---|---|---|
| [O detector compensa?](sequencial.md) | Perda 44,28 contra 41,59 da base. Ganho de −2,69 com banda aproximada de −3,46 a −1,93. | [Protocolo](protocolo-r2.md) com 12 cenários. Sem cobrança o ganho ficou em −1,76. |
| [A falha depende de sincronização?](periods.md) | Entre 30 e 60 passos por regime o detector perde mesmo mudando a fase. Com troca única alinhada, ganha. | Seguimento exploratório em 96 blocos novos. Nem apagar tudo nem elevar o limiar atingiu a meta de ganho. |
| [É preciso um seletor sofisticado?](portfolio.md) | Perdeu 0,00536 ponto para contar sensores viáveis. Houve 124 perdas de valor em 128 casos da armadilha frente ao ótimo sem teto. | Seis famílias, 768 instâncias e teto de 32 estados. O preço da computação altera a classificação. |
| [A busca usa bem o orçamento?](ranking.md) | Adiar a expansão do primeiro colocado provisório eliminou 3 esgotamentos e preservou as 768 árvores sem teto. | Diagnóstico posterior. A economia também beneficia o controle simples. |
| [Quando filtrar ajuda?](filtering.md) | Ganho de 0,83482 com a implementação original e 0,82444 com a corrigida na mistura meio a meio. A filtragem custou mais nos 576 casos limpos. | A remoção exata exige probabilidades conhecidas e independência condicional. O atalho aproximado destruiu valor em 192 casos. |
| [Quando aprender é impossível?](identifiability.md) | Dois mundos produzem o mesmo histórico observável e exigem escolhas opostas. Sem auditoria, a perda esperada em pelo menos um deles é de pelo menos 0,15 por passo em média. | Prova para este par e conferência de 8.192 árvores curtas. Outras formas de censura podem deixar pistas. |
| [Quanto vale o planejamento de auditorias?](audit_rule.md) | Uma regra de votos reproduziu o plano em 240 células originais e em 980 adicionais com cota até quatro. | Regra construída após o ensaio. Com cotas maiores, houve divergências em 30 das 147 triplas. |

**Como contar as observações.** A bateria sequencial principal avaliou 5.529.600 passos de políticas em teste. O seguimento de frequência avaliou 4.300.800. Os 9.830.400 passos incluem abstenções e compartilham trajetórias. A incerteza é calculada entre blocos de sementes, 160 no primeiro estudo e 96 no segundo. As bandas não medem a incerteza sobre aplicações externas. Células de grades com frações exatas são cálculos determinísticos.

## Decisões de implementação

O roteador usa `base` por padrão para sequências com número de braços conhecido. Para decisões com preço computacional declarado, usa `size` e adia a expansão do método de um passo. Sem preço, resolve o problema finito com poda e suspende se faltar orçamento. As variantes `adaptive` e `exact_filter` exigem escolha explícita pelo roteador. Os construtores diretos de `Controller` e `BoundedController` mantêm o detector como padrão para reproduzir experimentos.

A [medição de desempenho](profiling.md) encontrou crescimento linear do histórico integral. Para sequências com atraso máximo conhecido, a [variante de retenção limitada](retention.md) mantém contagens, recicla posições e rejeita lotes expirados antes de atualizar o estado. A equivalência foi testada por 25.600 passos com diferentes prazos e mais 100 mil passos em uma série longa.

## Próximas hipóteses que podem falhar

1. Testar uma regra que só corta quando o benefício estimado para a duração restante do regime supera o custo do corte. Comparar com a base, UCB e reinício periódico em séries com durações irregulares, reservando sementes novas antes da calibração.
2. Repetir a filtragem com pesos por família obtidos fora deste gerador e com incerteza sobre as probabilidades dos sensores. Medir a perda máxima por descarte indevido, inclusive em estados raros com pagamentos altos.
3. Em séries com censura, testar qual hipótese adicional sobre o canal torna identificável a decisão. Rejeitar qualquer solução que use informação disponível só ao avaliador.

O resultado positivo de cada nova hipótese deve sobreviver a controles simples, cobrança de custos, análise de perdas por família e mudança de distribuição. Manter os relatórios desta rodada como referência histórica.
