package app.dormiosmart.coleta;

import android.annotation.SuppressLint;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioRecord;
import android.media.AudioRecordingConfiguration;
import android.media.AudioTimestamp;
import android.media.MediaRecorder.AudioSource;
import android.os.Build;
import android.os.SystemClock;

import java.nio.Buffer;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

final class CapturaRespiratoria {
    private static final int TAXA = 16000;
    private static final int AMOSTRAS = 320;
    private static final int BYTES = AMOSTRAS * Short.BYTES;
    private static final int BLOCOS = 1500;
    private static final long BLOCO_NS = 20_000_000L;

    interface Ouvinte {
        void epoca(long indice, String estado, Double rpm, String fonte);
        void encerrou();
    }

    private final AudioManager audio;
    private final Ouvinte ouvinte;
    private final Thread thread = new Thread(this::capturar, "dormio-microfone");
    private volatile boolean ativa = true;
    private volatile long origemNs = Long.MIN_VALUE;

    CapturaRespiratoria(AudioManager audio, Ouvinte ouvinte) {
        this.audio = audio;
        this.ouvinte = ouvinte;
    }

    void iniciar() { thread.start(); }
    void parar() { ativa = false; }
    void alinhar(long origemUs) { origemNs = origemUs * 1000L; }

    private void capturar() {
        ByteBuffer pcm = ByteBuffer.allocateDirect(BYTES).order(ByteOrder.nativeOrder());
        float[] niveis = new float[BLOCOS];
        AudioRecord gravador = null;
        try {
            int minimo = AudioRecord.getMinBufferSize(TAXA, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT);
            if (minimo <= 0) return;
            if ("true".equalsIgnoreCase(audio.getProperty(AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED))) {
                gravador = abrir(AudioSource.UNPROCESSED, minimo);
            }
            if (gravador == null) gravador = abrir(AudioSource.VOICE_RECOGNITION, minimo);
            if (gravador != null) ler(gravador, pcm, niveis);
        } catch (RuntimeException | LinkageError indisponivel) {
            // O serviço retira o aviso de microfone e mantém movimento.
        } finally {
            ativa = false;
            for (int i = 0; i < BYTES; ++i) pcm.put(i, (byte) 0);
            Arrays.fill(niveis, 0);
            try {
                if (gravador != null) gravador.release();
            } finally {
                ouvinte.encerrou();
            }
        }
    }

    @SuppressLint("MissingPermission") // Consentimento e permissão verificados antes de criar a captura.
    private AudioRecord abrir(int fonte, int minimo) {
        if (!ativa) return null;
        AudioRecord tentativa = null;
        boolean iniciou = false;
        try {
            tentativa = new AudioRecord.Builder().setAudioSource(fonte)
                    .setAudioFormat(new AudioFormat.Builder().setSampleRate(TAXA)
                            .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
                            .setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
                    .setBufferSizeInBytes(Math.max(minimo, BYTES * 8)).build();
            if (tentativa.getState() != AudioRecord.STATE_INITIALIZED || tentativa.getSampleRate() != TAXA
                    || tentativa.getChannelCount() != 1
                    || tentativa.getAudioFormat() != AudioFormat.ENCODING_PCM_16BIT || !ativa) return null;
            tentativa.startRecording();
            iniciou = tentativa.getRecordingState() == AudioRecord.RECORDSTATE_RECORDING;
            return iniciou ? tentativa : null;
        } catch (IllegalArgumentException | IllegalStateException | UnsupportedOperationException falha) {
            return null;
        } finally {
            if (!iniciou && tentativa != null) tentativa.release();
        }
    }

    private void ler(AudioRecord gravador, ByteBuffer pcm, float[] niveis) {
        AudioTimestamp relogio = new AudioTimestamp();
        FonteAcustica fonte = new FonteAcustica();
        long quadroZeroNs = Long.MIN_VALUE;
        long indiceAtual = -1;
        int blocosRecebidos = 0;
        boolean silenciada = false;
        int fonteReportada = -1;
        for (long bloco = 0; ativa; bloco++) {
            int bytes = preencher(gravador, pcm);
            if (!ativa || bytes != BYTES) return;
            float nivel = RespiracaoNativa.nivel(pcm);
            if (quadroZeroNs == Long.MIN_VALUE && gravador.getTimestamp(relogio, AudioTimestamp.TIMEBASE_BOOTTIME)
                    == AudioRecord.SUCCESS) {
                quadroZeroNs = relogio.nanoTime - relogio.framePosition * 1_000_000_000L / TAXA;
            }
            if (Build.VERSION.SDK_INT >= 29 && bloco % 10 == 0) {
                AudioRecordingConfiguration config = gravador.getActiveRecordingConfiguration();
                fonteReportada = config == null ? -1 : config.getAudioSource();
                silenciada = config != null && config.isClientSilenced();
            }
            long origem = origemNs;
            if (origem == Long.MIN_VALUE || quadroZeroNs == Long.MIN_VALUE) continue;
            long delta = quadroZeroNs + bloco * BLOCO_NS - origem;
            if (delta < 0) continue;
            long posicao = delta / BLOCO_NS;
            long indice = posicao / BLOCOS;
            if (indice != indiceAtual) {
                Arrays.fill(niveis, Float.NaN);
                indiceAtual = indice;
                blocosRecebidos = 0;
                fonte.concluirEpoca();
            }
            fonte.registrar(fonteReportada);
            int noPeriodo = (int) (posicao % BLOCOS);
            niveis[noPeriodo] = silenciada ? Float.NaN : nivel;
            blocosRecebidos++;
            if (noPeriodo == BLOCOS - 1 && ativa) {
                boolean troca = fonte.concluirEpoca();
                float[] resumo = (troca || blocosRecebidos != BLOCOS) ? null : RespiracaoNativa.medir(niveis);
                int estado = resumo == null ? 0 : (int) resumo[0];
                Double rpm = estado == 2 ? (double) resumo[1] : null;
                ouvinte.epoca(indice, estado == 2 ? "detectada" : estado == 1 ? "nao_detectada" : "inconclusiva",
                        rpm, troca ? "mista" : nomeDaFonte(fonte.ultima() < 0 ? gravador.getAudioSource() : fonte.ultima()));
            }
        }
    }

    private int preencher(AudioRecord gravador, ByteBuffer pcm) {
        int total = 0;
        long prazo = SystemClock.elapsedRealtime() + 500;
        while (total < BYTES && ativa && SystemClock.elapsedRealtime() < prazo) {
            ((Buffer) pcm).position(total);
            int lidos = gravador.read(pcm.slice(), BYTES - total, AudioRecord.READ_NON_BLOCKING);
            if (lidos < 0) break;
            if (lidos == 0) SystemClock.sleep(4);
            total += lidos;
        }
        return total;
    }

    private static String nomeDaFonte(int fonte) {
        switch (fonte) {
            case AudioSource.UNPROCESSED: return "UNPROCESSED";
            case AudioSource.VOICE_RECOGNITION: return "VOICE_RECOGNITION";
            case AudioSource.DEFAULT: return "DEFAULT";
            case AudioSource.MIC: return "MIC";
            default: return "outra";
        }
    }
}
