#include "audio.h"

#include <algorithm>
#include <cmath>

namespace dormio {
namespace {

constexpr int TAXA_ENVELOPE = 10;
constexpr int PASSO_ENVELOPE = BLOCOS_AUDIO_POR_SEGUNDO / TAXA_ENVELOPE;
constexpr int N_ENVELOPE = NIVEIS_POR_EPOCA_AUDIO / PASSO_ENVELOPE;
constexpr int PASSO_MINIMO = 25;  // 0,40 Hz.
constexpr int PASSO_MAXIMO = 67;  // 0,15 Hz.
constexpr int PAUSA_MINIMA = 10 * TAXA_ENVELOPE;
constexpr double DOIS_PI = 6.283185307179586;
constexpr float MODULACAO_MINIMA_DB = 4.0f;

struct Picos {
  int posicoes[1 + N_ENVELOPE / PASSO_MINIMO];
  int total;
};

Picos localizar_picos(const float* envelope, int inicio, int fim, float limiar) {
  Picos picos = {};
  for (int i = inicio + 1; i + 1 < fim; ++i) {
    if (envelope[i] < limiar || envelope[i] < envelope[i - 1] ||
        envelope[i] <= envelope[i + 1]) continue;
    if (!picos.total || i - picos.posicoes[picos.total - 1] >= PASSO_MINIMO) {
      picos.posicoes[picos.total++] = i;
    } else if (envelope[i] > envelope[picos.posicoes[picos.total - 1]]) {
      picos.posicoes[picos.total - 1] = i;
    }
  }
  return picos;
}

bool tem_ciclo(const Picos& picos) {
  for (int i = 1; i < picos.total; ++i) {
    if (picos.posicoes[i] - picos.posicoes[i - 1] <= PASSO_MAXIMO) return true;
  }
  return false;
}

float regularidade(const Picos& picos) {
  if (picos.total < 4) return NAN;
  double soma = 0.0, quadrados = 0.0;
  for (int i = 1; i < picos.total; ++i) {
    const int intervalo = picos.posicoes[i] - picos.posicoes[i - 1];
    if (intervalo > PASSO_MAXIMO) return NAN;
    soma += intervalo;
    quadrados += intervalo * intervalo;
  }
  const double media = soma / (picos.total - 1);
  return std::sqrt(std::fmax(0.0, quadrados / (picos.total - 1) - media * media)) / media;
}

// Fração de energia explicada pela melhor senoide nessa frequência. Retira a
// média das bases e resolve o ajuste de seno e cosseno em conjunto.
double potencia(const float* sinal, double energia, double hz) {
  const double passo = DOIS_PI * hz / TAXA_ENVELOPE;
  const double cs = std::cos(passo), sn = std::sin(passo);
  double c = 1.0, s = 0.0;
  double soma_c = 0.0, soma_s = 0.0, cc = 0.0, ss = 0.0, sc = 0.0;
  double yc = 0.0, ys = 0.0;
  for (int i = 0; i < N_ENVELOPE; ++i) {
    soma_c += c;
    soma_s += s;
    cc += c * c;
    ss += s * s;
    sc += s * c;
    yc += sinal[i] * c;
    ys += sinal[i] * s;
    const double proximo_c = c * cs - s * sn;
    s = s * cs + c * sn;
    c = proximo_c;
  }
  cc -= soma_c * soma_c / N_ENVELOPE;
  ss -= soma_s * soma_s / N_ENVELOPE;
  sc -= soma_s * soma_c / N_ENVELOPE;
  const double determinante = cc * ss - sc * sc;
  return (ss * yc * yc + cc * ys * ys - 2 * sc * yc * ys) / (determinante * energia);
}

double correlacao(const float* sinal, int atraso) {
  double produto = 0.0, a2 = 0.0, b2 = 0.0;
  for (int i = atraso; i < N_ENVELOPE; ++i) {
    const double a = sinal[i], b = sinal[i - atraso];
    produto += a * b;
    a2 += a * a;
    b2 += b * b;
  }
  return a2 > 0 && b2 > 0 ? produto / std::sqrt(a2 * b2) : 0.0;
}

float estimar_frequencia(const float* envelope) {
  float sinal[N_ENVELOPE];
  double soma = 0.0, produto = 0.0, indice2 = 0.0, energia = 0.0;
  const double meio = (N_ENVELOPE - 1) / 2.0;
  for (int i = 0; i < N_ENVELOPE; ++i) {
    const double x = i - meio;
    soma += envelope[i];
    produto += x * envelope[i];
    indice2 += x * x;
  }
  for (int i = 0; i < N_ENVELOPE; ++i) {
    sinal[i] = envelope[i] - soma / N_ENVELOPE - (i - meio) * produto / indice2;
    energia += sinal[i] * static_cast<double>(sinal[i]);
  }
  if (energia < N_ENVELOPE * 0.25) return NAN;

  constexpr double INICIO_HZ = 0.15;
  constexpr double PASSO_HZ = 0.01;
  constexpr int PONTOS = 26;
  double espectro[PONTOS];
  int melhor = 0;
  for (int i = 0; i < PONTOS; ++i) {
    espectro[i] = potencia(sinal, energia, INICIO_HZ + i * PASSO_HZ);
    if (espectro[i] > espectro[melhor]) melhor = i;
  }
  if (espectro[melhor] < 0.45) return NAN;
  for (int i = 0; i < PONTOS; ++i) {
    if (std::abs(i - melhor) >= 6 && espectro[i] > 0.6 * espectro[melhor]) return NAN;
  }
  double hz = INICIO_HZ + melhor * PASSO_HZ;
  if (melhor > 0 && melhor + 1 < PONTOS) {
    const double esq = espectro[melhor - 1], centro = espectro[melhor];
    const double dir = espectro[melhor + 1];
    const double curvatura = esq - 2 * centro + dir;
    if (curvatura < 0) hz += 0.5 * PASSO_HZ * (esq - dir) / curvatura;
  }
  const int periodo = std::lround(TAXA_ENVELOPE / hz);
  if (correlacao(sinal, periodo) < 0.45) return NAN;
  return hz * 60.0;
}

bool perto_do_piso(const float* niveis, int bloco, float piso) {
  float soma = 0.0f;
  for (int i = 0; i < PASSO_ENVELOPE; ++i) soma += niveis[bloco * PASSO_ENVELOPE + i];
  return soma <= PASSO_ENVELOPE * (piso + 3.0f);
}

bool detectar_pausas(const float* niveis, const float* envelope, float piso,
                     unsigned& numero, float& duracao) {
  bool houve_trecho_inconclusivo = false;
  for (int inicio = 0; inicio < N_ENVELOPE;) {
    if (!perto_do_piso(niveis, inicio, piso)) {
      ++inicio;
      continue;
    }
    int fim = inicio + 1;
    while (fim < N_ENVELOPE && perto_do_piso(niveis, fim, piso)) ++fim;
    if (fim - inicio >= PAUSA_MINIMA) {
      const float limiar = piso + 6.0f;
      if (tem_ciclo(localizar_picos(envelope, 0, inicio, limiar)) &&
          tem_ciclo(localizar_picos(envelope, fim, N_ENVELOPE, limiar))) {
        ++numero;
        duracao += (fim - inicio) / static_cast<float>(TAXA_ENVELOPE);
      } else {
        houve_trecho_inconclusivo = true;
      }
    }
    inicio = fim;
  }
  return houve_trecho_inconclusivo;
}

IndicioRonco detectar_rajadas(const float* niveis, const float* envelope, const Picos& picos) {
  // Uma referência mais lenta que a rajada preserva o contraste de 200 ms a 1 s.
  float referencia[N_ENVELOPE];
  for (int i = 0; i < N_ENVELOPE; ++i) {
    const int inicio = std::max(0, i - 10), fim = std::min(N_ENVELOPE, i + 11);
    float soma = 0.0f;
    for (int j = inicio; j < fim; ++j) soma += envelope[j];
    referencia[i] = soma / (fim - inicio);
  }

  unsigned ciclos_com_rajada = 0;
  int ultimo_ciclo = 0;
  int ciclo = 1;
  int consecutivos = 0;
  for (unsigned i = 0; i <= NIVEIS_POR_EPOCA_AUDIO; ++i) {
    if (i < NIVEIS_POR_EPOCA_AUDIO &&
        niveis[i] >= referencia[i / PASSO_ENVELOPE] + 6.0f) {
      ++consecutivos;
      continue;
    }
    if (consecutivos >= 10 && consecutivos <= 50) {
      const int meio = (i - consecutivos / 2) / PASSO_ENVELOPE;
      while (ciclo < picos.total && meio >= picos.posicoes[ciclo]) ++ciclo;
      if (ciclo < picos.total && meio >= picos.posicoes[ciclo - 1] && ciclo != ultimo_ciclo) {
        ++ciclos_com_rajada;
        ultimo_ciclo = ciclo;
      }
    }
    consecutivos = 0;
  }
  return ciclos_com_rajada >= 2 ? IndicioRonco::INDICIO : IndicioRonco::SEM_INDICIO;
}

}  // namespace

MedidasDeAudio medir_epoca_de_audio(const float* niveis_dbfs, size_t n) {
  MedidasDeAudio medidas = {EstadoRespiracao::INCONCLUSIVA, NAN, NAN,
                          IndicioRonco::INCONCLUSIVO, false, 0, 0.0f};
  if (!niveis_dbfs || n != NIVEIS_POR_EPOCA_AUDIO) return medidas;
  for (size_t i = 0; i < n; ++i) {
    if (!std::isfinite(niveis_dbfs[i]) ||
        niveis_dbfs[i] < PISO_AUDIO_DBFS || niveis_dbfs[i] > 0) return medidas;
  }
  float envelope[N_ENVELOPE];
  float piso = 0.0f, teto = PISO_AUDIO_DBFS;
  for (int i = 0; i < N_ENVELOPE; ++i) {
    // Média centrada de até meio segundo antes de reduzir de 50 para 10 Hz.
    const int centro = i * PASSO_ENVELOPE + PASSO_ENVELOPE / 2;
    const int inicio = std::max(0, centro - 12);
    const int fim = std::min(static_cast<int>(n), centro + 13);
    float soma = 0.0f;
    for (int j = inicio; j < fim; ++j) soma += niveis_dbfs[j];
    envelope[i] = soma / (fim - inicio);
    piso = std::fmin(piso, envelope[i]);
    teto = std::fmax(teto, envelope[i]);
  }
  medidas.respiracao = EstadoRespiracao::SEM_RESPIRACAO_DETECTAVEL;
  if (teto - piso < MODULACAO_MINIMA_DB) return medidas;

  const bool trecho_inconclusivo = detectar_pausas(
      niveis_dbfs, envelope, piso, medidas.numero_de_pausas, medidas.duracao_das_pausas_s);
  medidas.pausas_avaliadas = medidas.numero_de_pausas > 0;
  const float frequencia = estimar_frequencia(envelope);
  if (!std::isfinite(frequencia)) return medidas;

  medidas.respiracao = EstadoRespiracao::DETECTADA;
  medidas.respiracoes_por_minuto = frequencia;
  medidas.pausas_avaliadas = medidas.pausas_avaliadas || !trecho_inconclusivo;
  if (medidas.numero_de_pausas || trecho_inconclusivo) return medidas;

  const Picos picos = localizar_picos(envelope, 0, N_ENVELOPE, piso + (teto - piso) * 0.4f);
  medidas.cv_intervalos = regularidade(picos);
  if (std::isfinite(medidas.cv_intervalos))
    medidas.ronco = detectar_rajadas(niveis_dbfs, envelope, picos);
  return medidas;
}

}  // namespace dormio
