# EXP-01 | Emenda 1: viabilidade do microfone INMP441 no travesseiro

Emenda registrada em 09/12/2026, antes de qualquer medição com o INMP441. A regra de decisão abaixo foi aprovada pelos autores em 09/12/2026. Item L3. O módulo foi comprado pelo autor em marketplace e ainda não chegou.

## Por que a emenda

Depois da banca de dezembro, os autores decidiram avaliar sensores de respiração para o travesseiro. A análise inicial favoreceu o disco piezoelétrico do [EXP-08](EXP-08-BANCADA-PIEZO.md) e deixava o microfone fora do produto por três objeções técnicas: abafamento pelo enchimento, custo de energia e privacidade. Os autores pediram que o microfone não fosse descartado por argumento. Esta emenda transforma as três objeções em perguntas medidas, com critério fixado antes. Os dois resultados possíveis, entrar ou ficar fora, vão para o TCC como estudo de viabilidade.

O ponto de partida é o portão 1 do EXP-01 já definido para o celular: metrônomo a 12 e 15 respirações por minuto e pelo menos 8 de 10 épocas dentro de ±1 resp/min do ritmo guiado, com os parâmetros do detector congelados. O núcleo de áudio compartilhado calcula o nível a cada 20 ms e descarta as amostras ([desenho de privacidade](LGPD-MICROFONE.md)).

## Etapas

| Etapa | Pergunta | Simulação | Ensaio | Critério |
|---|---|---|---|---|
| M1. Aferição do módulo | O módulo comprado é um INMP441 e funciona como a folha de dados diz? | | Ruído de fundo em silêncio e resposta a um tom de referência, comparados com a sensibilidade e a relação sinal-ruído da folha de dados | Ruído e sensibilidade dentro da tolerância da folha. Os valores da folha são **NÃO CONFERIDOS** e serão extraídos e registrados aqui antes da primeira medição |
| M2. Abafamento | Quanto o enchimento atenua o som da respiração? | Modelo de perda por transmissão em material poroso, por profundidade | Alto-falante na posição da cabeça com ruído rosa e uma gravação de respiração. INMP441 em 3 profundidades, na fronha e fora do travesseiro. Perda em dB por posição | Descritivo: alimenta M3 |
| M3. Detecção prevista | Com a atenuação medida, o detector ainda acha a respiração? | O núcleo com som sintético a 12 e 15 resp/min, varrendo a relação sinal-ruído até o mínimo para 8 de 10 épocas | | Previsão por posição, registrada antes de M4 |
| M4. Portão 1 no travesseiro | Capta a respiração guiada dentro do travesseiro? | | Protocolo do portão 1, no centro do travesseiro e na fronha, na mesma sessão que o celular e o EXP-08 | ≥ 8 de 10 épocas dentro de ±1 resp/min, com o detector congelado |
| M5. Energia | Quanto custa ouvir? | Modelo de energia com captura contínua, em janelas e só nas épocas paradas pelo acelerômetro | Corrente do ESP32 com o INMP441 capturando, medida com registrador independente | Algum cenário mantém a autonomia ≥ 72 h |
| M6. Privacidade | Algo além do nível sai do dispositivo? | | Teste do núcleo no ESP32: a única saída é o nível. Nada em rede, arquivo ou log. Bancada com o autor sozinho no quarto | Nenhuma amostra sai do processamento |

O mínimo de 72 h é a proposta do [estudo de energia](REQUISITOS-DISPOSITIVO.md#2-autonomia), ainda a confirmar pelos autores e pelo orientador. Se o mínimo mudar antes de M5, esta emenda registra o novo valor antes da medição.

## Regra de decisão

Aprovada pelos autores em 09/12/2026.

- **Entra no produto** se M1 passar, se M4 passar em pelo menos uma posição de produto (dentro do travesseiro ou na fronha) e se algum cenário de M5 mantiver a autonomia mínima.
- **Fica fora** nos outros casos, com o motivo medido: módulo, abafamento, detecção ou energia.
- Uma falha em M6 bloqueia o uso com qualquer pessoa além do autor até ser corrigida, independentemente das demais etapas.
- Mudança no detector depois de M3 exige sessões novas de M4.

## Alcance

O ensaio mede captação da respiração guiada de um participante acordado. Não mede estagiamento, ronco nem diagnóstico. O único participante é o autor. Dados de outras pessoas dependem da emenda do CEP, que segue com o autor.

## Ordem

1. Registrar esta emenda (esta PR).
2. Quando o módulo chegar: extrair os valores da folha de dados, registrá-los aqui e executar M1.
3. M2 e M3, e registrar a previsão por posição.
4. M4 junto com o EXP-08; M5 com o registrador de corrente; M6 no ESP32.
5. Decidir pela regra acima e registrar o resultado no diário e no TCC.
