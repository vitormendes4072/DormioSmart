/**
 * Cliente da API do Smart Dormio.
 *
 * Todo acesso a `/api/*` passa por aqui. Em desenvolvimento o Vite faz proxy
 * para o Flask local (ver vite.config.ts); em producao quem roteia e o
 * vercel.json (UI-08). Por isso os caminhos sao sempre relativos.
 *
 * A excecao e o app Android (APP-02): empacotado pelo Capacitor, o site roda
 * em `https://localhost`, e um caminho relativo iria para o proprio aparelho.
 * O build do app define `VITE_API_BASE` com o endereco do backend; o build do
 * site nao define, e tudo continua relativo.
 */
import { mensagemDoServidor } from "./mensagemDoServidor";
import type { LeituraSono } from "../types/sleep";
import { ehBancada, impressaoDosIds, type Trecho } from "./trecho";

/** Prefixo do backend: vazio no site, o endereco completo no app (APP-02). */
export function urlDaApi(caminho: string, base: string = import.meta.env.VITE_API_BASE ?? ""): string {
  return base.replace(/\/+$/, "") + caminho;
}

/** Erro de API com o status HTTP preservado, para a UI decidir o que fazer
 *  (401 leva ao login, 503 e falha temporaria, etc.). */
export class ErroApi extends Error {
  readonly status: number;

  constructor(status: number, mensagem: string, readonly detalhe?: string) {
    super(mensagem);
    this.name = "ErroApi";
    this.status = status;
  }

  get naoAutorizado() {
    return this.status === 401;
  }
}

/**
 * Fonte do JWT da sessao.
 *
 * Fica como funcao injetavel para que este modulo nao dependa do Supabase: o
 * AUTH-01 registra o provedor de verdade sem tocar neste arquivo. Enquanto
 * isso nao acontece, devolve null e as requisicoes seguem sem Authorization —
 * o backend responde 401, que e o comportamento correto e honesto.
 */
type ProvedorDeToken = () => string | null;

let obterToken: ProvedorDeToken | null = null;

export function definirProvedorDeToken(provedor: ProvedorDeToken | null) {
  obterToken = provedor;
}

/** Callback disparado em 401, registrado pelo AUTH-04 para levar ao login. */
let aoPerderSessao: (() => void) | null = null;

export function definirCallbackDeSessaoExpirada(callback: (() => void) | null) {
  aoPerderSessao = callback;
}

/**
 * Requisicao autenticada a API, com resposta JSON.
 *
 * Exportada a partir do AUTH-05: alem da leitura do historico, o app passou a
 * criar, renomear e revogar dispositivos. Toda chamada a `/api/*` passa por
 * aqui para que a injecao do JWT e o tratamento de 401 sejam automaticos.
 */
export async function requisitarJson<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const cabecalhos = new Headers(opcoes.headers);
  cabecalhos.set("Accept", "application/json");
  // O backend so aceita JSON; definir aqui evita repetir em cada chamada.
  if (opcoes.body && !cabecalhos.has("Content-Type")) {
    cabecalhos.set("Content-Type", "application/json");
  }

  const token = obterToken?.() ?? null;
  if (token) cabecalhos.set("Authorization", `Bearer ${token}`);

  let resposta: Response;
  try {
    resposta = await fetch(urlDaApi(caminho), { ...opcoes, headers: cabecalhos });
  } catch {
    // Falha de rede nao tem status HTTP. Usamos 0 para distinguir de qualquer
    // resposta real do servidor.
    throw new ErroApi(0, "Não foi possível conectar ao servidor.");
  }

  if (resposta.status === 401) {
    // A resposta pode pertencer a uma sessão que já foi trocada ou renovada.
    if (token === (obterToken?.() ?? null)) aoPerderSessao?.();
    throw new ErroApi(401, "Sessão expirada. Entre novamente.");
  }

  if (!resposta.ok) {
    const { mensagem, detalhe } = await extrairMensagemDeErro(resposta);
    throw new ErroApi(resposta.status, mensagem, detalhe);
  }

  return (await resposta.json()) as T;
}

/** O backend devolve `{"error": "..."}` nas falhas (ver contrato, secao 5).
 *  Se o corpo nao for JSON, cai para uma mensagem generica em vez de estourar. */
async function extrairMensagemDeErro(resposta: Response) {
  try {
    const corpo = (await resposta.json()) as { error?: unknown } | null;
    if (corpo?.error) return mensagemDoServidor(corpo.error);
  } catch {
    // corpo vazio ou nao-JSON — segue para a mensagem generica
  }
  return mensagemDoServidor(null);
}

