import unittest
from io import BytesIO
from openpyxl import load_workbook
from src.exportacao_v2 import tabelas, gerar_excel
from src.qualis_eventos import ler_eventos


class TestMapa(unittest.TestCase):
    def test_exportacao_com_coautoria_e_estrato_sem_ocorrencia(self):
        pubs = [
            dict(ID_Publicacao='p', Categoria='Periodico', Ano=2025, Qualis_Estrato='C'),
            dict(ID_Publicacao='c', Categoria='Conferencia', Ano=2026, Evento_Qualis_Estrato='B5'),
            dict(ID_Publicacao='s', Categoria='Conferencia', Ano=2026),
        ]
        autorias = [dict(ID_Publicacao='p', ID_Lattes=i) for i in ('1','2')]
        tab = tabelas([], pubs, autorias, [], estratos_referencia=['A1'])
        wb = load_workbook(BytesIO(gerar_excel(tab)), read_only=True)
        self.assertEqual(list(wb['MapaQualis'].values)[1:],
                         [('A1',0,0),('B5',0,1),('C',1,0),('Sem classificação',0,1)])
        self.assertEqual([r[-1] for r in wb['Publicacoes'].values],
                         ['Estrato_BI','C','B5','Sem classificação'])

    def test_b5_na_referencia_de_eventos(self):
        dados = b'Sigla,Nome_Evento,Estrato,Area\nXYZ,Evento exemplo,B5,COMPUTACAO\n'
        linhas, rejeitadas = ler_eventos(dados, 'eventos.csv')
        self.assertFalse(rejeitadas)
        self.assertEqual(linhas[0]['Estrato'], 'B5')
