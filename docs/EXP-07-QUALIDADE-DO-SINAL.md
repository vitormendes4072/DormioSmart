# EXP-07 | Regra de qualidade da cinta na CAP

Pré-registro de 04/12/2026. Item L3. Este documento fixa o protocolo
antes de acessar sinais ou anotações por época da CAP. A execução
começa somente depois do merge desta PR e do ok explícito do autor.
O protocolo fica congelado na PR de execução.

## Pergunta e regra congelada

Uma regra simples, fixada a partir da BOAS, separa numa coorte
independente as noites de maior e menor concordância do ResSleepNet
com a PSG?

- Em cada noite, contar as épocas pontuadas em que o detector torácico
  congelado do EXP-03 retorna `detectada=False`. Dividir pelo total de
  épocas pontuadas. Épocas planas ou inválidas segundo o próprio detector
  contam como falhas, desde que a referência da época seja válida.
- O limiar é **25%**. Na BOAS, o P75 da fração sem frequência do grupo de
  κ mais alto foi 6,7% e o P25 do grupo de κ mais baixo foi 44,3%. O ponto
  médio dos valores publicados é 25,5%. A regra fixada pelo autor é
  25%, o múltiplo de cinco pontos percentuais mais próximo. O achado na BOAS foi pós-hoc. A CAP fica reservada ao teste.
- Aceitar a noite quando a fração for **≤ 25%**. Usar a fração exata, sem
  arredondar antes de comparar. Acima do limiar, a conduta proposta é
  **sem estimativa nesta noite**. Calcular a predição das rejeitadas
  exclusivamente offline para avaliar a separação em H2.
- A amplitude em µV fica fora da regra porque depende do transdutor, do
  ganho e da escala elétrica. Usar a cinta torácica para a regra em todas
  as noites, inclusive quando a entrada de inferência for a soma.

