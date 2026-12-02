package app.dormiosmart.coleta.bancada;

import android.annotation.SuppressLint;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioRecord;
import android.media.AudioRecordingConfiguration;
import android.media.MediaRecorder.AudioSource;
import android.os.Build;
import android.os.PowerManager;
import android.os.SystemClock;

import java.nio.Buffer;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.atomic.AtomicReference;

final class BancadaAudioCaptura {
    static final int TAXA_HZ = 16000;
    static final int AMOSTRAS_POR_BLOCO = TAXA_HZ * BancadaAudioSessao.BLOCO_MS / 1000;
    private static final int BYTES_POR_BLOCO = AMOSTRAS_POR_BLOCO * Short.BYTES;
    private static final int BLOCOS_POR_CONSULTA_DE_FONTE = 10;
    private static final int ESPERA_MAXIMA_BLOCO_MS = 500;
    private static final int INTERVALO_DE_LEITURA_MS = 4;

    enum Fim { PEDIDO, LIMITE, INTERROMPIDA, INDISPONIVEL }

    interface AoEncerrar {
        void avisar(Fim motivo);
    }

    private final BancadaAudioSessao sessao;
    private final AudioManager audio;
    private final PowerManager energia;
    private final AoEncerrar aoEncerrar;
    private final AtomicReference<Fim> encerramento = new AtomicReference<>();

    BancadaAudioCaptura(BancadaAudioSessao sessao, AudioManager audio, PowerManager energia,
                        AoEncerrar aoEncerrar) {
        this.sessao = sessao;
        this.audio = audio;
        this.energia = energia;
        this.aoEncerrar = aoEncerrar;
    }

    void iniciar() {
        new Thread(this::capturar, "bancada-audio").start();
    }

    void parar(Fim motivo) {
        // A Activity sinaliza o fim. Toda operação do gravador ocorre na thread de captura.
        encerramento.compareAndSet(null, motivo);
    }

    private boolean ativa() {
        return encerramento.get() == null && energia.isInteractive();
    }

    private void capturar() {
        Fim fim = Fim.INDISPONIVEL;
        ByteBuffer pcm = ByteBuffer.allocateDirect(BYTES_POR_BLOCO).order(ByteOrder.nativeOrder());
        AudioRecord gravador = null;
        try {
            gravador = abrir();
            if (gravador != null) fim = lerBlocos(gravador, pcm);
        } catch (RuntimeException | LinkageError falha) {
            // Motivo genérico para a tela. Nenhum conteúdo da captura vai a log.
            fim = Fim.INTERROMPIDA;
        } finally {
            for (int i = 0; i < pcm.capacity(); ++i) pcm.put(i, (byte) 0);
            try {
                if (gravador != null) gravador.release();
            } finally {
                sessao.encerrar();
                Fim pedido = encerramento.get();
                aoEncerrar.avisar(pedido == null ? fim : pedido);
            }
        }
    }

    private AudioRecord abrir() {
        final int minimo = AudioRecord.getMinBufferSize(TAXA_HZ, AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT);
        if (minimo <= 0) return null;
        if ("true".equalsIgnoreCase(audio.getProperty(AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED))) {
            AudioRecord semProcessamento = tentarFonte(AudioSource.UNPROCESSED, minimo);
            if (semProcessamento != null) return semProcessamento;
        }
        return tentarFonte(AudioSource.VOICE_RECOGNITION, minimo);
    }

    @SuppressLint("MissingPermission") // A Activity verifica RECORD_AUDIO no toque de início.
    private AudioRecord tentarFonte(int fonte, int minimo) {
        if (!ativa()) return null;
        AudioRecord tentativa = null;
        boolean iniciou = false;
        try {
            tentativa = new AudioRecord.Builder().setAudioSource(fonte)
                    .setAudioFormat(new AudioFormat.Builder().setSampleRate(TAXA_HZ)
                            .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
                            .setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
                    .setBufferSizeInBytes(Math.max(minimo, 4 * BYTES_POR_BLOCO))
                    .build();
            if (tentativa.getState() != AudioRecord.STATE_INITIALIZED
                    || tentativa.getSampleRate() != TAXA_HZ || tentativa.getChannelCount() != 1
                    || tentativa.getAudioFormat() != AudioFormat.ENCODING_PCM_16BIT
                    || !ativa()) return null;
            tentativa.startRecording();
            if (tentativa.getRecordingState() != AudioRecord.RECORDSTATE_RECORDING) return null;
            sessao.definirFonte(tentativa.getAudioSource());
            iniciou = true;
            return tentativa;
        } catch (IllegalArgumentException | IllegalStateException | UnsupportedOperationException falha) {
            return null;
        } finally {
            if (tentativa != null && !iniciou) tentativa.release();
        }
    }

    private Fim lerBlocos(AudioRecord gravador, ByteBuffer pcm) {
        int fonteAtiva = BancadaAudioSessao.FONTE_NAO_INFORMADA;
        boolean silenciada = false;
        final long limite = SystemClock.elapsedRealtime() + BancadaAudioSessao.LIMITE_MS;
        for (int bloco = 0; ativa(); ++bloco) {
            if (SystemClock.elapsedRealtime() >= limite) return Fim.LIMITE;
            if (Build.VERSION.SDK_INT >= 29 && bloco % BLOCOS_POR_CONSULTA_DE_FONTE == 0) {
                AudioRecordingConfiguration config = gravador.getActiveRecordingConfiguration();
                fonteAtiva = config == null ? BancadaAudioSessao.FONTE_NAO_INFORMADA : config.getAudioSource();
                silenciada = config != null && config.isClientSilenced();
            }
            int bytes = preencherBloco(gravador, pcm, limite);
            final float nivel = bytes == 0 ? Float.NaN
                    : BancadaAudioNativo.nivel(pcm, bytes / Short.BYTES, TAXA_HZ);
            if (!ativa()) break;
            if (SystemClock.elapsedRealtime() >= limite) return Fim.LIMITE;
            if (bytes != BYTES_POR_BLOCO) {
                sessao.registrar(Float.NaN, fonteAtiva);
                return Fim.INTERROMPIDA;
            }
            if (!sessao.registrar(silenciada ? Float.NaN : nivel, fonteAtiva)) return Fim.LIMITE;
        }
        return Fim.PEDIDO;
    }

    private int preencherBloco(AudioRecord gravador, ByteBuffer pcm, long limite) {
        int total = 0;
        final long prazo = Math.min(limite, SystemClock.elapsedRealtime() + ESPERA_MAXIMA_BLOCO_MS);
        while (total < BYTES_POR_BLOCO && ativa() && SystemClock.elapsedRealtime() < prazo) {
            // AudioRecord escreve desde o início da vista. Uma vista do restante
            // permite completar o bloco sem fazer uma segunda cópia de PCM.
            ((Buffer) pcm).position(total);
            ByteBuffer destino = total == 0 ? pcm : pcm.slice();
            int recebidos = gravador.read(destino, BYTES_POR_BLOCO - total, AudioRecord.READ_NON_BLOCKING);
            if (recebidos < 0) break;
            if (recebidos == 0) SystemClock.sleep(INTERVALO_DE_LEITURA_MS);
            total += recebidos;
        }
        return total;
    }
}
