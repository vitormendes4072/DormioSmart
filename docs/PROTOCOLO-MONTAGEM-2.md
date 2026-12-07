# EXP-04, fase 2, montagem 2: celular sob as costas

Fixado em 02/12/2026, **antes** de qualquer sessão da montagem 2, depois da reprovação da montagem 1 (celular a 20 cm à direita do peito: 2, 0, 0 e 1 de 10 janelas guiadas aceitas; 3 falsos positivos no colchão vazio; DP filtrado de 1,4 a 1,8 mm/s² com respiração contra 1,5 no vazio).

## Motivação

Boiko et al. usaram um acelerômetro ADXL355 em suporte próprio sob o colchão. No sistema deles, a posição na altura do peito apresentou o menor erro de frequência respiratória entre as posições avaliadas. A montagem 2 toma essa posição como referência para testar o Moto E7 entre o lençol e as costas. [Boiko et al., *Sensors* 23(11), 5351, 2023, §3.3](https://pmc.ncbi.nlm.nih.gov/articles/PMC10256009/)

## Montagem (única mudança em relação à montagem 1)

- Moto E7 sobre o colchão e sob o lençol, **embaixo das costas, na altura do peito**, no centro, entre as escápulas.
- Tela para cima, voltada para as costas, com o lado comprido paralelo à coluna.
- O autor deita de costas sobre o celular e fica imóvel.
- **Colchão vazio:** o celular fica no mesmo lugar marcado, e o autor sai da cama.
- Ritmo por metrônomo em **outro aparelho**, porque a tela fica inacessível:
  - 12 resp/min = 24 batidas/min, alternando inspirar e expirar;
  - 15 resp/min = 30 batidas/min.

  O som do metrônomo vem de outro aparelho, longe da cama.

## Sessões, análise e critério

- APK, sessões (12a, 15a, 15b, 12b, repouso, vazio), ordem e duração.
- Script `ml/exp04_acelerometro.py` sem nenhuma alteração.
- Critério:
  - ≥ 8 de 10 janelas a ±1 rpm em cada sessão guiada;
  - ≤ 1 de 10 falsos positivos no vazio;
  - margem de 6 dB contra o vazio.
- **Repetições:** vale a última sessão completa de cada tipo, a regra do `copiar-sessoes-exp04.ps1`, escrito antes da montagem 1.
- **Desfecho:** se reprovar, a fase 2 é encerrada. Nenhuma terceira montagem nesta rodada.
