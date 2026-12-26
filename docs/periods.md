# Frequência da mudança e idade dos dados

## Plano exploratório após o teste principal

No ensaio sequencial a regra adaptativa perdeu para a base em mudanças a cada 40 passos, o mesmo tamanho da memória preservada pelo detector. Este seguimento investiga se a perda depende dessa coincidência. Não muda o resultado da primeira comparação.

Usar 96 sementes novas, 81000 a 81095. Quatro braços, médias (0,15, 0,35, 0,50, 0,80) e sua inversa, horizonte 320. Mesmos sorteios potenciais, permutação e desempate dentro da semente. Retorno em um passo. Variar o intervalo entre inversões em 10, 20, 30, 40, 50, 60, 80, 120 e 160 passos, com fase zero ou com deslocamento inicial uniforme entre zero e o intervalo menos um. A fase de 160 com deslocamento zero dá uma troca no meio. Incluir um controle estável e um controle com todas as médias em 0,5. Os 20 casos têm o mesmo peso no resumo por semente. Fase aleatória usa fluxo próprio. A parametrização se inspira na quebra já vista, sem pretensão confirmatória.

Comparar base, UCB histórico, reinício periódico a cada 80 passos, detector principal, corte sem aumento de exploração e dois diagnósticos novos. O primeiro, `fresh`, apaga também os 40 passos recentes quando o mesmo detector dispara, sem aumentar a exploração. O segundo, `strict`, repete a limpeza total exigindo um desvio absoluto maior que 0,30 e que 2,8 vezes a raiz de 0,25 × (1/n recente + 1/n antigo). Ambos esperam pelo menos 56 passos antes de uma nova inspeção. Cobrar os mesmos preços adicionais do protocolo principal. Não ajustar depois de medir.

Avaliar perda líquida, disparos e fração de trajetórias com ao menos um disparo por cenário. Medir ganhos pareados por semente e pior intervalo. Para recomendar um novo ensaio de uma variante, exigir ganho médio maior que 1 ponto sobre a base com o limite inferior da banda de 2,70 erros padrão acima de zero e nenhuma perda média por cenário superior a 8 pontos contra a base. Outros contrastes são descritivos. Uma vantagem no resumo desses 20 casos não autorizaria aplicação automática.

## Resultado

**O dano se estende de 30 a 60 passos e persiste quando o relógio das inversões começa em uma fase aleatória.** A pior média foi a do detector com intervalo 40 e fase zero. Nesse caso a perda subiu de 59,26 para 95,05 pontos. Ao inverter só uma vez na metade do horizonte, a perda caiu de 30,83 para 24,92. O benefício depende de quanto tempo a informação recém-incorporada segue útil.

| Método | Perda média | Ganho sobre a base | Banda aproximada | Pior ganho por cenário |
|---|---:|---:|---:|---:|
| Base | 57,10 | 0 | — | 0 |
| UCB | 52,38 | +4,72 | +2,32 a +7,12 | −26,83 |
| Reinício periódico | 54,97 | +2,13 | +0,20 a +4,06 | −16,18 |
| Detector | 66,48 | −9,37 | −10,87 a −7,88 | −35,79 |
| Só corte | 66,83 | −9,73 | −11,26 a −8,20 | −34,95 |
| Apagar tudo | 57,22 | −0,12 | −1,67 a +1,43 | −5,94 |
| Apagar com limiar estrito | 57,08 | +0,02 | −1,37 a +1,41 | −6,27 |

A média usa 96 blocos. Foram 4.300.800 passos avaliados, contando as sete políticas. Esta mistura dá peso elevado às inversões frequentes. UCB tem a menor perda média aqui e sofre no cenário estável. A [medição principal](sequencial.md) dá pesos diferentes e inclui retornos atrasados e indicadores enganosos. Os dois resumos não devem ser agregados como uma única população.

### Sensibilidade à fase

Perdas médias em pontos por trajetória de 320 passos. Cada célula contém o par **base / detector**.

| Passos entre inversões | Início alinhado | Início aleatório |
|---:|---:|---:|
| 10 | 105,23 / 103,70 | 105,33 / 105,39 |
| 20 | 77,61 / 80,88 | 84,21 / 85,77 |
| 30 | 65,58 / 88,71 | 69,70 / 92,15 |
| 40 | 59,26 / 95,05 | 63,11 / 94,42 |
| 50 | 63,43 / 91,73 | 55,85 / 88,47 |
| 60 | 62,12 / 76,28 | 55,80 / 72,53 |
| 80 | 46,39 / 46,45 | 52,67 / 55,13 |
| 120 | 44,48 / 37,94 | 47,90 / 42,35 |
| 160 | 30,83 / 24,92 | 44,27 / 34,38 |

A fase também afeta o controle periódico. Com inversões a cada 80 passos, o reinício pré-programado perde 25,90 no caso alinhado e 51,34 com fase aleatória. Sincronizar o simulador com uma política pode fabricar uma vantagem aparente.

### Falsos alarmes

Sem diferenças entre os braços, o detector original disparou ao menos uma vez em 89 de 96 trajetórias. O limiar estrito reduziu a contagem para 10. No ambiente estável com diferenças reais entre os braços, as contagens foram 32 e 1. As taxas se referem à trajetória inteira, que contém várias oportunidades de disparo.

O contraste entre `cut_only` e `fresh` isola a decisão de preservar dados recentes na primeira mudança. As escolhas posteriores e a frequência de inspeção também mudam. As duas variantes exploratórias reduziram a pior perda relativa, mas nenhuma alcançou o ganho médio e a banda exigidos. Não há base para promover uma delas. Consulte os [dados por caso](../reports/periods.json), o [gerador](../slime/periods.py) e os [testes](../tests/test_periods.py).
