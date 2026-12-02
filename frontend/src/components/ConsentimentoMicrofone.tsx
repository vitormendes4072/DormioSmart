import { useEffect, useState } from "react";

import { Noite } from "../lib/noiteNativa";
import { aceitarMicrofone, chaveDaRevogacao, consultarMicrofone, ORIENTACAO_MICROFONE, revogarMicrofone } from "../lib/microfone";

export function useMicrofone(titular: string | undefined, vigente: boolean) {
  const [aceite, setAceite] = useState<{ titular: string; ativa: boolean } | null>(null);
  useEffect(() => {
    if (!titular || !vigente) return;
    let atual = true;
    if (localStorage.getItem(chaveDaRevogacao(titular))) return;
    void consultarMicrofone().then((ativa) => {
      if (atual) setAceite({ titular, ativa });
    }).catch(() => {});
    return () => { atual = false; };
  }, [titular, vigente]);
  return {
    ativa: vigente && aceite?.titular === titular && aceite?.ativa === true,
    atualizar: (ativa: boolean) => { if (titular) setAceite({ titular, ativa }); },
  };
}

export function ConsentimentoMicrofone({ titular, ativa, atualizar }: {
  titular: string;
  ativa: boolean;
  atualizar: (ativa: boolean) => void;
}) {
  const chave = chaveDaRevogacao(titular);
  const [painel, setPainel] = useState<"consentir" | "apagar" | null>(
    () => localStorage.getItem(chave) ? "apagar" : null,
  );
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const [mensagem, setMensagem] = useState("");
  const exclusaoPendente = localStorage.getItem(chave) === "apagar";

  async function agir(acao: () => Promise<void>) {
    setOcupado(true);
    setErro("");
    setMensagem("");
    try {
      await acao();
    } catch {
      setErro("Não foi possível concluir a solicitação. Tente novamente.");
    } finally {
      setOcupado(false);
    }
  }

  async function revogar(apagar: boolean) {
    atualizar(false);
    localStorage.setItem(chave, apagar || localStorage.getItem(chave) === "apagar" ? "apagar" : "revogar");
    await Noite.desligarMicrofone({ titular, apagar });
    await revogarMicrofone(apagar);
    localStorage.removeItem(chave);
    if (apagar) {
      setPainel(null);
      setMensagem("Medidas acústicas apagadas. Os registros de movimento foram mantidos.");
    }
  }

  return (
    <section className="space-y-3 rounded-2xl border border-border bg-card p-4" aria-label="Microfone da noite">
      <h2 className="font-semibold">Microfone da noite</h2>
      <p className="text-sm text-muted-foreground">{ativa ? "Autorizado para a próxima noite." : "Desligado."}</p>
      {painel === "consentir" && (
        <section role="dialog" aria-labelledby="titulo-consentimento-acustico"
          className="space-y-3 rounded-xl border border-border p-4 text-sm">
          <h3 id="titulo-consentimento-acustico" className="font-semibold">Consentimento para estimativa acústica</h3>
          <p><strong>O som não é gravado.</strong> O aplicativo usa o microfone quando você toca para iniciar
            a noite. Ele mede o volume e descarta o áudio. Os níveis instantâneos ficam só na memória.</p>
          <p>O aparelho guarda e envia para sua conta apenas o estado da estimativa, a frequência respiratória
            quando detectada e a fonte de áudio, a cada 30 segundos. As medidas de respiração são tratadas
            como <strong>dado de saúde</strong>, assim como as medidas de movimento.</p>
          <p>A estimativa não é diagnóstico e não detecta doenças, ronco nem apneia.</p>
          <p>Se outra pessoa dormir ou falar perto do aparelho, o volume dos sons dela entra nas medidas.
            Use o microfone de preferência quando estiver só. {ORIENTACAO_MICROFONE}</p>
          <p>O uso é opcional. Você pode desligar o microfone a qualquer momento e escolher apagar
            as medidas acústicas salvas, mantendo o movimento.</p>
          <button type="button" disabled={ocupado} className="mr-4 font-semibold text-primary underline"
            onClick={() => void agir(async () => {
              if (localStorage.getItem(chave)) await revogar(localStorage.getItem(chave) === "apagar");
              await aceitarMicrofone();
              localStorage.removeItem(chave);
              atualizar(true);
              setPainel(null);
            })}>Consinto com o uso do microfone</button>
          <button type="button" disabled={ocupado} className="underline" onClick={() => setPainel(null)}>Cancelar</button>
        </section>
      )}
      {painel === "apagar" && (
        <div className="space-y-2 text-sm">
          <p>Você pode apagar as medidas acústicas deste aparelho e da conta, mantendo as medidas de movimento.</p>
          <button type="button" disabled={ocupado} className="mr-4 font-semibold text-destructive underline"
            onClick={() => void agir(() => revogar(true))}>Apagar medidas acústicas</button>
          {!exclusaoPendente && <button type="button" disabled={ocupado} className="underline"
            onClick={() => void agir(async () => {
              if (localStorage.getItem(chave)) await revogar(false);
              setPainel(null);
            })}>Manter medidas</button>}
        </div>
      )}
      {painel === null && (ativa ? (
        <button type="button" disabled={ocupado} className="text-sm font-semibold text-primary underline"
          onClick={() => { setPainel("apagar"); void agir(() => revogar(false)); }}>Desligar microfone</button>
      ) : (
        <div className="flex flex-wrap gap-4 text-sm">
          <button type="button" disabled={ocupado} className="font-semibold text-primary underline"
            onClick={() => setPainel("consentir")}>Ativar microfone</button>
          <button type="button" disabled={ocupado} className="underline"
            onClick={() => setPainel("apagar")}>Gerenciar medidas acústicas</button>
        </div>
      ))}
      {erro && <p role="alert" className="text-sm text-destructive">{erro}</p>}
      {mensagem && <p role="status" className="text-sm">{mensagem}</p>}
    </section>
  );
}
