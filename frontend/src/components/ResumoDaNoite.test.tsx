// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { ResumoDaNoite } from "./ResumoDaNoite";
import { buscarJanelaDoHistorico } from "../lib/api";

vi.mock("../lib/api", () => ({ buscarJanelaDoHistorico: vi.fn() }));
afterEach(() => { cleanup(); vi.resetAllMocks(); });

it("mostra o valor com uma casa, o progresso e a frase aprovada", async () => {
  const leituras = Array.from({ length: 360 }, (_, i) => {
    const ts = new Date(Date.UTC(2026, 10, 26, 4) + (i + 1) * 30_000).toISOString();
    return { id: String(i), device_id: "a1", captured_at: ts, created_at: ts, epoca_segundos: 30,
      status: i < 24 ? "Movimento" : "Repouso", movimento_total: 0, temp: null };
  });
  vi.mocked(buscarJanelaDoHistorico).mockResolvedValue({ leituras, truncada: false });
  render(<ResumoDaNoite aparelho="a1" nome="Travesseiro" />);
  expect(await screen.findByText("4,0 min com movimento por hora medida")).toBeTruthy();
  expect(screen.getByText("Conhecendo o seu padrão: 0 de 5 noites")).toBeTruthy();
  expect(screen.getByText("Compara esta noite só com as suas noites anteriores neste aparelho. Não é uma avaliação do sono.")).toBeTruthy();
  expect(vi.mocked(buscarJanelaDoHistorico).mock.calls[0][0]).toEqual({ dispositivo: "a1" });
});

it("explica quando a sessão pode estar cortada pela paginação", async () => {
  vi.mocked(buscarJanelaDoHistorico).mockResolvedValue({
    leituras: [{ id: "a", device_id: "a1", created_at: "2026-11-26T04:00:00Z", epoca_segundos: 30,
      status: "Repouso", movimento_total: 0, temp: null }],
    truncada: true,
  });
  render(<ResumoDaNoite aparelho="a1" nome="Travesseiro" />);
  expect(await screen.findByText("Histórico parcial. Resumo indisponível.")).toBeTruthy();
});
