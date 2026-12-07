package app.dormiosmart.coleta.bancada;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.AtomicFile;
import android.view.WindowManager;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;

import androidx.core.content.ContextCompat;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import app.dormiosmart.coleta.R;
import app.dormiosmart.coleta.RelogioDoSensor;

import java.io.BufferedWriter;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class BancadaAcelerometroActivity extends Activity implements SensorEventListener {
    private static final String PASTA = "bancada-acelerometro";
    private static final long PREPARACAO_NS = 10_000_000_000L;
    private final Handler tela = new Handler(Looper.getMainLooper());
    private final Runnable atualizar = this::atualizar;
    private final BroadcastReceiver bloqueio = new BroadcastReceiver() {
        @Override public void onReceive(Context contexto, Intent evento) { parar("bloqueio"); }
    };
    private SensorManager sensores;
    private RelogioDoSensor relogio;
    private BancadaAcelerometroSessao sessao;
    private long inicioNs;
    private int modo;
    private boolean armada, salvando;
    private Spinner seletor;
    private TextView guia, estado, arquivo;
    private Button iniciar, parar, exportar;
    private String comando = "";

    @Override protected void onCreate(Bundle estadoAnterior) {
        super.onCreate(estadoAnterior);
        sensores = getSystemService(SensorManager.class);
        ScrollView rolagem = new ScrollView(this);
        LinearLayout coluna = new LinearLayout(this);
        coluna.setOrientation(LinearLayout.VERTICAL);
        rolagem.addView(coluna);
        setContentView(rolagem);
        int margem = Math.round(16 * getResources().getDisplayMetrics().density);
        ViewCompat.setOnApplyWindowInsetsListener(rolagem, (view, insets) -> {
            androidx.core.graphics.Insets area = insets.getInsets(
                    WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            coluna.setPadding(margem + area.left, margem + area.top,
                    margem + area.right, margem + area.bottom);
            return insets;
        });
        texto(coluna, getString(R.string.bancada_acelerometro_titulo), 24);
        seletor = new Spinner(this);
        ArrayAdapter<String> opcoes = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item,
                new String[]{"1 · 12 resp/min", "2 · 15 resp/min", "3 · 15 resp/min",
                        "4 · 12 resp/min", "5 · Repouso espontâneo", "6 · Colchão vazio"});
        opcoes.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        seletor.setAdapter(opcoes);
        coluna.addView(seletor);
        guia = texto(coluna, "Pronto", 30);
        estado = texto(coluna, "A captura dura cinco minutos e fica no aparelho.", 16);
        iniciar = botao(coluna, "Iniciar", this::armar);
        parar = botao(coluna, "Parar", () -> parar("toque"));
        exportar = botao(coluna, "Copiar comando de exportação", this::copiarComando);
        arquivo = texto(coluna, "", 14);
        arquivo.setTextIsSelectable(true);
        controles();
    }

    @Override protected void onResume() {
        super.onResume();
        ContextCompat.registerReceiver(this, bloqueio, new IntentFilter(Intent.ACTION_SCREEN_OFF),
                ContextCompat.RECEIVER_NOT_EXPORTED);
    }

    @Override protected void onPause() {
        parar("saida");
        unregisterReceiver(bloqueio);
        super.onPause();
    }

    private TextView texto(LinearLayout coluna, String valor, int tamanho) {
        TextView vista = new TextView(this);
        vista.setText(valor);
        vista.setTextSize(tamanho);
        coluna.addView(vista);
        return vista;
    }

    private Button botao(LinearLayout coluna, String rotulo, Runnable acao) {
        Button botao = new Button(this);
        botao.setText(rotulo);
        botao.setAllCaps(false);
        botao.setOnClickListener(v -> acao.run());
        coluna.addView(botao);
        return botao;
    }

    private void controles() {
        seletor.setEnabled(!armada && !salvando);
        iniciar.setEnabled(!armada && !salvando);
        parar.setEnabled(armada);
        exportar.setEnabled(!comando.isEmpty() && !armada && !salvando);
    }

    private void armar() {
        Sensor dispositivo = sensores.getDefaultSensor(Sensor.TYPE_ACCELEROMETER);
        if (dispositivo == null || !sensores.registerListener(this, dispositivo, 20_000, 0)) {
            estado.setText("Acelerômetro indisponível.");
            return;
        }
        modo = seletor.getSelectedItemPosition();
        inicioNs = SystemClock.elapsedRealtimeNanos() + PREPARACAO_NS;
        relogio = new RelogioDoSensor();
        sessao = new BancadaAcelerometroSessao(inicioNs / 1_000,
                BancadaAcelerometroSessao.MODOS[modo], dispositivo.getResolution());
        armada = true;
        comando = "";
        arquivo.setText("");
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        controles();
        atualizar();
    }

    private void atualizar() {
        if (!armada) return;
        long relativoUs = (SystemClock.elapsedRealtimeNanos() - inicioNs) / 1_000;
        if (relativoUs >= BancadaAcelerometroSessao.DURACAO_US) {
            parar("limite");
            return;
        }
        if (relativoUs < 0) {
            guia.setText("Prepare-se: " + ((-relativoUs + 999_999) / 1_000_000));
            estado.setText("A captura começa ao fim da contagem.");
        } else {
            long segundos = relativoUs / 1_000_000;
            guia.setText(BancadaAcelerometroSessao.guia(modo, segundos));
            estado.setText(String.format(Locale.ROOT, "Capturando localmente · %02d:%02d / 05:00",
                    segundos / 60, segundos % 60));
        }
        tela.postDelayed(atualizar, 100);
    }

    @Override public void onSensorChanged(SensorEvent evento) {
        if (!armada) return;
        long relogioUs = relogio.paraMonotonicoUs(evento.timestamp, SystemClock.elapsedRealtimeNanos());
        if (!sessao.amostrar(relogioUs, evento.timestamp, evento.values[0], evento.values[1], evento.values[2])) {
            parar("capacidade");
        }
    }

    @Override public void onAccuracyChanged(Sensor dispositivo, int precisao) { }

    private void parar(String fim) {
        if (!armada) return;
        armada = false;
        sensores.unregisterListener(this);
        tela.removeCallbacks(atualizar);
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        guia.setText("Captura encerrada");
        if (!sessao.temAmostras()) {
            estado.setText("Nenhuma amostra capturada.");
            controles();
            return;
        }
        salvar(sessao, BancadaAcelerometroSessao.MODOS[modo], fim);
    }

    private void salvar(BancadaAcelerometroSessao pronta, String id, String fim) {
        salvando = true;
        controles();
        estado.setText("Salvando CSV local.");
        File pasta = new File(getNoBackupFilesDir(), PASTA);
        String nome = "exp-04-" + id + "-" + System.currentTimeMillis() + ".csv";
        new Thread(() -> {
            String resultado = "";
            try {
                if (!pasta.isDirectory() && !pasta.mkdirs()) throw new IOException("Pasta indisponível");
                AtomicFile destino = new AtomicFile(new File(pasta, nome));
                FileOutputStream saida = destino.startWrite();
                try {
                    BufferedWriter writer = new BufferedWriter(new OutputStreamWriter(saida, StandardCharsets.UTF_8));
                    pronta.escreverCsv(writer, fim);
                    writer.flush();
                    destino.finishWrite(saida);
                } catch (IOException erro) {
                    destino.failWrite(saida);
                    throw erro;
                }
                resultado = "adb exec-out run-as " + getPackageName() + " cat no_backup/" + PASTA
                        + "/" + nome + " > " + id + ".csv";
            } catch (IOException erro) {
                // O status é mostrado na tela, sem enviar dados ou detalhes da sessão ao log.
            }
            String texto = resultado;
            runOnUiThread(() -> {
                if (isDestroyed()) return;
                salvando = false;
                comando = texto;
                estado.setText(texto.isEmpty() ? "Falha ao salvar o CSV local."
                        : "limite".equals(fim) ? "Sessão completa. CSV local salvo."
                        : "Sessão interrompida. CSV parcial salvo.");
                arquivo.setText(texto);
                controles();
            });
        }, "bancada-acelerometro-csv").start();
    }

    private void copiarComando() {
        getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Exportação USB", comando));
    }
}
