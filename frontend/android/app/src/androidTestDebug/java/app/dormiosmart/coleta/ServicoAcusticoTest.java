package app.dormiosmart.coleta;

import android.Manifest;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.media.AudioManager;
import android.os.Build;
import android.os.SystemClock;

import androidx.core.content.ContextCompat;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.rule.GrantPermissionRule;

import app.dormiosmart.coleta.bancada.BancadaAudioActivity;

import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.File;

import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class ServicoAcusticoTest {
    @Rule public GrantPermissionRule permissoes = GrantPermissionRule.grant(
            Build.VERSION.SDK_INT >= 33
                    ? new String[]{Manifest.permission.RECORD_AUDIO, Manifest.permission.POST_NOTIFICATIONS}
                    : new String[]{Manifest.permission.RECORD_AUDIO});

    @Test public void iniciarNoiteSemAceiteNaoAbreAudioRecordMesmoComPermissao() throws Exception {
        Instrumentation instrumentacao = InstrumentationRegistry.getInstrumentation();
        Activity tela = instrumentacao.startActivitySync(new Intent(
                instrumentacao.getTargetContext(), BancadaAudioActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        Intent iniciar = new Intent(tela, ServicoDaNoite.class).setAction(ServicoDaNoite.ACAO_INICIAR);
        Intent encerrar = new Intent(tela, ServicoDaNoite.class).setAction(ServicoDaNoite.ACAO_ENCERRAR);
        try {
            File caminho = new File(ServicoDaNoite.pasta(tela), ArquivoDaNoite.ESTADO);
            // Em um emulador reutilizado, finalize um registro anterior antes de iniciar outro.
            if (EstadoDaNoite.ler(caminho).ativa) {
                instrumentacao.runOnMainSync(() -> tela.startService(encerrar));
                long prazoDoFim = SystemClock.elapsedRealtime() + 5000;
                while (EstadoDaNoite.ler(caminho).ativa && SystemClock.elapsedRealtime() < prazoDoFim) {
                    SystemClock.sleep(25);
                }
                assertFalse("O registro anterior precisa estar encerrado", EstadoDaNoite.ler(caminho).ativa);
                instrumentacao.waitForIdleSync();
            }
            instrumentacao.runOnMainSync(() -> ContextCompat.startForegroundService(tela, iniciar));
            long prazo = SystemClock.elapsedRealtime() + 5000;
            while (!ServicoDaNoite.emExecucao() && SystemClock.elapsedRealtime() < prazo) {
                SystemClock.sleep(25);
            }
            assertTrue("O serviço precisa registrar movimento", ServicoDaNoite.emExecucao());
            SystemClock.sleep(750);
            AudioManager audio = tela.getSystemService(AudioManager.class);
            assertTrue("Consentimento ausente com AudioRecord aberto",
                    audio.getActiveRecordingConfigurations().isEmpty());
            assertFalse("O serviço iniciou a captura sem aceite", ServicoDaNoite.microfoneLigado());
        } finally {
            instrumentacao.runOnMainSync(() -> {
                tela.startService(encerrar);
                tela.finish();
            });
        }
    }
}
