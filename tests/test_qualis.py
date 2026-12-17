import unittest
from src.qualis import issn_valido, ler_qualis, classificar, modelo_csv
from src.exportacao_v2 import tabelas, gerar_excel

class TestQualis(unittest.TestCase):
    def setUp(self):
        self.tabela, _ = ler_qualis(modelo_csv(), 'qualis.csv')
        self.pubs=[{'ID_Publicacao':'p1','Categoria':'Periodico','Ano':2025,'Titulo':'X'},
                   {'ID_Publicacao':'p2','Categoria':'Conferencia','Ano':2025,'Titulo':'Y'}]
        self.obs=[{'ID_Publicacao':'p1','Texto_Original':'Publicado no ISSN 1234-5679'},
                  {'ID_Publicacao':'p2','Texto_Original':'ISSN 1234-5679'}]
    def test_issn_verificador(self):
        self.assertEqual(issn_valido('12345679'), '1234-5679')
        self.assertEqual(issn_valido('1234-5678'), '')
    def test_classificacao_por_issn(self):
        pubs,_=classificar(self.pubs,self.obs,self.tabela,'CIENCIA DA COMPUTACAO','2017-2020')
        self.assertEqual(pubs[0]['Qualis_Estrato'],'A1')
        self.assertTrue(pubs[0]['Qualis_A'])
        self.assertFalse(pubs[1]['Qualis_A'])
        self.assertIn('Nao aplicavel',pubs[1]['Qualis_Status'])
    def test_area_e_periodo(self):
        pubs,_=classificar(self.pubs,self.obs,self.tabela,'OUTRA AREA','2017-2020')
        self.assertFalse(pubs[0]['Qualis_A'])
        self.assertEqual(pubs[0]['Qualis_Estrato'],'')
    def test_sem_issn_nao_inventa(self):
        pubs,_=classificar(self.pubs,[],self.tabela,'CIENCIA DA COMPUTACAO','2017-2020')
        self.assertIn('Sem ISSN',pubs[0]['Qualis_Status'])

    def test_catalogo_funciona_com_ids_de_processamentos_diferentes(self):
        catalogo = [{'Revista':'Revista Modelo', 'ISSN':'1234-5679',
                     'Fonte_ISSN':'https://example.org/revista'}]
        for pid in ('id_recorte_2014', 'id_recorte_2025'):
            pubs = [{'ID_Publicacao':pid, 'Categoria':'Periodico', 'Ano':2026}]
            obs = [{'ID_Publicacao':pid,
                    'Texto_Original':'AUTORES . Um artigo. Revista Modelo, v. 1, p. 1-10, 2026.'}]
            resultado, _ = classificar(
                pubs, obs, self.tabela, 'CIENCIA DA COMPUTACAO', '2017-2020',
                catalogo=catalogo
            )
            self.assertTrue(resultado[0]['Qualis_A'])
            self.assertEqual(resultado[0]['ISSN'], '1234-5679')
            self.assertEqual(resultado[0]['ISSN_Fonte'], 'https://example.org/revista')
            plan = tabelas([], resultado, [], [])
            self.assertIn('catálogo', plan['ClassificacaoQualis'][0]['Metodo_ISSN'])

    def test_catalogo_conflitante_fica_pendente(self):
        catalogo = [{'Revista':'Revista Modelo', 'ISSN':issn}
                    for issn in ('1234-5679', '2049-3630')]
        obs = [{'ID_Publicacao':'p1',
                'Texto_Original':'AUTORES . Um artigo. Revista Modelo, v. 1, p. 1-10, 2026.'}]
        resultado, _ = classificar(
            self.pubs, obs, self.tabela, 'CIENCIA DA COMPUTACAO', '2017-2020',
            catalogo=catalogo
        )
        self.assertFalse(resultado[0]['Qualis_A'])
        self.assertEqual(resultado[0]['ISSN'], '')
        self.assertIn('conflitantes', resultado[0]['Qualis_Status'])

    def test_nome_da_revista_no_titulo_do_artigo_preserva_pendencia(self):
        catalogo = [{'Revista':'Revista Modelo', 'ISSN':'1234-5679'}]
        obs = [{'ID_Publicacao':'p1',
                'Texto_Original':'AUTORES . Revista Modelo: um estudo. Outro Periódico, v. 1, p. 1-10, 2026.'}]
        resultado, _ = classificar(
            self.pubs, obs, self.tabela, 'CIENCIA DA COMPUTACAO', '2017-2020',
            catalogo=catalogo
        )
        self.assertFalse(resultado[0]['Qualis_A'])
        self.assertEqual(resultado[0]['Revista_Identificada'], 'Outro Periódico')

    def test_revisao_importada_tem_preferencia_sobre_catalogo(self):
        catalogo = [{'Revista':'Revista Modelo', 'ISSN':'1234-5679'}]
        obs = [{'ID_Publicacao':'p1',
                'Texto_Original':'AUTORES . Um artigo. Revista Modelo, v. 1, p. 1-10, 2026.'}]
        resultado, _ = classificar(
            self.pubs, obs, self.tabela, 'CIENCIA DA COMPUTACAO', '2017-2020',
            revisoes={'p1':'2049-3630'}, catalogo=catalogo
        )
        self.assertEqual(resultado[0]['ISSN'], '2049-3630')
        self.assertEqual(resultado[0]['Qualis_Estrato'], 'B1')
    def test_conflito(self):
        tabela=self.tabela+[{'ISSN':'1234-5679','Estrato':'B2','Area':'CIENCIA DA COMPUTACAO','Periodo':'2017-2020'}]
        pubs,avisos=classificar(self.pubs,self.obs,tabela,'CIENCIA DA COMPUTACAO','2017-2020')
        self.assertEqual(pubs[0]['Qualis_Estrato'],'')
        self.assertTrue(avisos)
    def test_excel_com_qualis(self):
        pubs,_=classificar(self.pubs,self.obs,self.tabela,'CIENCIA DA COMPUTACAO','2017-2020')
        plan=tabelas([],pubs,[],[])
        self.assertEqual(plan['ResumoAnual'][0]['Periodicos_Qualis_A'],1)
        self.assertTrue(gerar_excel(plan).startswith(b'PK'))

    def test_referencia_historica_preservada_na_exportacao(self):
        from io import BytesIO
        from openpyxl import load_workbook

        publicacoes = [
            {'ID_Publicacao':str(ano), 'Categoria':'Periodico', 'Ano':ano}
            for ano in (2024, 2025, 2026)
        ]
        revisoes = {p['ID_Publicacao']:'1234-5679' for p in publicacoes}
        resultado, _ = classificar(
            publicacoes, [], self.tabela, 'CIENCIA DA COMPUTACAO', '2017-2020',
            revisoes, fonte='referencia_periodicos.csv'
        )
        arquivo = gerar_excel(tabelas([], resultado, [], []))
        planilha = load_workbook(BytesIO(arquivo), read_only=True)
        for aba, campo_ano, campo_criterio, campo_periodo in (
            ('Publicacoes', 'Ano', 'Qualis_Criterio_Aplicacao', 'Qualis_Periodo'),
            ('ClassificacaoQualis', 'Ano_Publicacao', 'Criterio_Periodicos', 'Periodo')
        ):
            linhas = list(planilha[aba].values)
            registros = [dict(zip(linhas[0], linha)) for linha in linhas[1:]]
            self.assertEqual([r[campo_ano] for r in registros], [2024, 2025, 2026])
            self.assertTrue(all(r[campo_periodo] == '2017-2020' for r in registros))
            self.assertFalse(registros[0][campo_criterio])
            self.assertTrue(all(r[campo_criterio] for r in registros[1:]))
        self.assertEqual(resultado[1]['Qualis_Fonte'], 'referencia_periodicos.csv')
        planilha.close()

if __name__ == '__main__':unittest.main()

class TestRevisao(unittest.TestCase):
    def test_revisao_manual(self):
        from src.qualis import ler_revisao, modelo_revisao
        rows=[{'ID_Publicacao':'P001', 'Categoria':'Periodico', 'Titulo':'Artigo teste'}]
        modelo=modelo_revisao(rows).decode('utf-8-sig').replace('Artigo teste;','Artigo teste;1234-5679')
        rev, erros=ler_revisao(modelo.encode('utf-8'), 'revisao.csv', {'P001'})
        self.assertEqual(rev,{'P001':'1234-5679'})
        self.assertFalse(erros)
