package app.dormiosmart.coleta.bancada;

import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.junit.Test;
import org.junit.runner.RunWith;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class BancadaAudioNativoTest {
    @Test public void consomeBufferDiretoELimpaDepoisDoRms() {
        ByteBuffer pcm = ByteBuffer.allocateDirect(640).order(ByteOrder.nativeOrder());
        pcm.putShort(0, Short.MIN_VALUE);
        assertEquals(-25.0515f, BancadaAudioNativo.nivel(pcm, 320, 16000), 0.01f);
        for (int i = 0; i < pcm.capacity(); ++i) assertEquals(0, pcm.get(i));
        assertEquals(-120f, BancadaAudioNativo.nivel(pcm, 320, 16000), 0f);
        pcm.putShort(0, (short) 2800);
        assertTrue(Float.isNaN(BancadaAudioNativo.nivel(pcm, 319, 16000)));
        assertEquals(0, pcm.getShort(0));
    }

    @Test public void recebeSomenteNiveisEDevolveEpocaComCamposNomeados() {
        float[] niveis = new float[1500];
        for (int i = 0; i < niveis.length; ++i) {
            niveis[i] = (float) (-35 + 6 * Math.sin(2 * Math.PI * i / 250));
        }
        BancadaAudioSessao.Epoca epoca = BancadaAudioNativo.medir(niveis);
        assertEquals(BancadaAudioSessao.Respiracao.DETECTADA, epoca.respiracao);
        assertEquals(12f, epoca.respiracoesPorMinuto, 1f);
        assertEquals(BancadaAudioSessao.Ronco.SEM_INDICIO, epoca.ronco);
        assertTrue(epoca.pausasAvaliadas);
        assertEquals(0, epoca.numeroDePausas);
        Arrays.fill(niveis, -120f);
        epoca = BancadaAudioNativo.medir(niveis);
        assertEquals(BancadaAudioSessao.Respiracao.SEM_RESPIRACAO_DETECTAVEL, epoca.respiracao);
        assertTrue(Float.isNaN(epoca.respiracoesPorMinuto));
    }
}
