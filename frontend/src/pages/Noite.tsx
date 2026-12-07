import { lazy, Suspense, useState } from "react";
import { useLocation } from "react-router";

import { EtiquetaDeRegistro } from "../components/CartoesDeRegistro";
import { useAuth } from "../contexts/AuthContext";
import { ConsentimentoMicrofone, useMicrofone } from "../components/ConsentimentoMicrofone";
import type { OpcaoMicrofone } from "../lib/microfone";
import { CartaoDaNoite } from "../components/CartaoDaNoite";
import { ListaDeNoites } from "../components/ListaDeNoites";
import { ResumoDaNoite } from "../components/ResumoDaNoite";
import { useDispositivos } from "../hooks/useDispositivos";
import { useEnvioDoCelular } from "../hooks/useEnvioDoCelular";
import { usePerfil } from "../contexts/PerfilContext";
import { consentimentoVigente, registrarConsentimento } from "../lib/consentimento";
import { estaEmModoDemo } from "../lib/demo";
import type { PluginNoite } from "../lib/noiteNativa";
import type { EnviarLote } from "../lib/envioDaNoite";
import { noiteNativaDisponivel } from "../lib/noiteNativa";

/**
 * A noite no app Android (APP-02, etapa 4).
 *
 * Antes: a posição do celular e o preparo. Durante: o registro, com os números
 * que dizem se ele está acontecendo de verdade. Depois: as noites gravadas,
 * o envio e o diário de sono do protocolo.
 *
 * A gravação roda no app Android. O resumo usa o Histórico também na web.
 */
const NoiteDemo = import.meta.env.DEV ? lazy(() => import("./NoiteDemo")) : null;

export function Noite() {
  const { search } = useLocation();
  if (NoiteDemo && estaEmModoDemo(search)) {
    return <Suspense fallback={null}><NoiteDemo /></Suspense>;
  }
  return <NoiteNativa />;
}

function NoiteNativa() {
  const nativo = noiteNativaDisponivel();
  const { usuario, sessao } = useAuth();
  const { perfil, recarregar } = usePerfil();
  // LGPD-12: sem o consentimento vigente, o servidor recusa o envio (403); o
  // envio só se prepara depois dele, e as épocas esperam no aparelho.
  const vigente = consentimentoVigente(perfil);
  const enviar = useEnvioDoCelular(nativo && vigente);
  const consentimento = {
    vigente,
    registrar: async () => {
      await registrarConsentimento();
      await recarregar();
    },
  };
  const microfone = useMicrofone(nativo ? usuario?.id : undefined, vigente);
  const opcao = usuario && sessao ? { ativa: microfone.ativa, titular: usuario.id, jwt: sessao.access_token } : undefined;
  return <ConteudoDaNoite disponivel={nativo} enviar={enviar} consentimento={consentimento}
    resumo={usuario ? (versao) => <ResumoPorAparelho key={usuario.id} versao={versao} /> : undefined}
    microfone={opcao}
    painelMicrofone={nativo && vigente && usuario ? <ConsentimentoMicrofone key={usuario.id}
      titular={usuario.id} ativa={microfone.ativa} atualizar={microfone.atualizar} /> : undefined} />;
}

function ResumoPorAparelho({ versao }: { versao: number }) {
  const { dispositivos, estado } = useDispositivos();
  const { search } = useLocation();
  const [escolhido, setEscolhido] = useState(() => new URLSearchParams(search).get("aparelho"));
  const aparelho = dispositivos.find(({ id }) => id === escolhido) ?? dispositivos[0];
  if (estado !== "pronto" || !aparelho) return estado === "erro"
    ? <p role="status" className="text-sm text-muted-foreground">Não foi possível carregar os aparelhos do resumo.</p>
    : null;

  return (
    <div className="space-y-2">
      {dispositivos.length > 1 && (
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          Aparelho do resumo
          <select className="min-h-11 rounded-lg border border-border bg-card px-2 text-foreground"
            value={aparelho.id} onChange={(e) => setEscolhido(e.target.value)}>
            {dispositivos.map(({ id, nome }) => <option key={id} value={id}>{nome}</option>)}
          </select>
        </label>
      )}
      <ResumoDaNoite key={JSON.stringify([aparelho.id, versao])} aparelho={aparelho.id} nome={aparelho.nome} />
    </div>
  );
}

export function ConteudoDaNoite({ disponivel, plugin, enviar, consentimento, microfone, painelMicrofone, resumo }: {
  disponivel: boolean;
  microfone?: OpcaoMicrofone;
  painelMicrofone?: React.ReactNode;
  resumo?: (versao: number) => React.ReactNode;
  plugin?: PluginNoite;
  enviar?: EnviarLote;
  consentimento?: { vigente: boolean; registrar: () => Promise<void> };
}) {
  const [versao, setVersao] = useState(0);

  return (
    <div className="space-y-6">
      <div>
        <EtiquetaDeRegistro>Registro da noite</EtiquetaDeRegistro>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-foreground sm:text-[27px]">A noite inteira</h1>
      </div>

      {resumo?.(versao)}
      {disponivel ? (
        <>
          <CartaoDaNoite
            plugin={plugin}
            enviar={enviar}
            aoMudar={() => setVersao((v) => v + 1)}
            consentimento={consentimento}
            microfone={microfone}
          />
          {painelMicrofone}
          <div className="space-y-3">
            <h2 className="text-base font-semibold text-foreground">Noites neste aparelho</h2>
            <ListaDeNoites plugin={plugin} recarregar={versao} />
          </div>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">
          O registro da noite inteira só funciona no app Android do Smart Dormio: o navegador desliga o
          sensor quando a tela bloqueia.
        </p>
      )}
    </div>
  );
}
