#include "audio.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <type_traits>
#include <vector>

namespace {

using namespace dormio;
using Niveis = std::array<float, NIVEIS_POR_EPOCA_AUDIO>;
constexpr double DOIS_PI = 6.283185307179586;

static_assert(std::is_same<decltype(&consumir_nivel_pcm16),
                           float (*)(int16_t*, size_t, uint32_t)>::value,
              "O nível escalar é a única informação de saída do bloco PCM.");

void exigir(bool passou, const char* caso) {
  if (!passou) {
    std::fprintf(stderr, "FALHOU: %s\n", caso);
    std::exit(1);
  }
}

void testar_nivel() {
  std::array<int16_t, 322> memoria;
  memoria.fill(8192);
  int16_t* bloco = memoria.data() + 1;
  std::fill(bloco, bloco + 320, 0);
  bloco[0] = -32768;
  exigir(std::abs(consumir_nivel_pcm16(bloco, 320, 16000) + 25.0515) < 0.01, "RMS de impulso");
  exigir(std::all_of(bloco, bloco + 320, [](int16_t a) { return a == 0; }), "PCM zerado");
  exigir(memoria.front() == 8192 && memoria.back() == 8192, "limpeza limitada ao bloco");

  const float silencio = consumir_nivel_pcm16(bloco, 320, 16000);
  exigir(std::isfinite(silencio) && silencio == -120.0f, "silêncio finito no piso");
  std::array<int16_t, 960> bloco_48k;
  bloco_48k.fill(-32768);
  exigir(consumir_nivel_pcm16(bloco_48k.data(), bloco_48k.size(), 48000) == 0.0f, "taxa variável e escala cheia");
  exigir(std::all_of(bloco_48k.begin(), bloco_48k.end(), [](int16_t a) { return a == 0; }), "PCM a 48 kHz zerado");

  bloco[0] = 12345;
  exigir(std::isnan(consumir_nivel_pcm16(bloco, 319, 16000)) && bloco[0] == 0, "tamanho inválido e PCM zerado");
  bloco[0] = -2345;
  exigir(std::isnan(consumir_nivel_pcm16(bloco, 320, 16001)) && bloco[0] == 0, "taxa inválida e PCM zerado");
  exigir(std::isnan(consumir_nivel_pcm16(nullptr, 320, 16000)), "buffer nulo");
}

double ruido(uint32_t& estado) {
  estado = 1664525u * estado + 1013904223u;
  return (estado >> 8) / 8388608.0 - 1.0;
}

// A portadora e o ruído aditivo são duas sequências reproduzíveis. O ganho do
// ruído é calculado sobre a energia de ambas no PCM, antes da quantização.
template <typename Amplitude>
Niveis pcm_para_niveis(unsigned taxa, uint32_t semente, Amplitude amplitude_em) {
  Niveis niveis;
  std::vector<int16_t> bloco(taxa / BLOCOS_AUDIO_POR_SEGUNDO);
  std::array<double, NIVEIS_POR_EPOCA_AUDIO> amplitudes;
  for (size_t i = 0; i < niveis.size(); ++i) {
    amplitudes[i] = amplitude_em((i + 0.5) / BLOCOS_AUDIO_POR_SEGUNDO);
  }

  uint32_t portadora = semente;
  uint32_t aditivo = semente ^ 0x91C42AB7u;
  double energia_sinal = 0.0, energia_ruido = 0.0;
  for (double amplitude : amplitudes) {
    for (size_t i = 0; i < bloco.size(); ++i) {
      const double sinal = amplitude * ruido(portadora);
      const double r = ruido(aditivo);
      energia_sinal += sinal * sinal;
      energia_ruido += r * r;
    }
  }
  const double ganho_ruido = std::sqrt(energia_sinal / (10 * energia_ruido));
  portadora = semente;
  aditivo = semente ^ 0x91C42AB7u;
  for (size_t i = 0; i < niveis.size(); ++i) {
    for (int16_t& amostra : bloco) {
      const double sinal = amplitudes[i] * ruido(portadora);
      amostra = std::lround(sinal + ganho_ruido * ruido(aditivo));
    }
    niveis[i] = consumir_nivel_pcm16(bloco.data(), bloco.size(), taxa);
    exigir(std::isfinite(niveis[i]), "nível PCM finito");
    exigir(std::all_of(bloco.begin(), bloco.end(), [](int16_t a) { return a == 0; }),
           "PCM da época zerado");
  }
  return niveis;
}

void testar_pcm() {
  double maior_erro = 0.0;
  for (unsigned taxa : {16000u, 48000u}) {
    for (double esperado : {12.0, 15.0}) {
      for (uint32_t rodada = 0; rodada < 3; ++rodada) {
        const Niveis niveis = pcm_para_niveis(taxa, 17 + rodada * 131, [=](double t) {
          return 3300 * (1.0 + 0.66 * std::sin(DOIS_PI * (esperado / 60.0) * t + 0.2 + rodada * 1.9));
        });
        const MedidasDeAudio medida = medir_epoca_de_audio(niveis.data(), niveis.size());
        exigir(medida.respiracao == EstadoRespiracao::DETECTADA, "respiração detectada de PCM");
        const double erro = std::abs(medida.respiracoes_por_minuto - esperado);
        maior_erro = std::max(erro, maior_erro);
        std::printf("PCM %u Hz, %.0f rpm, rodada %u: %.3f rpm\n",
                    taxa, esperado, rodada + 1, medida.respiracoes_por_minuto);
        exigir(erro <= 1.0, "frequência de PCM dentro de 1 rpm");
      }
    }
  }
  std::printf("Maior erro das 12 épocas PCM: %.3f rpm\n", maior_erro);
}

Niveis envelope(double variacao_de_fase = 0.0) {
  Niveis niveis;
  for (size_t i = 0; i < niveis.size(); ++i) {
    const double t = i / 50.0;
    const double fase = DOIS_PI * t / 5.0 + variacao_de_fase * std::sin(DOIS_PI * t / 15.0);
    niveis[i] = -35.0 + 6.0 * std::sin(fase);
  }
  return niveis;
}

MedidasDeAudio medir(const Niveis& niveis) {
  return medir_epoca_de_audio(niveis.data(), niveis.size());
}

// No ciclo de 5 s, a inspiração ocupa 2 s e a expiração ocupa 3 s.
// As rajadas ficam no centro dessas fases. A 15 rpm preserva-se a razão 2:3.
double amplitude_com_dois_sons(double t, double rpm, double fase) {
  const double progresso = std::fmod(t * rpm / 60.0 + fase, 1.0);
  const double inspiracao = (progresso - 0.20) / 0.08;
  const double expiracao = (progresso - 0.70) / 0.10;
  return 900 + 5500 * std::exp(-0.5 * inspiracao * inspiracao)
             + 1700 * std::exp(-0.5 * expiracao * expiracao);
}

void testar_pcm_com_dois_sons() {
  unsigned dentro_da_tolerancia = 0;
  unsigned sem_regularidade = 0;
  for (unsigned taxa : {16000u, 48000u}) {
    for (double rpm : {12.0, 15.0}) {
      for (unsigned rodada = 0; rodada < 3; ++rodada) {
        const Niveis niveis = pcm_para_niveis(taxa, 31 + 67 * rodada, [=](double t) {
          return amplitude_com_dois_sons(t, rpm, 0.03 + 0.29 * rodada);
        });
        const MedidasDeAudio medidas = medir(niveis);
        const bool detectada = medidas.respiracao == EstadoRespiracao::DETECTADA;
        std::printf("PCM dois sons, %u Hz, %.0f rpm, rodada %u: %.3f rpm\n",
                    taxa, rpm, rodada + 1, medidas.respiracoes_por_minuto);
        if (detectada && std::abs(medidas.respiracoes_por_minuto - rpm) <= 1.0) {
          ++dentro_da_tolerancia;
        }
        if (std::isnan(medidas.cv_intervalos) && medidas.ronco == IndicioRonco::INCONCLUSIVO) {
          ++sem_regularidade;
        }
      }
    }
  }
  std::printf("PCM dois sons: %u de 12 épocas dentro da tolerância\n", dentro_da_tolerancia);
  exigir(dentro_da_tolerancia == 12, "frequência dos dois sons dentro de 1 rpm");
  exigir(sem_regularidade == 12, "dois sons deixam regularidade e ronco inconclusivos");
}

void testar_pico_isolado() {
  for (double rpm : {24.0, 30.0}) {
    const MedidasDeAudio medidas = medir(pcm_para_niveis(16000, 29, [=](double t) {
      return 3300 * (1.0 + 0.66 * std::sin(DOIS_PI * (rpm / 60.0) * t));
    }));
    if (rpm == 24.0) {
      exigir(medidas.respiracao == EstadoRespiracao::DETECTADA &&
             std::abs(medidas.respiracoes_por_minuto - rpm) <= 1.0,
             "pico isolado na banda não é dividido por dois");
    } else {
      exigir(medidas.respiracao == EstadoRespiracao::SEM_RESPIRACAO_DETECTAVEL,
             "pico isolado fora da banda não vira fundamental");
    }
  }
}

void testar_rajadas_aperiodicas() {
  for (uint32_t semente : {19u, 83u, 241u}) {
    uint32_t sorteio = semente;
    double inicio = 0.0;
    double fim = 0.0;
    const auto entre_0_e_1 = [&]() { return (1.0 + ruido(sorteio)) / 2; };
    inicio = entre_0_e_1();
    fim = inicio + 0.1 + 0.75 * entre_0_e_1();
    double ganho = 2000 + 3600 * entre_0_e_1();
    const Niveis niveis = pcm_para_niveis(16000, semente, [&](double t) {
      if (t >= fim) {
        inicio = fim + 0.1 + 2.5 * entre_0_e_1();
        fim = inicio + 0.1 + 0.75 * entre_0_e_1();
        ganho = 2000 + 3600 * entre_0_e_1();
      }
      // Rajadas sintéticas com começo e fim suaves, como um envelope de fala.
      if (t < inicio) return 950.0;
      const double janela = std::sin((DOIS_PI / 2.0) * (t - inicio) / (fim - inicio));
      return 950 + ganho * janela * janela;
    });
    exigir(medir(niveis).respiracao == EstadoRespiracao::SEM_RESPIRACAO_DETECTAVEL,
           "rajadas aperiódicas não viram respiração");
  }
}

void testar_envelope() {
  Niveis niveis = envelope();
  const MedidasDeAudio regular = medir(niveis);
  exigir(regular.respiracao == EstadoRespiracao::DETECTADA &&
         std::abs(regular.respiracoes_por_minuto - 12) <= 1.0, "envelope periódico");
  exigir(regular.cv_intervalos <= 0.03 && regular.pausas_avaliadas &&
         regular.numero_de_pausas == 0, "envelope regular sem pausas");
  const MedidasDeAudio irregular = medir(envelope(0.65));
  exigir(irregular.cv_intervalos >= 0.10, "envelope irregular");

  exigir(regular.ronco == IndicioRonco::SEM_INDICIO, "respiração simples sem indício de ronco");
  niveis[367] += 17.0f;
  exigir(medir(niveis).ronco == IndicioRonco::SEM_INDICIO, "ruído impulsivo não conta como rajada");
  for (size_t inicio : {365u, 615u, 865u})
    for (size_t i = inicio; i < inicio + 20; ++i) niveis[i] += 15.0f;
  exigir(medir(niveis).ronco == IndicioRonco::INDICIO, "rajadas recorrentes");

  niveis = envelope();
  std::fill(niveis.begin() + 500, niveis.begin() + 1000, -62.0f);
  const MedidasDeAudio pausa = medir(niveis);
  exigir(pausa.pausas_avaliadas && pausa.numero_de_pausas == 1 &&
         std::abs(pausa.duracao_das_pausas_s - 10) <= 0.5, "pausa acústica única de 10 s");
  niveis[730] = NAN;
  const MedidasDeAudio lacuna = medir(niveis);
  exigir(lacuna.respiracao == EstadoRespiracao::INCONCLUSIVA &&
         std::isnan(lacuna.respiracoes_por_minuto) && !lacuna.pausas_avaliadas,
         "lacuna não vira pausa ou frequência");
  exigir(medir_epoca_de_audio(niveis.data(), niveis.size() - 1).respiracao ==
         EstadoRespiracao::INCONCLUSIVA, "época incompleta");
}

void testar_sem_sinal() {
  Niveis niveis;
  niveis.fill(PISO_AUDIO_DBFS);
  for (uint32_t semente : {0u, 1u, 47u, 391u}) {
    if (semente)
      for (float& nivel : niveis) nivel = -35.0 + 3.0 * ruido(semente);
    const MedidasDeAudio m = medir(niveis);
    exigir(m.respiracao == EstadoRespiracao::SEM_RESPIRACAO_DETECTAVEL &&
           std::isnan(m.respiracoes_por_minuto) && std::isnan(m.cv_intervalos) &&
           m.ronco == IndicioRonco::INCONCLUSIVO && !m.pausas_avaliadas,
           "silêncio ou ruído branco sem frequência inventada");
  }
}

}  // namespace

int main() {
  testar_nivel();
  testar_pcm();
  testar_envelope();
  testar_sem_sinal();
  testar_pico_isolado();
  testar_rajadas_aperiodicas();
  testar_pcm_com_dois_sons();
  std::puts("Áudio: nível, descarte e medidas de época passaram.");
}
