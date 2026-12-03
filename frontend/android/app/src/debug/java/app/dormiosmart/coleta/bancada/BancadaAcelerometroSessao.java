package app.dormiosmart.coleta.bancada;

import java.io.IOException;
import java.io.Writer;

final class BancadaAcelerometroSessao {
    static final long DURACAO_US = 300_000_000L;
    private static final int CAPACIDADE = 60_000;
    static final String[] MODOS = {"12a", "15a", "15b", "12b", "repouso", "vazio"};
    private static final int[] RITMOS = {12, 15, 15, 12, 0, 0};

    private final long inicioUs;
    private final String modo;
    private final float resolucao;
    private final long[] tempos = new long[CAPACIDADE];
    private final long[] carimbos = new long[CAPACIDADE];
    private final float[] eixos = new float[CAPACIDADE * 3];
    private int tamanho;

    BancadaAcelerometroSessao(long inicioUs, String modo, float resolucao) {
        this.inicioUs = inicioUs;
        this.modo = modo;
        this.resolucao = resolucao;
    }

    static String guia(int modo, long segundos) {
        if (modo == 4) {
            if (segundos >= 120) return "Contagem encerrada. Anote o total ao final.";
            return segundos >= 60 ? "Conte as respirações neste minuto." : "Respire normalmente.";
        }
        if (modo == 5) return "Colchão vazio";
        return segundos % (60 / RITMOS[modo]) < 2 ? "Inspire" : "Expire";
    }

    boolean amostrar(long monotonoUs, long carimboNs, float x, float y, float z) {
        long relativo = monotonoUs - inicioUs;
        if (relativo < 0 || relativo >= DURACAO_US) return true;
        if (tamanho == CAPACIDADE) return false;
        if (!Float.isFinite(x) || !Float.isFinite(y) || !Float.isFinite(z)) return true;
        // Preserva ordem e carimbos originais para a análise detectar lacunas e regressões.
        tempos[tamanho] = relativo;
        carimbos[tamanho] = carimboNs;
        eixos[3 * tamanho] = x;
        eixos[3 * tamanho + 1] = y;
        eixos[3 * tamanho + 2] = z;
        tamanho++;
        return true;
    }

    boolean temAmostras() {
        return tamanho > 0;
    }

    void escreverCsv(Writer destino, String fim) throws IOException {
        destino.write("sessao,fim,resolucao_m_s2,t_us,sensor_ns,x_m_s2,y_m_s2,z_m_s2\n");
        String prefixo = modo + "," + fim + "," + resolucao + ",";
        for (int i = 0; i < tamanho; i++) {
            destino.write(prefixo + tempos[i] + "," + carimbos[i] + "," + eixos[3 * i] + ","
                    + eixos[3 * i + 1] + "," + eixos[3 * i + 2] + "\n");
        }
    }
}
