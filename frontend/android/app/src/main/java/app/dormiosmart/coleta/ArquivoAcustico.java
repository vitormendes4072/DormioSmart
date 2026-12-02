package app.dormiosmart.coleta;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/** Persiste somente o resultado por época, ao lado da leitura de movimento já gravada. */
final class ArquivoAcustico {
    private final File pasta;
    private final String sufixo;

    ArquivoAcustico(File pasta, String titular) {
        this.pasta = pasta;
        this.sufixo = ".som-" + UUID.fromString(titular).toString();
    }

    private File arquivo(String noite) throws IOException {
        if (!noite.equals(new File(noite).getName()) || !noite.startsWith("noite-")) {
            throw new IOException("nome da noite inválido");
        }
        return new File(pasta, noite + sufixo);
    }

    void gravar(String noite, String ts, String aceite, String estado, Double rpm, String fonte)
            throws IOException, JSONException {
        JSONObject resumo = new JSONObject();
        resumo.put("aceite", aceite);
        resumo.put("estado", estado);
        resumo.put("rpm", rpm == null ? JSONObject.NULL : rpm);
        resumo.put("fonte", fonte);
        JSONObject registro = new JSONObject().put("ts", ts).put("respiracao_acustica", resumo);
        try (FileOutputStream saida = new FileOutputStream(arquivo(noite), true)) {
            saida.write((registro.toString() + "\n").getBytes(StandardCharsets.UTF_8));
            saida.getFD().sync();
        }
    }

    Map<String, JSONObject> ler(String noite) throws IOException {
        Map<String, JSONObject> medidas = new HashMap<>();
        File origem = arquivo(noite);
        if (!origem.isFile()) return medidas;
        try (BufferedReader entrada = new BufferedReader(new InputStreamReader(
                new FileInputStream(origem), StandardCharsets.UTF_8))) {
            String linha;
            while ((linha = entrada.readLine()) != null) {
                try {
                    JSONObject registro = new JSONObject(linha);
                    medidas.put(registro.getString("ts"), registro.getJSONObject("respiracao_acustica"));
                } catch (JSONException corrompida) {
                    // Um resumo parcial nunca impede o envio do movimento.
                }
            }
        }
        return medidas;
    }

    void apagar() throws IOException {
        File[] arquivos = pasta.listFiles((dir, nome) -> nome.startsWith("noite-") && nome.endsWith(sufixo));
        if (arquivos == null && pasta.exists()) throw new IOException("não listou as medidas acústicas");
        if (arquivos == null) return;
        for (File arquivo : arquivos) {
            if (!arquivo.delete() && arquivo.exists()) throw new IOException("não apagou as medidas acústicas");
        }
    }
}
