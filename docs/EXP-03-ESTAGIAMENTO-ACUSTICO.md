# EXP-03 — Viabilidade do estagiamento do sono pelo envelope acústico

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
