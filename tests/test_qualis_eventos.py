import unittest
from src.qualis_eventos import ler_eventos, classificar_eventos
from src.exportacao_v2 import tabelas

class TestEventos(unittest.TestCase):
    def setUp(self):
        dados = ('Sigla;Nome_Evento;Estrato;Area\n'
                 'SBES;Simpósio Brasileiro de Engenharia de Software;A3;COMPUTAÇÃO\n'
                 'CHASE;International Conference on Cooperative and Human Aspects of Software Engineering;A4;COMPUTAÇÃO\n').encode('utf-8')
        self.tab, rejeitadas=ler_eventos(dados,'eventos.csv')
        self.assertEqual(len(self.tab), 2)
        self.assertFalse(rejeitadas)

    def test_2025_2026_e_nao_correspondencia(self):
        pubs=[{'ID_Publicacao':'a','Ano':2025,'Categoria':'Conferencia'},
              {'ID_Publicacao':'b','Ano':2026,'Categoria':'Conferencia'},
              {'ID_Publicacao':'c','Ano':2026,'Categoria':'Conferencia'}]
        obs=[{'ID_Publicacao':'a','Categoria':'Conferencia','Texto_Original':'Autores . Artigo. In: Simpósio Brasileiro de Engenharia de Software, 2025, Recife. Anais...'},
             {'ID_Publicacao':'b','Categoria':'Conferencia','Texto_Original':'Autores . Artigo. In: 2026 IEEE/ACM International Conference on Cooperative and Human Aspects of Software Engineering (CHASE), 2026, Ottawa. Anais...'},
             {'ID_Publicacao':'c','Categoria':'Conferencia','Texto_Original':'Autores . Artigo. In: Workshop Brasileiro de Engenharia de Software Inteligente, 2026. Anais...'}]
        classificados, avisos=classificar_eventos(pubs,obs,self.tab)
        self.assertEqual(classificados[0]['Evento_Qualis_Estrato'],'A3')
        self.assertEqual(classificados[1]['Evento_Qualis_Estrato'],'A4')
        self.assertFalse(classificados[2]['Evento_Qualis_A'])
        self.assertEqual(classificados[0]['Evento_Qualis_Referencia'], 'Classificação de Eventos 2025')
        self.assertEqual(classificados[1]['Ano'], 2026)
        self.assertTrue(classificados[0]['Evento_Qualis_Criterio_Aplicacao'])
        self.assertTrue(classificados[1]['Evento_Qualis_Criterio_Aplicacao'])
        out=tabelas([],classificados,[],[])
        self.assertEqual(out['ResumoAnual'][0]['Conferencias_Qualis_A'],1)
        self.assertEqual(out['ResumoAnual'][1]['Conferencias_Qualis_A'],1)
        self.assertTrue(out['ClassificacaoQualis'][0]['Criterio_Conferencias'])

    def test_referencia_informada_em_upload(self):
        pubs = [{'ID_Publicacao':'a', 'Ano':2026, 'Categoria':'Conferencia'}]
        obs = [{'ID_Publicacao':'a', 'Categoria':'Conferencia',
                'Texto_Original':'Autores . Artigo. In: SBES, 2026, Fortaleza.'}]
        resultado, _ = classificar_eventos(
            pubs, obs, self.tab, referencia='eventos_referencia_importada.csv'
        )
        self.assertEqual(resultado[0]['Evento_Qualis_Referencia'], 'eventos_referencia_importada.csv')
        self.assertTrue(resultado[0]['Evento_Qualis_A'])

    def test_nao_encontra_evento_no_titulo_artigo(self):
        pub=[{'ID_Publicacao':'a','Ano':2025,'Categoria':'Conferencia','Titulo':'SBES'}]
        obs=[{'ID_Publicacao':'a','Categoria':'Conferencia','Texto_Original':'Autores . SBES: a study. In: Workshop Desconhecido, 2025.'}]
        resultado,_=classificar_eventos(pub,obs,self.tab)
        self.assertFalse(resultado[0]['Evento_Qualis_A'])

    def test_nao_classifica_resumo(self):
        pub=[{'ID_Publicacao':'a','Ano':2025,'Categoria':'Resumo'}]
        obs=[{'ID_Publicacao':'a','Categoria':'Resumo','Texto_Original':'In: CHASE, 2025.'}]
        resultado,_=classificar_eventos(pub,obs,self.tab)
        self.assertFalse(resultado[0]['Evento_Qualis_A'])

if __name__=='__main__': unittest.main()
