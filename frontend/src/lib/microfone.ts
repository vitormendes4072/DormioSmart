import { requisitarJson } from "./api";

const CAMINHO = "/api/me/consentimento-microfone";
const VERSAO_MICROFONE = "microfone-v1";
export const ORIENTACAO_MICROFONE = "Coloque o celular no colchão, ao lado do tronco.";

export function chaveDaRevogacao(titular: string) {
  return `microfone-revogacao-v1-${titular}`;
}

type Recibo = { aceite: string; versao: string };
export type OpcaoMicrofone = { ativa: boolean; titular: string; jwt: string };

export async function consultarMicrofone() {
  const resposta = await requisitarJson<{ consentimento: Recibo | null }>(CAMINHO, { cache: "no-store" });
  return resposta.consentimento?.versao === VERSAO_MICROFONE;
}

export async function aceitarMicrofone() {
  const resposta = await requisitarJson<{ consentimento: Recibo | null }>(CAMINHO, {
    method: "POST",
    body: JSON.stringify({ versao: VERSAO_MICROFONE }),
  });
  if (resposta.consentimento?.versao !== VERSAO_MICROFONE) throw new Error("O aceite não foi confirmado.");
}

export async function revogarMicrofone(apagar: boolean) {
  await requisitarJson<{ apagadas: number }>(CAMINHO, {
    method: "DELETE", body: JSON.stringify({ apagar }),
  });
}
