// Ponte do EXP-03 para o núcleo congelado. PCM e níveis trafegam em memória.
#include "audio.h"

#include <array>
#include <cstdio>

int main() {
  constexpr unsigned taxa = 16000;
  constexpr unsigned por_bloco = taxa / dormio::BLOCOS_AUDIO_POR_SEGUNDO;
  constexpr unsigned blocos = dormio::NIVEIS_POR_EPOCA_AUDIO;
  std::array<int16_t, por_bloco * blocos> pcm{};
  std::array<float, blocos + 2> saida{};

  while (true) {
    const auto lidas = std::fread(pcm.data(), sizeof(pcm[0]), pcm.size(), stdin);
    if (lidas == 0 && std::feof(stdin)) return 0;
    if (lidas != pcm.size()) return 1;
    for (unsigned i = 0; i < blocos; ++i) {
      saida[i] = dormio::consumir_nivel_pcm16(pcm.data() + i * por_bloco, por_bloco, taxa);
    }
    const auto medidas = dormio::medir_epoca_de_audio(saida.data(), blocos);
    saida[blocos] = static_cast<float>(medidas.respiracao);
    saida[blocos + 1] = medidas.respiracoes_por_minuto;
    if (std::fwrite(saida.data(), sizeof(saida[0]), saida.size(), stdout) != saida.size()) return 2;
    if (std::fflush(stdout) != 0) return 2;
  }
}
