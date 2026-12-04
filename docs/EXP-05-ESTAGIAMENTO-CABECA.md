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
