package app.dormiosmart.coleta.bancada;

import android.media.MediaRecorder.AudioSource;

import org.junit.Test;

import java.io.IOException;
import java.io.StringWriter;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.Assert.*;

public class BancadaAudioSessaoTest {
    @Test public void epocaUsaNiveisEExportaSomenteDadosDerivados() throws IOException {
        AtomicInteger chamadas = new AtomicInteger();
        BancadaAudioSessao sessao = new BancadaAudioSessao(niveis -> {
            assertEquals(1500, niveis.length);
            assertEquals(-120f, niveis[0], 0f);
            assertTrue(Float.isNaN(niveis[1]));
            assertEquals(-35f, niveis[1499], 0f);
            chamadas.incrementAndGet();
            return BancadaAudioSessao.Epoca.inconclusiva();
        });
        sessao.definirFonte(AudioSource.UNPROCESSED);
        assertTrue(sessao.registrar(-120f, AudioSource.MIC));
        assertTrue(sessao.registrar(Float.NaN, AudioSource.MIC));
        for (int i = 2; i < 1499; i++) assertTrue(sessao.registrar(-36f, AudioSource.MIC));
        assertEquals(0, chamadas.get());
        assertTrue(sessao.registrar(-35f, AudioSource.MIC));
        assertEquals(1, chamadas.get());
        sessao.encerrar();
        assertFalse(sessao.registrar(-19f, AudioSource.MIC));
        BancadaAudioSessao.Leitura leitura = sessao.leitura();
        assertEquals(1500, leitura.blocos);
        assertEquals(500, leitura.grafico.length);
        assertEquals(-35f, leitura.grafico[499], 0f);
        assertEquals(AudioSource.MIC, leitura.fonteAtiva);

        StringWriter destino = new StringWriter();
        sessao.escreverCsv(destino);
        String[] linhas = destino.toString().split("\n");
        assertEquals(1502, linhas.length);
        for (String linha : linhas) {
            assertEquals(11, linha.split(",", -1).length);
            assertFalse(linha.contains("NaN"));
            assertFalse(linha.contains("Infinity"));
        }
        assertEquals("nivel,0,-120.0,UNPROCESSED,MIC,,,,,,", linhas[1]);
        assertEquals("nivel,20,,UNPROCESSED,MIC,,,,,,", linhas[2]);
        assertEquals("epoca,30000,,UNPROCESSED,,INCONCLUSIVA,,,INCONCLUSIVO,,", linhas[1501]);
    }

    @Test public void limitaATrintaMinutosEExigeNovaSessao() {
        BancadaAudioSessao sessao = new BancadaAudioSessao(niveis -> BancadaAudioSessao.Epoca.inconclusiva());
        for (int i = 0; i < 89999; ++i) assertTrue(sessao.registrar(-30f, AudioSource.VOICE_RECOGNITION));
        assertFalse(sessao.registrar(-30f, AudioSource.VOICE_RECOGNITION));
        assertFalse(sessao.registrar(-30f, AudioSource.VOICE_RECOGNITION));
        assertEquals(90000, sessao.leitura().blocos);
        assertEquals(0, new BancadaAudioSessao(niveis -> BancadaAudioSessao.Epoca.inconclusiva()).leitura().blocos);
    }

    @Test public void mudancaDeFonteInvalidaEpoca() {
        BancadaAudioSessao sessao = new BancadaAudioSessao(niveis -> {
            throw new AssertionError("A época com fontes diferentes não deve ser analisada");
        });
        for (int i = 0; i < 1499; ++i) sessao.registrar(-35f, AudioSource.UNPROCESSED);
        sessao.registrar(-35f, AudioSource.VOICE_RECOGNITION);
        assertEquals(BancadaAudioSessao.Respiracao.INCONCLUSIVA, sessao.leitura().epoca.respiracao);
    }

    @Test(expected = IllegalStateException.class)
    public void exportaSomenteAposEncerrar() throws IOException {
        BancadaAudioSessao sessao = new BancadaAudioSessao(niveis -> BancadaAudioSessao.Epoca.inconclusiva());
        sessao.escreverCsv(new StringWriter());
    }
}
