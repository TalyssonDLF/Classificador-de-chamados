"""Testes da busca local de chamados relacionados."""
import unittest
from ticket_insights import similar_tickets


class SimilarTicketsTests(unittest.TestCase):
    def test_related_ticket_ranked_first(self):
        target = {"id": 1, "title": "Erro ao pagar", "description": "Pagamento com cartao falha no checkout"}
        rows = [
            {"id": 2, "title": "Falha no pagamento", "description": "Cartao falha no checkout", "state": "Resolvidos"},
            {"id": 3, "title": "Cor do menu", "description": "Ajustar a cor azul do menu lateral", "state": "Em andamento"},
        ]
        result = similar_tickets(target, rows)
        self.assertTrue(result)
        self.assertEqual(result[0]["id"], 2)
        self.assertNotIn(1, [r["id"] for r in result])

    def test_empty(self):
        self.assertEqual(similar_tickets({"id": 1, "title": "X", "description": "Y"}, []), [])

    def test_limit(self):
        target = {"id": 1, "title": "Erro no login", "description": "Erro no login"}
        rows = [{"id": i, "title": "Erro no login", "description": "Erro no login", "state": "Resolvidos"} for i in range(2, 20)]
        self.assertEqual(len(similar_tickets(target, rows, limit=3)), 3)


if __name__ == "__main__":
    unittest.main()
