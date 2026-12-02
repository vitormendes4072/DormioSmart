/**
 * Exportacao das leituras em CSV.
 *
 * Serve a dois propositos: o usuario levar embora o proprio dado (LGPD, e a
 * secao "Conta e Privacidade" promete isso) e a analise externa — planilha, R,
 * Python — que e o caminho natural para o trabalho de validacao do TCC.
 */
import { ehMovimento, intensidade, type LeituraSono } from "../types/sleep";
import { origemDaTemperatura, type Dispositivo } from "./dispositivos";

/**
 * `captured_at` vem antes de `created_at` de proposito (DASH-12).
 *
 * Sao coisas diferentes: `captured_at` e o instante em que o dispositivo
 * MEDIU, `created_at` e o instante em que a linha CHEGOU ao banco. Quem for
 * analisar a serie no R ou no Python precisa da primeira — a segunda carrega
 * latencia de rede, e vai carregar o atraso inteiro do buffer offline quando
 * o `HW-05` existir. As duas vao no arquivo porque a diferenca entre elas e
 * ela propria um dado sobre a captacao.
 *
 * `captured_at` fica vazio nas linhas gravadas antes do campo entrar no
 * `select` — vazio e o registro honesto de "nao foi declarado".
 */
export const COLUNAS = [
  "captured_at",
  "created_at",
  "movimento_total",
  "intensidade",
  "temperatura",
  "status",
  "movimento",
  "origem_temperatura",
  // DATA-16: a época que o titular marcou como bancada/teste. O CSV é a
  // portabilidade dos dados (LGPD, art. 18, V): vai tudo, com a marca, e quem
  // analisa decide. O painel e as análises do servidor é que a deixam de fora.
  "bancada",
  "respiracao_estado",
  "respiracao_rpm",
  "respiracao_fonte",
] as const;

/**
 * O valor da coluna `origem_temperatura`. E contrato do arquivo: nao acompanha
 * o rotulo da tela, que o UI-39 trocou por "Chip do sensor".
 */
function origemNoCsv(
  tipo: Dispositivo["tipo"] | undefined,
  sensor: LeituraSono["sensor"],
): string | null {
  if (sensor === "MPU6050" || sensor === "MPU6500") return "Chip " + sensor;
  if (sensor === "desconhecido") return "Chip do sensor";
  return origemDaTemperatura(tipo);
}

/**
 * Escapa um campo para CSV (RFC 4180).
 *
 * Necessario de verdade: `status` e texto livre vindo do dispositivo. Um
 * rotulo com virgula — "Movimento Detectado!" ja tem pontuacao — quebraria o
 * alinhamento das colunas em qualquer planilha.
 */
function escapar(valor: string | number | null): string {
  if (valor === null || valor === undefined) return "";
  const texto = String(valor);
  if (/[",\r\n]/.test(texto)) {
    return `"${texto.replace(/"/g, '""')}"`;
  }
  return texto;
}

export function gerarCsv(leituras: LeituraSono[], dispositivos: Dispositivo[] = []): string {
  const tipos = new Map(dispositivos.map(({ id, tipo }) => [id, tipo]));
  const linhas = [COLUNAS.join(",")];

  for (const leitura of leituras) {
    const valor = intensidade(leitura);
    linhas.push(
      [
        escapar(leitura.captured_at ?? null),
        escapar(leitura.created_at),
        escapar(leitura.movimento_total),
        // Intensidade e derivada, nao vem do banco. Vai junto por conveniencia
        // de quem analisa — e a coluna que realmente interessa na actigrafia.
        escapar(valor === null ? null : valor.toFixed(4)),
        escapar(leitura.temp),
        escapar(leitura.status),
        escapar(ehMovimento(leitura.status) ? "1" : "0"),
        escapar(leitura.temp == null ? null : origemNoCsv(tipos.get(leitura.device_id ?? ""), leitura.sensor)),
        escapar(leitura.bancada === true ? "1" : "0"),
        escapar(leitura.respiracao_estado ?? null),
        escapar(leitura.respiracao_rpm ?? null),
        escapar(leitura.respiracao_fonte ?? null),
      ].join(","),
    );
  }

  // CRLF conforme a RFC; e o que o Excel espera.
  return linhas.join("\r\n");
}

export function nomeDoArquivo(agora: Date = new Date()): string {
  const p = (n: number) => String(n).padStart(2, "0");
  const data = `${agora.getFullYear()}-${p(agora.getMonth() + 1)}-${p(agora.getDate())}`;
  const hora = `${p(agora.getHours())}${p(agora.getMinutes())}`;
  return `dormio-smart-leituras-${data}-${hora}.csv`;
}

/** Dispara o download no navegador. */
export function baixarCsv(leituras: LeituraSono[], dispositivos: Dispositivo[]) {
  // BOM UTF-8: sem ele o Excel no Windows abre "Terça" como "TerÃ§a".
  const conteudo = "﻿" + gerarCsv(leituras, dispositivos);
  const blob = new Blob([conteudo], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);

  const link = document.createElement("a");
  link.href = url;
  link.download = nomeDoArquivo();
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);

  // Libera a memoria do blob; sem isso ele fica retido ate a aba fechar.
  URL.revokeObjectURL(url);
}
