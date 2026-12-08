import { useEffect, useMemo, useState } from "react";

import { buscarJanelaDoHistorico, LIMITE_DO_PAINEL } from "../lib/api";
import { comecoDaSessaoEmAberto, noiteDoInicio } from "../lib/noiteDoInicio";
import type { LeituraSono } from "../types/sleep";

type Resultado = Awaited<ReturnType<typeof buscarJanelaDoHistorico>>;

export function useUltimaNoiteDoInicio(primeiraPagina: LeituraSono[] | null) {
  const [resposta, setResposta] = useState<{ primeiraPagina: LeituraSono[]; dados: Resultado }>();
  const inicial = useMemo(() => primeiraPagina ? noiteDoInicio(primeiraPagina) : null, [primeiraPagina]);
  const podeCompletar = primeiraPagina?.length === LIMITE_DO_PAINEL && Boolean(inicial?.exibidas.length);

  useEffect(() => {
    if (!primeiraPagina || !podeCompletar) return;
    const controle = new AbortController();
    void buscarJanelaDoHistorico({}, controle.signal, () => {}, (leituras, borda) => {
      const { exibidas } = noiteDoInicio(leituras);
      return exibidas.length > 0 && exibidas.every((sessao) => !comecoDaSessaoEmAberto(sessao, borda));
    }, primeiraPagina).then(
      (dados) => {
        if (!controle.signal.aborted) setResposta({ primeiraPagina, dados });
      },
      () => {
        if (!controle.signal.aborted) setResposta({ primeiraPagina, dados: { leituras: primeiraPagina, truncada: true } });
      },
    );
    return () => controle.abort();
  }, [podeCompletar, primeiraPagina]);

  return useMemo(() => {
    if (!primeiraPagina || !inicial) return null;
    if (!podeCompletar) return { ...inicial, carregando: false, limiteDeChegada: undefined };
    const atual = resposta?.primeiraPagina === primeiraPagina ? resposta.dados : undefined;
    const limiteDeChegada = atual?.truncada ? Date.parse(atual.leituras.at(-1)?.created_at ?? "") : undefined;
    return {
      ...(atual && atual.leituras !== primeiraPagina ? noiteDoInicio(atual.leituras) : inicial),
      carregando: atual === undefined,
      limiteDeChegada,
    };
  }, [inicial, podeCompletar, primeiraPagina, resposta]);
}
