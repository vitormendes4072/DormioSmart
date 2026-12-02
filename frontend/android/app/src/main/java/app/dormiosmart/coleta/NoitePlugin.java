package app.dormiosmart.coleta;

import android.Manifest;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.PowerManager;
import android.provider.Settings;

import androidx.core.content.ContextCompat;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;

import java.io.File;
import java.io.IOException;

/**
 * A ponte entre a tela (o frontend React) e o {@link ServicoDaNoite} (APP-02).
 *
 * <p>Quatro operacoes: iniciar, encerrar, estado e pedir a isencao da
 * otimizacao de bateria. A interface e de proposito independente de Android:
 * um app iOS (APP-04) implementaria o mesmo plugin "Noite".
 */
@CapacitorPlugin(
        name = "Noite",
        permissions = {
            @Permission(strings = {Manifest.permission.POST_NOTIFICATIONS}, alias = "notificacoes"),
            @Permission(strings = {Manifest.permission.RECORD_AUDIO}, alias = "microfone")
        })
public class NoitePlugin extends Plugin {
    private final java.util.concurrent.atomic.AtomicLong pedidoDeMicrofone = new java.util.concurrent.atomic.AtomicLong();

    @PluginMethod
    public void modeloDoAparelho(PluginCall call) {
        JSObject resposta = new JSObject();
        String modelo = NomeDoAparelho.formatar(Build.MANUFACTURER, Build.MODEL);
        if (modelo != null) resposta.put("modelo", modelo);
        call.resolve(resposta);
    }

    @PluginMethod
    public void iniciar(PluginCall call) {
        if (getActivity() == null || !getActivity().hasWindowFocus()) {
            call.reject("Abra Noite para iniciar o registro.");
            return;
        }
        // Android 13+: sem a permissao, o servico roda, mas a notificacao fica
        // escondida -- e o usuario perde o unico sinal de que a noite esta sendo
        // registrada. Pede antes; se negar, inicia assim mesmo e diz na resposta.
        if (!podeNotificar()) {
            requestPermissionForAlias("notificacoes", call, "aposPermissao");
            return;
        }
        prepararMicrofone(call);
    }

    @PermissionCallback
    private void aposPermissao(PluginCall call) {
        prepararMicrofone(call);
    }

    private void prepararMicrofone(PluginCall call) {
        if (call.getString("jwtMicrofone") == null || !podeNotificar()
                || Boolean.TRUE.equals(call.getBoolean("teste"))) {
            iniciarServico(call, null);
        } else if (getPermissionState("microfone") != PermissionState.GRANTED) {
            requestPermissionForAlias("microfone", call, "aposPermissaoMicrofone");
        } else {
            aposPermissaoMicrofone(call);
        }
    }

    @PermissionCallback
    private void aposPermissaoMicrofone(PluginCall call) {
        if (getPermissionState("microfone") != PermissionState.GRANTED) {
            iniciarServico(call, null);
            return;
        }
        long pedido = pedidoDeMicrofone.incrementAndGet();
        new Thread(() -> {
            ConsentimentoMicrofone aceite = ConsentimentoMicrofone.verificar(call.getString("jwtMicrofone"));
            call.getData().remove("jwtMicrofone");
            final android.app.Activity tela = getActivity();
            if (tela == null) {
                call.reject("Abra Noite para iniciar o registro.");
                return;
            }
            tela.runOnUiThread(() -> iniciarServico(call,
                    tela.hasWindowFocus() && pedido == pedidoDeMicrofone.get() ? aceite : null));
        }, "dormio-aceite-microfone").start();
    }

    @PluginMethod
    public void desligarMicrofone(PluginCall call) {
        pedidoDeMicrofone.incrementAndGet();
        ServicoDaNoite.revogarMicrofone();
        if (Boolean.TRUE.equals(call.getBoolean("apagar"))) {
            try {
                new ArquivoAcustico(ServicoDaNoite.pasta(getContext()), call.getString("titular", "")).apagar();
            } catch (IOException | IllegalArgumentException falha) {
                call.reject("Não foi possível apagar as medidas acústicas deste aparelho.");
                return;
            }
        }
        call.resolve();
    }

