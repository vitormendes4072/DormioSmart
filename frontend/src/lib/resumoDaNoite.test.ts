import { describe, expect, it } from "vitest";
import type { LeituraSono } from "../types/sleep";
import { calcularResumoDaNoite } from "./resumoDaNoite";

function sessao(dia: number, proporcao: number, { aparelho = "travesseiro", bancada = false, horas = 3, passo = 30, hora = 2 } = {}) {
  const inicio = new Date(2026, 10, dia, hora).getTime();
  return Array.from({ length: horas * 120 }, (_, i): LeituraSono => {
    const capturada = new Date(inicio + (i + 1) * passo * 1000).toISOString();
    return {
      id: `${aparelho}:${capturada}`, device_id: aparelho, bancada, captured_at: capturada,
      created_at: capturada, epoca_segundos: 30, status: i < horas * 120 * proporcao ? "Movimento" : "Repouso",
      movimento_total: 0, temp: null,
    };
  });
}

describe("Resumo pessoal da noite", () => {
  it("mede os minutos nos trechos cobertos, inclusive quando metade da janela não foi medida", () => {
    const parcial = sessoesComBordasDeDuasHoras();
    const alvo = calcularResumoDaNoite(parcial, "travesseiro");
    expect(alvo?.tempoMs).toBe(3_600_000);
    expect(alvo?.cobertura.janelaMs).toBe(7_200_000);
    expect(alvo?.minutos).toBeCloseTo(6);
    expect(alvo?.curta).toBe(true);
  });

  it("ignora outro aparelho, bancada e registros curtos, e exclui a noite atual", () => {
    const dados = [...sessao(1, 0.5), ...sessao(2, 1, { aparelho: "celular" }),
      ...sessao(3, 1, { aparelho: "outro-travesseiro" }), ...sessao(4, 1, { bancada: true }),
      ...sessao(5, 1, { horas: 2 }), ...sessao(6, 0.25)];
    expect(calcularResumoDaNoite(dados, "travesseiro")).toMatchObject({
      minutos: 15, quantidade: 1, faixa: null, comparacao: null,
    });
  });

  it("exige cinco anteriores e interpola P10 e P90 sem incluir a sessão atual ou futuras", () => {
    const dados = [0, 0.1, 0.2, 0.3, 0.4, 0.2, 1].flatMap((p, i) => sessao(i + 1, p));
    const inicio = new Date(2026, 10, 6, 2).getTime();
    expect(calcularResumoDaNoite(dados, "travesseiro", undefined, new Date(2026, 10, 5, 2).getTime()))
      .toMatchObject({ quantidade: 4, faixa: null });
    const alvo = calcularResumoDaNoite(dados, "travesseiro", undefined, inicio);
    expect(alvo).toMatchObject({ quantidade: 5, minutos: 12, comparacao: "Dentro do seu habitual" });
    expect(alvo?.faixa?.de).toBeCloseTo(2.4);
    expect(alvo?.faixa?.mediana).toBe(12);
    expect(alvo?.faixa?.ate).toBeCloseTo(21.6);
  });

  it("inclui os limites da faixa habitual", () => {
    const dados = [...[0, 0, 0.5, 1, 1].flatMap((p, i) => sessao(i + 1, p)), ...sessao(6, 1)];
    expect(calcularResumoDaNoite(dados, "travesseiro")).toMatchObject({
      comparacao: "Dentro do seu habitual", faixa: { de: 0, mediana: 30, ate: 60 },
    });
  });

  it("usa até 14 noites anteriores e exclui dados ainda cortados na borda", () => {
    const dados = Array.from({ length: 20 }, (_, i) => sessao(i + 1, i < 5 ? 1 : 0)).flat();
    expect(calcularResumoDaNoite(dados, "travesseiro")).toMatchObject({
      quantidade: 14, faixa: { de: 0, mediana: 0, ate: 0 },
    });
    const borda = new Date(2026, 10, 15, 2, 1).getTime();
    expect(calcularResumoDaNoite(dados, "travesseiro", borda)).toMatchObject({
      quantidade: 4, incompleto: true, faixa: null,
    });
    expect(calcularResumoDaNoite(sessao(15, 1), "travesseiro", borda)).toBeNull();
  });

  it("usa a sessão mais longa de um mesmo dia e ignora linhas repetidas", () => {
    const longa = sessao(1, 0.25, { horas: 4, hora: 12 });
    const dados = [...sessao(1, 1), ...longa, ...longa,
      ...[2, 3, 4, 5, 6].flatMap((dia) => sessao(dia, 0.25))];
    expect(calcularResumoDaNoite(dados, "travesseiro")).toMatchObject({
      quantidade: 5, faixa: { de: 15, mediana: 15, ate: 15 },
    });
  });
});

function sessoesComBordasDeDuasHoras() {
  const linhas = sessao(1, 0.1, { horas: 1, passo: 60 });
  const fim = new Date(new Date(linhas[119].captured_at!).getTime() + 30_000).toISOString();
  return [...linhas.slice(0, -1), { ...linhas[119], captured_at: fim, created_at: fim }];
}
