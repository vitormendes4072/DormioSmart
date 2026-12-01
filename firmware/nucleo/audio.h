#ifndef DORMIO_NUCLEO_AUDIO_H
#define DORMIO_NUCLEO_AUDIO_H

#include <stddef.h>
#include <stdint.h>

namespace dormio {

constexpr unsigned BLOCOS_AUDIO_POR_SEGUNDO = 50;
constexpr unsigned NIVEIS_POR_EPOCA_AUDIO = 30 * BLOCOS_AUDIO_POR_SEGUNDO;
constexpr float PISO_AUDIO_DBFS = -120.0f;

enum class EstadoRespiracao { INCONCLUSIVA, SEM_RESPIRACAO_DETECTAVEL, DETECTADA };
enum class IndicioRonco { INCONCLUSIVO, SEM_INDICIO, INDICIO };

struct MedidasDeAudio {
  EstadoRespiracao respiracao;
  float respiracoes_por_minuto;  // NaN se ausente.
  float cv_intervalos;           // Desvio padrão populacional / média. NaN se ausente.
  IndicioRonco ronco;
  bool pausas_avaliadas;
  unsigned numero_de_pausas;
  float duracao_das_pausas_s;
};

// Consome um bloco de 20 ms de PCM16. Zera as n amostras do buffer do chamador
// inclusive se o formato for inválido. A única informação devolvida é o nível
// RMS, limitado ao piso acima. Ponteiro nulo, tamanho ou taxa inválidos: NaN.
// A taxa deve permitir um número inteiro de amostras por bloco (taxa / 50).
float consumir_nivel_pcm16(int16_t* pcm, size_t n, uint32_t taxa_hz);

// Recebe uma época inteira, em ordem, a 50 níveis por segundo. Use NaN para
// uma lacuna: uma época com lacunas fica inconclusiva. As pausas são acústicas.
MedidasDeAudio medir_epoca_de_audio(const float* niveis_dbfs, size_t n);

}  // namespace dormio

#endif  // DORMIO_NUCLEO_AUDIO_H
