# Decidir quanto planejar antes de uma ação

## Plano congelado antes da medição

O objeto é um controlador por instância, sem ajuste entre exemplos. Ele recebe somente um `Problem` finito válido, preço computacional e teto de busca. Não vê família, semente, resultados de outros métodos ou estado latente. O problema tem probabilidades exatas, ações e consultas autorizadas, custos e recursos. Os sensores são independentes dado o estado. A resposta é uma árvore de decisão. Não há execução externa.

### Recursos e custos

Cada política recebe 32 expansões de estado por instância, incluindo eventual retorno à decisão imediata. Métodos que investigam tentam uma busca com até 31 expansões e reservam uma para `stop` caso a busca esgote o limite. Nesse caso a tentativa inconclusiva e o retorno são cobrados. Só o plano retornado paga as consultas que efetivamente recomenda em expectativa. Não há teto separado para o número de verificações de limite ou avaliações terminais.

Uma unidade de planejamento corresponde a uma expansão de estado sem cache, uma avaliação terminal ou um cálculo de limite superior de informação perfeita. Somar os três contadores de `Work`, inclusive para tentativas abandonadas. O seletor paga ainda três unidades por instância, uma para examinar consultas admissíveis, uma para avaliar o melhor terminal e uma para calcular o teto de informação perfeita. O comparador que examina apenas o número de consultas viáveis paga uma. Estes números representam uma convenção de custo computacional, sem pretensão de equivalência a tempo ou energia. Cada unidade custa 0, 0,01, 0,05 ou 0,20 ponto. O preço primário é 0,01. A métrica é a utilidade esperada do plano, já líquida das taxas de consulta, menos o preço vezes o trabalho inteiro de construção da árvore.

### Regra congelada e comparadores

Sejam k o número de consultas autorizadas que cabem nos recursos atuais e G a diferença entre a utilidade esperada com informação perfeita e a melhor ação imediata, menos a taxa mínima das consultas viáveis. Considerar a opção de não agir com utilidade zero em ambos os termos. Não descontar taxas futuras aqui. Trata-se de um limite superior sobre o ganho de investigar.

1. Sem consultas viáveis ou com G menor ou igual a (3 + 2k) vezes o preço, escolher `stop`. O multiplicador é heurístico.
2. Estimar custo da árvore inteira por 2 × 3ᵏ + k × 3ᵏ⁻¹. Cada consulta está sem resposta ou tem uma das duas respostas. Escolher `pruned` se 3ᵏ couber em 31 expansões e se G exceder o preço vezes a estimativa. Isto é uma condição suficiente sobre o tamanho e uma aposta sobre o ganho.
3. Nos demais casos escolher `myopic`, que ranqueia por uma consulta e replaneja dentro da árvore. A política pode falhar se a utilidade de investigar depender de combinações.

Comparar com três políticas fixas, `stop`, `myopic` e `pruned`. A quarta, `size`, usa apenas a condição de tamanho do passo 2 e escolhe `pruned` se couber ou `myopic` caso contrário. É uma ablação do cálculo de G e do roteamento por preço. O teto retrospectivo é o maior valor líquido dos quatro controles na própria instância, sem cobrar o conhecimento da melhor política. A seleção retrospectiva só serve para medir arrependimento. A avaliação em lote pode reaproveitar execuções idênticas entre preços, mas debita o trabalho integral de cada política.

### Gerador, comparação pareada e rejeição

Desenvolvimento com sementes de 61000 a 61007. Teste final com 128 sementes de 63000 a 63127. Cada semente define um bloco de seis problemas distintos gerados com sub-sementes 10 × semente + índice da família em ordem. Distribuições uniformes discretas nas faixas abaixo.

- Dominância. Três estados, uma ação que vence em todos, três a cinco sensores ruidosos.
- Complementaridade. Três bits justos, acerto da paridade vale de 9 a 17, taxa por bit de 0,5 a 1,5 em meios pontos.
- Restrições. Quatro estados, três ações e quatro sensores com permissões e custos em dois recursos distintos. Orçamento de 1 a 3 por dimensão.
- Um sinal forte. Três estados, três a cinco sensores, um revela exatamente se o estado é favorável, os demais não informam. O primeiro custa 0,25.
- Armadilha de escala. Mesma paridade de três bits, mas com um sensor adicional irrelevante, ainda admissível e tão barato quanto os demais. O teste ataca a decisão por número de sensores.
- Ruído. Dois estados, quatro sensores simétricos com acurácia de 0,6 a 0,9 e taxas de 0 a 0,75 em quartos de ponto.

A média principal pondera igualmente as seis famílias dentro de cada bloco. No teste de mudança de distribuição, reponderar as mesmas famílias com pesos 1, 1, 1, 1, 4 e 4. Essa troca simula maior incidência de problemas ruidosos e armadilhas, sem criar réplicas independentes. Relatar por preço o ganho líquido pareado do seletor contra cada controle e o arrependimento frente ao teto. Bandas simultâneas aproximadas para os quatro contrastes primários usam ±2,50 erros padrão das diferenças por bloco. As outras comparações são diagnósticas. Publicar também perdas extremas, roteamento e esgotamento.

Declarar superioridade apenas se, a 0,01 por unidade, o limite inferior do ganho médio principal superar 0,02 ponto contra **cada** controle, se a média sob mudança não for inferior à de nenhum controle e se nenhuma família perder mais de 0,20 ponto em média para seu melhor controle fixo. As margens são decisões de projeto. Nenhum ajuste de regra no teste final. Exigir sempre respeito ao orçamento, rejeição de permissões inválidas e cobrança das buscas esgotadas.
