package app.dormiosmart.coleta.bancada;

import android.Manifest;
import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.media.AudioManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.util.AtomicFile;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.core.content.ContextCompat;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import java.io.BufferedWriter;
import java.io.File;
import java.io.IOException;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class BancadaAudioActivity extends Activity {
    private static final int SOLICITAR_MICROFONE = 1;
    private static final String PASTA_CSV = "bancada-audio";

    private final Handler tela = new Handler(Looper.getMainLooper());
    private final Runnable atualizar = this::atualizarLeitura;
    private final Runnable aoAtingirLimite = () -> pararCaptura(BancadaAudioCaptura.Fim.LIMITE);
    private final BroadcastReceiver bloqueio = new BroadcastReceiver() {
        @Override public void onReceive(Context contexto, Intent evento) {
            pararCaptura();
        }
    };

    private BancadaAudioSessao sessao;
    private BancadaAudioCaptura captura;
    private boolean emPrimeiroPlano;
    private boolean exportando;
    private TextView avisoLigado, estado, nivel, fontes, medidas, arquivo;
    private Button iniciar, parar, exportar;
    private Grafico grafico;

    @Override protected void onCreate(Bundle estadoAnterior) {
        super.onCreate(estadoAnterior);
        montarTela();
    }

    @Override protected void onResume() {
        super.onResume();
        emPrimeiroPlano = true;
        ContextCompat.registerReceiver(this, bloqueio, new IntentFilter(Intent.ACTION_SCREEN_OFF),
                ContextCompat.RECEIVER_NOT_EXPORTED);
        atualizarLeitura();
    }

    @Override protected void onPause() {
        emPrimeiroPlano = false;
        pararCaptura();
        unregisterReceiver(bloqueio);
        tela.removeCallbacks(atualizar);
        super.onPause();
    }

    private void pedirInicio() {
        if (!emPrimeiroPlano || captura != null || exportando) return;
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, SOLICITAR_MICROFONE);
            return;
        }

        sessao = new BancadaAudioSessao(BancadaAudioNativo::medir);
        arquivo.setText("");
        captura = new BancadaAudioCaptura(sessao, getSystemService(AudioManager.class),
                getSystemService(PowerManager.class), fim -> runOnUiThread(() -> finalizarCaptura(fim)));
        avisoLigado.setVisibility(View.VISIBLE);
        parar.setEnabled(true);
        estado.setText("Capturando em primeiro plano.");
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        atualizarLeitura();
        tela.postDelayed(aoAtingirLimite, BancadaAudioSessao.LIMITE_MS);
        captura.iniciar();
    }

    @Override public void onRequestPermissionsResult(int pedido, String[] permissoes, int[] resultados) {
        super.onRequestPermissionsResult(pedido, permissoes, resultados);
        if (pedido != SOLICITAR_MICROFONE) return;
        boolean concedida = resultados.length > 0 && resultados[0] == PackageManager.PERMISSION_GRANTED;
        estado.setText(concedida ? "Permissão concedida. Toque em Iniciar."
                : "Sem permissão de microfone. A captura está parada.");
    }

    private void pararCaptura() {
        pararCaptura(BancadaAudioCaptura.Fim.PEDIDO);
    }

    private void pararCaptura(BancadaAudioCaptura.Fim motivo) {
        if (captura == null) return;
        estado.setText("Encerrando a captura…");
        parar.setEnabled(false);
        tela.removeCallbacks(aoAtingirLimite);
        captura.parar(motivo);
    }

    private void finalizarCaptura(BancadaAudioCaptura.Fim fim) {
        if (isDestroyed()) return;
        tela.removeCallbacks(aoAtingirLimite);
        captura = null;
        parar.setEnabled(false);
        avisoLigado.setVisibility(View.GONE);
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        switch (fim) {
            case PEDIDO: estado.setText("Captura encerrada."); break;
            case LIMITE: estado.setText("Limite de 30 minutos atingido."); break;
            case INTERROMPIDA: estado.setText("A captura foi interrompida pelo microfone ou pelo Android."); break;
            case INDISPONIVEL: estado.setText("Não foi possível abrir o microfone a 16 kHz."); break;
        }
        atualizarLeitura();
    }

    private void atualizarLeitura() {
        tela.removeCallbacks(atualizar);
        BancadaAudioSessao.Leitura leitura = sessao == null ? null : sessao.leitura();
        iniciar.setEnabled(captura == null && !exportando);
        exportar.setEnabled(captura == null && !exportando && leitura != null && leitura.blocos > 0);
        if (leitura != null) {
            float[] serie = leitura.grafico;
            float atual = serie.length == 0 ? Float.NaN : serie[serie.length - 1];
            int segundos = leitura.blocos * BancadaAudioSessao.BLOCO_MS / 1000;
            nivel.setText(String.format(Locale.getDefault(), "%s dBFS   ·   %02d:%02d",
                    formatar(atual, 1), segundos / 60, segundos % 60));
            fontes.setText("Fonte escolhida: " + BancadaAudioSessao.nomeDaFonte(leitura.fonteEscolhida)
                    + "\nFonte ativa: " + BancadaAudioSessao.nomeDaFonte(leitura.fonteAtiva));
            grafico.atualizar(serie);
            medidas.setText(descreverEpoca(leitura.epoca));
        }
        if (emPrimeiroPlano && captura != null) tela.postDelayed(atualizar, 100);
    }

    private static String formatar(float valor, int casas) {
        return Float.isFinite(valor) ? String.format(Locale.getDefault(), "%." + casas + "f", valor) : "—";
    }

    private static String descreverEpoca(BancadaAudioSessao.Epoca epoca) {
        if (epoca == null) return "Aguardando 30 segundos de captura.";
        String respiracao;
        switch (epoca.respiracao) {
            case DETECTADA: respiracao = formatar(epoca.respiracoesPorMinuto, 1) + " resp/min"; break;
            case SEM_RESPIRACAO_DETECTAVEL: respiracao = "sem respiração detectável"; break;
            default: respiracao = "inconclusiva";
        }
        String regularidade = Float.isFinite(epoca.cvIntervalos)
                ? formatar(100 * epoca.cvIntervalos, 1) + "% de variação" : "inconclusiva";
        String ronco;
        switch (epoca.ronco) {
            case INDICIO: ronco = "indício acústico"; break;
            case SEM_INDICIO: ronco = "sem indício"; break;
            default: ronco = "inconclusivo";
        }
        String pausas = epoca.pausasAvaliadas
                ? epoca.numeroDePausas + " · " + formatar(epoca.duracaoDasPausas, 1) + " s no total"
                : "inconclusivas";
        return "Respiração: " + respiracao + "\nRegularidade: " + regularidade
                + "\nRonco: " + ronco + "\nPausas acústicas: " + pausas;
    }

    private void exportarCsv() {
        if (sessao == null || captura != null || exportando) return;
        BancadaAudioSessao pronta = sessao;
        File pasta = new File(getNoBackupFilesDir(), PASTA_CSV);
        String nome = "exp-01-" + System.currentTimeMillis() + ".csv";
        exportando = true;
        arquivo.setText("Gerando CSV local…");
        atualizarLeitura();
        new Thread(() -> {
            String mensagem;
            try {
                if (!pasta.isDirectory() && !pasta.mkdirs()) throw new IOException("Pasta local indisponível");
                AtomicFile destino = new AtomicFile(new File(pasta, nome));
                FileOutputStream saida = destino.startWrite();
                try {
                    BufferedWriter writer = new BufferedWriter(new OutputStreamWriter(saida, StandardCharsets.UTF_8));
                    pronta.escreverCsv(writer);
                    writer.flush();
                    destino.finishWrite(saida);
                } catch (IOException falha) {
                    destino.failWrite(saida);
                    throw falha;
                }
                mensagem = "CSV salvo no aparelho. Para copiar por USB:\n"
                        + "adb exec-out run-as " + getPackageName() + " cat no_backup/"
                        + PASTA_CSV + "/" + nome + " > " + nome;
            } catch (IOException falha) {
                mensagem = "Não foi possível salvar o CSV local.";
            }
            String resultado = mensagem;
            runOnUiThread(() -> {
                if (isDestroyed()) return;
                exportando = false;
                arquivo.setText(resultado);
                atualizarLeitura();
            });
        }, "bancada-csv").start();
    }

    private void montarTela() {
        LinearLayout raiz = coluna();
        setContentView(raiz);
        ViewCompat.setOnApplyWindowInsetsListener(raiz, (view, insets) -> {
            androidx.core.graphics.Insets area = insets.getInsets(
                    WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            view.setPadding(area.left, area.top, area.right, area.bottom);
            return insets;
        });

        TextView titulo = texto(getString(app.dormiosmart.coleta.R.string.bancada_audio_titulo), 22, true);
        titulo.setPadding(dp(16), dp(8), dp(16), dp(4));
        raiz.addView(titulo);
        avisoLigado = texto("Microfone ligado", 16, true);
        avisoLigado.setPadding(dp(16), dp(8), dp(16), dp(8));
        avisoLigado.setBackgroundColor(0xfffee6a7);
        avisoLigado.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        avisoLigado.setVisibility(View.GONE);
        raiz.addView(avisoLigado);

        ScrollView rolagem = new ScrollView(this);
        raiz.addView(rolagem, new LinearLayout.LayoutParams(-1, 0, 1));
        LinearLayout conteudo = coluna();
        conteudo.setPadding(dp(16), dp(4), dp(16), dp(16));
        rolagem.addView(conteudo);
        conteudo.addView(texto("Uso exclusivo do autor, sozinho no quarto. O CSV de níveis pode revelar"
                + " a presença de fala. Use uma referência visual silenciosa a 12 ou 15 resp/min.", 15, false));
        estado = texto("Captura parada.", 15, false);
        estado.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        conteudo.addView(estado);
        iniciar = botao("Iniciar", this::pedirInicio);
        parar = botao("Parar", this::pararCaptura);
        parar.setEnabled(false);
        LinearLayout controles = new LinearLayout(this);
        controles.addView(iniciar, new LinearLayout.LayoutParams(0, -2, 1));
        controles.addView(parar, new LinearLayout.LayoutParams(0, -2, 1));
        conteudo.addView(controles);

        nivel = texto("— dBFS   ·   00:00", 25, true);
        conteudo.addView(nivel);
        conteudo.addView(texto("Envelope dos últimos 10 segundos", 14, false));
        grafico = new Grafico(this);
        conteudo.addView(grafico, new LinearLayout.LayoutParams(-1, dp(110)));
        fontes = texto("Fonte escolhida: —\nFonte ativa: —", 14, false);
        conteudo.addView(fontes);
        conteudo.addView(texto("Última época de 30 segundos", 16, true));
        medidas = texto("Aguardando 30 segundos de captura.", 14, false);
        conteudo.addView(medidas);
        exportar = botao("Exportar CSV local", this::exportarCsv);
        conteudo.addView(exportar);
        arquivo = texto("", 14, false);
        arquivo.setTextIsSelectable(true);
        conteudo.addView(arquivo);
    }

    private LinearLayout coluna() {
        LinearLayout coluna = new LinearLayout(this);
        coluna.setOrientation(LinearLayout.VERTICAL);
        return coluna;
    }

    private TextView texto(String valor, int tamanho, boolean negrito) {
        TextView texto = new TextView(this);
        texto.setText(valor);
        texto.setTextSize(tamanho);
        texto.setTextColor(Color.BLACK);
        if (negrito) texto.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        texto.setPadding(0, dp(4), 0, dp(4));
        return texto;
    }

    private Button botao(String rotulo, Runnable acao) {
        Button botao = new Button(this);
        botao.setText(rotulo);
        botao.setAllCaps(false);
        botao.setOnClickListener(view -> acao.run());
        return botao;
    }

    private int dp(int valor) {
        return Math.round(getResources().getDisplayMetrics().density * valor);
    }

    private static final class Grafico extends View {
        private final Paint tinta = new Paint(Paint.ANTI_ALIAS_FLAG);
        private float[] serie = new float[0];

        Grafico(Context contexto) {
            super(contexto);
            setContentDescription("Gráfico de nível em dBFS de 0 a menos 120.");
        }

        void atualizar(float[] novosNiveis) {
            serie = novosNiveis;
            invalidate();
        }

        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            canvas.drawColor(0xffedf3f2);
            tinta.setColor(0xffcad5d3);
            tinta.setStrokeWidth(1);
            canvas.drawLine(0, getHeight() / 2f, getWidth(), getHeight() / 2f, tinta);
            tinta.setColor(0xff006a61);
            tinta.setStrokeWidth(2);
            float passo = getWidth() / 499f;
            int altura = getHeight() - 1;
            for (int i = 1; i < serie.length; ++i) {
                float a = serie[i - 1], b = serie[i];
                if (Float.isFinite(a) && Float.isFinite(b)) {
                    float x = (500 - serie.length + i) * passo;
                    canvas.drawLine(x - passo, -a / 120 * altura,
                            x, -b / 120 * altura, tinta);
                }
            }
        }
    }
}
