#!/bin/sh
# Usa o compilador e binutils do host Linux, os mesmos do job de firmware.
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
cxx=${CXX:-g++}
nm=${NM:-nm}
compilar() {
  "$cxx" -std=c++11 -O2 -Wall -Wextra -Werror -I. -c "$1" -o "$tmp/nivel.o"
  "$cxx" -std=c++11 -O2 -Wall -Wextra -Werror -I. testes/testes_audio.cpp \
    "$2" "$tmp/nivel.o" -o "$tmp/testes"
}
verificar_objeto() {
  "$nm" -P "$tmp/nivel.o" > "$tmp/simbolos"
  if awk '$2 ~ /^[bBcCdDgGsS]$/ { encontrado=1 } END { exit !encontrado }' "$tmp/simbolos"; then
    echo "estado gravável na rotina de nível"
    return 1
  fi
  if awk '$2 == "U" && $1 !~ /^(log10|fmax|_GLOBAL_OFFSET_TABLE_)$/ { encontrado=1 } END { exit !encontrado }' "$tmp/simbolos"; then
    echo "dependência externa imprevista na rotina de nível"
    return 1
  fi
}
substituir() {
  sed "s|$2|$3|" "$1" > "$4"
  if cmp -s "$1" "$4"; then
    echo "SABOTADOR QUEBRADO: $2"
    exit 1
  fi
}
reprovar_teste() {
  if "$tmp/testes" > "$tmp/saida" 2>&1 || ! grep -F "$1" "$tmp/saida"; then
    cat "$tmp/saida"
    echo "SABOTAGEM NÃO ACUSADA: $1"
    exit 1
  fi
}

compilar audio_nivel.cpp audio.cpp
verificar_objeto
if [ "${1:-}" = --objeto ]; then exit 0; fi
"$tmp/testes" > "$tmp/saida"

substituir audio_nivel.cpp 'energia += amostra \* amostra;' \
  'energia = std::fmax(energia, amostra * amostra * n);' "$tmp/nivel.cpp"
compilar "$tmp/nivel.cpp" audio.cpp
reprovar_teste 'RMS de impulso'

substituir audio_nivel.cpp 'n == taxa_hz / BLOCOS_AUDIO_POR_SEGUNDO' \
  'n == 16000 / BLOCOS_AUDIO_POR_SEGUNDO' "$tmp/nivel.cpp"
compilar "$tmp/nivel.cpp" audio.cpp
reprovar_teste 'taxa variável e escala cheia'

substituir audio_nivel.cpp 'destino\[i\] = 0;' '(void)destino;' "$tmp/nivel.cpp"
compilar "$tmp/nivel.cpp" audio.cpp
reprovar_teste 'PCM zerado'

substituir audio_nivel.cpp 'const double amostra = pcm\[i\];' \
  'static volatile int16_t copia[960]; copia[i % 960] = pcm[i]; const double amostra = copia[i % 960];' "$tmp/nivel.cpp"
compilar "$tmp/nivel.cpp" audio.cpp
if verificar_objeto; then
  echo "SABOTAGEM NÃO ACUSADA: cópia estática de PCM"
  exit 1
fi

substituir audio.cpp 'if (teto - piso < MODULACAO_MINIMA_DB) return medidas;' \
  'if (teto - piso < MODULACAO_MINIMA_DB) { medidas.respiracao = EstadoRespiracao::DETECTADA; return medidas; }' "$tmp/epoca.cpp"
compilar audio_nivel.cpp "$tmp/epoca.cpp"
reprovar_teste 'silêncio ou ruído branco sem frequência inventada'

substituir audio.cpp 'return {ciclo_com_harmonico, true};' \
  'return {2 * ciclo_com_harmonico, true};' "$tmp/epoca.cpp"
compilar audio_nivel.cpp "$tmp/epoca.cpp"
reprovar_teste 'frequência dos dois sons dentro de 1 rpm'
grep -E 'PCM dois sons, 16000 Hz, 12 rpm, rodada 1: 24[.]000 rpm' "$tmp/saida"

echo "Áudio: seis sabotagens acusadas."
