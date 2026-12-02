// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CartaoDaNoite } from "./CartaoDaNoite";
import type { RespostaDoLote } from "../lib/coleta";
import type { EstadoDaNoite, PluginNoite } from "../lib/noiteNativa";

const INICIO = 1_794_096_000_000;

function estado(parcial: Partial<EstadoDaNoite> = {}): EstadoDaNoite {
  return {
    ativa: false,
    rodando: false,
    inicioUtcMs: 0,
    epocasGravadas: 0,
    recusadas: 0,
    recusadasPorTaxa: 0,
    semFeatures: 0,
    amostras: 0,
    taxaHz: 0,
    retomadas: 0,
    ultimaEpocaUtcMs: 0,
    isentoDeBateria: true,
    ...parcial,
  };
}

function plugin(
  inicial: EstadoDaNoite,
  gravadas = 0,
  teste = false,
): PluginNoite & { atual: EstadoDaNoite; enviadas: number } {
  const p = {
    atual: inicial,
    enviadas: 0,
    noites: vi.fn(async () => ({
      noites: gravadas > 0 ? [{ arquivo: "noite-1.jsonl", epocas: gravadas, enviadas: p.enviadas, ...(teste ? { teste } : {}) }] : [],
    })),
    lerEpocas: vi.fn(async ({ de }: { arquivo: string; de: number }) => ({
      epocas: Array.from({ length: Math.max(0, Math.min(gravadas, de + 60) - de) }, (_, k) =>
        JSON.stringify({ epoca: de + k }),
      ),
    })),
    marcarEnviadas: vi.fn(async ({ ate }: { arquivo: string; ate: number }) => {
      p.enviadas = Math.min(gravadas, Math.max(p.enviadas, ate));
      return { enviadas: p.enviadas };
    }),
    iniciar: vi.fn(async () => {
      p.atual = { ...p.atual, ativa: true, rodando: true, inicioUtcMs: INICIO };
      return { notificacoes: true };
    }),
    apagarTeste: vi.fn(async () => {}),
    compartilharTeste: vi.fn(async () => {}),
    encerrar: vi.fn(async () => {
      p.atual = { ...p.atual, ativa: false, rodando: false };
    }),
    estado: vi.fn(async () => p.atual),
    lembrete: vi.fn(async () => ({ ativo: false, hora: 22, minuto: 30, notificacoes: true })),
    definirLembrete: vi.fn(async (o: { ativo: boolean; hora: number; minuto: number }) => ({ ...o, notificacoes: true })),
    pedirIsencaoDeBateria: vi.fn(async () => ({ isentoDeBateria: false })),
    pedirNotificacoes: vi.fn(async () => ({ notificacoes: true })),
    salvarNotas: vi.fn(async ({ notas }: { arquivo: string; notas: object }) => notas),
    desligarMicrofone: vi.fn(async () => {}),
    modeloDoAparelho: vi.fn(async () => ({})),
  };
  return p;
}

afterEach(() => cleanup());

