# Segunda rodada · controle adaptativo sequencial

Protocolo definido antes da medição. Pergunta primária: a adaptação ao histórico observável supera estratégias simples depois de cobrar a detecção e as trocas? Não há acesso a médias verdadeiras, resultados de braços não puxados, dados futuros, cenário, sementes do mundo ou instante de mudança. Todas as ações são simuladas. Os cenários não modelam uma população real.

## Mecanismo fixado

Quatro braços, uma escolha por passo com pelo menos um braço elegível. O método base usa a média dos resultados entregues desde o corte de memória, 0,5 sem retorno. Soma a raiz de 0,25 × log(1 + idade da memória) dividido pelo número de tentativas no período. Um braço ainda não tentado tem prioridade infinita. O operador de restrições elimina braços proibidos antes da escolha e se abstém sem elegíveis.

A cada oito passos, se a memória tiver pelo menos 56 passos, comparar por braço os últimos 40 passos de origem com o passado anterior da memória. Exigir pelo menos oito resultados recentes e doze anteriores. Disparar se a diferença absoluta entre médias exceder o maior entre 0,20 e 1,6 × raiz de (0,25 × (1/n recente + 1/n anterior)). Basta um braço. No disparo, reter os últimos 40 passos de todos os braços, esquecer o restante e usar coeficiente 0,5 nas próximas 32 decisões de relógio, incluindo a atual. Sinais tardios anteriores ao corte não retornam à estimativa. É uma heurística, sem garantia de nível de falso alarme. Uma ablação só corta a memória sem aumentar o coeficiente. A base sem detector é o controle de ausência de adaptação de memória.

## Comparadores fixos

Uniforme, gulosa por média observada, UCB com coeficiente 2 e contagem de entregas, Thompson com Beta(1,1) por braço, base sem detector, base em janela móvel de 80 passos e base reiniciada a cada 80 passos. Na gulosa e na UCB, braços sem entrega recebem prioridade infinita. O relógio e o desempate aleatório são comuns. Thompson tem fluxo aleatório próprio. A ablação com detector é diagnóstica. O controle fixo de referência é o melhor dos sete em desenvolvimento, com empate resolvido na ordem acima. Também comparar individualmente com todos os sete em teste.

## Mundos pareados

Cada semente define um bloco de 12 trajetórias de 320 passos. Todos os métodos recebem os mesmos resultados potenciais e a mesma ordem de desempate por passo e braço. Usar permutação aleatória dos rótulos a cada bloco. Resultados Bernoulli independentes condicionados à tabela de médias. A base é (0,15, 0,35, 0,50, 0,80). Atraso padrão de um passo. Mesmos sorteios de base por semente entre cenários.

1. Estável na base.
2. Nulo, todas as médias iguais a 0,50.
3. Raro com médias (0,003, 0,010, 0,025, 0,050).
4. Inversão da base na metade.
5. Interpolação linear da base até a inversa na trajetória inteira.
6. Inversão a cada 40 passos.
7. Melhor braço lento, atrasos (1, 3, 12, 45).
8. Pior braço lento, atrasos (45, 12, 3, 1).
9. Interrupção de todas as entregas com origem no segundo quarto, seguida de inversão na metade. Resultados perdidos não são reenviados.
10. Censura seletiva, só 10% dos sucessos do melhor braço chegam. Restante visível.
11. Indicador enganoso, sorteio independente com médias invertidas, mantendo o objetivo verdadeiro.
12. Restrições, braço ótimo proibido na metade central e todos proibidos a cada 17 passos, incluindo o passo zero.

Desenvolvimento com sementes 71000–71031. Teste congelado com sementes 74000–74159. Cada semente tem o mesmo peso e os 12 cenários têm o mesmo peso dentro dela. Para o teste de mudança de distribuição, quadruplicar o peso dos cenários 6, 10 e 11 e normalizar. Não trocar parâmetros nem escolher novos controles com o teste. Verificar simetria por rótulo, prefixos sem vazamento, veto de ação, recusas atômicas, elegibilidade e nulo. Na ausência de elegíveis, perda e recompensa do passo iguais a zero.

## Métricas e decisão

Perda primária por trajetória é a soma da diferença entre a maior média elegível e a média da ação, mais 0,02 por inspeção do detector e 0,2 por disparo. São preços adicionais de projeto em unidades de sucesso. Não são leituras de tempo de CPU. Custos computacionais comuns e os custos específicos dos comparadores fixos ficam fora da conta, favorecendo controles baratos. Repetir a avaliação a 0×, 1× e 5× os preços nas mesmas trajetórias. Registrar recompensa realizada, inspeções, disparos, ocupação em recuperação e derrotas na cauda. Medir a pior média por família e a média dos 10% piores blocos de cada método. Registrar a pior trajetória pareada contra o controle escolhido, com semente para reprodução.

O ganho pareado é perda do controle menos perda do controlador. Para os sete contrastes principais, usar bandas simultâneas aproximadas de Monte Carlo de média ± 2,70 erros padrão das diferenças entre blocos. Demais análises são diagnósticas. Só promover se cada limite inferior exceder 1 ponto em 320, a perda média de nenhuma família exceder em mais de 8 pontos a de seu melhor método simples, o ganho médio contra o controle escolhido não for negativo na mudança de distribuição e não houver violação de elegibilidade. Essas margens são decisões de projeto. A reprovação não prova equivalência. Uma única derrota válida refuta dominância universal.