    private void iniciarServico(PluginCall call, ConsentimentoMicrofone aceite) {
        final Context c = getContext();
        final Intent i = new Intent(c, ServicoDaNoite.class).setAction(ServicoDaNoite.ACAO_INICIAR);
        // Etapa 4: a posicao do celular nesta noite, anotada com ela.
        final String posicao = call.getString("posicao");
        if (posicao != null) i.putExtra(ServicoDaNoite.EXTRA_POSICAO, posicao);
        i.putExtra(ServicoDaNoite.EXTRA_TESTE, Boolean.TRUE.equals(call.getBoolean("teste")));
        if (aceite != null) i.putExtra("toqueMicrofone", ConsentimentoMicrofone.autorizar(aceite));
        try {
            ContextCompat.startForegroundService(c, i);
        } catch (RuntimeException indisponivel) {
            ConsentimentoMicrofone.autorizar(null);
            call.reject("Abra Noite para iniciar o registro.");
            return;
        }
        final JSObject r = new JSObject();
        r.put("notificacoes", podeNotificar());
        call.resolve(r);
    }

    private boolean podeNotificar() {
        return Build.VERSION.SDK_INT < 33 || getPermissionState("notificacoes") == PermissionState.GRANTED;
    }

    @PluginMethod
    public void pedirNotificacoes(PluginCall call) {
        if (podeNotificar()) {
            aposPermissaoDaPreparacao(call);
        } else {
            requestPermissionForAlias("notificacoes", call, "aposPermissaoDaPreparacao");
        }
    }

    @PermissionCallback
    private void aposPermissaoDaPreparacao(PluginCall call) {
        final JSObject resposta = new JSObject();
        resposta.put("notificacoes", podeNotificar());
        call.resolve(resposta);
    }

    // ── O lembrete de dormir (APP-20) ──────────────────────────────────────

    private JSObject lembreteComoJson() {
        final LembreteDeDormir.Config cfg = LembreteDeDormir.ler(getContext());
        final JSObject r = new JSObject();
        r.put("ativo", cfg.ativo);
        r.put("hora", cfg.hora);
        r.put("minuto", cfg.minuto);
        r.put("notificacoes", podeNotificar());
        return r;
    }

    /** O horario guardado e se o app pode notificar. */
    @PluginMethod
    public void lembrete(PluginCall call) {
        call.resolve(lembreteComoJson());
    }

    /** Liga, desliga ou muda o horario. Ligar pede a permissao de notificar, se faltar. */
    @PluginMethod
    public void definirLembrete(PluginCall call) {
        final Boolean ativo = call.getBoolean("ativo");
        final Integer hora = call.getInt("hora");
        final Integer minuto = call.getInt("minuto");
        if (ativo == null || hora == null || minuto == null || !LembreteDeDormir.valido(hora, minuto)) {
            call.reject("horario invalido");
            return;
        }
        LembreteDeDormir.gravar(getContext(), new LembreteDeDormir.Config(ativo, hora, minuto));
        if (ativo && !podeNotificar()) {
            requestPermissionForAlias("notificacoes", call, "aposPermissaoDoLembrete");
            return;
        }
        call.resolve(lembreteComoJson());
    }

    @PermissionCallback
    private void aposPermissaoDoLembrete(PluginCall call) {
        call.resolve(lembreteComoJson());
    }

    @PluginMethod
    public void encerrar(PluginCall call) {
        final Context c = getContext();
        c.startService(new Intent(c, ServicoDaNoite.class).setAction(ServicoDaNoite.ACAO_ENCERRAR));
        call.resolve();
    }