describe("CartaoDaNoite (APP-02)", () => {
  it("inicia e encerra o servico pelo plugin", async () => {
    const p = plugin(estado());
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} />);
    const iniciar = await screen.findByRole("button", { name: /iniciar a noite/i });
    fireEvent.click(screen.getByLabelText(/dentro da fronha/i));
    await waitFor(() => expect((iniciar as HTMLButtonElement).disabled).toBe(false));
    await act(async () => fireEvent.click(iniciar));
    expect(p.iniciar).toHaveBeenCalledTimes(1);
    expect(p.iniciar).toHaveBeenCalledWith({ posicao: "fronha" });
    const encerrar = await screen.findByRole("button", { name: /encerrar a noite/i });
    await act(async () => fireEvent.click(encerrar));
    expect(p.encerrar).toHaveBeenCalledTimes(1);
    expect(await screen.findByRole("button", { name: /iniciar a noite/i })).toBeTruthy();
  });

  it("inicia com a marca de teste e deixa a próxima gravação desmarcada", async () => {
    const p = plugin(estado());
    const registrar = vi.fn(async () => {});
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} consentimento={{ vigente: true, registrar }} />);

    const iniciar = await screen.findByRole("button", { name: /iniciar a noite/i });
    const caixa = () => screen.getByRole("checkbox", { name: /gravação de teste/i }) as HTMLInputElement;
    expect(caixa().checked).toBe(false);
    fireEvent.click(screen.getByLabelText(/dentro da fronha/i));
    fireEvent.click(caixa());
    await act(async () => fireEvent.click(iniciar));
    expect(p.iniciar).toHaveBeenNthCalledWith(1, { posicao: "fronha", teste: true });

    const encerrar = await screen.findByRole("button", { name: /encerrar a noite/i });
    await act(async () => fireEvent.click(encerrar));
    const iniciarDeNovo = await screen.findByRole("button", { name: /iniciar a noite/i });
    expect(caixa().checked).toBe(false);
    fireEvent.click(screen.getByLabelText(/dentro da fronha/i));
    await act(async () => fireEvent.click(iniciarDeNovo));
    expect(p.iniciar).toHaveBeenNthCalledWith(2, { posicao: "fronha" });
  });

  it("mostra a cobertura, a taxa e as retomadas da noite em curso", async () => {
    // 10 epocas que ja deviam ter fechado, 9 gravadas.
    const agora = INICIO + 3000 + 4200 + 10 * 30_000;
    const p = plugin(
      estado({ ativa: true, rodando: true, inicioUtcMs: INICIO, epocasGravadas: 9, taxaHz: 49.98, retomadas: 1, temperaturaC: 31.8 }),
    );
    render(<CartaoDaNoite plugin={p} agora={() => agora} />);
    expect(await screen.findByText("4m 30s de 5m 0s")).toBeTruthy();
    expect(screen.getByText("50.0 Hz")).toBeTruthy();
    expect(screen.getByText("31.8 °C")).toBeTruthy();
  });

  it("mostra a calibracao do sensor que a noite usou (CAL-03)", async () => {
    const agora = INICIO + 3000 + 4200 + 10 * 30_000;
    const p = plugin(
      estado({ ativa: true, rodando: true, inicioUtcMs: INICIO, epocasGravadas: 9, taxaHz: 49.98,
        calibrada: true, calibracao: "Calibrado: erro de 15,5 mg para 0,6 mg, com 120 épocas paradas" }),
    );
    render(<CartaoDaNoite plugin={p} agora={() => agora} />);
    expect((await screen.findByTestId("calibracao")).textContent).toBe(
      "Calibrado: erro de 15,5 mg para 0,6 mg, com 120 épocas paradas",
    );
  });

  it("o app antigo, sem calibracao, nao mostra a linha (CAL-03)", async () => {
    const p = plugin(estado({ ativa: true, rodando: true, inicioUtcMs: INICIO, epocasGravadas: 9, taxaHz: 49.98 }));
    render(<CartaoDaNoite plugin={p} agora={() => INICIO + 400_000} />);
    await screen.findByText("50.0 Hz");
    expect(screen.queryByTestId("calibracao")).toBeNull();
  });

  it("taxa recusada sem nenhuma epoca vira alerta, e nao uma noite vazia silenciosa", async () => {
    const p = plugin(estado({ ativa: true, rodando: true, inicioUtcMs: INICIO, recusadasPorTaxa: 4 }));
    render(<CartaoDaNoite plugin={p} agora={() => INICIO + 200_000} />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/fora do ritmo/);
    expect(screen.getByText("40 a 60 Hz").closest("details")?.open).toBe(false);
  });

  it("sem a isencao de bateria, oferece o pedido", async () => {
    const p = plugin(estado({ isentoDeBateria: false }));
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} />);
    const pedir = await screen.findByRole("button", { name: /economia de bateria/i });
    await act(async () => fireEvent.click(pedir));
    expect(p.pedirIsencaoDeBateria).toHaveBeenCalledTimes(1);
  });

  it("ativa sem o servico rodando e noite interrompida: avisa e oferece retomar", async () => {
    const p = plugin(estado({ ativa: true, rodando: false, inicioUtcMs: INICIO, epocasGravadas: 40 }));
    render(<CartaoDaNoite plugin={p} agora={() => INICIO + 3_600_000} />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/interrompido/);
    const iniciar = screen.getByRole("button", { name: "Retomar" });
    await act(async () => fireEvent.click(iniciar));
    expect(p.iniciar).toHaveBeenCalledTimes(1);
  });

  // APP-10: o servidor so grava parte do lote por requisicao; o cartao nao para no meio.
  it("servidor que grava 13 por requisicao: envia tudo sozinho, sem mensagem de pendencia", async () => {
    const p = plugin(estado({ ativa: false, rodando: false }), 70);
    const enviar = vi.fn(async (l: object[]) => ({
      aceitas: l.slice(0, 13).map((_, i) => i),
      rejeitadas: [],
      pendentes: l.slice(13).map((_, i) => i + 13),
    }));
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} enviar={enviar} />);
    const status = await screen.findByRole("status");
    expect(status.textContent).toMatch(/70 registros enviados/);
    expect(status.textContent).not.toMatch(/pendentes/);
    expect(enviar).toHaveBeenCalledTimes(6);
    expect(p.enviadas).toBe(70);
  });

  it("ao abrir com epocas esperando e sem noite em curso, envia sozinho", async () => {
    const p = plugin(estado({ ativa: false, rodando: false }), 70);
    const enviar = vi.fn(async (l: object[]) => ({ aceitas: l.map((_, i) => i), rejeitadas: [], pendentes: [] }));
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} enviar={enviar} />);
    expect((await screen.findByRole("status")).textContent).toMatch(/70 registros enviados/);
    expect(enviar).toHaveBeenCalledTimes(2);
    expect(p.enviadas).toBe(70);
  });

  it.each(["automático", "manual"])("serializa o envio %s depois de remontar o cartão", async (modo) => {
    const p = plugin(estado(), 2);
    const resposta = { aceitas: [0, 1], rejeitadas: [], pendentes: [] };
    let responder!: (r: RespostaDoLote) => void;
    const primeiroEnvio = vi.fn(() => new Promise<RespostaDoLote>((resolve) => { responder = resolve; }));
    const envioAposRemontar = vi.fn(async () => resposta);

    const primeiraTela = render(<CartaoDaNoite plugin={p} enviar={primeiroEnvio} />);
    await waitFor(() => expect(primeiroEnvio).toHaveBeenCalledTimes(1));
    primeiraTela.unmount();

    // O estado interrompido bloqueia o automático e ainda oferece envio manual.
    if (modo === "manual") p.atual = estado({ ativa: true, rodando: false, inicioUtcMs: INICIO });
    render(<CartaoDaNoite plugin={p} enviar={envioAposRemontar} />);
    if (modo === "manual") {
      const botao = await screen.findByRole("button", { name: /enviar agora/i });
      await act(async () => fireEvent.click(botao));
    }
    await act(async () => {});
    const marcasAntesDaPrimeiraResposta = vi.mocked(p.marcarEnviadas).mock.calls.length;
    await act(async () => responder(resposta));
    await screen.findByRole("status");
    expect({
      marcasAntesDaPrimeiraResposta,
      novosLotes: envioAposRemontar.mock.calls.length,
      marcas: vi.mocked(p.marcarEnviadas).mock.calls,
    }).toEqual({
      marcasAntesDaPrimeiraResposta: 0,
      novosLotes: 0,
      marcas: [[{ arquivo: "noite-1.jsonl", ate: 2 }]],
    });
  });

  it("gravação de teste não oferece envio manual nem dispara envio automático", async () => {
    const p = plugin(estado(), 3, true);
    const enviar = vi.fn();
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} enviar={enviar} />);
    await screen.findByRole("button", { name: /iniciar a noite/i });
    await waitFor(() => expect(p.noites).toHaveBeenCalled());
    await act(async () => {});
    expect(screen.queryByRole("button", { name: /enviar agora/i })).toBeNull();
    expect(enviar).not.toHaveBeenCalled();
    expect(p.lerEpocas).not.toHaveBeenCalled();
  });

  it("durante a noite nao envia nada", async () => {
    const p = plugin(estado({ ativa: true, rodando: true, inicioUtcMs: INICIO }), 30);
    const enviar = vi.fn();
    render(<CartaoDaNoite plugin={p} agora={() => INICIO + 900_000} enviar={enviar} />);
    await screen.findByRole("button", { name: /encerrar a noite/i });
    expect(enviar).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /enviar agora/i })).toBeNull();
  });

  it("ao encerrar, a noite vai para a conta", async () => {
    const p = plugin(estado({ ativa: true, rodando: true, inicioUtcMs: INICIO }), 12);
    const enviar = vi.fn(async (l: object[]) => ({ aceitas: l.map((_, i) => i), rejeitadas: [], pendentes: [] }));
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} enviar={enviar} />);
    const encerrar = await screen.findByRole("button", { name: /encerrar a noite/i });
    await act(async () => fireEvent.click(encerrar));
    expect(p.encerrar).toHaveBeenCalledTimes(1);
    expect(enviar).toHaveBeenCalledTimes(1);
    expect((await screen.findByRole("status")).textContent).toMatch(/12 registros enviados/);
  });

  it("falha de envio fica na tela, e as epocas esperam o proximo toque", async () => {
    const p = plugin(estado({ ativa: false, rodando: false }), 5);
    const enviar = vi.fn(async () => {
      throw new Error("Sem conexao. A leitura nao foi gravada.");
    });
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} enviar={enviar} />);
    expect((await screen.findByRole("status")).textContent).toMatch(/Sem conexao/);
    expect(await screen.findByText(/5 registros aguardando envio/)).toBeTruthy();
    expect(p.enviadas).toBe(0);
  });

  it("sem o envio disponivel (sem dispositivo ou sessao), nada e mandado", async () => {
    const p = plugin(estado({ ativa: false, rodando: false }), 5);
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} />);
    await screen.findByRole("button", { name: /iniciar a noite/i });
    expect(p.lerEpocas).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /enviar agora/i })).toBeNull();
  });

  it("sem posicao escolhida, a noite nao comeca (etapa 4)", async () => {
    const p = plugin(estado());
    render(<CartaoDaNoite plugin={p} agora={() => INICIO} />);
    const iniciar = (await screen.findByRole("button", { name: /iniciar a noite/i })) as HTMLButtonElement;
    await waitFor(() => expect(p.estado).toHaveBeenCalled());
    expect(iniciar.disabled).toBe(true);
    fireEvent.click(screen.getByLabelText(/sobre o colch/i));
    await waitFor(() => expect(iniciar.disabled).toBe(false));
    await act(async () => fireEvent.click(iniciar));
    expect(p.iniciar).toHaveBeenCalledWith({ posicao: "colchao" });
  });

  it("o aviso de nao carregar dentro da fronha esta antes do botao (etapa 4)", async () => {
    render(<CartaoDaNoite plugin={plugin(estado())} agora={() => INICIO} />);
    expect(await screen.findByText(/não deixe o celular carregando/i)).toBeTruthy();
  });

  it("o botao desabilitado parece desabilitado (achado no percurso)", async () => {
    render(<CartaoDaNoite plugin={plugin(estado())} agora={() => INICIO} />);
    const iniciar = (await screen.findByRole("button", { name: /iniciar a noite/i })) as HTMLButtonElement;
    expect(iniciar.className).toMatch(/disabled:opacity-50/);
  });

  it("depois de encerrar, os numeros vem sob o titulo da ultima noite (achado no percurso)", async () => {
    render(<CartaoDaNoite plugin={plugin(estado({ epocasGravadas: 4, inicioUtcMs: INICIO }))} agora={() => INICIO} />);
    expect(await screen.findByText("Última noite")).toBeTruthy();
  });
});

