# EXP-03 — Viabilidade do estagiamento do sono pelo envelope acústico

## Conclusão após a segunda checagem em 02/12/2026

**EXP-03 inviável na base Tao 2025 V5 por falta de alinhamento verificável.**
A decisão se baseia no primeiro par, conforme a regra de parada do protocolo.
Um par foi excluído e os outros 49 ficaram sem inspeção. A comparação entre
representações e a detecção respiratória por classe ficaram sem medição.

| Caminho, na ordem executada | Evidência |
| --- | --- |
| 1. Script na raiz | O MD5 de `osa_data_eng.py` conferiu na V5. Em leitura estática, `load_single_data` (linhas 62–140) carrega o áudio integral com `librosa.load(file, sr=None)` e passa `record_start` ao extrator do hipnograma. `extract_sleep_stage` (linhas 273–288) subtrai o início do PSG dos horários do CSV. O script não recorta nem desloca o áudio nesse caminho. Tampouco registra como o primeiro quadro do WAV publicado foi associado ao início do PSG. |
| 2. WAV do celular | A inspeção dos blocos do RIFF, sem decodificar amostras nesta etapa, confirmou `fmt `, `LIST/INFO` com apenas `ISFT` e `data`. Sem timestamp de criação ou início no WAV. |
| 3. Gravadores | As duas estruturas RIFF foram lidas via HTTP Range. Têm 11.781,568 s e 15.844,160 s, respectivamente, contra 35.190 s entre os timestamps extremos do hipnograma. Ambos trazem apenas `ISFT` em `LIST/INFO` como metadado. A condição para correlação com um gravador de referência ficou sem atendimento. |
| 4. Eventos do PSG | Dos 86 eventos (85 hipopneias e uma apneia obstrutiva), 31 e suas janelas de comparação caíram no áudio no melhor deslocamento. Esse candidato ficou abaixo da margem exigida e acima do limite do teste de permutação. |

