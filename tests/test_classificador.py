import unittest

from classificador import DADOS, carregar, normalizar, prever, treinar


class ClassificadorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.textos, cls.categorias = carregar(DADOS / "treino.csv")
        cls.modelo = treinar(cls.textos, cls.categorias)

    def test_dados_reservados_nao_aparecem_no_treino(self):
        textos_teste, _ = carregar(DADOS / "teste.csv")
        self.assertTrue(
            set(map(normalizar, self.textos)).isdisjoint(map(normalizar, textos_teste))
        )

    def test_preve_as_quatro_categorias(self):
        exemplos = {
            "acesso": "A senha venceu e meu login foi bloqueado",
            "cobranca": "Quero estorno da segunda taxa cobrada no cartão",
            "erro": "A exportação falha e deixa a tela em branco",
            "solicitacao": "Gostaria de adicionar ordenação ao painel",
        }
        for esperado, texto in exemplos.items():
            with self.subTest(categoria=esperado):
                classe, estimativa = prever(self.modelo, texto)
                self.assertEqual(classe, esperado)
                self.assertGreaterEqual(estimativa, 0)
                self.assertLessEqual(estimativa, 1)

    def test_rejeita_chamado_vazio(self):
        with self.assertRaisesRegex(ValueError, "Informe o texto"):
            prever(self.modelo, "   ")


if __name__ == "__main__":
    unittest.main()