    @PluginMethod
    public void estado(PluginCall call) {
        try {
            final EstadoDaNoite e = EstadoDaNoite.ler(
                    new File(ServicoDaNoite.pasta(getContext()), ArquivoDaNoite.ESTADO));
            final JSObject r = new JSObject();
            r.put("ativa", e.ativa);
            r.put("rodando", ServicoDaNoite.emExecucao());
            r.put("microfoneLigado", ServicoDaNoite.microfoneLigado());
            r.put("inicioUtcMs", e.inicioUtcMs);
            r.put("epocasGravadas", e.epocasGravadas);
            r.put("recusadas", e.recusadas);
            r.put("recusadasPorTaxa", e.recusadasPorTaxa);
            r.put("semFeatures", e.semFeatures);
            r.put("amostras", e.amostras);
            r.put("taxaHz", e.taxaMiliHz / 1000.0);
            r.put("retomadas", e.retomadas);
            r.put("ultimaEpocaUtcMs", e.ultimaEpocaUtcMs);
            if (e.temperaturaDecimos != Long.MIN_VALUE) r.put("temperaturaC", e.temperaturaDecimos / 10.0);
            r.put("isentoDeBateria", isento());
            // CAL-03: a calibracao desta noite, para a tela dizer.
            r.put("calibrada", e.calibrada);
            r.put("calibracao", e.calibracaoResumo);
            r.put("pontosDeCalibracao", e.pontosDeCalibracao);
            call.resolve(r);
        } catch (IOException ex) {
            call.reject("nao leu o estado da noite", ex);
        }
    }

    // ── O envio (APP-02, etapa 3) ──────────────────────────────────────────
    //
    // O envio fica no lado web: e la que esta a sessao, que o Supabase renova.
    // O nativo so le o arquivo e guarda ate onde o servidor confirmou.

    private ArquivoDaNoite arquivo() {
        return new ArquivoDaNoite(ServicoDaNoite.pasta(getContext()));
    }

    /** As noites gravadas: arquivo, total de epocas e quantas ja foram confirmadas. */
    @PluginMethod
    public void noites(PluginCall call) {
        try {
            final ArquivoDaNoite a = arquivo();
            final JSArray lista = new JSArray();
            // A noite em andamento aparece na lista, mas marcada: ela nao tem
            // envio nem anotacoes ainda (achado no percurso pelos botoes, etapa 4).
            final EstadoDaNoite atual = EstadoDaNoite.ler(a.estado());
            for (String nome : a.noites()) {
                final JSObject n = new JSObject();
                final java.util.List<String> linhas = a.linhas(nome);
                n.put("arquivo", nome);
                n.put("teste", a.deTeste(nome));
                n.put("epocas", linhas.size());
                n.put("enviadas", a.enviadas(nome));
                n.put("ativa", atual.ativa && nome.equals(atual.arquivo));
                // Etapa 4: o inicio da primeira e da ultima epoca, para a duracao e a
                // cobertura da noite, e as anotacoes.
                if (!linhas.isEmpty()) {
                    n.put("primeiraTs", tsDe(linhas.get(0)));
                    n.put("ultimaTs", tsDe(linhas.get(linhas.size() - 1)));
                }
                final JSObject notas = new JSObject();
                for (java.util.Map.Entry<String, String> e : NotasDaNoite.ler(a.pasta(), nome).entrySet()) {
                    notas.put(e.getKey(), e.getValue());
                }
                n.put("notas", notas);
                lista.put(n);
            }
            final JSObject r = new JSObject();
            r.put("noites", lista);
            call.resolve(r);
        } catch (IOException ex) {
            call.reject("nao listou as noites", ex);
        }
    }

    /** Ate 60 epocas de {@code arquivo}, a partir de {@code de}, como texto JSON. */
    @PluginMethod
    public void lerEpocas(PluginCall call) {
        final String nome = call.getString("arquivo");
        final Integer de = call.getInt("de");
        if (nome == null || de == null || !nome.startsWith("noite-") || nome.contains("/")) {
            call.reject("arquivo e de sao obrigatorios");
            return;
        }
        try {
            final JSArray linhas = new JSArray();
            final String titular = call.getString("titular");
            final java.util.Map<String, org.json.JSONObject> som = titular == null
                    ? java.util.Collections.emptyMap()
                    : new ArquivoAcustico(ServicoDaNoite.pasta(getContext()), titular).ler(nome);
            for (String l : arquivo().faixaParaEnvio(nome, de, ArquivoDaNoite.MAXIMO_POR_LOTE)) {
                org.json.JSONObject resumo = som.get(tsDe(l));
                if (resumo != null) {
                    try {
                        l = new org.json.JSONObject(l).put("respiracao_acustica", resumo).toString();
                    } catch (org.json.JSONException linhaInvalida) {
                        // Mantém o texto original para o tratamento existente.
                    }
                }
                linhas.put(l);
            }
            final JSObject r = new JSObject();
            r.put("epocas", linhas);
            call.resolve(r);
        } catch (IOException | IllegalArgumentException ex) {
            call.reject("nao leu as epocas", ex);
        }
    }