[Comparação na BOAS](ESTAGIAMENTO-ALTERNATIVAS.md#comparação-exploratória-dos-grupos-de-κ) · [Detector congelado](../ml/boas_respiracao.py) · [Critério original](ESTAGIAMENTO-CAMINHOS.md#resultados-na-boas)

## Independência e população

A versão é a **CAP Sleep Database v1.0.0**, de Parma, com 108
registros, dos quais 16 são controles e 92 pertencem a grupos com
distúrbios do sono. Narcolepsia e transtorno comportamental do sono REM
integram a base e podem alterar o REM. Espera-se uma transferência mais
difícil que na BOAS, recrutada na população geral. Trata-se de uma
expectativa de domínio, a ser testada. Incluir todos os elegíveis na
análise principal. Repetir os resumos para os controles separadamente,
em caráter descritivo. [CAP v1.0.0](https://physionet.org/content/capslpdb/1.0.0/) · [Recrutamento da BOAS](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)

A conduta de abstenção é uma hipótese para o produto. Nesta avaliação,
a máscara de épocas pontuadas vem da PSG. A implantação precisará
validar sua própria regra de cobertura sem acesso a essa referência.

O artigo do ResSleepNet lista SHHS, MESA, MrOS, SOF e ClinSuZhou na
coorte interna de desenvolvimento e teste. Os testes externos publicados
usaram ClinHuaiAn e ClinRadar. O ajuste para radar usou as partições da
própria ClinRadar. A CAP está ausente das bases de treino, ajuste e
avaliação declaradas na Tabela 1, em Métodos e em Disponibilidade de
dados. Se surgir evidência de uso da CAP com o checkpoint congelado,
a execução para antes da pontuação. [Artigo, Tabela 1 e Métodos](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/) · [Disponibilidade de dados e código](https://www.nature.com/articles/s41467-025-64340-y.pdf#page=15)

## Elegibilidade, rótulos e relógio

O catálogo apresenta 108 arquivos EDF emparelhados com relatório REMlogic
TXT. A leitura dos 108 cabeçalhos públicos identificou **34 candidatos** com
esforço torácico. Destes, 30 têm também esforço abdominal e quatro têm
só tórax. Três dos 34 são controles. Os outros 74 registros ficam fora
pela ausência de canal torácico identificável no cabeçalho. As taxas
torácicas foram 64 Hz em 31 candidatos, 10 Hz em dois e 16 Hz em um.
Oito candidatos têm mais de 1.200 épocas completas no EDF, antes de
conferir sua pontuação. Foram consultados somente intervalos de
cabeçalho em memória. Nenhum arquivo, amostra de sinal ou anotação
da CAP foi baixado. A listagem e os cabeçalhos informam canais e
duração da aquisição. O número definitivo exige conferir a extensão do
hipnograma e contar REM. Isso fica para a triagem após o ok, antes de
baixar sinais. Nenhuma contagem de REM por noite foi usada nesta PR.

1. Exigir um canal de esforço respiratório torácico identificado de modo
   inequívoco no cabeçalho. Normalizar maiúsculas, espaços e separadores,
   e aceitar apenas nomes que designem explicitamente esforço torácico,
   como `Thorax`, `Thoracic`, `Torace` ou `Toracico`. Identificar
   esforço abdominal pelo mesmo princípio, com `Abdomen`, `Abdominal`
   ou `Addome`, incluindo as abreviaturas `Abdo` e `Abd` e a grafia
   `Adddome` do catálogo de cabeçalhos. Fluxo, termistor, ECG e nomes ambíguos ficam fora desse
   mapeamento. Documentar o canal ausente ou ambíguo no funil agregado.
2. Exigir hipnograma de noite inteira e pelo menos 20 épocas de REM,
   como na BOAS. A fonte fixa é o relatório REMlogic TXT indicado no
   catálogo. Contar REM somente após validar o relógio. Informar o número
   de registros em cada etapa, com motivo das exclusões e composição
   por tipo de entrada. **Menos de 20 elegíveis encerra o teste.**
3. Conferir data e hora de início do EDF, número e duração de registros,
   extensão do arquivo e continuidade da grade. Usar horários de eventos
   de macroestrutura no relatório, resolvendo mudança de dia pela
   continuidade do relógio. Conferir a grade antes de interpretar o valor
   dos estágios. Cada início de época deve cair a **≤ 1 s** de um ponto
   da grade de 30 s ancorada no início do EDF. Se o relatório declarar
   início da aquisição, ele deve concordar com o EDF a **≤ 1 s**. Exigir
   que o primeiro início e o último fim do bloco de macroestrutura fiquem
   a **≤ 30 s** das respectivas bordas do EDF e que sua extensão difira
   da duração do EDF em **≤ 30 s**. Se houver bordas explícitas do
   hipnograma, usá-las e preservar as épocas sem rótulo. A identificação
   explícita de um hipnograma parcial conta como inelegibilidade. Cada
   evento de macroestrutura deve
   representar uma época de 30 s. Lacunas internas são épocas sem rótulo.
   Duplicatas, inversões de relógio, deslocamento ambíguo ou discordância
   acima dessas tolerâncias impedem confirmar o alinhamento. Nessas
   condições, parar e relatar antes da inferência. A tolerância acomoda
   a resolução dos horários e uma borda de época, sem realinhar por
   rótulos ou predições.
4. R&K em três classes. `W` vira vigília, `S1` a `S4` viram NREM e
   `R` ou `REM` vira REM. Em quatro classes, `S1` e `S2` viram leve
   e `S3` e `S4` viram profundo. `MT` e épocas sem rótulo preservam
   suas posições e ficam fora das métricas e do denominador da regra.
   Eventos CAP e de posição ficam fora da grade de rótulos. Rótulo
   desconhecido requer investigação da leitura, sem recodificação
   orientada por resultado.

[Catálogo e formato REMlogic](https://physionet.org/content/capslpdb/1.0.0/#annotations)

## Preparação e inferência congeladas

O grupo principal contém todos os elegíveis. Para cada noite, usar
a soma torácica e abdominal quando ambas estiverem disponíveis e o
tórax quando for a única cinta. Informar a composição e descrever à
parte o subconjunto com duas cintas. A análise secundária usa só tórax
nos mesmos elegíveis e nas mesmas épocas. Os grupos de qualidade são
idênticos nas duas análises. [Fase 1 do EXP-04](ESTAGIAMENTO-CAMINHOS.md)

Converter escalas físicas declaradas para uma unidade comum e levar
cada canal contínuo à grade original de 256 Hz pelo mesmo início
confirmado. Usar reamostragem polifásica com razão racional 256/taxa
do cabeçalho, janela Kaiser β=5 e preenchimento constante zero nas
bordas, na versão fixada de SciPy do projeto. Preservar a taxa original
quando já for 256 Hz. Conferir a duração e usar exatamente 7.680
amostras por época completa. Sem inversão de polaridade, mudança de
ganhos ou ajuste por desempenho. O detector recebe cada época
torácica nessa grade e roda sem alterações.

Para inferência, chamar a preparação da fase 1 após a conversão
e a soma, sem modificar filtro, reamostragem final para 1.024 amostras
por 30 s (34,13 Hz), preenchimento à direita, limitação a três desvios
ou normalização. Usar a janela fixa de até 1.200 épocas desde o início
para a inferência. A elegibilidade, os 20 REM e a regra de 25% usam a
noite inteira. Quando houver cauda pontuada além de dez horas, medir
κ e sensibilidade somente nas épocas cobertas pela janela, conservando
a noite nos grupos. Relatar o número de noites, épocas e REM da cauda,
por grupo, e a cobertura em épocas. Não inferir estágios fora da janela
ou dividir a noite em segmentos. Não substituir canal presente por
outro em razão do resultado. Falha de aquisição, de
escala física, de grade ou de inferência que impeça pontuar um elegível
encerra a análise confirmatória com o motivo agregado.

Usar os pesos e o executor isolado da fase 1, com conferência do
checkpoint. Sem treino, calibração ou ajuste. Em três classes, somar
probabilidades de leve e profundo antes do argmax. Aplicar a regra
de 25% antes de abrir o desempenho das predições. [Preparação](../ml/ressleepnet_boas.py) · [Inferência](../ml/ressleepnet_inferencia.py)

## Hipóteses e reporte

- **H1.** Nas noites aceitas, κ de Cohen agregado em três classes
  **≥ 0,40** e sensibilidade de REM **≥ 50%**, ambos necessários.
- **H2.** A diferença de κ agregado em três classes, aceitas menos
  rejeitadas, deve ter limite inferior do IC95% superior a zero.
  Fazer **10.000 réplicas**, semente **`20261203`**, de bootstrap por
  pessoa, sorteando pessoas com reposição e levando todas as suas
  noites da coorte. Os grupos de qualidade ficam fixos. Recalcular os
  dois κ das matrizes agregadas em cada réplica e usar P2,5 e P97,5
  das diferenças definidas. Relatar réplicas indefinidas. Conferir
  a correspondência de pessoas antes do bootstrap. Agrupar noites
  repetidas quando houver uma chave comum. Se a correspondência
  não for verificável, H2 fica descritiva. Com **menos de cinco noites
  rejeitadas**, H2 também fica descritiva. Grupo vazio ou κ indefinido
  impede concluir H1 ou H2 quando depender da respectiva estimativa.
- **Sempre relatar.** Sem aplicar rejeição, κ de todas as noites. Para
  aceitas, rejeitadas e todas, informar número de pessoas, noites e
  épocas, κ, matriz, sensibilidade REM, distribuição de κ por pessoa
  e a fração de épocas sem frequência. Informar cobertura como noites
  aceitas divididas por todas as elegíveis. Quatro classes ficam
  descritivas. Resultados com tórax sozinho e nos controles ficam
  descritivos. Não alterar regra, seleção ou critério com base nesses
  recortes. A figura agregada mostra os três κ e a cobertura.

[Critérios originais](ESTAGIAMENTO-CAMINHOS.md#resultados-na-boas) · [Réplicas e semente do EXP-05](EXP-05-ESTAGIAMENTO-CABECA.md)

| Desfecho | O que sustenta | Alcance |
| --- | --- | --- |
| H1 e H2 passam | A regra fixada antes do teste separou noites com maior concordância na CAP e o grupo aceito cumpriu o critério original. | Vale para as cintas e a configuração estudadas. O travesseiro e o celular exigem validação própria. |
| H2 passa e H1 falha | A regra separou, com desempenho insuficiente nas noites aceitas para o critério original. | Evidência de separação, sem aprovação de estagiamento nesta população. |
| H2 falha | A análise deixou sem confirmação a separação por falta de frequência na CAP. O achado da BOAS segue como hipótese. | O resultado cobre esta medida e este limiar. |
| Parada ou H2 descritiva | Relatar o alcance efetivo do funil, do relógio ou das estimativas. | A pergunta confirmatória fica em aberto. |

## Dados, licença e entrega

O autor aprovou o uso público, local e acadêmico da CAP para este item
sob o mesmo regime da BOAS. Após seu ok, guardar os brutos somente
em `dados-locais/`, fora do Git, e apagá-los após uso. Versionar apenas
código, documentação e agregados. Nenhum sinal, rótulo por época ou
hipnograma individual entra no repositório. O LGPD-03 permanece 🔴 para
os demais usos. A permissão dos autores do ResSleepNet solicitada em
02/12 segue pendente. Em caso de negativa, retirar o resultado do TCC.
[Licença e identificação da CAP](https://physionet.org/content/capslpdb/1.0.0/#license)

A PR 2, após autorização, acrescenta neste documento somente o
resultado e o alcance do desfecho. Incluir script local em `ml/`
no ambiente isolado da fase 1, fora do CI, com testes de rótulos,
relógio e regra, figura agregada, diário e backlog.

## Execução | Parada no funil de relógio

A triagem rodou após a integração da PR #366 e a autorização do autor.
Foram consultados o catálogo, os 108 cabeçalhos EDF e os 34 relatórios
REMlogic dos candidatos, em memória. A grade e a extensão foram
conferidas pelos horários antes de interpretar os valores dos estágios.
As anotações de macroestrutura foram as fronteiras disponíveis
nos relatórios. O campo de data foi conferido com o EDF. [CAP v1.0.0](https://physionet.org/content/capslpdb/1.0.0/)

| Etapa | Registros |
| --- | ---: |
| Pares EDF e TXT no catálogo | 108 |
| Sem canal torácico inequívoco | 74 |
| Candidatos com tórax | 34 |
| Com duas cintas entre os candidatos | 30 |
| Alinhamento confirmado nas tolerâncias do pré-registro | 8 |
| Alinhamento inconclusivo | 26 |
| Abaixo de 20 épocas REM entre os oito alinhados | 0 |
| Com relógio e mínimo de REM confirmados | 8 |

Entre os oito confirmados, sete tinham as duas cintas, um tinha só
tórax e um registro era de controle.

Os motivos de alinhamento inconclusivo se sobrepõem. Houve 24
divergências na extensão da macroestrutura, 18 na borda inicial, 15 na
borda final, sete com época fora da extensão completa do EDF e uma na
grade de 30 s. Os maiores desvios absolutos de borda inicial, borda
final e extensão foram, respectivamente, 19.200 s, 13.950 s e 33.150 s.
As tolerâncias permaneceram em 1 s para a grade e 30 s para bordas e
extensão. O REM dos 26 inconclusivos ficou sem contagem.

| Taxa torácica de origem | Candidatos | Relógio e REM confirmados | Alinhamento inconclusivo |
| --- | ---: | ---: | ---: |
| 10 Hz | 2 | 1 | 1 |
| 16 Hz | 1 | 0 | 1 |
| 64 Hz | 31 | 7 | 24 |

**Parada aplicada.** O alinhamento inconclusivo acionou a parada
prevista. As oito noites confirmadas também ficaram abaixo do piso de
20. Não houve download de sinais, aplicação da regra de 25%, leitura de
predições ou inferência. Cobertura, H1, H2 e κ de todas as noites
ficaram sem estimativa. As noites de 10 e 16 Hz só tiveram a triagem
descrita na tabela, sem tratamento especial. A figura de κ não foi
gerada porque o funil parou antes das métricas.

**Conclusão para a banca.** A CAP forneceu oito registros com relógio e
mínimo de REM confirmados pelas regras fixadas de antemão. Esse resultado
sustenta a parada do teste conforme o protocolo. A capacidade da regra
de qualidade de separar as noites continua como hipótese da BOAS. A
parada por alinhamento e tamanho de coorte deixa H1 e H2 sem teste.

O [script de triagem](../ml/exp07_cap.py) usa apenas a biblioteca padrão
do Python. Rodou no Windows e guardou somente
`dados-locais/exp-07/funil-agregado.json`. A escrita dos relatórios
individuais foi dispensada. Os relatórios e cabeçalhos em memória foram
descartados ao fim do processo. Os [testes](../ml/exp07_cap_teste.py)
rodaram no contêiner da fase 1 com a rede desligada.

## Emenda 1: PSG-Audio

Emenda aprovada pelo autor em 04/12/2026, depois da parada da CAP.
Oito noites cumpriram o relógio e o mínimo de REM, abaixo do piso de
20. Os desvios chegaram a 19.200 s na borda inicial e 33.150 s na
extensão. O protocolo e o resultado da CAP ficam registrados acima.
A troca para a PSG-Audio decorre da impossibilidade de confirmar o
relógio na CAP. Desde o pré-registro, nenhum sinal foi baixado e
nenhuma predição ou medida de desempenho foi aberta para o EXP-07.

### Regra e critérios congelados

- Em cada noite, dividir as épocas pontuadas sem frequência estimável
  pelo total de épocas pontuadas. Usar o detector torácico congelado
  do EXP-03 em todas as noites. Aceitar a fração exata **≤ 25%**.
  Acima disso, a conduta é **sem estimativa nesta noite**. Na BOAS, o
  P75 do grupo de κ mais alto foi 6,7% e o P25 do grupo de κ mais baixo
  foi 44,3%. O ponto médio foi 25,5%, arredondado para 25% conforme
  a regra original. A amplitude em µV fica fora. A avaliação offline
  calcula predições também para as rejeitadas.
- Usar os pesos congelados e a preparação da fase 1 descrita acima,
  incluindo a grade de 256 Hz por cinta, a conversão para escala comum,
  a saída de 1.024 amostras por época de 30 s (34,13 Hz), a limitação,
  a normalização e a janela fixa de até 1.200 épocas a partir do início.
  Preservar lacunas e a posição das épocas sem rótulo. Elegibilidade e
  regra de qualidade usam a noite inteira. As métricas usam as épocas
  pontuadas cobertas pela janela. Relatar por grupo a cobertura em
  épocas e o número de noites, épocas pontuadas e épocas REM na cauda.
- **H1** exige κ agregado de três classes **≥ 0,40** e sensibilidade
  de REM **≥ 50%** nas aceitas. **H2** exige que o limite inferior do
  IC95% da diferença de κ agregado de três classes entre aceitas e
  rejeitadas seja **> 0**. Usar o bootstrap por pessoa com 10.000
  réplicas e semente `20261203`, conforme o pré-registro. Com menos
  de cinco noites rejeitadas ou identidade das pessoas não verificável,
  H2 fica descritiva. Relatar réplicas indefinidas.
- Sempre relatar κ de todas as noites sem a regra, cobertura como
  aceitas sobre elegíveis e sensibilidade de REM por grupo. A análise
  principal inclui todos os elegíveis e repete os demais agregados
  previstos acima. Usar as mesmas noites e épocas na análise
  secundária. Registrar no diário o funil completo e os resultados da
  regra de 25% nas elegíveis **antes de qualquer predição ou métrica**.

### Cinco portões

1. **Contaminação.** Métodos, Tabela 1 e Disponibilidade de dados do
   artigo do ResSleepNet identificam SHHS, MESA, MrOS, SOF e ClinSuZhou
   no desenvolvimento e teste interno, e ClinHuaiAn e ClinRadar nos
   testes externos. O ajuste para radar usou partições da ClinRadar.
   A PSG-Audio foi coletada na unidade do sono do Hospital Geral
   Sismanoglio-Amalia Fleming, em Atenas. A coorte e o hospital estão
   ausentes do treino, ajuste e avaliação descritos. O README e o
   código Python do repositório, no commit `9fcfda7`, apresentam
   a demonstração sem indicar uso da coorte ou do hospital. A
   independência é sustentada pelas coortes publicadas e pelo código
   conferido. Evidência contrária ou insuficiente interrompe o teste.
   [ResSleepNet, Métodos e Tabela 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/) · [Disponibilidade de dados](https://www.nature.com/articles/s41467-025-64340-y.pdf#page=15) · [Repositório do modelo](https://github.com/zhuangzx1127/ResSleepNet/tree/9fcfda7d7d71efbb1c71486c4a3827e69473a703) · [PSG-Audio, origem da coleta](https://www.nature.com/articles/s41597-021-00977-w.pdf#page=2)
2. **Cintas.** A Tabela 1 do artigo confirma `Effort THO` (tórax) e
   `Effort ABD` (abdômen), ambos a **100 Hz**. A tabela expressa os
   limites físicos de −100 a 100 em unidades arbitrárias (a.u.). A
   dimensão física gravada no EDF, os rótulos e as taxas por segmento
   serão conferidos diretamente nos cabeçalhos na PR 2. A cinta
   torácica inequívoca é obrigatória. Canal de esforço ambíguo exclui
   a noite. Quando as duas cintas estão presentes, usar a soma de seus
   sinais na escala comum para a análise principal. Quando só há
   tórax, usá-lo na principal. A análise secundária usa só tórax.
   O detector da regra usa tórax em ambas.
   [PSG-Audio, Tabela 1](https://www.nature.com/articles/s41597-021-00977-w.pdf#page=3)
3. **Relógio.** O EXP-03 comparou origem e duração em cinco EDFs piloto.
   Na PR 2, cruzar todos os segmentos de cada candidato com `Acquisition`
   do RML no relógio original, em ordem, usando a origem `RecordingStart`
   e a grade de 30 s do `UserStaging`. Exigir desvio absoluto de início
   **≤ 1 s** para cada par de segmentos. A duração declarada do EDF
   deve coincidir com a duração do segmento RML, como no EXP-03.
   Cada época pontuada deve estar inteira dentro da cobertura
   contínua dos EDFs. Unir segmentos adjacentes como no EXP-03 e
   preservar lacunas reais. Um pareamento ausente, duplicado, ambíguo ou
   incompatível exclui a noite. Conferir horários e cobertura sem usar
   o valor do estágio ou a predição para escolher alinhamento.
   [Leitura original de segmentos](../ml/psg_audio.py)
4. **Elegibilidade.** Usar os 194 pares da interseção V2 e V3 do EXP-03,
   com uma noite por pessoa. Exigir pelo menos 20 épocas de REM
   pontuadas no RML e aprovação nos portões de cinta e relógio.
   Relatar as contagens por motivo, incluindo quantas das elegíveis
   vieram das 25 do áudio. **Menos de 20 elegíveis encerra o EXP-07.**
   Se esse teste parar no funil, a regra permanece hipótese da BOAS.
   Esta é a única emenda.
   [Interseção, anotação e amostra do EXP-03](EXP-03-ESTAGIAMENTO-ACUSTICO.md)
5. **Rótulos.** Em três classes, `Wake` é vigília, `NonREM1`,
   `NonREM2` e `NonREM3` são NREM e `REM` é REM. Em quatro classes,
   apenas descritivas, `NonREM1` e `NonREM2` são leve e `NonREM3` é
   profundo. `NotScored` e épocas sem rótulo preservam sua posição e
   ficam fora das métricas e do denominador da regra. A fonte é
   `UserStaging`. Rótulo fora do vocabulário requer resolver a leitura
   antes de pontuar.
   [Leitura de UserStaging do EXP-03](../ml/psg_audio.py)

### Funil documental e população

| Etapa com anotações | Noites |
| --- | ---: |
| Interseção V2 e V3 com RML conferido por MD5 | 194 |
| Excluídas por menos de 20 épocas REM pontuadas | 130 |
| Candidatas após o portão de REM | 64 |
| Entre as candidatas, da amostra de áudio do EXP-03 | 25 |
| Elegíveis após confirmar cintas e relógio | A apurar na PR 2 |

O EXP-03 usou áudio e anotações das 25 pessoas sorteadas entre os 64
candidatos. As cintas dessas noites e o ResSleepNet ficaram fora daquele
trabalho. As 25 passam pelo mesmo funil que as demais. A independência
para o EXP-07 é em relação ao desenvolvimento do ResSleepNet e à
definição da regra na BOAS.

A PSG-Audio é uma coorte clínica encaminhada para investigação de
apneia. Na publicação, entre 212 participantes, havia 188 com apneia
grave (88,7%), 19 com moderada (9,0%), dois com leve (0,9%) e três
na categoria normal (1,4%). Essa composição descreve a coorte
publicada. Espera-se uma população mais difícil para transferência
que a BOAS, recrutada na população geral.
[PSG-Audio, Figura 2a](https://www.nature.com/articles/s41597-021-00977-w.pdf#page=5) · [Recrutamento da BOAS](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)

A tabela de desfechos acima vale para a PSG-Audio. Se H1 e H2
passarem, a regra separou as noites nesta coorte independente e as
aceitas atingiram o critério. Se H2 passar e H1 falhar, houve
separação, com desempenho abaixo do critério nas aceitas. Se H2
falhar, a separação fica sem confirmação e o achado da BOAS permanece
como hipótese. A conclusão diz respeito a cintas. Travesseiro e
celular exigem validação própria.

### Licença e sequência das PRs

O autor aprovou o uso local da PSG-Audio em 02/12. A base tem licença
CC BY 4.0. Brutos em `Dormio-TCC/dados-locais/`, fora do Git, apagados
após o uso. Baixar por participante, verificar MD5 pelo manifesto
original e usar o espelho fixado por commit apenas se a origem recusar.
Versionar apenas código, documentação e agregados. O `LGPD-03` segue
🔴 para os demais usos. A permissão para o uso local e acadêmico do
ResSleepNet, solicitada em 02/12, está pendente. Se os autores negarem,
retirar o resultado do TCC. [PSG-Audio, ScienceDB](https://doi.org/10.11922/sciencedb.00345) · [Download do EXP-03](../ml/psg_audio_download.py)

A emenda é documental. A execução, inclusive a consulta aos
cabeçalhos EDF, começa após o merge e o ok explícito do autor. Na
PR 2, acrescentar o carregador local em `ml/` no ambiente isolado
da fase 1, fora do CI, e testes de canal, rótulos e relógio. Registrar
o resultado agregado e seu alcance neste documento, a figura com
os três κ e a cobertura, o diário e o backlog. A PR 2 segue esta
emenda congelada.

## Execução da Emenda 1 | PSG-Audio

A execução começou em 04/12/2026. A auditoria dos cabeçalhos e do
relógio terminou em 05/12. O [carregador local](../ml/exp07_psg_audio.py)
divide a execução em cabeçalhos, relógio, qualidade e inferência. O
[diário](DIARIO-DE-ENGENHARIA.md#2026-12-04-xi--exp-07-execução-na-psg-audio)
registra cada etapa antes de a seguinte começar.

### Funil confirmado antes da leitura dos sinais

| Etapa | Noites |
| --- | ---: |
| Candidatas com pelo menos 20 épocas de REM no RML | 64 |
| Com esforço torácico inequívoco | 64 |
| Com esforço torácico e abdominal | 64 |
| Excluídas por canal | 0 |
| Excluídas por relógio | 0 |
| Elegíveis finais | 64 |
| Elegíveis da amostra de áudio do EXP-03 | 25 |

Todos os 339 EDFs foram conferidos pelo MD5 do catálogo da ScienceDB
antes da leitura de cabeçalho. `Effort THO` e `Effort ABD` aparecem em
todos, a 100 Hz, com limites físicos de −100 a 100 e limites digitais
de −32.768 a 32.767. O campo de dimensão física vem vazio. O artigo
descreve essa faixa em unidades arbitrárias. A soma usa os valores
calibrados pelos limites do EDF na escala comum das cintas.
[Tabela 1 da PSG-Audio](https://www.nature.com/articles/s41597-021-00977-w.pdf#page=3)

A comparação de duração do EXP-03 exigia igualdade exata. A execução
manteve essa tolerância de 0 s e a tolerância de início de 1 s da emenda.
Os maiores desvios observados de início e duração foram 0 s. Cada
época pontuada coube inteira na cobertura contínua dos EDFs. Após
fechar e registrar o funil, a execução passou à regra de 25% em todas
as elegíveis, antes da inferência.

### Cobertura registrada antes da inferência

A regra torácica de 25% aceitou **53 de 64 noites (82,8%)** e rejeitou
11. As 64 entradas foram preparadas sem erro. O diário recebeu esse
resultado às 05h39 de 05/12, no horário de São Paulo, antes da primeira
inferência. A análise principal usa a soma das cintas e a secundária
usa só o tórax, com os mesmos grupos de qualidade.

### Resultado principal em três classes

| Grupo | Pessoas e noites | Épocas pontuadas | κ agregado | Sensibilidade REM | Épocas sem frequência |
| --- | ---: | ---: | ---: | ---: | ---: |
| Aceitas | 53 | 30.353 | 0,4373 | 67,3% (1.570/2.334) | 8,8% |
| Rejeitadas | 11 | 5.920 | 0,4177 | 40,6% (157/387) | 40,8% |
| Todas, sem aplicar a rejeição | 64 | 36.273 | 0,4342 | 63,5% (1.727/2.721) | 14,0% |

**H1 passou.** O κ de 0,4373 e a sensibilidade REM de 67,3% nas
aceitas atingiram os dois limiares pré-registrados.

**H2 não passou.** A diferença de κ entre aceitas e rejeitadas foi
0,0196, com IC95% de −0,1185 a 0,1802. O limite inferior ficou abaixo
de zero. Foram 10.000 réplicas por pessoa, com semente `20261203`, e
zero réplicas indefinidas. A sensibilidade REM foi descritivamente
26,7 pontos percentuais maior nas aceitas. O critério de separação
continua sendo a diferença de κ pré-registrada.

![κ em três classes nas noites aceitas, rejeitadas e em todas as noites, com cobertura de 82,8%](img/exp-07/qualidade-psg-audio.png)

Em cada grupo, a janela cobriu 100% das épocas pontuadas. Foram zero
noites, zero épocas pontuadas e zero épocas REM na cauda além de
1.200 épocas. Todos os κ por pessoa foram definidos.

| Grupo | κ por pessoa (mín., P25, mediana, P75, máx.) | Fração sem frequência por pessoa (mín., P25, mediana, P75, máx.) |
| --- | --- | --- |
| Aceitas | 0,0623 · 0,2597 · 0,4642 · 0,5921 · 0,8012 | 0,0% · 4,9% · 7,5% · 13,8% · 21,8% |
| Rejeitadas | −0,0270 · 0,3155 · 0,3787 · 0,4654 · 0,7057 | 26,6% · 31,1% · 36,7% · 48,0% · 84,5% |
| Todas | −0,0270 · 0,2623 · 0,4493 · 0,5843 · 0,8012 | 0,0% · 5,2% · 9,6% · 17,3% · 84,5% |

Nas matrizes de três classes, as linhas são a PSG e as colunas são o
modelo, ambas na ordem vigília, NREM, REM.

| Grupo | Matriz agregada |
| --- | --- |
| Aceitas | `[[2291,165,9], [4871,19462,1221], [136,628,1570]]` |
| Rejeitadas | `[[597,89,0], [912,3778,157], [19,211,157]]` |
| Todas | `[[2888,254,9], [5783,23240,1378], [155,839,1727]]` |

### Análises descritivas

| Grupo | Soma em 4 classes (κ / REM) | Tórax em 3 classes (κ / REM) | Tórax em 4 classes (κ / REM) |
| --- | ---: | ---: | ---: |
| Aceitas | 0,3931 / 67,3% | 0,4274 / 65,8% | 0,3763 / 65,9% |
| Rejeitadas | 0,4021 / 40,6% | 0,4204 / 26,1% | 0,4024 / 26,4% |
| Todas | 0,3946 / 63,5% | 0,4267 / 60,2% | 0,3806 / 60,3% |

### Alcance

**Sustenta.** As noites aceitas atingiram o critério do EXP-04 com
cintas na PSG-Audio, com cobertura de 82,8%.

**Não sustenta.** A regra de 25% ficou sem confirmação como separador
de noites de maior e menor κ. O achado exploratório da BOAS permanece
como hipótese. O experimento também deixa em aberto o estagiamento com
travesseiro ou celular.

O pré-processamento, a regra e os testes rodaram no ambiente pinado
de ML no Windows. A inferência usou o contêiner isolado da fase 1,
com os hashes dos pesos conferidos pelo executor. A figura foi gerada
do resultado agregado. Foram apagados os EDFs e os arquivos temporários
individuais produzidos nesta execução. Os registros locais do EXP-07
na PSG-Audio retêm apenas os quatro resumos agregados.
[Testes locais](../ml/exp07_psg_audio_teste.py)
