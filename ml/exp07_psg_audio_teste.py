"""Testes sintéticos locais do carregador PSG-Audio, fora do CI."""

from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from exp07_psg_audio import Cabecalho, Canal, ROTULOS, Transferencia, aceita, alinhar, cintas, figura, ler_cabecalho
from psg_audio import Estudo, Segmento


INICIO = datetime(2020, 1, 1, 23, 59, 30)


def cabecalho(inicio=INICIO, segundos=30, rotulos=("Effort THO", "Effort ABD")):
    canais = tuple(Canal(rotulo, 100, "%", -100, 100, -32768, 32767) for rotulo in rotulos)
    return Cabecalho(inicio, segundos, Decimal(1), 256 * (1 + len(canais)), canais)


class Experimento(TestCase):
    def test_cintas(self):
        self.assertEqual(cintas(cabecalho()), (0, 1))
        self.assertEqual(cintas(cabecalho(rotulos=("Flow", "Effort THO"))), (1, None))
        for rotulos in (("Effort ABD",), ("Effort THO", "Effort THO"),
                        ("Effort THO", "Effort ABD", "Effort ABD"), ("Effort THO", "Effort")):
            with self.subTest(rotulos=rotulos), self.assertRaises(ValueError):
                cintas(cabecalho(rotulos=rotulos))

    def test_metadados_edf_reais_do_cabecalho(self):
        def campo(valor, largura):
            return str(valor).encode("ascii").ljust(largura)

        fixo = b"".join(campo(valor, largura) for valor, largura in (
            (0, 8), ("", 80), ("", 80), ("01.01.20", 8), ("23.59.30", 8),
            (768, 8), ("", 44), (1, 8), (1, 8), (2, 4),
        ))
        colunas = b"".join(campo(a, largura) + campo(b, largura) for a, b, largura in (
            ("Effort THO", "Effort ABD", 16), ("", "", 80), ("%", "mV", 8),
            (-100, -10, 8), (100, 10, 8), (-32768, -32768, 8), (32767, 32767, 8),
            ("", "", 80), (100, 50, 8), ("", "", 32),
        ))
        with TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "sintetico.edf"
            caminho.write_bytes(fixo + colunas + b"\0" * 300)
            cab = ler_cabecalho(caminho)
        self.assertEqual(cab.inicio, INICIO)
        self.assertEqual(cab.canais[0], Canal("Effort THO", 100, "%", -100, 100, -32768, 32767))
        self.assertEqual(cab.canais[1], Canal("Effort ABD", 50, "mV", -10, 10, -32768, 32767))

    def test_relogio_virada_de_dia_e_epoca_entre_segmentos(self):
        segundo = INICIO + timedelta(seconds=40)
        estudo = Estudo(INICIO, (Segmento(INICIO, 40), Segmento(segundo, 20)),
                        ((0, "Wake"), (30, "REM")))
        arquivos = [cabecalho(segundo, 20), cabecalho(INICIO, 40)]
        self.assertEqual(alinhar(estudo, arquivos), [1, 0])
        esquemas_invalidos = (
            arquivos[:1],
            [cabecalho(segundo + timedelta(seconds=1), 20), arquivos[1]],
            [cabecalho(segundo - timedelta(seconds=1), 20), arquivos[1]],
            [cabecalho(segundo, 21), arquivos[1]],
            [cabecalho(INICIO, 20), arquivos[1]],
        )
        for cabecalhos in esquemas_invalidos:
            with self.subTest(cabecalhos=cabecalhos), self.assertRaises(ValueError):
                alinhar(estudo, cabecalhos)

    def test_origem_ate_um_segundo_com_epoca_inteira(self):
        estudo = Estudo(INICIO, (Segmento(INICIO, 62),), ((30, "REM"),))
        self.assertEqual(alinhar(estudo, [cabecalho(INICIO + timedelta(seconds=1), 62)]), [0])
        with self.assertRaises(ValueError):
            alinhar(estudo, [cabecalho(INICIO + timedelta(seconds=2), 62)])

    def test_mapeamento_userstaging(self):
        esperado = {"Wake": (0, 0), "NonREM1": (1, 1), "NonREM2": (1, 1),
                    "NonREM3": (1, 2), "REM": (2, 3), "NotScored": None}
        self.assertEqual(ROTULOS, esperado)

    def test_limiar_exato(self):
        self.assertTrue(aceita(25, 100))
        self.assertFalse(aceita(25, 99))
        with self.assertRaises(ValueError):
            aceita(0, 0)

    def test_md5_divergente_no_espelho_descarta_o_arquivo_e_tenta_a_origem(self):
        transferencia = Transferencia()
        transferencia.recusa_origem = "HTTP 429"
        linha = {"path": "/V3/APNEA_EDF/sintetico.edf"}
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            destino = pasta / "sintetico.edf"
            parcial = destino.with_suffix(".edf.part")
            parcial.write_bytes(b"incorreto")

            def transferir(_, __, via_espelho):
                if via_espelho:
                    raise ValueError("MD5 do arquivo baixado não confere")
                self.assertFalse(parcial.exists())
                return destino

            with patch("exp07_psg_audio.transferir", side_effect=transferir) as mock:
                self.assertEqual(transferencia.baixar(linha, pasta), destino)
            self.assertEqual([c.kwargs["via_espelho"] for c in mock.call_args_list], [True, False])


class Figura(TestCase):
    def test_eixo_vertical_com_virgula(self):
        from matplotlib.figure import Figure

        resultado = {
            "cobertura": 0.828125,
            "3": {
                "aceitas": {"kappa": 0.4373, "noites": 53},
                "rejeitadas": {"kappa": 0.4177, "noites": 11},
                "todas": {"kappa": 0.4342, "noites": 64},
            },
        }
        with BytesIO() as destino, patch.object(
            Figure, "savefig", autospec=True, side_effect=Figure.savefig,
        ) as salvar:
            figura(resultado, destino)

        fig = salvar.call_args.args[0]
        ax = fig.axes[0]
        self.assertEqual([rotulo.get_text() for rotulo in ax.get_yticklabels()][:5],
                         ["0,0", "0,1", "0,2", "0,3", "0,4"])
        self.assertEqual([rotulo.get_text() for rotulo in ax.texts],
                         ["0,437", "0,418", "0,434"])


if __name__ == "__main__":
    main()
