import type { LeituraSono } from "../src/types/sleep";

export function epocasDaSessao(
  aparelho: string,
  inicio: number,
  quantidade: number,
  movimentos = 0,
  atraso: (indice: number) => number = () => 0,
): LeituraSono[] {
  return Array.from({ length: quantidade }, (_, indice) => {
    const instante = new Date(inicio + (indice + 1) * 30_000 + atraso(indice)).toISOString();
    const movimento = Math.floor((indice + 1) * movimentos / quantidade) > Math.floor(indice * movimentos / quantidade);
    return {
      id: aparelho + "-" + instante, device_id: aparelho, epoca_segundos: 30, bancada: false,
      captured_at: instante, created_at: instante, status: movimento ? "Movimento" : "Repouso",
      movimento_total: movimento ? 10.3 : 9.82, temp: null,
    };
  });
}

// Dados sintéticos. Preservam a página cheia, a pausa e as proporções exibidas em 07/12.
export function noiteDeSeteDeDezembro() {
  const travesseiro = epocasDaSessao("p", new Date(2026, 11, 7, 3, 28, 20).getTime(), 1159, 65,
    (i) => (i > 0 ? 63_000 : 0) + (i >= 600 ? 8_000 : 0));
  const celular = epocasDaSessao("c", new Date(2026, 11, 7, 3, 32, 21).getTime(), 1170, 18);
  const datas = [21, 22, 23, 24, 3, 4, 5, 6];
  const movimentoP = [43, 44, 49, 54, 60, 65, 71, 75];
  const movimentoC = [7, 9, 11, 12, 14, 18, 31, 37];
  const anteriores = datas.flatMap((dia, i) => {
    const inicio = new Date(2026, i < 4 ? 10 : 11, dia, 1).getTime();
    return [
      ...epocasDaSessao("p", inicio, 900, movimentoP[i]),
      ...epocasDaSessao("c", inicio + 600_000, 990, movimentoC[i]),
    ];
  });
  return [...travesseiro, ...celular, ...anteriores].sort((a, b) =>
    b.created_at.localeCompare(a.created_at) || b.id!.localeCompare(a.id!));
}

export function paginaDeEpocas(leituras: LeituraSono[], consulta: URLSearchParams) {
  const id = consulta.get("device");
  const desde = consulta.get("desde") ?? "";
  const ate = consulta.get("ate") ?? "\uffff";
  const cursorTempo = consulta.get("cursor_tempo");
  const cursorId = consulta.get("cursor_id") ?? "";
  const limite = Number(consulta.get("limite") ?? 20);
  return leituras.filter((leitura) => {
    const { id: linha, created_at: chegada, captured_at: captura } = leitura;
    const medicao = captura ?? chegada;
    return (!id || leitura.device_id === id) && medicao >= desde && medicao <= ate
      && (cursorTempo === null || chegada < cursorTempo || (chegada === cursorTempo && (linha ?? "") < cursorId));
  }).slice(0, limite);
}
