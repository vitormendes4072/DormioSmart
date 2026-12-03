package app.dormiosmart.coleta.bancada;

import org.junit.Test;
import java.io.StringWriter;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class BancadaAcelerometroSessaoTest {
    @Test public void gravaSoAmostrasFinitasDentroDoLimite() throws Exception {
        BancadaAcelerometroSessao sessao = new BancadaAcelerometroSessao(1_000, "12a", 0.01f);
        sessao.amostrar(999, 999_000, 1, 2, 3);
        sessao.amostrar(1_001, 1_001_000, 1, 2, Float.NaN);
        assertFalse(sessao.temAmostras());
        sessao.amostrar(1_002, 1_002_000, 1, 2, 3);
        sessao.amostrar(300_001_000, 300_001_000_000L, 1, 2, 3);
        assertTrue(sessao.temAmostras());
        StringWriter escrito = new StringWriter();
        sessao.escreverCsv(escrito, "limite");
        assertEquals("sessao,fim,resolucao_m_s2,t_us,sensor_ns,x_m_s2,y_m_s2,z_m_s2\n"
                + "12a,limite,0.01,2,1002000,1.0,2.0,3.0\n", escrito.toString());
    }

    @Test public void guiaSegueOCicloEOMinutoMarcado() {
        assertEquals("Inspire", BancadaAcelerometroSessao.guia(0, 5));
        assertEquals("Expire", BancadaAcelerometroSessao.guia(0, 4));
        assertEquals("Inspire", BancadaAcelerometroSessao.guia(1, 4));
        assertEquals("Expire", BancadaAcelerometroSessao.guia(1, 2));
        assertEquals("Respire normalmente.", BancadaAcelerometroSessao.guia(4, 59));
        assertEquals("Conte as respirações neste minuto.", BancadaAcelerometroSessao.guia(4, 60));
        assertEquals("Contagem encerrada. Anote o total ao final.", BancadaAcelerometroSessao.guia(4, 120));
    }
}
