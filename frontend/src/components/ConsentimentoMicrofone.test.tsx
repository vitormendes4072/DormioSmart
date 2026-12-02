// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { ConsentimentoMicrofone } from "./ConsentimentoMicrofone";
import { Noite } from "../lib/noiteNativa";
import { aceitarMicrofone, revogarMicrofone } from "../lib/microfone";

vi.mock("../lib/noiteNativa", () => ({ Noite: { desligarMicrofone: vi.fn(async () => {}) } }));
vi.mock("../lib/microfone", async (original) => ({
  ...await original<typeof import("../lib/microfone")>(),
  aceitarMicrofone: vi.fn(async () => {}),
  revogarMicrofone: vi.fn(async () => {}),
}));

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.clearAllMocks();
});

it("exige consentimento próprio antes de autorizar o microfone", async () => {
  const atualizar = vi.fn();
  render(<ConsentimentoMicrofone titular="ana" ativa={false} atualizar={atualizar} />);
  fireEvent.click(screen.getByRole("button", { name: "Ativar microfone" }));
  expect(screen.getByText("O som não é gravado.")).toBeTruthy();
  expect(screen.getByText("dado de saúde")).toBeTruthy();
  expect(aceitarMicrofone).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Consinto com o uso do microfone" }));
  await waitFor(() => expect(atualizar).toHaveBeenCalledWith(true));
});

it("desliga imediatamente e só apaga as medidas se a pessoa escolher", async () => {
  const atualizar = vi.fn();
  render(<ConsentimentoMicrofone titular="ana" ativa atualizar={atualizar} />);
  fireEvent.click(screen.getByRole("button", { name: "Desligar microfone" }));
  expect(atualizar).toHaveBeenCalledWith(false);
  expect(Noite.desligarMicrofone).toHaveBeenCalledWith({ titular: "ana", apagar: false });
  await waitFor(() => expect(revogarMicrofone).toHaveBeenCalledWith(false));
  fireEvent.click(screen.getByRole("button", { name: "Apagar medidas acústicas" }));
  await waitFor(() => expect(revogarMicrofone).toHaveBeenCalledWith(true));
  expect(Noite.desligarMicrofone).toHaveBeenCalledWith({ titular: "ana", apagar: true });
});
