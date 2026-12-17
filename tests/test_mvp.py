import unittest
from src.extrator_pdf import ano_registro, titulo_registro, limpar_texto
from src.relatorios import resumo_anual

class TestesMVP(unittest.TestCase):
 def test_ano(self):self.assertEqual(ano_registro('In: 2024, evento. Proceedings, 2025.'),2025)
 def test_titulo(self):self.assertEqual(titulo_registro('SANTOS, A. ; LIMA, B. . Meu artigo. In: Evento, 2025.','Conferencia'),'Meu artigo')
 def test_titulo_incompleto(self):self.assertEqual(titulo_registro('Sem separador','Periodico'),'')
 def test_espacos(self):self.assertEqual(limpar_texto('abc\n   def'),'abc def')
 def test_resumos_fora_do_total(self):
  r=[{'Ano':2025,'Categoria':'Periodico'},{'Ano':2025,'Categoria':'Resumo'}]
  self.assertEqual(resumo_anual(r)[0]['Total_Principal'],1)
 def test_ano_ausente(self):self.assertIsNone(ano_registro('Publicação sem data'))
if __name__=='__main__':unittest.main()
