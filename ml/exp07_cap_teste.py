"""Controles locais do protocolo EXP-07, sem arquivos da CAP."""

from datetime import datetime
from decimal import Decimal
import unittest

from exp07_cap import Cabecalho, Evento, aceita, alinhar, estagio, ler_relatorio


def cabecalho(h=22, m=0, s=0, duracao=120):
    return Cabecalho(datetime(2009, 1, 1, h, m, s), Decimal(duracao), (64,), (64,), False)


def eventos(*horas, duracao=30, rotulo="R"):
    return [Evento(hora, Decimal(duracao), rotulo) for hora in horas]


class ProtocoloTeste(unittest.TestCase):
    def test_regra_na_fronteira_sem_arredondar(self):
        self.assertTrue(aceita(25, 100))
        self.assertTrue(aceita(249, 1000))
        self.assertFalse(aceita(251, 1000))
        with self.assertRaises(ValueError):
            aceita(0, 0)

    def test_estagios_e_mascara(self):
        self.assertEqual([estagio(s) for s in ("W", "S1", "S2", "S3", "S4", "R", "REM")],
                         [(0, 0), (1, 1), (1, 1), (1, 2), (1, 2), (2, 3), (2, 3)])
        self.assertIsNone(estagio("MT"))
        self.assertIsNone(estagio(""))
        with self.assertRaises(KeyError):
            estagio("S5")

    def test_ler_relatorio_distingue_cap_de_macroestrutura(self):
        texto = ("RemLogic Event Export\nRecording Date:\t01/01/2009\n"
                 "Sleep Stage\tTime [hh:mm:ss]\tEvent\tDuration[s]\tLocation\n"
                 "W\t22:00:00\tSLEEP-S0\t30\tEEG\n"
                 "S2\t22:00:01\tMCAP-A3\t5\tEEG\n"
                 "MT\t22.00.30\tSLEEP-MT\t30\tEEG\n")
        registros, meta = ler_relatorio(texto)
        self.assertEqual(registros, eventos(79200, rotulo="W") + eventos(79230, rotulo="MT"))
        self.assertEqual(meta["recording date"], "01/01/2009")

    def test_meia_noite_lacuna_interna_e_tolerancia_de_um_segundo(self):
        cab = cabecalho(23, 59, 30, 120)
        erros, _ = alinhar(cab, eventos(86370, 1, 60, rotulo="?"), {})
        self.assertEqual(erros, set())

    def test_grade_recusa_dois_segundos_e_ignora_rotulo(self):
        erros, _ = alinhar(cabecalho(), eventos(79202, 79230, 79260, 79290, rotulo="?"), {})
        self.assertEqual(erros, {"grade"})

    def test_alinhamento_recusa_cabecalho_e_extensao_divergentes(self):
        cab = cabecalho(duracao=180)
        erros, desvios = alinhar(cab, eventos(79260, 79290, 79320, 79350),
                                 {"recording start time": "22:00:02"})
        self.assertEqual(erros, {"inicio_de_aquisicao", "borda_inicial", "extensao"})
        self.assertEqual(desvios, (60, 0, -60))

    def test_duplicatas_inversoes_e_duracao(self):
        erros, _ = alinhar(cabecalho(), eventos(79200, 79260, 79230, 79230, 79290,
                                              duracao=29), {})
        self.assertEqual(erros, {"duplicata_ou_inversao", "duracao_da_epoca"})


if __name__ == "__main__":
    unittest.main()
