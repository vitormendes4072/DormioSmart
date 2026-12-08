import { useEffect, useState } from "react";

import { buscarJanelaDoHistorico } from "../lib/api";
import { avaliarCobertura, type Sessao } from "../lib/cobertura";
import { formatarDuracao } from "../lib/metricas";
import { calcularResumoDaNoite, FRASE_DO_RESUMO } from "../lib/resumoDaNoite";

const decimal = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export function ResumoDaNoite({ aparelho, nome, sessaoDoInicio, periodoIncompleto = false }: {
  aparelho: string;
  nome: string;
  sessaoDoInicio?: Sessao;
  periodoIncompleto?: boolean;
}) {
  const [tentativa, setTentativa] = useState(0);
  const [resultado, setResultado] = useState<{
    tentativa: number;
    aparelho: string;
    sessaoDoInicio?: Sessao;
    resumo: ReturnType<typeof calcularResumoDaNoite>;
    erro: boolean;
    truncada: boolean;
  }>();

  useEffect(() => {
    if (periodoIncompleto) return;
    const controle = new AbortController();
    void buscarJanelaDoHistorico({ dispositivo: aparelho }, controle.signal, () => {}, (leituras, borda) =>
      calcularResumoDaNoite(leituras, aparelho, borda, sessaoDoInicio)?.incompleto === false,
    ).then(({ leituras, truncada }) => {
      if (controle.signal.aborted) return;
      const borda = truncada ? Date.parse(leituras.at(-1)?.created_at ?? "") : undefined;
      const resumo = calcularResumoDaNoite(leituras, aparelho, borda, sessaoDoInicio);
      setResultado({ tentativa, aparelho, sessaoDoInicio, resumo, erro: false, truncada });
    }, () => {
      if (!controle.signal.aborted) setResultado({ tentativa, aparelho, sessaoDoInicio, resumo: null, erro: true, truncada: false });
    });
    return () => controle.abort();
  }, [aparelho, sessaoDoInicio, periodoIncompleto, tentativa]);

  const atual = resultado?.tentativa === tentativa && resultado.aparelho === aparelho && resultado.sessaoDoInicio === sessaoDoInicio
    ? resultado : undefined;
  const resumo = atual?.resumo;
  const lacunas = resumo && avaliarCobertura(resumo.cobertura);
  const tempo = resumo && formatarDuracao(resumo.tempoMs).replace(/h (\d+)m$/, "h$1");
  const progresso = resumo && !resumo.incompleto && resumo.quantidade < 5;
  const comparacao = resumo?.comparacao && resumo.faixa &&
    `${resumo.comparacao} (${decimal.format(resumo.faixa.de)} a ${decimal.format(resumo.faixa.ate)})`;

  return (
    <section aria-label="Resumo da noite" className="space-y-2 rounded-2xl border border-border bg-card p-4">
      <h2 className="text-sm font-semibold text-foreground">Resumo da noite · {nome}</h2>
      {periodoIncompleto ? <p role="status" className="text-sm text-muted-foreground">Resumo indisponível para este período incompleto.</p>
        : !atual ? <p role="status" className="text-sm text-muted-foreground">Carregando resumo…</p>
        : atual.erro ? (
          <div className="text-sm text-muted-foreground">
            <p role="status">Não foi possível carregar o resumo.</p>
            <button type="button" className="min-h-11 font-semibold underline" onClick={() => setTentativa((n) => n + 1)}>
              Tentar novamente
            </button>
          </div>
        ) : resumo ? (
          <>
            <p className="text-lg font-semibold tabular-nums text-foreground">
              {resumo.minutos === null ? "Sem registro suficiente" : `${decimal.format(resumo.minutos)} min com movimento por hora medida`}
            </p>
            {comparacao && <p className="text-sm font-medium">{comparacao}</p>}
            {progresso && <p className="text-sm">Conhecendo o seu padrão: {resumo.quantidade} de 5 noites</p>}
            {resumo.curta && <p className="text-sm text-muted-foreground">Registro curto para a comparação.</p>}
            {resumo.incompleto && <p className="text-sm text-muted-foreground">Histórico parcial. Comparação indisponível.</p>}
            <p className="text-sm text-muted-foreground">
              {tempo} medidas{lacunas ? " · Parte do período ficou sem registro." : ""}
            </p>
          </>
        ) : <p role="status" className="text-sm text-muted-foreground">
          {atual.truncada ? "Histórico parcial. Resumo indisponível." : sessaoDoInicio === undefined ? "Ainda não há registros neste aparelho." : "Resumo indisponível para esta sessão."}
        </p>}
      <p className="border-t border-border pt-2 text-xs text-muted-foreground">{FRASE_DO_RESUMO}</p>
    </section>
  );
}
