package app.dormiosmart.coleta;

import org.junit.Test;

import static org.junit.Assert.*;

public class FonteAcusticaTest {
    @Test public void fonteInicialDesconhecidaNaoInvalidaPrimeiraEpoca() {
        FonteAcustica fonte = new FonteAcustica();
        fonte.registrar(-1);
        fonte.registrar(6);
        assertFalse(fonte.concluirEpoca());
        assertEquals(6, fonte.ultima());
        fonte.registrar(-1);
        fonte.registrar(6);
        assertFalse(fonte.concluirEpoca());
        fonte.registrar(9);
        assertTrue(fonte.concluirEpoca());
        assertFalse(fonte.concluirEpoca());
    }

    @Test public void tiposDeForegroundConformeOVersaoDoAndroid() {
        int mic = android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE;
        int saude = android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_HEALTH;
        assertEquals(0, ServicoDaNoite.tipoDoServico(29, true));
        assertEquals(mic, ServicoDaNoite.tipoDoServico(30, true));
        assertEquals(mic, ServicoDaNoite.tipoDoServico(33, true));
        assertEquals(saude | mic, ServicoDaNoite.tipoDoServico(34, true));
        assertEquals(saude, ServicoDaNoite.tipoDoServico(36, false));
    }

    @Test public void semAceiteNemTokenDeToqueNaoHaAutorizacao() {
        ConsentimentoMicrofone.autorizar(null);
        assertNull(ConsentimentoMicrofone.consumir("pedido-do-lembrete"));
        assertNull(ConsentimentoMicrofone.consumir(null));
    }
}