describe("os números do sensor em Detalhes técnicos (UI-40)", () => {
  const aVista = (elemento: Element) => elemento.closest("details:not([open])") === null;
  const gravando = (extra = {}) => plugin(estado({
    ativa: true, rodando: true, inicioUtcMs: INICIO, epocasGravadas: 9, taxaHz: 49.98, ...extra,
  }));
  const agora = () => INICIO + 3000 + 4200 + 10 * 30_000;

  it("ritmo, contagens e calibração recolhidos; o registrado e a temperatura à vista", async () => {
    render(<CartaoDaNoite
      plugin={gravando({ temperaturaC: 31.8, calibracao: "Calibrando: 1 de 40 registros parados" })}
      agora={agora}
    />);
    expect(aVista(await screen.findByText("4m 30s de 5m 0s"))).toBe(true);
    expect(aVista(screen.getByText("31.8 °C"))).toBe(true);
    for (const texto of ["50.0 Hz", "Registros gravados", "Calibrando: 1 de 40 registros parados"]) {
      expect(aVista(screen.getByText(texto)), texto).toBe(false);
    }
  });

  it("descarte por ritmo aparece mesmo com registros gravados", async () => {
    render(<CartaoDaNoite plugin={gravando({ recusadasPorTaxa: 3 })} agora={agora} />);
    const aviso = await screen.findByText(/Houve descarte de registros/);
    expect(aVista(aviso)).toBe(true);
    expect(aviso.getAttribute("role")).toBe("alert");
  });

  it("retomada aparece como aviso", async () => {
    render(<CartaoDaNoite plugin={gravando({ retomadas: 1 })} agora={agora} />);
    expect(aVista(await screen.findByText(/precisou ser retomado 1 vez/))).toBe(true);
  });

  it("sem descarte nem retomada, não inventa aviso", async () => {
    render(<CartaoDaNoite plugin={gravando()} agora={agora} />);
    await screen.findByText("4m 30s de 5m 0s");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText(/precisou ser retomado/)).toBeNull();
  });

  it("o alerta de sensor que não grava nada fica à vista", async () => {
    render(<CartaoDaNoite plugin={gravando({ epocasGravadas: 0, recusadasPorTaxa: 5 })} agora={agora} />);
    expect(aVista(await screen.findByText(/fora do ritmo que o Smart Dormio aceita/))).toBe(true);
    expect(screen.getAllByRole("alert")).toHaveLength(1);
  });

  it("alertas de ritmo não exibem Hz nem contagens de descarte", async () => {
    for (const epocasGravadas of [0, 9]) {
      const { unmount } = render(
        <CartaoDaNoite plugin={gravando({ epocasGravadas, recusadasPorTaxa: 3 })} agora={agora} />,
      );
      const alerta = await screen.findByRole("alert");
      expect(alerta.textContent).not.toMatch(/\bHz\b|\p{Nd}/iu);
      unmount();
    }
  });
});

it.each([
  ["campo ts esta no futuro", "O horário do aparelho está adiantado.", false],
  ["motivo novo do lote", "O servidor não aceitou o registro.", true],
])("UI-41: apresenta a recusa %s na tela da Noite", async (original, frase, temDetalhes) => {
  const p = plugin(estado({ ativa: false, rodando: false }), 1);
  const enviar = async () => ({ aceitas: [], rejeitadas: [{ indice: 0, erro: original }], pendentes: [] });
  render(<CartaoDaNoite plugin={p} agora={() => INICIO} enviar={enviar} />);
  const aviso = await screen.findByRole("status");
  expect(aviso.textContent).toContain(frase);
  const detalhes = aviso.querySelector("details");
  expect(Boolean(detalhes)).toBe(temDetalhes);
  if (temDetalhes) {
    expect(detalhes?.open).toBe(false);
    expect(detalhes?.textContent).toContain(original);
  }
});
