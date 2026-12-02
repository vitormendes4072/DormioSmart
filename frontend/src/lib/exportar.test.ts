import { describe, expect, it } from "vitest";

import type { LeituraSono } from "../types/sleep";
import { COLUNAS, gerarCsv, nomeDoArquivo } from "./exportar";

const leitura = (extra: Partial<LeituraSono> = {}): LeituraSono => ({
  created_at: "2026-08-19T03:00:00.000Z",
  movimento_total: 9.81,
  temp: 32,
  status: "Repouso",
  ...extra,
});

describe("gerarCsv", () => {
  it("comeca pelo cabecalho com todas as colunas", () => {
    const linhas = gerarCsv([]).split("\r\n");
    expect(linhas[0]).toBe(COLUNAS.join(","));
  });

  it("exporta origem_temperatura por aparelho e deixa a origem vazia sem medição ou tipo", () => {
    const aparelhos = [
      { id: "p", tipo: "travesseiro" as const },
      { id: "c", tipo: "celular" as const },
    ].map((d) => ({ ...d, nome: d.id, created_at: "", last_seen_at: null, revoked_at: null }));
    const [cabecalho, ...linhas] = gerarCsv([
      leitura({ device_id: "p", sensor: "MPU6050" }),
      leitura({ device_id: "p", sensor: "MPU6500" }),
      leitura({ device_id: "p", sensor: "desconhecido" }),
      leitura({ device_id: "p", sensor: null }),
      leitura({ device_id: "p" }),
      leitura({ device_id: "p", sensor: "MPU6500", temp: null }),
      leitura({ device_id: "c" }),
      leitura({ device_id: "c", temp: null }),
      leitura({ device_id: "antigo" }),
    ], aparelhos).split("\r\n");
    const colunas = cabecalho.split(",");
    expect(colunas).toContain("temperatura");
    expect(colunas).toContain("origem_temperatura");
    expect(linhas.map((linha) => linha.split(",")[colunas.indexOf("origem_temperatura")]))
      .toEqual([
        "Chip MPU6050", "Chip MPU6500", "Chip do sensor", "Chip do sensor",
        "Chip do sensor", "", "Bateria", "", "",
      ]);
  });

  it("gera so o cabecalho quando nao ha leitura", () => {
    expect(gerarCsv([]).split("\r\n")).toHaveLength(1);
  });

  it("usa CRLF, que e o que o Excel espera", () => {
    expect(gerarCsv([leitura()])).toContain("\r\n");
  });

  it("inclui a intensidade derivada, que e a coluna util para actigrafia", () => {
    const csv = gerarCsv([leitura({ movimento_total: 11.81 })]);
    expect(csv).toContain("2.0000");
  });

  it("marca com 1 a época de bancada (DATA-16) e leva todas para o CSV", () => {
    const csv = gerarCsv([leitura({ bancada: true }), leitura({ bancada: false }), leitura()]);
    const [cabecalho, marcada, normal, antiga] = csv.split("\r\n");
    const indice = cabecalho.split(",").indexOf("bancada");
    expect([marcada, normal, antiga].map((linha) => linha.split(",")[indice])).toEqual(["1", "0", "0"]);
  });

  it("marca movimento com 1 e repouso com 0", () => {
    const csv = gerarCsv([leitura({ status: "Movimento" }), leitura({ status: "Repouso" })]);
    const [, primeira, segunda] = csv.split("\r\n");
    expect(primeira.endsWith(",1,,0,,,")).toBe(true);
    expect(segunda.endsWith(",0,,0,,,")).toBe(true);
  });

  it("reconhece o rotulo legado ao marcar movimento", () => {
    const csv = gerarCsv([leitura({ status: "Movimento Detectado!" })]);
    expect(csv.split("\r\n")[1].endsWith(",1,,0,,,")).toBe(true);
  });

  it("deixa a celula vazia quando o campo e nulo, sem escrever 'null'", () => {
    const csv = gerarCsv([leitura({ movimento_total: null, temp: null, status: null })]);
    const linha = csv.split("\r\n")[1];
    expect(linha).not.toContain("null");
    // A primeira celula e `captured_at`, ausente nesta leitura.
    expect(linha).toBe(",2026-08-19T03:00:00.000Z,,,,,0,,0,,,");
  });

  it("exporta somente as medidas acústicas por época", () => {
    const [cabecalho, detectada, inconclusiva] = gerarCsv([
      leitura({ respiracao_estado: "detectada", respiracao_rpm: 12.3, respiracao_fonte: "VOICE_RECOGNITION" }),
      leitura({ respiracao_estado: "inconclusiva", respiracao_fonte: "mista" }),
    ]).split("\r\n");
    expect(cabecalho.split(",").slice(-3)).toEqual(["respiracao_estado", "respiracao_rpm", "respiracao_fonte"]);
    expect(detectada.split(",").slice(-3)).toEqual(["detectada", "12.3", "VOICE_RECOGNITION"]);
    expect(inconclusiva.split(",").slice(-3)).toEqual(["inconclusiva", "", "mista"]);
  });

  // ── DASH-12 ────────────────────────────────────────────────────────────

  it("exporta o instante da medicao e o da chegada em colunas separadas", () => {
    const csv = gerarCsv([
      leitura({ captured_at: "2026-08-19T02:59:57.000Z" }),
    ]);
    const linha = csv.split("\r\n")[1];
    expect(linha.startsWith("2026-08-19T02:59:57.000Z,2026-08-19T03:00:00.000Z")).toBe(true);
  });

  it("deixa `captured_at` vazio na linha antiga, sem copiar a hora de chegada", () => {
    // Copiar `created_at` para a coluna da medicao afirmaria que o
    // dispositivo declarou um instante que ele nunca declarou. Vazio e o
    // registro honesto de "nao foi declarado".
    const linha = gerarCsv([leitura()]).split("\r\n")[1];
    expect(linha.startsWith(",2026-08-19T03:00:00.000Z")).toBe(true);
  });

  it("escapa campo com virgula para nao desalinhar as colunas", () => {
    const csv = gerarCsv([leitura({ status: "Movimento, forte" })]);
    expect(csv).toContain('"Movimento, forte"');
    // 6 colunas: o campo escapado nao pode ter virado duas.
    expect(csv.split("\r\n")[1].split(",").length).toBeGreaterThan(6);
    expect(csv).toMatch(/"Movimento, forte"/);
  });

  it("duplica aspas dentro do campo, conforme a RFC 4180", () => {
    const csv = gerarCsv([leitura({ status: 'diz "movimento"' })]);
    expect(csv).toContain('"diz ""movimento"""');
  });

  it("escapa quebra de linha embutida", () => {
    const csv = gerarCsv([leitura({ status: "linha1\nlinha2" })]);
    expect(csv).toContain('"linha1\nlinha2"');
  });
});

describe("nomeDoArquivo", () => {
  it("carrega data e hora para nao sobrescrever exportacao anterior", () => {
    const nome = nomeDoArquivo(new Date(2026, 7, 19, 22, 45));
    expect(nome).toBe("dormio-smart-leituras-2026-08-19-2245.csv");
  });

  it("preenche mes e dia com zero a esquerda", () => {
    expect(nomeDoArquivo(new Date(2026, 0, 5, 9, 7))).toContain("2026-01-05-0907");
  });
});