/**
 * Historico de leituras do usuario autenticado, mais recentes primeiro.
 *
 * O backend garante array — nunca 500 (FIX-01). Ainda assim conferimos o tipo:
 * a UI quebraria feio se viesse outra coisa, e o custo da checagem e zero.
 */
/**
 * Quantas leituras o painel pede (DASH-13).
 *
 * ── O DEFEITO QUE ISTO CONSERTA ─────────────────────────────────────────
 *
 * O frontend nunca mandava `limite`, e o backend assume 20 (`LIMITE_PADRAO`
 * em `consulta.py`). Toda a maquina de cobertura, lacuna e sessao operava
 * sobre, no maximo, as 20 linhas mais recentes — **dez minutos de celular**.
 *
 * Nao era erro de matematica: era a tela nao ter os dados para os quais ela
 * foi feita. O card "Medido · N% de <janela>" e o seletor "Ver todas (N
 * sessoes)" descreviam esse recorte de dez minutos como se fosse a captacao
 * inteira, e nenhuma captura de tela de uma noite real era possivel.
 *
 * ── POR QUE 2000 ────────────────────────────────────────────────────────
 *
 * E o teto do backend (`LIMITE_MAXIMO`), e a conta fecha: uma noite de 8 h
 * agregada em epocas de 60 s da ~480 linhas; em epocas de 30 s, ~960. 2000
 * cobre a noite mais recente com folga para a anterior, que e o que o
 * seletor de sessao precisa para existir.
 *
 * Pedir mais exigiria paginacao — e paginar antes de haver uma noite real
 * gravada seria resolver um problema que ainda nao aconteceu.
 */
export const LIMITE_DO_PAINEL = 2000;

export type FiltroDeHistorico = {
  /** Recorta por instrumento. Ausente = todos os dispositivos do usuario. */
  dispositivo?: string | null;
  desde?: string | null;
  ate?: string | null;
  limite?: number | null;
};

/** Monta a query string, omitindo o que nao foi pedido.
 *
 * Exportada para teste: montar parametro errado e o tipo de bug que so
 * aparece em producao, como uma tela vazia sem explicacao.
 */
export function montarConsultaDeHistorico(filtro: FiltroDeHistorico = {}): string {
  const parametros = new URLSearchParams();
  if (filtro.dispositivo) parametros.set("device", filtro.dispositivo);
  if (filtro.desde) parametros.set("desde", filtro.desde);
  if (filtro.ate) parametros.set("ate", filtro.ate);
  if (filtro.limite != null) parametros.set("limite", String(filtro.limite));
  const query = parametros.toString();
  return query ? `/api/sleep-history?${query}` : "/api/sleep-history";
}

export async function buscarHistorico(filtro: FiltroDeHistorico = {}, exigirLista = false): Promise<LeituraSono[]> {
  const dados = await requisitarJson<unknown>(montarConsultaDeHistorico(filtro));
  if (exigirLista && !Array.isArray(dados)) throw new Error("Resposta de histórico inválida.");
  return Array.isArray(dados) ? (dados as LeituraSono[]) : [];
}

type CursorHistorico = { created_at: string; id: string };

async function paginaDoHistorico(
  filtro: FiltroDeHistorico,
  cursor: CursorHistorico | null,
  signal?: AbortSignal,
): Promise<LeituraSono[]> {
  signal?.throwIfAborted();
  const caminho = montarConsultaDeHistorico(filtro);
  const parametros = new URLSearchParams();
  if (cursor) {
    parametros.set("cursor_tempo", cursor.created_at);
    parametros.set("cursor_id", cursor.id);
  }
  const dados = await requisitarJson<unknown>(cursor ? `${caminho}&${parametros}` : caminho, { signal });
  signal?.throwIfAborted();
  if (!Array.isArray(dados)) throw new Error("Resposta de histórico inválida.");
  return dados as LeituraSono[];
}

function proximoCursor(pagina: LeituraSono[], anterior: CursorHistorico | null): CursorHistorico {
  const ultima = pagina.at(-1) as Partial<CursorHistorico> | undefined;
  if (typeof ultima?.created_at !== "string" || typeof ultima.id !== "string" ||
      (anterior?.created_at === ultima.created_at && anterior.id === ultima.id)) {
    throw new Error("Cursor de histórico inválido.");
  }
  return { created_at: ultima.created_at, id: ultima.id };
}

