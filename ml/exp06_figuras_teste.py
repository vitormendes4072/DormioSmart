"""Testes locais com os mesmos NumPy e Python do gerador de figuras."""

from fractions import Fraction
import unittest

import numpy as np

from exp06_figuras import Noite, decimal, grade, kappa, matriz, selecionar, verificar


class FigurasTeste(unittest.TestCase):
    def test_quantis_e_empate_pelo_identificador_numerico(self):
        valores = {100: Fraction(0), 9: Fraction(1, 4), 30: Fraction(1, 2),
                   70: Fraction(3, 4), 8: Fraction(1), 50: Fraction(3, 2),
                   60: Fraction(2)}
        self.assertEqual(selecionar(valores), {"P25": 9, "Mediana": 70, "P75": 8})

    def test_kappa_simples_e_matriz_com_psg_nas_linhas(self):
        m = matriz(np.array([0, 0, 0, 1]), np.array([0, 0, 1, 1]), 2)
        np.testing.assert_array_equal(m, [[2, 1], [0, 1]])
        self.assertEqual(kappa(m), Fraction(1, 2))

    def test_reproduz_kappa_das_matrizes_publicadas(self):
        tres = np.array([[4777, 1314, 92], [2289, 21535, 1111], [291, 2184, 2948]])
        quatro = np.array([[4793, 1264, 33, 93], [2298, 16664, 2914, 1056],
                           [26, 958, 912, 107], [291, 2167, 7, 2956]])
        self.assertEqual(decimal(kappa(tres)), "0,5863")
        self.assertEqual(decimal(kappa(quatro)), "0,4719")

    def test_grade_preserva_ausentes_iniciais_internos_e_finais(self):
        noite = Noite(9, 6, np.array([1, 2, 4]), {}, {}, {})
        np.testing.assert_array_equal(grade(noite, [0, 2, 1]), [-1, 0, 2, -1, 1, -1])

    def test_recusa_coorte_incompleta(self):
        with self.assertRaisesRegex(ValueError, "Coorte"):
            verificar([], {})


if __name__ == "__main__":
    unittest.main()
