import type { LeituraSono } from "../types/sleep";
import { PAUSA_DENTRO_DA_SESSAO_MS, type Sessao } from "./cobertura";
import { agruparMesmoPeriodo } from "./mesmoPeriodo";
import { sessoesDaMarca } from "./trecho";

export function noiteDoInicio(leituras: LeituraSono[]) {
  const porId = new Map<string, LeituraSono[]>();
  for (const leitura of leituras) {
    const id = leitura.device_id;
    if (!id) continue;
    const grupo = porId.get(id);
    if (grupo) grupo.push(leitura);
    else porId.set(id, [leitura]);
  }
  const sessoes = [...porId]
    .flatMap(([aparelho, doAparelho]) => sessoesDaMarca(doAparelho, false)
      .map((sessao) => ({ ...sessao, aparelho })))
    .sort((a, b) => b.fim - a.fim || b.inicio - a.inicio);

  const ultima = sessoes[0];
  if (!ultima) return { exibidas: [], fora: 0 };
  const grupos = agruparMesmoPeriodo(sessoes);
  const grupo = grupos.find((candidato) => candidato.includes(ultima)) ?? [ultima];
  const porAparelho = new Map<string, typeof ultima>();
  for (const sessao of grupo) {
    if ((porAparelho.get(sessao.aparelho)?.fim ?? -Infinity) < sessao.fim) {
      porAparelho.set(sessao.aparelho, sessao);
    }
  }
  const ordenadas = [...porAparelho.values()].sort((a, b) => b.fim - a.fim || b.inicio - a.inicio);
  return { exibidas: ordenadas.slice(0, 2), fora: Math.max(0, ordenadas.length - 2) };
}

export function comecoDaSessaoEmAberto(sessao: Sessao, limiteDeChegada: number | undefined) {
  // Pode haver outra época antes do início ainda dentro da pausa que une os blocos.
  return limiteDeChegada !== undefined
    && (!Number.isFinite(limiteDeChegada) || limiteDeChegada >= sessao.inicio - PAUSA_DENTRO_DA_SESSAO_MS);
}
