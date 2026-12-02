#include <jni.h>
#include "audio.h"

extern "C" JNIEXPORT jfloat JNICALL
Java_app_dormiosmart_coleta_RespiracaoNativa_nivel(JNIEnv* env, jclass, jobject buffer) {
  return dormio::consumir_nivel_pcm16(
      static_cast<int16_t*>(env->GetDirectBufferAddress(buffer)),
      env->GetDirectBufferCapacity(buffer) / sizeof(int16_t), 16000);
}

extern "C" JNIEXPORT jfloatArray JNICALL
Java_app_dormiosmart_coleta_RespiracaoNativa_medir(JNIEnv* env, jclass, jfloatArray niveis) {
  if (env->GetArrayLength(niveis) != dormio::NIVEIS_POR_EPOCA_AUDIO) return nullptr;
  jfloat envelope[dormio::NIVEIS_POR_EPOCA_AUDIO];
  env->GetFloatArrayRegion(niveis, 0, dormio::NIVEIS_POR_EPOCA_AUDIO, envelope);
  if (env->ExceptionCheck()) return nullptr;
  const auto medida = dormio::medir_epoca_de_audio(envelope, dormio::NIVEIS_POR_EPOCA_AUDIO);
  const jfloat resumo[] = {static_cast<jfloat>(medida.respiracao), medida.respiracoes_por_minuto};
  jfloatArray saida = env->NewFloatArray(2);
  if (saida) env->SetFloatArrayRegion(saida, 0, 2, resumo);
  return saida;
}
