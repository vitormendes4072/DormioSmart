#include <jni.h>

#include <cmath>

#include "audio.h"

extern "C" JNIEXPORT jfloat JNICALL
Java_app_dormiosmart_coleta_bancada_BancadaAudioNativo_nivel(
    JNIEnv* env, jclass, jobject buffer, jint amostras, jint taxa_hz) {
  if (!buffer || amostras < 0 ||
      env->GetDirectBufferCapacity(buffer) / static_cast<jlong>(sizeof(int16_t)) < amostras) {
    return NAN;
  }
  auto* pcm = static_cast<int16_t*>(env->GetDirectBufferAddress(buffer));
  return dormio::consumir_nivel_pcm16(pcm, amostras, taxa_hz > 0 ? taxa_hz : 0);
}

extern "C" JNIEXPORT jfloatArray JNICALL
Java_app_dormiosmart_coleta_bancada_BancadaAudioNativo_medidas(
    JNIEnv* env, jclass, jfloatArray niveis) {
  if (!niveis || env->GetArrayLength(niveis) != dormio::NIVEIS_POR_EPOCA_AUDIO) return nullptr;
  jfloat envelope[dormio::NIVEIS_POR_EPOCA_AUDIO];
  env->GetFloatArrayRegion(niveis, 0, dormio::NIVEIS_POR_EPOCA_AUDIO, envelope);
  if (env->ExceptionCheck()) return nullptr;
  const auto medidas = dormio::medir_epoca_de_audio(envelope, dormio::NIVEIS_POR_EPOCA_AUDIO);
  const jfloat campos[] = {
      static_cast<jfloat>(medidas.respiracao), medidas.respiracoes_por_minuto,
      medidas.cv_intervalos, static_cast<jfloat>(medidas.ronco),
      medidas.pausas_avaliadas ? 1.0f : 0.0f,
      static_cast<jfloat>(medidas.numero_de_pausas), medidas.duracao_das_pausas_s,
  };
  constexpr int total = sizeof(campos) / sizeof(campos[0]);
  jfloatArray resultado = env->NewFloatArray(total);
  if (resultado) env->SetFloatArrayRegion(resultado, 0, total, campos);
  return resultado;
}
