import unittest
from io import BytesIO
from src.consolidacao import normalizar_doi, consolidar
from src.exportacao_v2 import tabelas, gerar_excel


def r(titulo,doi='',ano=2025):
    return {'Titulo':titulo,'DOI':doi,'Ano':ano,'Categoria':'Periodico','Pagina_PDF':44,'Revisao':''}

class TestConsolidacao(unittest.TestCase):
    def test_normalizar_doi(self):
        self.assertEqual(normalizar_doi('https://doi.org/10.1234/ABC.'),'10.1234/abc')
    def test_mesmo_doi_dois_pesquisadores(self):
        lotes=[([r('Artigo','10.1234/abc')],{'ID_Lattes':'1','Nome_Pesquisador':'A'}),
               ([r('Artigo','https://doi.org/10.1234/ABC')],{'ID_Lattes':'2','Nome_Pesquisador':'B'})]
        pes,pubs,aut,obs,erros=consolidar(lotes)
        self.assertEqual((len(pes),len(pubs),len(aut)),(2,1,2))
        self.assertEqual(tabelas(pes,pubs,aut,obs)['ResumoAnual'][0]['Total_Principal'],1)
        self.assertEqual(sum(r['Total_Principal'] for r in tabelas(pes,pubs,aut,obs)['ResumoPesquisadores']),2)
    def test_sem_doi_nao_mescla(self):
        lotes=[([r('Título igual')],{'ID_Lattes':'1'}),([r('Título igual')],{'ID_Lattes':'2'})]
        _,pubs,_,obs,_=consolidar(lotes)
        self.assertEqual(len(pubs),2)
        self.assertTrue(all(x['Situacao_Duplicidade']=='Revisar coincidencia sem DOI' for x in obs))
    def test_excel_abas(self):
        lotes=[([r('Artigo','10.5555/xyz')],{'ID_Lattes':'1','Nome_Pesquisador':'A'})]
        dados=tabelas(*consolidar(lotes)[:4])
        xlsx=gerar_excel(dados)
        self.assertTrue(xlsx.startswith(b'PK'))
        from openpyxl import load_workbook
        wb=load_workbook(BytesIO(xlsx),read_only=True)
        self.assertIn('AutoriaPublicacoes',wb.sheetnames)
        self.assertIn('ControleColetas',wb.sheetnames)
        wb.close()

if __name__=='__main__': unittest.main()
