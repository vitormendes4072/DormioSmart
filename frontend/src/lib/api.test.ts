import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  CONFIRMACAO_APAGAR_SESSAO,
  ErroApi,
  apagarSessao,
  buscarHistorico,
  buscarHistoricoCompleto,
  buscarJanelaDoHistorico,
  LIMITE_DO_PAINEL,
  verificarRegistrosDaConta,
  definirCallbackDeSessaoExpirada,
  definirProvedorDeToken,
  marcarSessao,
  urlDaApi,
} from "./api";

function resposta(status: number, corpo: unknown, ok = status >= 200 && status < 300) {
  return {
    ok,
    status,
    json: async () => corpo,
  } as Response;
}

/** Captura as opcoes passadas ao fetch para inspecionar os cabecalhos. Ler de
 *  `mock.calls` exigiria tipar a assinatura inteira do fetch; capturar aqui e
 *  mais direto e sobrevive ao type-check. */
let opcoesCapturadas: RequestInit | undefined;

function espiaoDeFetch() {
  return vi.fn(async (_url: RequestInfo | URL, opcoes?: RequestInit) => {
    opcoesCapturadas = opcoes;
    return resposta(200, []);
  });
}

function cabecalhosCapturados(): Headers {
  return new Headers(opcoesCapturadas?.headers);
}

beforeEach(() => {
  opcoesCapturadas = undefined;
  definirProvedorDeToken(() => null);
  definirCallbackDeSessaoExpirada(() => {});
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("buscarHistorico", () => {
  it("devolve as leituras quando a API responde 200", async () => {
    const amostra = [{ created_at: "2026-08-19T03:00:00Z", movimento_total: 9.8, temp: 32, status: "Repouso" }];
    vi.stubGlobal("fetch", vi.fn(async () => resposta(200, amostra)));

    await expect(buscarHistorico()).resolves.toEqual(amostra);
  });

  it("degrada para lista vazia se o corpo nao for array", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => resposta(200, { inesperado: true })));

    await expect(buscarHistorico()).resolves.toEqual([]);
  });
});

describe("UI-58: presença de registro na conta", () => {
  const paginaDeBancada = (numero: number) => Array.from({ length: LIMITE_DO_PAINEL }, (_, i) => ({
    id: `${numero}-${i}`, created_at: "2026-11-01T00:00:00Z",
    device_id: "p", movimento_total: 9.81, temp: null, status: "Repouso", bancada: true,
  }));

  it("aproveita a primeira página e encontra um registro mais antigo fora da bancada", async () => {
    const primeiraPagina = paginaDeBancada(1);
    const buscar = vi.fn<typeof fetch>(async () => resposta(200, [{ ...primeiraPagina[0], bancada: false }]));
    vi.stubGlobal("fetch", buscar);

    await expect(verificarRegistrosDaConta(primeiraPagina, new AbortController().signal)).resolves.toBe("com-registro");
    expect(buscar).toHaveBeenCalledTimes(1);
    expect(String(buscar.mock.calls[0]?.[0])).toContain("cursor_id=");
  });

  it("confirma ausência quando encontra o fim com apenas bancada", async () => {
    const buscar = vi.fn(async () => resposta(200, paginaDeBancada(2).slice(0, 1)));
    vi.stubGlobal("fetch", buscar);
    await expect(verificarRegistrosDaConta(paginaDeBancada(1), new AbortController().signal)).resolves.toBe("sem-registro");
  });

  it("para em 16 páginas e devolve inconclusivo sem consultar a página 17", async () => {
    let numero = 1;
    const buscar = vi.fn(async () => resposta(200, numero++ < 17 ? paginaDeBancada(numero) : []));
    vi.stubGlobal("fetch", buscar);
    await expect(verificarRegistrosDaConta(null, new AbortController().signal)).resolves.toBe("inconclusivo");
    expect(buscar).toHaveBeenCalledTimes(16);
  });
});

describe("autenticacao", () => {
  it("nao envia Authorization enquanto nao ha sessao", async () => {
    vi.stubGlobal("fetch", espiaoDeFetch());

    await buscarHistorico();

    expect(cabecalhosCapturados().has("Authorization")).toBe(false);
  });

  it("injeta o Bearer quando o provedor devolve um token", async () => {
    vi.stubGlobal("fetch", espiaoDeFetch());
    definirProvedorDeToken(() => "jwt-de-teste");

    await buscarHistorico();

    expect(cabecalhosCapturados().get("Authorization")).toBe("Bearer jwt-de-teste");
  });
});

