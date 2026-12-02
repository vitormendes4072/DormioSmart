package app.dormiosmart.coleta;

/** A primeira fonte conhecida estabelece a referência; só uma troca real invalida. */
public final class FonteAcustica {
    private int ultima = -1;
    private boolean mudou;

    public void registrar(int fonte) {
        if (fonte < 0) return;
        if (ultima >= 0 && ultima != fonte) mudou = true;
        ultima = fonte;
    }

    public int ultima() { return ultima; }

    public boolean concluirEpoca() {
        boolean resultado = mudou;
        mudou = false;
        return resultado;
    }
}
