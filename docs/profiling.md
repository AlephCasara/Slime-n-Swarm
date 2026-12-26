# Custo de implementação e retenção de histórico

Medição exploratória em CPython 3.14.7, com a biblioteca padrão. Para repetir, execute `python3 -m slime.profiling` na raiz. As durações variam entre máquinas e execuções. **Nenhum tempo de CPU é convertido em pontos** ou usado para ajustar o controlador.

## Método

Cada sequência contém 320 entregas binárias com atraso de um passo. Os quatro braços são elegíveis e recebem o mesmo resultado potencial em dado instante. Na primeira sequência, todo resultado vale 1. Na segunda, quatro blocos de 80 entregas alternam 0, 1, 0 e 1. Isso força mudanças observáveis sem alterar o melhor braço. As políticas podem atribuir um mesmo resultado a braços diferentes, conforme suas escolhas. Por isso as medições comparam a implementação completa sob entradas iguais e não o custo isolado de uma operação aritmética.

As entregas e as permutações de desempate são preparadas uma vez, com semente 4401. Cada repetição começa com um controlador novo e uma escolha inicial fora da medição, que torna a primeira entrega válida. O relógio `process_time_ns` cobre apenas o laço de 320 chamadas a `choose`, incluindo validação, atualização e seleção. Não há sorteios nem geração de cenários nesse intervalo. A primeira volta de seis ordens distintas aquece o processo. Seguem dez voltas, cada uma com todas as seis permutações das três políticas. São 60 medições por política e sequência.

## Resultados

Tempo de CPU em microssegundos por 320 chamadas. Cada célula mostra a mediana e os percentis 25 e 75 entre colchetes. Nas três últimas linhas, cada diferença é calculada dentro da mesma repetição antes de obter os quantis.

| Método ou contraste | Constante | Inversões |
|---|---:|---:|
| Base | 935,47 [919,48 a 959,12] | 913,82 [793,05 a 919,08] |
| Só corte | 1.106,44 [1.085,69 a 1.146,14] | 1.076,38 [932,83 a 1.080,55] |
| Adaptativo | 1.096,90 [1.077,73 a 1.155,04] | 1.073,55 [928,99 a 1.078,34] |
| Só corte menos base | +165,51 [151,66 a 191,21] | +158,06 [140,91 a 163,07] |
| Adaptativo menos base | +162,87 [152,85 a 194,50] | +156,52 [141,50 a 161,54] |
| Adaptativo menos só corte | −2,63 [−24,34 a 24,10] | −2,65 [−6,99 a 0,20] |

Na sequência constante, as duas variantes monitoradas fizeram 34 inspeções e nenhum corte. Na sequência com inversões fizeram 29 inspeções e cinco cortes. A variante adaptativa passou 160 passos em recuperação. As medianas pareadas indicam acréscimo de cerca de 0,5 µs por escolha sobre a base. A diferença entre as duas variantes monitoradas foi pequena diante da dispersão observada. Esses quartis descrevem variação de execução da mesma entrada. Não são intervalos de confiança nem replicações independentes de desempenho científico.

## Memória

Em uma execução separada, os blocos de 80 desfechos se repetiram com ordem fixa e atraso de um passo. A soma de `sys.getsizeof` de `choices` e `signals` foi idêntica nos três métodos.

| Passos | Bytes das duas listas | Início da memória adaptativa | Cortes adaptativos |
|---:|---:|---:|---:|
| 1.000 | 17.712 | 944 | 18 |
| 10.000 | 170.352 | 9.952 | 187 |
| 100.000 | 1.601.968 | 99.928 | 1.874 |

Depois de 100 mil passos, só os últimos 72 estavam na estimativa adaptativa. Cada lista ainda continha os 100 mil registros. A medição exclui objetos referenciados, a lista de mudanças e o restante do processo. O histórico cresce linearmente mesmo quando a estimativa descarta observações antigas.

Não houve falha de contagem nesta execução finita. Para uso contínuo, é necessário definir retenção e atraso máximo ou manter um registro externo indexado por origem. Simplesmente remover posições antigas mudaria os índices e impediria reconhecer entregas tardias e duplicatas. Sem uma política de expiração, não se deve anunciar memória limitada.
