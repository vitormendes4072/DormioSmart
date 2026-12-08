import type { Sessao } from "./cobertura";
import { calcularMetricas } from "./metricas";
import { sessoesDaMarca } from "./trecho";
import type { LeituraSono } from "../types/sleep";

const TRES_HORAS_MS = 3 * 3_600_000;
const MAXIMO_ANTERIORES = 14;
const MINIMO_ANTERIORES = 5;

export const FRASE_DO_RESUMO =
  "Compara esta noite só com as suas noites anteriores neste aparelho. Não é uma avaliação do sono.";

function percentil(ordenados: number[], p: number) {
  const posicao = (ordenados.length - 1) * p;
  const indice = Math.floor(posicao);
  return ordenados[indice] + (ordenados[Math.ceil(posicao)] - ordenados[indice]) * (posicao - indice);
}

function diaLocal(inicio: number) {
  const data = new Date(inicio);
  return new Date(data.getFullYear(), data.getMonth(), data.getDate()).getTime();
}

export function calcularResumoDaNoite(
  leituras: LeituraSono[],
  aparelho: string,
  limiteDeChegada?: number,
  noiteDoRecorte?: number | Sessao,
) {
  // O limite vem do cursor de chegada. Uma sessão que começou antes dele
  // pode continuar na próxima página, mesmo se já houver uma lacuna visível.
  const unicas = new Set<string>();
  const doAparelho = leituras.filter((leitura) => {
    if (!aparelho || leitura.device_id !== aparelho) return false;
    if (!leitura.id) return true;
    if (unicas.has(leitura.id)) return false;
    unicas.add(leitura.id);
    return true;
  });
  const sessoes = sessoesDaMarca(doAparelho, false)
    .filter(({ inicio }) => limiteDeChegada === undefined || inicio > limiteDeChegada);
  const noite = typeof noiteDoRecorte === "object" ? noiteDoRecorte
    : noiteDoRecorte === undefined ? sessoes.at(-1) : sessoes.find(({ inicio }) => inicio === noiteDoRecorte);
  if (!noite) return null;

  const m = calcularMetricas(noite.leituras);
  const tempoMs = m.cobertura.tempoCobertoMs;
  const minutos = m.fracaoEmMovimento === null ? null : m.fracaoEmMovimento * 60;
  const curta = tempoMs < TRES_HORAS_MS;
  const anteriores = new Map<number, { tempo: number; minutos: number }>();
  const diaDaNoite = diaLocal(noite.inicio);
  for (const sessao of sessoes) {
    const dia = diaLocal(sessao.inicio);
    if (dia >= diaDaNoite || (limiteDeChegada !== undefined && dia <= limiteDeChegada)) continue;
    const { cobertura, fracaoEmMovimento } = calcularMetricas(sessao.leituras);
    const tempo = cobertura.tempoCobertoMs;
    if (tempo >= TRES_HORAS_MS && fracaoEmMovimento !== null && tempo > (anteriores.get(dia)?.tempo ?? 0)) {
      anteriores.set(dia, { tempo, minutos: fracaoEmMovimento * 60 });
    }
  }
  const valores = [...anteriores.values()].slice(-MAXIMO_ANTERIORES).map((a) => a.minutos).sort((a, b) => a - b);
  const quantidade = valores.length;
  const incompleto = limiteDeChegada !== undefined && quantidade < MAXIMO_ANTERIORES;
  const faixa = !incompleto && !curta && minutos !== null && quantidade >= MINIMO_ANTERIORES
    ? { de: percentil(valores, 0.1), mediana: percentil(valores, 0.5), ate: percentil(valores, 0.9) }
    : null;
  const comparacao = faixa && minutos !== null
    ? minutos < faixa.de ? "Menos que o seu habitual" : minutos > faixa.ate ? "Mais que o seu habitual" : "Dentro do seu habitual"
    : null;
  return { inicio: noite.inicio, tempoMs, minutos, curta, quantidade, incompleto, faixa, comparacao, cobertura: m.cobertura };
}
