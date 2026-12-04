# EXP-05 | Estagiamento com acelerômetro na cabeça

Protocolo da trilha A, aprovado em 03/12/2026 antes da abertura dos EDFs.

O autor aprovou em 03/12 o uso local da BOAS v1.1.3 neste estudo. Os brutos ficam em `dados-locais/`, fora do Git, e são apagados após o uso. Só resultados agregados entram no repositório. O `LGPD-03` permanece 🔴 para os demais usos. [BOAS v1.1.3](https://openneuro.org/datasets/ds005555/versions/1.1.3)

## Portão 0

- Selecionar por catálogo de canais, `pid` e anotação `stage_hum` antes de ler os sinais. Exigir os três eixos da faixa, `PSG_THOR` e pelo menos 20 épocas REM. Reter a primeira noite elegível por identificador numérico de gravação e exigir 15 pessoas. Épocas sem estágio preservam sua posição na grade de 30 s da PSG e ficam fora da pontuação. [Descrição publicada da BOAS](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)
- Conferir início, amostras, duração e continuidade dos EDFs. Estimar o atraso e a deriva por correlação cruzada dos envelopes de movimento nos três terços da noite, começando pela cinta torácica e recorrendo ao EMG de queixo se a cinta for inconclusiva. Os envelopes usam energia em blocos de 125 ms, após passa-altas de 0,8 Hz para faixa e cinta e 15 Hz para EMG. A busca é de ±30 s em torno da diferença dos cabeçalhos. Exigir correlação de pelo menos 0,20 e margem de 0,05 sobre picos a pelo menos 2 s de distância. Ajustar uma reta aos três atrasos e aceitar deslocamento inicial absoluto ≤ 1 s, deriva absoluta ≤ 1 s/h e resíduo máximo ≤ 0,5 s.
- As três primeiras noites devem passar. Se uma falhar, encerrar a análise de estágios. Depois do piloto, excluir as falhas de alinhamento sem substituição e aplicar novamente o piso de 15 pessoas.

## Análises previstas após o portão

- **A1 principal.** Passa-baixas de 21 Hz antes da reamostragem a 50 Hz, como aproximação do filtro do MPU. Usar a escala de ±8 g, 4096 LSB/g, saturação no intervalo de `int16` e a cadeia C2 congelada com a quantização da fila de envio. Se a unidade física não puder ser confirmada, escolher as janelas completas de 30 s no décimo inferior do desvio da norma e usar a gravidade como âncora. A mediana da norma nesses trechos deve ficar entre 0,9 e 1,1 g após a conversão. Se a escala não puder ser sustentada, parar A1. Usar `total`, `status`, `enmo_media`, `enmo_desvio`, `enmo_max`, `mag_din_media`, `zcr` e `p_frac`, condicionados à conferência de invariância à rotação. O contexto usa as épocas anterior e seguinte contíguas e o tempo decorrido da época central. [Escala do firmware](../firmware/nucleo/fifo_mpu.h) · [Cálculo das características](../firmware/nucleo/caracteristicas.cpp) · [Limitação de orientação no produto](LIMITACOES-TCC.md)
- **A1 secundária.** Acrescentar `ax`, `ay`, `az` e os três componentes de `g` nos mesmos instantes. A diferença em relação à principal descreve o ganho de orientação nesta faixa de cabeça. A comparação é descritiva.
- **A2.** Aplicar passa-banda de 0,08 a 0,80 Hz nos eixos e usar o primeiro componente principal por noite, sem estágios, com o coeficiente de maior módulo positivo. Usar uma polaridade. Relatar por classe a fração das épocas com frequências da cabeça e da cinta dentro de ±1 rpm pelo detector do EXP-03 e a cobertura de detecção. Usar o ResSleepNet congelado e a preparação da fase 1, inclusive a regra de 1.200 épocas, em ambiente separado. Permissão solicitada em 02/12, aguardando resposta. O autor autorizou execução acadêmica e local com pesos fora do Git. Em caso de negativa, retirar A2 e o teto do ResSleepNet do relatório e do TCC e registrar a retirada no diário. [Detector do EXP-03](EXP-03-ESTAGIAMENTO-ACUSTICO.md) · [Preparação da fase 1](ESTAGIAMENTO-CAMINHOS.md) · [Artigo do ResSleepNet](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/) · [README dos autores](https://github.com/zhuangzx1127/ResSleepNet)
- **A3.** Classe majoritária do treino de cada partição, só tempo decorrido, R+ com `PSG_THOR` e ResSleepNet congelado com `PSG_THOR`. Usar as mesmas pessoas, épocas e cinco partições `GroupKFold` do R+ por pessoa e pesos balanceados no treino. Comparar com os números da fase 1 em 39 pessoas só descritivamente.

A1 principal e A2 passam em três classes com κ ≥ 0,40, sensibilidade de REM ≥ 50%, Δκ ≥ 0,10 sobre a melhor referência trivial e limite inferior do IC95% pareado maior que zero. Usar 10.000 réplicas por pessoa, semente `20261203`, e recalcular a melhor referência em cada réplica. Em quatro classes, relatar sem limiar. Relatar matrizes, sensibilidade por classe e mínimo, P25, mediana, P75 e máximo do κ por pessoa.

| Desfecho | Sustenta | Limite para o texto do TCC |
| --- | --- | --- |
| A1 principal passa | O movimento da cabeça, calculado como no firmware, separou vigília, NREM e REM acima da hora da noite na BOAS. | A faixa acompanha a testa. O desempenho com o sensor sob a cabeça requer teste próprio. |
| A2 passa | A aceleração da faixa contém respiração utilizável pelo modelo treinado com cintas. | A captação dessa respiração pelo MPU sob a cabeça é a pergunta da trilha B. |
| Ambos rodam e ficam abaixo do critério | Os métodos avaliados ficaram abaixo dos critérios de estagiamento nesta base. | Outros métodos e sensores seguem em aberto. |


## Resultado do Portão 0 em 03/12/2026

**Trilha A interrompida antes do estagiamento.** Das 128 noites dos catálogos, 32 ficaram fora por faltar pelo menos um eixo, 64 por faltar a cinta torácica, duas por faltarem ambos os requisitos e dez por serem gravações elegíveis adicionais de uma pessoa já selecionada. Todas as 30 noites com os canais exigidos tinham pelo menos 20 épocas de REM. Foram selecionadas 20 pessoas, uma noite por pessoa. As outras 80 pessoas ficaram sem o pareamento de canais exigido.

Os catálogos das 20 noites selecionadas declaram 256 Hz para cada eixo. No único par aberto, ambos os cabeçalhos indicaram o mesmo início e 33.598 s de duração, com 8.601.088 amostras por eixo e na cinta, a 256 Hz. O EDF da faixa declara `g` nos três eixos. Taxa nativa do chip, faixa física, resolução e posição exata da IMU na testa seguem **NÃO CONFERIDO**. A documentação publicada identifica a montagem frontal e a IMU na faixa. [Descrição da BOAS v1.1.3](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)

| Âncora no primeiro terço | Pico de correlação | Margem sobre o pico concorrente | Resultado |
| --- | ---: | ---: | --- |
| Cinta torácica | 0,146 | 0,028 | Abaixo dos dois mínimos |
| EMG de queixo | 0,393 | 0,040 | Margem abaixo do mínimo de 0,05 |

A falha no primeiro terço impediu estimar deslocamento e deriva com três âncoras. Das três noites do piloto, uma foi verificada e reprovou. As outras 19 selecionadas ficaram sem inspeção. A1, A2 e A3 ficaram sem execução. O executável da C2 estava previsto para depois do portão. Nenhuma época foi avaliada e não há κ ou sensibilidade de REM para a subamostra.

**Frase para o TCC.** Na BOAS v1.1.3, a verificação temporal entre a faixa frontal e a PSG foi inconclusiva no primeiro par do piloto, apesar de os cabeçalhos indicarem o mesmo início e duração. A capacidade da aceleração da cabeça de separar estágios ficou sem avaliação.

Os dois EDFs foram conferidos por tamanho e SHA-256 e apagados após cada execução do primeiro par. Os resumos agregados locais ficaram em `dados-locais/exp-05-a/`, sem séries, características ou rótulos por pessoa.

## Emenda ao Portão 0, 04/12/2026

**Motivo.** No primeiro par de 03/12, os cabeçalhos indicaram o mesmo início, 33.598 s e 8.601.088 amostras por canal conferido. As âncoras de movimento foram fisiologicamente inadequadas para confirmar o relógio: testa, tórax e queixo podem se mover em momentos distintos. A verificação temporal ficou inconclusiva. Nenhum estágio foi lido pelas rotinas de alinhamento. A contagem de REM serviu apenas à triagem de elegibilidade. [Resultado original na PR #359](https://github.com/vitormendes4072/DormioSmart/pull/359)

**Âncora principal.** O EEG frontal HB_1 e HB_2, situado aproximadamente em AF7 e AF8, e a IMU estão no mesmo EDF da faixa e compartilham sua grade temporal. Na PSG, usar PSG_F3, PSG_F4 e o EOG. Usar PSG_EOG quando presente, ou o par PSG_EOGL e PSG_EOGR. Exigir os dois canais frontais em cada aparelho e uma dessas configurações de EOG. Piscadas e movimentos oculares geram atividade elétrica que pode aparecer nos dois registros. A referência elétrica dos canais da faixa está **NÃO CONFERIDA**. [README da BOAS v1.1.3](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)

Aplicar a cada canal um passa-banda Butterworth de ordem 2, 0,5 a 10 Hz, em fase zero. Dividir o sinal filtrado pelo RMS global do próprio canal e calcular a energia média quadrática em blocos de 125 ms. Calcular a média das energias dos dois canais da faixa. Na PSG, dar metade do peso à média das energias de F3 e F4 e metade à média das energias dos canais de EOG da configuração exigida. Tirar a raiz quadrada de cada envelope combinado e limitá-lo ao seu percentil 99,9. Correlacionar os dois envelopes uma vez por terço. Os campos stage_hum e stage_ai ficam fora da construção e da escolha da âncora.

**Limites e relato.** Manter a busca de ±30 s a partir da diferença de início dos cabeçalhos e os três terços. Exigir em cada terço correlação ≥ 0,20 e margem ≥ 0,05 sobre picos a pelo menos 2 s, com pico fora das bordas da busca. Só estimar deslocamento inicial, deriva e resíduo com três picos válidos. Aceitar deslocamento inicial absoluto ≤ 1 s, deriva absoluta ≤ 1 s/h e resíduo máximo ≤ 0,5 s. Relatar os picos, margens e atrasos candidatos de todos os terços, inclusive em caso de falha. Cinta torácica e EMG de queixo conservam os métodos de 03/12 e têm função descritiva.

**Parada.** As três primeiras noites da seleção original, incluindo a primeira de 03/12, precisam passar com a âncora principal. A primeira falha no piloto encerra a trilha A sem outra emenda. Depois de um piloto aprovado, excluir falhas sem substituição e exigir pelo menos 15 pessoas alinhadas antes de A1, A2 e A3. Permanecem os critérios, as 10.000 réplicas e a semente 20261203 do protocolo aprovado. O download dos EDFs para esta emenda começa após a integração da PR documental.

## Resultado da emenda com EEG frontal

A PR #360 foi integrada com CI verde antes do download. A triagem de elegibilidade voltou a selecionar 20 pessoas na mesma ordem. Os dois pares abertos usaram `PSG_EOG` com `PSG_F3` e `PSG_F4`. Em ambos, os cabeçalhos da faixa e da PSG indicaram o mesmo início e a mesma duração por par. O par 1 tinha 33.598 s e 8.601.088 amostras por canal conferido, e o par 2 tinha 28.002 s e 7.168.512 amostras. Nenhum rótulo de estágio entrou no alinhamento. [Pré-registro integrado](https://github.com/vitormendes4072/DormioSmart/pull/360)

### Âncora EEG e EOG

| Noite no piloto | Terço | Pico | Margem | Atraso candidato (s) | Pico válido |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 0,669 | 0,408 | 0,000 | Sim |
| 1 | 2 | 0,534 | 0,399 | 0,000 | Sim |
| 1 | 3 | 0,214 | 0,201 | 0,000 | Sim |
| 2 | 1 | 0,789 | 0,505 | 0,000 | Sim |
| 2 | 2 | 0,873 | 0,519 | 0,000 | Sim |
| 2 | 3 | -0,106 | 0,021 | 0,125 | Não |

| Noite no piloto | Deslocamento inicial (s) | Deriva (s/h) | Resíduo máximo (s) | Resultado |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0,000 | 0,000 | 0,000 | Passou |
| 2 | Indisponível | Indisponível | Indisponível | Inconclusiva |

A noite 1 passou com atraso de zero nos três terços, dentro da resolução de 125 ms. Na noite 2, os dois primeiros terços tiveram atraso candidato de zero. No terceiro, a maior correlação da janela de busca foi −0,106, com margem 0,021. Esse pico ficou abaixo dos dois limites e não permite ajustar deslocamento, deriva ou resíduo para a noite inteira.

### Cinta torácica e EMG de queixo

Cada célula de terço traz pico de correlação, margem e atraso candidato em segundos, nessa ordem. As âncoras secundárias têm função descritiva.

| Noite | Âncora | Terço 1 | Terço 2 | Terço 3 | Deslocamento (s) | Deriva (s/h) | Resíduo (s) |
| ---: | --- | --- | --- | --- | ---: | ---: | ---: |
| 1 | Cinta | 0,146 / 0,028 / -0,125 | 0,116 / 0,017 / -0,125 | 0,103 / 0,038 / 0,000 | Indisponível | Indisponível | Indisponível |
| 1 | EMG | 0,393 / 0,040 / -0,125 | 0,371 / 0,112 / -0,125 | 0,351 / 0,072 / -0,250 | Indisponível | Indisponível | Indisponível |
| 2 | Cinta | 0,240 / 0,052 / -0,125 | 0,201 / 0,077 / 0,000 | 0,269 / 0,129 / 0,000 | -0,136 | 0,024 | 0,042 |
| 2 | EMG | 0,285 / 0,114 / -0,125 | 0,410 / 0,113 / -0,125 | -0,038 / 0,004 / 0,000 | Indisponível | Indisponível | Indisponível |

Na noite 2, a cinta cumpriu os limites descritivos. A decisão de parada permaneceu ligada à âncora principal definida na emenda.

**Trilha A encerrada no Portão 0.** A primeira noite passou e a segunda ficou inconclusiva com o EEG frontal. Pela regra de parada, a terceira e as outras 17 noites selecionadas ficaram sem abertura. A1, A2 e A3 ficaram sem execução e nenhuma época foi pontuada para estagiamento. Os quatro EDFs foram conferidos por tamanho e SHA-256 e apagados após uso. O resumo local ficou em `dados-locais/exp-05-a/emenda-eeg/`, sem junctions.

**Frase para o TCC.** Na BOAS v1.1.3, a verificação temporal entre a faixa frontal e a PSG ficou inconclusiva no piloto. Não foi possível confirmar toda a janela exigida pelo protocolo, nem com o EEG frontal da própria faixa como referência. A capacidade da aceleração da cabeça de separar estágios ficou sem avaliação.
