package app.dormiosmart.coleta.bancada;

import java.nio.ByteBuffer;

final class BancadaAudioNativo {
    static {
        System.loadLibrary("dormio_audio_bancada");
    }

    private BancadaAudioNativo() {}

    static native float nivel(ByteBuffer pcm, int amostras, int taxaHz);
    private static native float[] medidas(float[] niveis);

    static BancadaAudioSessao.Epoca medir(float[] niveis) {
        float[] campos = medidas(niveis);
        return new BancadaAudioSessao.Epoca(
                BancadaAudioSessao.Respiracao.values()[(int) campos[0]], campos[1], campos[2],
                BancadaAudioSessao.Ronco.values()[(int) campos[3]], campos[4] == 1f,
                (int) campos[5], campos[6]);
    }
}