O script de terceiros ficou fora do Git e foi apenas lido. Os WAVs, o JSON e o
CSV permanecem em `dados-locais/tao2025/`, fora do repositório. Para os
gravadores, somente os metadados foram consultados. [ScienceDB V5](https://doi.org/10.57760/sciencedb.19070)

### Teste da âncora respiratória

O protocolo foi fixado antes dos escores. O deslocamento representa o tempo
da primeira amostra do WAV em relação a `record_start`. A busca varreu de
−7.200 a +21.600 s em passos de 1 s, com pelo menos 30 eventos integralmente
cobertos, incluindo 5 s antes e depois. Eventos com duração inferior a 4 s
ficaram fora. O envelope foi calculado em janelas completas de 1 s, em dBFS.
O escore foi a média por evento da diferença entre a média das duas janelas
externas de 5 s e a média da segunda metade do evento.

A aceitação exigia pico interno de pelo menos 1 dB, largura de até 7 s à
meia altura entre o pico e o melhor concorrente a mais de 5 s, vantagem de
pelo menos 0,50 dB e 20% sobre esse concorrente e `p ≤ 0,01`. O teste nulo
usou 999 rotações aleatórias dos horários dentro de cada hora relativa ao
PSG, preservando a duração dos eventos e o espaçamento circular dos seus
inícios dentro da hora. Cada réplica repetiu a varredura inteira. O valor
de p inclui a própria observação no numerador e no denominador. O teste
usou apenas o envelope, os horários e a duração dos eventos, sem estágios
do sono.

| Medida | Obtido | Exigido |
| --- | ---: | ---: |
| Pontuação do maior pico (+19.285 s) | 1,235 dB | ≥ 1 dB |
| Pontuação do melhor concorrente | 1,095 dB | — |
| Margem | 0,140 dB (12,8%) | ≥ 0,50 dB e ≥ 20% |
| Largura | 2 s | ≤ 7 s |
| Permutação, corrigida pela busca | 0,080 | ≤ 0,010 |

A sondagem foi feita em Python no Windows com
[`ml/alinhamento_tao.py`](../ml/alinhamento_tao.py). O controle sintético
recuperou o deslocamento injetado de +41 s e recusou o envelope sem quedas
associadas aos eventos. O outro teste conferiu a grafia `evnet_start` e a
virada de dia. O pico observado nos dados reais não é uma referência
temporal validada.

## Checagem de alinhamento em 02/12/2026

**Estudo suspenso antes da avaliação.** Foi inspecionado um dos 50 pares previstos, excluído por origem temporal do WAV não confirmada. Os outros 49 pares ficaram sem inspeção. Nenhuma época entrou em avaliação. O desempenho em três e quatro classes e a fração de épocas com respiração detectada por classe ficaram sem medição.

O autor aprovou em 02/12 o uso local da base Tao 2025 para este estudo. O `LGPD-03` permanece 🔴 para os demais usos.

| Checagem local | Resultado |
| --- | --- |
| Integridade dos três arquivos autorizados | 3 de 3 MD5 conferem com a listagem V5 do ScienceDB. A verificação recusou um MD5 trocado deliberadamente. |
| Hipnograma | 1.174 linhas consecutivas, com 1.173 intervalos de 30 s e uma passagem pela meia-noite. A última linha está sem rótulo. Entre o primeiro e o último timestamp há 35.190 s (9 h 46 min 30 s). |
| Anotação JSON | O campo `record_start` antecede o primeiro timestamp do hipnograma em 6.120 s (1 h 42 min). A chave de início dos eventos é `evnet_start`, com a grafia do arquivo. |
| Duração do WAV | PCM mono de 16 bits a 8.000 Hz. São 178.063.360 amostras e 22.257,92 s (6 h 10 min 57,92 s), 12.932,08 s a menos que o intervalo do hipnograma. |
| Metadados do WAV | O RIFF completo tem blocos `fmt `, `LIST` e `data`. O único campo `LIST/INFO` identifica o software (`ISFT`). Nenhum bloco fornece o horário da primeira amostra. |

A checagem executada em Python no Windows calculou os MD5 dos arquivos completos, conferiu as diferenças entre timestamps consecutivos do CSV módulo 24 horas e comparou a primeira época com o `record_start` do JSON. Leu a taxa e o número de amostras do WAV e percorreu os blocos do RIFF até o fim declarado, igual ao tamanho do arquivo. Os três arquivos ficam em `dados-locais/tao2025/` fora do repositório. A publicação dos dados e a versão foram conferidas no catálogo. [ScienceDB V5](https://doi.org/10.57760/sciencedb.19070)

O artigo descreve a sincronização dos equipamentos pela hora de Pequim, usando o timestamp do PSG e a hora de criação do áudio, e define `record_start` como início do PSG. Esses são os métodos relatados pelos autores. **NÃO CONFERIDO**: o instante da amostra zero do WAV exportado e sua correspondência com o PSG. A duração e a diferença entre os dois horários do PSG não determinam essa correspondência. Para retomar, é preciso uma referência verificável que associe a primeira amostra do WAV publicado ao relógio do PSG, como o timestamp original acompanhado da descrição de qualquer recorte aplicado à exportação. [Método de sincronização e descrição dos arquivos](https://www.nature.com/articles/s41597-025-05583-8)

## Protocolo aprovado antes da checagem

- Excluir cada par sem alinhamento verificável e relatar quantos foram excluídos e os motivos. Validar a cobertura e a continuidade das janelas sobrepostas. Preservar o índice e o horário de linhas sem rótulo e omiti-las da avaliação. Testar a virada de dia, a grafia `evnet_start` e a rejeição de um deslocamento deliberado em exemplos sintéticos.
- Reamostrar o áudio para mono PCM16 a 16 kHz. Usar `consumir_nivel_pcm16` em blocos de 20 ms e `medir_epoca_de_audio` sobre os 1.500 níveis de cada janela de 30 s, com os parâmetros congelados do núcleo de `develop`. Avaliar também só as saídas que o app guarda, estado e frequência respiratória. Quando houver avaliação, relatar por classe a fração de épocas válidas em que o núcleo marcou `DETECTADA`, com numerador e denominador.
- Usar as características abaixo no modelo principal. Rodar o mesmo modelo com e sem as duas bandas sensíveis, mantendo épocas e partições iguais.

| Característica por época | O que a torna calculável no aparelho |
| --- | --- |
| Estado e frequência respiratória quando detectada | São saídas do núcleo para os níveis da janela. |
| Média, desvio-padrão, P10, P25, P50, P75, P90 e intervalo interquartil | São estatísticas sobre os 1.500 valores em dBFS da janela. |
| Potência em 0,08–0,60 Hz e 0,60–2 Hz | Integra a potência do espectro do envelope a 50 Hz, após tirar a média e aplicar janela de Hann. |
| Potência em 2–8 Hz e 8–25 Hz **(sensíveis)** | Calculada do mesmo envelope. A primeira banda e parte da segunda se sobrepõem à faixa do envelope da fala. |
| Diferença de frequência assinada e absoluta | Compara apenas duas épocas consecutivas com respiração detectada. Basta manter a estimativa da época anterior. |

As bandas de **2–8 Hz e 8–25 Hz** são sensíveis para este protocolo. Qualquer candidatura delas ao app exige análise de privacidade e alteração da política antes. Os arquivos da base, os níveis de 20 ms, as características por época e os rótulos por pessoa ficam fora do Git. [LGPD do microfone, §4.1](LGPD-MICROFONE.md)

- Usar árvores com gradiente com hiperparâmetros fixados antes da primeira avaliação e cinco partições agrupadas por pessoa. Nos mesmos grupos, medir três referências: classe majoritária do treino, tempo decorrido desde o início da gravação e nível médio da época. Ajustes de treino ficam restritos a cada partição de treino.
- Comparar, somente no estudo, o mesmo modelo com média e desvio-padrão de 40 bandas log-Mel calculadas em janelas de 25 ms com passo de 10 ms. Essa comparação mede a diferença de desempenho entre as representações neste protocolo. [Exemplo primário de estagiamento com Mel](https://pmc.ncbi.nlm.nih.gov/articles/PMC9241996/)
- Em três classes, usar vigília, NREM (N1+N2+N3) e REM. Em quatro classes, usar vigília, leve (N1+N2), profundo (N3) e REM. Relatar κ de Cohen agregado e sua distribuição por pessoa, matriz de confusão, sensibilidade por classe e IC95% com 10.000 reamostragens pareadas de pessoas. Calcular o ganho frente à melhor das três referências em cada réplica.
- A aprovação em três classes exige κ ≥ 0,40, sensibilidade de REM ≥ 50%, ganho de κ ≥ 0,10 sobre a melhor referência e limite inferior do IC95% do ganho acima de zero. Quatro classes têm resultado descritivo.

## Limites da comparação

A coorte tem diagnóstico de apneia e foi gravada em hospital. O áudio de celular veio de um único modelo, OPPO Reno8, no criado-mudo. Esses dados representam uma população e um ambiente diferentes do uso doméstico por pessoas saudáveis. Na bancada do projeto, o criado-mudo reprovou no critério congelado de detecção respiratória do celular. [Artigo da base](https://www.nature.com/articles/s41597-025-05583-8.pdf#page=2) · [Diário da bancada](DIARIO-DE-ENGENHARIA.md)

## Segunda tentativa — PSG-Audio V3

O autor aprovou o uso local da PSG-Audio em 02/12/2026 para a mesma pergunta e
os mesmos critérios. A V2 citada no artigo contém 212 pares no catálogo.
A V3 tem 287 pares distintos nas pastas oficiais `APNEA_EDF` e `APNEA_RML`.
A descrição da página ainda indica 212. A interseção contém **194 pares**
com o mesmo identificador e MD5 de anotação, a partir dos quais foram
selecionadas as pessoas. Os 28 estudos rejeitados na publicação ficam fora
da coorte V2, assim como os pares exclusivos da V3 nesta avaliação.
[ScienceDB e licença CC BY 4.0](https://doi.org/10.11922/sciencedb.00345) ·
[Artigo e coorte](https://pmc.ncbi.nlm.nih.gov/articles/PMC8333307/)

### Seleção e verificação do relógio

Os **194 RMLs** passaram no MD5 oficial. Foram expandidos os intervalos do
`UserStaging` para a grade de 30 s, usando só janelas completas dentro dos
segmentos e com estágio pontuado. **64 pessoas** tinham pelo menos 20 épocas
REM. Antes de baixar o primeiro EDF, foram sorteadas 25 sem reposição, com
`PCG64`, semente `20261202` e os identificadores em ordem lexicográfica.

O `code.rar` conferiu com o MD5 publicado e foi lido estaticamente. O código
de sincronização estima o atraso entre a captação traqueal no gravador
original e o canal `Snore` da PSG. A publicação explica a posterior
inserção dos canais de áudio no EDF, com preenchimento do trecho ausente.
Na checagem piloto, a origem e a duração dos cinco EDFs coincidiram com os
segmentos do RML. Os canais de PSG e de áudio usam os mesmos registros EDF
de 1 s. O canal ambiente do arquivo se chama `Mic` e corresponde ao
`Microphone` de 48 kHz descrito no artigo. O carregador exige um único
canal com um desses dois rótulos e extrai somente seus valores digitais.
[Sincronização e canais do estudo](https://pmc.ncbi.nlm.nih.gov/articles/PMC8333307/#Sec8) ·
[Especificação EDF](https://www.edfplus.info/specs/edf.html)

### Preparação e avaliação reproduzíveis

- [Leitura RML/EDF](../ml/psg_audio.py) e [transferência](../ml/psg_audio_download.py).
  O manifesto vem do ScienceDB. Os EDFs são baixados e verificados pelo
  MD5 oficial um participante por vez. Após respostas HTTP 429 da origem,
  a transferência continuou por [um espelho público da V3 fixado por commit](https://huggingface.co/datasets/Samuelsantos777/psg-audio-v3-unofficial-mirror/tree/cb22565b02c6161be30d791ad72847ec8bd0de5a), com a mesma exigência de MD5.
- [Extração local](../ml/psg_audio_features.py) pelo
  [núcleo congelado](../ml/psg_audio_nucleo.cpp), compilado com GCC 13.5.0 no
  Docker a partir do código de `develop` `29f384b`.
  Uma sequência de pelo menos 20 ms de **zeros digitais consecutivos exatos**
  no fluxo de 48 kHz caracteriza lacuna. Qualquer época que a intercepte é
  excluída. A checagem antecede a reamostragem e não usa nível em dBFS.
  A decimação para 16 kHz tem filtro antialias e mantém a fase da grade,
  usando contexto imediato de épocas contíguas. O núcleo recebe 1.500
  blocos de 20 ms por época. Mel usa 40 bandas triangulares de 0 a 8 kHz
  sobre janelas Hann de 25 ms, passo de 10 ms e FFT de 512 pontos.
- [Execução](../ml/psg_audio_estudo.py) conserva as tabelas de características
  e os contadores por pessoa em `dados-locais/psg-audio/epocas/`, fora do
  Git. A seleção e o manifesto ficam na mesma área local. Os EDFs de cada
  pessoa são removidos após a gravação local da tabela e da conferência
  das contagens. O programa interrompe se outra pessoa ainda tiver
  arquivos brutos em disco.
- [Avaliação](../ml/psg_audio_avaliar.py) usa cinco partições agrupadas por
  pessoa, com a mesma semente. As árvores usam 100 iterações, taxa de
  aprendizado 0,05, até 15 folhas, mínimo de 50 exemplos por folha,
  regularização L2 de 1 e parada antecipada desligada. Os parâmetros
  são os mesmos para todas as representações e referências treináveis.
  As 10.000 réplicas de bootstrap sorteiam pessoas completas e recalculam
  a melhor referência. As épocas são idênticas em todos os modelos.

Para reproduzir, definir `REPO` e `DADOS_PSG_AUDIO` com caminhos absolutos
e instalar as versões de [`ml/requirements.txt`](../ml/requirements.txt).
O diretório de dados deve existir fora do Git. O executável C++ recebe PCM
pela entrada padrão e devolve o envelope e as saídas do núcleo pela saída
padrão, em memória. O comando salva as características localmente e remove
os EDFs consumidos. Em um shell POSIX, a partir da raiz do projeto:

```sh
IMAGEM_GCC=gcc@sha256:20eec427045c47d0aad1bd28c81d435916c327cd992240aa78350f755d04d04a
docker run --rm --network none \
  --mount "type=bind,source=$REPO,target=/repo,readonly" \
  --mount "type=bind,source=$DADOS_PSG_AUDIO,target=/local" \
  "$IMAGEM_GCC" g++ -std=c++17 -O2 -I /repo/firmware/nucleo \
  /repo/ml/psg_audio_nucleo.cpp /repo/firmware/nucleo/audio.cpp \
  /repo/firmware/nucleo/audio_nivel.cpp -o /local/nucleo-exp03
python ml/psg_audio_estudo.py "$DADOS_PSG_AUDIO" --via-espelho \
  --nucleo docker run --rm -i --network none \
  --mount "type=bind,source=$DADOS_PSG_AUDIO,target=/local,readonly" \
  "$IMAGEM_GCC" /local/nucleo-exp03
python ml/psg_audio_avaliar.py "$DADOS_PSG_AUDIO"
```

### Resultados na amostra sorteada

Os 25 participantes completaram a checagem de relógio e a extração. Das
13.864 épocas pontuadas com cobertura no RML, 143 foram excluídas por lacuna
digital e 13.721 entraram em todas as comparações.

A tabela local `lacunas-por-pessoa.csv` guarda as contagens na ordem do sorteio. No Git, as exclusões são apresentadas como distribuição agregada.

| Épocas excluídas por lacuna | Número de pessoas |
| ---: | ---: |
| 0 | 21 |
| 1 | 1 |
| 3 | 1 |
| 5 | 1 |
| 134 | 1 |

#### 3 classes — Vigília, NREM, REM

As predições são de pessoas retidas. Os intervalos são de 95% por bootstrap pareado de pessoas. Os cinco valores individuais de κ são mínimo, primeiro quartil, mediana, terceiro quartil e máximo.

| Modelo | κ (IC95%) | Distribuição de κ por pessoa | κ indefinido (pessoas) | Δκ à melhor referência (IC95%) |
| --- | --- | --- | ---: | --- |
| Maioria do treino | 0,000 [0,000; 0,000] | 0,000 / 0,000 / 0,000 / 0,000 / 0,000 | 0 | — |
| Tempo decorrido | 0,086 [0,064; 0,111] | 0,001 / 0,041 / 0,076 / 0,120 / 0,629 | 0 | — |
| Nível médio | -0,000 [-0,000; 0,000] | -0,002 / 0,000 / 0,000 / 0,000 / 0,000 | 0 | — |
| Estado e frequência | 0,000 [0,000; 0,000] | 0,000 / 0,000 / 0,000 / 0,000 / 0,000 | 0 | -0,086 [-0,111; -0,064] |
| Envelope sem bandas sensíveis | -0,001 [-0,010; 0,009] | -0,029 / -0,007 / 0,000 / 0,012 / 0,052 | 0 | -0,086 [-0,116; -0,061] |
| Envelope com bandas sensíveis | 0,032 [0,017; 0,045] | -0,017 / 0,000 / 0,016 / 0,060 / 0,100 | 0 | -0,054 [-0,085; -0,026] |
| Mel | 0,118 [0,078; 0,160] | -0,032 / 0,068 / 0,109 / 0,173 / 0,334 | 0 | 0,032 [-0,012; 0,077] |

A melhor referência por κ foi **Tempo decorrido**.

| Modelo | Sensibilidade Vigília (IC95%) | Sensibilidade NREM (IC95%) | Sensibilidade REM (IC95%) |
| --- | --- | --- | --- |
| Maioria do treino | 0,0% [0,0%; 0,0%] | 100,0% [100,0%; 100,0%] | 0,0% [0,0%; 0,0%] |
| Tempo decorrido | 11,3% [8,7%; 15,0%] | 99,5% [99,3%; 99,7%] | 0,0% [0,0%; 0,0%] |
| Nível médio | 0,0% [0,0%; 0,0%] | 100,0% [100,0%; 100,0%] | 0,0% [0,0%; 0,0%] |
| Estado e frequência | 0,0% [0,0%; 0,0%] | 100,0% [100,0%; 100,0%] | 0,0% [0,0%; 0,0%] |
| Envelope sem bandas sensíveis | 1,2% [0,3%; 2,4%] | 98,7% [97,6%; 99,5%] | 0,5% [0,0%; 1,3%] |
| Envelope com bandas sensíveis | 5,2% [3,1%; 7,7%] | 98,5% [97,5%; 99,3%] | 0,6% [0,0%; 1,7%] |
| Mel | 20,0% [13,9%; 26,8%] | 96,4% [93,0%; 98,7%] | 0,3% [0,0%; 0,7%] |

Matrizes de confusão na mesma ordem de estágios do título. As linhas representam o estágio da PSG e as colunas, a predição.

| Modelo | Matriz de confusão (contagens) |
| --- | --- |
| Maioria do treino | `[[0,1048,0],[0,11572,0],[0,1101,0]]` |
| Tempo decorrido | `[[118,930,0],[57,11515,0],[0,1101,0]]` |
| Nível médio | `[[0,1048,0],[1,11571,0],[0,1101,0]]` |
| Estado e frequência | `[[0,1048,0],[0,11572,0],[0,1101,0]]` |
| Envelope sem bandas sensíveis | `[[13,1035,0],[75,11417,80],[1,1094,6]]` |
| Envelope com bandas sensíveis | `[[55,992,1],[117,11394,61],[7,1087,7]]` |
| Mel | `[[210,838,0],[403,11150,19],[47,1051,3]]` |

| Classe | Respiração detectada / épocas elegíveis | Fração |
| --- | ---: | ---: |
| Vigília | 0 / 1048 | 0,0% |
| NREM | 1487 / 11572 | 12,8% |
| REM | 66 / 1101 | 6,0% |

O κ de Mel menos o κ do envelope foi **0,118** sem as bandas sensíveis e **0,086** com elas.

#### 4 classes — Vigília, Leve, Profundo, REM

As predições são de pessoas retidas. Os intervalos são de 95% por bootstrap pareado de pessoas. Os cinco valores individuais de κ são mínimo, primeiro quartil, mediana, terceiro quartil e máximo.

| Modelo | κ (IC95%) | Distribuição de κ por pessoa | κ indefinido (pessoas) | Δκ à melhor referência (IC95%) |
| --- | --- | --- | ---: | --- |
| Maioria do treino | 0,000 [0,000; 0,000] | 0,000 / 0,000 / 0,000 / 0,000 / 0,000 | 0 | — |
| Tempo decorrido | 0,071 [0,055; 0,090] | 0,001 / 0,039 / 0,053 / 0,096 / 0,274 | 0 | — |
| Nível médio | -0,000 [-0,000; 0,000] | -0,002 / 0,000 / 0,000 / 0,000 / 0,000 | 0 | — |
| Estado e frequência | 0,000 [-0,019; 0,020] | -0,097 / -0,002 / 0,000 / 0,000 / 0,080 | 0 | -0,071 [-0,100; -0,042] |
| Envelope sem bandas sensíveis | -0,013 [-0,033; 0,004] | -0,126 / -0,008 / 0,000 / 0,009 / 0,081 | 0 | -0,085 [-0,112; -0,059] |
| Envelope com bandas sensíveis | 0,016 [-0,001; 0,032] | -0,067 / 0,000 / 0,012 / 0,039 / 0,074 | 0 | -0,055 [-0,084; -0,029] |
| Mel | 0,100 [0,069; 0,134] | -0,008 / 0,044 / 0,091 / 0,132 / 0,321 | 0 | 0,029 [-0,005; 0,065] |

A melhor referência por κ foi **Tempo decorrido**.

| Modelo | Sensibilidade Vigília (IC95%) | Sensibilidade Leve (IC95%) | Sensibilidade Profundo (IC95%) | Sensibilidade REM (IC95%) |
| --- | --- | --- | --- | --- |
| Maioria do treino | 0,0% [0,0%; 0,0%] | 100,0% [100,0%; 100,0%] | 0,0% [0,0%; 0,0%] | 0,0% [0,0%; 0,0%] |
| Tempo decorrido | 11,3% [8,7%; 15,0%] | 99,5% [99,3%; 99,7%] | 0,0% [0,0%; 0,0%] | 0,0% [0,0%; 0,0%] |
| Nível médio | 0,0% [0,0%; 0,0%] | 100,0% [100,0%; 100,0%] | 0,0% [0,0%; 0,0%] | 0,0% [0,0%; 0,0%] |
| Estado e frequência | 0,0% [0,0%; 0,0%] | 98,0% [95,9%; 99,6%] | 5,6% [0,0%; 13,8%] | 0,0% [0,0%; 0,0%] |
| Envelope sem bandas sensíveis | 1,3% [0,3%; 3,0%] | 96,7% [94,0%; 98,6%] | 0,0% [0,0%; 0,0%] | 0,5% [0,0%; 1,4%] |
| Envelope com bandas sensíveis | 5,1% [2,9%; 7,5%] | 97,2% [95,2%; 98,7%] | 0,0% [0,0%; 0,0%] | 0,8% [0,1%; 1,9%] |
| Mel | 19,9% [13,9%; 26,8%] | 96,5% [93,9%; 98,6%] | 0,0% [0,0%; 0,0%] | 0,3% [0,0%; 0,6%] |

Matrizes de confusão na mesma ordem de estágios do título. As linhas representam o estágio da PSG e as colunas, a predição.

| Modelo | Matriz de confusão (contagens) |
| --- | --- |
| Maioria do treino | `[[0,1048,0,0],[0,11179,0,0],[0,393,0,0],[0,1101,0,0]]` |
| Tempo decorrido | `[[118,930,0,0],[57,11122,0,0],[0,393,0,0],[0,1101,0,0]]` |
| Nível médio | `[[0,1048,0,0],[1,11178,0,0],[0,393,0,0],[0,1101,0,0]]` |
| Estado e frequência | `[[0,1048,0,0],[0,10957,222,0],[0,371,22,0],[0,1089,12,0]]` |
| Envelope sem bandas sensíveis | `[[14,1034,0,0],[79,10809,217,74],[1,387,0,5],[2,1083,10,6]]` |
| Envelope com bandas sensíveis | `[[53,994,0,1],[111,10869,154,45],[1,391,0,1],[4,1080,8,9]]` |
| Mel | `[[209,838,0,1],[385,10789,0,5],[1,392,0,0],[47,1051,0,3]]` |

| Classe | Respiração detectada / épocas elegíveis | Fração |
| --- | ---: | ---: |
| Vigília | 0 / 1048 | 0,0% |
| Leve | 1219 / 11179 | 10,9% |
| Profundo | 268 / 393 | 68,2% |
| REM | 66 / 1101 | 6,0% |

O κ de Mel menos o κ do envelope foi **0,114** sem as bandas sensíveis e **0,084** com elas.

### Conclusão do teste

O envelope sem as bandas sensíveis ficou em **κ = −0,001 e sensibilidade de
REM de 0,5%** em três classes. Com as bandas, ficou em **κ = 0,032 e
sensibilidade de REM de 0,6%**. A referência de tempo chegou a κ = 0,086,
acima dos dois modelos de envelope. Os intervalos do ganho também ficaram
abaixo de zero. Os dois modelos de envelope ficaram aquém dos critérios
congelados. O estado e a frequência respiratória, que são a representação
mais próxima do que o app guarda, renderam κ = 0,000 em três classes.

**O controle positivo com Mel falhou.** Em três classes, Mel obteve κ = 0,118
e sensibilidade de REM de 0,3%. Seu ganho de κ frente à referência de tempo
teve IC95% de −0,012 a 0,077. No treino sem pesos de classe, NREM representava
84% das épocas avaliadas (11.572 de 13.721) e concentrou as predições dos
modelos. O próprio Mel classificou 95% das épocas como NREM. A literatura
demonstrou estagiamento a partir do espectrograma Mel com uma arquitetura
temporal e outras coortes. Aqui, o baixo desempenho do controle impede
distinguir uma limitação da informação de estágio no envelope de uma falta
de sensibilidade do método para detectá-la. A diferença de κ compara as
duas representações sob o método desta rodada. [Hong et al. (2022)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9241996/)

### Exploratória, não muda o veredito

Esta análise foi definida **depois de conhecer os resultados da rodada original**.
As 13.721 épocas, as 25 pessoas, as cinco partições, os atributos, a semente e
os hiperparâmetros são os mesmos. A única intervenção foi
`class_weight="balanced"` nos seis modelos treináveis. Cada ajuste calcula
os pesos a partir das frequências das classes no próprio treino. A referência
constante continua sendo a classe majoritária de cada treino.
O comando de avaliação aceita `--balanceado` para reproduzir esta rodada.
[Documentação do scikit-learn 1.7](https://scikit-learn.org/1.7/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html)

Nas matrizes, as linhas são os estágios da PSG e as colunas são as predições.
A ordem é a mesma das colunas de sensibilidade.

#### 3 classes

| Modelo | κ | Vigília | NREM | REM | Matriz de confusão |
| --- | ---: | ---: | ---: | ---: | --- |
| Maioria do treino | 0,000 | 0,0% | 100,0% | 0,0% | `[[0,1048,0],[0,11572,0],[0,1101,0]]` |
| Tempo decorrido | 0,084 | 53,6% | 38,8% | 57,2% | `[[562,263,223],[3367,4489,3716],[168,303,630]]` |
| Nível médio | −0,009 | 29,3% | 32,6% | 36,9% | `[[307,420,321],[4216,3773,3583],[317,378,406]]` |
| Estado e frequência | 0,022 | 100,0% | 11,0% | 0,3% | `[[1048,0,0],[10085,1277,210],[1035,63,3]]` |
| Envelope sem bandas sensíveis | 0,031 | 41,3% | 45,0% | 28,2% | `[[433,400,215],[3911,5205,2456],[341,449,311]]` |
| Envelope com bandas sensíveis | 0,054 | 43,7% | 51,3% | 26,3% | `[[458,395,195],[3407,5931,2234],[335,476,290]]` |
| Mel | 0,130 | 58,3% | 68,0% | 15,5% | `[[611,373,64],[2443,7865,1264],[259,671,171]]` |

#### 4 classes

| Modelo | κ | Vigília | Leve | Profundo | REM | Matriz de confusão |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Maioria do treino | 0,000 | 0,0% | 100,0% | 0,0% | 0,0% | `[[0,1048,0,0],[0,11179,0,0],[0,393,0,0],[0,1101,0,0]]` |
| Tempo decorrido | 0,061 | 43,9% | 22,2% | 45,3% | 48,5% | `[[460,144,322,122],[2209,2484,3904,2582],[65,113,178,37],[102,190,275,534]]` |
| Nível médio | 0,001 | 25,6% | 17,0% | 39,4% | 29,6% | `[[268,261,248,271],[3623,1900,2928,2728],[93,47,155,98],[289,157,329,326]]` |
| Estado e frequência | 0,023 | 100,0% | 1,9% | 51,4% | 0,5% | `[[1048,0,0,0],[9960,209,856,154],[125,28,202,38],[1035,7,53,6]]` |
| Envelope sem bandas sensíveis | 0,019 | 40,6% | 37,8% | 14,5% | 28,7% | `[[426,371,15,236],[3865,4227,700,2387],[37,234,57,65],[333,372,80,316]]` |
| Envelope com bandas sensíveis | 0,034 | 45,3% | 41,8% | 13,5% | 26,7% | `[[475,369,9,195],[3655,4674,660,2190],[37,249,53,54],[369,371,67,294]]` |
| Mel | 0,104 | 59,6% | 64,0% | 3,6% | 18,3% | `[[625,365,1,57],[2557,7155,135,1332],[6,348,14,25],[262,638,0,201]]` |

Em três classes, a sensibilidade de REM subiu de 0,5% para 28,2% no
envelope sem bandas sensíveis, de 0,6% para 26,3% com as bandas e de 0,3%
para 15,5% em Mel. Em contrapartida, a sensibilidade de NREM caiu nas três
representações. Mel conservou o maior κ, mas o ganho com o balanceamento
foi pequeno (0,118 para 0,130), e a referência de tempo atingiu 57,2% de
sensibilidade de REM com κ = 0,084. Em quatro classes, a sensibilidade
de REM também subiu, mas a de sono profundo ficou em 14,5% e 13,5% nos
envelopes e 3,6% em Mel. O balanceamento mostrou que a sensibilidade
às classes minoritárias dependia do treino original. O desempenho agregado
continuou baixo e a resposta ao balanceamento, sozinha, é insuficiente
para estabelecer quanto da separação vem do conteúdo acústico. O veredito
pré-especificado permanece **reprovado**.

### Limites de transferência

A validação se restringe a registros de hospital em Atenas, feitos com um
microfone de medição Behringer ECM8000 a cerca de um metro acima da cabeça.
O artigo descreve a parte diagnóstica sem CPAP e relata 88,7% de apneia grave
na coorte original. O REM é escasso na base e o recorte de pelo menos 20
épocas favorece quem teve mais REM. O teste mede informação acústica sobre
estágios nessas condições. O desempenho do app com um celular no quarto
de uma pessoa saudável permanece sem aferição. [População e aquisição](https://pmc.ncbi.nlm.nih.gov/articles/PMC8333307/#Sec3)

## Terceira etapa: frequência respiratória de referência na BOAS v1.1.3

O autor aprovou em 02/12/2026 o uso local da BOAS para esta etapa, nos
mesmos termos de Tao e PSG-Audio. Os dados são públicos e sem identificação
direta. Os EDFs brutos ficam fora do Git e são apagados após o uso. Só
agregados entram no repositório. O `LGPD-03` segue 🔴 para os demais usos.
[BOAS v1.1.3, licença CC0](https://doi.org/10.18112/openneuro.ds005555.v1.1.3)

### Por que trocar o Challenge 2018 pela BOAS

A PhysioNet oferece o Challenge 2018 sob ODC Attribution 1.0, com 994 PSGs
de treino e estágios AASM de 30 s em `.arousal` (WFDB). Os canais
`CHEST`, `ABD` e `AIRFLOW` são de 200 Hz no cabeçalho de exemplo.
A tabela oficial descreve `CHEST` e `ABD` como eletromiografia e
`AIRFLOW` como fluxo. O artigo descreve os dois primeiros como sinais
respiratórios do tórax e abdome e não identifica o transdutor. A origem
em cintas ficou **NÃO CONFERIDA**, motivo para interromper a checagem do
Challenge antes de baixar os sinais. A fonte oficial registra idade
média de 55 ± 14,3 anos e IAH médio de 19 ± 14,6 eventos/h no treino, no
laboratório do Massachusetts General Hospital. O catálogo informa 266,6 GB
no total. A listagem dos 994 arquivos de sinal de treino soma 143,47 GB,
com mediana de 145 MB por gravação. [PhysioNet e licença](https://physionet.org/content/challenge-2018/1.0.0/)
· [Tabela oficial de sinais](https://moody-challenge.physionet.org/2018/data/#signals)
· [Artigo e população](https://pmc.ncbi.nlm.nih.gov/articles/PMC8596964/)
· [Cabeçalho oficial](https://physionet.org/files/challenge-2018/1.0.0/training/tr03-0005/tr03-0005.hea)

Na BOAS, a documentação dos autores identifica explicitamente a cinta
torácica `PSG_THOR` e a abdominal `PSG_ABD`. A população de recrutamento
é geral, com exclusão de condições graves que afetassem a viabilidade ou
a segurança da coleta. Isso aproxima o recorte da população de interesse
do TCC em relação às coortes clínicas de Tao e PSG-Audio. Na tabela de
participantes, 99 dos 100 indivíduos têm idade informada, média de
37,98 anos (DP 16,91), faixa de 18 a 82 anos, contando uma idade por
`pid`. O metadado institucional da PSG identifica Bitbrain Technologies,
em Zaragoza, Espanha. A prevalência de apneia na BOAS fica **NÃO CONFERIDA**
porque o cadastro público não informa IAH ou diagnóstico. O contexto da
coleta difere do uso doméstico do app. [Descrição e população da BOAS](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)
· [Metadado institucional da PSG](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/sub-1/eeg/sub-1_task-Sleep_acq-psg_eeg.json)
· [Cadastro publicado](https://github.com/OpenNeuroDatasets/ds005555/blob/1.1.3/participants.tsv)

### Seleção, relógio e método fixado

- Das 128 noites de 100 pessoas, 66 noites ficaram fora por ausência
  de `PSG_THOR`, uma por ter menos de 20 épocas completas de REM e 22 por
  serem noites adicionais de pessoas elegíveis. Entraram **todas as 39
  pessoas elegíveis**, uma noite por `pid`, escolhida pelo menor número
  do identificador entre as noites elegíveis. Das 61 pessoas fora, 60
  não tinham cinta disponível e uma não atingiu o mínimo de REM nas
  noites com cinta. A seleção foi feita por metadados e `stage_hum`,
  antes de abrir sinais.
- Na primeira noite elegível, o primeiro evento humano começou no
  segundo 0, na primeira amostra (índice BIDS 1) da PSG. As 915 épocas
  contíguas de `stage_hum` ocuparam 27.450 s dos 27.459 s do EDF e
  corresponderam às 915 janelas completas disponíveis. A cauda tinha 9 s.
  O leitor verificou a taxa de 256 Hz, a correspondência dos inícios e
  fins em amostras e a duração em todas as noites. Padronizou as classes
  humanas 0 a 4 e manteve o código 8 como sem estágio. O código 8 nunca
  é promovido a uma classe de sono. [Eventos BOAS e códigos](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)
  · [Origem temporal no BIDS](https://bids-specification.readthedocs.io/en/stable/modality-agnostic-files/events.html)
- O conjunto **b** usa apenas o tempo decorrido desde o início do
  registro. **R** acrescenta o estado de detecção, rpm e diferenças
  assinada e absoluta em relação à época anterior contígua com rpm.
  **R+** acrescenta os CVs dos intervalos e das proeminências dos picos
  e potência relativa nas bandas 0,08 a 0,15 Hz, 0,15 a 0,40 Hz e 0,40
  a 0,80 Hz. Só a cinta torácica entra nas medidas, para evitar o
  cancelamento de sinais em oposição de fase ao somar as duas cintas.
- O detector usa Butterworth de ordem 2, passa-banda de 0,08 a 0,80 Hz,
  fase zero e extensão refletida de 10 s dentro de cada época. Os picos
  têm separação mínima de 1,5 s e proeminência mínima de 25% de P95−P5.
  A partir de três intervalos, estima-se rpm por 60 dividido pela
  mediana dos intervalos, arredondado a um decimal. R declara detecção
  entre 9 e 24 rpm, inclusive. Épocas rotuladas com sinal plano,
  lacunas ou sem estimativa pela regra continuam nos três conjuntos.
  A falta de rpm é representada por valor ausente e estado não detectado.
  O espectro de R+ usa periodograma com janela Hann.
- Os três conjuntos usam as mesmas cinco partições por pessoa e o
  mesmo classificador de árvores com pesos balanceados calculados no
  treino. São 100 iterações, taxa 0,05, até 15 folhas, mínimo de 50
  exemplos por folha, L2 de 1 e parada antecipada desligada. O bootstrap
  usa **10.000 réplicas pareadas**, semente **20261203**, com as mesmas
  pessoas nos três conjuntos a cada réplica. Em três classes, cada
  comparação passa se κ ≥ 0,40, sensibilidade de REM ≥ 50%,
  Δκ sobre b ≥ 0,10 e limite inferior do IC95% do ganho > 0.
  A tarefa de quatro classes é descritiva.

O trabalho de Zhuang et al. obteve κ entre 0,67 e 0,73 em quatro classes
com sinais de cinta e um modelo temporal. Esses resultados orientam a
interpretação de R+, sem servir de meta para o classificador simples.
Se R+ também ficar aquém de b, será inconclusivo se o método simples teve
sensibilidade suficiente para extrair a informação respiratória. Se
só R+ passar, o conjunto próximo do que o app guarda fica aquém do
critério e o ganho de R+ sugere que um detector mais informativo seria
necessário. Se R passar, o passo seguinte é medir o erro da estimativa
acústica contra a cinta. [Zhuang et al., Tabela 2](https://doi.org/10.1038/s41467-025-64340-y)

Com o ambiente pinado de `ml`, executar
`python ml/boas_extrair.py <pasta-local>`. A opção `--piloto` limita a
extração à primeira noite elegível. O programa baixa um EDF de cada vez,
confere o SHA-256 do ponteiro git-annex da versão e apaga o bruto após
extrair as características. As tabelas ficam em `dados-locais/boas/` fora
do Git. Em seguida, `python ml/boas_avaliar.py <pasta-local>` emite os
agregados para o relatório.

### Resultados da BOAS

A avaliação reuniu 36.541 épocas com estágio humano nas 39 noites. As 64
épocas marcadas como sem estágio ficaram fora da pontuação. Todas as
épocas rotuladas permaneceram na avaliação, inclusive as 10.151 sem
frequência estimável pela regra de R.

| Classes | Conjunto | κ (IC95%) | Δκ sobre b (IC95% pareado) | Vigília | NREM ou leve | Profundo | REM |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| 3 | b | 0,1538 (0,1235 a 0,1854) | | 51,7% | 35,1% | | 63,9% |
| 3 | R | 0,2096 (0,1764 a 0,2467) | +0,0558 (0,0275 a 0,0869) | 55,6% | 47,5% | | 56,0% |
| 3 | R+ | 0,2521 (0,2102 a 0,2988) | +0,0983 (0,0533 a 0,1466) | 64,8% | 50,8% | | 53,7% |
| 4 | b | 0,1148 (0,0938 a 0,1357) | | 41,8% | 14,0% | 61,4% | 51,1% |
| 4 | R | 0,1658 (0,1380 a 0,1955) | +0,0510 (0,0265 a 0,0785) | 49,1% | 29,9% | 50,2% | 51,3% |
| 4 | R+ | 0,1940 (0,1599 a 0,2307) | +0,0792 (0,0416 a 0,1198) | 61,9% | 32,8% | 41,0% | 51,5% |

O ganho individual de κ em três classes (mínimo, mediana, máximo) foi
−0,1107, +0,0658 e +0,2694 em R, e −0,1159, +0,1138 e +0,4249 em R+.
Em quatro classes foi −0,0994, +0,0329 e +0,2568 em R, e −0,1000,
+0,0777 e +0,3546 em R+. Cada distribuição inclui as 39 pessoas.

| Classe humana | Épocas sem rpm / total | Fração sem rpm |
| --- | ---: | ---: |
| Vigília | 1.646 / 6.183 | 26,6% |
| NREM | 6.972 / 24.935 | 28,0% |
| Leve (N1 + N2) | 6.157 / 22.932 | 26,8% |
| Profundo (N3) | 815 / 2.003 | 40,7% |
| REM | 1.533 / 5.423 | 28,3% |
| Todas | 10.151 / 36.541 | 27,8% |

Nas matrizes, as linhas são o estágio humano e as colunas, o estágio
predito. Cada célula conta épocas avaliadas fora da dobra de treino.

**Três classes** (vigília, NREM, REM)

| Conjunto | Vigília | NREM | REM |
| --- | --- | --- | --- |
| b | 3199, 951, 2033 | 4206, 8759, 11970 | 434, 1524, 3465 |
| R | 3435, 1191, 1557 | 3795, 11852, 9288 | 614, 1770, 3039 |
| R+ | 4007, 1033, 1143 | 4138, 12660, 8137 | 744, 1766, 2913 |

**Quatro classes** (vigília, leve, profundo, REM)

| Conjunto | Vigília | Leve | Profundo | REM |
| --- | --- | --- | --- | --- |
| b | 2583, 315, 1602, 1683 | 2131, 3212, 9218, 8371 | 219, 225, 1230, 329 | 352, 597, 1702, 2772 |
| R | 3035, 756, 927, 1465 | 2602, 6853, 5911, 7566 | 201, 456, 1006, 340 | 536, 1126, 977, 2784 |
| R+ | 3827, 745, 562, 1049 | 3322, 7520, 5140, 6950 | 215, 661, 821, 306 | 692, 1206, 732, 2793 |

### Veredito e limites da BOAS

**R e R+ ficaram abaixo do critério congelado em três classes.** Ambos
superaram b em κ, com limite inferior do ganho acima de zero, e
atingiram 50% de sensibilidade de REM. Ambos ficaram abaixo de κ = 0,40
e de Δκ = 0,10. Para R+, o ganho foi 0,0983 antes do arredondamento para
duas casas. A sensibilidade de REM caiu em relação a b para os dois
conjuntos, embora a de vigília e NREM tenha subido.

A frequência da cinta e seus derivados acrescentaram informação ao
tempo decorrido nesta amostra, mas o ganho de R foi insuficiente para
aprovar o estagiamento com o conjunto próximo do app. R+ teve um ganho
maior, ainda insuficiente para aprovação. A análise sustenta manter o
estagiamento fora do app e como trabalho futuro. A diferença entre a
frequência acústica e a frequência de cinta continua sem medição pareada.

A cinta dá uma referência instrumental melhor que o microfone para o
esforço respiratório. O resultado é um teto operacional para esta
representação e este método, sujeito à falha da extração de rpm,
especialmente em sono profundo. O recorte é de adultos da população
geral com PSG em ambiente de coleta instrumentada e seleciona noites com
ao menos 20 épocas completas de REM, o que limita a generalização. A
prevalência de apneia ficou **NÃO CONFERIDA**. O desempenho do app no
quarto de uma pessoa saudável permanece sem medição de estágios.
