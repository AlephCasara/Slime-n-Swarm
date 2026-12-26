# SLIME · Controlador adaptativo de decisões

**A troca de memória compensou em mudanças isoladas e prejudicou a decisão em ciclos curtos.** Na média dos 12 ambientes, o controlador com detector perdeu 44,28 pontos por trajetória. A base simples perdeu 41,59. Mantivemos a base como padrão do roteador.

Nesta segunda rodada de red team, o SLIME decide quando explorar, esquecer observações ou pagar por informação. Todos os experimentos são sintéticos. As recomendações não executam ações externas.

[Relatório da rodada](docs/rodada2.md) · [Protocolo sequencial](docs/protocolo-r2.md) · [Resultados em JSON](reports/) · [Testes](tests/)

## Reproduza a pior derrota observada

Na raiz do repositório com Python 3.11 a 3.14, sem instalar dependências, execute

```sh
python3 -m slime.round2 demo --scenario pulse --seed 74014 --trace
```

Quando a melhor opção troca a cada 40 passos, o detector pode conservar exatamente a experiência do regime que terminou. Na semente acima, isso acontece nos passos 120, 160, 200, 240 e 280. A perda acumulada chega a 111,22 contra 34,45 da base. Este é um caso extremo escolhido após a medição. Troque `pulse` por `switch` para simular uma única mudança.

## Onde o núcleo quebra

| Experimento | Resultado que orienta a implementação |
|---|---|
| [Decisões sequenciais](docs/sequencial.md) | O detector ganhou de seis comparadores, mas perdeu para a base em 130 de 160 blocos. Mesmo com monitoramento gratuito perdeu 1,76 ponto em média. |
| [Frequência e fase](docs/periods.md) | Os danos persistiram entre 30 e 60 passos por regime. Um limiar mais estrito reduziu falsos alarmes sem demonstrar ganho médio. |
| [Seleção de método](docs/portfolio.md) | Contar sensores viáveis superou o seletor completo em 0,00536 ponto líquido, com 768 planos iguais. |
| [Custo da busca](docs/ranking.md) | Adiar a expansão das alternativas eliminou três esgotamentos de orçamento. A economia beneficiou também a regra simples. |
| [Sensores inúteis](docs/filtering.md) | Retirar sensores constantes rendeu 0,82444 ponto contra a regra corrigida na mistura testada. O filtro perdeu nos 576 casos limpos. |
| [Informação ausente](docs/identifiability.md) | Construímos dois mundos com o mesmo histórico visível e escolhas ótimas opostas. Nenhum detector resolve esse caso apenas com o histórico. |
| [Auditorias pagas](docs/audit_rule.md) | Uma regra simples reproduziu o planejamento dinâmico em 1.220 células com cotas pequenas. Encontramos desacordos a partir de cinco auditorias. |

Os ensaios sequenciais avaliaram 9.830.400 passos de políticas em dois estudos. O primeiro tem 160 blocos de teste e o segundo 96. A análise pareada usa os blocos. Os passos de uma trajetória compartilham o mesmo passado.

## Usar o controlador

```python
from slime.router import Task, route

selection = route(
    Task.SEQUENTIAL, goal_defined=True, evidence_valid=True,
    arms=2, policy="adaptive",
)
agent = selection.controller
first = agent.choose([], (0, 1), (True, True))
second = agent.choose([(0, 1)], (1, 0), (False, True))
assert (first, second) == (0, 1)
```

Cada chamada recebe retornos com o índice temporal da escolha original e um valor binário, a ordem de desempate e as permissões por braço. No passo 1 chega um sucesso do passo 0 e só o braço 1 está permitido. Sem opções permitidas, o agente retorna `None`. Omitir `policy` no roteador seleciona `base`. Para sequências longas, leia a [medição de memória](docs/profiling.md) e o [contrato de retenção limitada](docs/retention.md).

## Recalcular e testar

```sh
python3 -m slime.round2 finite --seed 63000 --price 1/100 --routed
python3 -m unittest discover -v
python3 -m slime.round2 verify --jobs 3
```

O primeiro comando simula uma decisão pontual com um sensor irrelevante. Remova `--routed` para ver o método original. O último comando recalcula e compara os sete relatórios sem modificar os arquivos. Use `--jobs 1` para rodar em série.

Para propor uma melhoria, registre a hipótese, o controle mais simples competitivo, os custos e o critério de rejeição antes de medir. Guarde uma semente que quebre o método, teste também um ambiente sem vantagem possível e reserve novos blocos para confirmação. Os [próximos testes propostos](docs/rodada2.md#próximas-hipóteses-que-podem-falhar) partem das falhas desta rodada.
