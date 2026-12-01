#include "audio.h"

#include <cmath>

namespace dormio {

float consumir_nivel_pcm16(int16_t* pcm, size_t n, uint32_t taxa_hz) {
  if (!pcm) return NAN;
  const bool formato_valido = taxa_hz > 0 &&
      taxa_hz % BLOCOS_AUDIO_POR_SEGUNDO == 0 &&
      n == taxa_hz / BLOCOS_AUDIO_POR_SEGUNDO;
  double energia = 0.0;
  // As escritas são observáveis mesmo quando o chamador nunca relê o buffer.
  volatile int16_t* destino = pcm;
  for (size_t i = 0; i < n; ++i) {
    if (formato_valido) {
      const double amostra = pcm[i];
      energia += amostra * amostra;
    }
    destino[i] = 0;
  }
  if (!formato_valido) return NAN;
  if (energia == 0.0) return PISO_AUDIO_DBFS;
  const double dbfs = 10.0 * std::log10(energia / (n * 32768.0 * 32768.0));
  return std::fmax(PISO_AUDIO_DBFS, dbfs);
}

}  // namespace dormio