describe("tratamento de erro", () => {
  it("401 dispara o callback de sessao expirada e lanca ErroApi", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => resposta(401, { error: "nao autorizado" })));
    const aoExpirar = vi.fn();
    definirCallbackDeSessaoExpirada(aoExpirar);

    await expect(buscarHistorico()).rejects.toMatchObject({ status: 401 });
    expect(aoExpirar).toHaveBeenCalledOnce();
  });

  it("traduz uma falha conhecida do backend", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => resposta(503, { error: "fonte de dados indisponivel" })));

    await expect(buscarHistorico()).rejects.toThrow("Não foi possível acessar os dados agora.");
  });

  it("cai para mensagem generica quando o corpo do erro nao e JSON", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({
      ok: false,
      status: 500,
      json: async () => {
        throw new SyntaxError("nao e JSON");
      },
    } as unknown as Response)));

    await expect(buscarHistorico()).rejects.toThrow("Não foi possível concluir o pedido.");
  });

  it("falha de rede vira ErroApi com status 0, nao excecao crua", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }));

    const erro = await buscarHistorico().catch((e: unknown) => e);
    expect(erro).toBeInstanceOf(ErroApi);
    expect((erro as ErroApi).status).toBe(0);
    expect((erro as ErroApi).naoAutorizado).toBe(false);
  });
});

describe("urlDaApi (APP-02)", () => {
  it("no site fica relativo: sem VITE_API_BASE o caminho passa intacto", () => {
    expect(urlDaApi("/api/devices", "")).toBe("/api/devices");
  });

  it("no app prefixa o backend, sem barra dobrada", () => {
    expect(urlDaApi("/api/data", "https://exemplo.test/")).toBe("https://exemplo.test/api/data");
    expect(urlDaApi("/api/data", "https://exemplo.test")).toBe("https://exemplo.test/api/data");
  });

  it("a requisicao autenticada usa o endereco do build", async () => {
    vi.stubEnv("VITE_API_BASE", "https://exemplo.test");
    const espiao = espiaoDeFetch();
    vi.stubGlobal("fetch", espiao);
    await buscarHistorico();
    expect(espiao.mock.calls[0][0]).toBe("https://exemplo.test/api/sleep-history");
  });

  it("sem a variavel, a requisicao continua relativa", async () => {
    vi.stubEnv("VITE_API_BASE", "");
    const espiao = espiaoDeFetch();
    vi.stubGlobal("fetch", espiao);
    await buscarHistorico();
    expect(espiao.mock.calls[0][0]).toBe("/api/sleep-history");
  });
});

describe("exportação paginada", () => {
  it("envia o cursor da última leitura ao pedir a segunda página", async () => {
    const ultima = { id: "ultima", created_at: "2026-11-01T00:00:00+00:00" };
    const pagina = Array.from({ length: 1999 }, () => ({ id: "anterior", created_at: "2026-11-02T00:00:00Z" }));
    const fetchSimulado = vi.fn()
      .mockResolvedValueOnce(resposta(200, [...pagina, ultima]))
      .mockResolvedValueOnce(resposta(200, []));
    vi.stubGlobal("fetch", fetchSimulado);

    expect(await buscarHistoricoCompleto()).toHaveLength(2000);
    expect(fetchSimulado).toHaveBeenCalledTimes(2);
    const url = new URL(fetchSimulado.mock.calls[1][0], "https://exemplo.test");
    expect(url.searchParams.get("cursor_tempo")).toBe(ultima.created_at);
    expect(url.searchParams.get("cursor_id")).toBe(ultima.id);
  });

  it("não retorna dados parciais se a segunda página falha", async () => {
    const linha = { id: "00000000-0000-0000-0000-000000000001", created_at: "2026-11-01T00:00:00Z" };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(resposta(200, Array(2000).fill(linha)))
      .mockResolvedValueOnce(resposta(503, { error: "fonte de dados indisponivel" })));
    await expect(buscarHistoricoCompleto()).rejects.toThrow("Não foi possível acessar os dados agora.");
  });
});