/** Uma falha impede baixar um CSV incompleto. */
export async function buscarHistoricoCompleto(): Promise<LeituraSono[]> {
  const todas: LeituraSono[] = [];
  let cursor: CursorHistorico | null = null;
  while (true) {
    const pagina = await paginaDoHistorico({ limite: LIMITE_DO_PAINEL }, cursor);
    todas.push(...pagina);
    if (pagina.length < LIMITE_DO_PAINEL) return todas;
    cursor = proximoCursor(pagina, cursor);
  }
}

/** A frase que a rota de exclusão pede no corpo (DATA-16). Vai sozinha depois
 *  da confirmação na tela: ela barra o pedido repetido por engano, não a pessoa. */
export const CONFIRMACAO_APAGAR_SESSAO = "APAGAR ESTA SESSAO";

/** Apaga as épocas de uma sessão (DATA-16). Devolve quantas saíram. */
export async function apagarSessao(trecho: Trecho): Promise<number> {
  const { ids, ...janela } = trecho;
  const impressao_ids = await impressaoDosIds(ids);
  const corpo = await requisitarJson<{ epocas_apagadas?: unknown }>("/api/sessoes/apagar", {
    method: "POST",
    body: JSON.stringify({ ...janela, impressao_ids, confirmacao: CONFIRMACAO_APAGAR_SESSAO }),
  });
  if (typeof corpo?.epocas_apagadas !== "number") throw new Error("Resposta de exclusão inválida.");
  return corpo.epocas_apagadas;
}

/** Marca (`true`) ou desmarca uma sessão como bancada/teste (DATA-16). Devolve quantas épocas. */
export async function marcarSessao(trecho: Trecho, bancada: boolean): Promise<number> {
  const { ids, ...janela } = trecho;
  const impressao_ids = await impressaoDosIds(ids);
  const corpo = await requisitarJson<{ epocas_marcadas?: unknown }>("/api/sessoes/marcar", {
    method: "POST",
    body: JSON.stringify({ ...janela, impressao_ids, bancada }),
  });
  if (typeof corpo?.epocas_marcadas !== "number") throw new Error("Resposta de marcação inválida.");
  return corpo.epocas_marcadas;
}

export const MAX_PAGINAS_DO_HISTORICO = 16;

export async function verificarRegistrosDaConta(
  primeiraPagina: LeituraSono[] | null,
  signal: AbortSignal,
): Promise<"com-registro" | "sem-registro" | "inconclusivo"> {
  const filtro = { limite: LIMITE_DO_PAINEL };
  let cursor: CursorHistorico | null = null;
  for (let numero = 1; numero <= MAX_PAGINAS_DO_HISTORICO; numero++) {
    const pagina = numero === 1 && primeiraPagina !== null
      ? primeiraPagina
      : await paginaDoHistorico(filtro, cursor, signal);
    if (pagina.some((registro) => !ehBancada(registro))) return "com-registro";
    if (pagina.length < LIMITE_DO_PAINEL) return "sem-registro";
    cursor = proximoCursor(pagina, cursor);
  }
  return "inconclusivo";
}

export async function buscarJanelaDoHistorico(
  filtro: Omit<FiltroDeHistorico, "limite">,
  signal: AbortSignal,
  aoPedirPagina: (numero: number) => void,
  suficiente?: (leituras: LeituraSono[], limiteDeChegada: number) => boolean,
  primeiraPagina?: LeituraSono[],
): Promise<{ leituras: LeituraSono[]; truncada: boolean }> {
  const leituras: LeituraSono[] = [];
  let cursor: CursorHistorico | null = null;
  for (let numero = 1; numero <= MAX_PAGINAS_DO_HISTORICO; numero++) {
    signal.throwIfAborted();
    aoPedirPagina(numero);
    const pagina = numero === 1 && primeiraPagina !== undefined
      ? primeiraPagina
      : await paginaDoHistorico({ ...filtro, limite: LIMITE_DO_PAINEL }, cursor, signal);
    leituras.push(...pagina);
    if (pagina.length < LIMITE_DO_PAINEL) return { leituras, truncada: false };
    cursor = proximoCursor(pagina, cursor);
    if (suficiente?.(leituras, Date.parse(cursor.created_at))) return { leituras, truncada: true };
  }

  // O Início reaproveita a página da conta e tem um teto estrito de requisições.
  if (primeiraPagina !== undefined) return { leituras, truncada: true };
  const confirmacao = await paginaDoHistorico({ ...filtro, limite: 1 }, cursor, signal);
  return { leituras, truncada: confirmacao.length > 0 };
}
