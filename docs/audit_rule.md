# Quando vale pagar por mais um voto?

**Diagnóstico posterior ao [experimento de identificabilidade](identifiability.md).** A programação dinâmica ainda vencia cinco regras simples em duas células nominais. Uma regra que considera o custo de desfazer o desempate reproduziu as decisões do plano nas 240 células originais, inclusive naquelas duas. Com cinco auditorias disponíveis já há um contraexemplo. O placar original permanece como registrado.

## Regra após uma ausência

Mantemos os dois mundos, a escolha por maioria com sorteio justo em empate e a hipótese de auditorias fiéis. A decisão usa apenas as rodadas restantes *r*, incluindo a atual, a cota restante *k*, o saldo de votos *d* e a taxa *c*. Sem cota ou na última rodada, não há compra. Em igualdade de valor, a regra conserva a cota.

- **Saldo zero.** Um voto eleva a chance de acertar de 1/2 para 4/5. Como o melhor braço rende 0,30 ponto a mais, compra-se se 0,09 × (*r* − 1) > *c*.
- **Um voto de vantagem e pelo menos duas auditorias disponíveis.** O voto seguinte pode restabelecer o empate com probabilidade 2 × (4/5) × (1/5) = 8/25. Nesse caso, uma nova auditoria pode mudar o braço preferido. Compra-se agora se o valor esperado dessa oportunidade superar *c*.
- **Demais casos.** A regra preserva a cota. Com no máximo quatro auditorias iniciais, ao chegar a dois votos de vantagem restam no máximo dois votos para contestá-la. Eles podem levar ao empate, sem inverter a maioria.

Após o empate, a primeira ausência futura ocorre daqui a *j* rodadas com probabilidade 2⁻ʲ. O valor da oportunidade no segundo caso é

\[
\frac{8}{25}\sum_{j=1}^{r-2}2^{-j}
\max\left\{0,\frac{9}{100}(r-1-j)-c\right\}.
\]

A [implementação](../slime/audit_rule.py) usa a soma geométrica fechada. O [teste](../tests/test_audit_rule.py) integra os instantes de espera um a um. Com *r* = 3 o limite de compra é exatamente 9/725. A taxa 0,01 ainda justifica pagar.

## Tentativa de refutação

Um desacordo em qualquer estado alcançável refuta a igualdade de decisões na grade. O avaliador também compara as frações exatas de arrependimento esperado, incluindo taxas, e número esperado de auditorias em cada mundo. O custo computacional das políticas fica fora da métrica. Cada tripla de horizonte, cota e taxa é avaliada com 0%, 25%, 50% e 100% de inversões. Ambos os métodos desconhecem essa taxa de erro.

A extensão usa horizontes 1, 3, 4, 5, 6, 9 e 15, cotas de 0 a 6 e 8 e preços 0, 1/1000, 1/100, 9/725, 1/50, 9/100 e 11/40. As células são cálculos sobre o mesmo modelo, sem amostragem. Os novos horizontes ficam fora da grade inicial. O desenho é exploratório.

| Grade | Triplas com decisões iguais | Células com arrependimento e uso iguais |
|---|---:|---:|
| Original | 60/60 | 240/240 |
| Extensão com cota até 4 | 245/245 | 980/980 |
| Extensão com cota 5, 6 ou 8 | 117/147 | 468/588 |

**Contraexemplo com custo positivo.** Em seis rodadas, cinco auditorias e taxa 1/1000, dois votos concordantes podem deixar três auditorias e quatro rodadas, incluindo a atual. Três votos contrários ainda podem inverter a escolha. O plano compra após uma ausência nesse estado e a regra para. Com rótulos fiéis, o arrependimento esperado da regra supera o do plano em 237/5.000.000 de ponto. Com taxa zero a diferença sobe para 9/62.500.

Nas 30 triplas divergentes, o plano vence com 0% e 25% de inversões. Com 50%, os votos deixam de informar e a regra ganha em 21 casos por gastar menos. Nos outros nove, as auditorias são gratuitas e o arrependimento empata apesar do consumo diferente. Com 100%, a regra ganha nos 30 casos. Esses resultados delimitam a comparação nas grades examinadas. A igualdade em cotas pequenas também reproduz os erros do plano quando o canal está mal especificado.

## Reprodução

Execute `python3 -m unittest tests.test_audit_rule` e `python3 -m slime.audit_rule` na raiz. O [relatório](../reports/audit_rule.json) guarda os totais e o primeiro desacordo de cada tripla divergente, com resultados por nível de inversão. Valores positivos de `rule_minus_dp` favorecem o plano.
