package app.dormiosmart.coleta.bancada;

import android.media.MediaRecorder.AudioSource;

import java.io.IOException;
import java.io.Writer;
import java.util.Arrays;

/** Guarda apenas níveis e resultados derivados. Uma sessão dura no máximo 30 min. */
final class BancadaAudioSessao {
    static final int BLOCO_MS = 20;
    static final int EPOCA_BLOCOS = 1500;
    static final int LIMITE_MS = 30 * 60 * 1000;
    static final int LIMITE_BLOCOS = LIMITE_MS / BLOCO_MS;
    static final int FONTE_NAO_INFORMADA = -1;
    private static final int GRAFICO_BLOCOS = 500;

    enum Respiracao { INCONCLUSIVA, SEM_RESPIRACAO_DETECTAVEL, DETECTADA }
    enum Ronco { INCONCLUSIVO, SEM_INDICIO, INDICIO }

    interface Medidor {
        Epoca medir(float[] niveis);
    }

    static final class Epoca {
        final Respiracao respiracao;
        final float respiracoesPorMinuto;
        final float cvIntervalos;
        final Ronco ronco;
        final boolean pausasAvaliadas;
        final int numeroDePausas;
        final float duracaoDasPausas;

        Epoca(Respiracao respiracao, float respiracoesPorMinuto, float cvIntervalos,
              Ronco ronco, boolean pausasAvaliadas, int numeroDePausas, float duracaoDasPausas) {
            this.respiracao = respiracao;
            this.respiracoesPorMinuto = respiracoesPorMinuto;
            this.cvIntervalos = cvIntervalos;
            this.ronco = ronco;
            this.pausasAvaliadas = pausasAvaliadas;
            this.numeroDePausas = numeroDePausas;
            this.duracaoDasPausas = duracaoDasPausas;
        }

        static Epoca inconclusiva() {
            return new Epoca(Respiracao.INCONCLUSIVA, Float.NaN, Float.NaN, Ronco.INCONCLUSIVO,
                    false, 0, 0f);
        }
    }

    static final class Leitura {
        final int blocos;
        final float[] grafico;
        final Epoca epoca;
        final int fonteEscolhida;
        final int fonteAtiva;

        Leitura(int blocos, float[] grafico, Epoca epoca, int fonteEscolhida, int fonteAtiva) {
            this.blocos = blocos;
            this.grafico = grafico;
            this.epoca = epoca;
            this.fonteEscolhida = fonteEscolhida;
            this.fonteAtiva = fonteAtiva;
        }
    }

    private final float[] niveis = new float[LIMITE_BLOCOS];
    private final int[] fontesAtivas = new int[LIMITE_BLOCOS];
    private final Epoca[] epocas = new Epoca[LIMITE_BLOCOS / EPOCA_BLOCOS];
    private final Medidor medidor;
    private int blocos;
    private int fonteEscolhida = FONTE_NAO_INFORMADA;
    private boolean encerrada;

    BancadaAudioSessao(Medidor medidor) {
        this.medidor = medidor;
    }

    synchronized void definirFonte(int fonte) {
        fonteEscolhida = fonte;
    }

    synchronized boolean registrar(float nivel, int fonteAtiva) {
        if (encerrada || blocos == LIMITE_BLOCOS) return false;
        niveis[blocos] = Float.isFinite(nivel) ? nivel : Float.NaN;
        fontesAtivas[blocos++] = fonteAtiva;
        if (blocos % EPOCA_BLOCOS == 0) {
            int epoca = blocos / EPOCA_BLOCOS - 1;
            if (fonteMudou(blocos - EPOCA_BLOCOS)) {
                epocas[epoca] = Epoca.inconclusiva();
            } else {
                epocas[epoca] = medidor.medir(Arrays.copyOfRange(niveis, blocos - EPOCA_BLOCOS, blocos));
            }
        }
        return blocos < LIMITE_BLOCOS;
    }

    private boolean fonteMudou(int inicio) {
        app.dormiosmart.coleta.FonteAcustica fonte = new app.dormiosmart.coleta.FonteAcustica();
        for (int i = inicio; i < blocos; ++i) fonte.registrar(fontesAtivas[i]);
        return fonte.concluirEpoca();
    }

    synchronized void encerrar() {
        encerrada = true;
    }

    synchronized Leitura leitura() {
        int completas = blocos / EPOCA_BLOCOS;
        int fonteAtiva = blocos == 0 ? FONTE_NAO_INFORMADA : fontesAtivas[blocos - 1];
        return new Leitura(blocos, Arrays.copyOfRange(niveis, Math.max(0, blocos - GRAFICO_BLOCOS), blocos),
                completas == 0 ? null : epocas[completas - 1], fonteEscolhida, fonteAtiva);
    }

    void escreverCsv(Writer destino) throws IOException {
        synchronized (this) {
            if (!encerrada) throw new IllegalStateException("Sessão ainda ativa");
        }
        destino.write("tipo,tempo_ms,nivel_dbfs,fonte_escolhida,fonte_ativa,estado_respiracao,"
                + "respiracoes_min,cv_intervalos,ronco,contagem_pausas,duracao_pausas_s\n");
        for (int i = 0; i < blocos; ++i) {
            destino.write("nivel," + (i * BLOCO_MS) + "," + numero(niveis[i]) + ","
                    + nomeDaFonte(fonteEscolhida) + "," + nomeDaFonte(fontesAtivas[i]) + ",,,,,,\n");
            if ((i + 1) % EPOCA_BLOCOS == 0) {
                Epoca epoca = epocas[(i + 1) / EPOCA_BLOCOS - 1];
                destino.write("epoca," + ((i + 1) * BLOCO_MS) + ",," + nomeDaFonte(fonteEscolhida)
                        + ",," + epoca.respiracao + "," + numero(epoca.respiracoesPorMinuto)
                        + "," + numero(epoca.cvIntervalos) + "," + epoca.ronco + ","
                        + (epoca.pausasAvaliadas ? epoca.numeroDePausas + "," + numero(epoca.duracaoDasPausas) : ",")
                        + "\n");
            }
        }
    }

    private static String numero(float valor) {
        return Float.isFinite(valor) ? Float.toString(valor) : "";
    }

    static String nomeDaFonte(int fonte) {
        switch (fonte) {
            case FONTE_NAO_INFORMADA: return "não informada";
            case AudioSource.UNPROCESSED: return "UNPROCESSED";
            case AudioSource.VOICE_RECOGNITION: return "VOICE_RECOGNITION";
            case AudioSource.DEFAULT: return "DEFAULT";
            case AudioSource.MIC: return "MIC";
            case AudioSource.CAMCORDER: return "CAMCORDER";
            case AudioSource.VOICE_COMMUNICATION: return "VOICE_COMMUNICATION";
            default: return "fonte " + fonte;
        }
    }
}
