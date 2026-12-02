package app.dormiosmart.coleta;

import org.json.JSONObject;

import java.io.InputStream;
import java.net.URL;
import java.util.Scanner;
import java.util.UUID;

import javax.net.ssl.HttpsURLConnection;

final class ConsentimentoMicrofone {
    private static ConsentimentoMicrofone proximo;
    final String titular;
    final String aceite;
    private final String toque = UUID.randomUUID().toString();

    private ConsentimentoMicrofone(String titular, String aceite) {
        this.titular = UUID.fromString(titular).toString();
        this.aceite = UUID.fromString(aceite).toString();
    }

    static ConsentimentoMicrofone verificar(String jwt) {
        if (jwt == null) return null;
        HttpsURLConnection conexao = null;
        try {
            String base = BuildConfig.BACKEND_DO_APP.replaceAll("/+$", "");
            URL url = new URL(base + "/api/me/consentimento-microfone");
            if (!"https".equals(url.getProtocol()) || url.getUserInfo() != null
                    || !"/api/me/consentimento-microfone".equals(url.getPath())) return null;
            conexao = (HttpsURLConnection) url.openConnection();
            conexao.setInstanceFollowRedirects(false);
            conexao.setConnectTimeout(4000);
            conexao.setReadTimeout(4000);
            conexao.setUseCaches(false);
            conexao.setRequestProperty("Authorization", "Bearer " + jwt);
            if (conexao.getResponseCode() != 200) return null;
            try (InputStream fluxo = conexao.getInputStream();
                 Scanner entrada = new Scanner(fluxo, "UTF-8").useDelimiter("\\A")) {
                if (!entrada.hasNext()) return null;
                JSONObject resposta = new JSONObject(entrada.next());
                JSONObject recibo = resposta.optJSONObject("consentimento");
                if (recibo == null || !"microfone-v1".equals(recibo.optString("versao"))) return null;
                return new ConsentimentoMicrofone(resposta.getString("titular"), recibo.getString("aceite"));
            }
        } catch (Exception indisponivel) {
            // Sem confirmação vigente o serviço pode iniciar somente movimento.
            return null;
        } finally {
            if (conexao != null) conexao.disconnect();
        }
    }

    static synchronized String autorizar(ConsentimentoMicrofone aceite) {
        proximo = aceite;
        return aceite == null ? null : aceite.toque;
    }

    static synchronized ConsentimentoMicrofone consumir(String toque) {
        if (proximo == null || !proximo.toque.equals(toque)) return null;
        ConsentimentoMicrofone aceite = proximo;
        proximo = null;
        return aceite;
    }
}
