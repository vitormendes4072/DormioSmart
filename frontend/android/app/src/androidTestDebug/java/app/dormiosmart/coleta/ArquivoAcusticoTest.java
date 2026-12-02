package app.dormiosmart.coleta;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.File;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class ArquivoAcusticoTest {
    @Test public void pcmConsumidoEArquivoComSomenteResumoPodeSerApagadoSeparadamente() throws Exception {
        ByteBuffer pcm = ByteBuffer.allocateDirect(640).order(ByteOrder.nativeOrder());
        pcm.putShort(0, Short.MIN_VALUE);
        float nivel = RespiracaoNativa.nivel(pcm);
        assertEquals(-25.05, nivel, 0.02);
        for (int i = 0; i < pcm.capacity(); i++) assertEquals(0, pcm.get(i));

        File pasta = Files.createTempDirectory(
                InstrumentationRegistry.getInstrumentation().getTargetContext().getCacheDir().toPath(),
                "teste-acustico").toFile();
        String noite = ArquivoDaNoite.nomeDaNoite(1_760_000_000_000L);
        String ts = "2026-01-01T01:00:00.000Z";
        String titular = UUID.randomUUID().toString();
        String aceite = UUID.randomUUID().toString();
        try (ArquivoDaNoite movimento = new ArquivoDaNoite(pasta)) {
            movimento.abrirNovaGravacao(noite, false);
            movimento.anexar(new JSONObject().put("ts", ts).put("total", 9.81).toString());
            ArquivoAcustico som = new ArquivoAcustico(pasta, titular);
            som.gravar(noite, ts, aceite, "detectada", 12.0, "VOICE_RECOGNITION");
            File registro = new File(pasta, noite + ".som-" + titular);
            JSONObject raiz = new JSONObject(new String(Files.readAllBytes(registro.toPath()), "UTF-8"));
            Set<String> chaves = new HashSet<>();
            raiz.keys().forEachRemaining(chaves::add);
            assertEquals(new HashSet<>(java.util.Arrays.asList("ts", "respiracao_acustica")), chaves);
            chaves.clear();
            raiz.getJSONObject("respiracao_acustica").keys().forEachRemaining(chaves::add);
            assertEquals(new HashSet<>(java.util.Arrays.asList("aceite", "estado", "rpm", "fonte")), chaves);
            assertTrue(new ArquivoAcustico(pasta, UUID.randomUUID().toString()).ler(noite).isEmpty());
            som.apagar();
            assertTrue(som.ler(noite).isEmpty());
            assertEquals(1, movimento.linhas(noite).size());
        } finally {
            for (File arq : pasta.listFiles()) arq.delete();
            pasta.delete();
        }
    }
}
