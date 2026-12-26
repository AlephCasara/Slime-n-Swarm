# Controle com retenção explícita

`BoundedController` é uma opção para séries longas quando há um prazo conhecido de entrega. A implementação original continua disponível para auditoria completa. As políticas suportadas são as de `Controller`, inclusive `fresh` e `strict`. Thompson usa classe própria e permanece fora desta variante.

```python
from slime.retention import BoundedController, ExpiredFeedback

agent = BoundedController(2, max_delay=8, max_changes=4)
first = agent.choose([], (0, 1), (True, True))
second = agent.choose([(0, 1)], (1, 0), (False, True))
```

O relógio começa em zero e avança em toda chamada válida, inclusive quando nenhuma ação é permitida. No passo t, uma entrega da origem i deve satisfazer `1 <= t - i <= max_delay`. O último instante admissível é inclusivo. Uma entrega fora do prazo, inclusive uma duplicata antiga, gera `ExpiredFeedback` antes de qualquer atualização. O lote inteiro é rejeitado e o relógio permanece parado. O chamador decide como reconciliar o registro e reenviar o lote válido. Ausência de entrega não gera imputação de fracasso.

Os registros de escolhas e retornos usam dois anéis de `max(81, max_delay)` posições cada. A janela de 80 origens precisa também da posição que sai no passo seguinte. O prazo só determina quais entregas ainda podem chegar. Observações antigas já incorporadas continuam nos totais até que a própria política as esqueça. Se um corte elimina um prefixo já reciclado, os contadores são reconstruídos a partir do sufixo retido, de 40 passos ou vazio nos detectores atuais.

- `len(agent.choices)` e `len(agent.signals)` dão o relógio absoluto. Leia as posições disponíveis com índices de `agent.choices.oldest` até o relógio, sem incluir o relógio. Consultar uma posição absoluta expirada gera `IndexError`.
- `agent.change_count` é o total de disparos e serve para contabilizar seu custo. `len(agent.changes)` informa somente quantos registros ainda estão disponíveis. Para auditoria completa, é preciso armazenar os eventos fora do controlador.
- A quantidade de posições retidas independe da duração da série para limites fixos. Inteiros que representam o relógio e totais podem crescer em número de bits. O contrato não garante uma quantidade exata de bytes nem protege contra um lote de entrada arbitrariamente grande.

## Verificação

Execute `python3 -m unittest tests.test_retention`. A comparação cobre dez políticas em quatro prazos (1, 17, 81 e 143), 640 passos por combinação, com atrasos embaralhados, vetos e entregas ausentes. O teste adicional de 100 mil passos compara cada ação adaptativa com a implementação integral. No fim, cada anel conserva 81 posições e o registro de mudanças conserva três entradas. As contagens continuam equivalentes. Há também rejeição atômica de um lote que mistura uma entrega válida com uma origem cujo espaço foi reutilizado.

A equivalência observada vale nos casos testados e sob o prazo declarado. Se o ambiente puder entregar resultados legítimos após esse prazo, use o controlador integral ou um registro externo que permita recuperar a origem.
