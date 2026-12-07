# EXP-04 | Caminhos para o estagiamento do sono

**Mesmo que o ResSleepNet passe na cinta e o Moto E7 capte respiração no colchão, validar estágios com o celular exige gravá-lo simultaneamente com uma PSG pontuada.** Uma demonstração em base pública ou na bancada já pode entrar no TCC, com o alcance de cada teste. A possibilidade de mostrar estágios no Smart Dormio depende da validação do aparelho na configuração de uso e da revisão do [ML-10](BACKLOG-COMPLETO.md).

A investigação de 02/12/2026 usa os resultados do EXP-03 como ponto de partida. Tao parou no alinhamento. Na PSG-Audio, o envelope ficou perto de κ zero e o controle positivo com Mel também falhou. Na BOAS, R+ alcançou κ 0,2521 em três classes contra 0,1538 para tempo, ganho de 0,0983 (IC95% pareado 0,0533 a 0,1466). O critério aprovado continuou sem atendimento. São três resultados distintos. [Relatório do EXP-03](EXP-03-ESTAGIAMENTO-ACUSTICO.md)

## Caminhos e alcance das evidências

Os dias abaixo são estimativas de trabalho após a liberação dos pré-requisitos. Prazos de terceiros são indicados à parte.

| Caminho | Evidência conferida | Dados, custo e dependências | Risco e alcance |
| --- | --- | --- | --- |
| 1. Modelo de noite inteira na BOAS | ResSleepNet em quatro classes, κ de 0,68 a 0,73 nos testes internos (3.030 noites). Em teste externo de cinta, 424 noites, κ 0,67 e 79,62% de acurácia. No radar, 221 noites, κ 0,62 e acurácia 75,81%, com ajuste e validação cruzada na coorte de radar. [Zhuang et al., Tabela 2 e Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/) | BOAS v1.1.3, mesmas 39 pessoas do EXP-03. 3 a 5 dias. Depende de permissão, ambiente isolado, dados e controle de execução. | Um ganho em relação a R+ sustenta o caminho de usar a forma de onda e o contexto. O teste muda ambos ao mesmo tempo e não isola o efeito da arquitetura. O radar usou outra cadeia e ajuste com dados de radar. |
| 2. Respiração no colchão | Boiko et al. testaram 23 pessoas saudáveis com ADXL355 em suporte sob o colchão. Na altura do peito, MAE de 1,51 rpm contra a cinta torácica e 1,31 contra a abdominal. A coorte testou frequência, sem escore de estágios. Gradl et al. obtiveram 79,0% de acurácia média (DP 9,2 p.p.) em três classes nos 10 homens saudáveis, leave-one-person-out, com Shimmer sob o lençol e referência SOMNOwatch com EEG de um canal, sem EOG. O celular foi demonstrado separadamente. A validação externa ficou NÃO CONFERIDA. [Boiko et al.](https://www.mdpi.com/1424-8220/23/11/5351) · [Gradl et al.](https://www5.cs.fau.de/Forschung/Publikationen/2013/Gradl13-SUU.pdf) | Moto E7, autor e colchão fixo. 2 a 4 dias, incluindo coletor de bancada e teste físico, após aprovação. Dados de Boiko sob pedido. Disponibilidade dos brutos de Gradl NÃO CONFERIDA. | Fixa a viabilidade mecânica e o erro de ritmo guiado neste aparelho. Acoplamento, postura e resolução física limitam a transferência da literatura. |
| 3. Movimento, respiração e tempo | Em BOAS há IMU de cabeça e PSG com cintas. Em DREAMT há aceleração de pulso sincronizada com PSG e esforço respiratório. Em outro estudo, acelerometria de contato no tórax derivou medidas cardíacas e respiratórias e atingiu κ 0,68 e 80,8% em quatro classes em 323 participantes de dois centros, contra PSG. Validação do mesmo arranjo em colchão ficou NÃO CONFERIDA. [BOAS](https://github.com/OpenNeuroDatasets/ds005555/tree/1.1.3) · [DREAMT](https://physionet.org/content/dreamt/2.2.0/) · [Overnight Sleep Staging Using Chest-Worn Accelerometry](https://www.mdpi.com/1424-8220/24/17/5717) | BOAS IMU + cinta primeiro; DREAMT como verificação de pulso, com DUA. 4 a 7 dias após confirmar alinhamento e quantidade suficiente de participantes. Para o celular, dependerá da PSG própria. | Ganho de fusão na cabeça ou no pulso demonstra o método naquela posição. O teste com o celular precisa usar os sinais efetivamente disponíveis nele. |
| 4. Cinta em coorte maior | O teste externo do ResSleepNet em ClinHuaiAn comprova a viabilidade em outra coorte de cinta. SHHS, MESA e MrOS aparecem no desenvolvimento publicado desse modelo. [Zhuang et al., Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/) | CAP e PSG-Audio para triagem aberta; CFS sob DAUA. 3 a 7 dias de engenharia após acesso, dependendo da quantidade e dos formatos. | Coorte guardada para teste pode medir transferência ou ajudar a explicar um resultado inconclusivo na BOAS. Testar o peso publicado em bases de treino seria evidência de execução, com sobreposição de pessoas a excluir antes de alegar independência. |
| 5. Três classes ou episódios prováveis de REM | Em Sleep-Accel, Walch et al. analisaram 31 pessoas e obtiveram cerca de 72% de acurácia em três classes usando movimento, FC e proxy circadiano, na mesma coorte. Em 45 noites de teste domiciliar com áudio de celular e PSG, Tran et al. partiram de 69,2% e ganharam 7,0 p.p. com transferência e treinamento por consistência. Esse modelo recebe representação espectral. [Walch et al.](https://doi.org/10.1093/sleep/zsz180) · [Tran et al.](https://www.jmir.org/2023/1/e46216/) | 1 a 2 dias de análise adicional após obter previsões contra PSG. Sleep-Accel serve como referência de pulso; os dados de Tran são restritos à colaboração institucional descrita no artigo. | Priorizar vigília/NREM/REM. Usar REM provável só com protocolo próprio e reportar precisão, sensibilidade, falsos alertas por hora e cobertura. Uma distribuição concentrada no fim da noite pode parecer boa sem sinal fisiológico. |
| 6a. Transferência e modelos de fundação | SleepFM foi pré-treinado em mais de 585 mil horas e cerca de 65 mil participantes de PSG multimodal. O artigo relata F1 médio de 0,70 a 0,78 no estagiamento e transferência para SHHS, fora do pré-treino. Esses números usam tarefas e canais próprios do modelo. [SleepFM](https://www.nature.com/articles/s41591-025-04133-4) | BOAS ou outra base respiratória para um estudo separado, sujeita a pesos, licença e requisitos de entrada. 5 a 10 dias após acesso. Interface compatível com os agregados do app NÃO CONFERIDA. | Pode melhorar a extração de representações. Um sensor de destino diferente ainda requer dados alinhados com PSG e um teste fora do ajuste. Prioridade após a fase 1. |
| 6b. Balistocardiografia | Em SOMNIA, 91 de 100 noites passaram pelo mínimo de cobertura do sensor de pressão sob o colchão. Com respiração filtrada e frequência cardíaca derivada do próprio sensor, κ mediano de 0,598 em quatro classes e 0,662 em três. Boiko obteve MAE médio de FC de 2,24 bpm com ADXL355 e suporte. [Cerina et al., Tabela 3](https://pure.tue.nl/ws/portalfiles/portal/321153823/Journal_of_Sleep_Research_-_2023_-_Cerina_-_A_sleep_stage_estimation_algorithm_based_on_cardiorespiratory_signals_derived.pdf#page=6) · [Boiko et al.](https://www.mdpi.com/1424-8220/23/11/5351) | 4 a 8 dias depois da fase 2, se houver referência simultânea de ECG/PPG e acesso local aos eixos. Dados de pesquisa desses sensores sob pedido ou restritos. | A diferença de transdutor é grande. O projeto já registrou piso de ruído do MPU6050 para o sinal cardíaco. Primeiro seria preciso validar batimentos e cobertura, antes de usar FC ou variabilidade para estágios. [Limitações do TCC](LIMITACOES-TCC.md) |

## Bases, licença e acesso

No NSRR, os metadados são públicos. Os arquivos de SHHS, MESA, MrOS e CFS seguem cadastro, pedido e acordo de uso (DAUA) com avaliação. O formulário publicado oferece representante autorizado quando a instituição não permite que o solicitante assine. O representante pode ser o orientador se a instituição lhe der essa atribuição. Um anúncio oficial descreve avaliação de IRB pelo NSRR para estudantes sem documentação; a disponibilidade dessa opção hoje para graduação no Brasil fica **NÃO CONFERIDA**. O aviso atual do código vincula restrições a países e pessoas cobertas e não lista o Brasil entre os países nomeados. O template atual pede até **três semanas** de revisão após envio, embora a página indexada do pedido MESA indique até duas. Para o cronograma, reservar três semanas mais o tempo institucional. Cobrança, documentação específica de estudante e eventual exigência de assinatura do orientador em cada base ficam **NÃO CONFERIDAS**. Nenhuma solicitação foi enviada. [Fluxo oficial](https://sleepdata.org/showcase/where-to-start) · [Template e aviso atuais](https://github.com/nsrr/sleepdata.org/blob/4151524110bda5e223ae86df68619a06df9473ea/app/views/data_requests/start.html.haml) · [Pedido MESA](https://sleepdata.org/data/requests/mesa/start) · [Representante autorizado](https://github.com/nsrr/sleepdata.org/blob/4151524110bda5e223ae86df68619a06df9473ea/app/views/data_requests/duly_authorized_representative.html.haml) · [NSRR e DAUA/IRB](https://pmc.ncbi.nlm.nih.gov/articles/PMC6188513/) · [Comunicado sobre estudantes](https://sleepdata.org/forum/new-forum-auto-subscribe-feature)

| Base | População, rótulo e canais confirmados | Acesso e utilidade |
| --- | --- | --- |
| BOAS v1.1.3 | Recrutamento geral, 100 pessoas e 128 noites. PSG com estágios humanos, cinta torácica e abdominal em parte das noites. A faixa de cabeça inclui acelerômetro de três eixos e giroscópio em parte da amostra. | CC0, catálogo aberto. Base para fases 1 e 3. [OpenNeuro](https://doi.org/10.18112/openneuro.ds005555.v1.1.3) · [README da versão](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README) |
| PSG-Audio V3 | 212 pacientes aproveitados no artigo; coorte original com 88,7% de apneia grave, hospital na Grécia, primeira parte da noite. EDF com cinta torácica e abdominal a 100 Hz, microfone ambiente e traqueal. Estágio humano em RML. | CC BY 4.0, acesso aberto. O relatório anterior documenta o recorte de 194 noites verificáveis. Permite comparação de respiração acústica com cinta em arranjo diferente do Moto E7. [Artigo e Tabela 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC8333307/) · [ScienceDB](https://doi.org/10.11922/sciencedb.00345) |
| CAP Sleep Database v1.0.0 | 108 registros no centro de Parma, 16 controles e 92 registros patológicos. Hipnograma R&K e sinais de fluxo e esforço torácico/abdominal. Tipo do transdutor em todos os registros e quantidade de cintas utilizáveis **NÃO CONFERIDOS**. | ODC Attribution 1.0, aberto, sem cadastro ou DUA. Triagem de cabeçalhos antes de selecionar noites. [PhysioNet](https://physionet.org/content/capslpdb/1.0.0/) |
| SHHS | Coorte comunitária adulta dos EUA com foco cardiorrespiratório. 5.793 PSGs com arquivos na visita 1 e 2.651 na visita 2, EDF e estadiamento XML. Esforço torácico/abdominal e fluxo documentados. | DAUA do NSRR. Presente no treino/validação do ResSleepNet. [Catálogo](https://sleepdata.org/datasets/shhs/) · [EDF/XML](https://sleepdata.org/datasets/shhs/pages/05-polysomnography-introduction.md) · [Manual SHHS2](https://sleepdata.org/datasets/shhs/files/m/browser/documentation/SHHS2_Manual_of_Operations.pdf?inline=1#page=40) |
| MESA Sleep | 2.056 participantes com PSG bruta domiciliar, coorte multiétnica de adultos dos EUA, EDF/XML, cintas indutivas torácica e abdominal a 32 Hz e fluxo. A actigrafia de pulso do protocolo não substitui curva bruta de aceleração no colchão. | DAUA do NSRR. Presente no treino/validação do ResSleepNet. [População e PSG](https://sleepdata.org/datasets/mesa/pages/polysomnography-introduction.md) · [Montagem](https://sleepdata.org/datasets/mesa/pages/equipment) · [Auditoria de actigrafia no projeto](ML-DATASETS-E-PLANO.md) |
| MrOS | Homens de 65 anos ou mais recrutados na comunidade nos EUA. 2.911 na PSG inicial. Montagem de esforço torácico e abdominal, EDF e estágios da PSG. | DAUA do NSRR. Presente no treino/validação do ResSleepNet. [Coorte](https://sleepdata.org/datasets/mros/) · [Visitas](https://sleepdata.org/datasets/mros/pages/dataset-introduction.md) · [Manual de montagem](https://sleepdata.org/datasets/mros/files/m/browser/documentation/MrOS_Visit1_PSG_Manual_of_Procedures.pdf#page=47) |
| CFS | 735 pessoas com EDF/XML da visita 5, estudo familiar de apneia em Cleveland. PSG de laboratório e esforço torácico/abdominal RIP a 32 Hz. | DAUA do NSRR e uso apenas não comercial. Candidata fora das coortes declaradas de desenvolvimento do ResSleepNet. [Catálogo](https://sleepdata.org/datasets/cfs) · [EDF/XML](https://sleepdata.org/datasets/cfs/pages/polysomnography-introduction.md) · [Montagem](https://sleepdata.org/datasets/cfs/pages/equipment) |
| DREAMT v2.2.0 | 100 pessoas de laboratório clínico de Duke, 56,2 ± 16,6 anos. Pulso E4, 32 Hz nativos para aceleração, junto a PSG e canais respiratórios na distribuição alinhada de 100 Hz. | Cadastro e DUA da PhysioNet, Restricted Health Data License 1.5.0. Assinatura institucional e prazo **NÃO CONFERIDOS**. Verifica fusão em outro posicionamento, sem redistribuir dados. [PhysioNet](https://physionet.org/content/dreamt/2.2.0/) |
| Sleep-Accel | 31 pessoas na análise publicada, aceleração bruta XYZ e FC de Apple Watch no pulso, com hipnograma de PSG. Curva de cinta na distribuição **NÃO CONFERIDA**. | Distribuição aberta no NSRR, sem restrição de acesso, com citação exigida. Controle de método para pulso. [Catálogo](https://sleepdata.org/datasets/sleepaccel) · [Artigo](https://doi.org/10.1093/sleep/zsz180) |
| DualSleep v1 | 29 pessoas com aceleração e temperatura na coxa e lombar e cinco estágios de PSG simultânea. Cinta na distribuição **NÃO CONFERIDA**. | CC0 1.0, catálogo aberto. Controle de transferência de posição. [DataverseNO](https://doi.org/10.18710/UGNIFE) |

### Pareamento que já existe e lacunas

- A conferência dos 256 TSVs públicos de canais da BOAS v1.1.3, cruzados com o cadastro por `pid`, contou 94 noites com os três eixos da faixa de cabeça, 62 com `PSG_THOR` e **30 noites de 20 pessoas com ambos**. Os 30 catálogos declaram 256 Hz para o primeiro eixo. A documentação confirma aquisição simultânea e estágios humanos da PSG. O alinhamento entre os dois EDFs e o número de noites aproveitáveis para REM seguem **NÃO CONFERIDOS**. Antes de fundir, conferir início, amostras, duração e deriva com âncora independente do estágio. A simultaneidade do protocolo é evidência de aquisição, sem garantir relógios intercambiáveis. [Manifesto da versão](https://github.com/OpenNeuroDatasets/ds005555/tree/1.1.3) · [Cadastro](https://github.com/OpenNeuroDatasets/ds005555/blob/1.1.3/participants.tsv) · [Descrição dos canais](https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/1.1.3/README)
- A busca ativa por `mattress accelerometer polysomnography`, `smartphone bed raw acceleration sleep staging dataset` e equivalentes com `ballistocardiography` e `open dataset` examinou artigos e catálogos de PhysioNet, NSRR, OpenNeuro, Dataverse e Zenodo. **Nenhuma base aberta com acelerômetro de celular ou de colchão e hipnograma PSG foi confirmada nesta busca.** Gradl empregou o Shimmer e uma referência de montagem reduzida. SOMNIA instalou pressão óptica sob o colchão e aceleração no pulso; os sensores fora da PSG têm restrições. Um estudo com 106 PSGs simultâneas usou filme ferroeletreto sob o colchão a 100 Hz, com dados sob pedido e análise de frequência cardíaca/respiratória. HomeSleepNet gravou o microfone de celular com PSG. [Gradl et al.](https://www5.cs.fau.de/Forschung/Publikationen/2013/Gradl13-SUU.pdf) · [Protocolo SOMNIA](https://doi.org/10.1136/bmjopen-2019-030996) · [Restrições SOMNIA](https://www.nature.com/articles/s41598-023-36444-2) · [Estudo de filme ferroeletreto](https://www.nature.com/articles/s41598-026-82624-1_reference.pdf#page=8) · [HomeSleepNet](https://www.jmir.org/2023/1/e46216/)
- Se aparecer uma base aberta com aceleração no colchão e PSG, ela entra como avaliação direta da montagem antes de buscar uma coorte própria. A transferência para o Moto E7 continua dependendo de comparar frequência, faixa dinâmica, orientação, posição e dados disponíveis. Uma base com apenas aceleração e PSG permite testar o ramo de movimento e tempo; para medir ganho de fusão, precisa de respiração simultânea.

## Fases após aprovação individual

Em cada fase, registrar antes da execução versão dos artefatos, candidatos e exclusões, mapeamento de rótulos, parâmetros, sementes, métricas, partições e critérios. Alterações posteriores viram análise exploratória ou protocolo novo com dados reservados. Nesta investigação foram lidos artigos, código e metadados. Nenhum arquivo com sinal ou peso foi baixado e nenhum experimento foi executado.

### 1. ResSleepNet congelado na BOAS (3 a 5 dias)

A seção [Fase 1 executada](#fase-1--ressleepnet-congelado-na-boas) registra as regras finais aprovadas, incluindo a soma das duas cintas como análise principal.

**Licença e procedência.** O commit publicado `9fcfda7` traz licença MIT para software e documentação. O artigo distingue código publicado sob MIT de treinamento e utilitários extras sujeitos a acordo. Já o README exige acordo formal para uso acadêmico não comercial em linguagem abrangente. A permissão sem acordo para o conjunto **código de inferência, pesos e exemplos** ficou **NÃO CONFERIDA**. O pedido ao mantenedor cobre a confirmação escrita do escopo e do termo aplicável. O autor aprovou a execução local enquanto aguarda essa resposta, nos termos da seção de execução. Nas coortes declaradas, SHHS, MESA, MrOS, SOF e ClinSuZhou compõem desenvolvimento e teste interno, ClinHuaiAn é teste externo e ClinRadar tem ajuste e avaliação cruzada. **A BOAS não consta do treino, ajuste ou avaliação descritos.** A correspondência exata do artefato publicado com esses conjuntos pode ser confirmada no mesmo contato. [Artigo, Methods e Code Availability](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/) · [LICENSE](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/LICENSE) · [README](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/README.md)

**Entrada.** Os métodos confirmam **34,13 Hz** (1.024 amostras para cada 30 s), interpolação linear, passa-baixas Chebyshev II de ordem 8 em fase zero, corte de 8 Hz, atenuação de 40 dB, limitação a três desvios-padrão seguida de normalização por média e desvio. O protocolo de treino soma as duas cintas. `test.py` recebe `signal_respiratory` já preparado. O código usa 1.200 épocas por entrada, ou 10 horas, e classes na ordem vigília, leve, profundo e REM. A regra exata de preenchimento, janela de normalização e máscara para noites menores que a entrada fixa fica **NÃO CONFERIDA**. Resolver nos exemplos/metadados ou com os autores. Caso só seja possível fixar um adaptador próprio antes da BOAS, declarar a adaptação e validar o relógio em sintético. [Methods e Fig. 7](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/) · [Modelo](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/model_respi.py) · [Teste dos autores](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/test.py)

**Ambiente e controle.** Criar ambiente separado de Python 3.8, TensorFlow/Keras 2.9, fora de `ml/` e do CI. O manifesto fixa SciPy 1.15.1, que exige Python ≥ 3.10. A combinação literal é incompatível para instalação via PyPI; confirmar com os autores ou resolver e registrar uma versão compatível isolada antes de testar. No ambiente autorizado, rodar primeiro as noites de `data/` com os pesos identificados por hash. O README descreve o formato da saída e existe uma figura em `figure/`, mas valores de referência por exemplo e o vínculo da figura com uma execução específica ficaram **NÃO CONFERIDOS**. Se houver referência numérica, testar rótulos e tolerância numérica fixada antes. Com referência só visual, mostrar a comparação qualitativa. Sem referência autorizada, verificar dimensões, determinismo, probabilidades finitas, normalização, mapeamento e alinhamento como controle de execução limitado, sem alegar reprodução numérica. Se houver divergência documentada ou erro de execução, parar antes da BOAS. [Dependências publicadas](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/requirements.txt) · [SciPy 1.15.1](https://pypi.org/project/scipy/1.15.1/) · [Exemplos](https://github.com/zhuangzx1127/ResSleepNet/tree/9fcfda7d7d71efbb1c71486c4a3827e69473a703/data) · [Figura](https://github.com/zhuangzx1127/ResSleepNet/tree/9fcfda7d7d71efbb1c71486c4a3827e69473a703/figure)

**Comparação e parada.** Usar pesos congelados e comparar o ResSleepNet com R+ nas mesmas épocas e nas mesmas pessoas. Os limiares e as condições de parada ficam na seção de execução da fase 1.

**E-mail para o autor enviar** pelo contato indicado no README, após decidir seguir.

> Subject: Permission and inference reference for a local ResSleepNet evaluation
>
> We are preparing an undergraduate research project in Brazil. We would like to run the released, frozen ResSleepNet checkpoint locally on the publicly available BOAS v1.1.3 respiratory recordings and publish only aggregated results. May we use the inference code, pretrained checkpoint and example recordings for this non-commercial academic evaluation under the MIT license, or do we need a formal agreement? If so, could you share the applicable terms?
>
> Could you also confirm which cohorts the released checkpoint used, how you handle thoracic-only inputs and padding/masks for nights shorter than 1,200 epochs, and whether reference outputs are available for the example recordings? The requirements list Python 3.8 with SciPy 1.15.1, which requires Python 3.10 or newer. If available, a tested dependency lock would help us reproduce the demo.

### 2. Moto E7 no colchão (2 a 4 dias)

**Resposta pelo código.** O serviço Android solicita o acelerômetro padrão a cada 20.000 µs (50 Hz nominais). Recebe três eixos em `float`, m/s², com carimbo derivado do relógio monotônico do sensor. Cinquenta Hz nominais comportam a banda de 0,1 a 0,5 Hz na entrada. A cadência real, a resolução efetiva do sensor e o piso de ruído do Moto E7 nessa posição são **NÃO CONFERIDOS** pelo código; `float` descreve o formato, e `Sensor.getResolution()` e o controle em repouso mediriam coisas distintas. Os eixos individuais ficam em memória; o arquivo de noite e o envio recebem o payload agregado a cada 30 s. Sua cadência é 1/30 Hz e sua frequência de Nyquist é 1/60 Hz, ambas aquém da banda procurada. A curva de 0,1 a 0,5 Hz **não pode ser reconstruída da série salva**. Para testar, é preciso uma rodada aprovada com coletor local de bancada, de preferência separado do app publicado, gravando os três eixos, `timestamp`, taxa efetiva e resolução declarada, sem enviar a série ao servidor. [Serviço do Android](https://github.com/vitormendes4072/DormioSmart/blob/7e9a7dd0881dd952b4f7e148012c47dccf9b2f40/frontend/android/app/src/main/java/app/dormiosmart/coleta/ServicoDaNoite.java#L335-L396) · [JNI do acelerômetro](https://github.com/vitormendes4072/DormioSmart/blob/7e9a7dd0881dd952b4f7e148012c47dccf9b2f40/frontend/android/app/src/main/cpp/ponte.cpp#L52-L85) · [Contrato de dados](DATA-CONTRACT.md) · [Sensor Android](https://developer.android.com/reference/android/hardware/Sensor#getResolution())

**Posição e coleta propostas para congelar.** Moto E7 deitado com tela para cima, sob o lençol, sobre o colchão, a 20 cm do lado direito do tórax na altura do peito, com eixo longo paralelo ao tronco e fora do carregador. Marcar a posição e manter aparelho, colchão, orientação e lado durante toda a bancada. A altura do peito vem de Boiko; o arranjo sob o lençol vem de Gradl; a distância de 20 cm é escolha experimental. Só o autor participa, acordado, em decúbito dorsal. Bruto local fora do Git e só agregados na PR. Duas repetições de cinco minutos em cada ritmo, ordem fixa 12, 15, 15, 12 rpm, com referência visual silenciosa e marcação de início. Incluir cinco minutos de repouso sem guiar a respiração e cinco de colchão vazio no mesmo ponto. Repouso com pessoa é observação de respiração espontânea; controle negativo é o colchão vazio. [Posição em Boiko](https://pmc.ncbi.nlm.nih.gov/articles/PMC10256009/) · [Montagem em Gradl](https://www5.cs.fau.de/Forschung/Publikationen/2013/Gradl13-SUU.pdf)

**Critério e parada propostos.** Analisar as dez primeiras janelas de 30 s de cada sessão. Fixar o eixo perpendicular ao colchão, remoção de média, Hann e espectro de 0,1 a 0,5 Hz. Usar zero padding apenas para interpolar a localização do pico, sem alegar aumento de resolução. Uma janela conta se o pico estiver em ±1 rpm do ritmo guiado e sua potência integrada em ±1/30 Hz superar em 6 dB a mediana das dez janelas do colchão vazio na mesma banda. Para a taxa de falso positivo, procurar o pico dominante de cada janela vazia na banda de 0,1 a 0,5 Hz e aplicar a mesma comparação com a mediana das outras nove. Propor no máximo uma em dez janelas de controle com pico que exceda a margem. Carimbos não monotônicos, lacunas internas > 100 ms ou cobertura < 95% contam como falha na dezena, com taxas e motivo registrados. Exigir ≥ 8/10 em cada repetição, sem selecionar eixos ou janelas a posteriori. Sem fluxo bruto íntegro ou sem apoio do sensor, parar. Se passar, há demonstração de frequência guiada nesse arranjo; forma, amplitude e fase contra cinta exigem pareamento simultâneo. Se falhar, a posição e o aparelho testados ficam sem suporte para essa ponte. Os valores acima são parâmetros de protocolo propostos, sem medição nesta rodada.

### 3. Integração offline e comparação com PSG

| Etapa | Custo direto estimado | Aprovação e resultado |
| --- | --- | --- |
| Fusão em base simultânea | 4 a 7 dias após acesso, com BOAS primeiro e DREAMT como alternativa ou verificação externa de método | Confirmar sincronização por pessoa. Definir interseção antes de olhar previsões. Se alinhamento ou cobertura de classes ficarem insuficientes, parar a comparação e relatar quanto foi possível validar. |
| Piloto de captação com PSG própria | 2 a 4 dias de preparo, uma noite de piloto e 2 a 4 dias para conferência | **Decisão do autor e orientador:** escopo do TCC, prazo e orçamento. **Dependência da instituição/CEP:** termo e protocolo aprovado ou emenda aplicável antes da coleta, decididos pelo CEP. **Dependência do laboratório:** adesão, agenda, PSG completa, exportação de hipnograma, marcadores de sincronização e autorização. Tempo de CEP e agenda **NÃO CONFERIDO**. |
| Validação da configuração real | 5 a 10 dias de engenharia após coleta; número de noites e prazo de recrutamento a dimensionar antes | **Decisão do autor e orientador:** população, número de pessoas e prazo. Separar piloto, ajuste e teste por pessoa. Se o prazo só comportar o piloto, usar o resultado para demonstrar sincronização e qualidade de dados. |

A via de menor atrito é integrar o celular a uma PSG que o laboratório universitário ou serviço parceiro já faria, com o protocolo e os termos apropriados, sem interferir no exame. Uma parceria para sessões de pesquisa com PSG completa em laboratório é a segunda via. Um serviço com PSG domiciliar pode cobrir o quarto real se fornecer montagem completa com EEG, EOG e EMG, esforço respiratório, relógio e hipnograma pontuado. O protocolo SOMNIA demonstra a via de aproveitar exames agendados; Tran et al. demonstram captação de celular com PSG em casa. No piloto, registrar marcas auditáveis no início e no fim, comparar deriva, cobertura e distribuição das classes. Pontuação humana do laboratório fica cega às predições do celular. Relógio ou pulseira de consumo só entra como comparação exploratória, nunca como rótulo de referência. [SOMNIA](https://doi.org/10.1136/bmjopen-2019-030996) · [PSG domiciliar de Tran et al.](https://www.jmir.org/2023/1/e46216/) · [Lei 14.874/2024](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14874.htm) · [Decreto 12.651/2025](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/decreto/d12651.htm)

A comparação usa a mesma população e épocas para hora da noite, movimento + hora, respiração + hora e fusão. Pré-fixar regra para épocas sem sinal, tratamento de lacunas e exclusões de falta de rótulo. Separar por pessoa, congelar o modelo antes do teste e usar IC pareado por pessoa. Proposta para três classes **κ ≥ 0,40**, **REM ≥ 50%**, **Δκ ≥ 0,10** sobre a melhor referência isolada e **limite inferior do IC95% pareado > 0**. Quatro classes descritivas. Se só passar com IMU de cabeça ou pulso, relatar o resultado daquela montagem. Se passar com sinais e posição do celular em teste externo, cabe uma proposta de exibição posterior, com revisão do autor, orientador e `ML-10`. Sem fase executada com o celular e PSG, a tabela de métricas fica em pesquisa offline.

## O que pode entrar no TCC

| Desfecho | Afirmação defensável |
| --- | --- |
| Licença, demo, acesso ou relógio bloqueiam a fase 1 | Especificar o bloqueio e usar os resultados executados do EXP-03. A literatura justifica a hipótese e a questão continua em aberto. |
| **ResSleepNet passa e o celular falha na bancada** | Desfecho observado. O ResSleepNet passou no critério de três classes com as duas cintas da BOAS, com permissão de uso ainda pendente. O Moto E7 sobre o colchão, nas duas posições testadas, não captou a respiração guiada acima do ruído do colchão vazio pelo critério fixado. |
| A bancada passa, com ou sem sucesso do ResSleepNet | O Moto E7 capta respiração guiada, naquele colchão, com erro e cobertura medidos. Mostrar espectros agregados e a referência do ritmo. |
| Fusão passa em base pública no corpo ou há um piloto com PSG | Mostrar o ganho naquela montagem ou a viabilidade do pareamento. Na validação piloto, reportar o número de pessoas e a incerteza sem promover um hipnograma para a tela. |
| Teste externo passa com celular e PSG na montagem real | Relatar desempenho, confusões, cobertura e limitações na população avaliada. O produto só pode propor a saída validada, inclusive se ela tiver três classes ou cobrir só períodos prováveis de REM. Aprovação de publicação fica em rodada própria. |
| Nenhuma fase experimental passa | Preservar os achados do EXP-03 e quantificar os novos limites que forem medidos. Apresentar estágios como trabalho futuro e indicar qual hipótese ficou inconclusiva. |

## Fase 1 | ResSleepNet congelado na BOAS

### Regras fixadas antes do primeiro EDF

- O autor aprovou o uso local acadêmico. **Permissão solicitada em 02/12,
  aguardando resposta.** O autor enviou o pedido e identificou seu
  orientador. O commit conferido é
  `9fcfda7d7d71efbb1c71486c4a3827e69473a703`. O texto do LICENSE é MIT e
  concede uso e modificação do software e da documentação, com preservação
  do aviso de licença nas cópias (`to deal in the Software without restriction`).
  O README declara `non-commercial academic purposes, subject to a formal code usage agreement`.
  A interpretação do alcance
  segue pendente. Se houver negativa, retirar os resultados do documento
  e do TCC e registrar a retirada no diário. Pesos e exemplos ficam em
  `dados-locais/ressleepnet/`, fora do Git, sem redistribuição.
  [LICENSE integral](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/LICENSE)
  · [README integral](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/README.md)
- Os TSVs de canais das 39 noites do EXP-03 declaram as duas cintas.
  A análise principal soma `PSG_THOR` e `PSG_ABD` após aplicar as escalas
  físicas EDF em uma unidade comum. A secundária usa só `PSG_THOR`, como
  adaptação. Se faltar um canal no EDF, apesar do catálogo, interromper
  e registrar a inconsistência para preservar o pareamento completo.
  Cada EDF é verificado contra o SHA-256 do catálogo, lido e apagado antes
  do próximo. O relógio e os estágios são confrontados com as tabelas
  locais do EXP-03.
- Usar o filtro Chebyshev II publicado, ordem 8, 8 Hz e atenuação 40 dB,
  em fase zero. Interpolar na grade exata de 1.024 amostras por 30 s
  (34,133… Hz). Começar no tempo zero da PSG e cortar o excedente acima
  de 1.200 épocas; parar se esse corte atingir uma época rotulada da
  comparação. Os metadados locais prévios variaram de 832 a 1.119 épocas.
  Completar à direita com zeros antes da limitação em média ± 3 DP e da
  normalização global da entrada. Exemplos curtos têm máscara válida da
  primeira época até o fim anotado e cauda não nula de baixa dispersão;
  a regra exata de construção da cauda não foi publicada. O preenchimento
  com zeros antes da normalização é a regra operacional escolhida.
  A máscara exclui a extensão da pontuação e o código humano 8 segue
  sem classe. [Pré-processamento publicado](https://pmc.ncbi.nlm.nih.gov/articles/PMC12546746/)
- O código confirma saídas vigília, leve, profundo e REM nessa ordem.
  Em três classes, somar probabilidades de leve e profundo antes do
  argmax. Mesmo conjunto de 36.541 épocas, R+ nas cinco partições
  originais, 10.000 réplicas pareadas por pessoa e semente `20261203`.
  Limiar de quatro classes κ ≥ 0,60. Limiar de três classes κ ≥ 0,40 e
  sensibilidade de REM ≥ 50%. O ganho contra R+ é relatado com IC95%
  pareado, sem novo limiar de aprovação.

### Ambiente e controle de execução

O arquivo de pesos tem 34.525.837 bytes e SHA-256
`ebc686441671c2ec698c28ad25825964c5f55ad1ca8e65d6a0d90c1bcb3d73fc`.
O índice tem 20.678 bytes e SHA-256
`ed0141733ac0c590ea86f2f65cee689950b8d1659adb0982ebfbec58f67eeb66`.
A verificação por Git LFS passou. A inferência carrega o módulo publicado
com o checkpoint, usa `training=False` e verifica a restauração das
variáveis. Rodou em contêiner Linux no Windows com Python 3.8.20,
TensorFlow CPU e Keras 2.9.0, SciPy 1.10.1 e inferência float32.
O script mantém esse ambiente e os artefatos separados do ML normal e
do CI. A troca de precisão é uma adaptação à execução em CPU.

As quatro noites de demonstração produziram hipnogramas com as quatro
classes, 4.392 épocas válidas ao todo e 58 a 123 transições por noite.
Todas as probabilidades ficaram finitas e normalizadas e as duas
execuções de cada exemplo concordaram a 10⁻⁶. Na comparação visual
do exemplo usado pelo `test.py`, a saída acompanhou o gráfico publicado,
incluindo a vigília inicial e os principais blocos de REM.
O repositório não apresenta uma saída numérica do modelo como referência
para comparação exata. Esses controles verificam execução e
plausibilidade, antes do teste externo. Os hipnogramas ficaram apenas
na pasta local. [Demo publicada](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/test.py)
· [Figura publicada](https://github.com/zhuangzx1127/ResSleepNet/blob/9fcfda7d7d71efbb1c71486c4a3827e69473a703/figure/20241119.png)

Para reproduzir, manter `upstream/` no commit acima dentro de
`dados-locais/ressleepnet/` e recuperar o checkpoint com Git LFS.
Criar a imagem com
`docker build -t dormio-ressleepnet:py38-tf29 -f ml/ressleepnet.Dockerfile ml`.
Executar `ml/ressleepnet_inferencia.py` dentro da imagem, com
`upstream/` montado em leitura, passando `--demos` e um destino
local para os quatro controles.
No ambiente pinado do projeto, executar
`python ml/ressleepnet_boas.py <pasta-ressleepnet> <pasta-boas-exp03>`.
O script baixa e verifica a BOAS no host e usa um contêiner sem rede
para a inferência. As probabilidades por época ficam na pasta de execução
para retomada. O relatório usa somente resultados agregados.

### Resultados na BOAS

Foram avaliadas **36.541 épocas em 39 noites**. As 64 épocas sem estágio humano permaneceram fora da pontuação. As duas entradas do ResSleepNet e R+ foram comparadas nas mesmas épocas.

#### 3 classes

| Conjunto | κ (IC95%) | Δκ sobre R+ (IC95% pareado) | Vigília | NREM | REM |
| --- | --- | --- | ---: | ---: | ---: |
| R+ do EXP-03 | 0,2521 (0,2102 a 0,2988) |  | 64,8% | 50,8% | 53,7% |
| ResSleepNet, soma | 0,5863 (0,5026 a 0,6668) | 0,3342 (0,2734 a 0,3931) | 77,3% | 86,4% | 54,4% |
| ResSleepNet, tórax | 0,5318 (0,4349 a 0,6266) | 0,2797 (0,2106 a 0,3463) | 71,9% | 84,0% | 52,3% |

| Conjunto | κ por pessoa (mín., P25, mediana, P75, máx.) | Δκ individual (mín., mediana, máx.) |
| --- | --- | --- |
| R+ do EXP-03 | 0,0433 / 0,1694 / 0,2484 / 0,3310 / 0,6834 (39 pessoas) |  |
| ResSleepNet, soma | 0,1096 / 0,3194 / 0,6584 / 0,8087 / 0,8635 (39 pessoas) | −0,0194 / 0,3290 / 0,6280 |
| ResSleepNet, tórax | 0,0618 / 0,2907 / 0,6248 / 0,7989 / 0,8721 (39 pessoas) | −0,1521 / 0,2964 / 0,5946 |

Matrizes com estágios de referência nas linhas e predições nas colunas. A ordem é Vigília, NREM, REM.

| Conjunto | Vigília | NREM | REM |
| --- | --- | --- | --- |
| R+ do EXP-03 | 4007, 1033, 1143 | 4138, 12660, 8137 | 744, 1766, 2913 |
| ResSleepNet, soma | 4777, 1314, 92 | 2289, 21535, 1111 | 291, 2184, 2948 |
| ResSleepNet, tórax | 4445, 1612, 126 | 2726, 20944, 1265 | 420, 2166, 2837 |

#### 4 classes

| Conjunto | κ (IC95%) | Δκ sobre R+ (IC95% pareado) | Vigília | Leve | Profundo | REM |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| R+ do EXP-03 | 0,1940 (0,1599 a 0,2307) |  | 61,9% | 32,8% | 41,0% | 51,5% |
| ResSleepNet, soma | 0,4719 (0,4011 a 0,5384) | 0,2779 (0,2171 a 0,3336) | 77,5% | 72,7% | 45,5% | 54,5% |
| ResSleepNet, tórax | 0,4121 (0,3330 a 0,4891) | 0,2181 (0,1530 a 0,2826) | 72,3% | 68,5% | 41,4% | 52,5% |

| Conjunto | κ por pessoa (mín., P25, mediana, P75, máx.) | Δκ individual (mín., mediana, máx.) |
| --- | --- | --- |
| R+ do EXP-03 | 0,0288 / 0,1177 / 0,2131 / 0,2871 / 0,4952 (39 pessoas) |  |
| ResSleepNet, soma | 0,0082 / 0,2788 / 0,5351 / 0,6130 / 0,7721 (39 pessoas) | −0,2146 / 0,2120 / 0,6215 |
| ResSleepNet, tórax | 0,0061 / 0,2290 / 0,4597 / 0,6100 / 0,8098 (39 pessoas) | −0,2166 / 0,1915 / 0,6254 |

Matrizes com estágios de referência nas linhas e predições nas colunas. A ordem é Vigília, Leve, Profundo, REM.

| Conjunto | Vigília | Leve | Profundo | REM |
| --- | --- | --- | --- | --- |
| R+ do EXP-03 | 3827, 745, 562, 1049 | 3322, 7520, 5140, 6950 | 215, 661, 821, 306 | 692, 1206, 732, 2793 |
| ResSleepNet, soma | 4793, 1264, 33, 93 | 2298, 16664, 2914, 1056 | 26, 958, 912, 107 | 293, 2167, 7, 2956 |
| ResSleepNet, tórax | 4470, 1533, 49, 131 | 2726, 15701, 3303, 1202 | 57, 1001, 830, 115 | 424, 2132, 22, 2845 |

**Veredito.** Em três classes, a análise principal passou com κ de
0,5863 e sensibilidade de REM de 54,4%. O ganho sobre R+ foi
0,3342 (IC95% pareado 0,2734 a 0,3931). Em quatro classes, κ de 0,4719
ficou abaixo do mínimo de 0,60, apesar do ganho pareado de 0,2779.
A adaptação torácica também passou em três classes e ficou abaixo
do critério em quatro. Em quatro classes, a soma detectou 45,5%
das épocas de sono profundo, e 958 das 2.003 épocas dessa classe
foram chamadas de leve. Em três classes, 2.184 das 5.423 épocas REM
foram chamadas de NREM.

A melhora no mesmo canal, ao comparar a adaptação torácica com R+,
sustenta que o método anterior por época deixou informação respiratória
sem aproveitar. A comparação também muda a representação, o
pré-treinamento e o contexto temporal; a contribuição exclusiva de cada
mudança fica em aberto. O resultado sustenta investigar três classes na
cinta e seguir para o teste físico do acelerômetro, caso o autor aprove.
O desempenho varia entre pessoas e vale para a BOAS com as noites
selecionadas por REM, a montagem de cintas e estas regras de preparação.
O Moto E7 ainda precisa demonstrar o sinal na bancada e ser comparado
com PSG simultânea para validar estágios.

**Para o TCC.** Sustenta que, com cinta respiratória, um modelo
pré-treinado de noite inteira alcançou κ de 0,59 em três classes
numa base recrutada na população geral e passou no critério fixado
antes. O desempenho de estágios com o celular permanece sem validação
contra PSG.

## Fase 2 | Bancada de aceleração no Moto E7

**Coletor local.** A bancada do APK de testes, em `src/debug/`, captura
por toque o acelerômetro padrão a 20 ms nominais. Salva no armazenamento
privado de testes, exportável localmente pelo
autor, timestamp monotônico e os três eixos em m/s² com precisão de
`Float`. A análise registra resolução declarada, cobertura, taxa mediana,
dispersão dos intervalos e maior lacuna. A captura termina em cinco
minutos, ao bloquear, ao sair ou por ação explícita do autor. Usar o
relógio visual para início e cadência. Conferir o manifesto mesclado e o
APK de release para comprovar a ausência da bancada. Os arquivos ficam
no aparelho até a exportação por USB. A rodada física é feita pelo autor.
[Roteiro das seis sessões](BANCADA-ACELEROMETRO-EXP-04.md)

**Montagem 1.** Usar o Moto E7 sem carregador, tela para cima, sob o lençol
e sobre o colchão, a 20 cm à direita do tórax na altura do peito, eixo
longo paralelo ao tronco. Marcar posição, orientação e borda do lençol
para repeti-las. O autor é o único participante, em decúbito dorsal.
Ordem fixa de quatro sessões acordadas de cinco minutos a 12, 15, 15 e
12 rpm. Acrescentar cinco minutos de repouso espontâneo e cinco de
colchão vazio na mesma montagem. Deixar o bruto em
`dados-locais/exp-04/acelerometro/`, fora do Git. [Boiko et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC10256009/)
· [Gradl et al.](https://www5.cs.fau.de/Forschung/Publikationen/2013/Gradl13-SUU.pdf)

**Critério e entrega.** Aplicar as dez primeiras épocas, o eixo
perpendicular, a banda de 0,1 a 0,5 Hz e o teste de 6 dB contra
colchão vazio descritos acima. Janela com carimbo não monotônico,
lacuna interna > 100 ms ou cobertura < 95% conta como falha.
Exigir ≥ 8/10 em ±1 rpm em cada sessão guiada e no máximo 1/10
falso positivo no colchão vazio. Reportar cobertura, erros, máximo
por sessão e estado do controle. Se passar, demonstrar frequência
respiratória guiada nesta configuração. Se falhar, registrar taxa,
resolução e piso observado e encerrar a montagem avaliada. A
comparação de estágios continua dependendo de PSG simultânea.

**Repouso e figura.** O repouso é descritivo e fica fora do critério.
O autor conta respirações entre 01:00 e 02:00. O script relata, no
mesmo minuto, a estimativa espectral e a diferença para a contagem.
Após a coleta, executar
`python ml/exp04_acelerometro.py <pasta-local> --contagem-repouso <total>`.
As curvas filtradas de cada sessão ficam na subpasta local
`curvas-filtradas/`. A opção `--edf-boas` recebe o EDF e os metadados BIDS
da primeira noite elegível da fase 1, recuperados localmente para esta
comparação. Usar os primeiros cinco minutos da cinta e a sessão `12a`,
com a mesma banda. A figura agrega janelas de cada curva em segmentos
de dez segundos centrados no pico e padronizados pela própria amplitude.
As duas curvas agregadas ficam lado a lado no relatório, na mesma escala
de tempo. A figura para o TCC fica fora do repositório. A comparação
é visual e qualitativa. Amplitude em DP e
centralização por pico impedem interpretar o desenho como concordância
de amplitude, fase ou frequência entre os instrumentos. A figura com os
sinais reais depende das sessões físicas. Para gerar o PNG, usar
Matplotlib no ambiente de análise local.

**Verificação de software.** No emulador, a sessão completa guardou
15.000 amostras e terminou no limite de cinco minutos. O último
carimbo foi 299,988272 s. Bloquear a tela em outra sessão encerrou
a captura e salvou 329 amostras parciais, até 6,563368 s. A exportação
foi conferida via USB virtual. O verificador passou nos dois APKs e
acusou as sete verificações no controle que incluiu as bancadas no
release. A análise e o gráfico também foram exercitados com sinais
sintéticos. Esses testes conferem o software.

### Resultado da montagem 1 | Celular ao lado do peito

**Reprovada pelo critério fixado.** A aquisição foi válida, com taxa
mediana de 50,446 a 50,497 Hz entre sessões, maior lacuna de 0,020616 s
e cobertura de cerca de 99,9% nas janelas avaliadas. O controle vazio
teve dez janelas válidas.

| Sessão | Janelas aceitas | Critério |
| --- | --- | --- |
| 12a | 2/10 | ≥ 8/10 |
| 15a | 0/10 | ≥ 8/10 |
| 15b | 0/10 | ≥ 8/10 |
| 12b | 1/10 | ≥ 8/10 |
| Colchão vazio | 3/10 falsos positivos | ≤ 1/10 |

A frequência estimada se espalhou de cerca de 7 a 28 rpm nas guiadas
e de 8 a 30 rpm no vazio. O desvio-padrão (DP) filtrado nas outras
três guiadas ficou entre 1,4 e 1,8 mm/s², próximo de 1,5 mm/s² no
vazio. Em `12a`, um pico isolado elevou o DP da sessão inteira a
9,9 mm/s², com 30,8 mm/s² na quinta janela. As demais janelas dessa
sessão ficaram entre 1,1 e 2,5 mm/s². A dispersão das frequências
e o DP típico são compatíveis com ruído no nível do colchão vazio.
Nessa faixa, cair por acaso a ±1 rpm do alvo é da ordem de uma janela
em dez, compatível com as 3/40 janelas guiadas aceitas.

No repouso, a contagem manual está **não informada**. O valor
`contagem_autor: 0` no JSON é o valor gravado na ausência da
contagem. O repouso é descritivo e fica fora do critério. CSVs,
curvas filtradas e JSON ficam em
`dados-locais/exp-04/montagem-1-lado-do-peito/`, fora do Git.

### Montagem 2 | Celular sob as costas

O [protocolo da montagem 2](PROTOCOLO-MONTAGEM-2.md) foi fixado em
02/12/2026, antes das sessões. As seis sessões completas selecionadas
foram gravadas em 03/12, com o Moto E7 sobre o colchão e sob as costas.
A referência efetivamente usada foi o cronômetro de outro celular,
com 2 s de inspiração e 3 s de expiração a 12 rpm, e 2 s em cada
movimento a 15 rpm. A análise usou `python -I ml/exp04_acelerometro.py`
com `--contagem-repouso 18`, a partir de `repo-DormioSmart`.

**Reprovada pelo critério fixado.** As quatro guiadas ficaram abaixo
de 8/10 janelas aceitas. O colchão vazio teve dez janelas válidas e
ficou no limite de um falso positivo. Cada janela aceita nas guiadas
exige pico a ±1 rpm do alvo e margem ≥ 6 dB contra o vazio.

| Sessão | Janelas aceitas ou falsos positivos | Janelas com margem ≥ 6 dB | Margens das janelas aceitas (dB) | Taxa mediana (Hz) | Maior lacuna (ms) | Menor cobertura por janela |
| --- | --- | --- | --- | --- | --- | --- |
| 12a | 0/10 | 5/10 | — | 50,31 | 20,625 | 99,88% |
| 15a | 0/10 | 1/10 | — | 50,21 | 20,736 | 99,88% |
| 15b | 1/10 | 5/10 | 11,37 | 50,32 | 20,711 | 99,91% |
| 12b | 3/10 | 7/10 | 12,25 · 7,17 · 6,97 | 50,37 | 20,699 | 99,88% |
| Repouso | Descritivo | — | — | 50,44 | 20,650 | 99,90% |
| Colchão vazio | 1/10 falso positivo | 1/10 | 35,69 | 50,46 | 19,841 | 99,88% |

**Repouso.** No minuto de 01:00 a 02:00 o autor contou 18 a 19
respirações. A estimativa foi 14,5 rpm, diferença de −3,5 rpm
para a entrada de 18. O repouso fica fora do critério.

**Comparação descritiva.** O DP da curva filtrada por sessão inteira,
em mm/s², ficou entre 1,86 e 13,52 nas quatro guiadas da montagem 2 e
foi 16,36 no vazio. Na montagem 1, as guiadas tiveram DP de 1,42 a
9,86, incluindo o pico isolado de `12a`, e o vazio teve 1,48.

**Fase 2 encerrada nesta rodada.** O protocolo prevê duas montagens.
O Moto E7 sobre o colchão, nas duas posições testadas, não captou
a respiração guiada acima do ruído do colchão vazio pelo critério
fixado. O alcance do resultado se restringe ao celular e ao colchão
testados. Outros celulares, outros colchões, o MPU6050 do travesseiro
e o microfone ficam fora desse alcance.

Os seis CSVs, o JSON e as curvas filtradas ficam localmente em
`dados-locais/exp-04/montagem-2-sob-as-costas/`, sem junctions.

## Proposta da fase 2b | Hipnograma demonstrativo

**Estado.** A reprovação na fase 2 encerra a proposta nesta rodada.
A execução estava condicionada à aprovação na bancada, à resposta
sobre o uso do ResSleepNet e à aprovação própria do autor. O pedido de
permissão de 02/12 para a fase 1 continua pendente. Em caso de negativa,
retirar os resultados da fase 1 do relatório e do TCC, com registro no
diário.

**Captura.** Implementar um serviço em primeiro plano exclusivo da
versão de testes, iniciado por toque e identificado por notificação
persistente. Na posição aprovada, gravar uma noite do autor com a tela
apagada, sem o limite de cinco minutos. Guardar localmente timestamp
monotônico e três eixos a 50 Hz nominais, escritos em blocos recuperáveis
com duração e lacunas auditáveis. Encerrar por ação do autor, por
limite térmico ou por indisponibilidade de armazenamento, com motivo
registrado. Para oito horas, são 1,44 milhão de leituras; 8 bytes de
timestamp e 3 valores float32 somam cerca de **29 MB** antes de
cabeçalhos. Reservar **64 MB** para o arquivo e metadados da noite.

**Bateria.** Para oito horas fora da tomada, uma corrente média total
hipotética de 25 a 100 mA consumiria 200 a 800 mAh, ou 5% a 20% da
capacidade nominal de 4.000 mAh do Moto E7. Essa é uma estimativa de
planejamento. Antes da noite, medir uma hora com a tela apagada, registrar
carga, temperatura, taxa e lacunas e projetar o consumo com folga.
Na própria noite, registrar queda real, tempo e bytes. [Motorola](https://www.motorola.com.br/smartphone-moto-e7/p?idsku=1010)

**Conversão e demonstração local.** Derivar a curva pelo mesmo
eixo, checagem de relógio e filtro usados na fase 2. Adaptar a função
`preparar` da fase 1 para receber a taxa da origem e preservar o caminho
de entrada BOAS. Reusar grade de 1.024 amostras por 30 s
(34,133… Hz), limitação em três desvios, preenchimento e normalização
global. Fixar antes a regra para lacunas e manter a janela correspondente
como indisponível no gráfico quando houver sinal insuficiente. A entrada
do modelo cobre as primeiras 1.200 épocas completas, até dez horas.
Conservar o restante no arquivo local e informar a cobertura. Reusar
os pesos congelados, o executor isolado e o agrupamento vigília, NREM
e REM. Gerar uma figura offline intitulada **Demonstração não validada**.

**Plausibilidade e entrega.** Descrever ciclos ao longo da noite,
coincidência temporal com os agregados de movimento do próprio app,
reproduzidos localmente com seu núcleo, e o diário preenchido pelo
autor ao acordar. São comparações descritivas. Só uma PSG simultânea
permitiria medir acerto. O hipnograma fica fora da tela do app
(`ML-10`). Estimativa de trabalho de 2 a 4 dias para implementar e
conferir o coletor, mais uma noite e 1 a 2 dias para preparar e
documentar a demonstração, após as condições acima.