    /** Grava que as primeiras {@code ate} epocas de {@code arquivo} estao confirmadas. */
    @PluginMethod
    public void marcarEnviadas(PluginCall call) {
        final String nome = call.getString("arquivo");
        final Integer ate = call.getInt("ate");
        if (nome == null || ate == null || !nome.startsWith("noite-") || nome.contains("/")) {
            call.reject("arquivo e ate sao obrigatorios");
            return;
        }
        try {
            final JSObject r = new JSObject();
            r.put("enviadas", arquivo().marcarEnviadas(nome, ate));
            call.resolve(r);
        } catch (IOException ex) {
            call.reject("nao gravou o progresso do envio", ex);
        }
    }

    @PluginMethod
    public void compartilharTeste(PluginCall call) {
        try {
            final java.io.File dados = arquivo().testeEncerrado(call.getString("arquivo"));
            final Uri uri = androidx.core.content.FileProvider.getUriForFile(
                    getContext(), getContext().getPackageName() + ".fileprovider", dados);
            final Intent compartilhar = new Intent(Intent.ACTION_SEND)
                    .setType("application/x-ndjson")
                    .putExtra(Intent.EXTRA_STREAM, uri)
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            compartilhar.setClipData(android.content.ClipData.newRawUri("Gravacao de teste", uri));
            getActivity().startActivity(Intent.createChooser(compartilhar, "Compartilhar gravacao de teste"));
            call.resolve();
        } catch (IOException | IllegalArgumentException | android.content.ActivityNotFoundException ex) {
            call.reject("nao compartilhou a gravacao", ex);
        }
    }

    @PluginMethod
    public void apagarTeste(PluginCall call) {
        try {
            arquivo().apagarTeste(call.getString("arquivo"));
            call.resolve();
        } catch (IOException | IllegalArgumentException ex) {
            call.reject("nao apagou a gravacao", ex);
        }
    }

    private static String tsDe(String linha) {
        try {
            return new org.json.JSONObject(linha).optString("ts", null);
        } catch (org.json.JSONException ex) {
            return null;
        }
    }

    /** Grava as anotacoes de uma noite (posicao e diario). Etapa 4. */
    @PluginMethod
    public void salvarNotas(PluginCall call) {
        final String nome = call.getString("arquivo");
        final JSObject notas = call.getObject("notas");
        if (nome == null || notas == null) {
            call.reject("arquivo e notas sao obrigatorios");
            return;
        }
        final java.util.Map<String, String> m = new java.util.LinkedHashMap<>();
        final java.util.Iterator<String> chaves = notas.keys();
        while (chaves.hasNext()) {
            final String k = chaves.next();
            m.put(k, notas.optString(k, ""));
        }
        try {
            final JSObject r = new JSObject();
            for (java.util.Map.Entry<String, String> e
                    : NotasDaNoite.salvar(arquivo().pasta(), nome, m).entrySet()) {
                r.put(e.getKey(), e.getValue());
            }
            call.resolve(r);
        } catch (IllegalArgumentException ex) {
            call.reject(ex.getMessage());
        } catch (IOException ex) {
            call.reject("nao gravou as anotacoes", ex);
        }
    }

    @PluginMethod
    public void pedirIsencaoDeBateria(PluginCall call) {
        if (!isento()) {
            final Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS)
                    .setData(Uri.parse("package:" + getContext().getPackageName()));
            getActivity().startActivity(i);
        }
        final JSObject r = new JSObject();
        r.put("isentoDeBateria", isento());
        call.resolve(r);
    }

    private boolean isento() {
        final PowerManager pm = getContext().getSystemService(PowerManager.class);
        return pm.isIgnoringBatteryOptimizations(getContext().getPackageName());
    }
}