describe("janela paginada do Histórico", () => {
  function simular(total: number) {
    const dados = Array.from({ length: total }, (_, i) => ({
      created_at: new Date(Date.UTC(2026, 10, 12) - i * 30_000).toISOString(),
      id: String(i),
    }));
    const fetchSimulado = vi.fn(async (caminho: string, opcoes: RequestInit) => {
      const url = new URL(caminho, "https://exemplo.test");
      const cursor = url.searchParams.get("cursor_id");
      const inicio = cursor === null ? 0 : Number(cursor) + 1;
      expect(url.searchParams.get("cursor_tempo")).toBe(inicio ? dados[inicio - 1].created_at : null);
      expect(url.searchParams.get("desde")).toBe("2026-10-13");
      expect(url.searchParams.get("ate")).toBe("2026-11-12");
      expect(url.searchParams.get("device")).toBe("teste");
      expect(opcoes.signal).toBeTruthy();
      return resposta(200, dados.slice(inicio, inicio + Number(url.searchParams.get("limite"))));
    });
    vi.stubGlobal("fetch", fetchSimulado);
    const progresso = vi.fn();
    const buscar = (suficiente?: Parameters<typeof buscarJanelaDoHistorico>[3]) => buscarJanelaDoHistorico(
      { desde: "2026-10-13", ate: "2026-11-12", dispositivo: "teste" },
      new AbortController().signal, progresso, suficiente,
    );
    return { dados, fetchSimulado, progresso, buscar };
  }

  it("percorre as 6700 leituras em quatro páginas com progresso", async () => {
    const { dados, buscar, progresso, fetchSimulado } = simular(6700);
    expect(await buscar()).toEqual({ leituras: dados, truncada: false });
    expect(fetchSimulado).toHaveBeenCalledTimes(4);
    expect(progresso.mock.calls.flat()).toEqual([1, 2, 3, 4]);
  });

  it.each([[32000, false], [32001, true]])("confirma o teto com %i leituras", async (total, truncada) => {
    const { dados, buscar, fetchSimulado } = simular(total);
    expect(await buscar()).toEqual({ leituras: dados.slice(0, 32000), truncada });
    expect(fetchSimulado).toHaveBeenCalledTimes(17);
    const confirmacao = new URL(fetchSimulado.mock.calls[16][0], "https://exemplo.test");
    expect(confirmacao.searchParams.get("limite")).toBe("1");
    expect(confirmacao.searchParams.get("cursor_id")).toBe("31999");
  });

  it("interrompe a busca no cursor da página que completou a referência", async () => {
    const { dados, buscar, fetchSimulado } = simular(6700);
    const suficiente = vi.fn<(leituras: unknown[], borda: number) => boolean>((leituras) => leituras.length >= 4000);
    expect(await buscar(suficiente)).toEqual({ leituras: dados.slice(0, 4000), truncada: true });
    expect(fetchSimulado).toHaveBeenCalledTimes(2);
    expect(suficiente.mock.calls[1][1]).toBe(Date.parse(dados[3999].created_at));
  });

  it("rejeita a janela inteira se a segunda página falha", async () => {
    const { buscar, fetchSimulado } = simular(6700);
    fetchSimulado.mockImplementationOnce(async () => resposta(200, Array(2000).fill({
      id: "1999", created_at: "2026-11-12T00:00:00Z",
    }))).mockResolvedValueOnce(resposta(503, { error: "fonte de dados indisponivel" }));
    await expect(buscar()).rejects.toThrow("Não foi possível acessar os dados agora.");
  });
});

describe("excluir e marcar uma sessão (DATA-16)", () => {
  const trecho = { device: "d1", desde: "2026-11-17T05:35:00.000Z", ate: "2026-11-17T12:36:00.000Z", epocas_esperadas: 1, bancada_atual: false, ids: ["00000000-0000-0000-0000-000000000001"] };
  const janela = { device: trecho.device, desde: trecho.desde, ate: trecho.ate,
    epocas_esperadas: trecho.epocas_esperadas, bancada_atual: trecho.bancada_atual };
  const impressao_ids = "7ac1b8d7010bb6cd3a3e84e7f90136b880bbc899e428ece49333372911ab9052";

  it("apagarSessao manda o trecho e a frase de confirmação, e devolve a contagem", async () => {
    const fetch = vi.fn(async (_url: RequestInfo | URL, opcoes?: RequestInit) => {
      opcoesCapturadas = opcoes;
      return resposta(200, { epocas_apagadas: 812 });
    });
    vi.stubGlobal("fetch", fetch);
    await expect(apagarSessao(trecho)).resolves.toBe(812);
    expect(String(fetch.mock.calls[0][0])).toContain("/api/sessoes/apagar");
    expect(opcoesCapturadas?.method).toBe("POST");
    expect(JSON.parse(String(opcoesCapturadas?.body))).toEqual({ ...janela, impressao_ids, confirmacao: CONFIRMACAO_APAGAR_SESSAO });
  });

  it("marcarSessao manda o trecho e a marca, e devolve a contagem", async () => {
    const fetch = vi.fn(async (_url: RequestInfo | URL, opcoes?: RequestInit) => {
      opcoesCapturadas = opcoes;
      return resposta(200, { epocas_marcadas: 3, bancada: false });
    });
    vi.stubGlobal("fetch", fetch);
    await expect(marcarSessao(trecho, false)).resolves.toBe(3);
    expect(String(fetch.mock.calls[0][0])).toContain("/api/sessoes/marcar");
    expect(JSON.parse(String(opcoesCapturadas?.body))).toEqual({ ...janela, impressao_ids, bancada: false });
  });

  it("resposta sem a contagem é erro, e não um zero inventado", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => resposta(200, {})));
    await expect(apagarSessao(trecho)).rejects.toThrow("Resposta de exclusão inválida.");
    await expect(marcarSessao(trecho, true)).rejects.toThrow("Resposta de marcação inválida.");
  });

  it("o erro do servidor chega com a mensagem dele", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => resposta(400, { error: "trecho acima de 48 h" })));
    await expect(apagarSessao(trecho)).rejects.toThrow("Esta sessão ultrapassa 48 horas");
  });
});

it("UI-41: guarda o texto desconhecido fora da mensagem principal", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => resposta(500, {error: "erro novo do servidor"})));
  await expect(buscarHistorico()).rejects.toMatchObject({
    status: 500, message: "Não foi possível concluir o pedido.", detalhe: "erro novo do servidor",
  });
});
