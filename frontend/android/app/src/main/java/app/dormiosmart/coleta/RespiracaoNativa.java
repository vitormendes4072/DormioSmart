package app.dormiosmart.coleta;

import java.nio.ByteBuffer;

final class RespiracaoNativa {
    static { System.loadLibrary("dormio_nucleo"); }

    static native float nivel(ByteBuffer pcm);
    static native float[] medir(float[] niveis);
}
